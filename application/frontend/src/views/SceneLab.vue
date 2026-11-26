<script setup lang="ts">
// Dev-only mockup: one board driven by fake device state, no backend or ESP needed.
import { onMounted, onUnmounted, reactive, ref, shallowRef } from 'vue'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { createDefaultState, type BrightnessLevel, type Device } from '@/types/device'
import { Stage } from '@/scene/Stage'
import { loadBoardTemplate } from '@/scene/boardModel'
import { BoardInstance } from '@/scene/BoardInstance'
import { toBoardVisual } from '@/scene/boardState'
import type { Tier } from '@/scene/quality'

const canvas = ref<HTMLCanvasElement | null>(null)
const stage = shallowRef<Stage | null>(null)
const board = shallowRef<BoardInstance | null>(null)
const status = ref('กำลังโหลดบอร์ด…')

const ui = reactive({
  level: 'off' as BrightnessLevel,
  online: true,
  pending: false,
  explode: false,
  tier: 'high' as Tier,
  reducedMotion: false,
  location: 'ห้องนั่งเล่น',
})

const fakeDevice = (): Device => {
  const state = createDefaultState()
  state.isOnline = ui.online
  state.outputs.out1.isOn = ui.level !== 'off'
  state.outputs.out2.isOn = ui.level === 'high'
  return { id: 'light-a1b2c3', location: ui.location, createdAt: '2026-11-01T00:00:00Z', state }
}

const push = () => board.value?.apply(toBoardVisual(fakeDevice(), ui.pending), { reducedMotion: ui.reducedMotion })

const setLevel = (l: BrightnessLevel) => {
  ui.level = l
  push()
}
const toggle = (key: 'online' | 'pending' | 'reducedMotion') => {
  ui[key] = !ui[key]
  push()
}
const toggleExplode = () => {
  ui.explode = !ui.explode
  board.value?.setExplode(ui.explode ? 1 : 0)
}
const setTier = (t: Tier) => {
  ui.tier = t
  stage.value?.setTier(t)
}

let controls: OrbitControls | null = null

onMounted(async () => {
  if (!canvas.value) return
  const s = new Stage(canvas.value, ui.tier)
  stage.value = s
  s.camera.position.set(-0.035, 0.19, 0.29)
  controls = new OrbitControls(s.camera, canvas.value)
  controls.target.set(-0.035, 0.02, -0.004)
  controls.enableDamping = false
  controls.minDistance = 0.08
  controls.maxDistance = 0.8
  controls.addEventListener('change', () => s.requestRender())
  controls.update()

  try {
    const template = await loadBoardTemplate()
    const b = new BoardInstance(template, s, 'light-a1b2c3')
    s.scene.add(b.root)
    board.value = b
    push()
    status.value = ''
  } catch (e) {
    status.value = `โหลดบอร์ดไม่สำเร็จ: ${(e as Error).message}`
  }
  ;(window as unknown as { __lab: unknown }).__lab = { stage: s, ui, setLevel, toggle, toggleExplode, setTier }
})

onUnmounted(() => {
  controls?.dispose()
  board.value?.dispose()
  stage.value?.dispose()
})
</script>

<template>
  <div class="lab">
    <canvas ref="canvas" class="lab__canvas" />
    <p v-if="status" class="lab__status">{{ status }}</p>

    <aside class="lab__panel" aria-label="ตัวควบคุม mockup">
      <p class="lab__title">Scene lab</p>
      <p class="lab__hint">อุปกรณ์จำลอง ไม่ต่อ backend ลากเพื่อหมุนกล้อง</p>

      <div class="lab__group" role="radiogroup" aria-label="ความสว่าง">
        <button
          v-for="l in (['off', 'low', 'high'] as const)"
          :key="l"
          type="button"
          role="radio"
          :aria-checked="ui.level === l"
          class="lab__seg"
          :class="{ 'lab__seg--on': ui.level === l }"
          @click="setLevel(l)"
        >
          {{ { off: 'ปิด', low: 'หลอดที่1', high: 'หลอดที่2' }[l] }}
        </button>
      </div>

      <div class="lab__group">
        <button type="button" class="lab__btn" :aria-pressed="ui.online" @click="toggle('online')">
          {{ ui.online ? 'ออนไลน์' : 'ออฟไลน์' }}
        </button>
        <button type="button" class="lab__btn" :aria-pressed="ui.pending" @click="toggle('pending')">
          ส่งคำสั่ง {{ ui.pending ? 'อยู่' : '' }}
        </button>
        <button type="button" class="lab__btn" :aria-pressed="ui.explode" @click="toggleExplode">แยกชิ้นส่วน</button>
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
        <button type="button" class="lab__btn" :aria-pressed="ui.reducedMotion" @click="toggle('reducedMotion')">
          ลดการเคลื่อนไหว
        </button>
      </div>

      <label class="lab__field">
        ตำแหน่ง
        <input v-model="ui.location" class="lab__input" maxlength="80" @input="push" />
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
  font-family: 'Bai Jamjuree', 'Noto Sans Thai', sans-serif;
  color: #eeebe0;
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
  width: min(22rem, calc(100vw - 2.5rem));
  padding: 1rem;
  background: rgb(15 42 32 / 0.86);
  border: 1px solid rgb(201 194 160 / 0.18);
  border-radius: 0.5rem;
  display: grid;
  gap: 0.75rem;
}
.lab__title {
  font-weight: 700;
  font-size: 1.17rem;
}
.lab__hint {
  color: #c9c2a0;
  font-size: 0.85rem;
  margin-top: -0.5rem;
}
.lab__group {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}
.lab__seg,
.lab__btn {
  font: inherit;
  font-weight: 500;
  color: #eeebe0;
  background: transparent;
  border: 1px solid rgb(201 194 160 / 0.3);
  border-radius: 0.35rem;
  padding: 0.4rem 0.75rem;
  cursor: pointer;
}
.lab__seg--on,
.lab__btn[aria-pressed='true'] {
  border-color: #b8733a;
  color: #ffc56e;
}
.lab__seg:focus-visible,
.lab__btn:focus-visible,
.lab__input:focus-visible {
  outline: 2px solid #b8733a;
  outline-offset: 2px;
}
.lab__field {
  display: grid;
  gap: 0.25rem;
  font-size: 0.85rem;
  color: #c9c2a0;
}
.lab__input {
  font: inherit;
  color: #eeebe0;
  background: rgb(0 0 0 / 0.25);
  border: 1px solid rgb(201 194 160 / 0.3);
  border-radius: 0.35rem;
  padding: 0.4rem 0.6rem;
}
</style>
