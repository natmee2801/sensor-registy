"""Board-level invariants DRC cannot express. Run from hardware/wallbox-2ch-1L: $KPY -I scripts/check_pcb.py"""
import os
import sys

import pcbnew

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OX = OY = 100.0
b = pcbnew.LoadBoard(os.path.join(ROOT, "wallbox-2ch-1L.kicad_pcb"))
mm = pcbnew.ToMM


def pad(ref, num):
    p = b.FindFootprintByReference(ref).FindPadByNumber(num).GetPosition()
    return mm(p.x) - OX, mm(p.y) - OY


# 1. a slot crosses the straight line COM -> each coil pad of both relays
slots = []
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_RECT:
        x0, y0 = mm(d.GetStart().x) - OX, mm(d.GetStart().y) - OY
        x1, y1 = mm(d.GetEnd().x) - OX, mm(d.GetEnd().y) - OY
        if x1 - x0 < 100:  # skip the outline
            slots.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


def crosses(a, c, r):
    for i in range(101):
        t = i / 100
        x, y = a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t
        if r[0] <= x <= r[2] and r[1] <= y <= r[3]:
            return True
    return False


for k in ("K1", "K2"):
    com = pad(k, "1")
    for coil in ("2", "5"):
        assert any(crosses(com, pad(k, coil), r) for r in slots), f"{k}: no slot between COM and coil pad {coil}"

# 2. header pin labels on silkscreen
texts = {t.GetText().strip() for t in b.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT) and t.GetLayer() == pcbnew.F_SilkS}
for label in ("5V", "TX", "RX", "SCL", "SDA", "3V3"):
    assert label in texts, f"missing silkscreen pin label {label!r}"
assert sum(1 for t in b.GetDrawings() if isinstance(t, pcbnew.PCB_TEXT) and t.GetText().strip() == "G") >= 2, "missing GND labels"

# 3. no copper pour under the NodeMCU antenna (module end beyond pin 1, y < 6.0)
ux = mm(b.FindFootprintByReference("U1").GetPosition().x) - OX
ant = pcbnew.BOX2I(pcbnew.VECTOR2I(pcbnew.FromMM(OX + ux - 1.8), pcbnew.FromMM(OY + 0.0)),
                   pcbnew.VECTOR2I(pcbnew.FromMM(26.5), pcbnew.FromMM(6.0)))
for z in b.Zones():
    if z.GetIsRuleArea():
        continue
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        if z.IsOnLayer(layer) and z.HasFilledPolysForLayer(layer):
            fill = z.GetFilledPolysList(layer)
            assert not fill.BBox().Intersects(ant) or not any(
                fill.Collide(pcbnew.VECTOR2I(ant.GetX() + dx * pcbnew.FromMM(1), ant.GetY() + dy * pcbnew.FromMM(1)))
                for dx in range(27) for dy in range(7)), f"GND pour under antenna on {b.GetLayerName(layer)}"

# 4. micro-USB plug corridor: from the NodeMCU's USB end (footprint y1, see gen_lib.py) to the
#    bottom board edge, 14 mm wide — no other part's courtyard may sit there (enclosure USB tunnel)
u1 = b.FindFootprintByReference("U1").GetPosition()
usb_x, usb_y = mm(u1.x) - OX + 11.43, mm(u1.y) - OY + 41.78
edge = b.GetBoardEdgesBoundingBox()
corr = (usb_x - 7.0, usb_y, usb_x + 7.0, mm(edge.GetBottom()) - OY)


def crtyd_box(fp):
    boxes = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd)]
    if not boxes:
        return None
    return (min(mm(x.GetLeft()) for x in boxes) - OX, min(mm(x.GetTop()) for x in boxes) - OY,
            max(mm(x.GetRight()) for x in boxes) - OX, max(mm(x.GetBottom()) for x in boxes) - OY)


blocking = []
for fp in b.GetFootprints():
    ref = fp.GetReference()
    r = crtyd_box(fp)
    if ref == "U1" or r is None:
        continue
    if r[0] < corr[2] and r[2] > corr[0] and r[1] < corr[3] and r[3] > corr[1]:
        blocking.append(ref)
assert not blocking, f"USB corridor x {corr[0]:.1f}..{corr[2]:.1f}, y {corr[1]:.1f}..{corr[3]:.1f} blocked by {blocking}"
print("USB corridor OK")

print("pcb OK")
