import { describe, expect, it } from 'vitest'
import { framingScale, REF_ASPECT } from './framing'

const none = { left: 0, right: 0, top: 0, bottom: 0 }

describe('framingScale', () => {
  it('keeps the tuned distance when the free area is at least as wide as the reference', () => {
    expect(framingScale(1440, 900, none)).toBe(1)
    expect(framingScale(1440, 900, { ...none, left: 420 })).toBe(1)
  })

  it('pulls back by the aspect shortfall on a narrow free area', () => {
    // 390 × 600 free → aspect 0.65
    const s = framingScale(390, 844, { ...none, bottom: 244 })
    expect(s).toBeCloseTo(REF_ASPECT / 0.65, 5)
  })

  it('never pulls back more than 2.6×', () => {
    expect(framingScale(200, 2000, none)).toBe(2.6)
  })

  it('treats a free area of zero or less as the cap, not a crash', () => {
    expect(framingScale(300, 300, { ...none, left: 400 })).toBe(2.6)
  })
})
