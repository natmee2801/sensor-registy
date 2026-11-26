export type View =
  | { kind: 'loading' }
  | { kind: 'list'; focusId: string | null }
  | { kind: 'detail'; id: string }
  | { kind: 'notFound'; id: string }
  | { kind: 'pairing' }

export interface RouteInfo {
  name: string
  id?: string
  tab?: string
}

/** What the camera should show for the current route and data. */
export function resolveView(
  route: RouteInfo,
  loaded: boolean,
  hasDevice: (id: string) => boolean,
  focusId: string | null,
): View {
  if (route.name === 'device-detail' && route.id) {
    if (hasDevice(route.id)) return { kind: 'detail', id: route.id }
    return loaded ? { kind: 'notFound', id: route.id } : { kind: 'loading' }
  }
  if (route.tab === 'pairing') return { kind: 'pairing' }
  return { kind: 'list', focusId }
}

/** MACs that left the pairing list because they became a device (not because they expired). */
export function detectClaims(
  prevMacs: string[],
  nextMacs: string[],
  devices: { id: string; mac: string | null }[],
): { mac: string; deviceId: string }[] {
  const still = new Set(nextMacs.map((m) => m.toLowerCase()))
  const byMac = new Map(devices.filter((d) => d.mac).map((d) => [d.mac!.toLowerCase(), d.id]))
  const out: { mac: string; deviceId: string }[] = []
  for (const mac of prevMacs) {
    const key = mac.toLowerCase()
    if (still.has(key)) continue
    const deviceId = byMac.get(key)
    if (deviceId) out.push({ mac, deviceId })
  }
  return out
}

/** Whether two resolved views put the camera in the same place (list focus moves the rail, not the camera). */
export function sameView(a: View, b: View): boolean {
  if (a.kind !== b.kind) return false
  if (a.kind === 'detail' && b.kind === 'detail') return a.id === b.id
  if (a.kind === 'notFound' && b.kind === 'notFound') return a.id === b.id
  return true
}
