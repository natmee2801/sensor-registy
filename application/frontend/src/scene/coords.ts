import type { BoardLayout } from './types'

/**
 * KiCad board mm → scene metres. The board is centred at the origin and lies in the XZ plane
 * (+Y up). KiCad's y grows down the page, which becomes +z (towards the viewer).
 */
export function kicadToScene(xMm: number, yMm: number, outline: BoardLayout['outline']): { x: number; z: number } {
  const cx = (outline.x0 + outline.x1) / 2
  const cy = (outline.y0 + outline.y1) / 2
  return { x: (xMm - cx) / 1000, z: (yMm - cy) / 1000 }
}
