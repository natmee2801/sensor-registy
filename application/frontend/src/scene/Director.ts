import * as THREE from 'three'
import { CSS2DObject, CSS2DRenderer } from 'three/examples/jsm/renderers/CSS2DRenderer.js'
import type { Device, PairingSession } from '@/types/device'
import { BoardInstance } from './BoardInstance'
import type { BoardTemplate } from './boardModel'
import { PairingNode } from './PairingNode'
import { clampFocus, railWindow } from './rail'
import type { Stage } from './Stage'
import { Tween } from './tween'
import type { BoardVisual } from './types'
import { sameView, type View } from './view'
import { framingScale, REF_ASPECT, type Insets } from './framing'
import { CameraRig } from './cameraRig'
import { HOUSE_MS, houseLights } from './surge'

/** The rail and pairing poses leave wide margins round the board, so they need less free width. */
const LIST_REF_ASPECT = 0.8
import './labels.css'

const RAIL_STEP_X = 0.16
const RAIL_STEP_Z = -0.04
const RAIL_SCALE_STEP = 0.18
const RAIL_MS = 700
const CAMERA_MS = 1100
const ASSEMBLY_MS = 1600
const CROSSFADE_MS = 200
/** lamps strike one after another once the studio lights have settled */
const IGNITE_FIRST_MS = 1150
const IGNITE_STAGGER_MS = 170
/** Parallax travel as a fraction of the camera's distance to its target. */
const PARALLAX = 0.06
const PAIR_STALE_MS = 30_000
const PAIR_SPACING = 0.075

interface Pose {
  pos: THREE.Vector3
  target: THREE.Vector3
}

const POSES: Record<'list' | 'detail' | 'pairing', Pose> = {
  list: { pos: new THREE.Vector3(0, 0.19, 0.3), target: new THREE.Vector3(0, 0.018, 0) },
  detail: { pos: new THREE.Vector3(0.06, 0.155, 0.175), target: new THREE.Vector3(0.004, 0.03, 0) },
  pairing: { pos: new THREE.Vector3(0, 0.15, 0.24), target: new THREE.Vector3(0, 0.004, 0) },
}

const easeInOutCubic = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2)

interface RailEntry {
  board: BoardInstance
  x: Tween
  z: Tween
  s: Tween
}

export type { Insets } from './framing'

/** Places boards on the rail, moves the camera between views and plays the set pieces. */
export class Director {
  private rail = new Map<string, RailEntry>()
  private nodes = new Map<string, PairingNode>()
  private ids: string[] = []
  private focusId: string | null = null
  private focusIndex = 0
  private view: View = { kind: 'loading' }
  private visuals: Record<string, BoardVisual> = {}
  private unclaimed: PairingSession[] = []

  private rig = new CameraRig(POSES.list)
  /** Claimed device whose NodeMCU still has to drop in, once its board is on the rail. */
  private pendingDrop: string | null = null
  private camT = new Tween(1, CAMERA_MS, easeInOutCubic)
  private insets: Insets = { left: 0, right: 0, top: 0, bottom: 0 }
  /** Free-width aspect each pose was framed for (see framingScale). */
  private refAspect = LIST_REF_ASPECT

  private labels: CSS2DRenderer
  private labelObjects: CSS2DObject[] = []
  private raycaster = new THREE.Raycaster()
  private cleanups: (() => void)[] = []

  constructor(
    private readonly stage: Stage,
    private readonly template: BoardTemplate,
    private opts: { reducedMotion: boolean },
  ) {
    const canvas = stage.renderer.domElement
    this.labels = new CSS2DRenderer()
    const el = this.labels.domElement
    el.className = 'scene-labels'
    canvas.parentElement?.appendChild(el)

    this.applyCamera(1)
    this.cleanups.push(
      stage.addTicker(this.tick),
      stage.addAfterRender(() => this.labels.render(stage.scene, stage.camera)),
      stage.onResize((w, h) => {
        this.labels.setSize(w, h)
        this.applyInsets(w, h)
      }),
    )
  }

  setReducedMotion(r: boolean): void {
    this.opts = { ...this.opts, reducedMotion: r }
    if (r) this.setPointerCentred()
  }

  private setPointerCentred() {
    Object.assign(this.parallax, { x: 0, y: 0, tx: 0, ty: 0 })
    this.applyCamera(this.rig.progress)
    this.stage.requestRender()
  }

  /** Keep the scene centred in the part of the canvas not covered by DOM panels (px). */
  setInsets(insets: Insets): void {
    this.insets = insets
    const c = this.stage.renderer.domElement
    this.applyInsets(c.clientWidth || 1, c.clientHeight || 1)
    this.stage.requestRender()
  }

  /** Create and dispose boards so the rail window matches the device list, then apply visuals. */
  sync(devices: Device[], visuals: Record<string, BoardVisual>, unclaimed: PairingSession[]): void {
    this.ids = devices.map((d) => d.id)
    this.visuals = visuals
    this.unclaimed = unclaimed
    this.focusIndex = clampFocus(this.ids, this.focusId, this.focusIndex)
    this.focusId = this.focusIndex >= 0 ? this.ids[this.focusIndex]! : null
    this.layout()
  }

