import * as THREE from 'three'

export interface Pose {
  pos: THREE.Vector3
  target: THREE.Vector3
}

/**
 * Camera path between poses, kept in pose space (before the framing pull-back), so a move always
 * starts from where the camera is drawn now. `distance` (framingScale) is applied only on output.
 */
export class CameraRig {
  progress = 1
  private fromDistance = 1
  private toDistance = 1
  private from: Pose
  private to: Pose
  private out = { pos: new THREE.Vector3(), target: new THREE.Vector3() }

  constructor(initial: Pose) {
    this.from = clone(initial)
    this.to = clone(initial)
  }

  /** Framing pull-back the camera settles at. Setting it outside a move applies at once. */
  get distance(): number {
    return this.toDistance
  }
  set distance(d: number) {
    this.fromDistance = this.toDistance = d
  }

  /**
   * Begin a move to `pose` from the current unscaled point on the path; the framing distance
   * eases from what is drawn now to `distance` over the same move.
   */
  start(pose: Pose, distance = this.toDistance): void {
    const t = this.progress
    this.fromDistance = this.fromDistance + (this.toDistance - this.fromDistance) * t
    this.toDistance = distance
    const pos = new THREE.Vector3().lerpVectors(this.from.pos, this.to.pos, t)
    const target = new THREE.Vector3().lerpVectors(this.from.target, this.to.target, t)
    this.from = { pos, target }
    this.to = clone(pose)
    this.progress = 0
  }

  /** Jump to `pose` with no flight (reduced motion). */
  cut(pose: Pose, distance = this.toDistance): void {
    this.fromDistance = this.toDistance = distance
    this.from = clone(pose)
    this.to = clone(pose)
    this.progress = 1
  }

  /** Camera position and look target at path progress `t` (0..1), framing distance applied. */
  at(t: number): Pose {
    this.progress = t
    const { pos, target } = this.out
    target.lerpVectors(this.from.target, this.to.target, t)
    pos.lerpVectors(this.from.pos, this.to.pos, t)
    const d = this.fromDistance + (this.toDistance - this.fromDistance) * t
    if (d !== 1) pos.sub(target).multiplyScalar(d).add(target)
    return this.out
  }
}

const clone = (p: Pose): Pose => ({ pos: p.pos.clone(), target: p.target.clone() })
