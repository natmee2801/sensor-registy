import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { parseKicadLayout } from './kicadLayout.ts'

const pcbPath = fileURLToPath(
  new URL('../../../../hardware/wallbox-2ch/wallbox-2ch.kicad_pcb', import.meta.url),
)
const layout = parseKicadLayout(readFileSync(pcbPath, 'utf8'))

describe('parseKicadLayout', () => {
  it('takes the largest Edge.Cuts rect as the board outline', () => {
    expect(layout.outline).toEqual({ x0: 95.4, y0: 95, x1: 213.5, y1: 155 })
  })

  it('places footprints by their own (at …), not their properties', () => {
    expect(layout.footprints.U1).toMatchObject({ ref: 'U1', x: 157.82, y: 107, rot: 0 })
    expect(layout.footprints.J5).toMatchObject({ ref: 'J5', x: 194.69, y: 122, rot: 0 })
    expect(layout.footprints.K1).toEqual({ ref: 'K1', x: 121.2, y: 132, rot: 90 })
    expect(layout.footprints.K2).toEqual({ ref: 'K2', x: 139.3, y: 132, rot: 90 })
  })

  it('finds every footprint on the board', () => {
    expect(Object.keys(layout.footprints)).toHaveLength(20)
  })

  it('reports the standard board thickness', () => {
    expect(layout.thicknessMm).toBe(1.6)
  })

  it('gives the F.Fab body rectangle in board coordinates for parts without a 3D model', () => {
    // NodeMCU Amica module: 26 × 48 mm, long side along board y
    expect(layout.footprints.U1!.body).toEqual({ x0: 156.25, y0: 100.78, x1: 182.25, y1: 148.78 })
    // OLED socket module, ~27 × 28 mm
    expect(layout.footprints.J5!.body).toEqual({ x0: 184.85, y0: 120.5, x1: 212.15, y1: 148.3 })
  })
})
