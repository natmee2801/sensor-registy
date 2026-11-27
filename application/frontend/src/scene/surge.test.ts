import { describe, expect, it } from 'vitest'
import { HOUSE_MS, IGNITE_MS, SURGE_MS, houseLights, igniteLevel, surgeFront } from './surge'

describe('surgeFront', () => {
  it('runs from the terminal (0) to the bulb (1) over SURGE_MS', () => {
    expect(surgeFront(0)).toBe(0)
    expect(surgeFront(SURGE_MS)).toBe(1)
    expect(surgeFront(SURGE_MS * 3)).toBe(1)
    expect(surgeFront(-10)).toBe(0)
  })

  it('only moves forwards', () => {
    let prev = -1
    for (let t = 0; t <= SURGE_MS; t += 10) {
      const f = surgeFront(t)
      expect(f).toBeGreaterThanOrEqual(prev)
      prev = f
    }
  })
})

describe('igniteLevel', () => {
  it('stays dark until the current reaches the bulb', () => {
    expect(igniteLevel(0)).toBe(0)
    expect(igniteLevel(SURGE_MS - 1)).toBe(0)
  })

  it('flashes brighter than steady, then settles on exactly 1', () => {
    let peak = 0
    for (let t = SURGE_MS; t <= SURGE_MS + IGNITE_MS; t += 5) peak = Math.max(peak, igniteLevel(t))
    expect(peak).toBeGreaterThan(1.3)
    expect(igniteLevel(SURGE_MS + IGNITE_MS)).toBe(1)
    expect(igniteLevel(SURGE_MS + IGNITE_MS + 500)).toBe(1)
  })
})

describe('houseLights', () => {
  it('starts dark and ends fully on', () => {
    expect(houseLights(0)).toBe(0)
    expect(houseLights(HOUSE_MS)).toBe(1)
    expect(houseLights(HOUSE_MS + 1000)).toBe(1)
  })

  it('strikes with at least one flicker before it holds', () => {
    // a flicker: the level falls well below a peak it already reached, then comes back
    let peak = 0
    let deepest = 0
    for (let t = 0; t <= HOUSE_MS; t += 5) {
      const v = houseLights(t)
      peak = Math.max(peak, v)
      deepest = Math.max(deepest, peak - v)
    }
    expect(deepest).toBeGreaterThan(0.5)
  })

  it('never goes outside 0..1', () => {
    for (let t = -50; t <= HOUSE_MS + 50; t += 7) {
      expect(houseLights(t)).toBeGreaterThanOrEqual(0)
      expect(houseLights(t)).toBeLessThanOrEqual(1)
    }
  })
})
