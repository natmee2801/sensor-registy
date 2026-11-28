"""Every enclosure dimension in one place (mm). Frame: see board.py.

Values marked `# MEASURE` come from datasheets/guesses — measure the real module before printing.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Material:
    clearance: float    # gap board edge <-> wall, and generic fit allowance
    hole_comp: float    # added to every hole diameter (printed holes shrink)
    insert_bore: float  # M3 heat-set insert bore diameter
    shrink: float       # uniform scale applied to exported parts (1.0 = none)


MATERIALS = {
    "petg": Material(clearance=0.3, hole_comp=0.2, insert_bore=4.0, shrink=1.0),
    # flame-retardant final-use materials: calibrate with a test print, these are starting points
    "pc_fr": Material(clearance=0.5, hole_comp=0.3, insert_bore=4.1, shrink=1.006),
    "abs_fr": Material(clearance=0.5, hole_comp=0.3, insert_bore=4.1, shrink=1.007),
}
MATERIAL = "petg"


def material() -> Material:
    return MATERIALS[MATERIAL]


PCB_T = 1.6

# Height of each part's body above the PCB top (from KiCad STEP bboxes; U1/J5 have no model)
PART_HEIGHT = {
    "K1": 15.6, "K2": 15.6,          # SRD relay
    "J1": 8.6, "J2": 8.6,            # MSTBA/2EDG header
    "J6": 10.7,                      # barrel jack
    "J4": 13.0,                      # XH 7.0 + mated plug and cable bend
    "U1": 13.5,                      # MEASURE: 8.5 socket + 1.6 module PCB + ESP-12 shield / USB
    "J5": 11.6,                      # MEASURE: 8.5 header + 1.6 module PCB + glass
    "C1": 6.3, "Q1": 7.3, "Q2": 7.3,
    "D1": 3.2, "D2": 3.2,
    "R1": 2.5, "R2": 2.5, "R3": 2.5, "R4": 2.5, "R5": 2.5,
    "W1": 1.5, "W2": 1.5, "W3": 1.5,
    "H1": 0.0, "H2": 0.0,
}
BELOW_PCB = 2.5                      # pins + solder joints under the PCB bottom

# NodeMCU module (relative to U1 footprint origin = pin 1, KiCad orientation)
U1_ROW_DX = 22.86
U1_USB_DY = 41.78                    # MEASURE: USB end of the module from pin 1 (gen_lib.py y1)
U1_SOCKET_H = 8.5                    # MEASURE: module PCB bottom above our PCB top (11 mm headers exist)
USB_RECEPTACLE = (7.5, 2.8)          # MEASURE: micro-USB receptacle w x h on the module top
USB_PLUG = (11.0, 8.0)               # MEASURE: micro-USB cable overmold w x h (must pass the opening)
LED_OFFSET = (11.43 + 5.0, -3.0)     # MEASURE: ESP-12 blue LED from U1 pin 1 (KiCad x right, y down)

# OLED module (relative to J5 pin 1, KiCad orientation)
OLED_ACTIVE = (-7.0, 9.0, 21.7, 10.9)  # MEASURE: active-area corner from J5 pin1 (KiCad x right, y down), w, h

# VC-02-Kit (sits in the right-hand bay)
VC02_SIZE = (40.0, 30.0, 12.0)       # MEASURE: w, d, h of the kit board incl. parts
VC02_MIC = (20.0, 15.0)              # MEASURE: mic centre from the kit's lower-left corner

# Enclosure
WALL = 2.5
FLOOR = 5.5                          # holds the keyhole: 1.5 lips + 3.0 head channel + 1.0 roof
KEYHOLE_LIP = 1.5
KEYHOLE_CHANNEL = 3.0
STANDOFF_H = 7.0                     # PCB bottom above floor top
LID_T = 2.5
LID_GAP = 2.4                        # tallest part (relay) to lid underside
LID_SEAT_Z = PCB_T + 15.6 + LID_GAP  # = 19.6, top of walls / lid underside
CORNER_COL_D = 8.0                   # external lid-screw columns
STANDOFF_D = 7.0
SUPPORT_D = 4.0
RIB_T = 1.2
KEYHOLE_HEAD_D = 8.5
KEYHOLE_SLOT_W = 4.5
KEYHOLE_SLOT_L = 8.0
VENT_W = 2.0
VENT_L = 15.0
USB_TUNNEL = (13.0, 10.0)            # w x h of the plug tunnel
SPEAKER = False
FINGER = 12.0                        # test-finger diameter: any opening must be narrower than this one way

# Pluggable mains connectors (MSTB 2,5/x-ST-5,08 style plug on the J1/J2 headers)
PLUG_BODY = {"J1": (12.2, 12.5), "J2": (17.3, 12.5)}  # MEASURE: plug body w x h (screw-clamp block)
PLUG_CLEAR = 0.5                     # opening = plug body + this on every side
