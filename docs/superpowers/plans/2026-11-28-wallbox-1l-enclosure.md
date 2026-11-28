# wallbox-2ch-1L Enclosure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A code-generated 3D-printable enclosure (base, lid, desk stand) for `hardware/wallbox-2ch-1L`, driven by the KiCad PCB file, with one command that builds STEP/STL, runs automated safety/fit checks, slices and renders previews.

**Architecture:** `board.py` parses `wallbox-2ch-1L.kicad_pcb` into a `Board` in the enclosure frame. `params.py` holds every dimension and the material profile. `base.py`, `lid.py`, `stand.py` build build123d solids from `Board` + params. `checks.py` verifies the assembly (incl. the KiCad STEP export). `build.py` is the single CLI entry point. A board change (J4 moved) comes first so the USB plug has a clear path.

**Tech Stack:** Python 3.12, build123d (OCCT), pytest, trimesh + matplotlib (PNG renders), PrusaSlicer CLI, KiCad 10 (`kicad-cli`, bundled `python.exe` for board scripts).

**Spec:** `docs/superpowers/specs/2026-11-28-wallbox-1l-enclosure-design.md`

## Global Constraints

- Enclosure frame (all enclosure code): `x = kicad_x − outline_min_x`, `y = outline_max_y − kicad_y` (+y toward the J2/top edge), `z = 0` at PCB **bottom** face, PCB top at `z = 1.6`. Derived from the Edge.Cuts bbox, never hard-coded. Current outline: KiCad (95.5, 94.5)–(213.5, 157.5) → board 118 × 63.
- Board scripts use KiCad-local coords (`PLACE` in `scripts/gen_pcb.py`, origin offset `OX=OY=100`).
- Mains pads = pads on nets of J1, J2 and relay contact pins (COM/NO/NC); everything else is low voltage.
- No enclosure metal (insert, screw, keyhole screw head) within **6 mm** of any mains pad (3D distance); floor top ≥ **4 mm** below PCB bottom.
- Openings: no wall/lid opening whose smallest dimension is ≥ 12 mm unless it is an intended plug opening sized to the plug; vents ≤ **2 mm** wide, low-voltage side only.
- J1/J2 openings flush (±0.5 mm) with the header's mating face.
- Material profile default `petg`; README must state final use requires UL94 V-0 (PC-FR / ABS-FR).
- Prints without support: overhangs ≤ 45°, bridges ≤ 20 mm. Bed 220 × 220 mm.
- Speaker grille behind `SPEAKER = False`.
- Code/commits in English; user-facing README in Thai (matches existing hardware READMEs).
- Enclosure venv at `hardware/wallbox-2ch-1L/enclosure/.venv` (gitignored); generated `build/` gitignored; `out/` committed.

## Review Focus

1. **Real module differs from the model** (NodeMCU LED position, VC-02-Kit size, OLED glass position) → all such values live in `params.py` under a `# MEASURE` comment and README tells the user to measure before printing; test that each is used (changing it moves the feature).
2. **USB plug blocked** by J4 or its cable → Task 1 corridor check in `check_pcb.py`; Task 7 check that the USB tunnel axis is clear of every board part box.
3. **Board change not propagated** (someone moves a part in `design.py`) → enclosure reads the PCB every build; Task 2 test fails loudly if a required ref (J1, J2, J4, J5, J6, U1, H1, H2) is missing.
4. **Lid screws or keyhole screws near mains** → Task 7 mains-clearance check covers inserts, lid screws, keyhole screw heads (modelled as solids).
5. **Unplugged J2 header finger-reachable** → Task 7 flush-opening check for J1/J2.

---

### Task 1: Move J4 so the micro-USB plug has a clear path

**Files:**
- Modify: `hardware/wallbox-2ch-1L/scripts/gen_pcb.py` (`PLACE["J4"]`, VC_RX/VC_TX/GND routes at ~lines 219–221, label at ~291)
- Modify: `hardware/wallbox-2ch-1L/scripts/check_pcb.py` (new corridor assertion)
- Regenerate: `wallbox-2ch-1L.kicad_pcb`, `fab/*` (per board README "วิธีสร้างไฟล์ใหม่")

