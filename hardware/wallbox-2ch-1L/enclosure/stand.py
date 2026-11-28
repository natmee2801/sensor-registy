"""Desk stand: a wedge the box leans back on at 15°, hanging on two studs through its keyholes.

World frame for the stand: desk at z = 0, viewer at -y. The box is placed with stand_pose(b):
box y (J2 edge) points up, box +z (lid) faces the viewer, tilted 15° back.
"""
import math

from build123d import Align, Box, Cone, Location, Part, Plane, Polygon, Pos, Rot, extrude

import params as P
from base import _box, _cyl, corner_bosses, floor_bottom, keyholes, outer_outline, usb_axis
from board import Board

TILT = 15.0              # degrees back from vertical
MIN_LIFT = 30.0          # box bottom above the desk (USB cable room)
PLATE_T = 4.0
FOOT_FRONT = 5.0         # foot reaches this far in front of the lid face
SIDE = 15.0              # stand extends this far past each keyhole in x
STUD_NECK_D = 4.0
STUD_HEAD_D = 8.0
USB_STRIP = 12.0
USB_STRIP_H = 25.0

_A = math.radians(90.0 - TILT)


def _posed_yz(y: float, z: float, lift: float) -> tuple[float, float]:
    """Box-local (y, z) -> world (Y, Z) for the Rot(90 - TILT) about x used by stand_pose."""
    return (y * math.cos(_A) - z * math.sin(_A), y * math.sin(_A) + z * math.cos(_A) + lift)


def _envelope(b: Board) -> tuple[float, float, float, float]:
    """Box-local y/z extent of base + lid (corner columns included)."""
    ox0, oy0, ox1, oy1 = outer_outline(b)
    r = P.CORNER_COL_D / 2
    ys = [cy for _, cy in corner_bosses(b)]
    return (min(ys) - r, max(ys) + r, floor_bottom(), P.LID_SEAT_Z + P.LID_T)


def _lift(b: Board) -> float:
    y0, y1, z0, z1 = _envelope(b)
    zmin = min(_posed_yz(y, z, 0.0)[1] for y in (y0, y1) for z in (z0, z1))
    return MIN_LIFT + 0.5 - zmin


def stand_pose(b: Board) -> Location:
    return Pos(0, 0, _lift(b)) * Rot(90.0 - TILT, 0, 0)


def studs(b: Board) -> list[tuple[float, float]]:
    """Stud centres in box-local xy: the keyhole slot ends, where the box rests after sliding down."""
    return [(kx, ky + P.KEYHOLE_SLOT_L) for kx, ky in keyholes(b)]


def _x_span(b: Board) -> tuple[float, float]:
    ks = [kx for kx, _ in keyholes(b)]
    return (min(ks) - SIDE, max(ks) + SIDE)


def make_stand(b: Board, p=P) -> Part:
    lift = _lift(b)
    pose = stand_pose(b)
    ey0, ey1, ez0, ez1 = _envelope(b)
    xs0, xs1 = _x_span(b)
    fb = floor_bottom()

    # plate against the box's back face, with studs (local frame, then posed)
    local = _box(xs0, ey0 + 4, fb - PLATE_T, xs1, ey1 - 4, fb)
    lip_top = fb + p.KEYHOLE_LIP
    for sx, sy in studs(b):
        local += _cyl(sx, sy, fb - 0.5, lip_top + 0.2, STUD_NECK_D)
        cone_h = (STUD_HEAD_D - STUD_NECK_D) / 2          # 45° underside: prints without support
        local += Pos(sx, sy, lip_top + 0.2) * Cone(STUD_NECK_D / 2, STUD_HEAD_D / 2, cone_h,
                                                  align=(Align.CENTER, Align.CENTER, Align.MIN))
        local += _cyl(sx, sy, lip_top + 0.2 + cone_h - 0.01, lip_top + 2.6, STUD_HEAD_D)
    stand = pose * local

    # wedge from the plate's back face down to a foot on the desk
    yl, zl = _posed_yz(ey0 + 4, fb - PLATE_T, lift)
    yh, zh = _posed_yz(ey1 - 4, fb - PLATE_T, lift)
    y_front = min(_posed_yz(y, ez1, lift)[0] for y in (ey0, ey1)) - FOOT_FRONT
    foot_t = 4.0
    pts = [(y_front, 0.0), (yh, 0.0), (yh, zh), (yl, zl), (yl, foot_t), (y_front, foot_t)]
    wedge = extrude(Plane.YZ.offset(xs0) * Polygon(*pts, align=None), amount=xs1 - xs0)
    stand += wedge

    ux, _ = usb_axis(b)                                    # keep the USB cable's drop free
    stand -= _box(ux - USB_STRIP / 2, -1000, -1, ux + USB_STRIP / 2, 1000, USB_STRIP_H)
    return stand


def desk_contact_hull(stand: Part, tol: float = 0.01) -> list[tuple[float, float]]:
    pts = sorted({(round(v.X, 4), round(v.Y, 4)) for v in stand.vertices() if abs(v.Z) < tol})
    if len(pts) < 3:
        return pts

    def cross(o, a, c):
        return (a[0] - o[0]) * (c[1] - o[1]) - (a[1] - o[1]) * (c[0] - o[0])

    lo, hi = [], []
    for q in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return lo[:-1] + hi[:-1]


def point_in_hull(pt: tuple[float, float], hull: list[tuple[float, float]]) -> bool:
    n = len(hull)
    if n < 3:
        return False
    for i in range(n):
        a, c = hull[i], hull[(i + 1) % n]
        if (c[0] - a[0]) * (pt[1] - a[1]) - (c[1] - a[1]) * (pt[0] - a[0]) < 0:
            return False
    return True
