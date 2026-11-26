export interface RailSlot {
  id: string
  /** position relative to the focused board: 0 = focus, -2..2 drawn */
  slot: number
}

/** The boards to draw: the focused one plus up to `radius` neighbours each side. */
export function railWindow(ids: string[], focus: number, radius = 2): RailSlot[] {
  const out: RailSlot[] = []
  for (let i = Math.max(0, focus - radius); i <= Math.min(ids.length - 1, focus + radius); i++) {
    out.push({ id: ids[i]!, slot: i - focus })
  }
  return out
}

/** Where focus should be after the list changed: same device if it survived, else its neighbour. */
export function clampFocus(ids: string[], prevFocusId: string | null, prevIndex: number): number {
  if (ids.length === 0) return -1
  if (prevFocusId !== null) {
    const i = ids.indexOf(prevFocusId)
    if (i !== -1) return i
  }
  return Math.min(Math.max(0, prevIndex), ids.length - 1)
}
