<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useDevicesStore } from '@/stores/devices'
import { groupHistory, type Burst, type BurstCause, type BurstRow } from '@/lib/historyBursts'
import {
  BRIGHTNESS_LABELS,
  type BrightnessLevel,
  type DeviceLog,
  type LogDirection,
  type LogType,
  type OutputId,
} from '@/types/device'

const props = defineProps<{ deviceId: string }>()

const store = useDevicesStore()
const { states } = storeToRefs(store)

const state = computed(() => states.value[props.deviceId])

const logs = ref<DeviceLog[]>([])
const logsCursor = ref<string | null>(null)
const logsLoading = ref(false)

const LOG_LABEL: Record<LogType, string> = {
  toggle: 'สลับสถานะ',
  mode_change: 'เปลี่ยนโหมด',
  timer_set: 'ตั้งเวลาปิด',
  timer_cancel: 'ยกเลิกตัวจับเวลา',
  auto_on: 'อัตโนมัติเปิด',
  auto_off: 'อัตโนมัติปิด',
  timer_expired: 'ตัวจับเวลาหมด',
  cmd_ack: 'อุปกรณ์ตอบรับ',
  cmd_timeout: 'ไม่ได้รับการตอบรับ',
  device_online: 'ออนไลน์',
  device_offline: 'ออฟไลน์',
  hb_sync: 'ปรับตามสถานะจริงของอุปกรณ์',
  paired: 'จับคู่สำเร็จ',
}

const DIRECTION_GLYPH: Record<LogDirection, string> = {
  out: 'ส่งไปอุปกรณ์',
  in: 'จากอุปกรณ์',
  internal: 'ระบบ',
}
const DIRECTION_TOOLTIP: Record<LogDirection, string> = {
  out: 'ส่งคำสั่งไปยังอุปกรณ์',
  in: 'รับจากอุปกรณ์',
  internal: 'ภายในระบบ (ไม่ผ่าน MQTT)',
}

// ring colour for standalone (non-command) rows
const ringTone = (type: LogType) => {
  if (type === 'device_online' || type === 'paired') return 'good'
  if (type === 'device_offline' || type === 'cmd_timeout') return 'bad'
  return 'neutral'
}

// one name per relay, used everywhere in the history (out1 = หลอดที่1, out2 = หลอดที่2)
const RELAY_NAME: Record<OutputId, string> = { out1: 'หลอดที่1', out2: 'หลอดที่2' }

const standaloneDetail = (log: DeviceLog) => {
  if (!log.output) return ''
  const name = RELAY_NAME[log.output]
  if (log.isOn === null) return name
  return `${name} ${onOff(log.isOn)}`
}

const CAUSE_LABEL: Record<BurstCause, string> = {
  command: 'สั่งงาน',
  auto: 'อัตโนมัติ',
  timer: 'ตัวจับเวลา',
  device: 'สั่งที่อุปกรณ์ เช่น ด้วยเสียง',
}

const onOff = (isOn: boolean | null) => (isOn === null ? '' : isOn ? 'เปิด' : 'ปิด')

// Level a burst ended at, assuming the app's canonical levels (low = out1 only, high = out1 + out2).
// Rows only hold relays that changed, so a lone out2 row means out1 was already on.
const burstLevel = (rows: BurstRow[]): BrightnessLevel | null => {
  const on = (o: OutputId) => rows.find((r) => r.output === o)?.isOn
  const out1 = on('out1')
  const out2 = on('out2')
  if (out1 === true && out2 === true) return 'high'
  if (out1 === false && out2 === false) return 'off'
  if (out1 === true && out2 === false) return 'low'
  // canonical levels never have out2 on without out1, so a lone out1 off means everything is off
  if (out2 === undefined && out1 === false) return 'off'
  if (out1 === undefined && out2 !== undefined && out2 !== null) return out2 ? 'high' : 'low'
  if (out2 === undefined && out1 === true) return 'low'
  return null
}

