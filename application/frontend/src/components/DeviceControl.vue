<script setup lang="ts">
import { computed, onUnmounted, ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useDevicesStore } from '@/stores/devices'
import { BRIGHTNESS_LABELS, type BrightnessLevel } from '@/types/device'
import BrightnessSwitch from '@/components/BrightnessSwitch.vue'

const props = defineProps<{ deviceId: string }>()
const emit = defineEmits<{ (e: 'removed'): void }>()

const store = useDevicesStore()
const { states } = storeToRefs(store)

const state = computed(() => states.value[props.deviceId])
const isOnline = computed(() => state.value?.isOnline ?? false)
const brightness = computed<BrightnessLevel>(() => store.getBrightness(props.deviceId))
const deviceMode = computed(() => store.getDeviceMode(props.deviceId))
const autoCfg = computed(() => store.getDeviceAutoTimes(props.deviceId))
const timerEndsAt = computed(() => store.getDeviceOffTimer(props.deviceId))
const anyOn = computed(() => brightness.value !== 'off')

const draftLevel = ref<'low' | 'high'>(autoCfg.value?.level ?? 'high')
const draftOn = ref<string>(autoCfg.value?.autoOnTime ?? '18:00')
const draftOff = ref<string>(autoCfg.value?.autoOffTime ?? '23:00')

watch(autoCfg, (cfg) => {
  if (cfg) {
    draftLevel.value = cfg.level
    draftOn.value = cfg.autoOnTime
    draftOff.value = cfg.autoOffTime
  }
})

const timerPresets = [
  { label: '5 นาที', minutes: 5 },
  { label: '15 นาที', minutes: 15 },
  { label: '30 นาที', minutes: 30 },
  { label: '1 ชม.', minutes: 60 },
]

const now = ref(Date.now())
let nowInterval: ReturnType<typeof setInterval> | null = null

const stopInterval = () => {
  if (nowInterval !== null) {
    clearInterval(nowInterval)
    nowInterval = null
  }
}

watch(
  () => timerEndsAt.value !== null,
  (active) => {
    if (active && nowInterval === null) {
      now.value = Date.now()
      nowInterval = setInterval(() => {
        now.value = Date.now()
      }, 1000)
    } else if (!active) {
      stopInterval()
    }
  },
  { immediate: true },
)

onUnmounted(stopInterval)

const remainingMs = computed(() => {
  const end = timerEndsAt.value
  return end === null ? 0 : Math.max(0, end.getTime() - now.value)
})
const timerActive = computed(() => timerEndsAt.value !== null && remainingMs.value > 0)

const formatRemaining = (ms: number) => {
  const totalSec = Math.ceil(ms / 1000)
  const mm = Math.floor(totalSec / 60)
  const ss = totalSec % 60
  return `${mm.toString().padStart(2, '0')}:${ss.toString().padStart(2, '0')}`
}

const sameTimeWarning = computed(
  () => deviceMode.value === 'auto' && draftOn.value === draftOff.value,
)

const handleModeChange = (mode: 'manual' | 'auto') => {
  if (mode === 'manual') {
    store.setManualMode(props.deviceId).catch(() => {})
  } else {
    store
      .setAutoBrightness(props.deviceId, draftLevel.value, draftOn.value, draftOff.value)
      .catch(() => {})
  }
}

const handleScheduleChange = () => {
  store
    .setAutoBrightness(props.deviceId, draftLevel.value, draftOn.value, draftOff.value)
    .catch(() => {})
}

const handleStartTimer = (minutes: number) => {
  store.startBrightnessTimer(props.deviceId, minutes * 60 * 1000).catch(() => {})
}
const handleCancelTimer = () => {
  store.cancelBrightnessTimer(props.deviceId).catch(() => {})
}

