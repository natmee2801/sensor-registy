// In-memory fake backend for `npm run dev:mock` — no Express/Mongo/MQTT/ESP needed.
// Same signatures as services/api.ts; behaviour mirrors backend services/devices.ts + pairing.ts
// (guards, Thai error messages, device logs, ack, heartbeat, auto schedule, off-timer, re-pair).
// State lives only in this tab and resets on reload.
import { ApiError, type AppEvent } from './api'
import {
  OUTPUT_IDS,
  createDefaultState,
  type ControlMode,
  type Device,
  type DeviceLog,
  type LogDirection,
  type LogType,
  type OutputId,
  type PairingSession,
} from '@/types/device'

const ACK_DELAY_MS = 350
const HEARTBEAT_MS = 30_000
const HELLO_MS = 5_000
const REBOOT_MS = 2_500
const LOCATION_MAX = 80

const devices = new Map<string, Device>()
const sessions = new Map<string, PairingSession>()
const logs: DeviceLog[] = []
const listeners = new Set<(evt: AppEvent) => void>()
let logSeq = 0

const now = () => new Date()
const iso = (d: Date = now()) => d.toISOString()
const ago = (ms: number) => iso(new Date(Date.now() - ms))
const MIN = 60_000
const HOUR = 60 * MIN
const DAY = 24 * HOUR

const clone = <T>(v: T): T => structuredClone(v)
const latency = () => {
  init()
  return new Promise((r) => setTimeout(r, 120 + Math.random() * 180))
}

const emit = (evt: AppEvent) => {
  for (const fn of listeners) fn(clone(evt))
}
const emitDevice = (d: Device) => emit({ type: 'device_updated', device: d })

const writeLog = (
  deviceId: string,
  type: LogType,
  direction: LogDirection,
  extra: { output?: OutputId; isOn?: boolean; controlMode?: ControlMode; meta?: unknown; at?: string } = {},
) => {
  logs.push({
    _id: `mock-log-${++logSeq}`,
    deviceId,
    type,
    direction,
    output: extra.output ?? null,
    isOn: extra.isOn ?? null,
    controlMode: extra.controlMode ?? null,
    meta: extra.meta ?? null,
    createdAt: extra.at ?? iso(),
  })
}

const notFound = (id: string) => new ApiError(404, 'not_found', `ไม่พบ device "${id}"`)
const stateError = (msg: string) => new ApiError(409, 'state_error', msg)

const mustGet = (id: string): Device => {
  const d = devices.get(id)
  if (!d) throw notFound(id)
  return d
}

const proposedIdFor = (mac: string) => `light-${mac.replace(/:/g, '').slice(-6).toLowerCase()}`

// ---------------------------------------------------------------- schedule

const parseHM = (t: string) => {
  const [h = '0', m = '0'] = t.split(':')
  return Number(h) * 60 + Number(m)
}
const shouldBeOn = (at: Date, onTime: string, offTime: string) => {
  const on = parseHM(onTime)
  const off = parseHM(offTime)
  if (on === off) return false
  const cur = at.getHours() * 60 + at.getMinutes()
  return on < off ? cur >= on && cur < off : cur >= on || cur < off
}

/** flip DB state, log, emit, then "ESP" acks shortly after — same order as backend applyToggle */
const applyToggle = (d: Device, outputId: OutputId, nextOn: boolean, logType: LogType) => {
  const out = d.state.outputs[outputId]
  out.isOn = nextOn
  out.lastUpdatedAt = iso()
  if (!nextOn) out.offTimerEndsAt = null
  writeLog(d.id, logType, 'out', { output: outputId, isOn: nextOn })
  emitDevice(d)
  const cmdId = `mock-cmd-${logSeq}`
  setTimeout(() => {
    const live = devices.get(d.id)
    if (!live || !live.state.isOnline) return
    writeLog(d.id, 'cmd_ack', 'in', { output: outputId, isOn: nextOn, meta: { cmdId, status: 'ok' } })
    emitDevice(live) // backend handleAck emits too — history panels refresh on it
  }, ACK_DELAY_MS)
}

const applyAutoIfNeeded = (d: Device, outputId: OutputId) => {
  const out = d.state.outputs[outputId]
  if (out.controlMode !== 'auto' || !d.state.isOnline) return
  const want = shouldBeOn(now(), out.autoOnTime, out.autoOffTime)
  if (want !== out.isOn) applyToggle(d, outputId, want, want ? 'auto_on' : 'auto_off')
}

