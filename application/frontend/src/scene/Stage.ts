import * as THREE from 'three'
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js'
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js'
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js'
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js'
import { BokehPass } from 'three/examples/jsm/postprocessing/BokehPass.js'
import { ShaderPass } from 'three/examples/jsm/postprocessing/ShaderPass.js'
import { LensGradeShader } from './lensGrade'
import { Studio } from './studio'
import { QualityGovernor, type Tier } from './quality'

export const SOLDERMASK = new THREE.Color('#0F2A20')

/** A ticker runs every frame while it returns true; returning false lets the loop go idle. */
export type Ticker = (nowMs: number) => boolean

const HEMI = 0.35
const RIM = 0.7

/** How long a lost WebGL context gets to come back before the static image takes over. */
const RESTORE_TIMEOUT_MS = 3000

/**
 * Owns the renderer, camera and frame loop. Renders on demand: nothing is drawn while
 * no ticker is busy and nobody asked for a frame, so an idle page costs no GPU time.
 */
export class Stage {
  readonly scene = new THREE.Scene()
  readonly camera = new THREE.PerspectiveCamera(32, 1, 0.005, 20)
  readonly renderer: THREE.WebGLRenderer
  readonly governor: QualityGovernor

  private composer: EffectComposer | null = null
  private bloom: UnrealBloomPass | null = null
  private bokeh: BokehPass | null = null
  private grade: ShaderPass | null = null
  private hemi: THREE.HemisphereLight
  private rim: THREE.DirectionalLight
  private dof = { focus: 0.35, strength: 1 }
  readonly studio: Studio
  /** the tier the renderer is currently configured for */
  private applied: Tier = 'high'
  private tickers = new Set<Ticker>()
  private tierListeners = new Set<(t: Tier) => void>()
  private restoreTimer = 0
  private afterRender = new Set<() => void>()
  private resizeListeners = new Set<(w: number, h: number) => void>()
  private frameHandle = 0
  private wantsFrame = false
  private lastFrameMs = 0
  private hidden = document.visibilityState === 'hidden'
  private resizeObserver: ResizeObserver
  /** counts frames actually rendered; read by the scene lab to prove the loop idles */
  renders = 0

