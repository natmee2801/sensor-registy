"""Circuit invariants for wallbox-2ch-1L. Run: $KPY -I scripts/check_design.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import COMPONENTS, NETS, NETCLASS, COM, NO, NC

refs = {c.ref: c for c in COMPONENTS}

def net_of(ref, pin):
    hits = [n for n, m in NETS.items() if (ref, pin) in m]
    return hits[0] if hits else None

# relay COMs on mains L; NC unused; no mains PSU on the board (5V from an external charger)
for k in ("K1", "K2"):
    assert (k, COM) in NETS["AC_L"], f"{k} COM must be on AC_L"
    assert net_of(k, NC) is None, f"{k} NC must be unconnected"
assert ("J6", "1") in NETS["+5V"] and ("J6", "2") in NETS["GND"], "5V input terminal J6"
assert not {"F1", "RV1", "PS1"} & set(refs), "on-board mains PSU was removed"
for n in ("AC_L", "AC_N", "LAMP1", "LAMP2"):
    assert all(r in ("J1", "J2", "K1", "K2") for r, _ in NETS[n]), f"{n}: mains may only touch J1/J2/K1/K2"
assert ("K1", NO) in NETS["LAMP1"] and ("K2", NO) in NETS["LAMP2"]

# base pull-downs keep relays off while GPIO floats at boot
for net, r in (("Q1_B", "R3"), ("Q2_B", "R4")):
    assert (r, "1") in NETS[net], f"{r} must pull {net}"
    assert (r, "2") in NETS["GND"], f"{r} other end must be GND"
    assert refs[r].value == "10k"

# VC-02 crossover: VC-02 TX (J4.3) -> D7, VC-02 RX (J4.4) <- D5
assert {("U1", "25"), ("J4", "3")} <= set(NETS["VC_RX"])
assert {("U1", "23"), ("J4", "4")} <= set(NETS["VC_TX"])

# firmware pin map
assert ("U1", "17") in NETS["RLY1_IN"]   # D1
assert ("U1", "24") in NETS["RLY2_IN"]   # D6
assert ("U1", "18") in NETS["OLED_SDA"]  # D2
assert ("U1", "19") in NETS["OLED_SCL"]  # D3

# boot-strap / reserved pins untouched
for p, name in (("16", "D0"), ("20", "D4"), ("26", "D8"), ("27", "RX"), ("28", "TX")):
    assert net_of("U1", p) is None, f"U1 {name} must be unconnected"
assert set(NETS["OLED_SCL"]) == {("U1", "19"), ("J5", "3"), ("R5", "2")}
assert refs["R5"].dnp, "R5 (SCL pull-up) must be DNP"

# structural sanity
seen = {}
for n, members in NETS.items():
    for m in members:
        assert m not in seen, f"{m} in both {seen[m]} and {n}"
        seen[m] = n
        assert m[0] in refs, f"{m[0]} not in COMPONENTS"
assert {n for n, c in NETCLASS.items() if c == "AC"} == {"AC_L", "AC_N", "LAMP1", "LAMP2"}
assert set(NETCLASS) == set(NETS), "every net needs a class"

print("design OK")
