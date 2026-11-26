<script setup lang="ts">
/**
 * The rail. The boards themselves are drawn by BoardStage; this view is the chrome around them:
 * search + count + tabs along the top, the focused board's panel bottom-left.
 */
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useDevicesStore } from '@/stores/devices'
import FocusPanel from '@/components/FocusPanel.vue'
import PairingCard from '@/components/PairingCard.vue'
import ClaimDeviceModal from '@/components/ClaimDeviceModal.vue'
import { useBoardFocus, useSceneInset } from '@/scene/sceneContext'
import type { PairingSession } from '@/types/device'

const store = useDevicesStore()
const { deviceList, unclaimedList, loading } = storeToRefs(store)
const route = useRoute()
const router = useRouter()
const focus = useBoardFocus()

// the tab lives in the URL so the scene can switch to the pairing view too
const tab = computed<'devices' | 'pairing'>(() => (route.query.tab === 'pairing' ? 'pairing' : 'devices'))
const setTab = (t: 'devices' | 'pairing') =>
  router.replace({ query: t === 'pairing' ? { ...route.query, tab: 'pairing' } : {} })

// ---------- search narrows the rail ----------
const query = ref('')
const filtered = computed(() => store.searchDevices(query.value))
watch(
  () => (query.value.trim() ? filtered.value.map((d) => d.id) : null),
  (ids) => focus.setFilter(ids),
  { immediate: true },
)
onUnmounted(() => focus.setFilter(null))

const totalCount = computed(() => deviceList.value.length)
const onlineCount = computed(() => deviceList.value.filter((d) => store.states[d.id]?.isOnline).length)

// ---------- focused board ----------
const focusIndex = computed(() => (focus.focusId.value ? focus.railIds.value.indexOf(focus.focusId.value) : -1))
const focused = computed(() => (focus.focusId.value ? store.getDevice(focus.focusId.value) : undefined))
const open = () => {
  if (focused.value) void router.push({ name: 'device-detail', params: { id: focused.value.id } })
}

const onKey = (e: KeyboardEvent) => {
  if (tab.value !== 'devices') return
  const t = e.target as HTMLElement | null
  if (t?.closest('input, textarea, [role="radiogroup"], dialog')) return
  if (e.key === 'ArrowLeft') focus.step(-1)
  else if (e.key === 'ArrowRight') focus.step(1)
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))

// ---------- pairing tab (restyled in the pairing task) ----------
const STALE_HIDE_MS = 5 * 60 * 1000
const nowTick = ref(Date.now())
const tick = setInterval(() => (nowTick.value = Date.now()), 10_000)
onUnmounted(() => clearInterval(tick))
const visibleUnclaimed = computed(() =>
  unclaimedList.value.filter((s) => nowTick.value - new Date(s.lastSeenAt).getTime() < STALE_HIDE_MS),
)
const pairingCount = computed(() => visibleUnclaimed.value.length)

const selectedSession = ref<PairingSession | null>(null)

// ?claim=<mac> (from the "ยืนยันเลย" notification) opens the form for that board
watch(
  [() => route.query.claim, unclaimedList],
  ([mac]) => {
    if (typeof mac !== 'string') return
    const session = unclaimedList.value.find((x) => x.mac === mac)
    if (session) selectedSession.value = session
    const { claim: _claim, ...rest } = route.query
    router.replace({ query: rest })
  },
  { immediate: true },
)

// ---------- keep the boards clear of the panels ----------
const MOBILE = window.matchMedia('(max-width: 640px)')
const bottomPanel = ref<HTMLElement | null>(null)
useSceneInset(bottomPanel, () => (MOBILE.matches ? 'bottom' : 'left'))
</script>

