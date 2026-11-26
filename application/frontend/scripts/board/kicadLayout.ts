import type { BoardLayout, FootprintPlacement } from '../../src/scene/types.ts'

type SExpr = string | SExpr[]

const tokenize = (src: string): string[] => {
  const tokens: string[] = []
  const re = /\s*(\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+)/gy
  let m: RegExpExecArray | null
  while ((m = re.exec(src)) !== null) tokens.push(m[1]!)
  return tokens
}

const parse = (src: string): SExpr => {
  const tokens = tokenize(src)
  let i = 0
  const read = (): SExpr => {
    const t = tokens[i++]!
    if (t !== '(') return t.startsWith('"') ? t.slice(1, -1) : t
    const list: SExpr[] = []
    while (tokens[i] !== ')') list.push(read())
    i++
    return list
  }
  return read()
}

const children = (node: SExpr, head: string): SExpr[][] =>
  Array.isArray(node)
    ? (node.filter((c) => Array.isArray(c) && c[0] === head) as SExpr[][])
    : []

const num = (v: SExpr | undefined, fallback = 0): number =>
  typeof v === 'string' ? Number(v) : fallback

const round = (v: number) => Math.round(v * 1000) / 1000

/** Footprint-local rect corners → axis-aligned board rect. KiCad rotates counter-clockwise on a y-down page. */
const bodyRect = (p: FootprintPlacement, s: SExpr[], e: SExpr[]) => {
  const rad = (p.rot * Math.PI) / 180
  const cos = Math.cos(rad)
  const sin = Math.sin(rad)
  const corners = [
    [num(s[1]), num(s[2])],
    [num(e[1]), num(s[2])],
    [num(s[1]), num(e[2])],
    [num(e[1]), num(e[2])],
  ].map(([lx, ly]) => [p.x + lx! * cos + ly! * sin, p.y - lx! * sin + ly! * cos] as const)
  const xs = corners.map((c) => c[0])
  const ys = corners.map((c) => c[1])
  return {
    x0: round(Math.min(...xs)),
    y0: round(Math.min(...ys)),
    x1: round(Math.max(...xs)),
    y1: round(Math.max(...ys)),
  }
}

export function parseKicadLayout(src: string): BoardLayout {
  const root = parse(src)

  let outline: BoardLayout['outline'] | null = null
  let bestArea = -1
  for (const rect of children(root, 'gr_rect')) {
    const layer = children(rect, 'layer')[0]?.[1]
    if (layer !== 'Edge.Cuts') continue
    const s = children(rect, 'start')[0]!
    const e = children(rect, 'end')[0]!
    const x0 = Math.min(num(s[1]), num(e[1]))
    const y0 = Math.min(num(s[2]), num(e[2]))
    const x1 = Math.max(num(s[1]), num(e[1]))
    const y1 = Math.max(num(s[2]), num(e[2]))
    const area = (x1 - x0) * (y1 - y0)
    if (area > bestArea) {
      bestArea = area
      outline = { x0, y0, x1, y1 }
    }
  }
  if (!outline) throw new Error('no Edge.Cuts rectangle found')

  const general = children(root, 'general')[0]
  const thicknessMm = num(general ? children(general, 'thickness')[0]?.[1] : undefined, 1.6)

  const footprints: Record<string, FootprintPlacement> = {}
  for (const fp of children(root, 'footprint')) {
    const at = children(fp, 'at')[0]
    const refProp = children(fp, 'property').find((p) => p[1] === 'Reference')
    const ref = refProp?.[2]
    if (!at || typeof ref !== 'string') continue
    const placement: FootprintPlacement = { ref, x: num(at[1]), y: num(at[2]), rot: num(at[3]) }
    const fab = children(fp, 'fp_rect').find((r) => children(r, 'layer')[0]?.[1] === 'F.Fab')
    if (fab) placement.body = bodyRect(placement, children(fab, 'start')[0]!, children(fab, 'end')[0]!)
    footprints[ref] = placement
  }

  return { outline, thicknessMm, footprints }
}
