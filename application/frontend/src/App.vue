<script setup lang="ts">
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import AppNav from '@/components/AppNav.vue'
import BoardStage from '@/components/BoardStage.vue'
import { useDevicesStore } from '@/stores/devices'

const store = useDevicesStore()
const route = useRoute()
// the dev-only scene lab runs its own stage
const isLab = computed(() => route.name === 'scene-lab')
const loaded = ref(false)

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
