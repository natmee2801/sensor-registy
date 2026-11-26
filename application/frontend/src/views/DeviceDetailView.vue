<script setup lang="ts">
/**
 * Detail: the board explodes in the scene (BoardStage drives that from the route);
 * this view is the control panel, docked right on desktop and a bottom sheet on mobile.
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useDevicesStore } from '@/stores/devices'
import DeviceControl from '@/components/DeviceControl.vue'
import DeviceHistory from '@/components/DeviceHistory.vue'
import { useSceneInset } from '@/scene/sceneContext'

const props = defineProps<{ id: string }>()

const router = useRouter()
const store = useDevicesStore()
const { devices, states, loading } = storeToRefs(store)

const device = computed(() => devices.value[props.id] ?? null)
const isOnline = computed(() => states.value[props.id]?.isOnline ?? false)

// a cold deep link fetches this one device; until that settles it is "loading", not "not found"
const fetching = ref(false)
const fetchOne = () => {
  if (device.value) return
  fetching.value = true
  store
    .refreshDevice(props.id)
    .catch(() => {})
    .finally(() => (fetching.value = false))
}
onMounted(fetchOne)
watch(() => props.id, fetchOne)

const handleRemoved = () => router.push({ name: 'devices' })

const registered = computed(() =>
  device.value
    ? new Intl.DateTimeFormat('th-TH', { dateStyle: 'medium' }).format(new Date(device.value.createdAt))
    : '',
)

// ---------- panel placement + mobile sheet ----------
const MOBILE = window.matchMedia('(max-width: 640px)')
const mobile = ref(MOBILE.matches)
const onMedia = () => (mobile.value = MOBILE.matches)
onMounted(() => MOBILE.addEventListener('change', onMedia))
onUnmounted(() => MOBILE.removeEventListener('change', onMedia))

const panel = ref<HTMLElement | null>(null)
const { refresh: refreshInsets } = useSceneInset(panel, () => (MOBILE.matches ? 'bottom' : 'right'))

/** Sheet height is 88vh; "peek" slides it down so 40vh shows. */
const PEEK_VH = 40
const FULL_VH = 88
const expanded = ref(false)
const dragOffset = ref<number | null>(null) // px the sheet is pulled down from full while dragging

const restOffset = () => (expanded.value ? 0 : ((FULL_VH - PEEK_VH) / 100) * window.innerHeight)
const sheetStyle = computed(() => {
  if (!mobile.value) return undefined
  const y = dragOffset.value ?? restOffset()
  return { transform: `translateY(${y}px)`, transition: dragOffset.value === null ? undefined : 'none' }
})

const toggleSheet = () => {
  expanded.value = !expanded.value
}
watch(expanded, () => setTimeout(refreshInsets, 320))

let startY = 0
let startOffset = 0
let moved = false
const onHandleDown = (e: PointerEvent) => {
  if (!mobile.value) return
  startY = e.clientY
  startOffset = restOffset()
  moved = false
  ;(e.currentTarget as HTMLElement).setPointerCapture(e.pointerId)
}
const onHandleMove = (e: PointerEvent) => {
  if (!mobile.value || !(e.currentTarget as HTMLElement).hasPointerCapture(e.pointerId)) return
  const dy = e.clientY - startY
  if (Math.abs(dy) > 4) moved = true
  const max = ((FULL_VH - PEEK_VH) / 100) * window.innerHeight
  dragOffset.value = Math.min(max, Math.max(0, startOffset + dy))
}
const onHandleUp = (e: PointerEvent) => {
  if (!mobile.value) return
  ;(e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId)
  if (dragOffset.value !== null && moved) {
    const max = ((FULL_VH - PEEK_VH) / 100) * window.innerHeight
    expanded.value = dragOffset.value < max / 2
  }
  dragOffset.value = null
}
const onHandleClick = () => {
  if (moved) {
    moved = false
    return
  }
  toggleSheet()
}

