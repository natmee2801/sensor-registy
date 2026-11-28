# wallbox-2ch-1L — 3D-printed enclosure (design)

Date: 2026-11-28 · Board: `hardware/wallbox-2ch-1L` (118 × 63 mm, single-sided, parts on top)

## Intent

A printed enclosure for the single-sided wallbox board that a household member can **stand on a shelf or hang on a wall**, that shows the **OLED and the NodeMCU's on-board LED** from outside, and that lets the owner **update firmware easily**. The board switches 220 V, so the box is first a safety enclosure: no live part reachable without a tool.

The enclosure is designed **as code** (build123d, Python) driven by the KiCad PCB file, so an AI agent can regenerate, check and render it entirely from the CLI, and a board change propagates without hand-editing CAD.

## Goals

- Board mounts securely (both sides, not just the two M3 holes on the left).
- J1 (mains in, 2EDG 2P, left edge), J2 (lamps, 2EDG 3P, top edge) and J6 (DC jack, left edge) mate **from outside** with the lid closed.
- NodeMCU micro-USB reachable **from outside** through a recessed port in the bottom wall → flash firmware without opening the lid (procedure per board README: unplug the 2EDG mains plug first).
- OLED readable through the lid; NodeMCU LED visible through the lid.
- Wall mount (keyhole slots, lift-off) and desk use (separate clip-on tilt stand), same box.
- VC-02 voice module housed inside with a mic hole, wired by the existing XH cable.
- Fully reproducible: one command regenerates STEP + STL, runs automated checks, renders preview PNGs.

## Non-goals

- Certified product enclosure / formal IEC testing (we apply its intent: tool-only access, finger-safe openings, flame-retardant material).
- Enclosure for the 2-layer `wallbox-2ch` board (different outline/placement; the script may be adapted later).
- OTA firmware (would remove the USB need entirely — separate firmware task).
- Waterproofing (indoor use).

## Anti-goals (fails even if it "works")

- Lid that opens without a tool (snap-fit only) — exposes 220 V.
- Any opening through which a finger/wire can reach mains copper: J1/J2 pin area, relay contacts, bottom-side solder joints of the AC section.
- USB port reachable while the relay side is touchable through the same opening.
- Board flexing when the USB cable is inserted (right side currently unsupported).
- Hand-maintained CAD that drifts from the KiCad board.

## Constraints (from the board, verified in `wallbox-2ch-1L.kicad_pcb`)

KiCad coordinates (mm, y down); outline (95.5, 94.5)–(213.5, 157.5).

| Item | Position | Notes |
|---|---|---|
| H1, H2 (M3, Ø3.2) | (102, 153.5), (104, 104) | **both on the left**; right half has no holes |
| J1 2EDG 2P | (106.5, 116.92) rot −90 | plug enters from **left edge** |
| J6 barrel 5.5×2.1 | (110, 141) | plug enters from **left edge** |
| J2 2EDG 3P | (130.83, 106.3) rot 180 | plug enters from **top edge** |
| K1/K2 relays | (139.3, 132), (121.2, 132) | tallest parts ~15.5 mm; 1 mm isolation **slots** under them (Edge.Cuts) |
| U1 NodeMCU v2 Amica 26×48 | origin (157.82, 107) | on 1×15 sockets, module body ~8.5 mm above PCB; **USB end toward bottom edge**, ~9 mm in from it; antenna toward top |
| J5 OLED 0.96" socket | (194.69, 122) | module on female header, display facing up |
| J4 XH 4P vertical | (174, 151.5) — **to be moved right**, see Decisions §1 | cable to VC-02 |
| W1–W3 wire jumpers | top side | low profile |

- Single-sided board: **all solder joints on the bottom**, including 220 V ones → floor must stay clear of the bottom side with margin; no metal (inserts, screws) under the AC section.
- Mains is the **left half** (J1, J2, relay contacts); low voltage the right half (NodeMCU, OLED, XH). Relay slots mark the boundary.
- KiCad 3D models exist for relays, connectors, C, D, Q, R. **No model for U1 (NodeMCU) and J5 (OLED)** → modelled as boxes from known dimensions in the script.

## Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| **A** | One box + **screwed lid** (M3 into heat-set inserts) + **side USB port** + OLED window + LED light pipe; keyholes on back, separate tilt stand | Simplest print, tool-only access, firmware without opening; swapping the NodeMCU needs 4 screws | **Chosen** by the user |
| B | Two compartments: mains sealed by screws, low-voltage hatch tool-free | Module swap without touching mains, but 3 parts, harder to make the internal barrier finger-safe | Rejected — firmware need is already met by the USB port |
| C | Whole lid snap-fit, tool-free | Anyone can expose 220 V | Rejected (anti-goal) |

Tooling: **build123d** (Python, OCCT) chosen over OpenSCAD for exact fillets, STEP import of the KiCad board for clearance checks, and assemblies. Onshape/Zoo not needed (no GUI requirement).

## Design

### Parts
1. **Base** (tray): floor, walls, board supports, connector openings, USB recess, VC-02 pocket, keyhole slots, heat-set insert bosses at the 4 corners.
2. **Lid**: OLED window (recess for a 1 mm clear PC/acrylic pane, glued) + light pipe hole for the NodeMCU LED, mic hole for VC-02, counterbored M3 holes.
3. **Desk stand**: separate wedge that hooks into the keyholes, ~15° tilt so the OLED faces the viewer.

