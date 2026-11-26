import * as THREE from 'three'
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js'

/**
 * Cut draw calls on the KiCad export. It arrives as thousands of tiny meshes (every pad, via and
 * silk glyph), which makes the scene CPU-bound on draw calls whatever the quality tier.
 *
 * Every mesh is merged into one mesh per material under its outermost `isBoundary` ancestor (a
 * component node such as K1, which the exploded view lifts), or under `root` when it has none
 * (the bare PCB). Boundary nodes keep their identity and transform, so lifting them still works.
 * Geometry is baked into the target's local space; quantized attributes are decoded first.
 */
export function compactByMaterial(root: THREE.Object3D, isBoundary: (o: THREE.Object3D) => boolean): void {
  root.updateMatrixWorld(true)

  const owner = new Map<THREE.Object3D, THREE.Mesh[]>([[root, []]])
  const visit = (o: THREE.Object3D, target: THREE.Object3D) => {
    for (const child of o.children) {
      let t = target
      if (target === root && isBoundary(child)) {
        t = child
        owner.set(child, [])
      }
      const mesh = child as THREE.Mesh
      if (mesh.isMesh && mergeable(mesh)) owner.get(t)!.push(mesh)
      visit(child, t)
    }
  }
  visit(root, root)

  const inv = new THREE.Matrix4()
  const local = new THREE.Matrix4()
  for (const [target, list] of owner) {
    if (list.length === 0) continue
    inv.copy(target.matrixWorld).invert()
    const groups = new Map<string, { mat: THREE.Material; geos: THREE.BufferGeometry[]; first: THREE.Mesh }>()
    for (const mesh of list) {
      local.multiplyMatrices(inv, mesh.matrixWorld)
      const geo = decoded(mesh.geometry)
      geo.applyMatrix4(local)
      if (local.determinant() < 0) flipWinding(geo)
      const mat = mesh.material as THREE.Material
      const key = `${mat.uuid}|${Object.keys(geo.attributes).sort().join(',')}|${geo.index ? 'i' : 'n'}`
      let g = groups.get(key)
      if (!g) groups.set(key, (g = { mat, geos: [], first: mesh }))
      g.geos.push(geo)
    }
    for (const mesh of list) {
      mesh.removeFromParent()
      mesh.geometry.dispose()
    }
    for (const { mat, geos, first } of groups.values()) {
      const merged = mergeGeometries(geos, false)
      for (const g of geos) g.dispose()
      if (!merged) continue
      const m = new THREE.Mesh(merged, mat)
      m.name = `${target.name || 'board'}:${mat.name || 'mat'}`
      m.castShadow = first.castShadow
      m.receiveShadow = first.receiveShadow
      target.add(m)
    }
  }
}

function mergeable(m: THREE.Mesh): boolean {
  if ((m as THREE.SkinnedMesh).isSkinnedMesh || (m as THREE.InstancedMesh).isInstancedMesh) return false
  // groups only matter with a material array; with one material they are dropped by the merge
  if (Array.isArray(m.material)) return false
  return Object.keys(m.geometry.morphAttributes).length === 0
}

/** A float32, non-interleaved copy, so transforms can be baked without quantization loss. */
function decoded(src: THREE.BufferGeometry): THREE.BufferGeometry {
  const out = new THREE.BufferGeometry()
  for (const [name, attr] of Object.entries(src.attributes)) {
    const n = attr.count
    const size = attr.itemSize
    const arr = new Float32Array(n * size)
    const get = [attr.getX, attr.getY, attr.getZ, attr.getW]
    for (let i = 0; i < n; i++) for (let k = 0; k < size; k++) arr[i * size + k] = get[k]!.call(attr, i)
    out.setAttribute(name, new THREE.BufferAttribute(arr, size))
  }
  if (src.index) out.setIndex(new THREE.BufferAttribute(Uint32Array.from(src.index.array), 1))
  return out
}

function flipWinding(g: THREE.BufferGeometry) {
  if (g.index) {
    const a = g.index.array as Uint32Array
    for (let i = 0; i + 2 < a.length; i += 3) [a[i + 1], a[i + 2]] = [a[i + 2]!, a[i + 1]!]
    return
  }
  for (const attr of Object.values(g.attributes)) {
    const a = attr.array as Float32Array
    const s = attr.itemSize
    for (let t = 0; t + 3 * s <= a.length; t += 3 * s) {
      for (let k = 0; k < s; k++) [a[t + s + k], a[t + 2 * s + k]] = [a[t + 2 * s + k]!, a[t + s + k]!]
    }
  }
}
