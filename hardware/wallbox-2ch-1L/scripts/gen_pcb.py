"""design.py -> wallbox-2ch-1L.kicad_pcb: outline, slots, placement, nets, routes, GND pour.

All geometry is hand-planned (no autorouter): AC copper lives in the top band
and left column, logic in the bottom band and under the NodeMCU. Coordinates
below are board-local mm (origin = top-left corner of the board).

Run from hardware/wallbox-2ch-1L: $KPY -I scripts/gen_pcb.py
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
PCB = os.path.join(ROOT, "wallbox-2ch-1L.kicad_pcb")
PRO = os.path.join(ROOT, "wallbox-2ch-1L.kicad_pro")
FPROOT = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "share", "kicad", "footprints")

W, H = 113.5, 57.5
TOP = -5.0                       # room for the 2EDG plug bodies above J2
LEFT = -4.6                      # ... and left of J1 / the DC jack
OX, OY = 100.0, 100.0           # board placed at (100,100) in KiCad space
AC_W, PWR_W, SIG_W = 2.5, 1.0, 0.6     # single-sided, local fab: wider tracks
STUB_W = 0.5                          # coil stubs that must stay inside the relay courtyard
AC_VIA = (2.0, 1.0)

K1X, K2X, KY = 39.3, 21.2, 32.0  # relays swapped vs the 2-layer board: K1 (D1) sits next to the MCU
                                 # so the two relay signals never cross on one copper layer

# ref: (x, y, rotation_deg)  — position of the footprint origin (pad 1)
PLACE = {
    "J1": (6.5, 16.92, 270), "J2": (30.83, 6.3, 180),   # 2EDG 5.08 plug-in headers, plugs enter from the board edge
    "K1": (K1X, KY, 90), "K2": (K2X, KY, 90),
    "U1": (57.82, 7.0, 0),          # where the HLK-PM01 used to be
    "J6": (10.0, 41.0, 0),          # DC jack 5.5x2.1, plug enters from the left edge
    "D1": (K1X - 5.95, 40.5, 0), "D2": (K2X - 5.95, 40.5, 0),
    "Q1": (K1X + 2.3, 46.5, 0), "Q2": (K2X + 2.3, 46.5, 0),
    "R1": (K1X + 14.3, 51.0, 180), "R2": (K2X + 14.3, 51.0, 180),
    "R3": (K1X - 0.7, 43.5, 270), "R4": (K2X - 0.7, 43.5, 270),
    "C1": (7.5, 32.2, 180), "R5": (92.15, 17.0, 0),
    "J5": (94.69, 22.0, 0), "J4": (86.0, 51.5, 0),  # J4 right of x 83 keeps the NodeMCU USB plug path clear (enclosure)
    "W1": (56.2, 45.6, 270),        # wire link: VIN hops over the two relay signal tracks
    "W2": (4.9, 49.3, 0),           # GND links between pour islands cut by the +5V drops
    "W3": (30.8, 45.5, 0),  # J5 = OLED module socket, face up
    "H1": (2.0, 53.5, 0), "H2": (4.0, 4.0, 0),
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

    rect(LEFT, TOP, W, H)
    for kx in (K1X, K2X):  # under each relay: between coil pads and contact/bus copper
        rect(kx - 7.0, 26.5, kx - 2.3, 27.5)
        rect(kx + 2.3, 26.5, kx + 7.0, 27.5)
        rect(kx - 3.6, 28.0, kx - 2.6, 34.5)   # COM pad <-> coil pads
        rect(kx + 2.6, 28.0, kx + 3.6, 34.5)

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
    jl, jn = P("J1", "2"), P("J1", "1")   # J1: 1 = N (top), 2 = L
    k1c, k2c = P("K1", "1"), P("K2", "1")
    # AC_L: J1.L -> bus under the relays (bottom) -> both relay COM pins
    track(n(("J1", "2")), B, [jl, (9.0, jl[1]), (9.0, 24.0), (max(k1c[0], k2c[0]), 24.0)], AC_W)
    track(n(("K1", "1")), B, [k1c, (k1c[0], 24.0)], AC_W)
    track(n(("K2", "1")), B, [k2c, (k2c[0], 24.0)], AC_W)
    # AC_N: J1.N -> J2.1 (top), straight through to the lamps
    j2n = P("J2", "3")                     # J2: 3 = N (left), 2 = L1, 1 = L2
    track(n(("J1", "1")), B, [jn, (9.0, 12.5), (15.0, 8.5), j2n], AC_W)
    # LAMP1 / LAMP2 (top)
    k1no, k2no = P("K1", "3"), P("K2", "3")
    track(n(("K2", "3")), B, [k2no, P("J2", "2")], AC_W)                    # left relay -> L2
    track(n(("K1", "3")), B, [k1no, (k1no[0], 6.3), P("J2", "1")], AC_W)    # right relay -> L1

    # Relay drivers ---------------------------------------------------------
    BUS5 = 55.4
    for k, d, q, rb, rpd, cx in (("K1", "D1", "Q1", "R1", "R3", K1X), ("K2", "D2", "Q2", "R2", "R4", K2X)):
        coil_a, coil_b = P(k, "2"), P(k, "5")
        dk, da = P(d, "1"), P(d, "2")
        qe, qb, qc = P(q, "1"), P(q, "2"), P(q, "3")
        r_in, r_b = P(rb, "1"), P(rb, "2")
        pd_b = P(rpd, "1")
        coil_net = pin_net[(k, "2")]
        # Coil stubs run outward and stay fully inside the relay courtyard (the only
        # copper the 3 mm relay exception covers); outside it everything is >= 6 mm from COM.
        sx_a, sx_b, sy = cx + 7.7, cx - 7.7, 33.4
        track(coil_net, B, [coil_a, (sx_a, coil_a[1]), (sx_a, sy)], STUB_W)
        track(coil_net, B, [(sx_a, sy), (sx_a, 44.5), qc], SIG_W)
        track(coil_net, B, [(sx_a, da[1]), da], SIG_W)
        p5 = pin_net[(k, "5")]
        track(p5, B, [coil_b, (sx_b, coil_b[1]), (sx_b, sy)], STUB_W)
        track(p5, B, [(sx_b, sy), (sx_b, dk[1]), dk], SIG_W)
        track(p5, B, [dk, (dk[0], BUS5)], PWR_W)
        # base node: base, series R, pull-down R
        base = pin_net[(q, "2")]
        track(base, B, [qb, (qb[0], 49.0), r_b], SIG_W)
        track(base, B, [pd_b, (pd_b[0], 49.0), (qb[0], 49.0)], SIG_W)

    # 5V bus (top): diode cathode verticals already reach it
    c1p = P("C1", "1")
    j6v = P("J6", "1")
    vin = P("U1", "15")
    j4v = P("J4", "1")
    dmin = min(P("D1", "1")[0], P("D2", "1")[0])
    track(NN("+5V"), B, [(dmin, BUS5), (j4v[0], BUS5), j4v], PWR_W)
    track(NN("+5V"), B, [j6v, (10.0, j6v[1] + 3.5), (10.0, BUS5), (dmin, BUS5)], PWR_W)
    track(NN("+5V"), B, [c1p, (10.0, c1p[1] + 2.5), j6v], PWR_W)                      # C1 sits next to the DC jack
    track(NN("GND"), B, [P("C1", "2"), (4.0, P("C1", "2")[1] + 2.0), P("J6", "2")], PWR_W)
    w1a = (56.2, 45.6)                                                       # W1 pad A; pad B lands on the bus
    track(NN("+5V"), B, [vin, w1a], PWR_W)

    # MCU signals -----------------------------------------------------------
    u = lambda num: P("U1", num)  # noqa: E731
    # Relay signals leave col2 to the LEFT (between the socket rows), run down and pass
    # below col1: D1 (upper pin) turns first to the near relay K1, D6 goes deepest to K2.
    r1in, r2in = P("R1", "1"), P("R2", "1")
    track(NN("RLY1_IN"), B, [u("17"), (60.5, u("17")[1]), (60.5, 48.0), (r1in[0], 48.0), r1in], SIG_W)
    track(NN("RLY2_IN"), B, [u("24"), (62.5, u("24")[1]), (62.5, 53.4), (r2in[0], 53.4), r2in], SIG_W)
    # VC-02 lanes leave col2 to the RIGHT and turn right to J4 (under the OLED module). VC_TX starts
    # higher (pin 23), so it takes the outer lane, turns first and lands on the rightmost pin: no crossing.
    track(NN("VC_RX"), B, [u("25"), (82.3, u("25")[1]), (82.3, 46.6), (P("J4", "3")[0], 46.6), P("J4", "3")], SIG_W)
    track(NN("VC_TX"), B, [u("23"), (83.5, u("23")[1]), (83.5, 45.0), (P("J4", "4")[0], 45.0), P("J4", "4")], SIG_W)
    # J4 GND drops below the pins, runs right past J4.4 and climbs to the OLED GND pin (J5.1)
    j4g, j5g = P("J4", "2"), P("J5", "1")
    track(NN("GND"), B, [j4g, (j4g[0], 54.5), (96.0, 54.5), (96.0, 26.0), (j5g[0], 26.0), j5g], SIG_W)
    # OLED socket right of the NodeMCU, header below the SDA/SCL pins: SDA (upper pin) takes
    # the rightmost socket pin, so the two L-shaped routes never cross. SCL passes R5.2.
    for pin, dest in (("18", ("J5", "4")), ("19", ("J5", "3"))):
        d = P(*dest)
        track(pin_net[("U1", pin)], B, [u(pin), (d[0], u(pin)[1]), d], SIG_W)
    # 3V3 from pin 21 (pins 11/21/30 are one rail inside the module) -> OLED VCC, R5.1
    j5v, r5a = P("J5", "2"), P("R5", "1")
    track(NN("+3V3"), B, [u("21"), (j5v[0], u("21")[1]), j5v], SIG_W)
    track(NN("+3V3"), B, [r5a, (r5a[0], u("21")[1])], SIG_W)
    track(NN("GND"), B, [u("22"), (P("J5", "1")[0], u("22")[1]), P("J5", "1")], SIG_W)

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
    ux = PLACE["U1"][0]
    lv = [(LEFT + 0.3, 31.0), (ux - 0.8, 31.0), (ux - 0.8, 6.3), (ux + 24.4, 6.3), (ux + 24.4, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (LEFT + 0.3, H - 0.3)]
    for layer in (B,):                     # single-sided: copper on the bottom only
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

    text("DANGER 220V AC", 44.0, 1.6, 1.2)
    text("5V IN (DC 5.5x2.1)", 4.0, 34.6, 0.9)
    text("L", 11.0, jl[1], 1.2)
    text("N", 11.0, jn[1], 1.2)
    text("N", j2n[0], 10.0, 1.0)
    text("L1", P("J2", "1")[0], 10.0, 1.0)
    text("L2", P("J2", "2")[0], 10.0, 1.0)
    text("VC-02", P("J4", "2")[0] - 1.27, 54.4, 0.8)
    for ref, labels in (("J5", ("G", "3V3", "SCL", "SDA")), ("J4", ("5V", "G", "TX", "RX"))):
        for i, lab in enumerate(labels):
            px, py = P(ref, str(i + 1))
            text(lab, px, py - 2.6, 0.8, rot=90)
    text("wallbox-2ch-1L (single-sided) rev B", 20.0, 53.0, 0.8)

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
        dict(base, name="Default", clearance=0.4, track_width=0.6, via_diameter=0.8, via_drill=0.4, priority=2147483647),
        dict(base, name="AC", clearance=3.0, track_width=2.5, via_diameter=2.0, via_drill=1.0, priority=0),
        dict(base, name="Power", clearance=0.4, track_width=1.0, via_diameter=0.8, via_drill=0.4, priority=1),
    ]
    patterns = [{"netclass": c, "pattern": pre + n} for n, c in NETCLASS.items() if c != "Default" for pre in ("/", "")]
    patterns.append({"netclass": "AC", "pattern": "unconnected-(K*"})  # relay NC contacts sit at mains potential
    pro.setdefault("meta", {"filename": "wallbox-2ch-1L.kicad_pro", "version": 3})
    pro["net_settings"] = {"classes": classes, "meta": {"version": 5}, "net_colors": None,
                           "netclass_assignments": None, "netclass_patterns": patterns}
    with open(PRO, "w", encoding="utf8", newline="\n") as f:
        json.dump(pro, f, indent=2)


if __name__ == "__main__":
    main()
