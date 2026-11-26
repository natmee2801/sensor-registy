<script setup lang="ts">
// Dev-only mockup: the real scene driven by fake devices, no backend or ESP needed.
import { onMounted, onUnmounted, reactive, ref, shallowRef } from 'vue'
import {
  createDefaultState,
  type BrightnessLevel,
  type Device,
  type PairingSession,
} from '@/types/device'
import { Stage } from '@/scene/Stage'
import { loadBoardTemplate } from '@/scene/boardModel'
import { Director } from '@/scene/Director'
import { toBoardVisual } from '@/scene/boardState'
import type { Tier } from '@/scene/quality'
import type { View } from '@/scene/view'

const canvas = ref<HTMLCanvasElement | null>(null)
const panel = ref<HTMLElement | null>(null)
const stage = shallowRef<Stage | null>(null)
const director = shallowRef<Director | null>(null)
const status = ref('กำลังโหลดบอร์ด…')

interface FakeDevice {
  id: string
  location: string
  level: BrightnessLevel
  online: boolean
  pending: boolean
  mac: string
}

const fakes = reactive<FakeDevice[]>([
  { id: 'light-a1b2c3', location: 'ห้องนั่งเล่น', level: 'off', online: true, pending: false, mac: 'aa:bb:cc:a1:b2:c3' },
  { id: 'light-d4e5f6', location: 'ห้องนอนชั้นสอง', level: 'high', online: true, pending: false, mac: 'aa:bb:cc:d4:e5:f6' },
  { id: 'light-0a0b0c', location: 'หน้าบ้าน', level: 'low', online: false, pending: false, mac: 'aa:bb:cc:0a:0b:0c' },
])
const unclaimed = reactive<PairingSession[]>([])

const ui = reactive({
  focus: 0,
  view: 'list' as 'list' | 'detail' | 'pairing',
  tier: 'high' as Tier,
  reducedMotion: false,
})

const focused = () => fakes[ui.focus]!

const toDevice = (f: FakeDevice): Device => {
  const state = createDefaultState()
  state.isOnline = f.online
  state.mac = f.mac
  state.outputs.out1.isOn = f.level !== 'off'
  state.outputs.out2.isOn = f.level === 'high'
  return { id: f.id, location: f.location, createdAt: '2026-11-01T00:00:00Z', state }
}

const currentView = (): View => {
  if (ui.view === 'detail') return { kind: 'detail', id: focused().id }
  if (ui.view === 'pairing') return { kind: 'pairing' }
  return { kind: 'list', focusId: focused().id }
}

const push = () => {
  const d = director.value
  if (!d) return
  const devices = fakes.map(toDevice)
  const visuals = Object.fromEntries(fakes.map((f, i) => [f.id, toBoardVisual(devices[i]!, f.pending)]))
  d.sync(devices, visuals, [...unclaimed])
}

const setLevel = (l: BrightnessLevel) => {
  focused().level = l
  push()
}
const toggle = (key: 'online' | 'pending') => {
  focused()[key] = !focused()[key]
  push()
}
const step = (delta: number) => {
  ui.focus = Math.min(fakes.length - 1, Math.max(0, ui.focus + delta))
  director.value?.go(currentView())
  push()
}
const setView = (v: typeof ui.view) => {
  ui.view = v
  push()
  director.value?.go(currentView())
}
const setTier = (t: Tier) => {
  ui.tier = t
  stage.value?.setTier(t)
}
const toggleReduced = () => {
  ui.reducedMotion = !ui.reducedMotion
  director.value?.setReducedMotion(ui.reducedMotion)
  push()
}
const announce = () => {
  const n = unclaimed.length + 1
  unclaimed.push({
    mac: `de:ad:be:ef:00:0${n}`,
    proposedId: `light-ef000${n}`,
    model: 'nodemcu',
    fw: '1.4.0',
    firstSeenAt: new Date().toISOString(),
    lastSeenAt: new Date().toISOString(),
  })
  push()
}
const claim = () => {
  const s = unclaimed.shift()
  if (!s) return
  fakes.push({ id: s.proposedId, location: 'อุปกรณ์ใหม่', level: 'off', online: true, pending: false, mac: s.mac })
  ui.view = 'list'
  ui.focus = fakes.length - 1
  push()
  director.value?.go(currentView())
  director.value?.playClaimDrop(s.proposedId)
}
const replayAssembly = () => void director.value?.playAssembly()

