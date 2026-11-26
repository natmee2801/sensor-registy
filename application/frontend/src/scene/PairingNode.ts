import * as THREE from 'three'
import { buildNodeMcu, moduleMaterials, type BoardTemplate } from './boardModel'
import type { Stage } from './Stage'
import { Tween } from './tween'

const PULSE_MS = 1400

/** A bare NodeMCU announcing itself over pair/hello: blue LED pulsing until it is claimed. */
export class PairingNode {
  readonly root = new THREE.Group()
  private led: THREE.MeshStandardMaterial
  private mats: ReturnType<typeof moduleMaterials>
  private stale = false
  private fade = new Tween(0, 500)
  private removeTicker: () => void

  constructor(
    template: BoardTemplate,
    private readonly stage: Stage,
    readonly mac: string,
  ) {
    this.mats = moduleMaterials()
    for (const m of Object.values(this.mats)) m.transparent = true
    const { group, led } = buildNodeMcu(template.layout, this.mats)
    // the builder places the module on the board; here it stands alone at the origin
    group.position.set(0, 0, 0)
    this.root.add(group)
    this.led = led
    this.root.userData.pairingMac = mac
    this.removeTicker = stage.addTicker(this.tick)
  }

  /** No hello for a while: stop pulsing and fade the module. */
  setStale(stale: boolean): void {
    if (stale === this.stale) return
    this.stale = stale
    this.fade.to(stale ? 1 : 0, performance.now())
    this.stage.requestRender()
  }

  dispose(): void {
    this.removeTicker()
    this.root.removeFromParent()
    this.root.traverse((o) => (o as THREE.Mesh).geometry?.dispose())
    for (const m of Object.values(this.mats)) m.dispose()
    this.led.dispose()
  }

  private tick = (now: number): boolean => {
    const f = this.fade.sample(now)
    for (const m of Object.values(this.mats)) m.opacity = 1 - 0.6 * f
    if (this.stale) {
      this.led.emissiveIntensity = 0
      return this.fade.active
    }
    this.led.emissiveIntensity = 0.3 + 3.2 * (0.5 + 0.5 * Math.sin((now / PULSE_MS) * Math.PI * 2))
    return true
  }
}
