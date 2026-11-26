import { describe, expect, it } from 'vitest'
import { detectClaims, resolveView } from './view'

const known = (id: string) => id === 'x'
const none = () => false

describe('resolveView', () => {
  it('holds on loading when a detail link opens before the device list arrives', () => {
    expect(resolveView({ name: 'device-detail', id: 'x' }, false, none, null)).toEqual({ kind: 'loading' })
  })

  it('shows not-found for an unknown id once loaded', () => {
    expect(resolveView({ name: 'device-detail', id: 'nope' }, true, known, null)).toEqual({ kind: 'notFound', id: 'nope' })
  })

  it('shows the detail of a known device', () => {
    expect(resolveView({ name: 'device-detail', id: 'x' }, true, known, null)).toEqual({ kind: 'detail', id: 'x' })
  })

  it('shows the pairing view for the pairing tab', () => {
    expect(resolveView({ name: 'devices', tab: 'pairing' }, true, known, 'x')).toEqual({ kind: 'pairing' })
  })

  it('shows the rail with the current focus on the device list', () => {
    expect(resolveView({ name: 'devices' }, true, known, 'x')).toEqual({ kind: 'list', focusId: 'x' })
  })
})

describe('detectClaims', () => {
  it('reports a MAC that left pairing and now belongs to a device', () => {
    expect(detectClaims(['aa'], [], [{ id: 'light-aa', mac: 'aa' }])).toEqual([{ mac: 'aa', deviceId: 'light-aa' }])
  })

  it('ignores a session that simply expired', () => {
    expect(detectClaims(['aa'], [], [])).toEqual([])
  })

  it('ignores sessions that are still waiting', () => {
    expect(detectClaims(['aa', 'bb'], ['bb'], [{ id: 'light-aa', mac: 'aa' }])).toEqual([{ mac: 'aa', deviceId: 'light-aa' }])
  })

  it('matches MACs case-insensitively', () => {
    expect(detectClaims(['AA:BB'], [], [{ id: 'light-aabb', mac: 'aa:bb' }])).toEqual([{ mac: 'AA:BB', deviceId: 'light-aabb' }])
  })
})
