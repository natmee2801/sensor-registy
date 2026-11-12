"""Generate relay-driver-sim.kicad_sch: one relay channel of wallbox-2ch, ready for KiCad's simulator.

Two copies of the driver side by side, both fed by the same GPIO pulse:
  A = the real board (with the 1N4007 flyback diode)
  B = same circuit WITHOUT the diode — shows the turn-off spike the diode prevents

Run from the repo root:
  "$LOCALAPPDATA/Programs/KiCad/10.0/bin/python.exe" -I hardware/sim-relay-driver/gen_sim.py
Then open relay-driver-sim.kicad_pro -> Schematic -> Inspect -> Simulator -> Run.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "wallbox-2ch", "scripts"))
import gen_sch  # noqa: E402  (reuse the Sheet writer of the main board)
from sexp import q  # noqa: E402

PROJECT = "relay-driver-sim"
gen_sch.PROJECT = PROJECT

# --- models (approximate; see README) -------------------------------------------------
# S8050: generic small-signal NPN, hFE ~ 200-300, Ic(max) 0.5 A
S8050 = "is=2e-14 bf=250 vaf=100 ikf=0.8 ise=2e-14 ne=1.5 br=10 rb=5 rc=0.3 re=0.1 cje=25p cjc=10p tf=0.5n tr=50n"
# 1N4007: widely used public model
D1N4007 = "is=7.02767n rs=0.0341512 n=1.80803 eg=1.05743 xti=5 bv=1000 ibv=5e-08 cjo=1e-11 vj=0.7 fc=0.5 tt=1e-07"
# SRD-05VDC-SL-C coil: 70 ohm (datasheet), inductance ~100 mH (estimate, not in the datasheet)
R_COIL, L_COIL = "70", "100m"
# GPIO: 0 -> 3.3 V at 5 ms, back to 0 at 25 ms
GPIO = "y1=0 y2=3.3 td=5m tr=1u tf=1u tw=20m per=100m"


def sim_props(sh, fields):
    """Append Sim.* fields (hidden) to the symbol placed last."""
    inst = sh.items[-1]
    x, y = inst[2][1], inst[2][2]
    i = next(n for n, e in enumerate(inst) if isinstance(e, list) and e[:2] == ["property", q("Datasheet")]) + 1
    for k, v in fields.items():
        inst.insert(i, ["property", q(k), q(v), ["at", x, y, "0"], ["hide", "yes"],
                        ["effects", ["font", ["size", "1.27", "1.27"]]]])
        i += 1


def build():
    sh = gen_sch.Sheet()
    # sources
    sh.place("V1", "Simulation_SPICE:VDC", "5", "", 25.4, 60.96)
    sim_props(sh, {"Sim.Device": "V", "Sim.Type": "DC", "Sim.Params": "dc=5", "Sim.Pins": "1=+ 2=-"})
    sh.stub_power("V1", "1", "+5V")
    sh.stub_power("V1", "2", "GND")
    for pin, out in (("1", (0, -1)), ("2", (0, 1))):   # PWR_FLAG on +5V / GND: V1 drives them (keeps ERC clean)
        (x, y), _ = sh.pins[("V1", pin)]
        sh.wire((x, y + out[1] * 2.54), (x + 5.08, y + out[1] * 2.54))
        sh.flag((x + 5.08, y + out[1] * 2.54), out)
    sh.place("V2", "Simulation_SPICE:VPULSE", "GPIO 3.3V", "", 25.4, 99.06)
    sim_props(sh, {"Sim.Device": "V", "Sim.Type": "PULSE", "Sim.Params": GPIO, "Sim.Pins": "1=+ 2=-"})
    sh.stub_label("V2", "1", "GPIO")
    sh.stub_power("V2", "2", "GND")

    for ch, n, x0, diode in (("A", 1, 60.96, True), ("B", 2, 132.08, False)):
        coil, mid, base = f"COIL_{ch}", f"COIL_MID_{ch}", f"BASE_{ch}"
        P = sh.P
        # transistor first: the coil column lines up with its collector
        sh.place(f"Q{n}", "Device:Q_NPN", "S8050", "", x0 + 30.48, 99.06)
        sim_props(sh, {"Sim.Device": "NPN", "Sim.Type": "GUMMELPOON", "Sim.Pins": "B=B C=C E=E", "Sim.Params": S8050})
        qc, qb = P(f"Q{n}", "C"), P(f"Q{n}", "B")
        cx = qc[0]
        sh.stub_power(f"Q{n}", "E", "GND")
        # coil = R + L in series, +5V at the top
        sh.place(f"R{n}1", "Device:R", R_COIL, "", cx, 55.88)
        sh.place(f"L{n}", "Device:L", L_COIL, "", cx, 73.66)
        rt, rb_, lt, lb = P(f"R{n}1", "1"), P(f"R{n}1", "2"), P(f"L{n}", "1"), P(f"L{n}", "2")
        top = rt[1] - 3.81
        sh.wire(rt, (cx, top))
        sh.power("+5V", (cx, top))
        midp = (cx, (rb_[1] + lt[1]) / 2)
        sh.wire(rb_, midp, lt)
        sh.label(mid, midp, (1, 0))
        node = (cx, lb[1] + 3.81)
        sh.wire(lb, node, qc)
        sh.label(coil, node, (1, 0))
        if diode:  # flyback diode across the whole coil: K -> +5V, A -> collector
            sh.place(f"D{n}", "Device:D", "1N4007", "", cx - 12.7, 64.77, 270)
            sim_props(sh, {"Sim.Device": "D", "Sim.Pins": "1=K 2=A", "Sim.Params": D1N4007})
            dk, da = P(f"D{n}", "1"), P(f"D{n}", "2")
            if dk[1] > da[1]:
                raise SystemExit("diode orientation: expected K on top")
            sh.wire(dk, (dk[0], top), (cx, top))
            sh.wire(da, (da[0], node[1]), node)
        # base: GPIO -> 1k -> base, 10k pull-down
        sh.place(f"R{n}2", "Device:R", "1k", "", qb[0] - 15.24, qb[1], 90)
        r2a, r2b = P(f"R{n}2", "1"), P(f"R{n}2", "2")
        if r2a[0] > r2b[0]:
            r2a, r2b = r2b, r2a
        bx = qb[0] - 6.35
        sh.wire(r2b, (bx, qb[1]), qb)
        sh.label(base, (bx, qb[1]), (0, -1))
        sh.wire(r2a, (r2a[0] - 2.54, r2a[1]))
        sh.label("GPIO", (r2a[0] - 2.54, r2a[1]), (-1, 0))
        sh.handled.update({(f"R{n}2", "1"), (f"R{n}2", "2")})
        sh.place(f"R{n}3", "Device:R", "10k", "", bx, qb[1] + 10.16)
        sh.wire(P(f"R{n}3", "1"), (bx, qb[1]))
        sh.stub_power(f"R{n}3", "2", "GND")
        title = "A · as on the board (with 1N4007)" if diode else "B · same, WITHOUT the diode (don't build this)"
        sh.frame(x0 - 10.16, 33.02, x0 + 58.42, 129.54, title)

    sh.frame(10.16, 33.02, 45.72, 129.54, "Sources")
    sh.text(".tran 10u 40m", 15.24, 139.7, 1.8)
    sh.text("Relay driver simulation — wallbox-2ch (one channel)", 10.16, 20.32, 3.0, bold=True)
    sh.text("Inspect → Simulator → Run.  Probe: V(GPIO), V(COIL_A), V(COIL_B), I(R11).", 10.16, 25.4, 1.8)
    sh.text("Coil = R11 + L1 (R21 + L2) (70 Ω datasheet, 100 mH estimate). Models are approximate — see README.md.", 10.16, 152.4)
    sh.text("Expected: COIL_A ≈ 0.07 V when ON (Q saturated), ≈ 70 mA in R11, turn-off clamp ≈ 5.8 V.", 10.16, 156.21)
    sh.text("COIL_B without the diode spikes to kV in the sim (real S8050 breaks down at ~25 V and dies).", 10.16, 160.02)
    sh.finalize()
    return sh


def main():
    sh = build()
    sch = ["kicad_sch", ["version", "20250610"], ["generator", q("relay_driver_sim")],
           ["generator_version", q("10.0")], ["uuid", q(gen_sch.ROOT_UUID)], ["paper", q("A4")],
           ["title_block", ["title", q("relay driver simulation")], ["date", q("2026-11-12")]],
           ["lib_symbols"] + list(sh.libs.values())] + sh.items + \
          [["sheet_instances", ["path", q("/"), ["page", q("1")]]], ["embedded_fonts", "no"]]
    path = os.path.join(HERE, PROJECT + ".kicad_sch")
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(gen_sch.dump(sch) + "\n")
    pro = os.path.join(HERE, PROJECT + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w", encoding="utf8", newline="\n") as f:
            json.dump({"meta": {"filename": PROJECT + ".kicad_pro", "version": 3},
                       "sheets": [[gen_sch.ROOT_UUID, "Root"]]}, f, indent=2)
    kcli = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
    subprocess.run([kcli, "sch", "upgrade", "--force", path], check=True, capture_output=True)
    print("written", path)


if __name__ == "__main__":
    main()
