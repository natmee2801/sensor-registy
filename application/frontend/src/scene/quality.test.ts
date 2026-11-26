import { describe, expect, it } from 'vitest'
import { pickTier, QualityGovernor, type TierInput } from './quality'

const desktop: TierInput = { webgl: true, renderer: 'ANGLE (NVIDIA GeForce RTX 3060)', cores: 8, dpr: 1, mobile: false }

describe('pickTier', () => {
  it('is off without WebGL', () => {
    expect(pickTier({ ...desktop, webgl: false })).toBe('off')
  })

  it('is low on a software renderer', () => {
    expect(pickTier({ ...desktop, renderer: 'Google SwiftShader' })).toBe('low')
    expect(pickTier({ ...desktop, renderer: 'llvmpipe (LLVM 15)' })).toBe('low')
  })

  it('is low on a phone with 4 cores or fewer', () => {
    expect(pickTier({ ...desktop, mobile: true, cores: 4, dpr: 3 })).toBe('low')
  })

  it('is high on a capable desktop', () => {
    expect(pickTier(desktop)).toBe('high')
  })
})

describe('QualityGovernor', () => {
  const feed = (g: QualityGovernor, frames: number, dt: number) => {
    let t = g.tier
    for (let i = 0; i < frames; i++) t = g.frame(dt)
    return t
  }

  it('drops high to low after ~3 s under 30 fps', () => {
    expect(feed(new QualityGovernor('high'), 200, 40)).toBe('low')
  })

  it('keeps high when frames are fast', () => {
    expect(feed(new QualityGovernor('high'), 400, 16)).toBe('high')
  })

  it('never drops below low on frame rate alone', () => {
    expect(feed(new QualityGovernor('low'), 400, 80)).toBe('low')
  })

  it('gives up on WebGL after a second context loss', () => {
    const g = new QualityGovernor('high')
    expect(g.contextLost()).toBe('high')
    expect(g.contextLost()).toBe('off')
  })

  it('goes off when a context restore fails', () => {
    expect(new QualityGovernor('low').contextRestoreFailed()).toBe('off')
  })

  it('takes a tier set by hand and governs from there', () => {
    const g = new QualityGovernor('high')
    g.set('low')
    expect(g.tier).toBe('low')
    g.set('high')
    expect(feed(g, 200, 40)).toBe('low')
  })
})
