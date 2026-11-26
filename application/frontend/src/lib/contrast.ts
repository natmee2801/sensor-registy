/** The palette from the design spec; tokens.css mirrors these values. */
export const TOKENS = {
  soldermask: '#0F2A20',
  fibreglass: '#C9C2A0',
  copper: '#B8733A',
  filament: '#FFC56E',
  silk: '#EEEBE0',
  dead: '#5E6A6E',
  danger: '#C2554A',
} as const

const channel = (c: number) => {
  const s = c / 255
  return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4
}

const luminance = (hex: string) => {
  const n = parseInt(hex.replace('#', ''), 16)
  const r = channel((n >> 16) & 0xff)
  const g = channel((n >> 8) & 0xff)
  const b = channel(n & 0xff)
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}

/** WCAG 2.x contrast ratio between two #RRGGBB colours (1..21). */
export function contrastRatio(fgHex: string, bgHex: string): number {
  const a = luminance(fgHex)
  const b = luminance(bgHex)
  const [hi, lo] = a > b ? [a, b] : [b, a]
  return (hi + 0.05) / (lo + 0.05)
}
