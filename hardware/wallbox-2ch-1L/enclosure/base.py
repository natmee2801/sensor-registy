"""Base tray: shell, board standoffs/supports, mains barrier ribs, lid-screw columns, keyholes."""
import math

from build123d import Align, Box, Cylinder, Part, Pos, Solid

import params as P
from board import Board

C = (Align.CENTER, Align.CENTER, Align.MIN)   # centred in xy, sitting on z
MIN = (Align.MIN, Align.MIN, Align.MIN)


def _box(x0, y0, z0, x1, y1, z1) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def _cyl(x, y, z0, z1, d) -> Part:
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=C)


def floor_top() -> float:
    return -P.STANDOFF_H


def floor_bottom() -> float:
    return -P.STANDOFF_H - P.FLOOR


def bay_width() -> float:
    return P.VC02_SIZE[0] + 6.0


def box_outline(b: Board) -> tuple[float, float, float, float]:
    """Inner cavity (xmin, ymin, xmax, ymax): board + clearance, plus the VC-02 bay on the right."""
    cl = P.material().clearance
    return (-cl, -cl, b.w + cl + bay_width(), b.h + cl)


def outer_outline(b: Board) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = box_outline(b)
    return (x0 - P.WALL, y0 - P.WALL, x1 + P.WALL, y1 + P.WALL)


def corner_bosses(b: Board) -> list[tuple[float, float]]:
    """Lid-screw column centres: 1.5 mm outside each outer corner, so they never reach the board."""
    x0, y0, x1, y1 = outer_outline(b)
    o = 1.5
    return [(x0 - o, y0 - o), (x1 + o, y0 - o), (x0 - o, y1 + o), (x1 + o, y1 + o)]


def support_points(b: Board) -> list[tuple[float, float]]:
    """Two points near the right board edge (one low, one high) clear of every pad by 1.5 mm."""
    sx = b.w - 2.5
    r = P.SUPPORT_D / 2

    def clear(x, y):
        return all(math.hypot(x - p.x, y - p.y) >= r + max(p.w, p.h) / 2 + 1.5 for p in b.pads)

    ys = [y / 2 for y in range(int(b.h * 2) + 1)]
    low = next(y for y in ys if y >= r + 1 and clear(sx, y))
    high = next(y for y in reversed(ys) if y <= b.h - r - 1 and clear(sx, y))
    return [(sx, low), (sx, high)]


def keyholes(b: Board) -> list[tuple[float, float]]:
    """Keyhole head-hole centres in the floor; the slot runs +y (box slides down onto the screw)."""
    x0, y0, x1, y1 = box_outline(b)
    cy = (y0 + y1) / 2 - P.KEYHOLE_SLOT_L / 2
    return [(70.0, cy), (b.w + P.material().clearance + bay_width() / 2, cy)]


def _keyhole_cut(kx, ky) -> Part:
    fb = floor_bottom()
    lip_top = fb + P.KEYHOLE_LIP
    ch_top = lip_top + P.KEYHOLE_CHANNEL
    d, w, L = P.KEYHOLE_HEAD_D + P.material().hole_comp, P.KEYHOLE_SLOT_W + P.material().hole_comp, P.KEYHOLE_SLOT_L
    head_hole = _cyl(kx, ky, fb - 0.1, ch_top, d)
    slot = _box(kx - w / 2, ky, fb - 0.1, kx + w / 2, ky + L, lip_top + 0.01) \
        + _cyl(kx, ky + L, fb - 0.1, lip_top + 0.01, w)   # rounded end: the screw neck rests here
    channel = _box(kx - d / 2, ky, lip_top, kx + d / 2, ky + L, ch_top) + _cyl(kx, ky + L, lip_top, ch_top, d)
    return head_hole + slot + channel


def make_base(b: Board, p=P) -> Part:
    cl = p.material().clearance
    x0, y0, x1, y1 = box_outline(b)
    ox0, oy0, ox1, oy1 = outer_outline(b)
    fb, ft, top = floor_bottom(), floor_top(), p.LID_SEAT_Z

    shell = _box(ox0, oy0, fb, ox1, oy1, top) - _box(x0, y0, ft, x1, y1, top + 1)
    for cx, cy in corner_bosses(b):
        shell += _cyl(cx, cy, fb, top, p.CORNER_COL_D)
        shell -= _cyl(cx, cy, top - 6.0, top + 0.1, p.material().insert_bore)

    for hx, hy in b.holes:                                   # M3 standoffs, insert from the top
        shell += _cyl(hx, hy, ft - 0.01, 0.0, p.STANDOFF_D)
        shell -= _cyl(hx, hy, -6.0, 0.1, p.material().insert_bore)

    for sx, sy in support_points(b):                         # right-edge support pegs
        shell += _cyl(sx, sy, ft - 0.01, 0.0, p.SUPPORT_D)

    for sx0, sy0, sx1, sy1 in b.slots:                       # mains/low-voltage barrier under each slot
        cx, cy = (sx0 + sx1) / 2, (sy0 + sy1) / 2
        hw, hh = max(sx1 - sx0, p.RIB_T) / 2, max(sy1 - sy0, p.RIB_T) / 2
        shell += _box(cx - hw, cy - hh, ft - 0.01, cx + hw, cy + hh, -1.0)

    for kx, ky in keyholes(b):
        shell -= _keyhole_cut(kx, ky)

    return shell


def fasteners(b: Board) -> list[Solid]:
    """Metal parts as solids (for clearance checks): lid inserts, standoff inserts, board screws, keyhole heads."""
    top = P.LID_SEAT_Z
    out = [_cyl(cx, cy, top - 6.0, top, 4.2) for cx, cy in corner_bosses(b)]
    out += [_cyl(hx, hy, -6.0, 0.0, 4.2) for hx, hy in b.holes]
    out += [_cyl(hx, hy, -5.0, P.PCB_T + 2.0, 3.0) + _cyl(hx, hy, P.PCB_T, P.PCB_T + 2.0, 5.5) for hx, hy in b.holes]
    lip_top = floor_bottom() + P.KEYHOLE_LIP
    out += [_cyl(kx, ky + P.KEYHOLE_SLOT_L, lip_top, lip_top + 2.8, 8.0) for kx, ky in keyholes(b)]
    return out
