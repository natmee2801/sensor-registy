import { describe, expect, it } from 'vitest'
import { kicadToScene } from './coords'

const outline = { x0: 95.4, y0: 95, x1: 213.5, y1: 155 }

describe('kicadToScene', () => {
  it('maps the board centre to the origin', () => {
    const p = kicadToScene(154.45, 125, outline)
    expect(p.x).toBeCloseTo(0, 9)
    expect(p.z).toBeCloseTo(0, 9)
  })

  it('converts millimetres to metres along x', () => {
    expect(kicadToScene(213.5, 125, outline).x).toBeCloseTo(0.05905, 6)
  })

  it('maps KiCad y-down to +z towards the viewer', () => {
    expect(kicadToScene(154.45, 155, outline).z).toBeCloseTo(0.03, 6)
  })
})
