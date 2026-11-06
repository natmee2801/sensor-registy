"""design.py -> wallbox-2ch.kicad_sch (+ .kicad_pro, sym/fp lib tables if missing).

Readable layout: four framed blocks (AC input + PSU, relay drivers, MCU,
connectors). Inside the AC and relay blocks parts are wired with real wires;
power nets use the standard +5V / GND / +3V3 symbols; signals that cross
blocks use net labels. Any connected pin the layout below does not handle
explicitly falls back to a stub + power symbol / label, and check_parity.py
proves the result equals design.NETS.

Run from hardware/wallbox-2ch: $KPY -I scripts/gen_sch.py
"""
import json
import math
import os
import subprocess
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import COMPONENTS, NETS
from sexp import parse, dump, s, q, find, first

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KSYM = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "share", "kicad", "symbols")
PROJECT = "wallbox-2ch"
STUB = 2.54
NS = uuid.UUID("6a3c3b8e-2b51-4f7e-9b1e-0c0de0000001")
POWER = {"+5V": "power:+5V", "GND": "power:GND", "+3V3": "power:+3V3"}


def uid(*parts):
    """Deterministic UUIDs so regenerating gives a stable diff."""
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


ROOT_UUID = uid("root")
R2 = lambda v: round(v, 2)  # noqa: E731

# ref: (x, y, rotation, mirror_y)
PLACE = {
    # 1 · AC input + PSU
    "J1": (22.86, 50.8, 0, True), "F1": (43.18, 50.8, 90, False), "RV1": (55.88, 58.42, 0, False),
    "PS1": (78.74, 53.34, 0, False), "C1": (99.06, 58.42, 0, False), "J2": (22.86, 78.74, 0, True),
    # 2 · relay drivers (ch2 = ch1 shifted 80 mm)
    "K1": (50.8, 114.3, 0, False), "D1": (35.56, 114.3, 270, False), "Q1": (43.18, 134.62, 0, False),
    "R1": (30.48, 134.62, 90, False), "R3": (35.56, 140.97, 0, False),
    "K2": (130.81, 114.3, 0, False), "D2": (115.57, 114.3, 270, False), "Q2": (123.19, 134.62, 0, False),
    "R2": (110.49, 134.62, 90, False), "R4": (115.57, 140.97, 0, False),
    # 3 · MCU
    "U1": (233.68, 124.46, 0, False),
    # 4 · connectors
    "J4": (335.28, 111.76, 0, False), "J5": (335.28, 137.16, 0, False), "R5": (312.42, 137.16, 0, False),
    "H1": (322.58, 177.8, 0, False), "H2": (337.82, 177.8, 0, False),
}

_lib_cache = {}


def lib_symbol(lib_id):
    """Return flattened symbol node named `lib_id` (extends resolved)."""
    lib, name = lib_id.split(":")
    if lib not in _lib_cache:
        path = os.path.join(ROOT, "lib", "wallbox.kicad_sym") if lib == "wallbox" else os.path.join(KSYM, lib + ".kicad_sym")
        _lib_cache[lib] = {s(x[1]): x for x in find(parse(open(path, encoding="utf8").read()), "symbol")}
    node = list(_lib_cache[lib][name])
    ext = first(node, "extends")
    if ext:
        pname = s(ext[1])
        parent = lib_symbol(f"{lib}:{pname}")
        node = [x for x in node if not (isinstance(x, list) and x and x[0] == "extends")]
        have = {x[0] for x in node if isinstance(x, list)}
        for x in parent[2:]:
            if not isinstance(x, list):
                continue
            if x[0] == "symbol":
                sub = list(x)
                sub[1] = q(s(sub[1]).replace(pname, name, 1))
                node.append(sub)
            elif x[0] in ("pin_names", "pin_numbers") and x[0] not in have:
                node.append(x)
    node[1] = q(lib_id)
    return node


def lib_pins(symnode):
    out = []
    for sub in find(symnode, "symbol"):
        for p in find(sub, "pin"):
            at = first(p, "at")
            out.append((s(first(p, "number")[1]), float(at[1]), float(at[2]), int(float(at[3]))))
    return out


