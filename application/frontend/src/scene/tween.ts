export const easeOutCubic = (t: number) => 1 - (1 - t) ** 3

/** A scalar animation that can be retargeted at any time; time is passed in by the caller. */
export class Tween {
  private from: number
  private target: number
  private startMs = 0
  private current: number
  active = false

  constructor(
    value: number,
    private readonly durationMs: number,
    private readonly ease: (t: number) => number = easeOutCubic,
  ) {
    this.from = value
    this.target = value
    this.current = value
  }

  /** Start moving towards `target` from wherever the value is now. */
  to(target: number, nowMs: number): void {
    this.from = this.sample(nowMs)
    this.target = target
    this.startMs = nowMs
    this.active = this.from !== target && this.durationMs > 0
    if (!this.active) this.current = target
  }

  sample(nowMs: number): number {
    if (!this.active) return this.current
    const t = Math.min(1, Math.max(0, (nowMs - this.startMs) / this.durationMs))
    this.current = this.from + (this.target - this.from) * this.ease(t)
    if (t >= 1) {
      this.current = this.target
      this.active = false
    }
    return this.current
  }

  get value(): number {
    return this.current
  }
}