const onKey = (e: KeyboardEvent) => {
  if (e.key === 'Escape' && mobile.value) toggleSheet()
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <section class="detail">
    <RouterLink to="/" class="detail__back scene-panel">← อุปกรณ์ทั้งหมด</RouterLink>

    <aside
      ref="panel"
      class="detail__panel scene-panel"
      :class="{ 'detail__panel--sheet': mobile, 'detail__panel--full': mobile && expanded }"
      :style="sheetStyle"
      :aria-label="device ? `ควบคุม ${device.id}` : 'รายละเอียดอุปกรณ์'"
    >
      <button
        v-if="mobile"
        type="button"
        class="detail__handle"
        :aria-expanded="expanded"
        :aria-label="expanded ? 'ย่อแผงควบคุม' : 'ขยายแผงควบคุม'"
        @pointerdown="onHandleDown"
        @pointermove="onHandleMove"
        @pointerup="onHandleUp"
        @pointercancel="onHandleUp"
        @click="onHandleClick"
      >
        <span class="detail__grip" aria-hidden="true" />
      </button>

      <template v-if="device">
        <header class="detail__head">
          <p class="detail__id">{{ device.id }}</p>
          <h1 class="detail__loc">{{ device.location }}</h1>
          <p class="detail__meta">
            <span class="detail__led" :class="{ 'detail__led--off': !isOnline }" aria-hidden="true" />
            {{ isOnline ? 'ออนไลน์' : 'ออฟไลน์' }}
            <span class="detail__since">ลงทะเบียนเมื่อ {{ registered }}</span>
          </p>
        </header>

        <DeviceControl :device-id="device.id" @removed="handleRemoved">
          <template #before-remove>
            <details class="detail__history">
              <summary>ประวัติ</summary>
              <DeviceHistory :device-id="device.id" />
            </details>
          </template>
        </DeviceControl>
      </template>

      <p v-else-if="fetching || loading" class="detail__state" role="status">กำลังโหลดข้อมูลบอร์ด…</p>

      <div v-else class="detail__state">
        <p class="detail__missing">ไม่พบอุปกรณ์ {{ id }} อาจถูกลบไปแล้ว</p>
        <RouterLink to="/" class="detail__link">กลับไปที่รายการอุปกรณ์</RouterLink>
      </div>
    </aside>
  </section>
</template>

<style scoped>
.detail__back {
  position: fixed;
  top: 3.9rem;
  left: 1.25rem;
  display: inline-flex;
  align-items: center;
  min-height: 2.75rem;
  padding: 0 0.25rem;
  font-weight: 500;
  color: var(--c-silk);
  text-decoration: none;
  text-shadow: 0 1px 2px rgb(0 0 0 / 0.6);
}

.detail__back:hover {
  color: var(--c-copper);
}

.detail__panel {
  position: fixed;
  top: 1rem;
  right: 1rem;
  bottom: 1rem;
  width: 24rem;
  overflow-y: auto;
  overscroll-behavior: contain;
  display: grid;
  align-content: start;
  gap: 1.25rem;
  padding: 1.25rem 1.25rem 1.5rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-radius: var(--radius-md);
}

.detail__head {
  display: grid;
  gap: 0.2rem;
}

.detail__id {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.detail__loc {
  font-size: var(--fs-3);
  font-weight: 700;
  line-height: 1.2;
  overflow-wrap: anywhere;
}

.detail__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-top: 0.3rem;
  font-weight: 500;
}

.detail__led {
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: #6fd3ff;
}

.detail__led--off {
  background: var(--c-dead);
}

.detail__since {
  font-weight: 400;
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
}

.detail__history {
  border-top: 1px solid var(--edge);
  padding-top: 0.9rem;
}

.detail__history summary {
  font-weight: 700;
  cursor: pointer;
  min-height: 2.75rem;
  display: flex;
  align-items: center;
}

.detail__history[open] summary {
  margin-bottom: 0.5rem;
}

.detail__state {
  display: grid;
  gap: 0.6rem;
  color: var(--c-fibreglass);
}

.detail__missing {
  font-size: var(--fs-1);
  font-weight: 700;
  color: var(--c-silk);
  overflow-wrap: anywhere;
}

.detail__link {
  color: var(--c-copper);
}

/* ---------- mobile bottom sheet ---------- */
.detail__panel--sheet {
  top: auto;
  left: 0;
  right: 0;
  bottom: 0;
  width: auto;
  height: 88vh;
  height: 88dvh;
  padding-top: 0;
  border-radius: var(--radius-md) var(--radius-md) 0 0;
  border-bottom: none;
  transition: transform var(--dur-slow) var(--ease-out);
  overflow-y: hidden;
}

.detail__panel--full {
  overflow-y: auto;
}

.detail__handle {
  position: sticky;
  top: 0;
  z-index: 1;
  display: grid;
  place-items: center;
  height: 2.75rem;
  margin: 0 -1.25rem;
  background: var(--surface-panel);
  border: none;
  cursor: grab;
  touch-action: none;
}

.detail__grip {
  width: 2.5rem;
  height: 0.25rem;
  border-radius: 2px;
  background: var(--edge-strong);
}

@media (max-width: 640px) {
  .detail__back {
    top: 3.4rem;
    left: 0.75rem;
  }
}
</style>
