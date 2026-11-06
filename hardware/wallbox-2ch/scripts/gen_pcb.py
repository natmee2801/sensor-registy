"""design.py -> wallbox-2ch.kicad_pcb: outline, slots, placement, nets, routes, GND pour.

All geometry is hand-planned (no autorouter): AC copper lives in the top band
and left column, logic in the bottom band and under the NodeMCU. Coordinates
below are board-local mm (origin = top-left corner of the board).

Run from hardware/wallbox-2ch: $KPY -I scripts/gen_pcb.py
"""
import json
import os
import subprocess
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import COMPONENTS, NETS, NETCLASS
from sexp import parse, s, find, first

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(ROOT, "wallbox-2ch.kicad_pcb")
PRO = os.path.join(ROOT, "wallbox-2ch.kicad_pro")
FPROOT = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "share", "kicad", "footprints")

W, H = 136.0, 55.0
TOP = -11.0                      # extra strip above y=0 that carries the 5x20 fuse holder
OX, OY = 100.0, 100.0           # board placed at (100,100) in KiCad space
AC_W, PWR_W, SIG_W = 2.5, 0.8, 0.3
AC_VIA = (2.0, 1.0)

K1X, K2X, KY = 21.2, 39.3, 32.0  # relay COM pads (rot 90: contacts up, coil/COM down)
AC_STUB = 1.2                     # RV1 / PS1-branch stubs carry no lamp current

# ref: (x, y, rotation_deg)  — position of the footprint origin (pad 1)
PLACE = {
    "J1": (6.5, 22.0, 90), "J2": (20.67, 6.3, 0),
    "K1": (K1X, KY, 90), "K2": (K2X, KY, 90),
    "F1": (56.6, -5.5, 0), "RV1": (67.0, 15.5, 180), "PS1": (69.45, 21.3, 270),
    "U1": (80.32, 7.0, 0),
    "D1": (K1X - 5.95, 40.5, 0), "D2": (K2X - 5.95, 40.5, 0),
    "Q1": (K1X + 2.3, 46.5, 0), "Q2": (K2X + 2.3, 46.5, 0),
    "R1": (K1X + 14.3, 51.0, 180), "R2": (K2X + 14.3, 51.0, 180),
    "R3": (K1X - 0.7, 44.5, 270), "R4": (K2X - 0.7, 44.5, 270),
    "C1": (49.5, 33.0, 0), "R5": (114.65, 17.0, 0),
    "J5": (117.19, 22.0, 0), "J4": (101.62, 51.5, 270),  # J5 = OLED module socket, face up
    "H1": (4.0, 47.0, 0), "H2": (4.0, 4.0, 0),
}


def V(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))


def schematic_nets():
    """Net names exactly as the schematic netlist has them (parity)."""
    path = os.path.join(ROOT, "build", "net.net")
    root = parse(open(path, encoding="utf8").read())
    pin_net = {}
    for net in find(first(root, "nets"), "net"):
        name = s(first(net, "name")[1])
        for n in find(net, "node"):
            pin_net[(s(first(n, "ref")[1]), s(first(n, "pin")[1]))] = name
    return pin_net


