<script setup lang="ts">
/** The DOM half of the focused board: who it is, whether it answers, and its switch. */
import { computed } from 'vue'
import BrightnessSwitch from '@/components/BrightnessSwitch.vue'
import type { Device } from '@/types/device'

const props = defineProps<{ device: Device; index: number; total: number }>()
const emit = defineEmits<{ step: [delta: 1 | -1]; open: [] }>()

const online = computed(() => props.device.state.isOnline)
const lastSeen = computed(() => {
  const at = props.device.state.lastSeenAt
  if (!at) return 'ยังไม่เคยติดต่อ'
  return `ติดต่อล่าสุด ${new Date(at).toLocaleString('th-TH', { dateStyle: 'short', timeStyle: 'short' })}`
})

// Enter opens the board, unless it was pressed on one of the panel's own controls
const onKey = (e: KeyboardEvent) => {
  if (e.key !== 'Enter') return
  const t = e.target as HTMLElement
  if (t.closest('button, a, input')) return
  emit('open')
}
</script>

<template>
  <section class="focus scene-panel" tabindex="0" :aria-label="`${device.id} ${device.location}`" @keydown="onKey">
    <header class="focus__head">
      <div class="focus__who">
        <p class="focus__id">{{ device.id }}</p>
        <h2 class="focus__loc">{{ device.location }}</h2>
      </div>
      <nav v-if="total > 1" class="focus__nav" aria-label="เลือกบอร์ด">
        <button type="button" class="focus__step" :disabled="index === 0" aria-label="บอร์ดก่อนหน้า" @click="emit('step', -1)">‹</button>
        <span class="focus__count">{{ index + 1 }}/{{ total }}</span>
        <button type="button" class="focus__step" :disabled="index === total - 1" aria-label="บอร์ดถัดไป" @click="emit('step', 1)">›</button>
      </nav>
    </header>

    <p class="focus__status" :class="{ 'focus__status--off': !online }">
      <span class="focus__led" aria-hidden="true" />
      {{ online ? 'ออนไลน์' : 'ออฟไลน์' }}
      <span class="focus__seen">{{ lastSeen }}</span>
    </p>

    <BrightnessSwitch :device-id="device.id" />

    <button type="button" class="focus__open" @click="emit('open')">ดูรายละเอียดและตั้งเวลา</button>
  </section>
</template>

<style scoped>
.focus {
  display: grid;
  gap: 0.85rem;
  padding: 1rem 1.1rem 1.1rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-left: 3px solid var(--c-copper);
  border-radius: var(--radius-md);
}

.focus:focus-visible {
  outline-offset: 3px;
}

.focus__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 1rem;
}

.focus__who {
  min-width: 0;
}

.focus__id {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  letter-spacing: 0.02em;
}

.focus__loc {
  font-size: var(--fs-2);
  font-weight: 700;
  line-height: 1.25;
  overflow-wrap: anywhere;
}

.focus__nav {
  display: flex;
  align-items: center;
  gap: 0.3rem;
  flex-shrink: 0;
}

.focus__count {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  min-width: 2.6rem;
  text-align: center;
  font-variant-numeric: tabular-nums;
}

.focus__step {
  font: inherit;
  font-size: var(--fs-2);
  line-height: 1;
  width: 2.75rem;
  height: 2.75rem;
  color: var(--c-silk);
  background: transparent;
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.focus__step:disabled {
  opacity: 0.35;
  cursor: default;
}

.focus__status {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.45rem;
  font-weight: 500;
}

.focus__led {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: #6fd3ff;
}

.focus__status--off {
  color: var(--c-fibreglass);
}

.focus__status--off .focus__led {
  background: var(--c-dead);
}

.focus__seen {
  font-weight: 400;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.focus__open {
  justify-self: start;
  font: inherit;
  font-weight: 500;
  color: var(--c-copper);
  background: none;
  border: none;
  padding: 0.25rem 0;
  text-decoration: underline;
  text-underline-offset: 0.25em;
  cursor: pointer;
}
</style>
