# Wall-box board (KiCad) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** สร้าง KiCad 10 project ของบอร์ด 220V 2-relay สำหรับใส่กล่องสวิตช์ผนัง ตั้งแต่ schematic ถึงไฟล์ Gerber ที่ผ่าน ERC/DRC

**Architecture:** วงจรทั้งหมดนิยามครั้งเดียวใน `scripts/design.py` (ชิ้นส่วน + nets) ใช้เป็น source of truth แล้วมี script สร้าง `.kicad_sch` จาก design.py และอีก script ใช้ `pcbnew` Python API สร้าง `.kicad_pcb` (placement, outline, slots, netclass) จากนั้น route ด้วย Freerouting (ผ่าน Specctra DSN/SES) แล้วตรวจด้วย `kicad-cli` (ERC, DRC + schematic parity) ซึ่งทำหน้าที่เป็น "test" ของงานนี้

**Tech Stack:** KiCad 10.0.7 (`%LOCALAPPDATA%\Programs\KiCad\10.0`) + bundled Python 3.11 (`bin\python.exe`, มี `pcbnew`), `kicad-cli`, Freerouting 1.9.0 (Java 17 มีในเครื่องแล้ว)

**Spec:** `docs/superpowers/specs/2026-11-06-kicad-wallbox-board-design.md`

## Global Constraints

- ขนาดบอร์ด ≤ 50 × 100 mm (ยอมได้ถึง 55 × 105 mm ถ้าวางไม่ลง และต้องบันทึกไว้ใน README) · 2 ชั้น · หนา 1.6 mm · ทองแดง 1 oz
- creepage/clearance ทองแดงฝั่ง AC ↔ ฝั่ง logic ≥ 6 mm · ระหว่าง L กับ N ≥ 3 mm · ข้อยกเว้นเดียวคือใต้ relay (ขาคอยล์ ↔ ขาหน้าสัมผัส) ซึ่งต้องมี slot
- milled slot กว้าง ≥ 1 mm ใต้ relay แต่ละตัว (ระหว่างคอยล์กับหน้าสัมผัส) และระหว่างขา AC กับขา DC ของ HLK-PM01
- แทร็ก AC กว้าง ≥ 2.5 mm · ห้ามวาง ground pour ในโซน AC
- อะไหล่ THT ทั้งหมด
- pin map (ห้ามเปลี่ยน — firmware ใช้อยู่): D1=relay1, D6=relay2, D5=ESP TX→VC-02 RX, D7=ESP RX←VC-02 TX, D2=OLED SDA, D3=OLED SCL; ห้ามต่ออะไรที่ D4, D0, D8, RX, TX
- relay driver ทำงานแบบ HIGH = ติด (ตรงกับ `ACTIVE_LOW_OUT*=0`)
- ฟิวส์ 500 mA ป้องกันเฉพาะสาขา PSU · COM ของ relay ทั้งสองต่อกับ L ขาเข้าโดยตรง
- OLED และ VC-02 ต่อผ่าน pin header 1×4 (ต่อสายออกไป) ไม่วางบนบอร์ด
- silkscreen ต้องมี: ป้าย "220V" / "DANGER: unplug AC before USB", ชื่อขั้ว terminal, ชื่อขา header
- ไฟล์ทั้งหมดอยู่ใต้ `hardware/wallbox-2ch/`

## Review Focus

1. **relay ติดตอน boot/reset** — GPIO ลอยอยู่ก่อน `pinMode()` → ต้องมี R 10k ดึง base ลง GND ทุกตัว (pin ไว้ใน Task 1 `check_design.py`)
2. **ฟิวส์ไปอยู่ในทางไฟของหลอด** — COM ของ K1/K2 ต้องอยู่บน net `AC_L` ไม่ใช่ `AC_L_F` (Task 1)
3. **สาย TX/RX ของ VC-02 ไขว้ผิด** — VC-02 TX (J4.3) → D7, VC-02 RX (J4.4) ← D5 (Task 1)
4. **logic trace วิ่งผ่านใต้โซน AC บน bottom layer** — กฎ netclass/DRU ต้องตรวจทั้งสองชั้น ไม่ใช่แค่ top (Task 3 DRC)
5. **boot-strap pin ถูกดึง** — D3 (GPIO0) ต้องมีแค่ OLED + R pull-up ที่เป็น DNP, D4/D8 ไม่มีอะไรต่อ (Task 1)

