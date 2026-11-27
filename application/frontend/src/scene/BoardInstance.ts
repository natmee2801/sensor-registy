import * as THREE from 'three'
import { buildBoard, DEAD_BOARD, type BoardParts, type BoardTemplate, type BulbParts } from './boardModel'
import { IGNITE_MS, igniteLevel, SURGE_MS, surgeFront } from './surge'
import { createOledTexture, drawOled, type OledTexture } from './oledTexture'
import type { Stage } from './Stage'
import { Tween } from './tween'
import type { BoardVisual } from './types'

const BULB_MS = 420
const DEAD_MS = 600
const EXPLODE_MS = 900
const CLICK_MS = 90
const CLICK_DEPTH = 0.0012 // 1.2 mm: the smallest dip still visible at the rail pose
const LIGHT_ON = 0.12
const FILAMENT_ON = 5
const GLASS_ON = 0.18
const SPRITE_ON = 0.6
const BLINK_PERIOD_MS = 250 // 4 Hz
const DROP_FROM = 0.06
const DROP_MS = 900
const LAMP_GAP_MS = 140

const easeOutBounce = (t: number) => {
  const n = 7.5625
  const d = 2.75
  if (t < 1 / d) return n * t * t
  if (t < 2 / d) return n * (t -= 1.5 / d) * t + 0.75
  if (t < 2.5 / d) return n * (t -= 2.25 / d) * t + 0.9375
  return n * (t -= 2.625 / d) * t + 0.984375
}

type Out = 'out1' | 'out2'

/** One live board in the scene. Feed it BoardVisuals; it animates towards them. */
export class BoardInstance {
  readonly root: THREE.Group
  readonly id: string
  private parts: BoardParts
  private oled: OledTexture
  private visual: BoardVisual | null = null
  private reducedMotion = false
  private lightsEnabled = true
  private bulb = { out1: new Tween(0, BULB_MS), out2: new Tween(0, BULB_MS) }
  private dead = new Tween(0, DEAD_MS)
  private explode = new Tween(0, EXPLODE_MS)
  private dim = new Tween(0, 500)
  private drop = new Tween(0, DROP_MS)
  private clickAt: Record<Out, number> = { out1: -1, out2: -1 }
  /** when current started running up each cable (may be in the future), -1 = none */
  private surgeAt: Record<Out, number> = { out1: -1, out2: -1 }
  private removeTicker: () => void
  private removeTierListener: () => void

  constructor(
    template: BoardTemplate,
    private readonly stage: Stage,
    id: string,
  ) {
    this.id = id
    this.parts = buildBoard(template)
    this.root = this.parts.root
    this.root.userData.deviceId = id
    this.root.traverse((o) => (o.userData.deviceId = id))

    this.oled = createOledTexture()
    const screenMat = this.parts.screen.material as THREE.MeshBasicMaterial
    screenMat.map = this.oled.texture
    screenMat.needsUpdate = true

    this.applyTier(stage.tier)
    this.removeTierListener = stage.onTierChange((t) => this.applyTier(t))
    this.removeTicker = stage.addTicker(this.tick)
  }

  apply(v: BoardVisual, opts: { reducedMotion: boolean }): void {
    const prev = this.visual
    this.visual = v
    this.setReducedMotion(opts.reducedMotion)
    const now = performance.now()
    for (const o of ['out1', 'out2'] as const) {
      const on = v.bulbs[o]
      this.bulb[o].to(on ? 1 : 0, now)
      if (prev && prev.bulbs[o] !== on && !this.reducedMotion) this.clickAt[o] = now
      // switched on: the current runs up the cable and the lamp strikes when it arrives
      if (prev && !prev.bulbs[o] && on && !this.reducedMotion) this.surgeAt[o] = now
      if (!on) this.surgeAt[o] = -1
    }
    this.dead.to(v.online ? 0 : 1, now)
    if (!prev || prev.oled.on !== v.oled.on || prev.oled.lines.join('\n') !== v.oled.lines.join('\n')) {
      drawOled(this.oled, v.oled)
    }
    this.stage.requestRender()
  }

  /** 0 = assembled, 1 = exploded view; values above 1 are used by the load assembly. */
  setExplode(amount: number, durationMs?: number): void {
    const t = durationMs === undefined ? this.explode : new Tween(this.explode.value, durationMs)
    if (t !== this.explode) this.explode = t
    this.explode.to(amount, performance.now())
    this.stage.requestRender()
  }

  /** Dim a board that is not in focus on the rail (0 = full, 1 = dimmed). */
  setDim(amount: number): void {
    this.dim.to(amount, performance.now())
    this.stage.requestRender()
  }

  /** Only the focused board carries real point lights; neighbours glow with sprites. */
  setLightsEnabled(on: boolean): void {
    this.lightsEnabled = on
    this.applyTier(this.stage.tier)
    this.stage.requestRender()
  }

  dispose(): void {
    this.removeTicker()
    this.removeTierListener()
    this.root.removeFromParent()
    this.oled.texture.dispose()
    const seen = new Set<THREE.Material>()
    this.root.traverse((o) => {
      const mesh = o as THREE.Mesh
      if (!mesh.material) return
      for (const m of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        if (!seen.has(m)) {
          seen.add(m)
          m.dispose()
        }
      }
    })
    // procedural geometries are per instance; the KiCad meshes are shared with the template
    const shared = new Set<THREE.BufferGeometry>()
    this.parts.pcb.traverse((o) => {
      const g = (o as THREE.Mesh).geometry
      if (g) shared.add(g)
    })
    this.root.traverse((o) => {
      const g = (o as THREE.Mesh).geometry
      if (g && !shared.has(g)) g.dispose()
    })
  }

