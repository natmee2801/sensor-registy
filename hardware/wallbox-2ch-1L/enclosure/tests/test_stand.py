from pathlib import Path

import pytest

import params as P
from base import keyholes, make_base, usb_axis
from board import load_board
from lid import make_lid
from stand import desk_contact_hull, make_stand, point_in_hull, stand_pose, studs

PCB = Path(__file__).resolve().parents[2] / "wallbox-2ch-1L.kicad_pcb"


@pytest.fixture(scope="module")
def b():
    return load_board(PCB)


@pytest.fixture(scope="module")
def parts(b):
    return make_base(b), make_lid(b), make_stand(b)


def test_stand_valid(parts):
    st = parts[2]
    assert st.is_valid and st.volume > 0


def test_studs_rest_at_keyhole_slot_ends(b):
    got = studs(b)
    want = [(kx, ky + P.KEYHOLE_SLOT_L) for kx, ky in keyholes(b)]
    assert len(got) == len(want)
    for (gx, gy), (wx, wy) in zip(got, want):
        assert gx == pytest.approx(wx, abs=0.1) and gy == pytest.approx(wy, abs=0.1)


def test_bottom_clearance(b, parts):
    base, lid, _ = parts
    box = stand_pose(b) * (base + lid)
    assert box.bounding_box().min.Z >= 30.0 - 0.01


def test_stand_rests_on_desk(b, parts):
    st = parts[2]
    assert st.bounding_box().min.Z == pytest.approx(0.0, abs=0.01)


def test_usb_cable_path_clear(b, parts):
    # nothing of the stand below 25 mm in a 12 mm strip under the USB plug (cable hangs down)
    from build123d import Align, Box, Pos
    ux, _ = usb_axis(b)
    probe = Pos(ux - 6, -500, 0) * Box(12, 1000, 25, align=(Align.MIN, Align.MIN, Align.MIN))
    assert (parts[2] & probe).volume < 1e-6


def test_tip_stability(b, parts):
    base, lid, st = parts
    box = stand_pose(b) * (base + lid)
    m_box, m_st = box.volume, st.volume
    c_box, c_st = box.center(), st.center()
    cx = (c_box.X * m_box + c_st.X * m_st) / (m_box + m_st)
    cy = (c_box.Y * m_box + c_st.Y * m_st) / (m_box + m_st)
    assert point_in_hull((cx, cy), desk_contact_hull(st))
