# 3D showcase redesign — "The Board Is the Interface"

Date: 2026-11-26 · Branch: `feat/3d-redesign`, based on `feat/kicad-wallbox-board`
(not `master`: that branch carries the latest frontend work, including
`isPending` and the หลอดที่1/2 labels, plus the board). The PR targets
`feat/kicad-wallbox-board` as a stacked PR. Do not touch `master`.
Scope: `application/frontend` only.

## Intent

Redesign the whole frontend for **showing off**. The goal is to see how far the
web UI can be pushed, so daily-use efficiency comes second. The page should make
a viewer stop: the actual wallbox PCB the user designed in KiCad floats in the
dark, its relays click and its two bulbs glow in real time as the device
changes state over MQTT → backend → SSE.

That one image covers the whole project: hardware (KiCad board), firmware
(NodeMCU on the board), messaging (state arriving live), and the web. No other
IoT dashboard can show this board, which is what makes the design distinctive.

## Goals

1. The real board is the hero. Export `hardware/wallbox-2ch` from KiCad 10 as
   GLB, optimise it, and render it with three.js as the centre of every screen.
2. The scene shows the live state:
   - each `out1`/`out2` bulb glows when its output `isOn`
   - relays `K1`/`K2` give a small mechanical "click" when their output flips
   - the OLED on the board shows the device's real id, location and output states
   - when `isOnline=false` the board goes dark: OLED off, bulbs dark, colours
     desaturated
   - while a command is pending (`store.isPending`), the NodeMCU's blue LED blinks
3. One orchestrated moment on load: the board **assembles itself**. Components
   start in exploded positions and settle onto the PCB. This replaces
   `SplashScreen.vue` and runs while `refreshAll()` loads.
4. The camera tells you where you are:
   - device list: boards on a rail
   - device detail: dolly in to one board and open an exploded view
   - pairing: show a bare NodeMCU waiting
5. Every current function keeps working, using the existing store and API:
   - list and search devices
   - set brightness (ปิด / หลอดที่1 / หลอดที่2)
   - manual/auto mode, auto times, off timer, remove device
   - history with paging
   - pairing list and claim
6. Performance targets:
   - 60 fps on a desktop with a discrete or recent integrated GPU
   - ≥ 30 fps on a mid-range phone
   - first meaningful paint (DOM chrome visible) under 2 s on LAN

## Non-goals

- Changes to the backend, firmware, MQTT, the store contract, `api.ts` or the
  types. The redesign is views and components only.
- Approach C (a room diorama with the board on a wall). It is a possible later
  phase; nothing in this design should block it.
- Sound. A relay-click sound would be a stretch goal: off by default, behind a
  toggle, and only if time allows.
- Light theme.

## Anti-goals (failure even if it "works")

- **The 3D hides the controls.** A brightness change must always be one tap
  away on every screen, including mobile. Controls are DOM, never canvas-only.
- **The scene lies.** The 3D state is driven only by store state, which comes
  from SSE. There is no optimistic animation ahead of the backend; this is the
  project's existing convention. The pending LED blink is the only feedback
  before SSE arrives.
- **Generic-template look.** That means glass cards over a gradient wash, or
  near-black with one neon accent. The current UI is close to the second, and
  the new one must not be.
- **A jank-fest.** Frame drops while toggling, or a phone that overheats in
  under a minute.
- **The page breaks without WebGL.** Without WebGL, the DOM UI must still be
  fully usable.

## Constraints

- Vue 3 **beta** (vapor-era), Pinia, Vite 8, Tailwind 4, TS. Thai is the primary
  UI language, so fonts must have good Thai coverage.
- Board model lives on the unmerged branch `feat/kicad-wallbox-board`. The GLB is
  exported **once**, from that branch's `hardware/wallbox-2ch/wallbox-2ch.kicad_pcb`,
  and committed as a built asset under `application/frontend/public/models/`.
  The exact `kicad-cli` command is recorded in a README next to it, so it can
  be regenerated.
- Verified facts about the export (KiCad 10.0.7, `kicad-cli pcb export glb --subst-models
  --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask`):
  - 4.3 MB raw, ~103k triangles, 40 nodes, 15 materials, ~3 s to export
  - nodes are named by reference designator (`K1`, `K2`, `J1`, `J2`, `J4`, `J6`,
    `Q1`, `Q2`, `D1`, `D2`, `C1`, `R1`–`R5`). Mounting holes have no model.
  - no 3D model for the NodeMCU (`wallbox:NodeMCU_v2_Amica`) or the OLED
    (`wallbox:OLED_SSD1306_0.96_I2C_Socket`). Both are built procedurally in
    three.js at their footprint positions, which must be read from the
    `.kicad_pcb`.
  - board outline 118.1 × 60 mm, green soldermask
