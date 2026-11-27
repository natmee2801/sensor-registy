import * as THREE from 'three'
import { compactByMaterial } from './compact'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import { kicadToScene } from './coords'
import type { BoardLayout } from './types'

export const FILAMENT = new THREE.Color('#FFC56E')
export const DEAD_BOARD = new THREE.Color('#5E6A6E')

const MM = 0.001
/** height of the female headers the NodeMCU and OLED plug into */
const HEADER_H = 8.5 * MM

export interface BoardTemplate {
  /** the KiCad export, centred on the board outline */
  gltf: THREE.Object3D
  layout: BoardLayout
}

let templatePromise: Promise<BoardTemplate> | null = null

/** Fetch and decode the board once; every BoardInstance clones from this. */
/** KiCad names each footprint's node by its refdes: K1, U1, R5… */
const isComponentNode = (o: THREE.Object3D) => /^[A-Z]+\d+$/.test(o.name)

export function loadBoardTemplate(base = import.meta.env.BASE_URL): Promise<BoardTemplate> {
  templatePromise ??= (async () => {
    const loader = new GLTFLoader()
    loader.setMeshoptDecoder(MeshoptDecoder)
    const [gltf, layout] = await Promise.all([
      loader.loadAsync(`${base}models/wallbox.glb`),
      fetch(`${base}models/wallbox-layout.json`).then((r) => r.json() as Promise<BoardLayout>),
    ])
    const { x0, x1, y0, y1 } = layout.outline
    const holder = new THREE.Group()
    gltf.scene.position.set((-(x0 + x1) / 2) * MM, 0, (-(y0 + y1) / 2) * MM)
    holder.add(gltf.scene)
    // ~3.5k meshes per board → one per material per component; keeps K1, U1… as liftable nodes
    compactByMaterial(gltf.scene, isComponentNode)
    // the studio key light casts soft shadows on the high tier: parts onto the PCB, board onto the floor
    gltf.scene.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) o.castShadow = o.receiveShadow = true
    })
    return { gltf: holder, layout }
  })()
  return templatePromise
}

/** A lamp cable that can show current running from the terminal to the bulb. */
export interface CableParts {
  mat: THREE.MeshStandardMaterial
  /** 0 at the terminal, 1 at the bulb: where the head of the pulse is */
  front: THREE.IUniform<number>
  /** overall pulse brightness, 0 = no pulse */
  glow: THREE.IUniform<number>
}

const SURGE_COLOR = 'vec3(1.0, 0.72, 0.38) * 3.5'

/** Clone the cable material with a travelling emissive band along the tube (uv.x runs along it). */
function surgeCable(base: THREE.MeshStandardMaterial): CableParts {
  const mat = base.clone()
  const front = { value: 0 }
  const glow = { value: 0 }
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uFront = front
    shader.uniforms.uGlow = glow
    shader.vertexShader = shader.vertexShader.replace(
      'void main() {',
      `varying float vAlong;
void main() {
  vAlong = uv.x;`,
    )
    shader.fragmentShader = shader.fragmentShader
      .replace(
        'void main() {',
        `uniform float uFront;
uniform float uGlow;
varying float vAlong;
void main() {`,
      )
      .replace(
        '#include <emissivemap_fragment>',
        `#include <emissivemap_fragment>
        float dAlong = uFront - vAlong;
        // a sharp head with a tail behind it, like charge being pushed down the wire
        float band = dAlong >= 0.0 ? exp(-dAlong * 24.0) : exp(dAlong * 140.0);
        totalEmissiveRadiance += ${SURGE_COLOR} * band * uGlow;`,
      )
  }
  mat.customProgramCacheKey = () => 'surge-cable'
  return { mat, front, glow }
}

export interface BulbParts {
  group: THREE.Group
  glass: THREE.MeshStandardMaterial
  filament: THREE.MeshStandardMaterial
  light: THREE.PointLight
  sprite: THREE.Sprite
}

/** Everything one board instance animates, found or built once at construction. */
export interface BoardParts {
  root: THREE.Group
  /** the cloned KiCad export; its geometry is shared with the template */
  pcb: THREE.Object3D
  /** where the leader labels attach in the detail view */
  anchors: Record<'K1' | 'K2' | 'U1' | 'J5', THREE.Object3D | null>
  /** the NodeMCU module, which drops into its socket when a device is claimed */
  module: { obj: THREE.Object3D; restY: number }
  /** every material of the board itself, cloned per instance, with its original colour */
  tintables: { mat: THREE.MeshStandardMaterial; base: THREE.Color }[]
  /** components that lift in the exploded view, with how far they lift (m) */
  explodables: { obj: THREE.Object3D; restY: number; lift: number }[]
  relays: { out1: THREE.Object3D | null; out2: THREE.Object3D | null }
  relayRestY: { out1: number; out2: number }
  led: THREE.MeshStandardMaterial
  screen: THREE.Mesh
  bulbs: { out1: BulbParts; out2: BulbParts }
  cables: { out1: CableParts; out2: CableParts }
}