---

## File Structure

```
hardware/wallbox-2ch/
├── wallbox-2ch.kicad_pro          project (สร้างใน Task 2)
├── wallbox-2ch.kicad_sch          สร้างจาก gen_sch.py
├── wallbox-2ch.kicad_pcb          สร้างจาก gen_pcb.py + route.py
├── wallbox-2ch.kicad_dru          custom DRC rules (creepage)
├── sym-lib-table / fp-lib-table   ชี้ไป project lib
├── lib/wallbox.kicad_sym          symbol NodeMCU_v2
├── lib/wallbox.pretty/NodeMCU_v2_Amica.kicad_mod
├── scripts/
│   ├── design.py                  ชิ้นส่วน + nets (source of truth)
│   ├── check_design.py            assert invariants ของวงจร
│   ├── gen_sch.py                 design.py → .kicad_sch
│   ├── check_parity.py            netlist จาก kicad-cli == design.py
│   ├── gen_pcb.py                 placement, outline, slots, netclass
│   ├── route.py                   DSN → Freerouting → SES
│   └── run_checks.sh              รันทุก check ตามลำดับ
├── fab/                           Gerber, drill, BOM, PDF (Task 5)
├── .gitignore                     *-backups/, *.lck, fp-info-cache, *.dsn, *.ses
└── README.md
```

รัน Python ทุกตัวด้วย `"$LOCALAPPDATA/Programs/KiCad/10.0/bin/python.exe" -I scripts/<name>.py` จากใน `hardware/wallbox-2ch/` (ใน plan นี้ย่อเป็น `$KPY`, ส่วน `kicad-cli` ย่อเป็น `$KCLI`)

---

### Task 1: Source of truth ของวงจร + project library

**Files:**
- Create: `hardware/wallbox-2ch/scripts/design.py`, `scripts/check_design.py`, `lib/wallbox.kicad_sym`, `lib/wallbox.pretty/NodeMCU_v2_Amica.kicad_mod`, `.gitignore`

**Interfaces:**
- Produces: `design.COMPONENTS: list[Component]`, `Component = dataclass(ref: str, lib_id: str, footprint: str, value: str, dnp: bool = False)`; `design.NETS: dict[str, list[tuple[str, str]]]` (ชื่อ net → list ของ `(ref, pin_number)`); `design.NETCLASS: dict[str, str]` (ชื่อ net → `"AC"` / `"Power"` / `"Default"`)

ชิ้นส่วน (lib_id / footprint จาก KiCad 10 standard lib — ตรวจแล้วว่ามีอยู่จริง):

| ref | lib_id | footprint | value |
|---|---|---|---|
| J1 | Connector:Screw_Terminal_01x02 | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal | AC IN (L,N) |
| J2 | Connector:Screw_Terminal_01x03 | TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal | LAMP (L1,L2,N) |
| F1 | Device:Fuse | Fuse:Fuseholder_TR5_Littelfuse_No560_No460 | 500mA T |
| RV1 | Device:Varistor | Varistor:RV_Disc_D7mm_W3.4mm_P5mm | 07D471K |
| PS1 | Converter_ACDC:HLK-PM01 | Converter_ACDC:Converter_ACDC_Hi-Link_HLK-PMxx | HLK-PM01 |
| C1 | Device:C_Polarized | Capacitor_THT:CP_Radial_D8.0mm_P3.50mm | 470uF 10V |
| U1 | wallbox:NodeMCU_v2 | wallbox:NodeMCU_v2_Amica | NodeMCU v2 |
| K1, K2 | Relay:Relay_SPDT (หรือ symbol SANYOU_SRD ถ้ามี) | Relay_THT:Relay_SPDT_SANYOU_SRD_Series_Form_C | SRD-05VDC-SL-C |
| Q1, Q2 | Transistor_BJT:S8050 | Package_TO_SOT_THT:TO-92_Inline | S8050 |
| D1, D2 | Diode:1N4007 | Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal | 1N4007 |
| R1, R2 | Device:R | Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal | 1k |
| R3, R4 | Device:R | (เหมือนข้างบน) | 10k |
| R5 | Device:R | (เหมือนข้างบน) | 4.7k, `dnp=True` |
| J4 | Connector_Generic:Conn_01x04 | Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical | VC-02 (5V,GND,TX,RX) |
| J5 | Connector_Generic:Conn_01x04 | Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical | OLED (GND,VCC,SCL,SDA) |
| H1, H2 | Mechanical:MountingHole | MountingHole:MountingHole_3.2mm_M3 | M3 |

