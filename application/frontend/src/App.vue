<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import { RouterView, useRoute, useRouter } from 'vue-router'
import AppNav from '@/components/AppNav.vue'
import BoardStage from '@/components/BoardStage.vue'
import ToastStack from '@/components/ToastStack.vue'
import { useDevicesStore } from '@/stores/devices'
import { newAnnouncements, toasts } from '@/lib/pairingUi'

const store = useDevicesStore()
const route = useRoute()
// the dev-only scene lab runs its own stage
const isLab = computed(() => route.name === 'scene-lab')
const loaded = ref(false)
const router = useRouter()

// ---------- "a new board announced itself", wherever the user is ----------
let knownMacs: Set<string> | null = null
watch(
  [() => store.unclaimedList, loaded],
  ([sessions, ready]) => {
    if (!ready) return
    const fresh = newAnnouncements(knownMacs, sessions)
    knownMacs = new Set(sessions.map((s) => s.mac))
    const onPairingTab = route.name === 'devices' && route.query.tab === 'pairing'
    for (const s of fresh) {
      if (onPairingTab) continue // the row and the NodeMCU in the scene already say it
      toasts.push({
        key: `pair-${s.mac}`,
        message: `พบบอร์ดใหม่ ${s.proposedId}`,
        detail: `MAC ${s.mac} รอให้ยืนยัน`,
        timeoutMs: 12_000,
        action: {
          label: 'ยืนยันเลย',
          run: () => router.push({ name: 'devices', query: { tab: 'pairing', claim: s.mac } }),
        },
      })
    }
    // a board claimed elsewhere (another tab, another person) no longer needs its notice
    for (const t of toasts.items.value) {
      if (t.key.startsWith('pair-') && !knownMacs.has(t.key.slice(5))) toasts.dismiss(t.key)
    }
  },
)

onMounted(() => {
  // the DOM renders straight away; the board assembles once the device list has arrived
  store
    .refreshAll()
    .catch(() => {})
    .finally(() => {
      loaded.value = true
    })
  store.subscribeEvents()
})

onUnmounted(() => {
  store.unsubscribeEvents()
})
</script>

<template>
  <RouterView v-if="isLab" />
  <BoardStage v-else :loaded="loaded">
    <div class="shell">
      <AppNav />
      <ToastStack />
      <RouterView v-slot="{ Component }">
        <Transition name="route" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </div>
  </BoardStage>
</template>

<style scoped>
@media (prefers-reduced-motion: no-preference) {
  .route-enter-active {
    transition: opacity var(--dur-slow) var(--ease-out);
  }
  .route-leave-active {
    transition: opacity var(--dur-quick) ease-in;
  }
  .route-enter-from,
  .route-leave-to {
    opacity: 0;
  }
}

.shell {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
  font-family: var(--font);
  color: var(--c-silk);
}
</style>
