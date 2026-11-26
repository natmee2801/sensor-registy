import type { Device } from '@/types/device'
import type { BoardVisual } from './types'

const OLED_LOCATION_MAX = 16
const segmenter = new Intl.Segmenter('th', { granularity: 'grapheme' })

/** Cut `text` to at most `max` graphemes, the last one being `…`. Thai marks stay with their base. */
export function truncateGraphemes(text: string, max: number): string {
  const parts = [...segmenter.segment(text)].map((s) => s.segment)
  if (parts.length <= max) return text
  return parts.slice(0, Math.max(0, max - 1)).join('') + '…'
}

const onOff = (on: boolean) => (on ? 'ON' : 'OFF')

/** What the scene should show for one device. Offline boards are dark regardless of stored isOn. */
export function toBoardVisual(device: Device, pending: boolean): BoardVisual {
  const { isOnline, outputs } = device.state
  if (!isOnline) {
    return {
      online: false,
      pending,
      bulbs: { out1: false, out2: false },
      oled: { on: false, lines: ['', '', ''] },
    }
  }
  return {
    online: true,
    pending,
    bulbs: { out1: outputs.out1.isOn, out2: outputs.out2.isOn },
    oled: {
      on: true,
      lines: [
        device.id,
        truncateGraphemes(device.location, OLED_LOCATION_MAX),
        `K1 ${onOff(outputs.out1.isOn)}  K2 ${onOff(outputs.out2.isOn)}`,
      ],
    },
  }
}