**Interfaces:**
- Produces: J4 at a new position; corridor guaranteed for Task 4's USB tunnel.

- [ ] **Step 1: Add corridor check** to `check_pcb.py`: rectangle in KiCad-local coords `x ∈ [usb_x − 7, usb_x + 7]`, `y ∈ [usb_y, board_bottom_edge]` where `usb_x = U1.x + 11.43`, `usb_y = U1.y + 41.78` (USB end of the NodeMCU footprint, see `gen_lib.py` y1). Fail if any footprint's `F.CrtYd` other than U1 intersects it. Print `USB corridor OK`.
- [ ] **Step 2: Run** `bash scripts/run_checks.sh` in `hardware/wallbox-2ch-1L` → Expected: FAIL naming J4.
- [ ] **Step 3: Move J4 right**, under the OLED module but below its courtyard (OLED courtyard bottom ≈ local y 48.3; module x ≈ 84.9–112.2). Re-route VC_RX/VC_TX/GND on B.Cu so lanes don't cross (current lanes at x 82.3/83.5 turn left; after the move the pin order relative to the lanes flips — re-order lane x positions or turn points). Keep the "VC-02" label and pin labels above the new pins.
- [ ] **Step 4: Regenerate and verify:** `gen_pcb.py` then `bash scripts/run_checks.sh` → Expected: `DRC OK (no errors)`, parity OK, `USB corridor OK`. Re-export fab outputs (gerber zip, PDFs) as the README describes.
- [ ] **Step 5: Update** board README J4 row (position text) and commit: `feat(hardware): move J4 to clear the NodeMCU USB plug path (1L)`.

### Task 2: Enclosure scaffold + board model

**Files:**
- Create: `hardware/wallbox-2ch-1L/enclosure/{requirements.txt,.gitignore,board.py,params.py,conftest.py}`
- Test: `hardware/wallbox-2ch-1L/enclosure/tests/test_board.py`

**Interfaces:**
- Produces:
  - `@dataclass Pad(ref: str, num: str, net: str, x: float, y: float, w: float, h: float, mains: bool)`
  - `@dataclass Footprint(ref: str, x: float, y: float, rot: float, crtyd: tuple[float,float,float,float], height: float)` — crtyd = (xmin, ymin, xmax, ymax) in enclosure frame; `height` above PCB top from `params.PART_HEIGHT`
  - `@dataclass Board(w: float, h: float, thickness: float, parts: dict[str, Footprint], pads: list[Pad], holes: list[tuple[float,float]], slots: list[tuple[float,float,float,float]])`
  - `load_board(pcb_path: Path) -> Board`
  - `params.py`: `PART_HEIGHT: dict[str,float]` (K1/K2 15.5, U1 13.5 incl. 8.5 socket, J5 11.6, J1/J2/J6 from STEP bbox, others measured from STEP), `MATERIALS: dict[str, Material]` with `Material(clearance, hole_comp, insert_bore, shrink)`, `MATERIAL = "petg"`, wall/floor/standoff/lid dimensions, `SPEAKER = False`, `# MEASURE` values: `LED_OFFSET` (from U1 origin), `VC02_SIZE`, `VC02_MIC`, `OLED_ACTIVE` (display window rect relative to J5 origin).

- [ ] **Step 1: Setup** `python -m venv .venv && .venv/Scripts/pip install -r requirements.txt` (build123d, pytest, trimesh, matplotlib, numpy). `.gitignore`: `.venv/ build/ __pycache__/`.
- [ ] **Step 2: Write failing tests** in `test_board.py`:
  - `test_outline`: `b.w == 118.0` and `b.h == 63.0` (±0.01)
  - `test_holes`: holes ≈ {(6.5, 4.0), (8.5, 53.5)} (H1 KiCad (102,153.5), H2 (104,104))
  - `test_required_refs`: `{"J1","J2","J4","J5","J6","U1","K1","K2","H1","H2"} <= b.parts.keys()`; missing ref → `load_board` raises `ValueError` naming it (test with a temp PCB copy that has J5 removed)
  - `test_mains_pads`: every J1/J2 pad has `mains=True`; every U1/J5 pad `mains=False`
  - `test_slots`: `len(b.slots) >= 2` and all slots lie between x 18 and 52