  /** Claim moment: the NodeMCU drops from above into its socket. */
  dropModule(): void {
    if (this.reducedMotion) return
    this.drop = new Tween(DROP_FROM, DROP_MS, easeOutBounce)
    this.drop.to(0, performance.now())
    this.stage.requestRender()
  }

  /**
   * Strike the lamps that are on, as if power just arrived, after `delayMs`. The lamps stay dark
   * until then (the load intro calls this while the studio lights are still coming up).
   */
  ignite(delayMs: number): void {
    if (this.reducedMotion || !this.visual) return
    const at = performance.now() + delayMs
    // the second lamp a beat behind the first, like two switches thrown in turn
    if (this.visual.bulbs.out1) this.surgeAt.out1 = at
    if (this.visual.bulbs.out2) this.surgeAt.out2 = at + LAMP_GAP_MS
    this.stage.requestRender()
  }

  /** Objects to hang the detail-view leader labels on. */
  get anchors() {
    return this.parts.anchors
  }

  private setReducedMotion(r: boolean) {
    if (r === this.reducedMotion) return
    this.reducedMotion = r
    const d = (ms: number) => (r ? 0 : ms)
    this.bulb = { out1: new Tween(this.bulb.out1.value, d(BULB_MS)), out2: new Tween(this.bulb.out2.value, d(BULB_MS)) }
    this.dead = new Tween(this.dead.value, d(DEAD_MS))
    this.explode = new Tween(this.explode.value, d(EXPLODE_MS))
    this.dim = new Tween(this.dim.value, d(500))
  }

  private applyTier(tier: string) {
    for (const b of [this.parts.bulbs.out1, this.parts.bulbs.out2]) {
      b.light.visible = tier === 'high' && this.lightsEnabled
      b.sprite.visible = tier !== 'high' || !this.lightsEnabled
    }
  }

  private tick = (now: number): boolean => {
    let busy = false
    const v = this.visual
    // relay dips are added in the explode pass below, which owns every part's y
    const click = new Map<THREE.Object3D, number>()

    for (const o of ['out1', 'out2'] as const) {
      let lamp = this.bulb[o].sample(now)
      busy ||= this.bulb[o].active
      const cable = this.parts.cables[o]
      if (this.surgeAt[o] >= 0) {
        const t = now - this.surgeAt[o]
        lamp = igniteLevel(t)
        cable.front.value = surgeFront(t)
        // the pulse fades out once it has delivered the power to the lamp
        cable.glow.value = t < 0 ? 0 : t < SURGE_MS ? 1 : Math.max(0, 1 - (t - SURGE_MS) / (IGNITE_MS * 0.5))
        busy = true
        if (t >= SURGE_MS + IGNITE_MS) {
          this.surgeAt[o] = -1
          cable.glow.value = 0
        }
      } else cable.glow.value = 0
      const level = lamp * (1 - 0.55 * this.dim.value)
      this.paintBulb(this.parts.bulbs[o], level)

      const relay = this.parts.relays[o]
      if (relay) {
        const t = this.clickAt[o] < 0 ? 1 : (now - this.clickAt[o]) / CLICK_MS
        if (t < 1) click.set(relay, -Math.sin(Math.PI * t) * CLICK_DEPTH)
        if (t < 1) busy = true
        else this.clickAt[o] = -1
      }
    }

    const dead = this.dead.sample(now)
    const dim = this.dim.sample(now)
    busy ||= this.dead.active || this.dim.active
    const towardsDead = dead * 0.7
    const darken = 1 - 0.45 * dim
    for (const { mat, base } of this.parts.tintables) {
      mat.color.copy(base).lerp(DEAD_BOARD, towardsDead).multiplyScalar(darken)
    }
    ;(this.parts.screen.material as THREE.MeshBasicMaterial).color.setScalar((1 - dead) * darken)

    const ex = this.explode.sample(now)
    busy ||= this.explode.active
    const drop = this.drop.sample(now)
    busy ||= this.drop.active
    for (const e of this.parts.explodables) {
      e.obj.position.y =
        e.restY + e.lift * ex + (e.obj === this.parts.module.obj ? drop : 0) + (click.get(e.obj) ?? 0)
    }

    // NodeMCU LED: blinks while a command from this tab is in flight, steady glow when online
    const led = this.parts.led
    if (v?.pending) {
      led.emissiveIntensity = Math.floor(now / (BLINK_PERIOD_MS / 2)) % 2 === 0 ? 4 : 0.15
      busy = true
    } else {
      led.emissiveIntensity = v?.online ? 0.5 : 0
    }

    return busy
  }

  private paintBulb(b: BulbParts, level: number) {
    b.light.intensity = LIGHT_ON * level
    b.filament.emissiveIntensity = FILAMENT_ON * level
    b.glass.emissiveIntensity = GLASS_ON * level
    b.glass.opacity = 0.22 + 0.2 * level
    ;(b.sprite.material as THREE.SpriteMaterial).opacity = SPRITE_ON * level
  }
}