class Sheet:
    def __init__(self):
        self.libs, self.items, self.segs, self.pins = {}, [], [], {}
        self.handled, self.n_pwr = set(), 0

    # ---- symbols
    def place(self, ref, lib_id, value, footprint, x, y, rot=0, mirror=False, dnp=False, datasheet="", hide_ref=False):
        node = lib_symbol(lib_id)
        self.libs[lib_id] = node
        a = math.radians(rot)
        for num, px, py, ang in lib_pins(node):
            if mirror:
                px, ang = -px, (180 - ang) % 360
            rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
            d = (ang + rot) % 360
            # outward = away from the body; screen y points down
            out = (-round(math.cos(math.radians(d))), round(math.sin(math.radians(d))))
            self.pins[(ref, num)] = ((R2(x + rx), R2(y - ry)), out)
        hide = hide_ref or ref.startswith("#")
        inst = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x:.2f}", f"{y:.2f}", str(rot)]]
        if mirror:
            inst.append(["mirror", "y"])
        flag = lambda key: (first(node, key) or [key, "yes"])[1]  # noqa: E731  library default
        inst += [["unit", "1"], ["exclude_from_sim", "no"], ["in_bom", "no" if ref.startswith("#") else flag("in_bom")],
                 ["on_board", "no" if ref.startswith("#") else flag("on_board")], ["dnp", "yes" if dnp else "no"],
                 ["uuid", q(uid("sym", ref))],
                 self._lib_prop(node, "Reference", ref, x, y, rot, mirror, hide),
                 self._lib_prop(node, "Value", value, x, y, rot, mirror, ref.startswith("#") and not ref.startswith("#PWR")),
                 self._prop("Footprint", footprint, x, y, True),
                 self._prop("Datasheet", datasheet, x, y, True)]
        for num, *_ in lib_pins(node):
            inst.append(["pin", q(num), ["uuid", q(uid("pin", ref, num))]])
        inst.append(["instances", ["project", q(PROJECT), ["path", q("/" + ROOT_UUID), ["reference", q(ref)], ["unit", "1"]]]])
        self.items.append(inst)

    @staticmethod
    def _lib_prop(node, name, value, x, y, rot, mirror, hide):
        """Property placed where the library symbol puts it, transformed like the pins."""
        lp = next(p for p in find(node, "property") if s(p[1]) == name)
        at = first(lp, "at")
        px, py, pa = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0.0
        if mirror:
            px = -px
        a = math.radians(rot)
        rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
        ang = (pa + rot) % 180  # keep text readable (0 or 90)
        eff = first(lp, "effects")
        just = first(eff, "justify") if eff else None
        node_ = ["property", q(name), q(value), ["at", f"{x + rx:.2f}", f"{y - ry:.2f}", f"{ang:g}"]]
        if hide:
            node_.append(["hide", "yes"])
        e = ["effects", ["font", ["size", "1.27", "1.27"]]]
        if just and not mirror and rot in (0, 180):
            e.append(just)
        node_.append(e)
        return node_

    @staticmethod
    def _prop(name, value, x, y, hide):
        node = ["property", q(name), q(value), ["at", f"{x:.2f}", f"{y:.2f}", "0"]]
        if hide:
            node.append(["hide", "yes"])
        node.append(["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left"]])
        return node

    def P(self, ref, num):
        self.handled.add((ref, num))
        return self.pins[(ref, num)][0]

    # ---- drawing
    def wire(self, *pts):
        pts = [p if isinstance(p, tuple) else p for p in pts]
        for a, b in zip(pts, pts[1:]):
            assert a[0] == b[0] or a[1] == b[1], f"wire not orthogonal {a}->{b}"
            self.segs.append(((R2(a[0]), R2(a[1])), (R2(b[0]), R2(b[1]))))

    def power(self, kind, at, out=(0, -1)):
        """Power symbol whose pin sits at `at`, graphic pointing along `out`."""
        self.n_pwr += 1
        ref = f"#PWR{self.n_pwr:02d}"
        up = kind != "GND"
        # rotation (CCW) that turns the symbol's default graphic direction into `out`
        default = (0, -1) if up else (0, 1)
        rot = {(0, -1): {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270},
               (0, 1): {(0, 1): 0, (1, 0): 90, (0, -1): 180, (-1, 0): 270}}[default][out]
        self.place(ref, POWER[kind], kind, "", at[0], at[1], rot)
        self.handled.add((ref, "1"))

    def flag(self, at, out=(0, -1), n=[0]):
        n[0] += 1
        rot = {(0, -1): 0, (-1, 0): 90, (0, 1): 180, (1, 0): 270}[out]
        self.place(f"#FLG{n[0]:02d}", "power:PWR_FLAG", "PWR_FLAG", "", at[0], at[1], rot)
        self.handled.add((f"#FLG{n[0]:02d}", "1"))

    def label(self, name, at, out):
        dx, dy = out
        ang, just = {(-1, 0): (180, "right"), (1, 0): (0, "left"), (0, -1): (90, "left"), (0, 1): (270, "right")}[out]
        self.items.append(["label", q(name), ["at", f"{at[0]:.2f}", f"{at[1]:.2f}", str(ang)],
                           ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just, "bottom"]],
                           ["uuid", q(uid("label", name, at))]])

    def stub_label(self, ref, num, name, length=STUB):
        (x, y), (dx, dy) = self.pins[(ref, num)]
        self.handled.add((ref, num))
        end = (R2(x + dx * length), R2(y + dy * length))
        self.wire((x, y), end)
        self.label(name, end, (dx, dy))

    def stub_power(self, ref, num, kind, length=STUB):
        (x, y), (dx, dy) = self.pins[(ref, num)]
        self.handled.add((ref, num))
        end = (R2(x + dx * length), R2(y + dy * length))
        self.wire((x, y), end)
        self.power(kind, end, (dx, dy))

    def text(self, body, x, y, size=1.27, bold=False):
        font = ["font", ["size", str(size), str(size)]] + ([["bold", "yes"]] if bold else [])
        self.items.append(["text", q(body), ["exclude_from_sim", "no"], ["at", f"{x:.2f}", f"{y:.2f}", "0"],
                           ["effects", font, ["justify", "left", "bottom"]], ["uuid", q(uid("text", body[:40], x, y))]])

    def frame(self, x0, y0, x1, y1, title):
        self.items.append(["rectangle", ["start", f"{x0:.2f}", f"{y0:.2f}"], ["end", f"{x1:.2f}", f"{y1:.2f}"],
                           ["stroke", ["width", "0.3"], ["type", "dash"]], ["fill", ["type", "none"]],
                           ["uuid", q(uid("frame", title))]])
        self.text(title, x0 + 2.0, y0 + 4.5, 2.0, bold=True)

    # ---- finish: split T-junctions, add junction dots, emit wires
    def finalize(self):
        segs = list(self.segs)
        points = {p for seg in segs for p in seg} | {p for (p, _) in self.pins.values()}
        changed = True
        while changed:
            changed = False
            for i, (a, b) in enumerate(segs):
                for p in points:
                    if p in (a, b):
                        continue
                    inside = (a[0] == b[0] == p[0] and min(a[1], b[1]) < p[1] < max(a[1], b[1])) or \
                             (a[1] == b[1] == p[1] and min(a[0], b[0]) < p[0] < max(a[0], b[0]))
                    if inside and any(p in s_ for s_ in segs[:i] + segs[i + 1:]):
                        segs[i:i + 1] = [(a, p), (p, b)]
                        changed = True
                        break
                if changed:
                    break
        degree = {}
        for a, b in segs:
            for p in (a, b):
                degree[p] = degree.get(p, 0) + 1
        for (p, _) in self.pins.values():
            if p in degree:
                degree[p] += 1
        for p, d in degree.items():
            if d >= 3:
                self.items.append(["junction", ["at", f"{p[0]:.2f}", f"{p[1]:.2f}"], ["diameter", "0"],
                                   ["color", "0", "0", "0", "0"], ["uuid", q(uid("junction", p))]])
        for a, b in segs:
            self.items.append(["wire", ["pts", ["xy", f"{a[0]:.2f}", f"{a[1]:.2f}"], ["xy", f"{b[0]:.2f}", f"{b[1]:.2f}"]],
                               ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid("wire", a, b))]])


