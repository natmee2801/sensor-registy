<script setup lang="ts">
/** Three-position switch for both lamps. The board changes only once the backend confirms. */
import { computed, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { useDevicesStore } from '@/stores/devices'
import { BRIGHTNESS_LABELS, BRIGHTNESS_LEVELS, type BrightnessLevel } from '@/types/device'

const props = defineProps<{ deviceId: string }>()

const store = useDevicesStore()
const route = useRoute()
// in the detail panel the schedule controls sit right below, so no link to them
const inDetail = computed(() => route.name === 'device-detail')
const level = computed(() => store.getBrightness(props.deviceId))
const online = computed(() => store.states[props.deviceId]?.isOnline ?? false)
const auto = computed(() => store.getDeviceMode(props.deviceId) === 'auto')
const pending = computed(() => store.isPending(props.deviceId))
const disabled = computed(() => !online.value || auto.value)
const error = ref<string | null>(null)

const choose = async (next: BrightnessLevel) => {
  if (disabled.value || next === level.value) return
  error.value = null
  try {
    await store.setBrightness(props.deviceId, next)
  } catch (err) {
    error.value = err instanceof Error ? err.message : 'สั่งงานไม่สำเร็จ'
  }
}

// arrow keys move between segments, as a radiogroup should
const onKey = (e: KeyboardEvent, i: number) => {
  const delta = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
  if (!delta) return
  e.preventDefault()
  e.stopPropagation()
  const next = BRIGHTNESS_LEVELS[(i + delta + BRIGHTNESS_LEVELS.length) % BRIGHTNESS_LEVELS.length]!
  void choose(next)
  const group = (e.currentTarget as HTMLElement).parentElement
  ;(group?.children[BRIGHTNESS_LEVELS.indexOf(next)] as HTMLElement | undefined)?.focus()
}
</script>

<template>
  <div class="switch">
    <div
      class="switch__track"
      role="radiogroup"
      aria-label="ความสว่าง"
      :aria-disabled="disabled"
      :aria-busy="pending"
    >
      <button
        v-for="(l, i) in BRIGHTNESS_LEVELS"
        :key="l"
        type="button"
        role="radio"
        class="switch__seg"
        :class="{ 'switch__seg--on': level === l }"
        :aria-checked="level === l"
        :tabindex="level === l ? 0 : -1"
        :disabled="disabled"
        @click="choose(l)"
        @keydown="onKey($event, i)"
      >
        {{ BRIGHTNESS_LABELS[l] }}
      </button>
    </div>
    <p v-if="auto" class="switch__note">
      โหมดอัตโนมัติ
      <RouterLink v-if="!inDetail" :to="{ name: 'device-detail', params: { id: deviceId } }" class="switch__link">ตั้งเวลาเอง</RouterLink>
    </p>
    <p v-else-if="error" class="switch__note switch__note--error" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.switch {
  display: grid;
  gap: 0.4rem;
}

.switch__track {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.3rem;
}

.switch__seg {
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.5rem 0.6rem;
  color: var(--c-silk);
  background: var(--surface-inset);
  border: 1px solid var(--edge);
  border-radius: var(--radius-sm);
  cursor: pointer;
  transition:
    border-color var(--dur-quick) var(--ease-out),
    color var(--dur-quick) var(--ease-out);
}

.switch__seg:hover:not(:disabled) {
  border-color: var(--edge-strong);
}

.switch__seg--on {
  color: var(--c-filament);
  border-color: var(--c-copper);
  background: var(--copper-tint);
  font-weight: 700;
}

.switch__seg:disabled {
  cursor: not-allowed;
  color: var(--c-dead);
}

.switch__seg--on:disabled {
  color: var(--c-fibreglass);
  border-color: var(--edge-strong);
  background: var(--surface-inset);
}

.switch__track[aria-busy='true'] .switch__seg--on {
  border-style: dashed;
}

.switch__note {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.switch__note--error {
  color: var(--c-danger);
}

.switch__link {
  color: var(--c-copper);
  margin-left: 0.4rem;
}
</style>
