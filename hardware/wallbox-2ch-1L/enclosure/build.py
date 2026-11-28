"""Build the wallbox-2ch-1L enclosure: run the checks, export STL/STEP, render PNGs, slice.

    python build.py [--material petg|pc_fr|abs_fr] [--no-slice] [--out DIR]

Exit code 0 iff no check failed.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from build123d import Compound, Pos, export_step, export_stl, scale

import params as P

HERE = Path(__file__).resolve().parent
PCB = HERE.parent / "wallbox-2ch-1L.kicad_pcb"
SLICER_DEFAULT = Path(r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe")


def _slicer() -> Path | None:
    env = os.environ.get("PRUSASLICER")
    for cand in ([Path(env)] if env else []) + [SLICER_DEFAULT]:
        if cand.exists():
            return cand
    return None


def _slice(slicer: Path, stl: Path) -> str:
    with tempfile.TemporaryDirectory() as d:
        g = Path(d) / (stl.stem + ".gcode")
        r = subprocess.run([str(slicer), "--export-gcode", "--load", str(HERE / "slicer" / "petg-0.2.ini"),
                            "--center", "125,105", "-o", str(g), str(stl)], capture_output=True, text=True)
        if r.returncode != 0 or not g.exists():
            return f"slice failed: {(r.stderr or r.stdout).strip()[-200:]}"
        text = g.read_text(encoding="utf-8", errors="replace")
    t = re.search(r"; estimated printing time \(normal mode\) = (.+)", text)
    w = re.search(r"; (?:total )?filament used \[g\] = ([\d.]+)", text)
    return f"{t.group(1).strip() if t else '?'}, {w.group(1) if w else '?'} g"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--material", choices=sorted(P.MATERIALS), default=P.MATERIAL)
    ap.add_argument("--no-slice", action="store_true")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    a = ap.parse_args(argv)
    P.MATERIAL = a.material

    from base import make_base
    from board import load_board
    from checks import export_board_step, run_checks
    from lid import lid_print_orientation, make_lid
    from render import render_png
    from stand import make_stand, stand_pose

    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    b = load_board(PCB)
    step = export_board_step(PCB, HERE / "build" / "board.step")
    results = run_checks(b, step=step)

    base, lid, stand = make_base(b), make_lid(b), make_stand(b)
    s = P.material().shrink
    printed = {"base": base, "lid": lid_print_orientation(lid), "stand": stand}
    for name, part in printed.items():
        export_stl(scale(part, s) if s != 1.0 else part, str(out / f"{name}.stl"))
    export_step(Compound(label="wallbox-2ch-1L-enclosure", children=[base, lid]), str(out / "enclosure.step"))

    pose = stand_pose(b)
    render_png({"base": pose * base, "lid": pose * lid, "stand": stand}, "iso", out / "iso.png")
    render_png({"base": base, "lid": lid}, "front", out / "front.png")
    render_png({"base": base, "lid": Pos(0, 0, 35) * lid, "stand": Pos(0, 120, 0) * stand}, "exploded",
               out / "exploded.png")

    lines = [f"wallbox-2ch-1L enclosure — material {a.material}", "", "checks:"]
    for r in results:
        state = "FAIL" if not r.ok else ("warn" if r.warn else "ok")
        lines.append(f"  {r.name:<16} {state:<5} {r.detail}")
    lines += ["", "slicing (petg-0.2.ini):"]
    slicer = None if a.no_slice else _slicer()
    if a.no_slice:
        lines.append("  skipped (--no-slice)")
    elif slicer is None:
        lines.append("  skipped: PrusaSlicer not found (set PRUSASLICER)")
    else:
        for name in printed:
            lines.append(f"  {name:<6} {_slice(slicer, out / f'{name}.stl')}")
    report = "\n".join(lines) + "\n"
    (out / "report.txt").write_text(report, encoding="utf-8")
    print(report)
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