- Brightness semantics are as the store defines them (`getBrightness`,
  `setBrightness`):
  - `off`: both outputs off
  - `low`: out1 only
  - `high`: **both** out1 and out2 on
  Button labels come from `BRIGHTNESS_LABELS` unchanged (ปิด / หลอดที่1 /
  หลอดที่2). The scene reads `state.outputs.out1/out2.isOn` directly, so `high`
  lights both bulbs. That makes the "second stage" meaning of หลอดที่2 visible
  in the scene.
- Pending signal: `store.isPending(id)` exists on this base. It is true while
  this tab's multi-step brightness command is in flight (`track()`), and it
  drives the NodeMCU LED blink. It does not cover commands from cron or from
  other browsers, which is acceptable: the board then simply changes on SSE.
- The `top.png` fallback image is gitignored (`build/`). Render it with
  `kicad-cli pcb render` (or an equivalent) when exporting the GLB, and commit it
  under `public/models/`.

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Night-time house diorama: each device is a room whose light turns on | Instantly readable and pretty, but needs custom modelling and is a common idea |
| **B** | **Real hardware as the hero: the KiCad board plus two bulbs, exploded view on detail** | **Unique to this project and tells the whole story. Risk: model weight and the missing NodeMCU/OLED models (both verified to be manageable)** |
| C | A + B: room with the board on its wall, zoom from room to board | Most impressive, but roughly double the work |
| — | 2.5D shader/CSS effects over the current UI | Rejected: not real 3D, and doesn't push the limits |

**Picked: B**, extendable to C later. The user accepted the recommendation.

## Design system (visual plan)

Concept: **the bench at night**. A hand-built board on a dark workbench, lit
mainly by its own two bulbs. Colours come from the materials actually on the
board, not from a generic UI palette.

### Colour

| Name | Hex | Role |
|---|---|---|
| Soldermask | `#0F2A20` | Base background (deep PCB green, not near-black); the scene fog colour matches it |
| Fibreglass | `#C9C2A0` | Secondary surfaces: FR4 edge colour, used for panel fills at low alpha |
| Copper | `#B8733A` | Interactive accent: focus rings, active controls, selected states. Taken from the board's copper material |
| Filament | `#FFC56E` | "On" only: bulb light, on-state text. Never used for chrome |
| Silkscreen | `#EEEBE0` | Primary text |
| Dead board | `#5E6A6E` | Offline state: desaturated slate |

Danger (remove device) uses a desaturated solder-flux red `#C2554A`, only on the
destructive confirm. Contrast must be checked: Silkscreen on Soldermask
≫ 7:1, and Copper on Soldermask must reach ≥ 3:1 for UI components (tune its
lightness if it falls short).

### Type

- **Bai Jamjuree** (Cadson Demak, Thai + Latin, Google Fonts) for everything. It
  is a technical, engineered Thai face that suits a hardware bench, and one
  family keeps the page quiet next to the busy 3D.
- Weights: 700 for display, 500 for UI labels, 400 for body.
- Scale: 1.25 ratio from 15 px body. Display sizes clamp up on large screens.
- Active type treatment: reference designators are set like silkscreen, in the
  same face, as thin outlined uppercase **only where they are real designators**
  (`K1`, `K2`, `out1`). They label the relays and outputs in both the DOM panel
  and the scene, which ties the UI to the board. Elsewhere, no all-caps labels,
  no eyebrows, no middle-dot meta strings.

### Layout

The canvas is fixed full-viewport behind a DOM overlay. The overlay is
left-aligned and takes as little space as it can.

```
Device list (desktop)                          Device detail (desktop)
┌───────────────────────────────────────┐      ┌───────────────────────────────────────┐
│ Wallbox        [search]   2/3 online  │      │ ← all devices                         │
│                                       │      │                 ┌───────────────────┐ │
│    ·board·    [ BOARD IN FOCUS ]  ·b· │      │  exploded board │ light-a1b2c3      │ │
│              💡 out1     💡 out2       │      │  K1 ⇡  K2 ⇡     │ ห้องนอน            │ │
│                                       │      │   NodeMCU ⇡     │ [ปิด][หลอด1][หลอด2]│ │
│ light-a1b2c3 · ห้องนอน                 │      │  💡       💡     │ mode / timer      │ │
│ [ ปิด ][ หลอดที่1 ][ หลอดที่2 ]   ‹ 2/3 ›  │      │                 │ history ▾         │ │
└───────────────────────────────────────┘      └─────────────────┴───────────────────┘ │
Mobile: canvas top ~55vh, controls in a bottom sheet (detail) or bar (list).
```

