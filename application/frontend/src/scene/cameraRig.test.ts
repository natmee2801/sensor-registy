import { describe, expect, it } from 'vitest'
import * as THREE from 'three'
import { CameraRig } from './cameraRig'
import { sameView } from './view'

const pose = (x: number, y: number, z: number, tx = 0, ty = 0, tz = 0) => ({
  pos: new THREE.Vector3(x, y, z),
  target: new THREE.Vector3(tx, ty, tz),
})

describe('CameraRig', () => {
  it('pulls the camera back along its view line by the framing distance', () => {
    const rig = new CameraRig(pose(0, 0, 1))
    rig.distance = 2
    expect(rig.at(1).pos.toArray()).toEqual([0, 0, 2])
  })

  // the bug: moves started from the already-scaled camera, so frame 0 jumped to distance² away
  it('starts a move exactly where the camera is drawn now, whatever the distance', () => {
    const rig = new CameraRig(pose(0, 0, 1))
    rig.distance = 2
    const drawn = rig.at(rig.progress).pos.clone()
    rig.start(pose(1, 0, 1))
    expect(rig.at(0).pos.distanceTo(drawn)).toBeLessThan(1e-9)
  })

  it('starts mid-flight from the drawn point too', () => {
    const rig = new CameraRig(pose(0, 0, 1))
    rig.distance = 1.5
    rig.start(pose(2, 0, 1))
    const drawn = rig.at(0.4).pos.clone()
    rig.start(pose(0, 1, 1))
    expect(rig.at(0).pos.distanceTo(drawn)).toBeLessThan(1e-9)
  })

  it('eases the framing distance over a move that changes it, with no jump at frame 0', () => {
    const rig = new CameraRig(pose(0, 0, 1))
    rig.distance = 1.7
    const drawn = rig.at(1).pos.clone()
    rig.start(pose(0, 0, 1), 2.4)
    expect(rig.at(0).pos.distanceTo(drawn)).toBeLessThan(1e-9)
    expect(rig.at(1).pos.toArray()).toEqual([0, 0, 2.4])
    expect(rig.distance).toBe(2.4)
  })

  it('cut() jumps straight to a pose', () => {
    const rig = new CameraRig(pose(0, 0, 1))
    rig.cut(pose(3, 0, 1, 3, 0, 0))
    const p = rig.at(0)
    expect(p.pos.toArray()).toEqual([3, 0, 1])
    expect(p.target.toArray()).toEqual([3, 0, 0])
  })
})

describe('sameView', () => {
  it('treats a re-resolved but identical view as the same (no camera move)', () => {
    expect(sameView({ kind: 'detail', id: 'a' }, { kind: 'detail', id: 'a' })).toBe(true)
    expect(sameView({ kind: 'list', focusId: 'a' }, { kind: 'list', focusId: 'b' })).toBe(true)
    expect(sameView({ kind: 'pairing' }, { kind: 'pairing' })).toBe(true)
  })

  it('sees a different detail id or kind as a change', () => {
    expect(sameView({ kind: 'detail', id: 'a' }, { kind: 'detail', id: 'b' })).toBe(false)
    expect(sameView({ kind: 'list', focusId: 'a' }, { kind: 'detail', id: 'a' })).toBe(false)
  })
})
