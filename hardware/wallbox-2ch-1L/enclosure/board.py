"""Read wallbox-2ch-1L.kicad_pcb into the enclosure frame.

Frame: x = kicad_x - outline_min_x, y = outline_max_y - kicad_y (+y toward the J2 edge),
z = 0 at the PCB bottom face (PCB top at params.PCB_T).
"""
import math
import sys
from dataclasses import dataclass
from pathlib import Path

import params

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from sexp import parse, s  # noqa: E402

REQUIRED = ("J1", "J2", "J4", "J5", "J6", "U1", "K1", "K2", "H1", "H2")
COIL_PADS = ("2", "5")


@dataclass
class Pad:
    ref: str
    num: str
    net: str
    x: float
    y: float
    w: float
    h: float
    mains: bool


@dataclass
class Footprint:
    ref: str
    x: float
    y: float
    rot: float
    crtyd: tuple[float, float, float, float]
    height: float


@dataclass
class Board:
    w: float
    h: float
    thickness: float
    parts: dict[str, Footprint]
    pads: list[Pad]
    holes: list[tuple[float, float]]
    slots: list[tuple[float, float, float, float]]


def _find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def _one(node, key):
    found = _find(node, key)
    return found[0] if found else None


def _layer(node):
    lay = _one(node, "layer")
    return s(lay[1]) if lay else None


def _rect_pts(item):
    st, en = _one(item, "start"), _one(item, "end")
    return [(float(st[1]), float(st[2])), (float(en[1]), float(en[2]))]


def _edge_boxes(root):
    rects = [_rect_pts(r) for r in _find(root, "gr_rect") if _layer(r) == "Edge.Cuts"]
    if not rects:
        raise ValueError("no Edge.Cuts rectangles in PCB")
    boxes = [(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])) for a, b in rects]
    return boxes, max(boxes, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))


def outline_origin(pcb_path: Path) -> tuple[float, float]:
    """KiCad (x, y) of the frame origin: outline min x, outline max y."""
    _, outline = _edge_boxes(parse(Path(pcb_path).read_text(encoding="utf-8")))
    return outline[0], outline[3]


def load_board(pcb_path: Path) -> Board:
    root = parse(Path(pcb_path).read_text(encoding="utf-8"))
    boxes, outline = _edge_boxes(root)
    ox, oy_max = outline[0], outline[3]

    def tf(kx, ky):
        return kx - ox, oy_max - ky

    slots = []
    for r in boxes:
        if r is outline:
            continue
        (x0, y0), (x1, y1) = tf(r[0], r[3]), tf(r[2], r[1])
        slots.append((x0, y0, x1, y1))

    parts, pads, holes = {}, [], []
    for fp in _find(root, "footprint"):
        ref = next((s(p[2]) for p in _find(fp, "property") if s(p[1]) == "Reference"), None)
        at = _one(fp, "at")
        fx, fy = float(at[1]), float(at[2])
        rot = float(at[3]) if len(at) > 3 else 0.0
        th = math.radians(rot)
        c, sn = math.cos(th), math.sin(th)

        def world(lx, ly):
            # KiCad: positive angle is counter-clockwise on screen (y down)
            return fx + lx * c + ly * sn, fy - lx * sn + ly * c

        pts = []
        for g in _find(fp, "fp_line"):
            if _layer(g) in ("F.CrtYd", "B.CrtYd"):
                pts += [tf(*world(lx, ly)) for lx, ly in _rect_pts(g)]
        for g in _find(fp, "fp_rect"):  # all 4 corners: the footprint may be rotated
            if _layer(g) in ("F.CrtYd", "B.CrtYd"):
                (ax, ay), (bx, by) = _rect_pts(g)
                pts += [tf(*world(lx, ly)) for lx, ly in ((ax, ay), (bx, by), (ax, by), (bx, ay))]
        crtyd = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) \
            if pts else (0.0, 0.0, 0.0, 0.0)

        px, py = tf(fx, fy)
        parts[ref] = Footprint(ref, px, py, rot, crtyd, params.PART_HEIGHT.get(ref, 0.0))

        for pd in _find(fp, "pad"):
            pat = _one(pd, "at")
            size = _one(pd, "size")
            net = _one(pd, "net")
            netname = s(net[-1]) if net else ""
            wx, wy = tf(*world(float(pat[1]), float(pat[2])))
            num = s(pd[1])
            if ref.startswith("H"):
                holes.append((wx, wy))
                continue
            pads.append(Pad(ref, num, netname, wx, wy, float(size[1]), float(size[2]), False))

    missing = [r for r in REQUIRED if r not in parts]
    if missing:
        raise ValueError(f"required footprint(s) missing from PCB: {', '.join(missing)}")

    mains_nets = {p.net for p in pads if p.ref in ("J1", "J2") and p.net}
    for p in pads:
        relay_contact = p.ref in ("K1", "K2") and p.num not in COIL_PADS
        p.mains = p.ref in ("J1", "J2") or relay_contact or (p.net in mains_nets and p.net != "")

    return Board(outline[2] - outline[0], outline[3] - outline[1], params.PCB_T, parts, pads, holes, slots)
