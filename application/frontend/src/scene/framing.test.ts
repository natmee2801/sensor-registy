import { describe, expect, it } from 'vitest'
import { framingScale, REF_ASPECT, V_FILL } from './framing'

const none = { left: 0, right: 0, top: 0, bottom: 0 }

describe('framingScale', () => {
  it('keeps the tuned distance when the free width is at least the reference', () => {
    expect(framingScale(1440, 900, none)).toBe(1)
    expect(framingScale(1440, 900, { ...none, left: 420 })).toBe(1)
  })

  // the view offset only shifts the frustum, so board size in px follows the FULL canvas height
  it('fits the width: free width over full canvas height', () => {
    const s = framingScale(390, 844, { ...none, bottom: 244 })
    expect(s).toBeCloseTo(REF_ASPECT / (390 / 844), 5)
  })

  it('fits the height when a tall panel leaves a short free band', () => {
    // 1440 wide, only 300 of 900 px free → height limits, not width
    const s = framingScale(1440, 900, { ...none, bottom: 600 })
    expect(s).toBeCloseTo((900 / 300) * V_FILL, 5)
  })

  it('takes a per-pose reference so a loosely framed pose pulls back less', () => {
    const tight = framingScale(390, 844, none)
    const loose = framingScale(390, 844, none, 0.8)
    expect(loose).toBeCloseTo(0.8 / (390 / 844), 5)
    expect(loose).toBeLessThan(tight)
  })

  it('never pulls back more than 2.6×', () => {
    expect(framingScale(200, 2000, none)).toBe(2.6)
  })

  it('treats a free area of zero or less as the cap, not a crash', () => {
    expect(framingScale(300, 300, { ...none, left: 400 })).toBe(2.6)
  })
})
