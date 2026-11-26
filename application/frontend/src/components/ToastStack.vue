<script setup lang="ts">
import { toasts } from '@/lib/pairingUi'

const { items, dismiss } = toasts

const run = (key: string, fn: () => void) => {
  dismiss(key)
  fn()
}
</script>

<template>
  <!-- polite: a new board announcing itself should not interrupt what is being read -->
  <div class="toasts" role="region" aria-label="การแจ้งเตือน" aria-live="polite">
    <TransitionGroup name="toast">
      <article
        v-for="t in items"
        :key="t.key"
        class="toast scene-panel"
        :class="`toast--${t.tone ?? 'info'}`"
      >
        <span class="toast__led" aria-hidden="true" />
        <div class="toast__body">
          <p class="toast__msg">{{ t.message }}</p>
          <p v-if="t.detail" class="toast__detail">{{ t.detail }}</p>
        </div>
        <div class="toast__actions">
          <button v-if="t.action" type="button" class="toast__action" @click="run(t.key, t.action.run)">
            {{ t.action.label }}
          </button>
          <button type="button" class="toast__close" aria-label="ปิดการแจ้งเตือน" @click="dismiss(t.key)">
            <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
              <path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
            </svg>
          </button>
        </div>
      </article>
    </TransitionGroup>
  </div>
</template>

<style scoped>
.toasts {
  /* top centre: clear of the search bar and tabs (top right) and of the docked detail panel */
  position: fixed;
  top: 1rem;
  left: 50%;
  transform: translateX(-50%);
  z-index: 60;
  width: min(24rem, calc(100vw - 2rem));
  display: grid;
  gap: 0.5rem;
  pointer-events: none;
}

.toast {
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 0.75rem;
  padding: 0.75rem 0.75rem 0.75rem 0.9rem;
  background: var(--surface-panel);
  border: 1px solid var(--edge-strong);
  border-radius: var(--radius-md);
  box-shadow: 0 12px 32px rgb(0 0 0 / 0.45);
  color: var(--c-silk);
}

.toast__led {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: #6fd3ff;
  box-shadow: 0 0 8px #6fd3ff;
}
.toast--info .toast__led {
  animation: toast-blink 1s steps(2, jump-none) infinite;
}
.toast--success .toast__led {
  background: var(--c-filament);
  box-shadow: 0 0 8px var(--c-filament);
}

.toast__msg {
  font-weight: 700;
  line-height: 1.35;
  overflow-wrap: anywhere;
}
.toast__detail {
  font-size: var(--fs-small);
  color: var(--c-fibreglass);
  overflow-wrap: anywhere;
}

.toast__actions {
  display: flex;
  align-items: center;
  gap: 0.25rem;
}
.toast__action {
  font: inherit;
  font-weight: 700;
  min-height: 2.5rem;
  padding: 0.3rem 0.8rem;
  color: var(--c-filament);
  background: var(--copper-tint);
  border: 1px solid var(--c-copper);
  border-radius: var(--radius-sm);
  cursor: pointer;
  white-space: nowrap;
}
.toast__close {
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  color: var(--c-fibreglass);
  background: transparent;
  border: 0;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.toast__close:hover {
  color: var(--c-silk);
}
.toast__action:focus-visible,
.toast__close:focus-visible {
  outline: 2px solid var(--c-copper);
  outline-offset: 2px;
}

@keyframes toast-blink {
  50% {
    opacity: 0.25;
  }
}

@media (prefers-reduced-motion: no-preference) {
  .toast-enter-active,
  .toast-leave-active {
    transition:
      opacity var(--dur-quick) var(--ease-out),
      transform var(--dur-quick) var(--ease-out);
  }
  .toast-enter-from {
    opacity: 0;
    transform: translateY(-0.5rem);
  }
  .toast-leave-to {
    opacity: 0;
    transform: translateX(1rem);
  }
}
@media (prefers-reduced-motion: reduce) {
  .toast--info .toast__led {
    animation: none;
  }
}

@media (max-width: 1100px) {
  .toasts {
    top: 6.5rem;
  }
}
@media (max-width: 640px) {
  /* under the search and tabs, over the scene: the bottom of the screen holds the switch */
  .toasts {
    top: 10.25rem;
    left: 0.75rem;
    right: 0.75rem;
    transform: none;
    width: auto;
    z-index: 70;
  }
}
</style>