- **List:** one board in focus at centre, neighbours dimmed and smaller along
  the rail. Swipe, arrow keys or the ‹ › buttons move along the rail. Clicking
  the board in focus opens detail. Search filters the rail.
- **Detail:** the camera dollies in. Components lift on separate layers
  (exploded view), and the relays and NodeMCU carry silkscreen-style leader
  labels. The control panel docks on the right (desktop) or sits in a bottom
  sheet (mobile). History is a DOM list inside the panel.
- **Pairing:** a tab or route that shows each unclaimed ESP as a bare NodeMCU
  with its blue LED pulsing. Claiming opens the existing location form. When
  the `pair_claimed` + `device_updated` SSE events arrive, the NodeMCU drops into
  a board's socket, then the camera returns to the list with the new board in
  focus.

### Principles

1. The board's own light does the lighting: bulbs are real point lights with
   bloom, and the ambient light stays low. Spend boldness here only.
2. The DOM chrome stays quiet: no glass blur, no gradient washes, no per-card
   hover effects. Panels are flat Soldermask-tinted surfaces with a hairline
   Fibreglass edge.
3. Motion answers state. Outside the load assembly, nothing moves unless the
   user acted or the device state changed. The camera idles almost still; at
   most a very slow drift, which is disabled under reduced motion.

## Technical shape

- **three.js directly**, wrapped in a small Vue layer (a `useScene` composable
  plus one `<BoardStage>` component that owns the canvas). TresJS was rejected
  because its custom renderer on a Vue 3 beta is an unnecessary compatibility
  risk, and the scene is imperative anyway (camera choreography, per-node
  animation).
- **Asset pipeline:** `kicad-cli pcb export glb` → `@gltf-transform/cli`
  (dedup, weld, simplify where invisible, meshopt compression). Target ≤ 1.5 MB.
  Decode with `MeshoptDecoder`.
- **One scene for the whole app:**
  - The canvas persists across route changes, and routes drive camera targets.
    Board instances are clones of one loaded GLB, one per device.
  - The NodeMCU and OLED are procedural meshes.
  - The OLED is a `CanvasTexture` redrawn on state change (Thai-capable font on
    canvas).
  - Bulbs: glass mesh + filament emissive + `PointLight`. Intensity tweens on
    `isOn` change.
- **Post-processing:** `EffectComposer` + `UnrealBloomPass` on the high tier
  only.
- **Quality tiers:** chosen at startup from the device's GPU renderer string,
  `hardwareConcurrency`, `devicePixelRatio` and a short frame-time probe, then
  adjusted downward if fps stays under 30.
  - High: bloom, shadows, DPR ≤ 2.
  - Low: no bloom or shadows (glow sprites instead), DPR 1.
  - Off: no WebGL. Show a static image (a `kicad-cli` render of the board,
    in `public/models`) and the full DOM UI.
- **Reduced motion:** no assembly animation and no camera flights; cuts with a
  short crossfade instead. Relay "click" is reduced to a state change with no
  shake.
- **Rendering on demand:** render only when something is animating or the
  camera moves, so idle frames cost nothing (battery). Pause when the tab is
  hidden.
- **Code splitting:**
  - three and the scene code go in a lazy chunk, so the DOM chrome renders
    first.
  - The model loads in parallel with `refreshAll()`.
- **Fonts:** Bai Jamjuree self-hosted or from Google Fonts with `display=swap`;
  the canvas OLED waits for `document.fonts.ready`.

## Scale cases

- 0 devices: the rail shows one empty board outline (no NodeMCU) with the
  prompt to plug in a device and claim it in Pairing.
- 1 device: no rail controls.
- Many devices: the rail draws at most 5 boards in the scene (focus ± 2). The
  rest are reachable by the rail controls or search. The count shows "n / total".

## What's left to the builder

- Exact camera paths, easing and timings, within the tokens' motion family.
- Exact placement of the bulbs and the wire geometry from `J*` terminals.
- The exploded-view offsets per component.
- Thresholds for quality tiers.
- Copy for empty and error states, following the writing principles: plain
  Thai, direction rather than mood. Thai error messages from the backend are
  shown as is.
- Whether pairing is a tab or its own route.

## Success check (demo script)

1. Cold load: the DOM shows within 2 s and the board assembles.
2. Set หลอดที่1 from the list: relay K1 clicks and the bulb glows within one
   frame of the SSE event.
3. Unplug the ESP: within the backend's offline detection time the board goes
   dark.
4. Open detail: the camera dollies in, the view explodes, and the control panel
   is usable.
5. Claim a new ESP: the NodeMCU drops into its board.
6. Repeat all of the above on a phone and with reduced motion on, plus a smoke
   test with WebGL disabled.
7. `npm --prefix application/frontend run type-check` and `build` pass.
