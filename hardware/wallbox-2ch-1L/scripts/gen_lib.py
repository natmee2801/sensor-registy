"""Generate the project library: NodeMCU v2 symbol + footprint.

Run from hardware/wallbox-2ch-1L: $KPY -I scripts/gen_lib.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import U1_PIN_NAMES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "(effects (font (size 1.27 1.27)))"
HIDE = "(effects (font (size 1.27 1.27)) (hide yes))"

# --- symbol: pins 1-15 left (top->bottom), 16-30 right (top->bottom), all passive
W, PITCH = 12.7, 2.54
top = 7 * PITCH  # pin 1 / 16 y
pins = []
for i, name in enumerate(U1_PIN_NAMES):
    n = i + 1
    row = i % 15
    y = top - row * PITCH
    if n <= 15:
        x, ang = -W - 2.54, 0
    else:
        x, ang = W + 2.54, 180
    pins.append(f'      (pin passive line (at {x:.2f} {y:.2f} {ang}) (length 2.54)\n'
                f'        (name "{name}" {FONT}) (number "{n}" {FONT}))')
body_h = top + PITCH
sym = f"""(kicad_symbol_lib (version 20251024) (generator "wallbox_gen_lib")
  (symbol "NodeMCU_v2" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "U" (at 0 {body_h + 2.54:.2f} 0) {FONT})
    (property "Value" "NodeMCU_v2" (at 0 {-body_h - 2.54:.2f} 0) {FONT})
    (property "Footprint" "wallbox:NodeMCU_v2_Amica" (at 0 0 0) {HIDE})
    (property "Datasheet" "" (at 0 0 0) {HIDE})
    (property "Description" "NodeMCU v2 (Amica, ESP8266) devkit, 0.9in row spacing, plugs into 2x 1x15 sockets" (at 0 0 0) {HIDE})
    (symbol "NodeMCU_v2_0_1"
      (rectangle (start {-W:.2f} {body_h:.2f}) (end {W:.2f} {-body_h:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))
    )
    (symbol "NodeMCU_v2_1_1"
{chr(10).join(pins)}
    )
  )
)
"""
with open(os.path.join(ROOT, "lib", "wallbox.kicad_sym"), "w", encoding="utf8", newline="\n") as f:
    f.write(sym)

# --- footprint: two 1x15 rows 22.86 mm apart, antenna toward -y
ROW_DX, N = 22.86, 15
pads = []
for i in range(30):
    n = i + 1
    x = 0 if n <= 15 else ROW_DX
    y = (i % 15) * PITCH
    shape = "rect" if n == 1 else "circle"
    pads.append(f'  (pad "{n}" thru_hole {shape} (at {x:.2f} {y:.2f}) (size 1.7 1.7) (drill 1.0) '
                f'(layers "*.Cu" "*.Mask"))')
x0, x1 = ROW_DX / 2 - 13.0, ROW_DX / 2 + 13.0          # 26 mm wide module
y0, y1 = (N - 1) * PITCH / 2 - 24.0, (N - 1) * PITCH / 2 + 24.0  # 48 mm long module
c = 0.25
fp = f"""(footprint "NodeMCU_v2_Amica" (version 20251024) (generator "wallbox_gen_lib") (layer "F.Cu")
  (descr "NodeMCU v2 Amica (ESP8266) 26x48mm, 2x15 pins, 0.9in row spacing, on 2x 1x15 female sockets; courtyard = sockets, module body (silk/fab) sits ~8.5 mm above the board")
  (attr through_hole)
  (jumper_pad_groups ("10" "14" "22" "29") ("11" "21" "30"))
  (property "Reference" "REF**" (at {ROW_DX / 2:.2f} {y0 - 1.5:.2f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "NodeMCU_v2_Amica" (at {ROW_DX / 2:.2f} {y1 + 1.5:.2f} 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start {x0:.2f} {y0:.2f}) (end {x1:.2f} {y1:.2f}) (stroke (width 0.12) (type solid)) (fill no) (layer "F.SilkS"))
  (fp_rect (start {x0:.2f} {y0:.2f}) (end {x1:.2f} {y1:.2f}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
  (fp_rect (start {-1.27 - c:.2f} {-1.27 - c:.2f}) (end {1.27 + c:.2f} {(N - 1) * PITCH + 1.27 + c:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  (fp_rect (start {ROW_DX - 1.27 - c:.2f} {-1.27 - c:.2f}) (end {ROW_DX + 1.27 + c:.2f} {(N - 1) * PITCH + 1.27 + c:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  (fp_text user "ANTENNA" (at {ROW_DX / 2:.2f} {y0 + 3:.2f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (fp_text user "USB" (at {ROW_DX / 2:.2f} {y1 - 2:.2f} 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
{chr(10).join(pads)}
)
"""
os.makedirs(os.path.join(ROOT, "lib", "wallbox.pretty"), exist_ok=True)
with open(os.path.join(ROOT, "lib", "wallbox.pretty", "NodeMCU_v2_Amica.kicad_mod"), "w", encoding="utf8", newline="\n") as f:
    f.write(fp)
# --- footprint: 0.96" SSD1306 I2C OLED module plugged into a 1x4 female header, face up.
# Module PCB 27.3 x 27.8 mm, header along its top edge (1.5 mm in), pins GND VCC SCL SDA.
# Courtyard covers the whole module so nothing tall is placed underneath it.
OPAD = []
for i, name in enumerate(("GND", "VCC", "SCL", "SDA")):
    shape = "rect" if i == 0 else "circle"
    OPAD.append(f'  (pad "{i + 1}" thru_hole {shape} (at {i * PITCH:.2f} 0) (size 1.7 1.7) (drill 1.0) (layers "*.Cu" "*.Mask"))')
cx = 1.5 * PITCH
mx0, mx1, my0, my1 = cx - 13.65, cx + 13.65, -1.5, 26.3
oled = f"""(footprint "OLED_SSD1306_0.96_I2C_Socket" (version 20251024) (generator "wallbox_gen_lib") (layer "F.Cu")
  (descr "0.96in 128x64 SSD1306 I2C OLED module (27.3x27.8 mm) on a 1x4 2.54 mm female header, pin order GND VCC SCL SDA")
  (attr through_hole)
  (property "Reference" "REF**" (at {cx:.2f} -3 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))
  (property "Value" "OLED_0.96" (at {cx:.2f} {my1 + 1.5:.2f} 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))
  (fp_rect (start {mx0:.2f} {my0:.2f}) (end {mx1:.2f} {my1:.2f}) (stroke (width 0.12) (type solid)) (fill no) (layer "F.SilkS"))
  (fp_rect (start {mx0 + 1:.2f} {my0 + 4.5:.2f}) (end {mx1 - 1:.2f} {my1 - 4:.2f}) (stroke (width 0.12) (type solid)) (fill no) (layer "F.SilkS"))
  (fp_rect (start {mx0:.2f} {my0:.2f}) (end {mx1:.2f} {my1:.2f}) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
  (fp_rect (start {mx0 - c:.2f} {my0 - c:.2f}) (end {mx1 + c:.2f} {my1 + c:.2f}) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  (fp_text user "OLED 0.96" (at {cx:.2f} {(my0 + my1) / 2:.2f} 0) (layer "F.SilkS") (effects (font (size 1.5 1.5) (thickness 0.2))))
{chr(10).join(OPAD)}
)
"""
with open(os.path.join(ROOT, "lib", "wallbox.pretty", "OLED_SSD1306_0.96_I2C_Socket.kicad_mod"), "w", encoding="utf8", newline="\n") as f:
    f.write(oled)

# --- wire jumper (single-sided board): symbol has one pin, footprint two pads both "1"
#     with duplicate_pad_numbers_are_jumpers, so KiCad knows the wire bridges them.
JSYM = f"""  (symbol "WireJumper" (pin_numbers (hide yes)) (pin_names (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "W" (at 0 2.54 0) {FONT})
    (property "Value" "WireJumper" (at 0 -2.54 0) {FONT})
    (property "Footprint" "wallbox:WireJumper_P10.16mm" (at 0 0 0) {HIDE})
    (property "Datasheet" "" (at 0 0 0) {HIDE})
    (property "Description" "Wire link on the component side of a single-sided board (bridges the same net over other tracks)" (at 0 0 0) {HIDE})
    (symbol "WireJumper_0_1"
      (arc (start -1.27 0) (mid 0 1.27) (end 1.27 0) (stroke (width 0.254) (type default)) (fill (type none)))
    )
    (symbol "WireJumper_1_1"
      (pin passive line (at -3.81 0 0) (length 2.54) (name "~" {FONT}) (number "1" {FONT}))
    )
  )
"""
p_sym = os.path.join(ROOT, "lib", "wallbox.kicad_sym")
txt = open(p_sym, encoding="utf8").read().rstrip()
assert txt.endswith(")")
with open(p_sym, "w", encoding="utf8", newline="\n") as f:
    f.write(txt[:-1] + JSYM + ")\n")
for span in (5.08, 7.62, 10.16, 12.70):
    name = f"WireJumper_P{span:.2f}mm"
    pad = 1.6 if span < 7 else 2.0
    jfp = f"""(footprint "{name}" (version 20251024) (generator "wallbox_gen_lib") (layer "F.Cu")
  (descr "Wire link, {span} mm pad spacing, for single-sided boards")
  (duplicate_pad_numbers_are_jumpers yes)
  (attr through_hole)
  (property "Reference" "REF**" (at {span / 2:.2f} -1.6 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (property "Value" "{name}" (at {span / 2:.2f} 1.6 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
  (fp_line (start 0 0) (end {span:.2f} 0) (stroke (width 0.3) (type solid)) (layer "F.SilkS"))
  (fp_circle (center 0 0) (end {pad / 2 + 0.25:.2f} 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  (fp_circle (center {span:.2f} 0) (end {span + pad / 2 + 0.25:.2f} 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
  (pad "1" thru_hole circle (at 0 0) (size {pad} {pad}) (drill 0.8) (layers "*.Cu" "*.Mask"))
  (pad "1" thru_hole circle (at {span:.2f} 0) (size {pad} {pad}) (drill 0.8) (layers "*.Cu" "*.Mask"))
)
"""
    with open(os.path.join(ROOT, "lib", "wallbox.pretty", name + ".kicad_mod"), "w", encoding="utf8", newline="\n") as f:
        f.write(jfp)

# normalise both libraries to the installed KiCad's native format
import subprocess  # noqa: E402
KCLI = os.path.join(os.environ["LOCALAPPDATA"], "Programs", "KiCad", "10.0", "bin", "kicad-cli.exe")
subprocess.run([KCLI, "sym", "upgrade", "--force", os.path.join(ROOT, "lib", "wallbox.kicad_sym")], check=True, capture_output=True)
subprocess.run([KCLI, "fp", "upgrade", "--force", os.path.join(ROOT, "lib", "wallbox.pretty")], check=True, capture_output=True)
print("lib written")
