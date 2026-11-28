"""Automated fit / collision / safety checks for the enclosure. build.py prints these."""
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from build123d import GeomType, Part, Pos, Rot, Solid, import_step

import params as P
from base import (Opening, _box, _cyl, box_outline, fasteners, floor_top, make_base, openings, plug_body,
                  support_points, usb_axis, usb_plug_y, vc02_pocket)
from board import Board, outline_origin
from lid import lid_openings, lid_print_orientation, make_lid
from stand import make_stand

MAINS_MIN = 6.0          # metal <-> mains pad
GAP_WARN = 1.0           # parts <-> enclosure, report below this
FLUSH_MAX = 1.5          # header face behind the wall inner face
OVERHANG_NZ = -0.7       # faces steeper than ~45° below horizontal
BRIDGE_MAX = 20.0        # flat downward face longer than this ...
STRIP_MAX = 5.0          # ... and wider than this is an unsupported ceiling


@dataclass
class CheckResult:
    name: str
    ok: bool
    warn: bool
    detail: str


def _kicad_cli() -> str:
    env = os.environ.get("KICAD_CLI")
    if env:
        return env
    found = shutil.which("kicad-cli")
    if found:
        return found
    return str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/KiCad/10.0/bin/kicad-cli.exe")


def export_board_step(pcb: Path, out: Path) -> Path:
    """Board + component models in the enclosure frame (origin = outline min-x / max-y corner)."""
    ox, oy = outline_origin(pcb)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([_kicad_cli(), "pcb", "export", "step", "--subst-models", "--force",
                    "--user-origin", f"{ox}x{oy}mm", "-o", str(out), str(pcb)],
                   check=True, capture_output=True)
    return out


def _part_solids(b: Board, step: Path) -> tuple[list[Solid], Solid]:
    """Component solids (board body separated) + boxes for U1/J5/VC-02 which have no models."""
    solids = list(import_step(str(step)).solids())
    body = max(solids, key=lambda s: (s.bounding_box().size.X * s.bounding_box().size.Y))
    parts = [s for s in solids if s is not body]
    for ref in ("U1", "J5"):
        c, h = b.parts[ref].crtyd, b.parts[ref].height
        parts.append(_box(c[0], c[1], P.PCB_T, c[2], c[3], P.PCB_T + h))
    px0, py0, px1, py1 = vc02_pocket(b)
    parts.append(_box(px0 + 0.25, py0 + 0.25, floor_top(), px1 - 0.25, py1 - 0.25, floor_top() + P.VC02_SIZE[2]))
    return parts, body


def _contacts(b: Board) -> Part:
    """Where the enclosure is meant to touch the board: standoffs, supports, hold-down pegs."""
    out = None
    pts = [(x, y, P.STANDOFF_D) for x, y in b.holes] + [(x, y, P.SUPPORT_D) for x, y in support_points(b)]
    for x, y, d in pts:
        c = _cyl(x, y, -1.0, P.PCB_T + 1.0, d + 0.5)
        out = c if out is None else out + c
    return out


def check_fit(b: Board) -> CheckResult:
    cl = P.material().clearance
    x0, y0, x1, y1 = box_outline(b)
    ok = x0 <= -cl and y0 <= -cl and x1 >= b.w + cl and y1 >= b.h + cl
    return CheckResult("fit", ok, False, f"cavity {x1 - x0:.1f} x {y1 - y0:.1f}, board {b.w:.1f} x {b.h:.1f} + {cl}")


def check_collision(b: Board, encl: Part, parts: list[Solid], body: Solid) -> CheckResult:
    contacts = _contacts(b)
    hits = []
    for i, s in enumerate(parts + [body]):
        inter = encl & s
        if inter.volume > 1e-6:
            inter = inter - contacts
        if inter.volume > 1e-3:
            bb = s.bounding_box()
            hits.append(f"part@({bb.center().X:.0f},{bb.center().Y:.0f}) {inter.volume:.2f} mm3")
    floating = [s for s in parts if s.bounding_box().min.Z > floor_top() + 0.01]   # VC-02 rests on the floor
    gap = min(encl.distance_to(s) for s in floating)
    warn = gap < GAP_WARN
    detail = ("; ".join(hits) if hits else "no intersections") + f"; min gap {gap:.2f} mm"
    return CheckResult("collision", not hits, warn, detail)


