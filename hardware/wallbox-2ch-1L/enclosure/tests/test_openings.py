from pathlib import Path

import pytest
from build123d import Vector

import params as P
from base import box_outline, make_base, openings, usb_axis, vc02_pocket
from board import load_board

PCB = Path(__file__).resolve().parents[2] / "wallbox-2ch-1L.kicad_pcb"


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


@pytest.fixture(scope="module")
def base(b):
    return make_base(b)


def test_plug_openings_flush(b):
    x0, y0, x1, y1 = box_outline(b)
    ops = openings(b)
    assert ops["J1"].wall == "left" and ops["J6"].wall == "left" and ops["J2"].wall == "top"
    assert b.parts["J1"].crtyd[0] - x0 <= 1.5          # header face <= 1.5 mm behind the wall
    assert y1 - b.parts["J2"].crtyd[3] <= 1.5


def test_plug_openings_cover_header(b):
    ops = openings(b)
    for ref in ("J1", "J6"):
        c = b.parts[ref].crtyd
        assert ops[ref].u0 <= c[1] and ops[ref].u1 >= c[3]      # left wall: u is y
    c = b.parts["J2"].crtyd
    assert ops["J2"].u0 <= c[0] and ops["J2"].u1 >= c[2]       # top wall: u is x


def test_openings_cut_through_wall(b, base):
    x0, y0, x1, y1 = box_outline(b)
    for name in ("J1", "J6"):
        o = openings(b)[name]
        u, z = (o.u0 + o.u1) / 2, (o.z0 + o.z1) / 2
        assert not base.is_inside(Vector(x0 - P.WALL / 2, u, z)), name
    o = openings(b)["J2"]
    assert not base.is_inside(Vector((o.u0 + o.u1) / 2, y1 + P.WALL / 2, (o.z0 + o.z1) / 2))


def test_usb_opening_on_axis(b, base):
    ux, uz = usb_axis(b)
    u1 = b.parts["U1"]
    assert ux == pytest.approx(u1.x + P.U1_ROW_DX / 2, abs=0.01)
    assert uz == pytest.approx(P.PCB_T + P.U1_SOCKET_H + 1.6 + P.USB_RECEPTACLE[1] / 2, abs=0.01)
    o = openings(b)["USB"]
    assert o.wall == "bottom"
    assert (o.u0 + o.u1) / 2 == pytest.approx(ux, abs=0.2)
    assert (o.z0 + o.z1) / 2 == pytest.approx(uz, abs=0.2)
    x0, y0, *_ = box_outline(b)
    assert not base.is_inside(Vector(ux, y0 - P.WALL / 2, uz))


def test_usb_opening_finger_safe(b):
    o = openings(b)["USB"]
    assert min(o.u1 - o.u0, o.z1 - o.z0) < 12


def test_vents_low_voltage_only(b, base):
    mains_x = max(p.x for p in b.pads if p.mains)
    vents = [o for o in openings(b).values() if o.kind == "vent"]
    assert len(vents) >= 4
    x0, y0, x1, y1 = box_outline(b)
    for v in vents:
        assert v.u1 - v.u0 <= P.VENT_W + 1e-6
        assert v.wall == "right"
        assert x1 > mains_x + 6
        assert not base.is_inside(Vector(x1 + P.WALL / 2, (v.u0 + v.u1) / 2, (v.z0 + v.z1) / 2))


def test_vc02_pocket_follows_size(b, monkeypatch):
    x0, y0, x1, y1 = vc02_pocket(b)
    assert x1 - x0 == pytest.approx(P.VC02_SIZE[0] + 0.5)
    assert y1 - y0 == pytest.approx(P.VC02_SIZE[1] + 0.5)
    assert x0 >= b.w + P.material().clearance       # entirely in the bay
    monkeypatch.setattr(P, "VC02_SIZE", (30.0, 20.0, 10.0))
    a0, b0, a1, b1 = vc02_pocket(b)
    assert a1 - a0 == pytest.approx(30.5)


def test_plug_opening_admits_plug_body(b):
    # C1: the opening is at least the plug body (MEASURE) + clearance, centred on the header
    ops = openings(b)
    for ref in ("J1", "J2"):
        w, h = P.PLUG_BODY[ref]
        o = ops[ref]
        assert o.u1 - o.u0 >= w + 2 * P.PLUG_CLEAR - 1e-6
        assert o.z1 - o.z0 >= h + 2 * P.PLUG_CLEAR - 1e-6