// ---------------------------------------------------------------- seed

const makeDevice = (
  id: string,
  location: string,
  mac: string,
  createdAgo: number,
  patch: (s: Device['state']) => void,
): Device => {
  const state = createDefaultState()
  state.mac = mac
  state.isOnline = true
  state.lastSeenAt = ago(Math.random() * 20_000)
  patch(state)
  const d: Device = { id, location, createdAt: ago(createdAgo), state }
  devices.set(id, d)
  writeLog(id, 'paired', 'internal', { meta: { mac }, at: d.createdAt })
  writeLog(id, 'device_online', 'in', { at: ago(createdAgo - 3_000) })
  return d
}

const seedHistory = (id: string, days: number) => {
  for (let i = days; i >= 1; i--) {
    const base = Date.now() - i * DAY
    const on = new Date(base)
    on.setHours(18, 30 + (i % 20), 0, 0)
    const off = new Date(base)
    off.setHours(22, 10 + (i % 40), 0, 0)
    for (const [at, isOn] of [
      [on, true],
      [off, false],
    ] as const) {
      writeLog(id, 'toggle', 'out', { output: 'out1', isOn, at: iso(at) })
      writeLog(id, 'cmd_ack', 'in', { output: 'out1', isOn, at: iso(new Date(at.getTime() + 300)) })
    }
  }
}

const seed = () => {
  const a = makeDevice('light-a1b2c3', 'ห้องนั่งเล่น', 'AA:BB:CC:A1:B2:C3', 20 * DAY, (s) => {
    s.outputs.out1.isOn = true
    s.outputs.out1.lastUpdatedAt = ago(40 * MIN)
  })
  seedHistory(a.id, 6)

  const b = makeDevice('light-d4e5f6', 'ห้องนอนชั้นสอง', 'AA:BB:CC:D4:E5:F6', 18 * DAY, (s) => {
    for (const o of OUTPUT_IDS) {
      s.outputs[o].isOn = true
      s.outputs[o].lastUpdatedAt = ago(5 * MIN)
      s.outputs[o].offTimerEndsAt = iso(new Date(Date.now() + 15 * MIN))
    }
  })
  seedHistory(b.id, 3)

  const c = makeDevice('light-ddeeff', 'ห้องทำงาน', 'AA:BB:CC:DD:EE:FF', 12 * DAY, (s) => {
    for (const o of OUTPUT_IDS) {
      s.outputs[o].controlMode = 'auto'
      s.outputs[o].autoOnTime = '18:00'
      s.outputs[o].autoOffTime = '23:00'
    }
  })
  for (const o of OUTPUT_IDS) applyAutoIfNeeded(c, o)

  makeDevice('light-112233', 'ห้องครัว', 'AA:BB:CC:11:22:33', 7 * DAY, () => {})

  const e = makeDevice('light-0a0b0c', 'หน้าบ้าน', 'AA:BB:CC:0A:0B:0C', 3 * DAY, (s) => {
    s.isOnline = false
    s.lastSeenAt = ago(2 * HOUR)
  })
  writeLog(e.id, 'device_offline', 'in', { at: e.state.lastSeenAt! })

  announce('AA:BB:CC:3A:9E:03')
}

// ---------------------------------------------------------------- pairing / ESP simulation

/** an unpaired ESP starts publishing pair/hello */
const announce = (mac: string, model = 'nodemcu-v3', fw = '1.4.0') => {
  const key = mac.toUpperCase()
  const existing = sessions.get(key)
  const session: PairingSession = existing ?? {
    mac: key,
    proposedId: proposedIdFor(key),
    model,
    fw,
    firstSeenAt: iso(),
    lastSeenAt: iso(),
  }
  session.lastSeenAt = iso()
  sessions.set(key, session)
  emit({ type: 'pair_announced', session })
}

const setOnline = (id: string, online: boolean) => {
  const d = devices.get(id)
  if (!d || d.state.isOnline === online) return
  d.state.isOnline = online
  if (online) {
    d.state.lastSeenAt = iso()
    writeLog(id, 'device_online', 'in')
    for (const o of OUTPUT_IDS) applyAutoIfNeeded(d, o)
  } else {
    writeLog(id, 'device_offline', 'in')
  }
  emitDevice(d)
}

