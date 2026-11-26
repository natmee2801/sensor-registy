<script setup lang="ts">
import { RouterLink } from 'vue-router'
</script>

<template>
  <nav class="nav" aria-label="หลัก">
    <RouterLink to="/" class="nav__brand scene-panel">
      <svg class="nav__mark" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
        <rect x="2.5" y="5.5" width="19" height="13" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.5" />
        <rect x="6" y="9" width="4" height="6" fill="currentColor" />
        <rect x="11.5" y="9" width="4" height="6" fill="currentColor" />
        <circle cx="18.5" cy="8.5" r="0.9" fill="currentColor" />
      </svg>
      Wallbox
    </RouterLink>
  </nav>
</template>

<style scoped>
.nav {
  position: fixed;
  top: 1rem;
  left: 1.25rem;
  z-index: 2;
}

.nav__brand {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  min-height: 2.6rem;
  padding: 0 0.25rem;
  font-size: var(--fs-1);
  font-weight: 700;
  color: var(--c-silk);
  text-decoration: none;
  text-shadow: 0 1px 2px rgb(0 0 0 / 0.6);
}

.nav__mark {
  color: var(--c-copper);
}

@media (max-width: 640px) {
  .nav {
    left: 0.75rem;
  }
}
</style>
