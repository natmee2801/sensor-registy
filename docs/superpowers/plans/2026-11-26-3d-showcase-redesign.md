# 3D Showcase Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the frontend's look with a full-screen three.js scene in which
the real KiCad wallbox board is the interface. Its bulbs, relays, OLED and
NodeMCU LED reflect live device state, and all existing controls stay
available as a quiet DOM overlay.

**Architecture:**
- One persistent `<canvas>` in `App.vue`, owned by a `Stage`. It hosts one
  `BoardInstance` per visible device, cloned from a single optimised GLB
  exported from KiCad.
- Pure modules map store state to visuals, pick a quality tier, window the
  rail and resolve the camera view. They are unit-tested.
- Three.js classes consume those modules. Vue views drive a `Director` (camera
  and choreography) from the route.
- Store, `api.ts` and types are untouched.

**Tech Stack:**
- Vue 3 beta, Pinia, vue-router 5, Vite 8, TypeScript 6
- three.js (+ `three/examples/jsm`: GLTFLoader, MeshoptDecoder, EffectComposer,
  UnrealBloomPass, CSS2DRenderer)
- `@gltf-transform/cli`, vitest, tsx
- KiCad 10 `kicad-cli` at `$LOCALAPPDATA/Programs/KiCad/10.0/bin/kicad-cli.exe`

**Spec:** `docs/superpowers/specs/2026-11-26-3d-showcase-redesign-design.md`.
Read it first: colours, type, layout sketches, anti-goals.

## Global Constraints

- Work in worktree `D:\Repo\sensor-registy-3d`, branch `feat/3d-redesign` (based
  on `feat/kicad-wallbox-board`). Never touch `master`. The PR targets
  `feat/kicad-wallbox-board`.
- Do not modify these files:
  - `src/stores/devices.ts`
  - `src/services/api.ts`
  - `src/types/device.ts`
  - anything outside `application/frontend/` except `docs/` and the root
    `CLAUDE.md` (frontend section)
- The scene is driven only by store state. No animation runs ahead of SSE,
  except the NodeMCU LED blink while `store.isPending(id)`.
- Brightness: `off` = both off, `low` = out1 only, `high` = **both** on. Button
  labels come from `BRIGHTNESS_LABELS` unchanged.
- Colours (exact hex): Soldermask `#0F2A20`, Fibreglass `#C9C2A0`, Copper
  `#B8733A`, Filament `#FFC56E`, Silkscreen `#EEEBE0`, Dead board `#5E6A6E`,
  Danger `#C2554A`. Filament is used only for on-state, never for chrome.
- Font: **Bai Jamjuree** only, at weights 400/500/700. Type scale ratio 1.25
  from 15 px body.
- Copy rules:
  - no all-caps labels except real designators (`K1`, `K2`, `U1`, `J2`, `out1`,
    `out2`)
  - no eyebrow labels, no `A · B · C` meta strings, no `→` on buttons
  - Thai sentence-style copy; backend Thai errors are shown verbatim
- DOM chrome:
  - no `backdrop-filter`, no gradient washes, no hover animations on cards
  - panels are flat `rgb(15 42 32 / .86)` with a 1 px Fibreglass edge at 18%
    alpha
- Controls are always DOM and reachable in one tap on every screen.
- Size budget: `public/models/wallbox.glb` ≤ 1.5 MB. three.js and the scene
  code live in a lazy chunk, and the DOM must render without it.
- Performance and motion:
  - 60 fps desktop, ≥ 30 fps mid-range phone
  - render on demand (no frames while idle), pause while the tab is hidden
  - `prefers-reduced-motion: reduce` means no assembly, no camera flights
    (cut + 200 ms crossfade) and no relay shake
- Without WebGL: show the static `public/models/wallbox.png` and a fully usable
  DOM UI.

## Review Focus