const liftFor = (ref: string): number => {
  if (ref === 'U1') return 34 * MM
  if (ref === 'J5') return 30 * MM
  if (ref.startsWith('K')) return 22 * MM
  if (ref.startsWith('J')) return 16 * MM
  return 10 * MM
}

const box = (w: number, h: number, d: number, mat: THREE.Material, x = 0, y = 0, z = 0) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat)
  m.position.set(x, y + h / 2, z)
  return m
}

const std = (color: string, extra: THREE.MeshStandardMaterialParameters = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.6, metalness: 0, ...extra })

/** Female header strip under a plug-in module. */
const headerStrip = (pins: number, mat: THREE.Material) =>
  box(2.54 * MM, HEADER_H, pins * 2.54 * MM, mat)

export function buildNodeMcu(layout: BoardLayout, mats: ReturnType<typeof moduleMaterials>) {
  const fp = layout.footprints.U1!
  const body = fp.body!
  const g = new THREE.Group()
  g.name = 'U1'
  const c = kicadToScene((body.x0 + body.x1) / 2, (body.y0 + body.y1) / 2, layout.outline)
  g.position.set(c.x, layout.thicknessMm * MM, c.z)

  const w = (body.x1 - body.x0) * MM
  const l = (body.y1 - body.y0) * MM
  // header rows sit on the footprint's pin columns (local x 0 and 22.86 mm from pin 1)
  const rowA = kicadToScene(fp.x, fp.y + 17.78, layout.outline)
  const rowB = kicadToScene(fp.x + 22.86, fp.y + 17.78, layout.outline)
  for (const row of [rowA, rowB]) {
    const strip = headerStrip(15, mats.plastic)
    strip.position.x = row.x - c.x
    strip.position.z = row.z - c.z
    g.add(strip)
  }

  const top = HEADER_H
  g.add(box(w, 1.6 * MM, l, mats.moduleBoard, 0, top))
  const deck = top + 1.6 * MM
  // ESP-12 at the antenna end (low board-y = -z), shield can + printed antenna
  const espZ = -l / 2 + 12.5 * MM
  g.add(box(16 * MM, 0.8 * MM, 24 * MM, mats.espBoard, 0, deck, espZ))
  g.add(box(12 * MM, 2.4 * MM, 15 * MM, mats.shield, 0, deck + 0.8 * MM, espZ + 3.5 * MM))
  for (let i = 0; i < 5; i++) {
    g.add(box(1.2 * MM, 0.05 * MM, 5 * MM, mats.gold, (-6 + i * 3) * MM, deck + 0.8 * MM, espZ - 8.5 * MM))
  }
  // USB-UART chip, two buttons, micro-USB at the far end
  g.add(box(5 * MM, 1 * MM, 5 * MM, mats.chip, 0, deck, l / 2 - 16 * MM))
  g.add(box(3 * MM, 1.4 * MM, 4 * MM, mats.shield, -9 * MM, deck, l / 2 - 5 * MM))
  g.add(box(3 * MM, 1.4 * MM, 4 * MM, mats.shield, 9 * MM, deck, l / 2 - 5 * MM))
  g.add(box(8 * MM, 3 * MM, 6 * MM, mats.shield, 0, deck, l / 2 - 2.5 * MM))

  const ledMat = new THREE.MeshStandardMaterial({ color: '#1c2a55', emissive: '#3B82F6', emissiveIntensity: 0 })
  const led = box(1.6 * MM, 0.6 * MM, 0.8 * MM, ledMat, 5.5 * MM, deck + 0.8 * MM, espZ - 9 * MM)
  g.add(led)
  return { group: g, led: ledMat }
}

