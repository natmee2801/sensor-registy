import * as THREE from 'three'
import type { BoardVisual } from './types'

// SSD1306: 128 × 64 pixels, drawn at ×4 so Thai marks stay readable up close
const SCALE = 4
const W = 128 * SCALE
const H = 64 * SCALE
const INK = '#cfe9ff'

export interface OledTexture {
  canvas: HTMLCanvasElement
  texture: THREE.CanvasTexture
}

export function createOledTexture(): OledTexture {
  const canvas = document.createElement('canvas')
  canvas.width = W
  canvas.height = H
  const texture = new THREE.CanvasTexture(canvas)
  texture.colorSpace = THREE.SRGBColorSpace
  texture.anisotropy = 4
  return { canvas, texture }
}

let fontsReady: Promise<unknown> | null = null
const whenFontsReady = () => (fontsReady ??= document.fonts?.ready ?? Promise.resolve())

export function drawOled(tex: OledTexture, oled: BoardVisual['oled']): void {
  const paint = () => {
    const ctx = tex.canvas.getContext('2d')
    if (!ctx) return
    ctx.fillStyle = '#000'
    ctx.fillRect(0, 0, W, H)
    if (oled.on) {
      ctx.fillStyle = INK
      ctx.textBaseline = 'alphabetic'
      ctx.font = `700 ${11 * SCALE}px "Bai Jamjuree", sans-serif`
      ctx.fillText(oled.lines[0], 4 * SCALE, 15 * SCALE, 120 * SCALE)
      ctx.font = `500 ${11 * SCALE}px "Bai Jamjuree", sans-serif`
      ctx.fillText(oled.lines[1], 4 * SCALE, 35 * SCALE, 120 * SCALE)
      ctx.fillRect(4 * SCALE, 42 * SCALE, 120 * SCALE, SCALE / 2)
      ctx.font = `700 ${10 * SCALE}px "Bai Jamjuree", sans-serif`
      ctx.fillText(oled.lines[2], 4 * SCALE, 58 * SCALE, 120 * SCALE)
    }
    tex.texture.needsUpdate = true
  }
  paint()
  // repaint once the webfont has arrived; the first paint may have used the fallback face
  void whenFontsReady().then(paint)
}
