import * as THREE from 'three'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { Reflector } from 'three/examples/jsm/objects/Reflector.js'
import type { Tier } from './quality'

/** Just under the PCB's lowest point (the board root sits at y = 0, its underside at -2.4 mm). */
export const FLOOR_Y = -0.0026

const BACKDROP_CENTER = '#14302a'
const BACKDROP_EDGE = '#050f0b'
const FLOOR_RADIUS = 1.2
export const FOG_COLOR = new THREE.Color('#081812')
const KEY = 0.9
const ENV = 0.1
/** reflection target size relative to the canvas: it is blurred anyway */
const REFLECT_SCALE = 0.5
const REFLECT_STRENGTH = 0.32

/**
 * A glossy floor: the mirrored scene, softened and faded out with distance from the board,
 * added on top of the lit floor (so the floor still catches the lamps and the shadows).
 */
const GlossShader = {
  name: 'GlossFloor',
  uniforms: {
    color: { value: null },
    tDiffuse: { value: null },
    textureMatrix: { value: null },
    texel: { value: new THREE.Vector2(1 / 512, 1 / 512) },
    strength: { value: REFLECT_STRENGTH },
  },
  vertexShader: /* glsl */ `
    uniform mat4 textureMatrix;
    varying vec4 vProj;
    varying vec2 vLocal;
    void main() {
      vProj = textureMatrix * vec4(position, 1.0);
      vLocal = position.xy;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }`,
  fragmentShader: /* glsl */ `
    uniform sampler2D tDiffuse;
    uniform vec2 texel;
    uniform float strength;
    varying vec4 vProj;
    varying vec2 vLocal;
    void main() {
      vec2 uv = vProj.xy / vProj.w;
      // 9-tap tent blur: a satin finish rather than a mirror
      vec3 sum = vec3(0.0);
      float wsum = 0.0;
      for (int x = -1; x <= 1; x++) {
        for (int y = -1; y <= 1; y++) {
          float w = (x == 0 ? 2.0 : 1.0) * (y == 0 ? 2.0 : 1.0);
          sum += texture2D(tDiffuse, uv + vec2(float(x), float(y)) * texel * 2.5).rgb * w;
          wsum += w;
        }
      }
      // metres from the board at the origin: strong under it, gone by ~35 cm
      float fade = 1.0 - smoothstep(0.04, 0.35, length(vLocal));
      gl_FragColor = vec4(sum / wsum * strength * fade, 1.0);
    }`,
}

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
  private gloss: Reflector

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
    scene.environmentIntensity = ENV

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
    this.gloss = new Reflector(new THREE.CircleGeometry(FLOOR_RADIUS, 96), {
      shader: GlossShader,
      textureWidth: 512,
      textureHeight: 512,
      multisample: 0,
    })
    const gm = this.gloss.material as THREE.ShaderMaterial
    gm.transparent = true
    gm.blending = THREE.AdditiveBlending
    gm.depthWrite = false
    this.gloss.rotation.x = -Math.PI / 2
    this.gloss.position.y = FLOOR_Y + 0.00005
    this.gloss.name = 'studio-gloss'
    this.gloss.visible = false
    // the depth-of-field pass re-renders the scene with a depth override: skip the mirror there
    const mirror = this.gloss.onBeforeRender
    this.gloss.onBeforeRender = function (renderer, sc, ...rest) {
      if (sc.overrideMaterial) return
      mirror.call(this, renderer, sc, ...rest)
    }
    scene.add(this.gloss)

    this.key = new THREE.SpotLight('#fff1dc', KEY, 0, 0.3, 0.85, 0)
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

  /** Studio light level 0..1 (the load intro strikes the lights). */
  setLevel(level: number): void {
    this.key.intensity = KEY * level
    this.scene.environmentIntensity = ENV * level
    this.scene.backgroundIntensity = 0.2 + 0.8 * level
  }

  /** Canvas size in device pixels; the reflection renders at a fraction of it. */
  setSize(w: number, h: number): void {
    const rw = Math.max(64, Math.round(w * REFLECT_SCALE))
    const rh = Math.max(64, Math.round(h * REFLECT_SCALE))
    this.gloss.getRenderTarget().setSize(rw, rh)
    ;(this.gloss.material as THREE.ShaderMaterial).uniforms.texel!.value.set(1 / rw, 1 / rh)
  }

  setTier(t: Tier, renderer: THREE.WebGLRenderer): void {
    const shadows = t === 'high'
    // the mirror costs a second scene render per frame: high tier only
    this.gloss.visible = t === 'high'
    renderer.shadowMap.enabled = shadows
    renderer.shadowMap.type = THREE.PCFShadowMap
    this.key.castShadow = shadows
    // materials compile their shadow variant lazily; force a recompile when the switch flips
    this.scene.traverse((o) => {
      const m = (o as THREE.Mesh).material
      if (!m) return
      for (const mat of Array.isArray(m) ? m : [m]) mat.needsUpdate = true
    })
  }

  dispose(): void {
    this.gloss.dispose()
    this.scene.remove(this.gloss)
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
