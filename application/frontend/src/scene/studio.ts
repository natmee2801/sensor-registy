import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import type { Tier } from './quality'

/** Just under the PCB's lowest point (the board root sits at y = 0, its underside at -2.4 mm). */
export const FLOOR_Y = -0.0026

const BACKDROP_CENTER = '#14302a'
const BACKDROP_EDGE = '#050f0b'
const FLOOR_RADIUS = 1.2
export const FOG_COLOR = new THREE.Color('#081812')

/**
 * Product-shot surroundings: a soft environment for reflections, one warm key light from above
 * that pools on a glossy floor, and a vignetted backdrop. Everything here is static, so it costs
 * nothing while the stage idles; shadows switch on only on the high tier.
 */
export class Studio {
  readonly key: THREE.SpotLight
  private floor: THREE.Mesh
  private env: THREE.Texture
  private backdrop: THREE.CanvasTexture
  private pool: THREE.CanvasTexture

  constructor(
    private readonly scene: THREE.Scene,
    renderer: THREE.WebGLRenderer,
  ) {
    const pmrem = new THREE.PMREMGenerator(renderer)
    const room = new RoomEnvironment()
    this.env = pmrem.fromScene(room, 0.04).texture
    room.traverse((o) => {
      const m = o as THREE.Mesh
      if (m.isMesh) {
        m.geometry.dispose()
        ;(m.material as THREE.Material).dispose()
      }
    })
    pmrem.dispose()
    scene.environment = this.env
    scene.environmentIntensity = 0.1

    this.backdrop = backdropTexture()
    scene.background = this.backdrop
    scene.fog = new THREE.Fog(FOG_COLOR, 0.38, 1.15)

    this.floor = new THREE.Mesh(
      new THREE.CircleGeometry(FLOOR_RADIUS, 96),
      // diffuse only (any specular picked up the cool rim light as a grey-blue streak), with the
      // pool of light painted in, so the floor falls off into the dark however the lights add up
      new THREE.MeshLambertMaterial({ map: (this.pool = poolTexture()) }),
    )
    this.floor.rotation.x = -Math.PI / 2
    this.floor.position.y = FLOOR_Y
    this.floor.receiveShadow = true
    this.floor.name = 'studio-floor'
    scene.add(this.floor)

    // the focused board always sits at the origin (the rail moves the boards, not the light)
    this.key = new THREE.SpotLight('#fff1dc', 0.9, 0, 0.3, 0.85, 0)
    this.key.position.set(0.1, 0.62, 0.32)
    this.key.target.position.set(0, 0, -0.005)
    const sh = this.key.shadow
    sh.mapSize.set(1024, 1024)
    sh.camera.near = 0.3
    sh.camera.far = 1.1
    sh.bias = -0.0002
    sh.normalBias = 0.0004
    sh.radius = 4
    scene.add(this.key, this.key.target)
  }

  setTier(t: Tier, renderer: THREE.WebGLRenderer): void {
    const shadows = t === 'high'
    renderer.shadowMap.enabled = shadows
    renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.key.castShadow = shadows
    // materials compile their shadow variant lazily; force a recompile when the switch flips
    this.scene.traverse((o) => {
      const m = (o as THREE.Mesh).material
      if (!m) return
      for (const mat of Array.isArray(m) ? m : [m]) mat.needsUpdate = true
    })
  }

  dispose(): void {
    this.floor.geometry.dispose()
    ;(this.floor.material as THREE.Material).dispose()
    this.env.dispose()
    this.backdrop.dispose()
    this.pool.dispose()
    this.scene.remove(this.floor, this.key, this.key.target)
    this.scene.environment = null
  }
}

function backdropTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = c.height = 512
  const g = c.getContext('2d')!
  const grad = g.createRadialGradient(256, 210, 20, 256, 256, 360)
  grad.addColorStop(0, BACKDROP_CENTER)
  grad.addColorStop(1, BACKDROP_EDGE)
  g.fillStyle = grad
  g.fillRect(0, 0, 512, 512)
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}

/** Radial falloff for the floor: lit under the rail, dark by the edge of the frame. */
function poolTexture(): THREE.CanvasTexture {
  const c = document.createElement('canvas')
  c.width = c.height = 512
  const g = c.getContext('2d')!
  // the board is at the centre; 0.06 of the radius ≈ 7 cm, 0.4 ≈ 48 cm
  const grad = g.createRadialGradient(256, 256, 0, 256, 256, 256)
  grad.addColorStop(0, '#3a554b')
  grad.addColorStop(0.08, '#2b443b')
  grad.addColorStop(0.22, '#142621')
  grad.addColorStop(0.45, '#08150f')
  grad.addColorStop(1, '#050d0a')
  g.fillStyle = grad
  g.fillRect(0, 0, 512, 512)
  const tex = new THREE.CanvasTexture(c)
  tex.colorSpace = THREE.SRGBColorSpace
  return tex
}