<template>
  <section class="rail">
    <div class="rail__top">
      <label class="rail__search scene-panel">
        <span class="sr-only">ค้นหาอุปกรณ์</span>
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <circle cx="11" cy="11" r="6.5" fill="none" stroke="currentColor" stroke-width="1.7" />
          <path d="m20 20-3.5-3.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
        </svg>
        <input v-model="query" type="search" placeholder="ค้นหาด้วย device_id หรือห้อง" autocomplete="off" />
      </label>

      <p class="rail__count">
        <strong>{{ onlineCount }}</strong> จาก {{ totalCount }} บอร์ดออนไลน์
      </p>

      <div class="rail__tabs scene-panel" role="tablist" aria-label="มุมมอง">
        <button
          type="button"
          role="tab"
          class="rail__tab"
          :aria-selected="tab === 'devices'"
          @click="setTab('devices')"
        >
          บอร์ด <span class="rail__tab-n">{{ totalCount }}</span>
        </button>
        <button
          type="button"
          role="tab"
          class="rail__tab"
          :class="{ 'rail__tab--waiting': pairingCount > 0 && tab !== 'pairing' }"
          :aria-selected="tab === 'pairing'"
          @click="setTab('pairing')"
        >
          Pairing <span class="rail__tab-n">{{ pairingCount }}</span>
        </button>
      </div>
    </div>

    <div ref="bottomPanel" class="rail__bottom">
      <template v-if="tab === 'devices'">
        <div v-if="loading && totalCount === 0" class="rail__empty scene-panel">
          <p>กำลังโหลดรายการบอร์ด…</p>
        </div>

        <div v-else-if="totalCount === 0" class="rail__empty scene-panel">
          <p class="rail__empty-title">ยังไม่มีอุปกรณ์</p>
          <p>เสียบไฟบอร์ดตัวแรก แล้วกดยืนยันในแท็บ Pairing</p>
          <button type="button" class="rail__empty-action" @click="setTab('pairing')">ไปที่แท็บ Pairing</button>
        </div>

        <div v-else-if="filtered.length === 0" class="rail__empty scene-panel" role="status">
          <p>ไม่พบอุปกรณ์ที่ตรงกับ “{{ query }}” ลองค้นด้วย device_id หรือชื่อห้อง</p>
        </div>

        <FocusPanel
          v-else-if="focused"
          :device="focused"
          :index="focusIndex"
          :total="focus.railIds.value.length"
          @step="focus.step"
          @open="open"
        />
      </template>

      <div v-else class="rail__pairing scene-panel">
        <p v-if="pairingCount === 0" class="rail__empty-copy">
          ยังไม่มีบอร์ดรอยืนยัน เสียบไฟบอร์ดใหม่ แล้วรอสักครู่ บอร์ดจะประกาศตัวเอง
        </p>
        <PairingCard
          v-for="session in visibleUnclaimed"
          :key="session.mac"
          :session="session"
          @claim="selectedSession = $event"
        />
      </div>
    </div>

    <ClaimDeviceModal :session="selectedSession" @close="selectedSession = null" />
  </section>
</template>

<style scoped>
.rail__top {
  position: fixed;
  top: 1rem;
  right: 1.25rem;
  left: 14rem;
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 0.75rem 1rem;
  flex-wrap: wrap;
}

.rail__search {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  width: min(20rem, 100%);
  padding: 0 0.75rem;
  color: var(--c-fibreglass);
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-radius: var(--radius-sm);
}

.rail__search:focus-within {
  border-color: var(--c-copper);
}

.rail__search input {
  flex: 1;
  min-width: 0;
  min-height: 2.6rem;
  font: inherit;
  color: var(--c-silk);
  background: none;
  border: none;
  outline: none;
}

.rail__count {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  text-shadow: 0 1px 2px rgb(0 0 0 / 0.6);
}

.rail__count strong {
  color: var(--c-silk);
  font-weight: 700;
}

.rail__tabs {
  display: flex;
  gap: 0.25rem;
  padding: 0.2rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-radius: var(--radius-sm);
}

.rail__tab {
  font: inherit;
  font-weight: 500;
  min-height: 2.2rem;
  padding: 0.25rem 0.8rem;
  color: var(--c-fibreglass);
  background: none;
  border: 1px solid transparent;
  border-radius: calc(var(--radius-sm) - 2px);
  cursor: pointer;
}

.rail__tab[aria-selected='true'] {
  color: var(--c-silk);
  border-color: var(--c-copper);
}

.rail__tab-n {
  margin-left: 0.25rem;
  font-variant-numeric: tabular-nums;
  color: var(--c-fibreglass);
}

.rail__tab--waiting .rail__tab-n {
  color: var(--c-filament);
  font-weight: 700;
}

.rail__bottom {
  position: fixed;
  left: 1.25rem;
  bottom: 1.25rem;
  width: min(24rem, calc(100vw - 2.5rem));
  max-height: calc(100dvh - 7rem);
  overflow: auto;
}

.rail__empty,
.rail__pairing {
  display: grid;
  gap: 0.6rem;
  padding: 1rem 1.1rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge);
  border-radius: var(--radius-md);
}

.rail__empty-title {
  font-size: var(--fs-2);
  font-weight: 700;
}

.rail__empty-copy {
  color: var(--c-fibreglass);
}

.rail__empty-action {
  justify-self: start;
  font: inherit;
  font-weight: 500;
  min-height: 2.75rem;
  padding: 0.4rem 1rem;
  color: var(--c-filament);
  background: var(--copper-tint);
  border: 1px solid var(--c-copper);
  border-radius: var(--radius-sm);
  cursor: pointer;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

@media (max-width: 640px) {
  .rail__top {
    left: 0.75rem;
    right: 0.75rem;
    top: 3.6rem;
    justify-content: space-between;
  }

  .rail__search {
    width: 100%;
  }

  .rail__bottom {
    left: 0.5rem;
    right: 0.5rem;
    bottom: 0.5rem;
    width: auto;
    max-height: 55dvh;
  }
}
</style>
