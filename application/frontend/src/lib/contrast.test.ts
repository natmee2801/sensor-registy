import { describe, expect, it } from 'vitest'
import { contrastRatio, TOKENS } from './contrast'

describe('contrastRatio', () => {
  it('is 21 for black on white', () => {
    expect(contrastRatio('#000000', '#FFFFFF')).toBeCloseTo(21, 2)
  })

  it('is symmetric', () => {
    expect(contrastRatio('#FFFFFF', '#000000')).toBeCloseTo(21, 2)
  })
})

describe('palette', () => {
  it('keeps body text far above AAA on soldermask', () => {
    expect(contrastRatio(TOKENS.silk, TOKENS.soldermask)).toBeGreaterThanOrEqual(7)
  })

  it('keeps copper controls at the 3:1 UI-component minimum', () => {
    expect(contrastRatio(TOKENS.copper, TOKENS.soldermask)).toBeGreaterThanOrEqual(3)
  })

  it('keeps on-state filament text readable', () => {
    expect(contrastRatio(TOKENS.filament, TOKENS.soldermask)).toBeGreaterThanOrEqual(4.5)
  })

  it('keeps secondary fibreglass text readable', () => {
    expect(contrastRatio(TOKENS.fibreglass, TOKENS.soldermask)).toBeGreaterThanOrEqual(4.5)
  })

  it('keeps the danger colour visible as a control', () => {
    expect(contrastRatio(TOKENS.danger, TOKENS.soldermask)).toBeGreaterThanOrEqual(3)
  })
})