- [ ] **Step 3: Run** `.venv/Scripts/pytest tests/test_board.py -v` → FAIL (no module).
- [ ] **Step 4: Implement `board.py`** reusing `../scripts/sexp.py` (`parse`, `s`) via `sys.path`. Mains nets = nets of J1/J2 pads ∪ nets of relay contact pads (pads of K1/K2 not on +5V or a RLY coil net). Slots = closed Edge.Cuts rectangles inside the outline.
- [ ] **Step 5: Run tests** → PASS. **Commit** `feat(enclosure): parse 1L board into enclosure frame`.

### Task 3: Base shell, board supports, inserts, keyholes

**Files:**
- Create: `hardware/wallbox-2ch-1L/enclosure/base.py`
- Test: `tests/test_base.py`

**Interfaces:**
- Consumes: `Board`, `params`.
- Produces: `make_base(b: Board, p=params) -> Part` (build123d `Part`), `box_outline(b) -> tuple[xmin,ymin,xmax,ymax]` (inner cavity), `corner_bosses(b) -> list[tuple[x,y]]`, `keyholes(b) -> list[tuple[x,y]]`, `fasteners(b) -> list[Solid]` (insert + screw solids for checks).

Geometry decisions (my calls, from spec):
- Cavity = board bbox + `material.clearance` on all sides, plus a right-hand **VC-02 bay** of width `VC02_SIZE.x + 6` (low-voltage side, beyond J5).
- Floor top `z = −STANDOFF_H` with `STANDOFF_H = 7`; floor 2.5; walls 2.5 up to `z = LID_SEAT_Z = 1.6 + 15.5 + 2.4 = 19.5`.
- Lid-screw bosses are **external corner columns** (OD 8, M3 insert bore from material) fused to the outer corners — never inside the board area.
- H1/H2: standoff OD 7, top at z = 0, M3 insert bore.
- Right-edge supports: two pegs Ø4 under the board at points within 4 mm of the right edge, ≥ 1.5 mm from any pad, one near each end.
- Barrier ribs: under each Edge.Cuts slot, 1.2 thick, slot length, from floor to `z = −1`.
- Keyholes in the floor (head Ø8.5, slot 4.5 wide × 8 long toward +y), with the screw-head pocket fully inside the floor (head top ≤ floor top), spacing as wide as the cavity allows.