  go(view: View): void {
    const prev = this.view
    this.view = view
    if (view.kind === 'list' && view.focusId !== null) this.setFocus(view.focusId)
    if (view.kind === 'detail') this.setFocus(view.id)
    this.layout()

    const pose = view.kind === 'detail' ? POSES.detail : view.kind === 'pairing' ? POSES.pairing : POSES.list
    this.refAspect = view.kind === 'detail' ? REF_ASPECT : LIST_REF_ASPECT
    const c = this.stage.renderer.domElement
    const distance = framingScale(c.clientWidth || 1, c.clientHeight || 1, this.insets, this.refAspect)
    // a re-resolved identical view (every SSE update re-creates it) must not restart the flight
    if (sameView(prev, view)) {
      if (distance !== this.rig.distance) this.rig.distance = distance
      this.applyCamera(this.rig.progress)
      this.stage.requestRender()
      return
    }
    this.moveCamera(pose, distance)
  }

  focused(): string | null {
    return this.focusId
  }

  /**
   * Load intro: the studio lights strike, every part settles onto its board, then the lamps that
   * are on light up one by one as power reaches them.
   */
  playAssembly(): Promise<void> {
    if (this.opts.reducedMotion) {
      this.stage.setHouseLights(1)
      return Promise.resolve()
    }
    const start = performance.now()
    this.stage.setHouseLights(0)
    const stop = this.stage.addTicker((now) => {
      const t = now - start
      this.stage.setHouseLights(houseLights(t))
      if (t < HOUSE_MS) return true
      stop()
      return false
    })
    let i = 0
    for (const e of this.rail.values()) {
      e.board.setExplode(1.6, 0)
      e.board.setExplode(this.view.kind === 'detail' ? 1 : 0, ASSEMBLY_MS)
      e.board.ignite(IGNITE_FIRST_MS + IGNITE_STAGGER_MS * i++)
    }
    return new Promise((r) => setTimeout(r, ASSEMBLY_MS))
  }

  /** A claimed ESP becomes a board: focus it and drop its NodeMCU into the socket. */
  playClaimDrop(deviceId: string): void {
    // a claim usually lands while the pairing view (no rail) is still up: drop once the board exists
    this.pendingDrop = deviceId
    this.setFocus(deviceId)
    this.layout()
  }

  /** Device id of the board under a canvas point, if any. */
  pick(clientX: number, clientY: number): string | null {
    const rect = this.stage.renderer.domElement.getBoundingClientRect()
    const ndc = new THREE.Vector2(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    )
    this.raycaster.setFromCamera(ndc, this.stage.camera)
    const roots = [...this.rail.values()].map((e) => e.board.root)
    const hit = this.raycaster.intersectObjects(roots, true)[0]
    return (hit?.object.userData.deviceId as string | undefined) ?? null
  }

  dispose(): void {
    for (const c of this.cleanups) c()
    for (const e of this.rail.values()) e.board.dispose()
    for (const n of this.nodes.values()) n.dispose()
    this.rail.clear()
    this.nodes.clear()
    this.labels.domElement.remove()
  }

  private setFocus(id: string) {
    const i = this.ids.indexOf(id)
    if (i === -1) return
    this.focusIndex = i
    this.focusId = id
  }

  private layout() {
    const now = performance.now()
    const pairing = this.view.kind === 'pairing'
    const window = pairing ? [] : railWindow(this.ids, Math.max(0, this.focusIndex))
    const wanted = new Set(window.map((w) => w.id))

    for (const [id, e] of this.rail) {
      if (!wanted.has(id)) {
        e.board.dispose()
        this.rail.delete(id)
      }
    }

    const ms = this.opts.reducedMotion ? 0 : RAIL_MS
    for (const { id, slot } of window) {
      let e = this.rail.get(id)
      const x = slot * RAIL_STEP_X
      const z = Math.abs(slot) * RAIL_STEP_Z
      const s = 1 - RAIL_SCALE_STEP * Math.abs(slot)
      if (!e) {
        const board = new BoardInstance(this.template, this.stage, id)
        this.stage.scene.add(board.root)
        e = { board, x: new Tween(x, ms), z: new Tween(z, ms), s: new Tween(s, ms) }
        this.rail.set(id, e)
      }
      e.x.to(x, now)
      e.z.to(z, now)
      e.s.to(s, now)
      const v = this.visuals[id]
      if (v) e.board.apply(v, { reducedMotion: this.opts.reducedMotion })
      const isFocus = slot === 0
      e.board.setDim(isFocus ? 0 : 1)
      e.board.setLightsEnabled(isFocus)
      e.board.setExplode(isFocus && this.view.kind === 'detail' ? 1 : 0)
      if (this.pendingDrop === id) {
        this.pendingDrop = null
        e.board.dropModule()
      }
    }

    this.syncPairingNodes(pairing)
    this.syncLabels()
    this.stage.requestRender()
  }

