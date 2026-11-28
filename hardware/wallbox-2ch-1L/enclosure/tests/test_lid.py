from pathlib import Path

import pytest
from build123d import Vector

import params as P
from base import support_points, vc02_pocket
from board import load_board
from lid import led_xy, make_lid, mic_xy, oled_window

PCB = Path(__file__).resolve().parents[2] / "wallbox-2ch-1L.kicad_pcb"


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


@pytest.fixture(scope="module")
def lid(b):
    return make_lid(b)


def zmid():
    return P.LID_SEAT_Z + P.LID_T / 2


def test_lid_valid(lid):
    assert lid.is_valid and lid.volume > 0


def test_lid_sits_on_walls(lid, b):
    bb = lid.bounding_box()
    assert bb.max.Z == pytest.approx(P.LID_SEAT_Z + P.LID_T, abs=0.01)


def test_window_over_oled(b, lid):
    x0, y0, x1, y1 = oled_window(b)
    j5 = b.parts["J5"]
    dx, dy, w, h = P.OLED_ACTIVE
    ax0, ay1 = j5.x + dx, j5.y - dy             # active area: KiCad y down -> frame y up
    assert ((x0 + x1) / 2) == pytest.approx(ax0 + w / 2, abs=0.5)
    assert ((y0 + y1) / 2) == pytest.approx(ay1 - h / 2, abs=0.5)
    assert not lid.is_inside(Vector((x0 + x1) / 2, (y0 + y1) / 2, zmid()))


def test_led_hole_follows_param(b, lid, monkeypatch):
    x, y = led_xy(b)
    assert not lid.is_inside(Vector(x, y, zmid()))
    monkeypatch.setattr(P, "LED_OFFSET", (P.LED_OFFSET[0] + 1.0, P.LED_OFFSET[1]))
    x2, y2 = led_xy(b)
    assert x2 - x == pytest.approx(1.0) and y2 == pytest.approx(y)


def test_mic_hole_follows_param(b, lid, monkeypatch):
    x, y = mic_xy(b)
    px0, py0, *_ = vc02_pocket(b)
    assert (x, y) == (pytest.approx(px0 + P.VC02_MIC[0]), pytest.approx(py0 + P.VC02_MIC[1]))
    assert not lid.is_inside(Vector(x, y, zmid()))
    monkeypatch.setattr(P, "VC02_MIC", (P.VC02_MIC[0], P.VC02_MIC[1] + 2.0))
    assert mic_xy(b)[1] - y == pytest.approx(2.0)


def test_hold_down_contacts_board(b, lid):
    for sx, sy in support_points(b):
        assert lid.is_inside(Vector(sx, sy, P.PCB_T + 0.2))
        assert not lid.is_inside(Vector(sx, sy, P.PCB_T - 0.2))


def test_speaker_flag(b, monkeypatch):
    plain = make_lid(b)
    monkeypatch.setattr(P, "SPEAKER", True)
    grilled = make_lid(b)
    assert grilled.volume < plain.volume - 1.0


def test_vc02_held_down(b, lid):
    # I3: posts from the lid stop the kit leaving its pocket when the box hangs on a wall
    from base import floor_top
    px0, py0, px1, py1 = vc02_pocket(b)
    top = floor_top() + P.VC02_SIZE[2]
    for x, y in ((px0 + 3, py0 + 3), (px1 - 3, py0 + 3), (px0 + 3, py1 - 3), (px1 - 3, py1 - 3)):
        assert lid.is_inside(Vector(x, y, top + 1.0))
        assert not lid.is_inside(Vector(x, y, top - 0.1))
