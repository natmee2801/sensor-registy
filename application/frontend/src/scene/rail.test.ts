import { describe, expect, it } from 'vitest'
import { clampFocus, railWindow } from './rail'

const ids = (n: number) => Array.from({ length: n }, (_, i) => `d${i}`)

describe('railWindow', () => {
  it('is empty without devices', () => {
    expect(railWindow([], 0)).toEqual([])
  })

  it('shows a single device in focus', () => {
    expect(railWindow(['a'], 0)).toEqual([{ id: 'a', slot: 0 }])
  })

  it('has no slots before the first device', () => {
    expect(railWindow(ids(10), 0).map((s) => s.slot)).toEqual([0, 1, 2])
  })

  it('draws focus ± 2 in the middle of a long list', () => {
    expect(railWindow(ids(10), 5)).toEqual([
      { id: 'd3', slot: -2 },
      { id: 'd4', slot: -1 },
      { id: 'd5', slot: 0 },
      { id: 'd6', slot: 1 },
      { id: 'd7', slot: 2 },
    ])
  })
})

describe('clampFocus', () => {
  it('follows the focused device to its new index', () => {
    expect(clampFocus(['x', 'b', 'a'], 'a', 0)).toBe(2)
  })

  it('moves to the neighbour when the focused device is removed', () => {
    // [a, b, c] with c focused at index 2, then c is deleted
    expect(clampFocus(['a', 'b'], 'c', 2)).toBe(1)
  })

  it('keeps the same slot when a middle device is removed', () => {
    expect(clampFocus(['a', 'c'], 'b', 1)).toBe(1)
  })

  it('is -1 with no devices', () => {
    expect(clampFocus([], 'a', 0)).toBe(-1)
  })
})