  private syncPairingNodes(show: boolean) {
    const sessions = show ? this.unclaimed : []
    const macs = new Set(sessions.map((s) => s.mac))
    for (const [mac, n] of this.nodes) {
      if (!macs.has(mac)) {
        n.dispose()
        this.nodes.delete(mac)
      }
    }
    const now = Date.now()
    sessions.forEach((s, i) => {
      let n = this.nodes.get(s.mac)
      if (!n) {
        n = new PairingNode(this.template, this.stage, s.mac)
        this.stage.scene.add(n.root)
        this.nodes.set(s.mac, n)
      }
      n.root.position.set((i - (sessions.length - 1) / 2) * PAIR_SPACING, 0, 0)
      n.setStale(now - new Date(s.lastSeenAt).getTime() > PAIR_STALE_MS)
    })
  }

  private syncLabels() {
    for (const l of this.labelObjects) l.removeFromParent()
    this.labelObjects = []
    if (this.view.kind !== 'detail' || !this.focusId) return
    const board = this.rail.get(this.focusId)?.board
    if (!board) return
    const names: Record<string, string> = { K1: 'K1 relay หลอด 1', K2: 'K2 relay หลอด 2', U1: 'U1 NodeMCU', J5: 'J5 OLED' }
    for (const [ref, anchor] of Object.entries(board.anchors)) {
      if (!anchor) continue
      const el = document.createElement('div')
      el.className = 'scene-label'
      el.textContent = names[ref] ?? ref
      const obj = new CSS2DObject(el)
      obj.position.set(0, 0.022, 0)
      anchor.add(obj)
      this.labelObjects.push(obj)
    }
  }

  private moveCamera(pose: Pose, distance: number) {
    if (this.opts.reducedMotion) {
      // cut with a short crossfade instead of flying
      const canvas = this.stage.renderer.domElement
      canvas.style.transition = `opacity ${CROSSFADE_MS / 2}ms linear`
      canvas.style.opacity = '0'
      setTimeout(() => {
        this.rig.cut(pose, distance)
        this.camT = new Tween(1, 0)
        this.applyCamera(1)
        this.stage.requestRender()
        canvas.style.opacity = '1'
      }, CROSSFADE_MS / 2)
      return
    }
    this.rig.start(pose, distance)
    this.camT = new Tween(0, CAMERA_MS, easeInOutCubic)
    this.camT.to(1, performance.now())
    this.stage.requestRender()
  }

  private applyCamera(t: number) {
    const cam = this.stage.camera
    const { pos, target } = this.rig.at(t)
    const reach = pos.distanceTo(target)
    // parallax: the camera drifts a little towards the pointer, scaled to how far it stands back
    cam.position.set(
      pos.x + this.parallax.x * PARALLAX * reach,
      pos.y - this.parallax.y * PARALLAX * 0.6 * reach,
      pos.z,
    )
    cam.lookAt(target)
    this.stage.setDepthOfField(cam.position.distanceTo(target), this.view.kind === 'detail' ? 0.15 : 1)
  }

  private parallax = { x: 0, y: 0, tx: 0, ty: 0 }
  private lastTick = 0

  /** Pointer position over the canvas, -1..1 on each axis (mouse only; touch would fight the swipe). */
  setPointer(nx: number, ny: number): void {
    if (this.opts.reducedMotion) return
    this.parallax.tx = Math.max(-1, Math.min(1, nx))
    this.parallax.ty = Math.max(-1, Math.min(1, ny))
    this.stage.requestRender()
  }

  private applyInsets(w: number, h: number) {
    const { left, right, top, bottom } = this.insets
    const cam = this.stage.camera
    if (!left && !right && !top && !bottom) cam.clearViewOffset()
    else cam.setViewOffset(w, h, -(left - right) / 2, -(top - bottom) / 2, w, h)
    cam.updateProjectionMatrix()
    this.rig.distance = framingScale(w, h, this.insets, this.refAspect)
    this.applyCamera(this.rig.progress)
  }

  private tick = (now: number): boolean => {
    let busy = false
    const dt = this.lastTick ? Math.min(0.1, (now - this.lastTick) / 1000) : 0.016
    this.lastTick = now
    const p = this.parallax
    const k = Math.min(1, dt * 5)
    p.x += (p.tx - p.x) * k
    p.y += (p.ty - p.y) * k
    if (Math.abs(p.tx - p.x) > 1e-4 || Math.abs(p.ty - p.y) > 1e-4) busy = true
    else this.lastTick = 0
    const t = this.camT.sample(now)
    busy ||= this.camT.active
    this.applyCamera(t)
    for (const e of this.rail.values()) {
      const x = e.x.sample(now)
      const z = e.z.sample(now)
      const s = e.s.sample(now)
      busy ||= e.x.active || e.z.active || e.s.active
      e.board.root.position.set(x, 0, z)
      e.board.root.scale.setScalar(s)
    }
    return busy
  }
}
