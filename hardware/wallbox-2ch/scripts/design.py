"""wallbox-2ch circuit — single source of truth for schematic + PCB generators.

Spec: docs/superpowers/specs/2026-11-06-kicad-wallbox-board-design.md
Pin numbers below were read from the KiCad 10.0.7 standard libraries.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Component:
    ref: str
    lib_id: str
    footprint: str
    value: str
    dnp: bool = False
    datasheet: str = ""   # shown in KiCad (press D on the symbol) and in README
    buy: str = ""         # search keyword for Shopee / Lazada


# Relay:SANYOU_SRD_Form_C pins (footprint Relay_SPDT_SANYOU_SRD_Series_Form_C)
COM, COIL_A, NO, NC, COIL_B = "1", "2", "3", "4", "5"
# Converter_ACDC:HLK-PM01
PS_L, PS_N, PS_VNEG, PS_VPOS = "1", "2", "3", "4"
# Transistor_BJT:S8050 (Q_NPN_EBC)
Q_E, Q_B, Q_C = "1", "2", "3"
# Diode:1N4007
D_K, D_A = "1", "2"

R_FP = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
HDR4_FP = "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical"
RELAY_FP = "Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C"

LCSC = "https://www.lcsc.com/datasheet/"  # LCSC hosts the maker's PDF as C<part-number>.pdf
COMPONENTS = [
    Component("J1", "Connector:Screw_Terminal_01x02",
              "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", "KF301-2P (L,N)",
              datasheet="https://www.lcsc.com/product-detail/C474881.html", buy="KF301-2P 5.08mm terminal"),
    Component("J2", "Connector:Screw_Terminal_01x03",
              "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal", "KF301-3P (N,L1,L2)",
              datasheet="https://www.lcsc.com/product-detail/C474882.html", buy="KF301-3P 5.08mm terminal"),
    Component("F1", "Device:Fuse", "Fuse:Fuseholder_Cylinder-5x20mm_Stelvio-Kontek_PTF78_Horizontal_Open",
              "5x20 glass 500mA T", buy="กระบอกฟิวส์ลงปริ้น 5x20 + ฟิวส์แก้ว 5x20 0.5A"),
    Component("RV1", "Device:Varistor", "Varistor:RV_Disc_D7mm_W3.4mm_P5mm", "07D471K",
              datasheet=LCSC + "C28756.pdf", buy="วาริสเตอร์ 07D471K"),
    Component("PS1", "Converter_ACDC:HLK-PM01", "Converter_ACDC:Converter_ACDC_Hi-Link_HLK-PMxx", "HLK-PM01",
              datasheet=LCSC + "C209903.pdf", buy="HLK-PM01 220V to 5V"),
    Component("C1", "Device:C_Polarized", "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm", "220uF 16V",
              buy="ตัวเก็บประจุ 220uF 16V 6.3x11"),
    Component("U1", "wallbox:NodeMCU_v2", "wallbox:NodeMCU_v2_Amica", "NodeMCU v2 (Amica)",
              datasheet="https://mischianti.org/nodemcu-v2-and-v2-1-high-resolution-pinout-and-specs",
              buy="NodeMCU V2 ESP8266 CP2102 (ตัวแคบ)"),
    Component("K1", "Relay:SANYOU_SRD_Form_C", RELAY_FP, "SRD-05VDC-SL-C",
              datasheet=LCSC + "C35449.pdf", buy="รีเลย์ SRD-05VDC-SL-C"),
    Component("K2", "Relay:SANYOU_SRD_Form_C", RELAY_FP, "SRD-05VDC-SL-C",
              datasheet=LCSC + "C35449.pdf", buy="รีเลย์ SRD-05VDC-SL-C"),
    Component("Q1", "Transistor_BJT:S8050", "Package_TO_SOT_THT:TO-92_Inline_Wide", "S8050",
              datasheet=LCSC + "C2844046.pdf", buy="ทรานซิสเตอร์ S8050 TO-92"),
    Component("Q2", "Transistor_BJT:S8050", "Package_TO_SOT_THT:TO-92_Inline_Wide", "S8050",
              datasheet=LCSC + "C2844046.pdf", buy="ทรานซิสเตอร์ S8050 TO-92"),
    Component("D1", "Diode:1N4007", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "1N4007",
              datasheet="https://www.vishay.com/docs/88503/1n4001.pdf", buy="ไดโอด 1N4007"),
    Component("D2", "Diode:1N4007", "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal", "1N4007",
              datasheet="https://www.vishay.com/docs/88503/1n4001.pdf", buy="ไดโอด 1N4007"),
    Component("R1", "Device:R", R_FP, "1k", buy="ตัวต้านทาน 1k 1/4W"),
    Component("R2", "Device:R", R_FP, "1k", buy="ตัวต้านทาน 1k 1/4W"),
    Component("R3", "Device:R", R_FP, "10k", buy="ตัวต้านทาน 10k 1/4W"),
    Component("R4", "Device:R", R_FP, "10k", buy="ตัวต้านทาน 10k 1/4W"),
    Component("R5", "Device:R", R_FP, "4.7k", dnp=True, buy="ตัวต้านทาน 4.7k 1/4W"),
    Component("J4", "Connector_Generic:Conn_01x04", HDR4_FP, "VC-02-Kit (5V,GND,TX,RX)",
              datasheet="https://docs.ai-thinker.com/en/vc/", buy="VC-02-Kit Ai-Thinker voice"),
    Component("J5", "Connector_Generic:Conn_01x04", "wallbox:OLED_SSD1306_0.96_I2C_Socket", "OLED 0.96 (GND,VCC,SCL,SDA)",
              datasheet="https://docs.circuit.rocks/displays/oled-ssd1306/", buy="OLED 0.96 I2C SSD1306 4 pin"),
    Component("H1", "Mechanical:MountingHole", "MountingHole:MountingHole_3.2mm_M3", "M3"),
    Component("H2", "Mechanical:MountingHole", "MountingHole:MountingHole_3.2mm_M3", "M3"),
]

# NodeMCU v2 (Amica) pin numbers — see lib/wallbox.kicad_sym
U1_PIN_NAMES = ["A0", "RSV", "RSV", "SD3", "SD2", "SD1", "CMD", "SD0", "CLK", "GND", "3V3", "EN", "RST", "GND", "VIN",
                "D0", "D1", "D2", "D3", "D4", "3V3", "GND", "D5", "D6", "D7", "D8", "RX", "TX", "GND", "3V3"]
U1_GND = ["10", "14", "22", "29"]
U1_3V3 = ["30"]  # pins 11/21 are the same rail inside the module; left unconnected to keep routing planar
U1_VIN = "15"
U1_D1, U1_D2, U1_D3, U1_D5, U1_D6, U1_D7 = "17", "18", "19", "23", "24", "25"

NETS = {
    "AC_L":   [("J1", "1"), ("F1", "1"), ("K1", COM), ("K2", COM)],
    "AC_L_F": [("F1", "2"), ("RV1", "1"), ("PS1", PS_L)],
    "AC_N":   [("J1", "2"), ("J2", "1"), ("RV1", "2"), ("PS1", PS_N)],
    "LAMP1":  [("K1", NO), ("J2", "2")],
    "LAMP2":  [("K2", NO), ("J2", "3")],
    "+5V": [("PS1", PS_VPOS), ("C1", "1"), ("U1", U1_VIN), ("K1", COIL_B), ("K2", COIL_B),
            ("D1", D_K), ("D2", D_K), ("J4", "1")],
    "GND": [("PS1", PS_VNEG), ("C1", "2")] + [("U1", p) for p in U1_GND]
           + [("Q1", Q_E), ("Q2", Q_E), ("R3", "2"), ("R4", "2"), ("J4", "2"), ("J5", "1")],
    "+3V3": [("U1", p) for p in U1_3V3] + [("J5", "2"), ("R5", "1")],
    "RLY1_IN": [("U1", U1_D1), ("R1", "1")],
    "RLY2_IN": [("U1", U1_D6), ("R2", "1")],
    "Q1_B": [("R1", "2"), ("R3", "1"), ("Q1", Q_B)],
    "Q2_B": [("R2", "2"), ("R4", "1"), ("Q2", Q_B)],
    "K1_COIL": [("Q1", Q_C), ("K1", COIL_A), ("D1", D_A)],
    "K2_COIL": [("Q2", Q_C), ("K2", COIL_A), ("D2", D_A)],
    "VC_RX": [("U1", U1_D7), ("J4", "3")],
    "VC_TX": [("U1", U1_D5), ("J4", "4")],
    "OLED_SDA": [("U1", U1_D2), ("J5", "4")],
    "OLED_SCL": [("U1", U1_D3), ("J5", "3"), ("R5", "2")],
}

NETCLASS = {n: "Default" for n in NETS}
NETCLASS.update({n: "AC" for n in ("AC_L", "AC_L_F", "AC_N", "LAMP1", "LAMP2")})
NETCLASS.update({n: "Power" for n in ("+5V", "GND", "+3V3")})