const onCanvasClick = (e: MouseEvent) => {
  const id = director.value?.pick(e.clientX, e.clientY)
  if (!id) return
  const i = fakes.findIndex((f) => f.id === id)
  if (i === ui.focus && ui.view === 'list') setView('detail')
  else if (i !== -1) {
    ui.focus = i
    director.value?.go(currentView())
    push()
  }
}

let ro: ResizeObserver | null = null

onMounted(async () => {
  if (!canvas.value) return
  const s = new Stage(canvas.value, ui.tier)
  stage.value = s
  try {
    const template = await loadBoardTemplate()
    const d = new Director(s, template, { reducedMotion: ui.reducedMotion })
    director.value = d
    push()
    d.go(currentView())
    ro = new ResizeObserver(() => {
      const w = window.innerWidth
      const p = panel.value?.getBoundingClientRect()
      // keep the scene clear of the control panel: left column on desktop, bottom sheet on mobile
      if (p && w > 720) d.setInsets({ left: p.right + 16, right: 0, top: 0, bottom: 0 })
      else if (p) d.setInsets({ left: 0, right: 0, top: 0, bottom: window.innerHeight - p.top })
    })
    if (panel.value) ro.observe(panel.value)
    status.value = ''
    await d.playAssembly()
  } catch (e) {
    status.value = `โหลดบอร์ดไม่สำเร็จ: ${(e as Error).message}`
  }
  ;(window as unknown as { __lab: unknown }).__lab = {
    stage: s,
    director,
    ui,
    fakes,
    setLevel,
    toggle,
    step,
    setView,
    setTier,
    toggleReduced,
    announce,
    claim,
    replayAssembly,
  }
})

onUnmounted(() => {
  ro?.disconnect()
  director.value?.dispose()
  stage.value?.dispose()
})
</script>

