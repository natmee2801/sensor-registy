/** A footprint's placement in KiCad board coordinates (mm, y grows downward). */
export interface FootprintPlacement {
  ref: string
  x: number
  y: number
  /** degrees, counter-clockwise as KiCad stores it */
  rot: number
  /** F.Fab body rectangle in board mm, when the footprint has one */
  body?: { x0: number; y0: number; x1: number; y1: number }
}

/** Everything the scene needs to draw one board. Derived from store state only. */
export interface BoardVisual {
  online: boolean
  pending: boolean
  /** always false while offline */
  bulbs: { out1: boolean; out2: boolean }
  oled: { on: boolean; lines: [string, string, string] }
}

export interface BoardLayout {
  /** Edge.Cuts outer rectangle, mm */
  outline: { x0: number; y0: number; x1: number; y1: number }
  thicknessMm: number
  footprints: Record<string, FootprintPlacement>
}