1. **Device deleted while focused or open in detail.** A `device_removed` SSE
   (or the user's own remove) must dispose that board's GPU resources, move
   rail focus to a neighbour, and send the camera back to the list without
   errors. Tested in Task 5 (`clampFocus`) and Task 8.
2. **Rapid toggles or SSE bursts.** Clicking หลอดที่1 → หลอดที่2 → ปิด quickly
   must end with the visuals matching the final state, with no relay stuck
   mid-click and no light left half-bright. Tested in Task 4 (`Tween` retarget).
3. **WebGL context lost** (mobile backgrounding, GPU reset). The stage must
   try to restore once. If that fails, drop to tier `off` (static image) while
   controls keep working. Tested in Task 4 (`QualityGovernor`).
4. **Long Thai location on the OLED** (up to 80 chars, combining vowels and
   tone marks). The OLED must truncate by grapheme with `…` and never split a
   base character from its marks. Tested in Task 3 (`truncateGraphemes`).
5. **Deep link to `/devices/:id` before `refreshAll()` resolves, or to an
   unknown id.** The camera holds on the list until data arrives, then flies
   in, or the not-found state shows. Tested in Task 7 (`resolveView`).

---

## File Structure

```
application/frontend/
├── scripts/board/
│   ├── kicadLayout.ts          parse .kicad_pcb → BoardLayout JSON (pure)
│   ├── kicadLayout.test.ts
│   ├── build-layout.ts         CLI: writes public/models/wallbox-layout.json
│   └── export-board.sh         kicad-cli glb + png → gltf-transform → layout
├── public/models/
│   ├── wallbox.glb  wallbox.png  wallbox-layout.json  README.md
├── src/lib/contrast.ts (+ .test.ts)    WCAG contrast ratio
├── src/scene/
│   ├── types.ts                BoardLayout, BoardVisual, Tier, View
│   ├── boardState.ts (+test)   Device → BoardVisual, truncateGraphemes
│   ├── tween.ts (+test)        retargetable scalar tween
│   ├── quality.ts (+test)      pickTier, QualityGovernor
│   ├── rail.ts (+test)         railWindow, clampFocus
│   ├── coords.ts (+test)       kicadToScene (mm → scene units)
│   ├── view.ts (+test)         resolveView, detectClaims
│   ├── Stage.ts                renderer, camera, composer, on-demand loop
│   ├── boardModel.ts           load GLB once, build procedural parts, clone
│   ├── oledTexture.ts          CanvasTexture for the OLED
│   ├── BoardInstance.ts        apply BoardVisual to one cloned board
│   ├── PairingNode.ts          bare NodeMCU for unclaimed sessions
│   └── Director.ts             rail layout, camera poses, assembly, explode, claim drop
├── src/components/
│   ├── BoardStage.vue          mounts Stage (lazy), fallback image, bridges store → scene
│   ├── FocusPanel.vue          (new) focused device: name, brightness buttons, rail ‹ ›
│   ├── BrightnessSwitch.vue    (new) ปิด/หลอดที่1/หลอดที่2 segmented control (shared)
│   ├── AppNav.vue  DeviceControl.vue  DeviceHistory.vue  ClaimDeviceModal.vue  PairingCard.vue   (restyle)
│   └── DeviceCard.vue  SplashScreen.vue  BulbVisual.vue*   (delete; *keep only if DeviceHistory still uses it)
├── src/views/SceneLab.vue      dev-only route /__lab with fake devices + buttons
└── src/assets/tokens.css  base.css  main.css   (rewrite)
```

---

### Task 1: Board asset pipeline

**Files:**
- Create: `scripts/board/kicadLayout.ts`, `scripts/board/kicadLayout.test.ts`,
  `scripts/board/build-layout.ts`, `scripts/board/export-board.sh`
- Create: `public/models/{wallbox.glb,wallbox.png,wallbox-layout.json,README.md}`
- Modify: `package.json`
  - devDeps: `vitest`, `tsx`, `@gltf-transform/cli`
  - deps: `three`, `@types/three` as a devDep
  - scripts: `"test": "vitest run"`, `"board:export": "bash scripts/board/export-board.sh"`
- Modify: `tsconfig.node.json` (include `scripts/**/*.ts`)

**Interfaces:**
- Produces (`src/scene/types.ts`, created here):

```ts
export interface FootprintPlacement { ref: string; x: number; y: number; rot: number } // mm, deg, KiCad coords (y down)
export interface BoardLayout {
  outline: { x0: number; y0: number; x1: number; y1: number } // mm, Edge.Cuts outer rect
  thicknessMm: number                                          // 1.6
  footprints: Record<string, FootprintPlacement>               // keyed by ref
}
```
- Produces: `parseKicadLayout(src: string): BoardLayout` in `scripts/board/kicadLayout.ts`.

- [ ] **Step 1: Write the failing test** `kicadLayout.test.ts`. It reads
  `../../../../hardware/wallbox-2ch/wallbox-2ch.kicad_pcb` and asserts:
  - `outline` equals `{x0:95.4, y0:95, x1:213.5, y1:155}`. This is the
    largest Edge.Cuts `gr_rect`; the small 114.2/126.5 slot rect is ignored.
  - footprint positions:
    - `U1` → `{x:157.82, y:107, rot:0}`
    - `J5` → `{x:194.69, y:122, rot:0}`
    - `K1` → `{x:121.2, y:132, rot:90}`
    - `K2` → `{x:139.3, y:132, rot:90}`
  - `Object.keys(footprints).length === 20`
  - a footprint's own `(at …)` is used, not the `(at …)` of its nested
    `property` nodes (K1's Reference property is at `8.1 9.2`, which must not
    be returned)
- [ ] **Step 2:** Run `npm --prefix application/frontend test -- kicadLayout`.
  Expected: FAIL, module not found.
- [ ] **Step 3:** Implement `parseKicadLayout`. Use a minimal s-expression
  tokenizer: take the footprint's first direct-child `at` and its
  `property "Reference"` value. `rot` defaults to 0.
- [ ] **Step 4:** Run the test. Expected: PASS.
- [ ] **Step 5:** Write `build-layout.ts`, which reads the pcb path from argv and
  writes JSON to argv[2]. Then write `export-board.sh`, which runs from
  `application/frontend` and does the following, in order:
  1. `kicad-cli pcb export glb --subst-models --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask -o $TMP/raw.glb ../../hardware/wallbox-2ch/wallbox-2ch.kicad_pcb`
  2. `kicad-cli pcb render --side top --quality high --width 1600 --height 900 --background transparent -o public/models/wallbox.png <pcb>`
     (if `pcb render` flags differ in 10.0.7, check `--help` and adapt)
  3. `gltf-transform optimize $TMP/raw.glb public/models/wallbox.glb --compress meshopt --texture-compress false`
     It must keep node names: verify that `K1`, `K2`, `J2`, `D1` survive, and
     add `--flatten false --join false` if they don't.
  4. `tsx scripts/board/build-layout.ts <pcb> public/models/wallbox-layout.json`
- [ ] **Step 6:** Run `npm --prefix application/frontend run board:export`, then
  `ls -la public/models`. Expected: `wallbox.glb` ≤ 1,572,864 bytes, and the png
  and json exist. Script a check that the names `K1`, `K2`, `J2` are still in the
  GLB JSON chunk; it should print `ok`.
- [ ] **Step 7:** Write `public/models/README.md`: what these files are, the
  source pcb and branch, and `npm run board:export` to regenerate.
- [ ] **Step 8: Commit**: `feat(frontend): KiCad board → optimised GLB + layout pipeline`

### Task 2: Design tokens, font, DOM shell

**Files:**
- Create: `src/lib/contrast.ts`, `src/lib/contrast.test.ts`
- Rewrite: `src/assets/tokens.css`, `src/assets/base.css`
- Modify: `index.html`
  - swap the Google Fonts link to Bai Jamjuree 400;500;700 with `display=swap`
  - set `theme-color` to `#0F2A20`
- Modify: `vite.config.ts`: manifest `theme_color`/`background_color` `#0F2A20`
- Modify: `src/App.vue`: delete the `page__wash` divs and their styles. The shell
  width rule moves into the views (Task 9).

**Interfaces:**
- Produces: `contrastRatio(fgHex: string, bgHex: string): number` (WCAG 2.x).
- Produces CSS custom properties used by every later task:
  - colours: `--c-soldermask`, `--c-fibreglass`, `--c-copper`, `--c-filament`,
    `--c-silk`, `--c-dead`, `--c-danger`
  - surfaces: `--surface-panel`, `--edge`
  - type: `--font`, `--fs-0` (15px), `--fs-1` (18.75px), `--fs-2`, `--fs-3`,
    `--fs-4`, `--fs-5` (×1.25 each)
  - motion: keep the existing `--ease-out`, `--ease-spring`, `--dur-*`

- [ ] **Step 1: Failing test** `contrast.test.ts`:
  - `contrastRatio('#000000','#FFFFFF')` ≈ 21 (±0.01)
  - `contrastRatio('#EEEBE0','#0F2A20') >= 7`
  - `contrastRatio(COPPER,'#0F2A20') >= 3`, where `COPPER` is imported from a
    `TOKENS` const exported by `contrast.ts` alongside the function. Write the
    test against `'#B8733A'` first. If it fails, lighten copper until it passes,
    update both `TOKENS` and `tokens.css`, and note the final hex in the commit
    message.
  - `contrastRatio('#FFC56E','#0F2A20') >= 4.5`
- [ ] **Step 2:** Run `npm test -- contrast`. Expected: FAIL.
- [ ] **Step 3:** Implement it (sRGB → relative luminance).
- [ ] **Step 4:** Run it. Expected: PASS.
- [ ] **Step 5:** Rewrite `tokens.css` and `base.css`:
  - body background is flat `var(--c-soldermask)`
  - `:focus-visible` is a 2 px Copper outline with 2 px offset
  - scrollbar uses Fibreglass at 25%
  - remove the old amber palette names; grep `src/` for `--accent`, `--warm`,
    `--on`, `--surface` and map each use to a new token, or leave it for the
    component's restyle task, noting which
- [ ] **Step 6:** Run `npm run type-check`, then `npm run dev`. Take a
  screenshot of `/` (Playwright MCP): the font is Bai Jamjuree (check computed
  `font-family`) and the background is `#0F2A20`.
- [ ] **Step 7: Commit**: `feat(frontend): soldermask/copper/filament tokens + Bai Jamjuree`

### Task 3: Board visual state (pure)

**Files:** Create `src/scene/boardState.ts`, `src/scene/boardState.test.ts`; extend `src/scene/types.ts`

**Interfaces:**
- Consumes: `Device` and `OUTPUT_LABELS` from `@/types/device`
- Produces:

```ts
export interface BoardVisual {
  online: boolean
  pending: boolean
  bulbs: { out1: boolean; out2: boolean }    // false whenever !online
  oled: { on: boolean; lines: [string, string, string] }
}
export function toBoardVisual(device: Device, pending: boolean): BoardVisual
export function truncateGraphemes(text: string, max: number): string // Intl.Segmenter('th', {granularity:'grapheme'})
```

OLED lines when online:
1. `device.id`
2. `truncateGraphemes(device.location, 16)`
3. `` `K1 ${on|off}  K2 ${on|off}` `` using the literal `ON`/`OFF`

When offline, `oled.on` is false and the lines are `['','','']`.

- [ ] **Step 1: Failing tests:**
  - online with `out1.isOn` true and `out2` false: bulbs `{out1:true,out2:false}`,
    and `lines[2] === 'K1 ON  K2 OFF'`
  - online with both on (brightness `high`): both bulbs true
  - offline with both `isOn` true: both bulbs false, `oled.on === false`
  - `pending` is passed through
  - `truncateGraphemes('ห้องนอนชั้นสองฝั่งทิศตะวันออก', 8)`:
    - result has 8 graphemes including `…`
    - the result does not end with a combining mark before the `…` (check that
      the code point before `…` is not in `\u0E31\u0E34-\u0E3A\u0E47-\u0E4E`)
  - `truncateGraphemes('สั้น', 16) === 'สั้น'`
- [ ] **Step 2:** Run `npm test -- boardState`. Expected: FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit**: `feat(frontend): map device state to board visuals`

### Task 4: Tween, coordinates and quality tiers (pure)

**Files:** Create `src/scene/tween.ts`, `src/scene/coords.ts`,
`src/scene/quality.ts` and their `*.test.ts`

**Interfaces:**

```ts
// tween.ts — time is passed in, so it is deterministic in tests
export class Tween {
  constructor(value: number, durationMs: number, ease?: (t: number) => number)
  to(target: number, nowMs: number): void      // retarget from the current value
  sample(nowMs: number): number
  readonly active: boolean                      // true until sample() reaches the target
}
// coords.ts — scene units = metres; board centred at origin, lying in the XZ plane, +Y up
export function kicadToScene(xMm: number, yMm: number, outline: BoardLayout['outline']): { x: number; z: number }
// quality.ts
export type Tier = 'high' | 'low' | 'off'
export interface TierInput { webgl: boolean; renderer: string; cores: number; dpr: number; mobile: boolean }
export function pickTier(i: TierInput): Tier
export class QualityGovernor {
  constructor(start: Tier)
  readonly tier: Tier
  frame(dtMs: number): Tier          // downgrade high→low after 3 s averaging < 30 fps; never upgrades
  contextLost(): Tier                // first call: unchanged (attempt restore); second call: 'off'
  contextRestoreFailed(): Tier       // 'off'
}
```

- [ ] **Step 1: Failing tests:**
  - tween:
    - `new Tween(0,100)`, then `to(1,0)`: `sample(50)` is strictly between 0
      and 1, and `sample(100) === 1`
    - retarget mid-flight: `to(1,0)`, then `to(0,50)`, then `sample(150) === 0`
      and `active === false` (Review Focus 2)
  - coords:
    - the outline centre `(154.45, 125)` maps to `{x:0,z:0}`
    - `(213.5,125)` maps to `x ≈ 0.05905`
    - y-down to z: `(154.45,155)` maps to `z ≈ 0.03`, i.e. +z is towards the
      viewer
  - quality:
    - `pickTier({webgl:false,…})` is `'off'`
    - a renderer string matching `/SwiftShader|llvmpipe|Software/i` gives
      `'low'`
    - `mobile:true` with `cores<=4` gives `'low'`
    - a desktop with cores 8 gives `'high'`
    - governor: feeding 200 frames of 40 ms from `'high'` gives `'low'`
    - governor: feeding them from `'low'` keeps `'low'` (no tier below `low`
      from fps alone)
    - `contextLost()` twice gives `'off'` (Review Focus 3)
- [ ] **Step 2:** Run `npm test -- tween coords quality`. Expected: FAIL.
- [ ] **Step 3:** Implement. Default ease is `easeOutCubic`, unless the reduced
  motion caller passes duration 0, in which case `sample` returns the target
  immediately.
- [ ] **Step 4:** Run. Expected: PASS.
- [ ] **Step 5: Commit**: `feat(frontend): tween, board coords and quality tiers`

### Task 5: Rail windowing (pure)

**Files:** Create `src/scene/rail.ts`, `src/scene/rail.test.ts`

**Interfaces:**

```ts
export interface RailSlot { id: string; slot: number }  // slot: -2..2, 0 = focus
export function railWindow(ids: string[], focus: number, radius?: number /* 2 */): RailSlot[]
export function clampFocus(ids: string[], prevFocusId: string | null, prevIndex: number): number // -1 when ids empty
```

- [ ] **Step 1: Failing tests:**
  - `railWindow([],0)` gives `[]`
  - for one id, the window is `[{id,slot:0}]`
  - for 10 ids with focus 0: slots `0,1,2` only (no negative slots past the
    start)
  - focus 5: 5 entries, slots −2..2
  - `clampFocus`:
    - if `prevFocusId` still exists, return its new index
    - if it was removed, keep `prevIndex` clamped to `ids.length-1` (the
      neighbour); for a list of 3 where the last was focused and removed, the
      result is 1 (Review Focus 1)
    - empty list gives −1
- [ ] **Step 2–4:** fail → implement → pass (`npm test -- rail`).
- [ ] **Step 5: Commit**: `feat(frontend): rail window and focus clamping`

### Task 6: Stage, board model, board instance, scene lab

**Files:**
- Create:
  - `src/scene/Stage.ts`, `src/scene/boardModel.ts`, `src/scene/oledTexture.ts`
  - `src/scene/BoardInstance.ts`
  - `src/views/SceneLab.vue`
- Modify: `src/router/index.ts`: add the route `/__lab` only when
  `import.meta.env.DEV`

**Interfaces:**
- Consumes: `BoardLayout`, `BoardVisual`, `Tier`, `Tween`, `kicadToScene`,
  `QualityGovernor`

```ts
export class Stage {
  constructor(canvas: HTMLCanvasElement, tier: Tier)
  readonly scene: THREE.Scene; readonly camera: THREE.PerspectiveCamera
  requestRender(): void                 // render-on-demand; animations call this each frame they are active
  addTicker(fn: (nowMs: number) => boolean): () => void  // return true while still animating; returns remover
  setTier(t: Tier): void
  onTierChange(cb: (t: Tier) => void): void
  dispose(): void                       // also used on route-independent teardown
}
export async function loadBoardTemplate(): Promise<BoardTemplate>  // fetch /models/wallbox.glb + layout json once (memoised)
export class BoardInstance {
  constructor(template: BoardTemplate, stage: Stage)
  readonly root: THREE.Group
  apply(v: BoardVisual, opts: { reducedMotion: boolean }): void
  setExplode(amount: number): void      // 0..1, tweened
  dispose(): void                       // geometries shared with template are NOT disposed; materials/textures cloned per instance ARE
}
export function drawOled(tex: OledTexture, v: BoardVisual['oled']): void  // 128×64 logical px canvas, scaled ×4, Bai Jamjuree, waits document.fonts.ready
```

**Model details:**
- **Procedural NodeMCU** at `U1`: 49 × 26 × 1.6 mm, blue-black PCB, with an
  ESP-12 can 24 × 16 × 3 mm and a blue LED (emissive `#3B82F6`) near the
  antenna end. The LED blinks at 4 Hz while `pending`.
- **Procedural OLED** at `J5`: 27 × 27 mm module, with a screen plane carrying
  the OLED `CanvasTexture`.
- **Bulbs:** two, hanging about 6 cm in front of the board, wired with tube
  curves from the `J2` terminal positions. Each bulb has a glass sphere, an
  emissive filament (Filament colour) and a `PointLight` (intensity 0 to 2.5).
  On the `low` tier the bulb uses an additive sprite instead of a `PointLight`.
- **Relays:** a click is a 90 ms translate-y of 0.4 mm and back on `K1`/`K2`
  when the bulb flips. It is skipped under reduced motion.
- **Offline:** lerp the material colours 70% towards Dead board `#5E6A6E`,
  switch the OLED off and dim the bulbs.
- **Stage scene:**
  - fog in the Soldermask colour
  - one low ambient light (0.15) and a faint rim light
  - ACES tone mapping
  - DPR capped at 2 on high, 1 on low
  - `UnrealBloomPass` on high only
  - `webglcontextlost`/`restored` handlers feed the `QualityGovernor`
  - `visibilitychange` pauses rendering

`SceneLab.vue` renders one board. It has buttons for ปิด/หลอดที่1/หลอดที่2,
online/offline, pending, tier high/low, explode 0/1, and reduced motion. The
buttons build fake `Device` objects and call `apply()`.

- [ ] **Step 1:** Implement `Stage`, `boardModel`, `oledTexture` and
  `BoardInstance` per the interfaces.
- [ ] **Step 2:** Run `npm run type-check`. Expected: no errors.
- [ ] **Step 3:** Start `npm run dev` and open `/__lab` with Playwright MCP. Take
  screenshots of:
  - (a) ปิด online
  - (b) หลอดที่1: one bulb lit
  - (c) หลอดที่2: both lit
  - (d) offline: grey, OLED dark
  - (e) explode 1
  - (f) tier low

  Expected for each: the board is recognisable, with the relays, terminals,
  NodeMCU and OLED in the right places as compared with `public/models/wallbox.png`.
  Look at each screenshot and fix whatever is wrong.
- [ ] **Step 4:** Check performance in the lab with the Playwright evaluate
  tool:
  - Count `requestAnimationFrame` renders for 2 s while idle. Expected: 0
    (render on demand).
  - Toggle 10 times quickly. Expected: the final screenshot matches the final
    state (Review Focus 2).
- [ ] **Step 5: Commit**: `feat(frontend): three.js stage with live board instance + scene lab`

### Task 7: View resolution and claim detection (pure) + Director

**Files:** Create `src/scene/view.ts`, `src/scene/view.test.ts`,
`src/scene/Director.ts`, `src/scene/PairingNode.ts`

**Interfaces:**

```ts
export type View =
  | { kind: 'loading' }
  | { kind: 'list'; focusId: string | null }
  | { kind: 'detail'; id: string }
  | { kind: 'notFound'; id: string }
  | { kind: 'pairing' }
export function resolveView(route: { name: string; id?: string; tab?: string }, loaded: boolean, hasDevice: (id: string) => boolean, focusId: string | null): View
export function detectClaims(prevMacs: string[], nextMacs: string[], devices: { id: string; mac: string | null }[]): { mac: string; deviceId: string }[]
export class Director {
  constructor(stage: Stage, template: BoardTemplate, opts: { reducedMotion: boolean })
  sync(devices: Device[], visuals: Record<string, BoardVisual>, unclaimed: PairingSession[]): void // create/dispose instances for the rail window
  go(view: View): void              // camera pose + explode; reduced motion → cut with 200 ms canvas opacity crossfade
  playAssembly(): Promise<void>     // load intro: parts start at explode 1.6 and settle to 0 over ~1.6 s; resolves immediately under reduced motion
  playClaimDrop(mac: string, deviceId: string): void  // PairingNode slides into the new board's U1 socket
  pick(clientX: number, clientY: number): string | null  // raycast → device id of a rail board
}
```

- [ ] **Step 1: Failing tests** `view.test.ts`:
  - `resolveView({name:'device-detail',id:'x'}, false, ()=>false, null)` gives
    `{kind:'loading'}` (Review Focus 5)
  - the same with `loaded=true`, unknown id: `{kind:'notFound',id:'x'}`
  - with a known id: `{kind:'detail',id:'x'}`
  - `{name:'devices',tab:'pairing'}` gives `{kind:'pairing'}`
  - `detectClaims(['aa'],[],[{id:'light-aa',mac:'aa'}])` gives
    `[{mac:'aa',deviceId:'light-aa'}]`
  - a MAC that disappears without a matching device (session expired) gives
    `[]`
- [ ] **Step 2–4:** fail → implement `view.ts` → pass (`npm test -- view`).
- [ ] **Step 5:** Implement `Director` and `PairingNode`:
  - rail: slot `n` at x = `n * 0.16`, scale `1 - 0.18*|n|`, colour dimmed to
    55% for `n ≠ 0`
  - detail: camera dollies to ~0.22 m above and in front at 35° and explodes
    to 1
  - pairing: rail boards fade out and `PairingNode`s line up
  - CSS2DRenderer leader labels `K1`, `K2`, `U1`, `J5` appear in detail only,
    in thin outlined silkscreen style

  Wire it into `SceneLab` (rail of 3 fakes, detail, pairing buttons).
- [ ] **Step 6:** Take Playwright screenshots in `/__lab` of the list, detail,
  pairing and claim-drop end frames. Do one run with emulated
  `prefers-reduced-motion: reduce` and confirm no intermediate frames (cut).
- [ ] **Step 7: Commit**: `feat(frontend): director — rail, detail dolly, pairing, assembly, claim drop`

### Task 8: BoardStage in the app shell

**Files:**
- Create: `src/components/BoardStage.vue`
- Modify: `src/App.vue`:
  - mount `<BoardStage>` fixed behind `.page__shell`
  - remove `SplashScreen`
  - the shell shows its DOM immediately
- Delete: `src/components/SplashScreen.vue`

**Interfaces:**
- Consumes:
  - `useDevicesStore()`: `deviceList`, `unclaimedList`, `isPending`,
    `hasDevice`
  - `toBoardVisual`, `resolveView`, `detectClaims`, `pickTier`
  - lazy `import('@/scene/Director')` and the rest of the scene
- Produces a provided ref `boardFocus` via
  `provide('boardFocus', { focusId: Ref<string|null>, setFocus(id) , step(delta: 1|-1) })`.
  Views use it in Tasks 9–11. Focus clamping uses `clampFocus`.

**Behaviour:**
- tier `'off'`: render `<img src="/models/wallbox.png" alt="">` centred, and
  never import three
- route and store changes call `director.sync` and `director.go`
- a canvas click calls `pick`: a focused board routes to detail, a side board
  sets focus
- the assembly plays after both the template and `refreshAll()` resolve
- `device_removed` of the focused device: re-clamp focus, and if it was in
  detail, `router.replace('/')`
- the component unmount disposes the stage

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `npm run type-check && npm run build`. Expected: pass. In
  `dist/assets`, the entry chunk must not contain `three`: grep for
  `WebGLRenderer` and expect it only in a non-entry chunk.
- [ ] **Step 3:** Start the dev stack (`docker compose up -d`, backend `npm run dev`,
  frontend `npm run dev`). With Playwright:
  - load `/` and confirm the DOM text is visible before the canvas has a board
    (take a screenshot right away)
  - the assembly plays
  - with the backend having ≥1 device (claim one via `POST /api/pairing/claim`
    or use an existing DB), the board shows
  - deleting the device via the API while it is focused gives no console errors
    and focus moves (Review Focus 1)
  - launch Chromium with `--disable-webgl` (or override
    `HTMLCanvasElement.prototype.getContext` to return null via init script):
    the static image shows and the controls work
- [ ] **Step 4: Commit**: `feat(frontend): persistent board stage replaces splash`

### Task 9: Device list view

**Files:**
- Rewrite: `src/views/DevicesView.vue`
- Create: `src/components/FocusPanel.vue`, `src/components/BrightnessSwitch.vue`
- Restyle: `src/components/AppNav.vue`
- Delete: `src/components/DeviceCard.vue`

**Interfaces:**
- `BrightnessSwitch.vue`:
  - props `{ deviceId: string }`
  - reads `store.getBrightness`, `store.isPending`, `states[id].isOnline`
  - calls `store.setBrightness(id, level)`
  - disabled when offline or in `auto` mode (show "โหมดอัตโนมัติ" with a link
    to detail)
  - `role="radiogroup"`; the on-state uses Filament text on Copper-edged
    segments
  - reused in Task 10
- `FocusPanel.vue`:
  - props `{ device: Device; index: number; total: number }`
  - emits `step(-1|1)` and `open()`
  - shows id, location, a `BrightnessSwitch`, an online/offline line and the
    `‹ index/total ›` buttons (hidden when total ≤ 1)

**Layout** (per the spec sketch):
- the header row has the app name "Wallbox", search, and online count
- `FocusPanel` sits bottom-left on desktop and as a bottom bar on mobile
  (≤ 640 px), with the canvas area kept clear above it
- keys `←`/`→` call `step`, and `Enter` on the panel calls `open`
- swiping on the canvas (pointer delta > 40 px) calls `step`
- search filters the list passed to the rail
- Devices/Pairing tabs: keep the existing tab logic and stale filtering, but
  restyle (no sliding-thumb glass)

**Empty states (copy):**
- 0 devices: "ยังไม่มีอุปกรณ์ — เสียบไฟบอร์ดตัวแรก แล้วกดยืนยันในแท็บ Pairing"
  (the dash here is ordinary Thai punctuation; if it reads as the
  `WORD — fragment` pattern, rewrite it as two sentences)
- no search match: "ไม่พบอุปกรณ์ที่ตรงกับ “{query}” ลองค้นด้วย device_id หรือชื่อห้อง"

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `npm run type-check`.
- [ ] **Step 3:** With Playwright at 1440×900 and 390×844, take screenshots of
  the list with 0, 1 and ≥3 devices. Then:
  - Tab through the page: focus is visible on every control
  - click หลอดที่1: the bulb lights only after the SSE `device_updated`
    arrives (check the network log ordering), and the NodeMCU LED blinks while
    pending
- [ ] **Step 4: Commit**: `feat(frontend): board rail device list`

### Task 10: Device detail view

**Files:**
- Rewrite: `src/views/DeviceDetailView.vue`
- Restyle (template and CSS only; keep `<script>` logic intact apart from
  swapping the brightness buttons for `BrightnessSwitch`):
  `src/components/DeviceControl.vue`, `src/components/DeviceHistory.vue`

**Layout and behaviour:**
- Desktop: the panel docks right at 24rem wide, full height minus the header,
  scrolling internally.
- Mobile: a bottom sheet with two snap points (peek at 40vh, which shows the
  `BrightnessSwitch` and mode; full at 88vh). It drags via pointer events, and
  `Escape` or a handle button toggles it.
- Panel order:
  1. id + location
  2. `BrightnessSwitch`
  3. mode (manual/auto)
  4. auto schedule
  5. off timer
  6. history (collapsed into a `<details>` labelled "ประวัติ")
  7. remove device: Danger colour, existing confirm flow
- The `← อุปกรณ์ทั้งหมด` link returns to the list.
- Not-found state: "ไม่พบอุปกรณ์ {id} อาจถูกลบไปแล้ว" with a link back.
- `BulbVisual.vue`: if `DeviceHistory` still uses it, recolour it to the
  tokens. Otherwise delete it.

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `npm run type-check`.
- [ ] **Step 3:** With Playwright, take desktop and mobile screenshots of:
  - the camera dolly end frame with exploded parts and leader labels visible
  - set auto mode, set and cancel a timer, load more history: all work
  - remove device: back on the list with no console errors
  - deep-link `/devices/<id>` on a cold load: loading, then detail
  - deep-link `/devices/nope`: not-found (Review Focus 5)
- [ ] **Step 4: Commit**: `feat(frontend): exploded-board device detail`

### Task 11: Pairing and claim

**Files:** Restyle `src/components/PairingCard.vue` (now a DOM list row under
the scene: MAC, fw, last seen, "ยืนยันอุปกรณ์" button) and
`src/components/ClaimDeviceModal.vue` (tokens; keep its logic)

**Behaviour:**
- The pairing tab sets the view to `pairing`, so the scene shows the
  `PairingNode`s.
- After a successful claim, `BoardStage`'s `detectClaims` watcher calls
  `director.playClaimDrop`. Then focus goes to the new device and the view goes
  to `list`.
- Stale sessions (more than 30 s) fade in the list and the node's LED stops.
  Sessions older than 5 min are hidden, which is existing logic.

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `npm run type-check`.
- [ ] **Step 3:** Simulate an ESP with
  `mosquitto_pub -h localhost -t pair/hello -m '{"mac":"AA:BB:CC:DD:EE:FF","model":"nodemcu","fw":"test"}'`
  (from the `mosquitto` container: `docker compose exec mosquitto mosquitto_pub …`).
  Then:
  - the node appears in the pairing view
  - claim via the modal
  - take a screenshot sequence: the drop animation ends with the new board in
    focus on the list
- [ ] **Step 4: Commit**: `feat(frontend): pairing nodes and claim drop`

### Task 12: Whole-app verification and docs

**Files:**
- Modify: root `CLAUDE.md`:
  - frontend stack line: add three.js
  - Layout: add `src/scene/` and `public/models/` with one line each, plus the
    `npm run board:export` and `npm test` commands
- Modify: `docs/flows.md` only if it describes the frontend's visuals (check
  first)

- [ ] **Step 1:** Run `npm --prefix application/frontend test && npm --prefix application/frontend run build`.
  Expected: all tests pass and the build succeeds. Record the size of the entry
  chunk and the three chunk, and confirm `wallbox.glb` ≤ 1.5 MB.
- [ ] **Step 2:** Run the spec's demo script (Success check 1–6) with Playwright
  against the dev stack:
  - Desktop 1440×900, mobile 390×844 at 4× CPU throttle (CDP
    `Emulation.setCPUThrottlingRate`), reduced motion, and WebGL disabled.
  - Measure fps during the detail dolly. Expected: ≥ 55 fps desktop and
    ≥ 30 fps under throttling; otherwise the governor shows `low`.
  - Measure time to first DOM text. Expected: < 2 s.
  - Save the screenshots to the scratchpad and review each one against the spec's anti-goals.
- [ ] **Step 3:** Grep `src/` for leftovers:
  - `backdrop-filter`
  - `Plus Jakarta`
  - `--accent`
  - `SplashScreen`
  - `DeviceCard`

  Expected: no matches.
- [ ] **Step 4: Commit**: `docs: frontend 3D scene in CLAUDE.md`