let timersStarted = false
const startTimers = () => {
  if (timersStarted) return
  timersStarted = true

  // pair/hello every 5s from each unclaimed ESP
  setInterval(() => {
    for (const s of sessions.values()) {
      s.lastSeenAt = iso()
      emit({ type: 'pair_announced', session: s })
    }
  }, HELLO_MS)

  // heartbeat + scheduler tick every 30s
  setInterval(() => {
    for (const d of devices.values()) {
      if (!d.state.isOnline) continue
      d.state.lastSeenAt = iso()
      for (const o of OUTPUT_IDS) applyAutoIfNeeded(d, o)
      emitDevice(d)
    }
  }, HEARTBEAT_MS)

  // off-timer expiry (backend checks every 30s; 1s here so demos feel right)
  setInterval(() => {
    const t = Date.now()
    for (const d of devices.values()) {
      for (const o of OUTPUT_IDS) {
        const out = d.state.outputs[o]
        if (!out.offTimerEndsAt || new Date(out.offTimerEndsAt).getTime() > t) continue
        if (d.state.isOnline && out.isOn) {
          applyToggle(d, o, false, 'timer_expired')
        } else {
          out.offTimerEndsAt = null
          writeLog(d.id, 'timer_expired', 'internal', { output: o })
          emitDevice(d)
        }
      }
    }
  }, 1_000)
}

// lazy so that merely importing this module (client.ts does, even in real mode) has no side effects
let initialized = false
const init = () => {
  if (initialized) return
  initialized = true
  seed()
  // dev console helpers: __mock.announce('AA:BB:CC:12:34:56'), __mock.setOnline('light-0a0b0c', false)
  ;(window as unknown as { __mock: unknown }).__mock = { announce, setOnline, devices, sessions, logs }
}

// ---------------------------------------------------------------- API surface

export const listDevices = async (q?: string): Promise<Device[]> => {
  await latency()
  const needle = q?.trim().toLowerCase() ?? ''
  return clone(
    [...devices.values()]
      .filter((d) => !needle || d.id.includes(needle) || d.location.toLowerCase().includes(needle))
      .sort((a, b) => a.createdAt.localeCompare(b.createdAt)),
  )
}

export const getDevice = async (id: string): Promise<Device> => {
  await latency()
  return clone(mustGet(id))
}

export const deleteDevice = async (id: string): Promise<void> => {
  await latency()
  const d = mustGet(id)
  devices.delete(id)
  for (let i = logs.length - 1; i >= 0; i--) if (logs[i]!.deviceId === id) logs.splice(i, 1)
  emit({ type: 'device_removed', deviceId: id })
  // ESP gets dev/{id}/wipe → forgets id → reboots into pairing mode
  if (d.state.isOnline && d.state.mac) {
    const mac = d.state.mac
    setTimeout(() => announce(mac), REBOOT_MS)
  }
}

export const listUnclaimed = async (): Promise<PairingSession[]> => {
  await latency()
  return clone([...sessions.values()])
}

export const claimDevice = async (input: { mac: string; location: string }): Promise<Device> => {
  await latency()
  const location = input.location.trim()
  if (!location || location.length > LOCATION_MAX) {
    throw new ApiError(400, 'validation_error', 'ข้อมูลไม่ถูกต้อง', [
      {
        field: 'location',
        message: location ? `ตำแหน่งต้องไม่เกิน ${LOCATION_MAX} ตัวอักษร` : 'กรุณากรอกตำแหน่ง/ห้อง',
      },
    ])
  }
  const mac = input.mac.toUpperCase()
  const session = sessions.get(mac)
  if (!session) throw new ApiError(404, 'not_found', `ไม่พบอุปกรณ์ที่รอ pair (${mac})`)
  const id = session.proposedId
  if (devices.has(id)) {
    throw new ApiError(409, 'conflict', `มี device_id "${id}" อยู่แล้ว — โปรดลบ device เดิมก่อน pair ใหม่`)
  }

  const state = createDefaultState()
  state.mac = mac
  const d: Device = { id, location, createdAt: iso(), state }
  devices.set(id, d)
  sessions.delete(mac)
  writeLog(id, 'paired', 'internal', { meta: { mac } })
  emitDevice(d)
  emit({ type: 'pair_claimed', mac })
  // ESP receives pair/ack → saves id → restarts → first heartbeat
  setTimeout(() => setOnline(id, true), REBOOT_MS)
  return clone(d)
}

