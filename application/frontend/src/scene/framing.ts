export interface Insets {
  left: number
  right: number
  top: number
  bottom: number
}

/** Free width ÷ canvas height the camera poses were tuned at: desktop 1440×900 minus a side panel. */
export const REF_ASPECT = 1.1
/** Share of the canvas height the board spans at the tuned poses. */
export const V_FILL = 0.75
const MAX_SCALE = 2.6

/**
 * How much farther the camera sits than its tuned pose so the board fits the canvas area left
 * free by DOM panels. The view offset only shifts the frustum, so the board's size in pixels
 * follows the full canvas height: width fits when free width / h ≥ REF_ASPECT, height fits when
 * the free height ≥ V_FILL · h. 1 on wide screens, > 1 on narrow or panel-heavy ones.
 * `refAspect` is per pose: a loosely framed pose (the rail) needs less width than the detail close-up.
 */
export function framingScale(w: number, h: number, insets: Insets, refAspect = REF_ASPECT): number {
  const fw = w - insets.left - insets.right
  const fh = h - insets.top - insets.bottom
  if (fw <= 0 || fh <= 0) return MAX_SCALE
  const byWidth = refAspect / (fw / h)
  const byHeight = (h / fh) * V_FILL
  return Math.min(MAX_SCALE, Math.max(1, byWidth, byHeight))
}