<template>
  <div class="lab">
    <canvas ref="canvas" class="lab__canvas" @click="onCanvasClick" />
    <p v-if="status" class="lab__status">{{ status }}</p>

    <aside ref="panel" class="lab__panel" aria-label="ตัวควบคุม mockup">
      <p class="lab__title">Scene lab</p>
      <p class="lab__hint">อุปกรณ์จำลอง ไม่ต่อ backend คลิกบอร์ดเพื่อเลือกหรือเปิดดู</p>

      <div class="lab__group">
        <button type="button" class="lab__btn" :disabled="ui.focus === 0" aria-label="อุปกรณ์ก่อนหน้า" @click="step(-1)">‹</button>
        <span class="lab__device">
          <strong>{{ focused().id }}</strong>
          <span>{{ focused().location }} ({{ ui.focus + 1 }}/{{ fakes.length }})</span>
        </span>
        <button type="button" class="lab__btn" :disabled="ui.focus === fakes.length - 1" aria-label="อุปกรณ์ถัดไป" @click="step(1)">›</button>
      </div>

      <div class="lab__group" role="radiogroup" aria-label="ความสว่าง">
        <button
          v-for="l in (['off', 'low', 'high'] as const)"
          :key="l"
          type="button"
          role="radio"
          :aria-checked="focused().level === l"
          class="lab__btn"
          :class="{ 'lab__btn--on': focused().level === l }"
          @click="setLevel(l)"
        >
          {{ { off: 'ปิด', low: 'หลอดที่1', high: 'หลอดที่2' }[l] }}
        </button>
      </div>

      <div class="lab__group">
        <button type="button" class="lab__btn" :aria-pressed="focused().online" @click="toggle('online')">
          {{ focused().online ? 'ออนไลน์' : 'ออฟไลน์' }}
        </button>
        <button type="button" class="lab__btn" :aria-pressed="focused().pending" @click="toggle('pending')">
          กำลังส่งคำสั่ง
        </button>
      </div>

      <div class="lab__group" role="radiogroup" aria-label="มุมมอง">
        <button
          v-for="v in (['list', 'detail', 'pairing'] as const)"
          :key="v"
          type="button"
          role="radio"
          :aria-checked="ui.view === v"
          class="lab__btn"
          :class="{ 'lab__btn--on': ui.view === v }"
          @click="setView(v)"
        >
          {{ { list: 'ราง', detail: 'รายละเอียด', pairing: 'Pairing' }[v] }}
        </button>
      </div>

      <div class="lab__group">
        <button type="button" class="lab__btn" @click="announce">ESP ใหม่ประกาศตัว</button>
        <button type="button" class="lab__btn" :disabled="unclaimed.length === 0" @click="claim">ยืนยันอุปกรณ์</button>
        <button type="button" class="lab__btn" @click="replayAssembly">เล่นฉากประกอบบอร์ด</button>
      </div>

      <div class="lab__group">
        <button
          v-for="t in (['high', 'low'] as const)"
          :key="t"
          type="button"
          class="lab__btn"
          :aria-pressed="ui.tier === t"
          @click="setTier(t)"
        >
          คุณภาพ {{ t }}
        </button>
        <button type="button" class="lab__btn" :aria-pressed="ui.reducedMotion" @click="toggleReduced">
          ลดการเคลื่อนไหว
        </button>
      </div>

      <label class="lab__field">
        ตำแหน่ง
        <input v-model="focused().location" class="lab__input" maxlength="80" @input="push" />
      </label>
    </aside>
  </div>
</template>

<style scoped>
.lab {
  position: fixed;
  inset: 0;
  z-index: 50;
  background: #0b1e17;
  font-family: var(--font);
  color: var(--c-silk);
}
.lab__canvas {
  width: 100%;
  height: 100%;
  display: block;
  touch-action: none;
}
.lab__status {
  position: absolute;
  inset: 50% auto auto 50%;
  transform: translate(-50%, -50%);
}
.lab__panel {
  position: absolute;
  left: 1.25rem;
  bottom: 1.25rem;
  width: min(23rem, calc(100vw - 2.5rem));
  max-height: calc(100vh - 2.5rem);
  overflow: auto;
  padding: 1rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-radius: var(--radius-md);
  display: grid;
  gap: 0.75rem;
}
.lab__title {
  font-weight: 700;
  font-size: var(--fs-1);
}
.lab__hint {
  color: var(--c-fibreglass);
  font-size: var(--fs-small);
  margin-top: -0.5rem;
}
.lab__group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}
.lab__device {
  flex: 1;
  display: grid;
  line-height: 1.3;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}
.lab__device strong {
  color: var(--c-silk);
  font-weight: 700;
  font-size: var(--fs-0);
}
.lab__btn {
  font: inherit;
  font-weight: 500;
  color: var(--c-silk);
  background: transparent;
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  padding: 0.4rem 0.75rem;
  cursor: pointer;
}
.lab__btn:disabled {
  opacity: 0.4;
  cursor: default;
}
.lab__btn--on,
.lab__btn[aria-pressed='true'] {
  border-color: var(--c-copper);
  color: var(--c-filament);
}
.lab__field {
  display: grid;
  gap: 0.25rem;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}
.lab__input {
  font: inherit;
  color: var(--c-silk);
  background: var(--surface-inset);
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  padding: 0.4rem 0.6rem;
}
@media (max-width: 720px) {
  .lab__panel {
    left: 0.75rem;
    right: 0.75rem;
    bottom: 0.75rem;
    width: auto;
    max-height: 45vh;
  }
}
</style>