symbol `NodeMCU_v2` (ทุกขาเป็น `passive` เพื่อให้ ERC ไม่ฟ้องว่า power input ไม่มีตัวขับ): ขา 1–15 อยู่ซ้ายจากบนลงล่าง = `A0, RSV, RSV, SD3, SD2, SD1, CMD, SD0, CLK, GND, 3V3, EN, RST, GND, VIN` ขา 16–30 อยู่ขวาจากบนลงล่าง = `D0, D1, D2, D3, D4, 3V3, GND, D5, D6, D7, D8, RX, TX, GND, 3V3`
footprint `NodeMCU_v2_Amica`: pad 1–15 วางที่ x=0, y=0…35.56 (ระยะ 2.54) และ pad 16–30 วางที่ x=22.86, y=0…35.56, รู 1.0 mm / pad 1.7 mm, courtyard 26 × 48.5 mm โดยให้ฝั่ง antenna อยู่ด้าน y ติดลบ (pad 1 เป็นสี่เหลี่ยม)

Nets (`(ref, pin)` — ตัวเลขขาของ symbol HLK-PM01 / Relay / S8050 / Fuse ให้ดูจากไฟล์ lib จริง แล้วผูกตามชื่อขา):

| net | class | สมาชิก |
|---|---|---|
| AC_L | AC | J1.1, F1.1, K1.COM, K2.COM |
| AC_L_F | AC | F1.2, RV1.1, PS1.AC/L |
| AC_N | AC | J1.2, J2.3, RV1.2, PS1.AC/N |
| LAMP1 | AC | K1.NO, J2.1 |
| LAMP2 | AC | K2.NO, J2.2 |
| +5V | Power | PS1.+Vo, C1.+, U1.15(VIN), K1.coil+, K2.coil+, D1.K, D2.K, J4.1 |
| GND | Power | PS1.-Vo, C1.-, U1.10, U1.14, U1.22, U1.29, Q1.E, Q2.E, R3.2, R4.2, J4.2, J5.1 |
| +3V3 | Power | U1.11, U1.21, U1.30, J5.2, R5.1 |
| RLY1_IN | Default | U1.17(D1), R1.1 |
| RLY2_IN | Default | U1.24(D6), R2.1 |
| Q1_B | Default | R1.2, R3.1, Q1.B |
| Q2_B | Default | R2.2, R4.1, Q2.B |
| K1_COIL | Default | Q1.C, K1.coil−, D1.A |
| K2_COIL | Default | Q2.C, K2.coil−, D2.A |
| VC_RX | Default | U1.25(D7), J4.3 |
| VC_TX | Default | U1.23(D5), J4.4 |
| OLED_SDA | Default | U1.18(D2), J5.4 |
| OLED_SCL | Default | U1.19(D3), J5.3, R5.2 |

ขา NC ของ relay และขาอื่นของ U1 ที่ไม่มีใน list นี้ = no-connect

- [ ] **Step 1: เขียน `check_design.py` ที่ import design แล้ว assert:**
  - `("K1","<COM pin>") in NETS["AC_L"]` และไม่อยู่ใน `AC_L_F` (ทำเหมือนกันกับ K2)
  - `NETS["Q1_B"]` มี R3 และ `NETS["Q2_B"]` มี R4 และขาอีกด้านของ R3/R4 อยู่ใน `GND`
  - `("U1","25") in NETS["VC_RX"]` และ `("J4","3") in NETS["VC_RX"]` · `("U1","23")` กับ `("J4","4")` อยู่ใน `VC_TX`
  - D1=`U1.17`∈RLY1_IN, D6=`U1.24`∈RLY2_IN, D2=`U1.18`∈OLED_SDA, D3=`U1.19`∈OLED_SCL
  - U1 ขา 16 (D0), 20 (D4), 26 (D8), 27 (RX), 28 (TX) ไม่อยู่ใน net ไหนเลย
  - ใน `OLED_SCL` มีแค่ U1.19, J5.3, R5.2 และ R5 ต้องเป็น `dnp=True`
  - ทุก `(ref, pin)` ปรากฏใน net ได้แค่ net เดียว และทุก ref ใน NETS ต้องมีอยู่ใน COMPONENTS
  - net ที่มี class `AC` ต้องเท่ากับ `{AC_L, AC_L_F, AC_N, LAMP1, LAMP2}` พอดี