export const toggleOutput = async (id: string, outputId: OutputId): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  const out = d.state.outputs[outputId]
  if (out.controlMode === 'auto') {
    throw stateError('โหมดอัตโนมัติกำลังควบคุมอยู่ ไม่สามารถสลับด้วยตนเอง')
  }
  if (!d.state.isOnline) throw stateError('อุปกรณ์ออฟไลน์ ไม่สามารถสั่งงานได้')
  applyToggle(d, outputId, !out.isOn, 'toggle')
  return clone(d)
}

export const toggleAll = async (id: string, isOn: boolean): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  if (!d.state.isOnline) throw stateError('อุปกรณ์ออฟไลน์ ไม่สามารถสั่งงานได้')
  if (OUTPUT_IDS.every((o) => d.state.outputs[o].controlMode === 'auto')) {
    throw stateError('ทุกหลอดอยู่โหมดอัตโนมัติ ไม่สามารถสั่งงานได้')
  }
  for (const o of OUTPUT_IDS) {
    const out = d.state.outputs[o]
    if (out.controlMode === 'auto' || out.isOn === isOn) continue
    applyToggle(d, o, isOn, 'toggle')
  }
  return clone(d)
}

export const setMode = async (id: string, outputId: OutputId, mode: ControlMode): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  const out = d.state.outputs[outputId]
  if (out.controlMode === mode) return clone(d)
  out.controlMode = mode
  if (mode === 'auto') out.offTimerEndsAt = null
  writeLog(id, 'mode_change', 'internal', { output: outputId, controlMode: mode })
  if (mode === 'auto') applyAutoIfNeeded(d, outputId)
  emitDevice(d)
  return clone(d)
}

export const setAutoTimes = async (
  id: string,
  outputId: OutputId,
  autoOnTime: string,
  autoOffTime: string,
): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  const out = d.state.outputs[outputId]
  out.autoOnTime = autoOnTime
  out.autoOffTime = autoOffTime
  applyAutoIfNeeded(d, outputId)
  emitDevice(d)
  return clone(d)
}

export const startOffTimer = async (
  id: string,
  outputId: OutputId,
  durationMs: number,
): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  const out = d.state.outputs[outputId]
  if (!out.isOn) throw stateError('ตั้งตัวจับเวลาได้เมื่อไฟเปิดอยู่เท่านั้น')
  if (out.controlMode !== 'manual') throw stateError('ตั้งตัวจับเวลาได้เฉพาะโหมดควบคุมเอง')
  out.offTimerEndsAt = iso(new Date(Date.now() + durationMs))
  writeLog(id, 'timer_set', 'internal', { output: outputId, meta: { offTimerEndsAt: out.offTimerEndsAt } })
  emitDevice(d)
  return clone(d)
}

export const cancelOffTimer = async (id: string, outputId: OutputId): Promise<Device> => {
  await latency()
  const d = mustGet(id)
  const out = d.state.outputs[outputId]
  if (out.offTimerEndsAt === null) return clone(d)
  out.offTimerEndsAt = null
  writeLog(id, 'timer_cancel', 'internal', { output: outputId })
  emitDevice(d)
  return clone(d)
}

export const getLogs = async (
  id: string,
  opts: { limit?: number; before?: string; output?: OutputId } = {},
): Promise<{ items: DeviceLog[]; nextCursor: string | null }> => {
  await latency()
  mustGet(id)
  const limit = opts.limit ?? 20
  const matching = logs
    .filter(
      (l) =>
        l.deviceId === id &&
        (!opts.before || l.createdAt < opts.before) &&
        (!opts.output || l.output === opts.output),
    )
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
  const items = matching.slice(0, limit)
  const extra = matching[limit]
  return { items: clone(items), nextCursor: extra ? extra.createdAt : null }
}

export const subscribeToEvents = (
  onEvent: (evt: AppEvent) => void,
  _onError?: (err: Event) => void,
): (() => void) => {
  init()
  listeners.add(onEvent)
  startTimers()
  return () => {
    listeners.delete(onEvent)
  }
}
