from pathlib import Path

import pytest

from board import load_board

PCB = Path(__file__).resolve().parents[2] / "wallbox-2ch-1L.kicad_pcb"


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


def approx(v, rel=None):
    return pytest.approx(v, abs=0.02)


def test_outline(b):
    # Edge.Cuts outline (95.4, 95) - (213.5, 157.5)
    assert b.w == approx(118.1)
    assert b.h == approx(62.5)


def test_holes(b):
    # H1 KiCad (102, 153.5), H2 (104, 104) -> x = kx - 95.4, y = 157.5 - ky
    got = sorted(b.holes)
    assert got[0] == (approx(6.6), approx(4.0))
    assert got[1] == (approx(8.6), approx(53.5))


def test_pad_transform_rotated_footprint(b):
    # pcbnew reports J1 (rot -90) pad 2 at KiCad (106.5, 122.0)
    p = next(p for p in b.pads if p.ref == "J1" and p.num == "2")
    assert (p.x, p.y) == (approx(11.1), approx(35.5))
    assert p.net == "/AC_L"


def test_courtyard_rotated_footprint(b):
    # pcbnew bboxes include the 0.05 courtyard stroke; ours are centre lines -> 0.05 tolerance
    near = lambda v: pytest.approx(v, abs=0.05)  # noqa: E731
    # pcbnew: J1 (rot -90) courtyard KiCad x 95.97..109.03, y 112.86..126.08
    assert b.parts["J1"].crtyd == (near(0.57), near(31.42), near(13.63), near(44.64))
    # J2 rot 180: x 116.59..134.89, y 95.78..108.83
    assert b.parts["J2"].crtyd == (near(21.19), near(48.67), near(39.49), near(61.72))


def test_required_refs(b):
    assert {"J1", "J2", "J4", "J5", "J6", "U1", "K1", "K2", "H1", "H2"} <= b.parts.keys()


def test_missing_required_ref_raises(tmp_path):
    text = PCB.read_text(encoding="utf-8").replace('"Reference" "J5"', '"Reference" "JX5"')
    bad = tmp_path / "bad.kicad_pcb"
    bad.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="J5"):
        load_board(bad)


def test_mains_pads(b):
    for p in b.pads:
        if p.ref in ("J1", "J2"):
            assert p.mains, p
        if p.ref in ("U1", "J5", "J4", "J6"):
            assert not p.mains, p
    # relay: contacts mains, coil pads (2, 5) not
    k1 = {p.num: p.mains for p in b.pads if p.ref == "K1"}
    assert k1["1"] and k1["3"] and k1["4"]
    assert not k1["2"] and not k1["5"]


def test_slots(b):
    assert len(b.slots) == 8
    for x0, y0, x1, y1 in b.slots:
        assert 18 < x0 < x1 < 52
