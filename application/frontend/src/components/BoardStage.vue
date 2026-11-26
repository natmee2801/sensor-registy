<script setup lang="ts">
/**
 * The persistent 3D scene behind every screen. It owns the canvas, bridges store → scene,
 * and provides rail focus + panel insets to the DOM chrome rendered in its slot.
 * three.js loads lazily, so the DOM renders first and never waits on WebGL.
 */
import { computed, onMounted, onUnmounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'
import { useDevicesStore } from '@/stores/devices'
import { toBoardVisual } from '@/scene/boardState'
import { clampFocus } from '@/scene/rail'
import { detectClaims, resolveView, type View } from '@/scene/view'
import { pickTier, type Tier } from '@/scene/quality'
import { BOARD_FOCUS, SCENE_INSETS, type InsetSide } from '@/scene/sceneContext'
import type { BoardVisual } from '@/scene/types'
import type { Director as DirectorT } from '@/scene/Director'
import type { Stage as StageT } from '@/scene/Stage'

const props = defineProps<{ loaded: boolean }>()

const store = useDevicesStore()
const { deviceList, unclaimedList } = storeToRefs(store)
const route = useRoute()
const router = useRouter()

const canvas = ref<HTMLCanvasElement | null>(null)
const tier = ref<Tier>('high')
const sceneReady = ref(false)
const stage = shallowRef<StageT | null>(null)
const director = shallowRef<DirectorT | null>(null)

// ---------- reduced motion ----------
const motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)')
const reducedMotion = ref(motionQuery.matches)
const onMotionChange = () => {
  reducedMotion.value = motionQuery.matches
  director.value?.setReducedMotion(reducedMotion.value)
}

// ---------- rail focus ----------
const focusId = ref<string | null>(null)
let focusIndex = 0
const filter = ref<string[] | null>(null)
const railDevices = computed(() => {
  const f = filter.value
  if (!f) return deviceList.value
  const keep = new Set(f)
  return deviceList.value.filter((d) => keep.has(d.id))
})
const ids = computed(() => railDevices.value.map((d) => d.id))
const allIds = computed(() => deviceList.value.map((d) => d.id))
watch(
  ids,
  (list) => {
    focusIndex = clampFocus(list, focusId.value, focusIndex)
    focusId.value = focusIndex >= 0 ? list[focusIndex]! : null
  },
  { immediate: true },
)
const setFocus = (id: string) => {
  const i = ids.value.indexOf(id)
  if (i === -1) return
  focusIndex = i
  focusId.value = id
}
// the board opened in detail stays the focused one when going back to the rail (also after a deep link)
watch(
  [() => (route.name === 'device-detail' ? String(route.params.id) : null), ids],
  ([id]) => {
    if (id && id !== focusId.value) setFocus(id)
  },
  { immediate: true },
)
const step = (delta: 1 | -1) => {
  const next = ids.value[focusIndex + delta]
  if (next) setFocus(next)
}
const setFilter = (next: string[] | null) => {
  filter.value = next
}
provide(BOARD_FOCUS, { focusId, setFocus, step, railIds: ids, setFilter })

// ---------- panel insets ----------
const panels = new Map<HTMLElement, () => InsetSide>()
const GAP = 16
const measureInsets = () => {
  const d = director.value
  if (!d) return
  const insets = { left: 0, right: 0, top: 0, bottom: 0 }
  const w = window.innerWidth
  const h = window.innerHeight
  for (const [el, side] of panels) {
    const r = el.getBoundingClientRect()
    if (!r.width || !r.height) continue
    const s = side()
    if (s === 'left') insets.left = Math.max(insets.left, r.right + GAP)
    else if (s === 'right') insets.right = Math.max(insets.right, w - r.left + GAP)
    else insets.bottom = Math.max(insets.bottom, h - r.top + GAP)
  }
  d.setInsets(insets)
}
const panelObserver = new ResizeObserver(measureInsets)
provide(SCENE_INSETS, {
  register(el, side) {
    panels.set(el, side)
    panelObserver.observe(el)
    measureInsets()
    return () => {
      panels.delete(el)
      panelObserver.unobserve(el)
      measureInsets()
    }
  },
  refresh: measureInsets,
})

// ---------- store → scene ----------
const visuals = computed<Record<string, BoardVisual>>(() =>
  Object.fromEntries(railDevices.value.map((d) => [d.id, toBoardVisual(d, store.isPending(d.id))])),
)

const view = computed<View>(() =>
  resolveView(
    {
      name: String(route.name ?? ''),
      id: typeof route.params.id === 'string' ? route.params.id : undefined,
      tab: typeof route.query.tab === 'string' ? route.query.tab : undefined,
    },
    props.loaded,
    store.hasDevice,
    focusId.value,
  ),
)

// same rule as the pairing list: sessions silent for 5 min are gone; re-check as they age
const PAIR_HIDE_MS = 5 * 60 * 1000
const nowTick = ref(Date.now())
const pairTick = setInterval(() => (nowTick.value = Date.now()), 10_000)
const visibleUnclaimed = computed(() =>
  unclaimedList.value.filter((s) => nowTick.value - new Date(s.lastSeenAt).getTime() < PAIR_HIDE_MS),
)

const syncScene = () => director.value?.sync(railDevices.value, visuals.value, visibleUnclaimed.value)
watch([visuals, visibleUnclaimed], syncScene)
watch(view, (v) => director.value?.go(v))