- [ ] **Step 1: Failing tests:** `test_base_valid` (`make_base(b).is_valid` and volume > 0); `test_cavity_fits_board` (cavity contains board bbox + clearance); `test_bosses_outside_board` (each corner boss circle doesn't intersect board bbox); `test_standoffs_at_holes` (a ray down from each hole centre hits standoff material between z −7 and 0); `test_barrier_under_slots`; `test_keyhole_head_below_floor_top`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(enclosure): base shell, supports, inserts, keyholes`.

### Task 4: Base openings — J1, J2, J6, USB tunnel, vents, VC-02 bay

**Files:**
- Modify: `enclosure/base.py`
- Test: `tests/test_openings.py`

**Interfaces:**
- Produces: `openings(b: Board) -> dict[str, Opening]` with `@dataclass Opening(name, wall: Literal["left","right","top","bottom","lid"], rect: tuple[u0,v0,u1,v1], z0: float, z1: float, kind: Literal["plug","usb","vent","mic"])` — used by Task 7 checks.

Decisions:
- J1, J6 (left wall), J2 (top wall): rect = header body extent (crtyd + `PART_HEIGHT`) + 0.5 margin; wall locally positioned so its outer face is flush (±0.5) with the header mating face (crtyd edge on that side). External hood 3 mm deep around J1/J2 with a cable-tie slot.
- USB: tunnel through the bottom wall aligned with `usb_x`, rect 13 × 10 (w × h) centred on the receptacle (z ≈ 8.5 + 1.6 + 1.4 above PCB top → use U1 socket height param), running from the outer wall to 0.5 mm before the receptacle face; tunnel side walls closed so nothing else is reachable through it.
- Vents: 2.0 mm × 15 mm slots on the right wall / VC-02 bay walls only.
- VC-02 bay: floor clip pocket sized `VC02_SIZE` + 0.5; mic hole Ø2 through the bay's right wall at `VC02_MIC` (lid mic hole is Task 5 alternative only if bay wall placement fails).

- [ ] **Step 1: Failing tests:** `test_plug_openings_flush` (J1/J2 opening outer plane within 0.5 of header face); `test_usb_tunnel_axis` (tunnel centre x == usb_x ±0.2); `test_usb_opening_finger_safe` (min(w,h) < 12); `test_vents_low_voltage_only` (every vent x > max x of any mains pad + 6) and width ≤ 2; `test_led_param_moves_feature`-style test for `VC02_MIC` (changing it moves the mic hole).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(enclosure): connector openings, USB tunnel, vents, VC-02 bay`.

### Task 5: Lid

**Files:**
- Create: `enclosure/lid.py`
- Test: `tests/test_lid.py`

**Interfaces:**
- Produces: `make_lid(b: Board, p=params) -> Part` (in assembled position, bottom face at `LID_SEAT_Z`), `lid_print_orientation(lid) -> Part` (face down).

Decisions: plate 2.5 thick matching base outline incl. corner columns; 1.5 mm locating lip inside the walls; counterbored M3 clearance holes over the corner columns; OLED window = `OLED_ACTIVE` + 1 mm, with a 1.2 mm-deep recess 3 mm wider each side for a 1 mm clear pane (glued, inside); light-pipe hole Ø3 at `U1 origin + LED_OFFSET` with a Ø5 tube down to 1 mm above the module; two hold-down pegs pressing the board top at the right-edge support points (Task 3) — pegs end at z = 1.6 (contact); speaker grille region only when `SPEAKER`.

- [ ] **Step 1: Failing tests:** `test_lid_valid`; `test_window_over_oled` (window centre within 0.5 of OLED active-area centre); `test_led_hole_follows_param` (changing `LED_OFFSET` by (1,0) moves the hole by 1); `test_hold_down_contacts_board` (peg bottom z == 1.6 ±0.05 at support xy); `test_speaker_flag` (grille faces exist iff `SPEAKER`).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(enclosure): lid with OLED window, LED light pipe, hold-downs`.

### Task 6: Desk stand

**Files:**
- Create: `enclosure/stand.py`
- Test: `tests/test_stand.py`

**Interfaces:**
- Consumes: `keyholes(b)` (Task 3).
- Produces: `make_stand(b: Board, p=params) -> Part`, `stand_pose() -> Location` (box placed on the stand, for checks/renders).

Decisions: wedge that holds the box at 15° back from vertical, resting on its back (floor); two hook studs (head Ø8, neck Ø4) that engage the keyholes; box bottom wall ≥ 30 mm above the desk plane; footprint deep enough that the assembly's centre of mass is inside the base polygon.

- [ ] **Step 1: Failing tests:** `test_stand_valid`; `test_studs_match_keyholes` (stud xy == keyhole head xy ±0.1); `test_bottom_clearance` (in `stand_pose`, min z of the box ≥ 30); `test_tip_stability` (CoM of box+stand projected inside stand base hull, assuming uniform density).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(enclosure): desk stand`.

### Task 7: Automated checks

**Files:**
- Create: `enclosure/checks.py`
- Test: `tests/test_checks.py`

**Interfaces:**
- Consumes: everything above; board STEP at `enclosure/build/board.step`.
- Produces: `run_checks(b: Board) -> list[CheckResult]`, `@dataclass CheckResult(name: str, ok: bool, warn: bool, detail: str)`; `export_board_step(pcb: Path, out: Path) -> Path` (calls `kicad-cli pcb export step --subst-models --force -o out pcb`).

Checks (names fixed — `build.py` prints them):
1. `fit` — board bbox + clearance inside cavity.
2. `collision` — board STEP ∪ boxes for U1/J5 (from `Footprint.crtyd` + height, since KiCad has no models) intersect base∪lid volume == 0 except at standoffs, supports, hold-down pegs (subtract those contact regions, then require 0); min gap ≥ 1 mm elsewhere (report).
3. `connectors` — J1/J2/J6 mating faces inside their openings; USB tunnel axis clear of every part box (Review Focus 2).
4. `mains_clearance` — every solid from `fasteners(b)` + keyhole screw-head solids ≥ 6 mm from every mains pad; floor top ≤ −4.
5. `finger_safe` — every opening: kind `vent` width ≤ 2; others min dim < 12 or kind == plug with flush check passed.
6. `overhang` — downward faces (normal z < −0.7) above the print bed in print orientation: fail if a flat bridge span > 20 mm; warn otherwise.

- [ ] **Step 1: Failing tests:** `test_all_checks_pass_current_design` (all `ok`); `test_collision_detected` (move lid down 3 mm via a param override → `collision` fails); `test_mains_clearance_detected` (place a fake insert at a J1 pad → fails); `test_finger_safe_detected` (a 13 × 13 opening → fails).
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS (fix geometry in Tasks 3–6 files if a real check fails — note what changed in the commit message).
- [ ] **Step 5: Commit** `feat(enclosure): automated fit, collision and safety checks`.

### Task 8: Build CLI, slicing, renders, README

**Files:**
- Create: `enclosure/build.py`, `enclosure/render.py`, `enclosure/slicer/petg-0.2.ini`, `enclosure/README.md`
- Create (generated, committed): `enclosure/out/{base.stl,lid.stl,stand.stl,enclosure.step,iso.png,front.png,exploded.png,report.txt}`
- Modify: `hardware/wallbox-2ch-1L/README.md` (link + "unplug J1 first" rule), `CLAUDE.md` Layout if hardware is listed

**Interfaces:**
- `python build.py [--material petg|pc_fr|abs_fr] [--no-slice]` → exit 0 iff no check failed; writes `out/` and `out/report.txt` (check table + slicer time/filament per part).
- `render.py: render_png(parts: dict[str, Part], view: Literal["iso","front","exploded"], path: Path) -> None` (trimesh mesh → matplotlib `Poly3DCollection`, offscreen Agg).

- [ ] **Step 1: Install PrusaSlicer** (`winget install Prusa3D.PrusaSlicer`); locate `prusa-slicer-console.exe`; `build.py` finds it via `PRUSASLICER` env var or default install path, and skips slicing with a warning (not failure) if absent.
- [ ] **Step 2: Failing test** `tests/test_build.py::test_build_no_slice` — run `build.py --no-slice` into a temp out dir; assert exit 0, the 3 STL + STEP + 3 PNG exist and are non-empty, report contains all six check names.
- [ ] **Step 3: Run** → FAIL. **Step 4: Implement** `build.py`, `render.py`, slicer call (`--export-gcode --load slicer/petg-0.2.ini`, parse `; estimated printing time` and `; filament used [g]`). **Step 5: Run** → PASS.
- [ ] **Step 6: Full run** `python build.py` → exit 0; open the three PNGs and look at them (window over OLED, openings on left/top/bottom, stand pose sane).
- [ ] **Step 7: README (Thai):** how to build, material warning (V-0 for real use, PETG only for fit tests), `# MEASURE` list (LED, VC-02 size/mic, OLED active area) with "วัดของจริงก่อนพิมพ์", print orientation, inserts (M3 heat-set) + screws list, wall mounting (M4 pan-head), safety: unplug J1 before USB.
- [ ] **Step 8: Commit** `feat(enclosure): build CLI, slicing report, renders, README` (include `out/`).