- [ ] **Step 2: รัน** `$KPY -I scripts/check_design.py` → ต้อง FAIL (เพราะยังไม่มี design.py)
- [ ] **Step 3: เขียน `design.py`** ตามตารางข้างบน (ตัวเลขขาของ symbol จาก standard lib ให้อ่านจาก `.kicad_sym` แล้ว hard-code ลงไป พร้อม comment ชื่อขา) แล้วเขียน `lib/wallbox.kicad_sym` + footprint
- [ ] **Step 4: รัน** `$KPY -I scripts/check_design.py` → พิมพ์ `design OK` และ exit 0
- [ ] **Step 5: Commit** `feat(hardware): define wallbox-2ch circuit and NodeMCU library`

### Task 2: Schematic

**Files:**
- Create: `scripts/gen_sch.py`, `scripts/check_parity.py`, `wallbox-2ch.kicad_pro`, `sym-lib-table`, `fp-lib-table`, `wallbox-2ch.kicad_sch` (เป็นไฟล์ที่ generate ออกมา แต่ commit เก็บไว้)

**Interfaces:**
- Consumes: `design.COMPONENTS`, `design.NETS`
- Produces: `wallbox-2ch.kicad_sch` ที่ทุก symbol มีค่า Footprint property, `lib_symbols` ฝังมาครบ และต่อขาด้วย local label ชื่อเดียวกับ net

วิธีทำ: ใช้ S-expression ตามรูปแบบไฟล์ของ KiCad 10 (ดู `share/kicad/schemas` และ `demos/` เป็นตัวอย่าง) จัด symbol เป็นกลุ่มตามบล็อก (AC input, PSU, relay ch1, relay ch2, MCU, headers) วางบน grid 1.27 mm ที่ปลายขาแต่ละขาให้ลากสายสั้นๆ ไปหา `label` ที่ชื่อเป็นชื่อ net (เวลาคำนวณพิกัดขา: แกน y ของ lib กลับทิศ และต้องหมุนตาม angle ของ symbol) ขาที่ไม่ได้ใช้ใส่ `no_connect` ส่วน AC_L, AC_N, +5V, GND ใส่ `PWR_FLAG` ให้ ERC ผ่าน ใส่ text block ภาษาอังกฤษบอกว่าวงจรนี้ใช้ไฟ 220V และต้องถอด AC ก่อนเสียบ USB

- [ ] **Step 1: เขียน `check_parity.py`** — รัน `$KCLI sch export netlist --format kicadsexpr -o build/net.net wallbox-2ch.kicad_sch` แล้ว parse ออกมาเป็น `dict[net, set[(ref,pin)]]` แล้ว assert ว่าเท่ากับ `design.NETS` (ไม่สนชื่อ net ที่ KiCad เติม prefix `/` หรือชื่อ auto `Net-(...)` ซึ่งต้องไม่มีเลย) และ assert ว่า footprint ของแต่ละ ref ตรงกับ design
- [ ] **Step 2: รัน** `$KPY -I scripts/check_parity.py` → FAIL (เพราะยังไม่มีไฟล์ sch)
- [ ] **Step 3: เขียน `gen_sch.py`** แล้วรันเพื่อสร้าง `.kicad_sch`, `.kicad_pro`, lib tables
- [ ] **Step 4: รัน**
  - `$KCLI sch erc --severity-error --exit-code-violations -o build/erc.rpt wallbox-2ch.kicad_sch` → exit 0
  - `$KPY -I scripts/check_parity.py` → `parity OK`
  - `$KCLI sch export pdf -o build/sch.pdf wallbox-2ch.kicad_sch` แล้วเปิดดู PDF ด้วย Read tool ว่าอ่านรู้เรื่อง ไม่มี symbol ทับกัน
