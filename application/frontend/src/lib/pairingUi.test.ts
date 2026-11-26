import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createToastQueue, newAnnouncements, roomSuggestions } from './pairingUi'

describe('newAnnouncements', () => {
  const s = (mac: string) => ({ mac, proposedId: `light-${mac}`, model: 'm', fw: '1', firstSeenAt: '', lastSeenAt: '' })

  it('reports nothing for the sessions already there when the page loaded', () => {
    expect(newAnnouncements(null, [s('a'), s('b')])).toEqual([])
  })

  it('reports only macs not seen before', () => {
    expect(newAnnouncements(new Set(['a']), [s('a'), s('b')]).map((x) => x.mac)).toEqual(['b'])
  })

  it('does not report a repeat hello from the same board', () => {
    expect(newAnnouncements(new Set(['a', 'b']), [s('a'), s('b')])).toEqual([])
  })
})

describe('roomSuggestions', () => {
  it('puts rooms already in use first, without duplicates, then common rooms', () => {
    const out = roomSuggestions(['ห้องครัว', 'โรงรถ', 'ห้องครัว'], '')
    expect(out[0]).toBe('ห้องครัว')
    expect(out[1]).toBe('โรงรถ')
    expect(out.filter((r) => r === 'ห้องครัว')).toHaveLength(1)
    expect(out).toContain('ห้องนั่งเล่น')
  })

  it('filters by what is typed and hides an exact match', () => {
    expect(roomSuggestions([], 'ห้องน')).toEqual(['ห้องนั่งเล่น', 'ห้องนอน', 'ห้องน้ำ'])
    expect(roomSuggestions([], 'ห้องนอน')).not.toContain('ห้องนอน')
  })

  it('caps the list at 6', () => {
    expect(roomSuggestions([], '').length).toBeLessThanOrEqual(6)
  })
})

describe('createToastQueue', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('dismisses a toast after its timeout', () => {
    const q = createToastQueue()
    q.push({ message: 'hi', timeoutMs: 1000 })
    expect(q.items.value).toHaveLength(1)
    vi.advanceTimersByTime(1001)
    expect(q.items.value).toHaveLength(0)
  })

  it('replaces a toast with the same key instead of stacking it', () => {
    const q = createToastQueue()
    q.push({ key: 'k', message: 'one' })
    q.push({ key: 'k', message: 'two' })
    expect(q.items.value.map((t) => t.message)).toEqual(['two'])
  })

  it('keeps at most 3, dropping the oldest', () => {
    const q = createToastQueue()
    for (const m of ['1', '2', '3', '4']) q.push({ message: m })
    expect(q.items.value.map((t) => t.message)).toEqual(['2', '3', '4'])
  })

  it('dismiss(key) removes it straight away', () => {
    const q = createToastQueue()
    q.push({ key: 'k', message: 'x' })
    q.dismiss('k')
    expect(q.items.value).toHaveLength(0)
  })
})