def main():
    pin_net = schematic_nets()
    names = set(pin_net.values())
    NN = lambda n: n if n in names else "/" + n  # noqa: E731
    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(pcbnew.FromMM(1.6))

    nets = {}

    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    # --- footprints
    fps = {}
    for c in COMPONENTS:
        lib, name = c.footprint.split(":")
        libpath = os.path.join(ROOT, "lib", "wallbox.pretty") if lib == "wallbox" else os.path.join(FPROOT, lib + ".pretty")
        fp = pcbnew.FootprintLoad(libpath, name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(c.ref)
        fp.SetValue(c.value)
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText(c.datasheet)
        x, y, rot = PLACE[c.ref]
        fp.SetPosition(V(x, y))
        fp.SetOrientationDegrees(rot)
        if c.dnp:
            fp.SetDNP(True)
        board.Add(fp)
        for pad in fp.Pads():
            key = (c.ref, pad.GetNumber())
            if key in pin_net:
                pad.SetNet(net(pin_net[key]))
        fps[c.ref] = fp

    def P(ref, num):
        """Board-local (x, y) of a pad."""
        for pad in fps[ref].Pads():
            if pad.GetNumber() == num:
                p = pad.GetPosition()
                return (round(pcbnew.ToMM(p.x) - OX, 3), round(pcbnew.ToMM(p.y) - OY, 3))
        raise KeyError((ref, num))

    # --- outline + slots
    def rect(x0, y0, x1, y1, layer=pcbnew.Edge_Cuts, width=0.1):
        sh = pcbnew.PCB_SHAPE(board)
        sh.SetShape(pcbnew.SHAPE_T_RECT)
        sh.SetStart(V(x0, y0))
        sh.SetEnd(V(x1, y1))
        sh.SetLayer(layer)
        sh.SetWidth(pcbnew.FromMM(width))
        board.Add(sh)

    rect(0, TOP, W, H)
    for kx in (K1X, K2X):  # under each relay: between coil pads and contact/bus copper
        rect(kx - 7.0, 26.5, kx - 2.3, 27.5)
        rect(kx + 2.3, 26.5, kx + 7.0, 27.5)
        rect(kx - 3.6, 28.0, kx - 2.6, 34.5)   # COM pad <-> coil pads
        rect(kx + 2.6, 28.0, kx + 3.6, 34.5)
    rect(57.0, 27.5, 77.0, 28.5)  # under HLK-PM01: between AC pins and DC pins

    # --- tracks
    def track(netname, layer, pts, width):
        n = net(netname)
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(V(x0, y0))
            t.SetEnd(V(x1, y1))
            t.SetWidth(pcbnew.FromMM(width))
            t.SetLayer(layer)
            t.SetNet(n)
            board.Add(t)

    def via(netname, x, y, size=(0.8, 0.4)):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(V(x, y))
        v.SetWidth(pcbnew.FromMM(size[0]))
        v.SetDrill(pcbnew.FromMM(size[1]))
        v.SetNet(net(netname))
        board.Add(v)

    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    n = lambda key: pin_net[key]  # noqa: E731

    # AC ----------------------------------------------------------------
    jl, jn = P("J1", "1"), P("J1", "2")
    k1c, k2c = P("K1", "1"), P("K2", "1")
    f1a, f1b = P("F1", "1"), P("F1", "2")
    psl, psn = P("PS1", "1"), P("PS1", "2")
    rv1, rv2 = P("RV1", "1"), P("RV1", "2")
    # AC_L: J1.L -> bus under the relays (bottom) -> up the right side of K2 -> F1.1
    track(n(("J1", "1")), B, [jl, (9.0, jl[1]), (9.0, 24.0), (f1a[0], 24.0), f1a], AC_W)
    track(n(("K1", "1")), B, [k1c, (k1c[0], 24.0)], AC_W)
    track(n(("K2", "1")), B, [k2c, (k2c[0], 24.0)], AC_W)
    # AC_L_F: F1.2 -> right of PS1.L -> PS1.L ; RV1.1 joins
    track(n(("F1", "2")), F, [f1b, (76.2, -2.5), (72.0, 1.7), (72.0, psl[1]), (psl[0] + 0.75, psl[1])], AC_W)
    track(n(("RV1", "1")), F, [rv1, (70.0, 13.6), (72.0, 13.6)], AC_STUB)
    # AC_N: J1.N -> J2.1 (top) ; J2.1 -> bus (bottom) -> via -> RV1.2 -> PS1.N (top)
    j2n = P("J2", "1")
    track(n(("J1", "2")), F, [jn, (9.0, 12.5), (15.0, 8.5), j2n], AC_W)
    track(n(("J2", "1")), B, [j2n, (j2n[0], 12.0), (51.0, 12.0)], AC_W)
    via(n(("J2", "1")), 51.0, 12.0, AC_VIA)
    track(n(("J2", "1")), F, [(51.0, 12.0), (59.0, 12.0), (rv2[0] - 1.5, 12.0)], AC_W)
    track(n(("J2", "1")), F, [(rv2[0] - 1.5, 12.0), rv2, (rv2[0] - 1.0, 18.0), (psn[0] - 0.65, psn[1] - 0.6)], AC_STUB)
    # LAMP1 / LAMP2 (top)
    k1no, k2no = P("K1", "3"), P("K2", "3")
    track(n(("K1", "3")), F, [k1no, P("J2", "2")], AC_W)
    track(n(("K2", "3")), F, [k2no, (k2no[0], 6.3), P("J2", "3")], AC_W)

    # Relay drivers ---------------------------------------------------------
    BUS5 = 53.9
    for k, d, q, rb, rpd, cx in (("K1", "D1", "Q1", "R1", "R3", K1X), ("K2", "D2", "Q2", "R2", "R4", K2X)):
        coil_a, coil_b = P(k, "2"), P(k, "5")
        dk, da = P(d, "1"), P(d, "2")
        qe, qb, qc = P(q, "1"), P(q, "2"), P(q, "3")
        r_in, r_b = P(rb, "1"), P(rb, "2")
        pd_b = P(rpd, "1")
        coil_net = pin_net[(k, "2")]
        # Coil stubs run outward and stay fully inside the relay courtyard (the only
        # copper the 3 mm relay exception covers); outside it everything is >= 6 mm from COM.
        sx_a, sx_b, sy = cx + 7.75, cx - 7.75, 33.4
        track(coil_net, F, [coil_a, (sx_a, coil_a[1]), (sx_a, sy)], SIG_W)
        track(coil_net, F, [(sx_a, sy), (sx_a, 44.5), qc], SIG_W * 2)
        track(coil_net, F, [(sx_a, da[1]), da], SIG_W * 2)
        p5 = pin_net[(k, "5")]
        track(p5, F, [coil_b, (sx_b, coil_b[1]), (sx_b, sy)], SIG_W)
        track(p5, F, [(sx_b, sy), (sx_b, dk[1]), dk], SIG_W * 2)
        track(p5, F, [dk, (dk[0], BUS5)], PWR_W)
        # base node: base, series R, pull-down R
        base = pin_net[(q, "2")]
        track(base, F, [qb, (qb[0], 49.0), r_b], SIG_W)
        track(base, F, [pd_b, (pd_b[0], 49.0), (qb[0], 49.0)], SIG_W)

    # 5V bus (top): diode cathode verticals already reach it
    c1p = P("C1", "1")
    psv = P("PS1", "4")
    vin = P("U1", "15")
    j4v = P("J4", "1")
    track(NN("+5V"), F, [(P("D1", "1")[0], BUS5), (j4v[0], BUS5), j4v], PWR_W)
    track(NN("+5V"), F, [c1p, (c1p[0], BUS5)], PWR_W)
    track(NN("+5V"), F, [psv, (psv[0], BUS5)], PWR_W)
    track(NN("+5V"), F, [vin, (vin[0], BUS5)], PWR_W)

    # MCU signals -----------------------------------------------------------
    u = lambda num: P("U1", num)  # noqa: E731
    # RLY1_IN: D1 -> lane between U1 pins -> through col1 gap -> via -> R1.1 (bottom)
    lane_y = (u("12")[1] + u("13")[1]) / 2
    r1in = P("R1", "1")
    track(NN("RLY1_IN"), F, [u("17"), (81.6, u("17")[1]), (81.6, lane_y), (53.0, lane_y)], SIG_W)
    via(NN("RLY1_IN"), 53.0, lane_y)
    track(NN("RLY1_IN"), B, [(53.0, lane_y), (51.0, 43.0), (r1in[0], 43.0), r1in], SIG_W)
    # RLY2_IN (bottom): D6 -> x=91 -> y=46 -> R2.1
    r2in = P("R2", "1")
    track(NN("RLY2_IN"), B, [u("24"), (91.0, u("24")[1]), (91.0, 46.0), (55.0, 46.0), r2in], SIG_W)
    # VC-02 lanes under the module (top)
    for pin, dest in (("23", ("J4", "4")), ("25", ("J4", "3"))):
        d = P(*dest)
        track(pin_net[("U1", pin)], F, [u(pin), (d[0], u(pin)[1]), d], SIG_W)
    # OLED socket right of the NodeMCU, header below the SDA/SCL pins: SDA (upper pin) takes
    # the rightmost socket pin, so the two L-shaped routes never cross. SCL passes R5.2.
    for pin, dest in (("18", ("J5", "4")), ("19", ("J5", "3"))):
        d = P(*dest)
        track(pin_net[("U1", pin)], F, [u(pin), (d[0], u(pin)[1]), d], SIG_W)
    # 3V3: pin 30 -> under the OLED -> socket VCC -> up to R5.1 (SCL pull-up, DNP)
    j5v, r5a = P("J5", "2"), P("R5", "1")
    track(NN("+3V3"), F, [u("30"), (j5v[0], u("30")[1]), j5v, (j5v[0], r5a[1]), r5a], SIG_W)

    # --- rule area for the relay creepage exception (used by .kicad_dru)
    def poly_zone(pts, layer_set, name=None, net_name=None, rule_area=False):
        z = pcbnew.ZONE(board)
        z.SetLayerSet(layer_set)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(pcbnew.FromMM(OX + x), pcbnew.FromMM(OY + y))
        if rule_area:
            z.SetIsRuleArea(True)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            z.SetDoNotAllowZoneFills(False)
        if name:
            z.SetZoneName(name)
        if net_name:
            z.SetNet(net(net_name))
            z.SetLocalClearance(pcbnew.FromMM(0.4))
            z.SetMinThickness(pcbnew.FromMM(0.3))
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        board.Add(z)
        return z

    both = pcbnew.LSET()
    both.AddLayer(F)
    both.AddLayer(B)
    poly_zone([(8.0, 13.4), (49.0, 13.4), (49.0, 40.0), (8.0, 40.0)], both, name="RLY_EXC", rule_area=True)

    # --- GND pour, logic region only (AC band excluded by outline; DRU keeps 6 mm)
    # x >= 79.5 starts at y 6.3: no copper under the NodeMCU PCB antenna (module end beyond pin 1)
    lv = [(0.3, 31.0), (56.0, 31.0), (56.0, 29.5), (79.5, 29.5), (79.5, 6.3), (104.7, 6.3), (104.7, 0.3), (W - 0.3, 0.3), (W - 0.3, 54.7), (0.3, 54.7)]
    for layer in (F, B):
        ls = pcbnew.LSET()
        ls.AddLayer(layer)
        poly_zone(lv, ls, net_name=NN("GND"))

    # --- silkscreen
    def text(msg, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(msg)
        t.SetPosition(V(x, y))
        t.SetLayer(layer)
        t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
        t.SetTextThickness(pcbnew.FromMM(size * 0.15))
        t.SetTextAngleDegrees(rot)
        board.Add(t)

    text("DANGER 220V AC", 60.0, 2.2, 1.5)
    text("UNPLUG AC BEFORE USB", 66.0, 32.5, 1.0)
    text("L", 1.5, jl[1], 1.2)
    text("N", 1.5, jn[1], 1.2)
    text("N", j2n[0], 10.0, 1.0)
    text("L1", P("J2", "2")[0], 10.0, 1.0)
    text("L2", P("J2", "3")[0], 10.0, 1.0)
    text("VC-02", 97.8, 54.4, 0.8)
    for ref, labels in (("J5", ("G", "3V3", "SCL", "SDA")), ("J4", ("5V", "G", "TX", "RX"))):
        for i, lab in enumerate(labels):
            px, py = P(ref, str(i + 1))
            text(lab, px, py - 2.6, 0.8, rot=90)
    text("wallbox-2ch rev A", 10.0, 52.5, 1.0)

    # --- fill + save
    board.Save(PCB)
    write_project()
    # fill zones with the real DRC engine (net classes + .kicad_dru), then save
    kcli = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    subprocess.run([kcli, "pcb", "drc", "--refill-zones", "--save-board", "-o", os.path.join(ROOT, "build", "fill.rpt"), PCB],
                   check=True, capture_output=True)
    board = pcbnew.LoadBoard(PCB)
    bb = board.GetBoardEdgesBoundingBox()
    print(f"board {pcbnew.ToMM(bb.GetWidth()):.2f} x {pcbnew.ToMM(bb.GetHeight()):.2f} mm, "
          f"{len(board.GetFootprints())} footprints, {len(board.GetTracks())} tracks/vias")


def write_project():
    pro = json.load(open(PRO, encoding="utf8")) if os.path.exists(PRO) else {}
    base = {"bus_width": 12, "diff_pair_gap": 0.25, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.2,
            "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "schematic_color": "rgba(0, 0, 0, 0.000)", "tuning_profile": "", "wire_width": 6}
    classes = [
        dict(base, name="Default", clearance=0.25, track_width=0.3, via_diameter=0.8, via_drill=0.4, priority=2147483647),
        dict(base, name="AC", clearance=3.0, track_width=2.5, via_diameter=2.0, via_drill=1.0, priority=0),
        dict(base, name="Power", clearance=0.25, track_width=0.8, via_diameter=0.8, via_drill=0.4, priority=1),
    ]
    patterns = [{"netclass": c, "pattern": pre + n} for n, c in NETCLASS.items() if c != "Default" for pre in ("/", "")]
    patterns.append({"netclass": "AC", "pattern": "unconnected-(K*"})  # relay NC contacts sit at mains potential
    pro.setdefault("meta", {"filename": "wallbox-2ch.kicad_pro", "version": 3})
    pro["net_settings"] = {"classes": classes, "meta": {"version": 5}, "net_colors": None,
                           "netclass_assignments": None, "netclass_patterns": patterns}
    with open(PRO, "w", encoding="utf8", newline="\n") as f:
        json.dump(pro, f, indent=2)


if __name__ == "__main__":
    main()