def check_connectors(b: Board, encl: Part, parts: list[Solid]) -> tuple[CheckResult, bool]:
    """Mains plugs reach their headers through the wall; micro-USB plug reaches the NodeMCU."""
    x0, y0, x1, y1 = box_outline(b)
    msgs, ok = [], True
    reach = 40.0
    for ref, wall in (("J1", "left"), ("J2", "top")):
        c = b.parts[ref].crtyd
        u0, u1, z0, z1 = plug_body(b, ref)
        if wall == "left":
            behind = c[0] - x0
            plug = _box(c[0] - reach, u0, z0, c[0], u1, z1)
        else:
            behind = y1 - c[3]
            plug = _box(u0, c[3], z0, u1, c[3] + reach, z1)
        if behind > FLUSH_MAX:
            ok = False
            msgs.append(f"{ref} face {behind:.1f} mm behind wall")
        hit = (encl & plug).volume
        if hit > 1e-3:
            ok = False
            msgs.append(f"{ref} plug body blocked ({hit:.1f} mm3)")
    flush_ok = ok
    ux, uz = usb_axis(b)
    w, h = P.USB_PLUG
    uy = usb_plug_y(b)
    usb = _box(ux - w / 2, y0 - P.WALL - reach, uz - h / 2, ux + w / 2, uy, uz + h / 2)
    hit = (encl & usb).volume
    if hit > 1e-3:
        ok = False
        msgs.append(f"USB plug overmold blocked ({hit:.1f} mm3)")
    corridor = _box(ux - w / 2, y0, uz - h / 2, ux + w / 2, uy - 0.5, uz + h / 2)
    blocked = [s for s in parts if (corridor & s).volume > 1e-3]
    if blocked:
        ok = False
        msgs.append(f"USB corridor blocked by {len(blocked)} part(s)")
    return CheckResult("connectors", ok, False, "; ".join(msgs) or "mains plugs reach headers, USB plug clear"), flush_ok


def check_mains(b: Board, extra: list[Solid]) -> CheckResult:
    mains = [_box(p.x - p.w / 2, p.y - p.h / 2, -P.BELOW_PCB, p.x + p.w / 2, p.y + p.h / 2, P.PCB_T)
             for p in b.pads if p.mains]
    metal = list(fasteners(b)) + list(extra)
    worst = min(m.distance_to(pad) for m in metal for pad in mains)
    ft_ok = floor_top() <= -(P.BELOW_PCB + 4.0)          # >= 4 mm below the solder joints
    ok = worst >= MAINS_MIN and ft_ok
    return CheckResult("mains_clearance", ok, False,
                       f"min metal-mains {worst:.1f} mm (need {MAINS_MIN}); floor top {floor_top():.1f}")


def check_finger(ops: list[Opening], flush_ok: bool) -> CheckResult:
    bad = []
    for o in ops:
        w, h = o.u1 - o.u0, o.z1 - o.z0
        if o.kind == "vent":
            good = min(w, h) <= P.VENT_W + 1e-6
        elif o.kind == "plug" and o.name in P.PLUG_BODY:
            # sized to the plug body: when unplugged only the header face (its own shroud) is exposed
            pw, ph = P.PLUG_BODY[o.name]
            tight = w <= pw + 2 * P.PLUG_CLEAR + 0.01 and h <= ph + 2 * P.PLUG_CLEAR + 0.01
            good = min(w, h) < P.FINGER or (flush_ok and tight)
        else:
            good = min(w, h) < P.FINGER
        if not good:
            bad.append(f"{o.name} {w:.1f}x{h:.1f}")
    return CheckResult("finger_safe", not bad, False, "; ".join(bad) or f"{len(ops)} openings ok")


def _overhangs(part: Part) -> tuple[list[str], list[str]]:
    """Planar downward faces above the bed. Curved faces are not checked (cylinders print fine)."""
    bed = part.bounding_box().min.Z
    fails, warns = [], []
    for f in part.faces():
        if f.geom_type != GeomType.PLANE:
            continue
        n = f.normal_at()
        bb = f.bounding_box()
        if n.Z >= OVERHANG_NZ or bb.min.Z - bed < 0.2:
            continue
        dims = sorted((bb.size.X, bb.size.Y))
        tag = f"{dims[1]:.1f}x{dims[0]:.1f}@z{bb.min.Z - bed:.1f}"
        (fails if dims[1] > BRIDGE_MAX and dims[0] > STRIP_MAX else warns).append(tag)
    return fails, warns


def check_overhang(base: Part, lid: Part, stand: Part) -> CheckResult:
    fails, warns = [], []
    for name, part in (("base", base), ("lid", lid_print_orientation(lid)), ("stand", stand)):
        f, w = _overhangs(part)
        fails += [f"{name} {x}" for x in f]
        warns += [f"{name} {x}" for x in w]
    detail = (("FAIL " + ", ".join(fails) + "; ") if fails else "") + f"{len(warns)} short overhang/bridge face(s)"
    return CheckResult("overhang", not fails, bool(warns), detail)


def run_checks(b: Board, step: Path | None = None, extra_fasteners=(), extra_openings=()) -> list[CheckResult]:
    if step is None:
        step = export_board_step(Path(__file__).resolve().parent.parent / "wallbox-2ch-1L.kicad_pcb",
                                 Path(__file__).resolve().parent / "build" / "board.step")
    base, lid, stand = make_base(b), make_lid(b), make_stand(b)
    encl = base + lid
    parts, body = _part_solids(b, step)
    conn, flush_ok = check_connectors(b, encl, parts)
    ops = list(openings(b).values()) + lid_openings(b) + list(extra_openings)
    return [
        check_fit(b),
        check_collision(b, encl, parts, body),
        conn,
        check_mains(b, list(extra_fasteners)),
        check_finger(ops, flush_ok),
        check_overhang(base, lid, stand),
    ]
