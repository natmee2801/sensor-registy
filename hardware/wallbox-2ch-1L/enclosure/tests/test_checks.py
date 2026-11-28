from pathlib import Path

import pytest

import params as P
from base import Opening, _cyl
from board import load_board
from checks import CheckResult, export_board_step, run_checks

HERE = Path(__file__).resolve().parents[1]
PCB = HERE.parent / "wallbox-2ch-1L.kicad_pcb"
NAMES = ["fit", "collision", "connectors", "mains_clearance", "finger_safe", "overhang"]


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


@pytest.fixture(scope="module")
def step():
    return export_board_step(PCB, HERE / "build" / "board.step")


def by_name(results: list[CheckResult]) -> dict[str, CheckResult]:
    return {r.name: r for r in results}


def test_all_checks_pass_current_design(b, step):
    res = run_checks(b, step=step)
    assert [r.name for r in res] == NAMES
    bad = [f"{r.name}: {r.detail}" for r in res if not r.ok]
    assert not bad, bad


def test_collision_detected(b, step, monkeypatch):
    monkeypatch.setattr(P, "LID_SEAT_Z", P.LID_SEAT_Z - 3.0)   # lid lands on the relays
    assert not by_name(run_checks(b, step=step))["collision"].ok


def test_mains_clearance_detected(b, step):
    pad = next(p for p in b.pads if p.ref == "J1")
    fake = _cyl(pad.x, pad.y, -6.0, 0.0, 4.2)
    assert not by_name(run_checks(b, step=step, extra_fasteners=[fake]))["mains_clearance"].ok


def test_finger_safe_detected(b, step):
    big = Opening("hole", "right", 20.0, 33.0, 0.0, 13.0, "vent")
    assert not by_name(run_checks(b, step=step, extra_openings=[big]))["finger_safe"].ok
    big = Opening("hole", "right", 20.0, 33.0, 0.0, 13.0, "usb")
    assert not by_name(run_checks(b, step=step, extra_openings=[big]))["finger_safe"].ok
