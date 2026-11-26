<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import type { PairingSession } from '@/types/device'

const props = defineProps<{ session: PairingSession }>()
const emit = defineEmits<{ (e: 'claim', session: PairingSession): void }>()

const nowTick = ref(Date.now())
let timer: ReturnType<typeof setInterval> | null = null

onMounted(() => {
  timer = setInterval(() => {
    nowTick.value = Date.now()
  }, 10_000)
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})

const staleMs = computed(
  () => nowTick.value - new Date(props.session.lastSeenAt).getTime(),
)
const isStale = computed(() => staleMs.value > 30_000)

const lastSeenLabel = computed(() => {
  const s = Math.max(0, Math.floor(staleMs.value / 1000))
  if (s < 5) return 'เพิ่งเห็น'
  if (s < 60) return `${s} วิที่แล้ว`
  if (s < 3600) return `${Math.floor(s / 60)} นาทีที่แล้ว`
  return `${Math.floor(s / 3600)} ชม.ที่แล้ว`
})

const handleClaim = () => emit('claim', props.session)
</script>

<template>
  <article class="pair" :class="{ 'pair--stale': isStale }">
    <div class="pair__who">
      <p class="pair__id">
        <span class="pair__led" aria-hidden="true" />
        {{ session.proposedId }}
      </p>
      <p class="pair__meta">
        MAC {{ session.mac }}<template v-if="session.fw">, เฟิร์มแวร์ {{ session.fw }}</template>
      </p>
      <p class="pair__seen">
        {{ isStale ? `ไม่ตอบสนอง เห็นล่าสุด ${lastSeenLabel}` : `ประกาศตัว ${lastSeenLabel}` }}
      </p>
    </div>
    <button type="button" class="pair__claim" @click="handleClaim">ยืนยันอุปกรณ์</button>
  </article>
</template>

<style scoped>
.pair {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
  padding: 0.75rem 0;
  border-top: 1px solid var(--edge);
  transition: opacity var(--dur-base) var(--ease-out);
}

.pair:first-child {
  border-top: none;
  padding-top: 0;
}

.pair--stale {
  opacity: 0.5;
}

.pair__who {
  min-width: 0;
  display: grid;
  gap: 0.1rem;
}

.pair__id {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-weight: 700;
}

.pair__led {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: #6fd3ff;
}

@media (prefers-reduced-motion: no-preference) {
  .pair:not(.pair--stale) .pair__led {
    animation: pair-blink 1.4s ease-in-out infinite;
  }
}

@keyframes pair-blink {
  50% {
    opacity: 0.25;
  }
}

.pair--stale .pair__led {
  background: var(--c-dead);
}

.pair__meta,
.pair__seen {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  overflow-wrap: anywhere;
}

.pair__claim {
  flex-shrink: 0;
  font: inherit;
  font-weight: 700;
  min-height: 2.75rem;
  padding: 0.4rem 0.9rem;
  color: var(--c-filament);
  background: var(--copper-tint);
  border: 1px solid var(--c-copper);
  border-radius: var(--radius-sm);
  cursor: pointer;
}
</style>