const handleRemove = async () => {
  if (!window.confirm(`ลบอุปกรณ์ ${props.deviceId}?`)) return
  try {
    await store.removeDevice(props.deviceId)
    emit('removed')
  } catch {
    // ignore
  }
}
</script>
<template>
  <div v-if="state" class="control">
    <section class="control__section" aria-label="ความสว่าง">
      <BrightnessSwitch :device-id="deviceId" />
      <p v-if="!isOnline" class="control__hint">บอร์ดออฟไลน์ สั่งงานได้อีกครั้งเมื่อบอร์ดกลับมาออนไลน์</p>
    </section>

    <section class="control__section">
      <h3 class="control__label">โหมด</h3>
      <div class="seg seg--two" role="radiogroup" aria-label="โหมด">
        <button
          type="button"
          role="radio"
          class="seg__btn"
          :aria-checked="deviceMode === 'manual'"
          @click="handleModeChange('manual')"
        >
          ควบคุมเอง
        </button>
        <button
          type="button"
          role="radio"
          class="seg__btn"
          :aria-checked="deviceMode === 'auto'"
          @click="handleModeChange('auto')"
        >
          อัตโนมัติ
        </button>
      </div>
    </section>

    <section v-if="deviceMode === 'auto'" class="control__section">
      <h3 class="control__label">ตั้งเวลาเปิดปิด</h3>
      <div class="schedule">
        <label class="schedule__field">
          เปิด
          <input v-model="draftOn" class="schedule__time" type="time" @change="handleScheduleChange" />
        </label>
        <label class="schedule__field">
          ปิด
          <input v-model="draftOff" class="schedule__time" type="time" @change="handleScheduleChange" />
        </label>
      </div>
      <div class="seg seg--two" role="radiogroup" aria-label="หลอดที่เปิดตามเวลา">
        <button
          type="button"
          role="radio"
          class="seg__btn"
          :aria-checked="draftLevel === 'low'"
          @click="(draftLevel = 'low'), handleScheduleChange()"
        >
          {{ BRIGHTNESS_LABELS.low }}
        </button>
        <button
          type="button"
          role="radio"
          class="seg__btn"
          :aria-checked="draftLevel === 'high'"
          @click="(draftLevel = 'high'), handleScheduleChange()"
        >
          {{ BRIGHTNESS_LABELS.high }}
        </button>
      </div>
      <p v-if="sameTimeWarning" class="control__hint control__hint--warn" role="alert">
        เวลาเปิดกับเวลาปิดตรงกัน ระบบจะไม่เปิดหรือปิดไฟให้ ลองเปลี่ยนเวลาใดเวลาหนึ่ง
      </p>
    </section>

    <section v-if="anyOn && deviceMode === 'manual'" class="control__section">
      <h3 class="control__label">ปิดไฟอัตโนมัติใน</h3>
      <div v-if="!timerActive" class="presets">
        <button
          v-for="preset in timerPresets"
          :key="preset.label"
          type="button"
          class="presets__btn"
          @click="handleStartTimer(preset.minutes)"
        >
          {{ preset.label }}
        </button>
      </div>
      <div v-else class="countdown">
        <p class="countdown__value" role="timer">
          {{ formatRemaining(remainingMs) }}
          <span class="countdown__label">ก่อนไฟดับ</span>
        </p>
        <button type="button" class="presets__btn" @click="handleCancelTimer">ยกเลิกการจับเวลา</button>
      </div>
    </section>

    <slot name="before-remove" />

    <button type="button" class="control__remove" @click="handleRemove">ลบอุปกรณ์นี้</button>
  </div>
</template>

<style scoped>
.control {
  display: grid;
  gap: 1.25rem;
}

.control__section {
  display: grid;
  gap: 0.55rem;
}

.control__label {
  font-size: var(--fs-small);
  font-weight: 500;
  color: var(--c-fibreglass);
}

.control__hint {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.control__hint--warn {
  color: var(--c-filament);
}

.seg {
  display: grid;
  gap: 0.3rem;
}

.seg--two {
  grid-template-columns: 1fr 1fr;
}

.seg__btn,
.presets__btn {
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.45rem 0.8rem;
  color: var(--c-silk);
  background: var(--surface-inset);
  border: 1px solid var(--edge);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.seg__btn:hover,
.presets__btn:hover {
  border-color: var(--edge-strong);
}

.seg__btn[aria-checked='true'] {
  color: var(--c-filament);
  border-color: var(--c-copper);
  background: var(--copper-tint);
  font-weight: 700;
}

.schedule {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
}

.schedule__field {
  display: grid;
  gap: 0.2rem;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.schedule__time {
  font: inherit;
  font-size: var(--fs-1);
  font-variant-numeric: tabular-nums;
  min-height: 2.75rem;
  padding: 0.3rem 0.6rem;
  color: var(--c-silk);
  background: var(--surface-inset);
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  color-scheme: dark;
}

.presets {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.countdown {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.countdown__value {
  font-size: var(--fs-3);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--c-filament);
}

.countdown__label {
  font-size: var(--fs-small);
  font-weight: 400;
  color: var(--c-fibreglass);
  margin-left: 0.4rem;
}

.control__remove {
  justify-self: start;
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.45rem 1rem;
  color: var(--c-danger);
  background: transparent;
  border: 1px solid var(--c-danger);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.control__remove:hover {
  background: var(--danger-tint);
}
</style>
