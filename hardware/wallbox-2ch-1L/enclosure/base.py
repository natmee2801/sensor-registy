"""Base tray: shell, board standoffs/supports, mains barrier ribs, lid-screw columns, keyholes,
connector/USB openings, vents, VC-02 pocket."""
import math
from dataclasses import dataclass
from typing import Literal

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


@dataclass
class Opening:
    name: str
    wall: Literal["left", "right", "top", "bottom", "lid"]
    u0: float          # along the wall: y for left/right walls, x for top/bottom walls and the lid
    u1: float
    z0: float          # height (lid openings: v = y)
    z1: float
    kind: Literal["plug", "usb", "vent", "mic", "window", "light"]


def usb_axis(b: Board) -> tuple[float, float]:
    """(x, z) of the NodeMCU micro-USB receptacle centre."""
    u1 = b.parts["U1"]
    return (u1.x + P.U1_ROW_DX / 2, P.PCB_T + P.U1_SOCKET_H + 1.6 + P.USB_RECEPTACLE[1] / 2)


def vc02_pocket(b: Board) -> tuple[float, float, float, float]:
    """Floor pocket for the VC-02-Kit, centred in the bay."""
    x0, y0, x1, y1 = box_outline(b)
    bx0 = b.w + P.material().clearance
    w, d = P.VC02_SIZE[0] + 0.5, P.VC02_SIZE[1] + 0.5
    cx, cy = (bx0 + x1) / 2, (y0 + y1) / 2
    return (cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)


def plug_body(b: Board, ref: str) -> tuple[float, float, float, float]:
    """(u0, u1, z0, z1) of a mains plug body, centred on its header (u along the wall)."""
    c, h = b.parts[ref].crtyd, b.parts[ref].height
    uc = (c[1] + c[3]) / 2 if ref == "J1" else (c[0] + c[2]) / 2
    zc = P.PCB_T + h / 2
    w, ph = P.PLUG_BODY[ref]
    return (uc - w / 2, uc + w / 2, zc - ph / 2, zc + ph / 2)


def usb_plug_y(b: Board) -> float:
    """y of the micro-USB receptacle mouth (module edge)."""
    return b.parts["U1"].y - P.U1_USB_DY


def openings(b: Board) -> dict[str, Opening]:
    m = 0.5
    ops = {}
    for ref, wall in (("J1", "left"), ("J2", "top")):   # mains plugs: the whole plug body passes
        u0, u1, z0, z1 = plug_body(b, ref)
        cl = P.PLUG_CLEAR
        ops[ref] = Opening(ref, wall, u0 - cl, u1 + cl, z0 - cl, z1 + cl, "plug")
    c, h = b.parts["J6"].crtyd, b.parts["J6"].height
    ops["J6"] = Opening("J6", "left", c[1] - m, c[3] + m, P.PCB_T, P.PCB_T + h + m, "plug")
    ux, uz = usb_axis(b)
    w, h = P.USB_TUNNEL
    ops["USB"] = Opening("USB", "bottom", ux - w / 2, ux + w / 2, uz - h / 2, uz + h / 2, "usb")
    x0, y0, x1, y1 = box_outline(b)
    zc = (floor_top() + P.LID_SEAT_Z) / 2
    for i, yc in enumerate((y0 + 12, y0 + 22, y1 - 22, y1 - 12)):
        ops[f"vent{i}"] = Opening(f"vent{i}", "right", yc - P.VENT_W / 2, yc + P.VENT_W / 2,
                                  zc - P.VENT_L / 2, zc + P.VENT_L / 2, "vent")
    return ops


def _opening_cut(b: Board, o: Opening, extra: float = 0.0) -> Part:
    x0, y0, x1, y1 = box_outline(b)
    t = P.WALL + 0.2 + extra
    if o.wall == "left":
        return _box(x0 - t, o.u0, o.z0, x0 + 0.1, o.u1, o.z1)
    if o.wall == "right":
        return _box(x1 - 0.1, o.u0, o.z0, x1 + t, o.u1, o.z1)
    if o.wall == "top":
        return _box(o.u0, y1 - 0.1, o.z0, o.u1, y1 + t, o.z1)
    return _box(o.u0, y0 - t, o.z0, o.u1, y0 + 0.1, o.z1)


def _hood(b: Board, o: Opening, depth=3.0, rim=2.0) -> Part:
    """Frame around a mains plug opening, sticking out of the wall (guards the plug body)."""
    x0, y0, x1, y1 = box_outline(b)
    if o.wall == "left":
        xo = x0 - P.WALL
        outer = _box(xo - depth, o.u0 - rim, o.z0 - rim, xo + 0.01, o.u1 + rim, o.z1 + rim)
        return outer - _box(xo - depth - 1, o.u0, o.z0, xo + 1, o.u1, o.z1)
    yo = y1 + P.WALL
    outer = _box(o.u0 - rim, yo - 0.01, o.z0 - rim, o.u1 + rim, yo + depth, o.z1 + rim)
    return outer - _box(o.u0, yo - 1, o.z0, o.u1, yo + depth + 1, o.z1)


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

    ops = openings(b)
    for name in ("J1", "J2"):
        shell += _hood(b, ops[name])
    for o in ops.values():
        shell -= _opening_cut(b, o, extra=3.5)

    px0, py0, px1, py1 = vc02_pocket(b)                      # rails around the VC-02 pocket
    r = 1.2
    shell += _box(px0 - r, py0 - r, ft - 0.01, px1 + r, py1 + r, ft + 3.0) - _box(px0, py0, ft - 1, px1, py1, ft + 4)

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
