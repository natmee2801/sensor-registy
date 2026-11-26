import { describe, expect, it } from 'vitest'
import { createDefaultState, type Device } from '@/types/device'
import { toBoardVisual, truncateGraphemes } from './boardState'

const makeDevice = (opts: { online: boolean; out1: boolean; out2: boolean; location?: string }): Device => {
  const state = createDefaultState()
  state.isOnline = opts.online
  state.outputs.out1.isOn = opts.out1
  state.outputs.out2.isOn = opts.out2
  return { id: 'light-a1b2c3', location: opts.location ?? 'ห้องนอน', createdAt: '2026-11-01T00:00:00Z', state }
}

const THAI_MARKS = /[ัิ-ฺ็-๎]/u

describe('toBoardVisual', () => {
  it('lights only out1 for หลอดที่1 and reports it on the OLED', () => {
    const v = toBoardVisual(makeDevice({ online: true, out1: true, out2: false }), false)
    expect(v.bulbs).toEqual({ out1: true, out2: false })
    expect(v.oled.on).toBe(true)
    expect(v.oled.lines).toEqual(['light-a1b2c3', 'ห้องนอน', 'K1 ON  K2 OFF'])
  })

  it('lights both bulbs for หลอดที่2 (high)', () => {
    const v = toBoardVisual(makeDevice({ online: true, out1: true, out2: true }), false)
    expect(v.bulbs).toEqual({ out1: true, out2: true })
  })

  it('goes dark when the device is offline, whatever the stored isOn says', () => {
    const v = toBoardVisual(makeDevice({ online: false, out1: true, out2: true }), false)
    expect(v.online).toBe(false)
    expect(v.bulbs).toEqual({ out1: false, out2: false })
    expect(v.oled).toEqual({ on: false, lines: ['', '', ''] })
  })

  it('passes the pending flag through', () => {
    expect(toBoardVisual(makeDevice({ online: true, out1: false, out2: false }), true).pending).toBe(true)
  })

  it('truncates a long Thai location on the OLED', () => {
    const v = toBoardVisual(
      makeDevice({ online: true, out1: false, out2: false, location: 'ห้องนอนชั้นสองฝั่งทิศตะวันออก' }),
      false,
    )
    expect(v.oled.lines[1].endsWith('…')).toBe(true)
  })
})

describe('truncateGraphemes', () => {
  const graphemes = (s: string) => [...new Intl.Segmenter('th', { granularity: 'grapheme' }).segment(s)]

  it('cuts to max graphemes including the ellipsis', () => {
    const out = truncateGraphemes('ห้องนอนชั้นสองฝั่งทิศตะวันออก', 8)
    expect(graphemes(out)).toHaveLength(8)
    expect(out.endsWith('…')).toBe(true)
  })

  it('never strands a vowel or tone mark before the ellipsis', () => {
    for (let max = 2; max < 20; max++) {
      const out = truncateGraphemes('ห้องนอนชั้นสองฝั่งทิศตะวันออก', max)
      const before = [...out.slice(0, -1)]
      const prev = graphemes(out.slice(0, -1)).at(-1)?.segment ?? ''
      // the last grapheme kept must start with a base consonant, not a mark
      expect(THAI_MARKS.test(prev[0] ?? '')).toBe(false)
      expect(before.length).toBeGreaterThan(0)
    }
  })

  it('leaves short text alone', () => {
    expect(truncateGraphemes('สั้น', 16)).toBe('สั้น')
  })
})