### Board mounting
- H1/H2: M3 standoffs (plastic boss + M3 screw into a heat-set insert, or self-tapping — builder's call). Standoff height ≥ 6 mm so bottom solder joints clear the floor by ≥ 4 mm.
- Right side: support ribs/pegs under the board edge in the **low-voltage half only**, placed on bare substrate (no pads within 1.5 mm) — positions computed from the PCB pad list. Lid has a hold-down rib pressing the board's right edge so USB insertion can't lift/flex it.
- A floor **barrier wall** under the relay slot line rising to 1 mm below the board, separating the mains bottom-side solder area from the low-voltage side.

### Openings (all generated from footprint positions + 3D model bounding boxes)
- J1, J6 (left wall), J2 (top wall): cutouts sized to the header body + 0.5 mm clearance so the plug mates while the header's pin area stays behind the wall. Small external hood around J1/J2 with a cable-tie anchor for strain relief.
- USB (bottom wall): recessed pocket so a standard micro-USB plug reaches the NodeMCU port ~9 mm inboard; opening limited to the plug outline so nothing else is reachable.
- Openings verified finger-safe (see checks).
- Ventilation: narrow slots (≤ 2 mm) on the **low-voltage** side walls only; relay coils dissipate < 1 W total.

### Visibility
- OLED: window over the display area in the lid, clear pane in a recess.
- NodeMCU LED: Ø3 mm hole above the ESP-12 LED with a printed clear light pipe (or 3 mm acrylic rod) down to the module; exact LED position is a parameter to confirm on the real module.

### VC-02
- Pocket/clip on the floor or lid inner side in the low-voltage half near J4, mic aligned with a mic hole. **VC-02-Kit dimensions are parameters to confirm** against the real module.

### Wall / desk
- Two keyhole slots on the back for M4 pan-head screws (lift-off removal). Keyhole bosses must not breach the floor under the mains half.
- Desk stand clips into the same keyholes.

### Material & print
- **Final use: flame-retardant filament (PC-FR or ABS-FR, UL94 V-0).** PLA/PETG only for fit-test prototypes — label this in README.
- Wall 2.5 mm, floor 2.5 mm, fillets on outer edges. Base prints open-side-up, lid face-down, both without support (overhangs ≤ 45°, bridges ≤ 20 mm) — checked by slicing.

### Source & outputs
- `hardware/wallbox-2ch-1L/enclosure/` — `enclosure.py` (parameters + geometry), `board.py` (parse `.kicad_pcb`: outline, slots, footprints, pads), `checks.py`, `render.py`, README.
- Board STEP via `kicad-cli pcb export step` (into `enclosure/build/`, regenerated).
- Outputs committed in `enclosure/out/`: `base.stl`, `lid.stl`, `stand.stl`, `enclosure.step` (assembly), preview PNGs.

### Automated checks (one command, non-zero exit on failure)
1. **Fit:** board outline + 0.3 mm clearance fits inside the walls.
2. **Collision:** intersection volume between board STEP (incl. U1/J5 boxes) and base+lid = 0; minimum gap ≥ 1 mm except at designed contact points (standoffs, hold-down rib).
3. **Connector alignment:** each mating face of J1/J2/J6/USB lies within its wall opening.
4. **Mains clearance:** no enclosure metal (insert, screw, keyhole screw head) within 6 mm of any mains pad; floor ≥ 4 mm below bottom-side joints.
5. **Finger-safe openings:** no opening admits a 12 mm test probe deeper than its intended plug depth; vents ≤ 2 mm wide.
6. **Printability:** slice base, lid, stand with PrusaSlicer/OrcaSlicer CLI (whichever installs on Windows); report support volume, time, filament. Support needed → warning.
7. **Render:** iso, front, exploded PNGs for visual review.

## Decisions after review

1. **Board change: move J4 (user agreed).** The micro-USB plug (≈11 mm overmold, centred x≈169.3, ~8–15 mm above the PCB) collides with J4 (XH 4P vertical at (174, 151.5), body x≈171.5–184) and its cable. Move J4 right in `hardware/wallbox-2ch-1L/scripts/design.py` (regenerate PCB, rerun `scripts/run_checks.sh`: DRC 0, parity pass) so a ≥ 14 mm-wide plug corridor in front of the USB port is clear up to 20 mm above the PCB. Regenerate fab outputs. This is the first task; the enclosure reads the updated PCB.
2. **Speaker: not used now (my call — user did not specify; README mentions only a mic).** Mic hole only. Lid reserves a low-voltage-side zone for an optional speaker grille behind a parameter `SPEAKER=False`; grille, when enabled, must pass the same finger-safe check.
3. **Printer/material: tune for PETG fit-test first (user agreed).** All fit-sensitive dimensions (board clearance, insert bores, hole compensation, shrink scale) are parameters in one `material` profile (`petg` default, `pc_fr`/`abs_fr` profiles with larger clearance and shrink compensation, values to calibrate). README states final use requires V-0 material. Slicer check uses a generic 220×220 mm bed profile.
4. **Orientation (my call).** Wall: J2 (top edge) up, USB/bottom edge down, keyholes lift off upward. Desk: stand tilts the box ~15° back from vertical and lifts the bottom wall ≥ 30 mm above the surface so the USB plug and XH cable clear the desk; flashing works without removing the box from the stand.
5. **Unplugged-socket safety (my call).** J1/J2 wall openings are flush with the header shroud face so the header pins stay recessed behind the shroud; check 5 tests that a 12 mm probe cannot reach any pin with the plug removed. README rule: **always unplug J1 (mains in) first** — with J1 out nothing on the board is live; J2 pins are live only while J1 is plugged and a relay is on.

## Left to the builder

- Exact insert part (M3 × 4/5.7 heat-set) and hole sizes per common Thai-market inserts.
- Fillet radii, rib thicknesses, vent pattern, hood shape.
- PNG render method (matplotlib/trimesh offscreen is fine).
- Which slicer CLI to install.
