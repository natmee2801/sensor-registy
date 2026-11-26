export interface Insets {
  left: number
  right: number
  top: number
  bottom: number
}

/** Free-area aspect (w/h) the camera poses were tuned at: desktop 1440×900 minus the left panel. */
export const REF_ASPECT = 1.1
const MAX_SCALE = 2.6

/**
 * How much farther the camera sits than its tuned pose so the board still fits the width of
 * the canvas area left free by DOM panels. 1 on wide screens, > 1 on narrow portrait ones.
 */
export function framingScale(w: number, h: number, insets: Insets): number {
  const fw = w - insets.left - insets.right
  const fh = h - insets.top - insets.bottom
  if (fw <= 0 || fh <= 0) return MAX_SCALE
  const aspect = fw / fh
  return aspect >= REF_ASPECT ? 1 : Math.min(MAX_SCALE, REF_ASPECT / aspect)
}