- [ ] **Step 5: Commit** `feat(hardware): generate wallbox-2ch schematic`

### Task 3: PCB — outline, placement, กฎ

**Files:**
- Create: `scripts/gen_pcb.py`, `wallbox-2ch.kicad_dru`, `wallbox-2ch.kicad_pcb`
- Modify: `wallbox-2ch.kicad_pro` (net classes)

**Interfaces:**
- Consumes: `design.*`, footprint libs
- Produces: `.kicad_pcb` ที่วาง footprint ครบทุกตัวและกำหนด net แล้ว แต่ยังไม่มี track

Net classes: `AC` (track 2.5 mm, clearance 3 mm) · `Power` (track 0.8 mm, clearance 0.3 mm) · `Default` (track 0.3 mm, clearance 0.25 mm)
`.kicad_dru`:
```
(version 1)
(rule "AC to LV creepage"
  (condition "A.NetClass == 'AC' && B.NetClass != 'AC'")
  (constraint creepage (min 6mm))
  (constraint clearance (min 6mm)))
(rule "SRD coil-contact exception"
  (condition "A.NetClass == 'AC' && B.NetClass != 'AC' && A.memberOfFootprint('K*') && B.memberOfFootprint('K*')")
  (constraint creepage (min 2.5mm))
  (constraint clearance (min 2.5mm)))
(rule "no copper pour in AC zone"
  (condition "A.Type == 'Zone' && A.intersectsArea('AC_ZONE')")
  (constraint disallow zone))
```
(rule ที่อยู่หลังจะมีลำดับความสำคัญสูงกว่า ให้ตรวจ syntax ของ KiCad 10 อีกครั้งตอนเขียน ถ้า `creepage` ยังไม่รองรับใน kicad-cli ให้ใช้ `clearance` อย่างเดียวแล้วบันทึกไว้)

Layout: แบ่งบอร์ดตามแนวยาว 100 mm — ฝั่งซ้าย (x 0–~45) เป็น AC: J1, J2 ชิดขอบซ้ายหันปากสายออกนอกบอร์ด, F1, RV1, PS1, ฝั่งหน้าสัมผัสของ K1/K2 · ฝั่งขวาเป็น logic: U1, Q/R/D, C1, J4, J5 ชิดขอบขวา · ใส่ rule area ชื่อ `AC_ZONE` (keepout เฉพาะ zone fill) ครอบฝั่ง AC · ใส่ slot บนชั้น Edge.Cuts ใต้ K1/K2 ระหว่างแถวขาคอยล์กับแถวขาหน้าสัมผัส และระหว่างขา AC กับขา DC ของ PS1 · ใส่รู H1/H2 ที่มุมฝั่ง logic · ใส่ silkscreen ตามที่ระบุใน Global Constraints · เติม GND zone ทั้งสองชั้นได้เฉพาะในฝั่ง logic

- [ ] **Step 1: รัน DRC บนบอร์ดเปล่าที่ยังไม่ route** — `$KCLI pcb drc --schematic-parity --severity-error -o build/drc.json --format json wallbox-2ch.kicad_pcb` ต้อง FAIL (ไฟล์ยังไม่มี)
- [ ] **Step 2: เขียน `gen_pcb.py`** โดยใช้ `pcbnew.FootprintLoad(libpath, name)` สร้าง board, ตั้ง design settings (net classes ใน `.kicad_pro`), วาง footprint ตามพิกัด, `SetNet` ให้ทุก pad, วาด outline + slot, ใส่ text แล้ว `board.Save()`
- [ ] **Step 3: รัน DRC อีกครั้ง** → ใน JSON ต้องมีแค่ violation ชนิด `unconnected_items` เท่านั้น (ห้ามมี clearance / creepage / courtyard / parity) และ outline ต้อง ≤ 50 × 100 mm (ตรวจจาก `board.GetBoardEdgesBoundingBox()` แล้ว print ออกมา)
- [ ] **Step 4: Export รูป** `$KCLI pcb export svg --layers F.Cu,B.Cu,F.SilkS,Edge.Cuts -o build/place.svg` แล้วแปลงเป็น PNG (หรือ `pcb render` ถ้ามีคำสั่งนี้) แล้วเปิดดูว่าโซน AC/logic แยกกันชัดเจน
- [ ] **Step 5: Commit** `feat(hardware): place wallbox-2ch PCB with AC isolation rules`

