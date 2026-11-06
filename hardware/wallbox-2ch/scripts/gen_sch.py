"""design.py -> wallbox-2ch.kicad_sch (+ .kicad_pro, sym/fp lib tables if missing).

Every pin gets a short wire stub and a local label named after its net, so
connectivity comes only from design.NETS. Unused pins get no_connect.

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


def uid(*parts):
    """Deterministic UUIDs so regenerating gives a stable diff."""
    return str(uuid.uuid5(NS, "/".join(str(p) for p in parts)))


ROOT_UUID = uid("root")

# Schematic placement (mm, A3 sheet). Blocks: AC/PSU top-left, relays bottom, MCU right.
PLACE = {
    "J1": (30.48, 60.96), "F1": (60.96, 50.8), "RV1": (83.82, 66.04), "PS1": (121.92, 60.96),
    "C1": (157.48, 60.96), "J2": (30.48, 101.6),
    "K1": (50.8, 152.4), "D1": (25.4, 152.4), "Q1": (76.2, 182.88), "R1": (55.88, 190.5), "R3": (88.9, 205.74),
    "K2": (139.7, 152.4), "D2": (114.3, 152.4), "Q2": (165.1, 182.88), "R2": (144.78, 190.5), "R4": (177.8, 205.74),
    "U1": (281.94, 111.76), "J4": (360.68, 76.2), "J5": (360.68, 127.0), "R5": (342.9, 152.4),
    "H1": (360.68, 228.6), "H2": (381.0, 228.6),
}
# +5V / GND are already driven by PS1's power_out pins, so no flags there.
FLAGS = {"#FLG01": ("AC_L_F", (99.06, 30.48)), "#FLG02": ("AC_N", (114.3, 30.48)),
         "#FLG03": ("AC_L", (45.72, 30.48))}

_lib_cache = {}


def lib_symbol(lib_id):
    """Return flattened symbol node named `lib_id` (extends resolved)."""
    lib, name = lib_id.split(":")
    if lib not in _lib_cache:
        path = os.path.join(ROOT, "lib", "wallbox.kicad_sym") if lib == "wallbox" else os.path.join(KSYM, lib + ".kicad_sym")
        _lib_cache[lib] = {s(x[1]): x for x in find(parse(open(path, encoding="utf8").read()), "symbol")}
    syms = _lib_cache[lib]
    node = [x for x in syms[name]]
    ext = first(node, "extends")
    if ext:
        parent = lib_symbol(f"{lib}:{s(ext[1])}")
        pname = s(ext[1])
        node = [x for x in node if not (isinstance(x, list) and x and x[0] == "extends")]
        have = {x[0] for x in node if isinstance(x, list)}
        for x in parent[2:]:
            if not isinstance(x, list):
                continue
            if x[0] == "symbol":
                sub = list(x)
                sub[1] = q(s(sub[1]).replace(pname.split(":")[-1], name, 1))
                node.append(sub)
            elif x[0] in ("pin_names", "pin_numbers") and x[0] not in have:
                node.append(x)
    node = list(node)
    node[1] = q(lib_id)
    return node


def pins_of(symnode):
    """[(number, x, y, angle)] in library coords (y up)."""
    out = []
    for sub in find(symbol_node_plain(symnode), "symbol"):
        for p in find(sub, "pin"):
            at = first(p, "at")
            out.append((s(first(p, "number")[1]), float(at[1]), float(at[2]), int(float(at[3]))))
    return out


def symbol_node_plain(n):
    return n


def prop(name, value, x, y, hide=False):
    node = ["property", q(name), q(value), ["at", f"{x:.2f}", f"{y:.2f}", "0"]]
    if hide:
        node.append(["hide", "yes"])
    node.append(["effects", ["font", ["size", "1.27", "1.27"]]])
    return node


def lib_flag(symnode, key, default="yes"):
    f = first(symnode, key)
    return f[1] if f else default


def instance(ref, lib_id, value, footprint, x, y, symnode, dnp=False):
    node = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x:.2f}", f"{y:.2f}", "0"], ["unit", "1"],
            ["exclude_from_sim", "no"], ["in_bom", lib_flag(symnode, "in_bom")],
            ["on_board", lib_flag(symnode, "on_board")], ["dnp", "yes" if dnp else "no"],
            ["uuid", q(uid("sym", ref))],
            prop("Reference", ref, x + 2.54, y - 10.16, hide=ref.startswith("#")),
            prop("Value", value, x + 2.54, y + 10.16, hide=ref.startswith("#")),
            prop("Footprint", footprint, x, y, hide=True),
            prop("Datasheet", "", x, y, hide=True)]
    for num, *_ in pins_of(symnode):
        node.append(["pin", q(num), ["uuid", q(uid("pin", ref, num))]])
    node.append(["instances", ["project", q(PROJECT),
                               ["path", q("/" + ROOT_UUID), ["reference", q(ref)], ["unit", "1"]]]])
    return node


def wire(x1, y1, x2, y2, key):
    return ["wire", ["pts", ["xy", f"{x1:.2f}", f"{y1:.2f}"], ["xy", f"{x2:.2f}", f"{y2:.2f}"]],
            ["stroke", ["width", "0"], ["type", "default"]], ["uuid", q(uid("wire", key))]]


def label(name, x, y, dx, dy, key):
    if dx < 0:
        ang, just = 180, "right"
    elif dx > 0:
        ang, just = 0, "left"
    elif dy < 0:
        ang, just = 90, "left"
    else:
        ang, just = 270, "right"
    return ["label", q(name), ["at", f"{x:.2f}", f"{y:.2f}", str(ang)],
            ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", just, "bottom"]],
            ["uuid", q(uid("label", key))]]


def text(body, x, y, size, key):
    return ["text", q(body), ["exclude_from_sim", "no"], ["at", f"{x:.2f}", f"{y:.2f}", "0"],
            ["effects", ["font", ["size", str(size), str(size)]], ["justify", "left", "bottom"]],
            ["uuid", q(uid("text", key))]]


def connect(ref, symnode, sx, sy, pin_net, items):
    for num, px, py, ang in pins_of(symnode):
        ax, ay = sx + px, sy - py
        net = pin_net.get((ref, num))
        if net is None:
            items.append(["no_connect", ["at", f"{ax:.2f}", f"{ay:.2f}"], ["uuid", q(uid("nc", ref, num))]])
            continue
        # outward = opposite of the pin's direction toward the body (lib y-up -> sch y-down)
        dx = -round(math.cos(math.radians(ang)))
        dy = round(math.sin(math.radians(ang)))
        ex, ey = ax + dx * STUB, ay + dy * STUB
        items.append(wire(ax, ay, ex, ey, f"{ref}.{num}"))
        items.append(label(net, ex, ey, dx, dy, f"{ref}.{num}"))


def main():
    pin_net = {m: n for n, members in NETS.items() for m in members}
    lib_nodes, items = {}, []
    for c in COMPONENTS:
        node = lib_symbol(c.lib_id)
        lib_nodes[c.lib_id] = node
        x, y = PLACE[c.ref]
        items.append(instance(c.ref, c.lib_id, c.value, c.footprint, x, y, node, c.dnp))
        connect(c.ref, node, x, y, pin_net, items)
    flag = lib_symbol("power:PWR_FLAG")
    lib_nodes["power:PWR_FLAG"] = flag
    for ref, (net, (x, y)) in FLAGS.items():
        items.append(instance(ref, "power:PWR_FLAG", "PWR_FLAG", "", x, y, flag))
        connect(ref, flag, x, y, {(ref, "1"): net}, items)

    items.append(text("wallbox-2ch - 220V AC wall-box controller, 2 relays (NodeMCU v2)\n"
                      "DANGER: mains voltage. Disconnect AC before plugging USB into the NodeMCU.\n"
                      "Spec: docs/superpowers/specs/2026-11-06-kicad-wallbox-board-design.md",
                      20.32, 260.0, 2, "title"))
    items.append(text("Relay ch1 (D1 / GPIO5) - HIGH = ON", 20.32, 132.08, 1.5, "ch1"))
    items.append(text("Relay ch2 (D6 / GPIO12) - HIGH = ON", 109.22, 132.08, 1.5, "ch2"))
    items.append(text("AC input + PSU (fuse protects PSU branch only)", 20.32, 22.86, 1.5, "ac"))
    items.append(text("VC-02 kit: J4.3 = VC-02 TX -> D7, J4.4 = VC-02 RX <- D5\n"
                      "OLED SSD1306: SDA = D2, SCL = D3 (R5 pull-up DNP)", 320.04, 60.96, 1.5, "hdr"))

    sch = ["kicad_sch", ["version", "20250610"], ["generator", q("wallbox_gen_sch")],
           ["generator_version", q("10.0")], ["uuid", q(ROOT_UUID)], ["paper", q("A3")],
           ["title_block", ["title", q("wallbox-2ch")], ["date", q("2026-11-06")], ["rev", q("A")]],
           ["lib_symbols"] + list(lib_nodes.values())] + items + \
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