const burstLampClass = (b: Burst) => `lamp--${burstLevel(b.rows) ?? 'unknown'}`

const burstHeadline = (b: Burst) => {
  const level = burstLevel(b.rows)
  if (level) return BRIGHTNESS_LABELS[level]
  return b.rows.map((r) => `${RELAY_NAME[r.output]} ${onOff(r.isOn)}`).join(' · ')
}

const burstStatus = (b: Burst): { text: string; tone: 'ok' | 'bad' | 'wait' } => {
  if (b.cause === 'device') return { text: 'อุปกรณ์รายงานเอง', tone: 'ok' }
  if (b.rows.some((r) => r.timedOut && !r.acked)) {
    return { text: 'ไม่ได้รับการตอบรับ', tone: 'bad' }
  }
  if (b.rows.every((r) => r.acked)) return { text: 'อุปกรณ์ตอบรับแล้ว', tone: 'ok' }
  return { text: 'รอการตอบรับ', tone: 'wait' }
}

const formatThaiDate = (isoDate: string) =>
  new Intl.DateTimeFormat('th-TH', { dateStyle: 'medium' }).format(new Date(isoDate))
const formatTime = (isoDate: string) =>
  new Intl.DateTimeFormat('th-TH', { timeStyle: 'medium', hour12: false }).format(
    new Date(isoDate),
  )