### Task 4: Routing

**Files:**
- Create: `scripts/route.py`
- Modify: `wallbox-2ch.kicad_pcb`

**Interfaces:**
- Consumes: `.kicad_pcb` จาก Task 3
- Produces: `.kicad_pcb` ที่ route ครบแล้ว

วิธีทำ: ดาวน์โหลด `https://github.com/freerouting/freerouting/releases/download/v1.9.0/freerouting-1.9.0.jar` ไปไว้ที่ `%LOCALAPPDATA%\freerouting\` (ห้ามเก็บไว้ใน repo) แล้วให้ `route.py` ทำตามลำดับ: `pcbnew.ExportSpecctraDSN(board, "build/b.dsn")` → `java -jar freerouting-1.9.0.jar -de build/b.dsn -do build/b.ses -mp 30` → `pcbnew.ImportSpecctraSES(board, "build/b.ses")` → เติม zone → `Save` ถ้า Freerouting ทำงานไม่ได้ ให้ route net AC ด้วย script โดยใช้ waypoint ที่ hard-code ไว้ แล้วค่อยรัน Freerouting สำหรับ net ที่เหลือ

- [ ] **Step 1: รัน DRC** → FAIL เพราะยังมี `unconnected_items` (ตรวจจากผลของ Task 3)
- [ ] **Step 2: เขียนและรัน `route.py`**
- [ ] **Step 3: รัน** `$KCLI pcb drc --schematic-parity --refill-zones --severity-all --exit-code-violations -o build/drc.rpt wallbox-2ch.kicad_pcb` → exit 0 (warning ที่เหลือต้องเขียนเหตุผลลง README ทุกข้อ)
- [ ] **Step 4: Export SVG ของ F.Cu/B.Cu แล้วเปิดดู** — ต้องไม่มี trace ฝั่ง logic เข้าไปในโซน AC บนชั้นไหนเลย และแทร็ก AC ต้องกว้างตามกำหนด
- [ ] **Step 5: Commit** `feat(hardware): route wallbox-2ch PCB`

### Task 5: Fab outputs + เอกสาร

**Files:**
- Create: `scripts/run_checks.sh`, `fab/*`, `hardware/wallbox-2ch/README.md`
- Modify: `microcontroller/automate_nodemcu_light/WIRING.md` (เพิ่มหัวข้อ "บอร์ด wallbox-2ch" ชี้มาที่ README และแก้ VC-02 VCC ให้เป็น 5V ให้ตรงกัน), `VOICE.md` (VCC → 5V สำหรับ Kit)

- [ ] **Step 1: เขียน `run_checks.sh`** ให้รันตามลำดับ check_design → ERC → check_parity → DRC และ `set -e`
- [ ] **Step 2: รัน `bash scripts/run_checks.sh`** → ทุกขั้นผ่าน
- [ ] **Step 3: Export ไฟล์ผลิต**: `$KCLI pcb export gerbers --output fab/gerber/`, `$KCLI pcb export drill --output fab/gerber/`, `$KCLI sch export bom --output fab/bom.csv --fields "Reference,Value,Footprint,${QUANTITY},${DNP}"`, `$KCLI sch export pdf -o fab/schematic.pdf` แล้ว zip `fab/gerber/` เป็น `fab/wallbox-2ch-gerber.zip`
- [ ] **Step 4: เขียน README.md** (ภาษาไทย) ให้ครอบคลุม: pin map, ตารางขั้ว terminal, BOM แบบย่อ, คำเตือนความปลอดภัย (ต้องมีสาย N เข้ากล่อง / ถอด AC ก่อนเสียบ USB / ห้ามจับขณะต่อไฟ / ข้อยกเว้นเรื่อง creepage ใต้ relay), วิธี generate ใหม่ (`gen_sch` → `gen_pcb` → `route` → `run_checks`), ขนาดบอร์ดจริงที่ได้, ข้อจำกัดของ HLK-PM01 กับทางเลือก HLK-5M05 (ต้องเปลี่ยน footprint) และวิธีเจาะฝากล่อง
- [ ] **Step 5: Commit** `docs(hardware): wallbox-2ch fab outputs and README`
