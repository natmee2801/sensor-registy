import { inject, onMounted, onUnmounted, type InjectionKey, type Ref } from 'vue'

/** Rail focus shared by the stage and the views (no three.js here, so it stays in the main chunk). */
export interface BoardFocus {
  focusId: Ref<string | null>
  setFocus(id: string): void
  step(delta: 1 | -1): void
  /** Ids the rail shows, in order (search narrows it). */
  railIds: Readonly<Ref<string[]>>
  /** null shows every device. */
  setFilter(ids: string[] | null): void
}

export type InsetSide = 'left' | 'right' | 'bottom'

export interface SceneInsets {
  /** `side` is re-read on every measure, so a panel can move from the left (desktop) to the bottom (mobile). */
  register(el: HTMLElement, side: () => InsetSide): () => void
  /** Re-measure every panel (for moves a ResizeObserver cannot see, such as a transform). */
  refresh(): void
}

export const BOARD_FOCUS: InjectionKey<BoardFocus> = Symbol('boardFocus')
export const SCENE_INSETS: InjectionKey<SceneInsets> = Symbol('sceneInsets')

export function useBoardFocus(): BoardFocus {
  const f = inject(BOARD_FOCUS)
  if (!f) throw new Error('useBoardFocus() needs <BoardStage> above it')
  return f
}

/** Tell the stage that `el` covers one side of the canvas, so boards are framed beside it. */
export function useSceneInset(
  el: Ref<HTMLElement | null>,
  side: InsetSide | (() => InsetSide),
): { refresh: () => void } {
  const insets = inject(SCENE_INSETS, null)
  let release: (() => void) | null = null
  onMounted(() => {
    if (insets && el.value) release = insets.register(el.value, typeof side === 'function' ? side : () => side)
  })
  onUnmounted(() => release?.())
  return { refresh: () => insets?.refresh() }
}