const dayKey = (iso: string) => {
  const d = new Date(iso)
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`
}

const TODAY_KEY = dayKey(new Date().toISOString())
const YESTERDAY_KEY = (() => {
  const y = new Date()
  y.setDate(y.getDate() - 1)
  return dayKey(y.toISOString())
})()

const dayLabel = (iso: string) => {
  const k = dayKey(iso)
  if (k === TODAY_KEY) return 'วันนี้'
  if (k === YESTERDAY_KEY) return 'เมื่อวาน'
  return formatThaiDate(iso)
}

interface TimelineItem {
  type: 'separator' | 'log' | 'burst'
  key: string
  log?: DeviceLog
  burst?: Burst
  separatorLabel?: string
}

const timeline = computed<TimelineItem[]>(() => {
  const items: TimelineItem[] = []
  let lastDay = ''
  for (const entry of groupHistory(logs.value)) {
    const at = entry.kind === 'burst' ? entry.burst.at : entry.log.createdAt
    const k = dayKey(at)
    if (k !== lastDay) {
      items.push({ type: 'separator', key: `sep-${k}`, separatorLabel: dayLabel(at) })
      lastDay = k
    }
    if (entry.kind === 'burst') {
      items.push({ type: 'burst', key: entry.burst.key, burst: entry.burst })
    } else {
      items.push({ type: 'log', key: entry.log._id, log: entry.log })
    }
  }
  return items
})

const loadLogs = async (reset = false) => {
  if (logsLoading.value) return
  logsLoading.value = true
  try {
    const before = reset ? undefined : logsCursor.value ?? undefined
    const res = await store.fetchLogs(props.deviceId, { limit: 10, before })
    logs.value = reset ? res.items : [...logs.value, ...res.items]
    logsCursor.value = res.nextCursor
  } catch {
    // ignore — empty state will be shown
  } finally {
    logsLoading.value = false
  }
}

// A state change only adds entries at the top, so merge the newest page into what is already
// loaded instead of resetting to page one — a reset threw away every page the user had opened
// ("โหลดเพิ่ม") and the list shrank back each time the device changed.
let refreshing = false
let refreshQueued = false

const refreshLatest = async () => {
  if (refreshing) {
    refreshQueued = true
    return
  }
  refreshing = true
  try {
    do {
      refreshQueued = false
      const res = await store.fetchLogs(props.deviceId, { limit: 10 })
      const known = new Set(logs.value.map((l) => l._id))
      const fresh = res.items.filter((l) => !known.has(l._id))
      if (fresh.length === 0) continue
      const overlaps = fresh.length < res.items.length
      if (logs.value.length === 0 || !overlaps) {
        // first load, or more than a page arrived at once: no overlap to anchor on, start over
        logs.value = res.items
        logsCursor.value = res.nextCursor
      } else {
        logs.value = [...fresh, ...logs.value]
      }
    } while (refreshQueued)
  } catch {
    // keep what is on screen
  } finally {
    refreshing = false
  }
}

onMounted(() => {
  loadLogs(true)
})

const refreshKey = computed(() => {
  const s = state.value
  if (!s) return ''
  return [
    s.isOnline ? '1' : '0',
    s.lastSeenAt ?? '-',
    s.outputs.out1.isOn ? '1' : '0',
    s.outputs.out1.lastUpdatedAt ?? '-',
    s.outputs.out2.isOn ? '1' : '0',
    s.outputs.out2.lastUpdatedAt ?? '-',
  ].join('|')
})

watch(refreshKey, (next, prev) => {
  if (next && next !== prev) refreshLatest()
})
</script>

<template>
  <section class="history" aria-labelledby="history-title">
    <h2 id="history-title" class="history__title sr-only">ประวัติการเปลี่ยนสถานะ</h2>

    <TransitionGroup v-if="timeline.length > 0" tag="ol" name="log" class="timeline">
      <template v-for="item in timeline" :key="item.key">
        <li v-if="item.type === 'separator'" class="timeline__day">
          {{ item.separatorLabel }}
        </li>

        <li v-else-if="item.burst" class="entry">
          <span class="lamp" :class="burstLampClass(item.burst)" aria-hidden="true">
            <i class="lamp__pip" />
            <i class="lamp__pip" />
          </span>
          <div class="entry__head">
            <span class="entry__level">{{ burstHeadline(item.burst) }}</span>
            <time class="entry__time" :datetime="item.burst.at">{{ formatTime(item.burst.at) }}</time>
          </div>
          <p class="entry__sub">
            <span>{{ CAUSE_LABEL[item.burst.cause] }}</span>
            <span class="ack" :class="`ack--${burstStatus(item.burst).tone}`">
              <svg class="ack__icon" viewBox="0 0 12 12" aria-hidden="true">
                <path
                  v-if="burstStatus(item.burst).tone === 'ok'"
                  d="M2.5 6.4 5 8.8l4.6-5"
                />
                <path
                  v-else-if="burstStatus(item.burst).tone === 'bad'"
                  d="M6 2.6v4M6 9.2v.1"
                />
                <path v-else d="M6 2.8V6l2.2 1.4" />
              </svg>
              {{ burstStatus(item.burst).text }}
            </span>
          </p>
        </li>

        <li v-else-if="item.log" class="entry entry--event">
          <span class="ring" :class="`ring--${ringTone(item.log.type)}`" aria-hidden="true" />
          <div class="entry__head">
            <span class="entry__title">{{ LOG_LABEL[item.log.type] }}</span>
            <time class="entry__time" :datetime="item.log.createdAt">
              {{ formatTime(item.log.createdAt) }}
            </time>
          </div>
          <p class="entry__sub">
            <span :title="DIRECTION_TOOLTIP[item.log.direction]">
              {{ DIRECTION_GLYPH[item.log.direction] }}
            </span>
            <span v-if="standaloneDetail(item.log)">{{ standaloneDetail(item.log) }}</span>
          </p>
        </li>
      </template>
    </TransitionGroup>
    <p v-else-if="!logsLoading" class="history__empty">
      ยังไม่มีประวัติ ลองสลับสถานะเพื่อดูรายการที่นี่
    </p>
    <p v-else class="history__empty">กำลังโหลด…</p>

    <button
      type="button"
      class="history__more"
      :disabled="!logsCursor || logsLoading"
      @click="loadLogs(false)"
    >
      {{ logsLoading ? 'กำลังโหลด…' : 'โหลดเพิ่ม' }}
    </button>
  </section>
</template>

<style scoped>
.history {
  display: grid;
  gap: 0.6rem;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

/* rail: the lamp glyph / ring of each entry sits on this line */
.timeline {
  --rail-x: 0.5rem;
  --gutter: 1.9rem;
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0 0.35rem 0 0;
}

.timeline::before {
  content: '';
  position: absolute;
  left: var(--rail-x);
  top: 0.4rem;
  bottom: 0.4rem;
  width: 1px;
  background: var(--edge-strong);
}

.timeline__day {
  position: relative;
  margin: 0.75rem 0 0.25rem;
  padding-left: var(--gutter);
  font-size: var(--fs-small);
  font-weight: 700;
  color: var(--c-fibreglass);
}
.timeline__day:first-child { margin-top: 0; }

.entry {
  position: relative;
  padding: 0.45rem 0 0.45rem var(--gutter);
}

.entry__head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 0.75rem;
}

/* the level is the one thing meant to be read first */
.entry__level {
  font-size: var(--fs-1);
  font-weight: 700;
  line-height: 1.25;
  color: var(--c-silk);
}

.entry__title {
  font-weight: 500;
  line-height: 1.35;
  color: var(--c-silk);
}

.entry__time {
  flex: none;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  font-variant-numeric: tabular-nums;
}

.entry__sub {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.15rem 0.75rem;
  margin: 0.12rem 0 0;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

/* ---- lamp glyph: two pips = the two relays K1 / K2 ---- */
.lamp {
  position: absolute;
  left: calc(var(--rail-x) - 0.45rem);
  top: 0.62rem;
  display: flex;
  flex-direction: column;
  gap: 0.18rem;
  width: 0.9rem;
  padding: 0.22rem 0.2rem;
  border-radius: 3px;
  background: var(--c-soldermask);
  box-shadow: 0 0 0 1px var(--edge-strong);
}

.lamp__pip {
  display: block;
  height: 0.3rem;
  border-radius: 1px;
  box-shadow: inset 0 0 0 1px var(--edge-strong);
}

.lamp--high .lamp__pip,
.lamp--low .lamp__pip:last-child {
  background: var(--c-filament);
  box-shadow: none;
}
.lamp--unknown .lamp__pip { opacity: 0.5; }

.entry:has(.lamp--high) .entry__level,
.entry:has(.lamp--low) .entry__level { color: var(--c-filament); }
.entry:has(.lamp--off) .entry__level { color: var(--c-fibreglass); }

/* ---- ring: system events that are not a command ---- */
.ring {
  position: absolute;
  left: calc(var(--rail-x) - 0.2rem);
  top: 0.8rem;
  width: 0.4rem;
  height: 0.4rem;
  border-radius: 50%;
  background: var(--c-soldermask);
  box-shadow: 0 0 0 1.5px var(--c-fibreglass);
}
.ring--good { box-shadow: 0 0 0 1.5px #6fd3ff; }
.ring--bad { box-shadow: 0 0 0 1.5px var(--c-danger); }

/* ---- ack status ---- */
.ack {
  display: inline-flex;
  align-items: center;
  gap: 0.28rem;
  font-weight: 500;
}
.ack__icon {
  width: 0.78rem;
  height: 0.78rem;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.6;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.ack--ok { color: var(--c-silk); }
.ack--bad { color: var(--c-danger); }
.ack--wait { color: var(--c-fibreglass); }

.history__empty {
  margin: 0;
  color: var(--c-fibreglass);
}

.history__more {
  justify-self: start;
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.45rem 1rem;
  color: var(--c-silk);
  background: transparent;
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.history__more:hover:not(:disabled) {
  border-color: var(--c-copper);
}

.history__more:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

@keyframes log-in {
  from { opacity: 0; transform: translateY(-6px); }
}

@media (prefers-reduced-motion: no-preference) {
  .log-enter-active { animation: log-in var(--dur-slow) var(--ease-out); }
  .log-move { transition: transform var(--dur-base) var(--ease-out); }
}
</style>
