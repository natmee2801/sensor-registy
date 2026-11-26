import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { compactByMaterial } from './compact'

const isRef = (o: THREE.Object3D) => /^[A-Z]+\d+$/.test(o.name)

function worldBox(root: THREE.Object3D) {
  root.updateMatrixWorld(true)
  return new THREE.Box3().setFromObject(root)
}

function meshes(root: THREE.Object3D) {
  const out: THREE.Mesh[] = []
  root.traverse((o) => {
    if ((o as THREE.Mesh).isMesh) out.push(o as THREE.Mesh)
  })
  return out
}

/** A KiCad-like tree: board meshes at the root, two parts each made of several meshes. */
function fixture() {
  const red = new THREE.MeshStandardMaterial({ color: 'red' })
  const blue = new THREE.MeshStandardMaterial({ color: 'blue' })
  const root = new THREE.Group()
  for (let i = 0; i < 4; i++) {
    const pad = new THREE.Mesh(new THREE.BoxGeometry(1, 0.1, 1), i % 2 ? red : blue)
    pad.position.set(i * 2, 0, 0)
    root.add(pad)
  }
  for (const [name, x] of [['K1', 10], ['R2', -10]] as const) {
    const part = new THREE.Group()
    part.name = name
    part.position.set(x, 1, 3)
    part.rotation.y = Math.PI / 2
    const inner = new THREE.Group()
    inner.scale.setScalar(2)
    part.add(inner)
    for (let i = 0; i < 3; i++) {
      const m = new THREE.Mesh(new THREE.SphereGeometry(0.5, 6, 4), i === 0 ? red : blue)
      m.position.set(i, 0.5, 0)
      inner.add(m)
    }
    root.add(part)
  }
  return { root, red, blue }
}

describe('compactByMaterial', () => {
  it('leaves one mesh per material under each part and at the root', () => {
    const { root } = fixture()
    expect(meshes(root)).toHaveLength(10)
    compactByMaterial(root, isRef)
    expect(meshes(root)).toHaveLength(6)
    for (const name of ['K1', 'R2']) expect(meshes(root.getObjectByName(name)!)).toHaveLength(2)
  })

  it('keeps the world-space shape of the whole board and of each part', () => {
    const { root } = fixture()
    const before = worldBox(root)
    const k1Before = worldBox(root.getObjectByName('K1')!)
    compactByMaterial(root, isRef)
    const after = worldBox(root)
    const k1After = worldBox(root.getObjectByName('K1')!)
    for (const [a, b] of [[before, after], [k1Before, k1After]] as const) {
      expect(b.min.distanceTo(a.min)).toBeLessThan(1e-5)
      expect(b.max.distanceTo(a.max)).toBeLessThan(1e-5)
    }
  })

  it('keeps part nodes in place so they can still be lifted for the exploded view', () => {
    const { root } = fixture()
    const k1 = root.getObjectByName('K1')!
    compactByMaterial(root, isRef)
    expect(root.getObjectByName('K1')).toBe(k1)
    expect(k1.position.toArray()).toEqual([10, 1, 3])
    k1.position.y += 5
    const box = worldBox(k1)
    expect(box.min.y).toBeGreaterThan(5)
  })

  it('keeps the original materials, shared across the merged meshes', () => {
    const { root, red, blue } = fixture()
    compactByMaterial(root, isRef)
    const mats = new Set(meshes(root).map((m) => m.material))
    expect(mats).toEqual(new Set([red, blue]))
  })

  it('decodes quantized (normalized Int16) positions before baking transforms', () => {
    const root = new THREE.Group()
    const mat = new THREE.MeshStandardMaterial()
    for (const x of [0, 4]) {
      const g = new THREE.BufferGeometry()
      // a unit triangle stored as normalized int16 and scaled back up by the node, as gltf-transform quantizes
      const q = new Int16Array([0, 0, 0, 32767, 0, 0, 0, 32767, 0])
      g.setAttribute('position', new THREE.BufferAttribute(q, 3, true))
      const m = new THREE.Mesh(g, mat)
      m.scale.setScalar(2)
      m.position.x = x
      root.add(m)
    }
    const before = worldBox(root)
    compactByMaterial(root, isRef)
    expect(meshes(root)).toHaveLength(1)
    const after = worldBox(root)
    expect(after.max.distanceTo(before.max)).toBeLessThan(1e-3)
    expect(after.min.distanceTo(before.min)).toBeLessThan(1e-3)
  })
})