def build():
    sh = Sheet()
    pin_net = {m: n for n, members in NETS.items() for m in members}
    for c in COMPONENTS:
        x, y, rot, mir = PLACE[c.ref]
        sh.place(c.ref, c.lib_id, c.value, c.footprint, x, y, rot, mir, c.dnp, c.datasheet)
    P = sh.P

    # ---------------- 1 · AC input + PSU
    sh.frame(15.24, 33.02, 116.84, 91.44, "1 · AC 220V input → fuse → MOV → HLK-PM01 (5V)")
    jl, jn = P("J1", "1"), P("J1", "2")
    f1a, f1b = P("F1", "1"), P("F1", "2")
    rv1, rv2 = P("RV1", "1"), P("RV1", "2")
    psl, psn, psm, psp = P("PS1", "1"), P("PS1", "2"), P("PS1", "3"), P("PS1", "4")
    c1p, c1m = P("C1", "1"), P("C1", "2")
    sh.wire(jl, f1a)
    sh.wire((33.02, jl[1]), (33.02, 45.72))
    sh.label("AC_L", (33.02, 45.72), (0, -1))                 # to relay COM pins
    sh.wire(f1b, psl)
    sh.wire((rv1[0], f1b[1]), rv1)
    sh.wire((60.96, f1b[1]), (60.96, 45.72))
    sh.flag((60.96, 45.72))
    sh.label("AC_L_F", (52.07, f1b[1]), (1, 0))
    sh.wire(jn, (30.48, jn[1]), (30.48, 66.04), (64.77, 66.04), (64.77, psn[1]), psn)
    sh.wire(rv2, (rv2[0], 66.04))
    sh.wire((30.48, 66.04), (30.48, 71.12))
    sh.label("AC_N", (30.48, 71.12), (0, 1))                  # lamp neutral on J2
    sh.wire((45.72, 66.04), (45.72, 71.12))
    sh.flag((45.72, 71.12), (0, 1))
    sh.wire(psp, (104.14, psp[1]))
    sh.power("+5V", (104.14, psp[1]))
    sh.wire((c1p[0], psp[1]), c1p)
    sh.wire(psm, (93.98, psm[1]), (93.98, 66.04), (c1m[0], 66.04), c1m)
    sh.power("GND", (93.98, 66.04), (0, 1))
    for i, net in ((1, "AC_N"), (2, "LAMP1"), (3, "LAMP2")):
        sh.stub_label("J2", str(i), net)
    sh.text("J1 = mains in (L, N)   J2 = lamps (N, L1, L2)", 17.78, 87.63)
    sh.text("F1 protects the PSU branch only; lamp current flows COM → NO (house breaker).", 40.64, 76.2)
    sh.text("MOV across L/N after the fuse.  C1 = bulk cap on 5V.", 40.64, 80.01)

    # ---------------- 2 · relay drivers
    sh.frame(15.24, 93.98, 177.8, 160.02, "2 · Relay drivers — HIGH on D1 / D6 = relay ON")
    for k, d, q_, rb, rpd, sig, lamp in (("K1", "D1", "Q1", "R1", "R3", "RLY1_IN", "LAMP1"),
                                         ("K2", "D2", "Q2", "R2", "R4", "RLY2_IN", "LAMP2")):
        cp, cm = P(k, "5"), P(k, "2")          # coil + / coil -
        com, no = P(k, "1"), P(k, "3")
        dk, da = P(d, "1"), P(d, "2")
        qe, qb, qc = P(q_, "1"), P(q_, "2"), P(q_, "3")
        rin, rbase = P(rb, "1"), P(rb, "2")
        pd1, pd2 = P(rpd, "1"), P(rpd, "2")
        top, mid = cp[1] - 5.08, cm[1] + 2.54
        sh.wire((cp[0], top), cp)
        sh.power("+5V", (cp[0], top))
        sh.wire(dk, (dk[0], cp[1] - 2.54), (cp[0], cp[1] - 2.54))
        sh.wire(da, (da[0], mid), (cm[0], mid))
        sh.wire(cm, qc)
        sh.label(f"{k}_COIL", (cm[0], mid), (1, 0))
        sh.wire(qe, (qe[0], qe[1] + 2.54))
        sh.power("GND", (qe[0], qe[1] + 2.54), (0, 1))
        sh.wire(rbase, qb)
        sh.wire(pd1, (pd1[0], qb[1]))
        sh.label(f"{q_}_B", (pd1[0], qb[1]), (0, -1))
        sh.wire(pd2, (pd2[0], pd2[1] + 2.54))
        sh.power("GND", (pd2[0], pd2[1] + 2.54), (0, 1))
        sh.wire(rin, (rin[0] - 2.54, rin[1]))
        sh.label(sig, (rin[0] - 2.54, rin[1]), (-1, 0))
        sh.wire(com, (com[0], com[1] + 5.08))
        sh.label("AC_L", (com[0], com[1] + 5.08), (0, 1))
        sh.wire(no, (no[0], no[1] - 5.08))
        sh.label(lamp, (no[0], no[1] - 5.08), (0, -1))
        sh.handled.add((k, "4"))  # NC: no_connect below
    sh.text("R3/R4 (10k) hold the base low while the GPIO floats at boot → relay stays off.", 17.78, 154.94)
    sh.text("D1/D2 clamp the coil's turn-off spike.  Contacts: COM = mains L, NO = lamp.", 17.78, 158.75)

    # ---------------- 3 · MCU
    sh.frame(185.42, 93.98, 280.67, 160.02, "3 · NodeMCU v2 (ESP8266) — plugs into 2× 1×15 sockets")
    sh.text("D1/D6 relays · D5/D7 VC-02 UART · D2/D3 OLED I2C · D4 = on-board LED (keep free)", 187.96, 157.48)

    # ---------------- 4 · connectors
    sh.frame(287.02, 93.98, 370.84, 160.02, "4 · VC-02 voice + OLED display")
    sh.text("J4: VC-02-Kit (5V). VC-02 TX → D7, VC-02 RX ← D5", 289.56, 101.6)
    sh.text("J5: OLED socket — check module pin order = GND VCC SCL SDA", 289.56, 125.73)
    sh.text("R5: SCL pull-up, fit only if the OLED has none (DNP)", 289.56, 154.94)

    # PWR_FLAG for the 3V3 rail (driven by the NodeMCU's own regulator)
    sh.flag((302.26, 147.32))
    sh.wire((302.26, 147.32), (302.26, 149.86), (304.8, 149.86))
    sh.power("+3V3", (304.8, 149.86), (1, 0))

    # ---------------- fallback for everything not wired explicitly
    for key, ((x, y), out) in sorted(sh.pins.items()):
        if key in sh.handled or key[0].startswith("#"):
            continue
        net = pin_net.get(key)
        if net is None:
            continue
        if net in POWER:
            sh.stub_power(key[0], key[1], net)
        else:
            sh.stub_label(key[0], key[1], net)
    # no_connect on every pin that has no net
    for key, ((x, y), out) in sorted(sh.pins.items()):
        if key[0].startswith("#") or pin_net.get(key) is not None:
            continue
        sh.items.append(["no_connect", ["at", f"{x:.2f}", f"{y:.2f}"], ["uuid", q(uid("nc", *key))]])

    sh.text("wallbox-2ch — 220V wall-box light controller (2 relays, NodeMCU v2)", 15.24, 22.86, 3.0, bold=True)
    sh.text("DANGER: mains voltage. Unplug AC before connecting USB.  Datasheets: select a part and press D.", 15.24, 27.94, 1.8)
    sh.finalize()
    return sh