function buildOled(layout: BoardLayout, mats: ReturnType<typeof moduleMaterials>) {
  const fp = layout.footprints.J5!
  const body = fp.body!
  const g = new THREE.Group()
  g.name = 'J5'
  const c = kicadToScene((body.x0 + body.x1) / 2, (body.y0 + body.y1) / 2, layout.outline)
  g.position.set(c.x, layout.thicknessMm * MM, c.z)
  const w = (body.x1 - body.x0) * MM
  const l = (body.y1 - body.y0) * MM

  // 4-pin header along the top edge (pin 1 at the footprint anchor, 2.54 mm pitch along +x)
  const pins = kicadToScene(fp.x + 3.81, fp.y, layout.outline)
  const strip = box(4 * 2.54 * MM, HEADER_H, 2.54 * MM, mats.plastic)
  strip.position.x = pins.x - c.x
  strip.position.z = pins.z - c.z
  g.add(strip)

  g.add(box(w, 1.2 * MM, l, mats.moduleBoard, 0, HEADER_H))
  const deck = HEADER_H + 1.2 * MM
  g.add(box(w - 1 * MM, 1.4 * MM, 19 * MM, mats.glass, 0, deck, 1.5 * MM))

  // active area 21.7 × 10.9 mm ≈ 2:1 like the 128 × 64 canvas
  const screen = new THREE.Mesh(
    new THREE.PlaneGeometry(21.7 * MM, 10.9 * MM),
    new THREE.MeshBasicMaterial({ color: '#ffffff', toneMapped: false }),
  )
  screen.rotation.x = -Math.PI / 2
  screen.position.set(0, deck + 1.41 * MM, 1.5 * MM)
  screen.name = 'J5-screen'
  g.add(screen)
  return { group: g, screen }
}

export const moduleMaterials = () => ({
  plastic: std('#111111', { roughness: 0.8 }),
  moduleBoard: std('#16202e', { roughness: 0.5 }),
  espBoard: std('#0d1117', { roughness: 0.5 }),
  shield: std('#b9bcc1', { metalness: 0.85, roughness: 0.55 }),
  gold: std('#d4a640', { metalness: 1, roughness: 0.35 }),
  chip: std('#141414', { roughness: 0.4 }),
  glass: std('#050608', { roughness: 0.12, metalness: 0.2 }),
})

let glowTexture: THREE.CanvasTexture | null = null
const getGlowTexture = () => {
  if (glowTexture) return glowTexture
  const c = document.createElement('canvas')
  c.width = c.height = 128
  const ctx = c.getContext('2d')!
  const g = ctx.createRadialGradient(64, 64, 0, 64, 64, 64)
  g.addColorStop(0, 'rgba(255,214,150,1)')
  g.addColorStop(0.25, 'rgba(255,197,110,0.55)')
  g.addColorStop(1, 'rgba(255,197,110,0)')
  ctx.fillStyle = g
  ctx.fillRect(0, 0, 128, 128)
  glowTexture = new THREE.CanvasTexture(c)
  glowTexture.colorSpace = THREE.SRGBColorSpace
  return glowTexture
}

function buildBulb(name: string, at: THREE.Vector3, brass: THREE.Material): BulbParts {
  const g = new THREE.Group()
  g.name = name
  g.position.copy(at)

  const socket = new THREE.Mesh(new THREE.CylinderGeometry(4.5 * MM, 5 * MM, 11 * MM, 24), brass)
  socket.position.y = 13 * MM
  g.add(socket)

  const glass = new THREE.MeshStandardMaterial({
    color: '#fff6e6',
    roughness: 0.05,
    metalness: 0,
    transparent: true,
    opacity: 0.22,
    emissive: FILAMENT,
    emissiveIntensity: 0,
    depthWrite: false,
  })
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(11 * MM, 32, 24), glass)
  g.add(bulb)
  const neck = new THREE.Mesh(new THREE.CylinderGeometry(4.5 * MM, 7 * MM, 8 * MM, 24, 1, true), glass)
  neck.position.y = 8 * MM
  g.add(neck)

  // a loose coil hanging between two support wires
  const coil = new THREE.CatmullRomCurve3(
    Array.from({ length: 24 }, (_, i) => {
      const t = i / 23
      const a = t * Math.PI * 8
      return new THREE.Vector3((t - 0.5) * 9 * MM, -Math.sin(t * Math.PI) * 3 * MM + Math.sin(a) * 0.9 * MM, Math.cos(a) * 0.9 * MM)
    }),
  )
  const filament = new THREE.MeshStandardMaterial({
    color: '#3a2a1a',
    emissive: FILAMENT,
    emissiveIntensity: 0,
    roughness: 0.6,
  })
  g.add(new THREE.Mesh(new THREE.TubeGeometry(coil, 96, 0.25 * MM, 6), filament))
  for (const sx of [-1, 1]) {
    const lead = new THREE.Mesh(new THREE.CylinderGeometry(0.2 * MM, 0.2 * MM, 9 * MM, 6), filament)
    lead.position.set(sx * 4.5 * MM, 4.5 * MM, 0)
    g.add(lead)
  }

  const light = new THREE.PointLight(FILAMENT, 0, 0.9, 1)
  g.add(light)

  const sprite = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: getGlowTexture(),
      color: '#ffffff',
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
      fog: false,
      toneMapped: false,
    }),
  )
  sprite.scale.setScalar(70 * MM)
  g.add(sprite)

  return { group: g, glass, filament, light, sprite }
}

