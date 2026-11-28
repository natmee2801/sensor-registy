"""Lid: plate over the walls and corner columns, locating lip, OLED window with a pane recess,
NodeMCU LED light pipe, VC-02 mic hole, hold-down pegs, optional speaker grille."""
from build123d import Axis, Part, Pos, Rot

import params as P
from base import _box, _cyl, box_outline, corner_bosses, outer_outline, support_points, vc02_pocket
from board import Board

PANE_MARGIN = 3.0       # pane recess wider than the window on each side
PANE_DEPTH = 1.2        # recess depth for a 1 mm clear pane
LIP_H = 1.2             # stays above the USB opening top
LIP_T = 1.5


def oled_window(b: Board) -> tuple[float, float, float, float]:
    j5 = b.parts["J5"]
    dx, dy, w, h = P.OLED_ACTIVE
    x0, ytop = j5.x + dx, j5.y - dy                  # KiCad y grows down, frame y grows up
    m = 1.0
    return (x0 - m, ytop - h - m, x0 + w + m, ytop + m)


def led_xy(b: Board) -> tuple[float, float]:
    u1 = b.parts["U1"]
    return (u1.x + P.LED_OFFSET[0], u1.y - P.LED_OFFSET[1])


def mic_xy(b: Board) -> tuple[float, float]:
    px0, py0, *_ = vc02_pocket(b)
    return (px0 + P.VC02_MIC[0], py0 + P.VC02_MIC[1])


def module_top() -> float:
    return P.PCB_T + P.U1_SOCKET_H + 1.6 + 3.2      # ESP-12 shield top


def make_lid(b: Board, p=P) -> Part:
    z0, z1 = p.LID_SEAT_Z, p.LID_SEAT_Z + p.LID_T
    cl = p.material().clearance
    ox0, oy0, ox1, oy1 = outer_outline(b)
    x0, y0, x1, y1 = box_outline(b)

    lid = _box(ox0, oy0, z0, ox1, oy1, z1)
    for cx, cy in corner_bosses(b):
        lid += _cyl(cx, cy, z0, z1, p.CORNER_COL_D)
    # locating lip just inside the walls
    lid += _box(x0 + cl, y0 + cl, z0 - LIP_H, x1 - cl, y1 - cl, z0 + 0.01) \
        - _box(x0 + cl + LIP_T, y0 + cl + LIP_T, z0 - LIP_H - 1, x1 - cl - LIP_T, y1 - cl - LIP_T, z0 + 1)

    for sx, sy in support_points(b):                 # hold the board's right edge down
        lid += _cyl(sx, sy, p.PCB_T, z0 + 0.01, p.SUPPORT_D)

    lx, ly = led_xy(b)                                # light pipe down to just above the module
    lid += _cyl(lx, ly, module_top() + 1.0, z0 + 0.01, 5.0)
    lid -= _cyl(lx, ly, module_top() + 0.5, z1 + 0.1, 3.0 + p.material().hole_comp)

    for cx, cy in corner_bosses(b):                   # M3 clearance + counterbore
        lid -= _cyl(cx, cy, z0 - 0.1, z1 + 0.1, 3.4 + p.material().hole_comp)
        lid -= _cyl(cx, cy, z1 - 1.5, z1 + 0.1, 6.0 + p.material().hole_comp)

    wx0, wy0, wx1, wy1 = oled_window(b)
    lid -= _box(wx0, wy0, z0 - 0.1, wx1, wy1, z1 + 0.1)
    lid -= _box(wx0 - PANE_MARGIN, wy0 - PANE_MARGIN, z0 - LIP_H - 0.1,
                wx1 + PANE_MARGIN, wy1 + PANE_MARGIN, z0 + PANE_DEPTH)

    mx, my = mic_xy(b)
    lid -= _cyl(mx, my, z0 - 0.1, z1 + 0.1, 2.0 + p.material().hole_comp)

    if p.SPEAKER:                                     # 2 mm slots beside the mic, low-voltage bay
        px0, py0, px1, py1 = vc02_pocket(b)
        for i in range(5):
            sy = py0 + 4 + i * 4.0
            lid -= _box(px0 + 4, sy, z0 - 0.1, px0 + 14, sy + p.VENT_W, z1 + 0.1)
    return lid


def lid_print_orientation(lid: Part) -> Part:
    """Face down on the bed."""
    flipped = Rot(180, 0, 0) * lid
    return Pos(0, 0, -flipped.bounding_box().min.Z) * flipped
