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

print("pcb OK")
