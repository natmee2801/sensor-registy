/** A footprint's placement in KiCad board coordinates (mm, y grows downward). */
export interface FootprintPlacement {
  ref: string
  x: number
  y: number
  /** degrees, counter-clockwise as KiCad stores it */
  rot: number
}

export interface BoardLayout {
  /** Edge.Cuts outer rectangle, mm */
  outline: { x0: number; y0: number; x1: number; y1: number }
  thicknessMm: number
  footprints: Record<string, FootprintPlacement>
}
