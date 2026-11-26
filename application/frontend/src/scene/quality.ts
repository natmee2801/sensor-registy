export type Tier = 'high' | 'low' | 'off'

export interface TierInput {
  webgl: boolean
  /** UNMASKED_RENDERER_WEBGL, or '' when unavailable */
  renderer: string
  cores: number
  dpr: number
  mobile: boolean
}

const SOFTWARE_RENDERER = /SwiftShader|llvmpipe|Software/i

export function pickTier(i: TierInput): Tier {
  if (!i.webgl) return 'off'
  if (SOFTWARE_RENDERER.test(i.renderer)) return 'low'
  if (i.mobile && i.cores <= 4) return 'low'
  return 'high'
}

const WINDOW_MS = 3000
const SLOW_FRAME_MS = 1000 / 30

/** Watches frame times and WebGL context health; only ever lowers the tier. */
export class QualityGovernor {
  private windowMs = 0
  private windowFrames = 0
  private losses = 0

  constructor(private current: Tier) {}

  get tier(): Tier {
    return this.current
  }

  /** Override the tier (scene lab, or the stage restoring after a context loss). */
  set(t: Tier): void {
    this.current = t
    this.windowMs = 0
    this.windowFrames = 0
  }

  frame(dtMs: number): Tier {
    if (this.current !== 'high') return this.current
    this.windowMs += dtMs
    this.windowFrames++
    if (this.windowMs >= WINDOW_MS) {
      if (this.windowMs / this.windowFrames > SLOW_FRAME_MS) this.current = 'low'
      this.windowMs = 0
      this.windowFrames = 0
    }
    return this.current
  }

  /** First loss: keep the tier and let the browser restore. Second: give up on WebGL. */
  contextLost(): Tier {
    this.losses++
    if (this.losses >= 2) this.current = 'off'
    return this.current
  }

  contextRestoreFailed(): Tier {
    this.current = 'off'
    return this.current
  }
}