  constructor(
    private readonly canvas: HTMLCanvasElement,
    tier: Tier,
  ) {
    this.governor = new QualityGovernor(tier)
    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: true,
      powerPreference: 'high-performance',
    })
    this.renderer.outputColorSpace = THREE.SRGBColorSpace
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 0.95

    this.studio = new Studio(this.scene, this.renderer)
    // fill and a cool rim so a board with both lamps off still reads against the backdrop
    this.hemi = new THREE.HemisphereLight('#C9C2A0', '#0F2A20', HEMI)
    this.scene.add(this.hemi)
    // from behind and low, so it edges the parts without a specular streak on the floor
    this.rim = new THREE.DirectionalLight('#b9d3ff', RIM)
    this.rim.position.set(-0.2, 0.18, -0.7)
    this.scene.add(this.rim)

    this.applyTier(tier)

    canvas.addEventListener('webglcontextlost', this.onContextLost)
    canvas.addEventListener('webglcontextrestored', this.onContextRestored)
    document.addEventListener('visibilitychange', this.onVisibility)
    this.resizeObserver = new ResizeObserver(() => this.resize())
    this.resizeObserver.observe(canvas)
    this.resize()
  }

  get tier(): Tier {
    return this.governor.tier
  }

  requestRender(): void {
    this.wantsFrame = true
    this.schedule()
  }

  addTicker(fn: Ticker): () => void {
    this.tickers.add(fn)
    this.requestRender()
    return () => {
      this.tickers.delete(fn)
    }
  }

  /** Runs after every rendered frame (overlay renderers such as CSS2D labels). */
  addAfterRender(fn: () => void): () => void {
    this.afterRender.add(fn)
    return () => this.afterRender.delete(fn)
  }

  onResize(cb: (w: number, h: number) => void): () => void {
    this.resizeListeners.add(cb)
    cb(this.canvas.clientWidth || 1, this.canvas.clientHeight || 1)
    return () => this.resizeListeners.delete(cb)
  }

  onTierChange(cb: (t: Tier) => void): () => void {
    this.tierListeners.add(cb)
    return () => this.tierListeners.delete(cb)
  }

  setTier(t: Tier): void {
    if (t === this.applied) return
    this.governor.set(t)
    this.applyTier(t)
    for (const cb of this.tierListeners) cb(t)
    this.requestRender()
  }

  /**
   * Depth of field: keep `focus` metres from the camera sharp. `strength` 0..1 scales the blur
   * (the rail wants soft neighbours; the close-up detail view wants almost none).
   */
  setDepthOfField(focus: number, strength: number): void {
    this.dof = { focus, strength }
    if (!this.bokeh) return
    const u = this.bokeh.uniforms as Record<string, THREE.IUniform<number>>
    u.focus!.value = focus
    u.aperture!.value = 0.09 * strength
  }

  /**
   * Studio light level, 0 (black stage) to 1. Only the load intro moves it; the lamps on the
   * boards are not studio lights and stay as they are.
   */
  setHouseLights(level: number): void {
    this.hemi.intensity = HEMI * level
    this.rim.intensity = RIM * level
    this.studio.setLevel(level)
    this.requestRender()
  }

  dispose(): void {
    clearTimeout(this.restoreTimer)
    this.studio.dispose()
    cancelAnimationFrame(this.frameHandle)
    this.resizeObserver.disconnect()
    this.canvas.removeEventListener('webglcontextlost', this.onContextLost)
    this.canvas.removeEventListener('webglcontextrestored', this.onContextRestored)
    document.removeEventListener('visibilitychange', this.onVisibility)
    this.composer?.dispose()
    this.renderer.dispose()
    this.tickers.clear()
    this.tierListeners.clear()
    this.afterRender.clear()
    this.resizeListeners.clear()
  }

  private applyTier(t: Tier) {
    this.applied = t
    const dprCap = t === 'high' ? 2 : 1
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, dprCap))
    this.composer?.dispose()
    this.composer = null
    this.bloom = null
    this.bokeh = null
    this.grade = null
    this.studio.setTier(t, this.renderer)
    if (t === 'high') {
      // MSAA on the composer's target: without it the post-processed image loses antialiasing
      const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 })
      const composer = new EffectComposer(this.renderer, target)
      composer.addPass(new RenderPass(this.scene, this.camera))
      this.bokeh = new BokehPass(this.scene, this.camera, { focus: this.dof.focus, aperture: 0, maxblur: 0.006 })
      composer.addPass(this.bokeh)
      this.setDepthOfField(this.dof.focus, this.dof.strength)
      this.bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.5, 0.45, 0.95)
      composer.addPass(this.bloom)
      composer.addPass(new OutputPass())
      // after the output transform: vignette, edge fringing and grain are display-space effects
      this.grade = new ShaderPass(LensGradeShader)
      composer.addPass(this.grade)
      this.composer = composer
    }
    this.resize()
  }

  private resize() {
    const w = this.canvas.clientWidth || 1
    const h = this.canvas.clientHeight || 1
    this.renderer.setSize(w, h, false)
    this.composer?.setSize(w, h)
    this.bloom?.setSize(w, h)
    const dpr = this.renderer.getPixelRatio()
    this.grade?.uniforms.resolution!.value.set(w * dpr, h * dpr)
    this.studio.setSize(w * dpr, h * dpr)
    this.camera.aspect = w / h
    this.camera.updateProjectionMatrix()
    for (const cb of this.resizeListeners ?? []) cb(w, h)
    this.requestRender()
  }

  private schedule() {
    if (this.frameHandle || this.hidden) return
    this.frameHandle = requestAnimationFrame(this.frame)
  }

  private frame = (now: number) => {
    this.frameHandle = 0
    let busy = false
    for (const t of this.tickers) if (t(now)) busy = true

    if (this.lastFrameMs && busy) {
      const before = this.governor.tier
      const after = this.governor.frame(now - this.lastFrameMs)
      if (after !== before) this.setTier(after)
    }
    this.lastFrameMs = busy ? now : 0

    if (this.composer) this.composer.render()
    else this.renderer.render(this.scene, this.camera)
    for (const fn of this.afterRender) fn()
    this.renders++

    this.wantsFrame = false
    if (busy) this.schedule()
  }

  private onContextLost = (e: Event) => {
    e.preventDefault()
    cancelAnimationFrame(this.frameHandle)
    this.frameHandle = 0
    const t = this.governor.contextLost()
    if (t === 'off') return this.goOff()
    // browsers may never restore (mobile Safari, GPU reset): give it a moment, then fall back
    clearTimeout(this.restoreTimer)
    this.restoreTimer = window.setTimeout(() => {
      this.governor.contextRestoreFailed()
      this.goOff()
    }, RESTORE_TIMEOUT_MS)
  }

  private goOff() {
    for (const cb of this.tierListeners) cb('off')
  }

  private onContextRestored = () => {
    clearTimeout(this.restoreTimer)
    this.applyTier(this.governor.tier)
    this.requestRender()
  }

  private onVisibility = () => {
    this.hidden = document.visibilityState === 'hidden'
    if (!this.hidden && this.wantsFrame) this.schedule()
    if (!this.hidden) this.requestRender()
  }
}
