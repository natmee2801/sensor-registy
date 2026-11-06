"""Run DRC (with schematic parity) and print a compact summary. Exit 1 on any error-severity item."""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KCLI = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
out = os.path.join(ROOT, "build", "drc.json")
os.makedirs(os.path.dirname(out), exist_ok=True)
subprocess.run([KCLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", out,
                os.path.join(ROOT, "wallbox-2ch-1L.kicad_pcb")], check=True, capture_output=True)
d = json.load(open(out, encoding="utf8"))
items = [(v["severity"], v["type"], v["description"], [i["description"] for i in v.get("items", [])])
         for key in ("violations", "unconnected_items", "schematic_parity") for v in d.get(key, [])]
show = int(sys.argv[1]) if len(sys.argv) > 1 else 40
from collections import Counter
print(Counter((s, t) for s, t, _, _ in items))
for s, t, desc, its in items[:show]:
    print(f"[{s}] {t}: {desc}\n     " + "\n     ".join(its))
sys.exit(1 if any(s == "error" for s, *_ in items) else 0)
