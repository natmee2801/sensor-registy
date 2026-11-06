"""Schematic netlist (exported by kicad-cli) must equal design.NETS exactly.

Run from hardware/wallbox-2ch-1L: $KPY -I scripts/check_parity.py
"""
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import COMPONENTS, NETS
from sexp import parse, s, find, first

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KCLI = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
SCH = os.path.join(ROOT, "wallbox-2ch-1L.kicad_sch")
OUT = os.path.join(ROOT, "build", "net.net")

assert os.path.exists(SCH), f"missing {SCH}"
os.makedirs(os.path.dirname(OUT), exist_ok=True)
subprocess.run([KCLI, "sch", "export", "netlist", "--format", "kicadsexpr", "-o", OUT, SCH],
               check=True, capture_output=True)
root = parse(open(OUT, encoding="utf8").read())

got_fp = {}
for comp in find(first(root, "components"), "comp"):
    got_fp[s(first(comp, "ref")[1])] = s(first(comp, "footprint")[1]) if first(comp, "footprint") else ""

got = {}
for net in find(first(root, "nets"), "net"):
    name = s(first(net, "name")[1]).lstrip("/")
    nodes = {(s(first(n, "ref")[1]), s(first(n, "pin")[1])) for n in find(net, "node")}
    nodes = {n for n in nodes if not n[0].startswith("#")}  # PWR_FLAG etc.
    if name.startswith("unconnected-"):
        continue
    if nodes:
        got[name] = nodes

auto = [n for n in got if n.startswith("Net-(")]
assert not auto, f"unlabelled nets: {auto}"
want = {n: set(m) for n, m in NETS.items()}
missing = set(want) - set(got)
extra = set(got) - set(want)
assert not missing and not extra, f"net names differ: missing={missing} extra={extra}"
for n in want:
    assert got[n] == want[n], f"{n}: sch-only={got[n] - want[n]} design-only={want[n] - got[n]}"

for c in COMPONENTS:
    assert got_fp.get(c.ref) == c.footprint, f"{c.ref}: footprint {got_fp.get(c.ref)!r} != {c.footprint!r}"

print("parity OK")
