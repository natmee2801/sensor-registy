import math
from pathlib import Path

import pytest
from build123d import Axis, Vector

import params as P
from base import box_outline, corner_bosses, fasteners, keyholes, make_base, support_points
from board import load_board

PCB = Path(__file__).resolve().parents[2] / "wallbox-2ch-1L.kicad_pcb"


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


@pytest.fixture(scope="module")
def base(b):
    return make_base(b)


def solid_at(part, x, y, z):
    return part.is_inside(Vector(x, y, z))


def test_base_valid(base):
    assert base.is_valid
    assert base.volume > 0


def test_cavity_fits_board(b):
    x0, y0, x1, y1 = box_outline(b)
    cl = P.material().clearance
    assert x0 <= -cl and y0 <= -cl
    assert x1 >= b.w + cl and y1 >= b.h + cl


def test_cavity_has_vc02_bay(b):
    x0, y0, x1, y1 = box_outline(b)
    assert x1 - (b.w + P.material().clearance) >= P.VC02_SIZE[0] + 4


def test_bosses_outside_board(b):
    for cx, cy in corner_bosses(b):
        r = P.CORNER_COL_D / 2
        nx, ny = min(max(cx, 0), b.w), min(max(cy, 0), b.h)   # nearest board point
        assert math.hypot(cx - nx, cy - ny) > r


def test_standoffs_at_holes(b, base):
    for hx, hy in b.holes:
        # standoff ring material (hole radius < 3.0 < standoff radius) just below the PCB
        assert solid_at(base, hx + 3.0, hy, -1.0)
        # nothing above the standoff top
        assert not solid_at(base, hx + 3.0, hy, 0.5)


def test_floor_below_pcb(base, b):
    # floor top is STANDOFF_H below the PCB bottom
    assert solid_at(base, 60, 30, -P.STANDOFF_H - 0.2)
    assert not solid_at(base, 60, 30, -P.STANDOFF_H + 0.2)


def test_barrier_under_slots(b, base):
    for x0, y0, x1, y1 in b.slots:
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        assert solid_at(base, cx, cy, -2.0), (cx, cy)
        assert not solid_at(base, cx, cy, -0.5), (cx, cy)   # rib top 1 mm below the PCB


def test_support_points_clear_of_pads(b):
    pts = support_points(b)
    assert len(pts) == 2
    for sx, sy in pts:
        assert b.w - 4 <= sx <= b.w
        for p in b.pads:
            assert math.hypot(sx - p.x, sy - p.y) >= P.SUPPORT_D / 2 + max(p.w, p.h) / 2 + 1.5


def test_supports_touch_pcb_bottom(b, base):
    for sx, sy in support_points(b):
        assert solid_at(base, sx, sy, -0.2)
        assert not solid_at(base, sx, sy, 0.2)


def test_keyhole_head_inside_floor(b, base):
    floor_top = -P.STANDOFF_H
    for kx, ky in keyholes(b):
        # slot end: head channel is hollow but closed above (roof) and below (lips) except the slot
        y_end = ky + P.KEYHOLE_SLOT_L
        assert not solid_at(base, kx + 3.5, y_end, floor_top - 2.5)     # channel (head lives here)
        assert solid_at(base, kx + 3.5, y_end, floor_top - 0.3)         # roof
        assert solid_at(base, kx + 3.5, y_end, floor_top - P.FLOOR + 0.3)  # lips
        assert not solid_at(base, kx, y_end, floor_top - P.FLOOR + 0.3)    # slot for the neck


def test_fasteners_include_inserts_and_screws(b):
    fs = fasteners(b)
    # 4 lid inserts + 2 standoff inserts + 2 board screws + keyhole screw heads
    assert len(fs) == 4 + 2 + 2 + len(keyholes(b))
    assert all(f.volume > 0 for f in fs)