// a claimed ESP: its pairing session disappears while a device with its MAC appears
watch(
  () => unclaimedList.value.map((s) => s.mac),
  (next, prev) => {
    const claims = detectClaims(
      prev ?? [],
      next,
      deviceList.value.map((d) => ({ id: d.id, mac: d.state.mac })),
    )
    for (const c of claims) {
      setFocus(c.deviceId)
      if (route.query.tab === 'pairing') void router.push({ name: 'devices' })
      director.value?.playClaimDrop(c.deviceId)
    }
  },
)

// the device open in detail was removed (here or elsewhere): back to the rail
watch(allIds, (now, before) => {
  const id = typeof route.params.id === 'string' ? route.params.id : null
  if (route.name === 'device-detail' && id && before?.includes(id) && !now.includes(id)) {
    void router.replace({ name: 'devices' })
  }
})

// ---------- pointer: click to select/open, swipe to step ----------
let downX = 0
let downY = 0
const SWIPE_PX = 40
const onPointerDown = (e: PointerEvent) => {
  downX = e.clientX
  downY = e.clientY
}
const onPointerUp = (e: PointerEvent) => {
  const dx = e.clientX - downX
  if (Math.abs(dx) > SWIPE_PX && Math.abs(dx) > Math.abs(e.clientY - downY)) {
    if (view.value.kind === 'list') step(dx < 0 ? 1 : -1)
    return
  }
  const id = director.value?.pick(e.clientX, e.clientY)
  if (!id) return
  if (id === focusId.value && view.value.kind === 'list') void router.push({ name: 'device-detail', params: { id } })
  else setFocus(id)
}

// ---------- boot ----------
const detectTier = (): Tier => {
  const probe = document.createElement('canvas')
  const gl = (probe.getContext('webgl2') ?? probe.getContext('webgl')) as WebGLRenderingContext | null
  if (!gl) return 'off'
  const info = gl.getExtension('WEBGL_debug_renderer_info')
  const renderer = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : ''
  gl.getExtension('WEBGL_lose_context')?.loseContext()
  return pickTier({
    webgl: true,
    renderer,
    cores: navigator.hardwareConcurrency || 4,
    dpr: window.devicePixelRatio || 1,
    mobile: window.matchMedia('(pointer: coarse)').matches,
  })
}

const teardown = () => {
  director.value?.dispose()
  stage.value?.dispose()
  director.value = null
  stage.value = null
}

let assemblyPlayed = false
const maybeAssemble = () => {
  if (assemblyPlayed || !props.loaded || !director.value) return
  assemblyPlayed = true
  void director.value.playAssembly()
}
watch(() => props.loaded, maybeAssemble)

// mouse parallax over the whole window (the chrome is pointer-events: none over the canvas)
const onPointerMove = (e: PointerEvent) => {
  if (e.pointerType !== 'mouse') return
  director.value?.setPointer((e.clientX / window.innerWidth) * 2 - 1, (e.clientY / window.innerHeight) * 2 - 1)
}

onMounted(async () => {
  window.addEventListener('pointermove', onPointerMove, { passive: true })
  motionQuery.addEventListener('change', onMotionChange)
  window.addEventListener('resize', measureInsets)
  tier.value = detectTier()
  if (tier.value === 'off' || !canvas.value) return

  try {
    const [{ Stage }, { loadBoardTemplate }, { Director }] = await Promise.all([
      import('@/scene/Stage'),
      import('@/scene/boardModel'),
      import('@/scene/Director'),
    ])
    if (!canvas.value) return
    const s = new Stage(canvas.value, tier.value)
    stage.value = s
    s.onTierChange((t) => {
      if (t === 'off') {
        tier.value = 'off'
        teardown()
      }
    })
    const template = await loadBoardTemplate()
    const d = new Director(s, template, { reducedMotion: reducedMotion.value })
    director.value = d
    measureInsets()
    syncScene()
    d.go(view.value)
    sceneReady.value = true
    maybeAssemble()
  } catch (err) {
    console.error('[scene] falling back to the static board', err)
    tier.value = 'off'
    teardown()
  }
})

onUnmounted(() => {
  motionQuery.removeEventListener('change', onMotionChange)
  window.removeEventListener('resize', measureInsets)
  window.removeEventListener('pointermove', onPointerMove)
  panelObserver.disconnect()
  clearInterval(pairTick)
  teardown()
})
</script>

<template>
  <div class="stage">
    <div class="stage__scene" :class="{ 'stage__scene--ready': sceneReady }" aria-hidden="true">
      <canvas
        v-if="tier !== 'off'"
        ref="canvas"
        class="stage__canvas"
        @pointerdown="onPointerDown"
        @pointerup="onPointerUp"
      />
      <img v-else class="stage__fallback" src="/models/wallbox.png" alt="" />
    </div>
    <div class="stage__chrome">
      <slot />
    </div>
  </div>
</template>

<style scoped>
.stage {
  position: relative;
  min-height: 100vh;
  min-height: 100dvh;
}

.stage__scene {
  position: fixed;
  inset: 0;
  z-index: 0;
  opacity: 0;
  transition: opacity var(--dur-slow) var(--ease-out);
}

.stage__scene--ready,
.stage__scene:has(.stage__fallback) {
  opacity: 1;
}

.stage__canvas {
  display: block;
  width: 100%;
  height: 100%;
  touch-action: pan-y;
  cursor: pointer;
}

.stage__fallback {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  padding: 10vh 6vw 30vh;
  opacity: 0.9;
}

/* chrome sits over the canvas; only elements marked .scene-panel catch the pointer */
.stage__chrome {
  position: relative;
  z-index: 1;
  pointer-events: none;
}

.stage__chrome :deep(.scene-panel) {
  pointer-events: auto;
}
</style>