def main():
    sh = build()
    sch = ["kicad_sch", ["version", "20250610"], ["generator", q("wallbox_gen_sch")],
           ["generator_version", q("10.0")], ["uuid", q(ROOT_UUID)], ["paper", q("A3")],
           ["title_block", ["title", q("wallbox-2ch")], ["date", q("2026-11-06")], ["rev", q("B")]],
           ["lib_symbols"] + list(sh.libs.values())] + sh.items + \
          [["sheet_instances", ["path", q("/"), ["page", q("1")]]], ["embedded_fonts", "no"]]
    with open(os.path.join(ROOT, PROJECT + ".kicad_sch"), "w", encoding="utf8", newline="\n") as f:
        f.write(dump(sch) + "\n")

    tables = {
        "sym-lib-table": '(sym_lib_table\n\t(version 7)\n\t(lib (name "wallbox")(type "KiCad")(uri "${KIPRJMOD}/lib/wallbox.kicad_sym")(options "")(descr "wallbox-2ch project symbols"))\n)\n',
        "fp-lib-table": '(fp_lib_table\n\t(version 7)\n\t(lib (name "wallbox")(type "KiCad")(uri "${KIPRJMOD}/lib/wallbox.pretty")(options "")(descr "wallbox-2ch project footprints"))\n)\n',
    }
    for name, body in tables.items():
        with open(os.path.join(ROOT, name), "w", encoding="utf8", newline="\n") as f:
            f.write(body)
    pro = os.path.join(ROOT, PROJECT + ".kicad_pro")
    if not os.path.exists(pro):
        with open(pro, "w", encoding="utf8", newline="\n") as f:
            json.dump({"meta": {"filename": PROJECT + ".kicad_pro", "version": 3},
                       "sheets": [[ROOT_UUID, "Root"]]}, f, indent=2)
    # normalise to the installed KiCad's native format (avoids the "older version" banner in the GUI)
    kcli = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
    subprocess.run([kcli, "sch", "upgrade", "--force", os.path.join(ROOT, PROJECT + ".kicad_sch")],
                   check=True, capture_output=True)
    print("schematic written")


if __name__ == "__main__":
    main()
