/**
 * Timing curves for the "power" moments: current running up the cable when a lamp is switched
 * on, the lamp's ignition flash, and the studio lights striking on page load. Pure functions of
 * elapsed milliseconds so the scene can sample them from its ticker.
 */

/** cable: terminal → bulb */
export const SURGE_MS = 380
/** bulb flash after the current arrives, until it holds at steady brightness */
export const IGNITE_MS = 650
/** studio lights striking on load */
export const HOUSE_MS = 1400

const clamp01 = (x: number) => Math.min(1, Math.max(0, x))

/** Where the head of the pulse is along the cable, 0 at the terminal and 1 at the bulb. */
export function surgeFront(elapsedMs: number): number {
  const t = clamp01(elapsedMs / SURGE_MS)
  // accelerates like it's being pulled in, so it lands on the bulb with a snap
  return t * t * (2 - t) * 0.35 + t * t * 0.65
}

const FLASH_PEAK = 1.65
const FLASH_RISE = 0.12

/** Bulb brightness while igniting: dark until the current arrives, a flash, then exactly 1. */
export function igniteLevel(elapsedMs: number): number {
  const u = (elapsedMs - SURGE_MS) / IGNITE_MS
  if (u < 0) return 0
  if (u >= 1) return 1
  if (u < FLASH_RISE) return (u / FLASH_RISE) * FLASH_PEAK
  const s = (u - FLASH_RISE) / (1 - FLASH_RISE)
  return 1 + (FLASH_PEAK - 1) * (1 - s) ** 3
}

// [time fraction, level]: two failed strikes, a dark beat, then the lamps warm up and hold
const STRIKE: [number, number][] = [
  [0, 0],
  [0.06, 0.75],
  [0.075, 0.05],
  [0.17, 0.9],
  [0.185, 0.15],
  [0.32, 0.1],
  [0.45, 0.55],
  [1, 1],
]

/** Studio light level on page load, 0..1. */
export function houseLights(elapsedMs: number): number {
  const t = clamp01(elapsedMs / HOUSE_MS)
  for (let i = 1; i < STRIKE.length; i++) {
    const [t1, v1] = STRIKE[i]!
    const [t0, v0] = STRIKE[i - 1]!
    if (t <= t1) {
      const k = (t - t0) / (t1 - t0)
      // the last leg eases out so the lights settle rather than stop
      const e = i === STRIKE.length - 1 ? 1 - (1 - k) ** 2 : k
      return v0 + (v1 - v0) * e
    }
  }
  return 1
}
