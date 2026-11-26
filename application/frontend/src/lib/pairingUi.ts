import { ref, type Ref } from 'vue'
import type { PairingSession } from '@/types/device'

/**
 * Sessions whose MAC was not in `known`. `known` is null until the first list has arrived, so the
 * boards already waiting when the page loads don't each pop a notification.
 */
export function newAnnouncements(known: Set<string> | null, sessions: PairingSession[]): PairingSession[] {
  if (!known) return []
  return sessions.filter((s) => !known.has(s.mac))
}

const COMMON_ROOMS = ['ห้องนั่งเล่น', 'ห้องนอน', 'ห้องครัว', 'ห้องน้ำ', 'หน้าบ้าน', 'โรงรถ', 'ห้องทำงาน', 'ระเบียง']
const MAX_SUGGESTIONS = 6

/** Rooms to offer as one-tap picks: the ones in use first, then common rooms, filtered by `typed`. */
export function roomSuggestions(inUse: string[], typed: string): string[] {
  const q = typed.trim()
  const seen = new Set<string>()
  const out: string[] = []
  for (const r of [...inUse, ...COMMON_ROOMS]) {
    const room = r.trim()
    if (!room || seen.has(room)) continue
    seen.add(room)
    if (room === q) continue
    if (q && !room.includes(q)) continue
    out.push(room)
  }
  return out.slice(0, MAX_SUGGESTIONS)
}

export interface Toast {
  key: string
  message: string
  detail?: string
  tone?: 'info' | 'success'
  action?: { label: string; run: () => void }
}

export interface ToastInput extends Omit<Toast, 'key'> {
  key?: string
  /** 0 keeps it until dismissed */
  timeoutMs?: number
}

const MAX_TOASTS = 3
let seq = 0

export function createToastQueue() {
  const items: Ref<Toast[]> = ref([])
  const timers = new Map<string, ReturnType<typeof setTimeout>>()

  const dismiss = (key: string) => {
    clearTimeout(timers.get(key))
    timers.delete(key)
    items.value = items.value.filter((t) => t.key !== key)
  }

  const push = ({ timeoutMs = 7000, ...input }: ToastInput): string => {
    const key = input.key ?? `toast-${++seq}`
    const toast: Toast = { ...input, key }
    clearTimeout(timers.get(key))
    const rest = items.value.filter((t) => t.key !== key)
    const next = [...rest, toast]
    for (const dropped of next.slice(0, Math.max(0, next.length - MAX_TOASTS))) {
      clearTimeout(timers.get(dropped.key))
      timers.delete(dropped.key)
    }
    items.value = next.slice(-MAX_TOASTS)
    if (timeoutMs > 0) timers.set(key, setTimeout(() => dismiss(key), timeoutMs))
    return key
  }

  return { items, push, dismiss }
}

/** App-wide queue, rendered by ToastStack. */
export const toasts = createToastQueue()