function wire(from: THREE.Vector3, to: THREE.Vector3, mat: THREE.Material) {
  const curve = new THREE.CatmullRomCurve3([
    from,
    new THREE.Vector3(from.x, from.y + 30 * MM, from.z - 12 * MM),
    new THREE.Vector3((from.x + to.x) / 2, to.y + 70 * MM, to.z - 6 * MM),
    new THREE.Vector3(to.x, to.y + 40 * MM, to.z),
    to,
  ])
  return new THREE.Mesh(new THREE.TubeGeometry(curve, 64, 0.9 * MM, 8), mat)
}

/** Build one board: a clone of the KiCad export plus the procedural modules, bulbs and wires. */
export function buildBoard(t: BoardTemplate): BoardParts {
  const root = new THREE.Group()
  const pcb = t.gltf.clone(true)
  root.add(pcb)

  const tintables: BoardParts['tintables'] = []
  const cloned = new Map<THREE.Material, THREE.MeshStandardMaterial>()
  pcb.traverse((o) => {
    const mesh = o as THREE.Mesh
    if (!mesh.isMesh) return
    const swap = (m: THREE.Material) => {
      let c = cloned.get(m)
      if (!c) {
        c = (m as THREE.MeshStandardMaterial).clone()
        cloned.set(m, c)
        tintables.push({ mat: c, base: c.color.clone() })
      }
      return c
    }
    mesh.material = Array.isArray(mesh.material) ? mesh.material.map(swap) : swap(mesh.material)
  })

  const mats = moduleMaterials()
  for (const m of Object.values(mats)) tintables.push({ mat: m, base: m.color.clone() })

  const node = buildNodeMcu(t.layout, mats)
  const oled = buildOled(t.layout, mats)
  root.add(node.group, oled.group)

  const explodables: BoardParts['explodables'] = []
  pcb.traverse((o) => {
    if (isComponentNode(o) && o.parent?.name !== o.name) {
      explodables.push({ obj: o, restY: o.position.y, lift: liftFor(o.name) })
    }
  })
  for (const g of [node.group, oled.group]) explodables.push({ obj: g, restY: g.position.y, lift: liftFor(g.name) })

  const k1 = pcb.getObjectByName('K1') ?? null
  const k2 = pcb.getObjectByName('K2') ?? null

  // bulbs hang above and behind the back edge, fed from the J2 output terminal
  const brass = std('#8d7a4f', { metalness: 1, roughness: 0.4 })
  const cable = std('#2b2622', { roughness: 0.9 })
  const cables = { out1: surgeCable(cable), out2: surgeCable(cable) }
  tintables.push(
    { mat: brass, base: brass.color.clone() },
    { mat: cables.out1.mat, base: cable.color.clone() },
    { mat: cables.out2.mat, base: cable.color.clone() },
  )
  cable.dispose()
  const j2 = t.layout.footprints.J2!
  const backZ = kicadToScene(0, t.layout.outline.y0 - 6, t.layout.outline).z
  const bulbPos = (xMm: number) => new THREE.Vector3(kicadToScene(xMm, 0, t.layout.outline).x, 48 * MM, backZ)
  const bulbs = {
    out1: buildBulb('bulb-out1', bulbPos(118), brass),
    out2: buildBulb('bulb-out2', bulbPos(170), brass),
  }
  const pinTop = (dxMm: number) => {
    const p = kicadToScene(j2.x - dxMm, j2.y - 2, t.layout.outline)
    return new THREE.Vector3(p.x, 11 * MM, p.z)
  }
  root.add(bulbs.out1.group, bulbs.out2.group)
  root.add(
    wire(pinTop(0), bulbs.out1.group.position.clone().add(new THREE.Vector3(0, 18.5 * MM, 0)), cables.out1.mat),
    wire(pinTop(5.08), bulbs.out2.group.position.clone().add(new THREE.Vector3(0, 18.5 * MM, 0)), cables.out2.mat),
  )

  return {
    root,
    pcb,
    anchors: { K1: k1, K2: k2, U1: node.group, J5: oled.group },
    module: { obj: node.group, restY: node.group.position.y },
    tintables,
    explodables,
    relays: { out1: k1, out2: k2 },
    relayRestY: { out1: k1?.position.y ?? 0, out2: k2?.position.y ?? 0 },
    led: node.led,
    screen: oled.screen,
    bulbs,
    cables,
  }
}
