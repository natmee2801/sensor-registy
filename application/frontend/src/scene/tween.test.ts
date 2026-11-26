import { describe, expect, it } from 'vitest'
import { Tween } from './tween'

describe('Tween', () => {
  it('eases from the start value to the target over its duration', () => {
    const t = new Tween(0, 100)
    t.to(1, 0)
    const mid = t.sample(50)
    expect(mid).toBeGreaterThan(0)
    expect(mid).toBeLessThan(1)
    expect(t.sample(100)).toBe(1)
    expect(t.active).toBe(false)
  })

  it('retargets mid-flight and settles on the latest target (rapid toggles)', () => {
    const t = new Tween(0, 100)
    t.to(1, 0)
    t.to(0, 50)
    expect(t.active).toBe(true)
    expect(t.sample(150)).toBe(0)
    expect(t.active).toBe(false)
  })

  it('jumps straight to the target when duration is 0 (reduced motion)', () => {
    const t = new Tween(0, 0)
    t.to(2.5, 10)
    expect(t.sample(10)).toBe(2.5)
    expect(t.active).toBe(false)
  })
})
