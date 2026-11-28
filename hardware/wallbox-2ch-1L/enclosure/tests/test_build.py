import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
NAMES = ["fit", "collision", "connectors", "mains_clearance", "finger_safe", "overhang"]


def test_build_no_slice(tmp_path):
    r = subprocess.run([sys.executable, str(HERE / "build.py"), "--no-slice", "--out", str(tmp_path)],
                       cwd=HERE, capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    for name in ("base.stl", "lid.stl", "stand.stl", "enclosure.step", "iso.png", "front.png", "exploded.png"):
        f = tmp_path / name
        assert f.exists() and f.stat().st_size > 0, name
    report = (tmp_path / "report.txt").read_text(encoding="utf-8")
    for n in NAMES:
        assert n in report
