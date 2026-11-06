# wallbox-2ch — บอร์ด 220V ควบคุมหลอด 2 ดวง (กล่องใส)

บอร์ดสำหรับ firmware `microcontroller/automate_nodemcu_light`: NodeMCU v2 + relay 2 ช่องตัดต่อหลอด 220V + ช่องเสียบ VC-02 และจอ OLED

**ไฟเลี้ยงวงจร 5V มาจากหัวชาร์จมือถือ USB ธรรมดา** (ถูกและแยกไฟบ้านออกจากวงจรแล้ว) ไม่มีหม้อแปลงหรือ HLK-PM01 บนบอร์ด ไฟ 220V บนบอร์ดมีแค่ช่วง J1 → หน้าสัมผัส relay → J2

- Spec: [`docs/superpowers/specs/2026-11-06-kicad-wallbox-board-design.md`](../../docs/superpowers/specs/2026-11-06-kicad-wallbox-board-design.md)
- KiCad 10.0.7 · 2 ชั้น · 1.6 mm · ทองแดง 1 oz · **ขนาด 113.5 × 55 mm** (ดู [ข้อจำกัด](#ข้อจำกัดที่รู้อยู่แล้ว))
- ไฟล์สั่งผลิต: `fab/wallbox-2ch-gerber.zip` (Gerber + drill), `fab/bom.csv`, `fab/schematic.pdf`, `fab/pcb-top.pdf`

## ⚠️ ความปลอดภัย — อ่านก่อนต่อไฟ

1. **ใช้หัวชาร์จที่มีมาตรฐาน** (มี มอก. / ยี่ห้อที่เชื่อถือได้) เพราะหัวชาร์จคือตัวที่กั้นไฟ 220V ออกจากวงจร ห้ามใช้หัวชาร์จราคาถูกไม่มียี่ห้อ หรือวงจรแปลงไฟแบบไม่มีหม้อแปลง (capacitive dropper)
2. **ต่อไฟ 220V ให้หัวชาร์จแยกต่างหาก** เสียบเต้ารับ หรือพ่วงสาย L/N ด้วยขั้วต่อสาย (Wago) ไม่ต้องต่อผ่านบอร์ด
3. **ถอดไฟ AC ก่อนเสียบ USB จากคอมพิวเตอร์** เพื่อแฟลช NodeMCU (firmware ยังไม่มี OTA) และ **ห้ามจับฝั่ง logic ขณะต่อไฟบ้าน**
   ใต้ relay SRD-05VDC-SL-C ขา COM อยู่ห่างขาคอยล์แค่ ~3.6 mm (เป็นข้อจำกัดของตัว relay) ระหว่างทองแดง AC ใต้ relay กับ **ขาคอยล์และสายคอยล์ช่วงสั้นๆ ที่อยู่ใน courtyard ของ relay** จึงได้ระยะ 3 mm ส่วนทองแดงฝั่งไฟต่ำอื่นทั้งหมด (GND pour, ไดโอด, ทรานซิสเตอร์, สายสัญญาณ) ห่างจาก AC ≥ 6 mm
4. ใส่บอร์ดในกล่อง (ใส) ที่ปิดฝาเสมอ เจาะกล่องแค่รูไมค์ของ VC-02 และรูเดินสายไฟ

## การต่อสาย

| ขั้ว | ตำแหน่ง | ต่อกับ |
|---|---|---|
| J1 `L` | ขอบซ้าย (ล่าง) | สาย L (ไฟ) ของบ้าน |
| J1 `N` | ขอบซ้าย (บน) | สาย N ของบ้าน |
| J2 `N` | ขอบบน (ซ้าย) | สาย N ของหลอด (ใช้ร่วมกันทั้ง 2 ดวง) |
| J2 `L1` | ขอบบน (กลาง) | หลอดที่ 1 — relay K1 (NO) |
| J2 `L2` | ขอบบน (ขวา) | หลอดที่ 2 — relay K2 (NO) |
| J6 `5V IN` | ขอบซ้าย (ล่าง) | `+` / `-` จากหัวชาร์จ USB 5V 1A ขึ้นไป (ตัดสาย USB: แดง = +, ดำ = -) หรือใช้หัวแปลง USB เป็นขั้วสกรู **หรือ**เสียบสาย USB ของหัวชาร์จที่ช่อง USB ของ NodeMCU แทนก็ได้ (ไม่ต้องใช้ J6) |
| J4 `VC-02` | ขอบล่าง ขวาของ NodeMCU | VC-02-Kit: `5V, GND, TX, RX` (TX ของ VC-02 → D7, RX ของ VC-02 ← D5) |
| J5 `OLED` | ขวาสุดของบอร์ด | female header 1×4 — เสียบโมดูล OLED 0.96" SSD1306 I2C ลงไปตรงๆ หน้าจอหงายขึ้น: `GND, VCC(3V3), SCL, SDA` |

ชื่อขาพิมพ์อยู่บน silkscreen เหนือ header แต่ละขา: J5 `G 3V3 SCL SDA` จากซ้ายไปขวา, J4 `5V G TX RX` จากขวาไปซ้าย ขา 1 (pad สี่เหลี่ยม) ของ J5 อยู่ซ้ายสุด ส่วนของ J4 อยู่ขวาสุด

**ก่อนเสียบจอ ให้เช็กลำดับขาบนโมดูล OLED ของจริง** บอร์ดออกแบบไว้สำหรับ `GND VCC SCL SDA` ถ้าโมดูลเรียง `VCC GND ...` ห้ามเสียบตรง เพราะไฟจะกลับขั้ว

จอ OLED เสียบอยู่บนบอร์ด มองผ่านกล่องใสได้เลย (ใต้ตัวจอกันพื้นที่ไว้ มีแค่สายทองแดงวิ่งผ่าน) ส่วน VC-02 ต่อด้วยสาย dupont 4 เส้น ให้ไมค์ชิดรูบนกล่อง

## Pin map (ตรงกับ firmware — ไม่ต้องแก้โค้ด)

| NodeMCU | GPIO | ใช้ |
|---|---|---|
| D1 | 5 | relay 1 (HIGH = ติด, ตรงกับ `ACTIVE_LOW_OUT1=0`) |
| D6 | 12 | relay 2 (HIGH = ติด, ตรงกับ `ACTIVE_LOW_OUT2=0`) |
| D5 | 14 | → VC-02 RX |
| D7 | 13 | ← VC-02 TX |
| D2 | 4 | OLED SDA (ใหม่ — firmware ยังไม่ได้ใช้) |
| D3 | 0 | OLED SCL (ใหม่) — pull-up บนโมดูล OLED ทำให้ขาเป็น HIGH ตอน boot; R5 4.7k เป็น DNP ไว้ใส่เพิ่มถ้าโมดูลไม่มี pull-up |
| D4 | 2 | LED บนโมดูล (ไม่ต่ออะไรเพิ่ม) |

relay driver: S8050 + R 1k ที่ base + R 10k ดึง base ลง GND (กัน relay ติดตอน boot ขณะที่ GPIO ยังลอยอยู่) + 1N4007 คร่อมคอยล์

## รายการอะไหล่ (หาซื้อได้ใน Shopee / Lazada)

เลือกเฉพาะของที่ขายทั่วไป ค้นตาม "คำค้น" ได้เลย ลิงก์ datasheet ใส่ไว้ในช่อง Datasheet ของทุกชิ้นใน KiCad แล้ว (เลือกชิ้นใน schematic แล้วกด `D` เพื่อเปิด) ไฟล์ CSV อยู่ที่ `fab/bom.csv`

| Ref | ชิ้นส่วน | จำนวน | คำค้น | Datasheet / เอกสาร |
|---|---|---|---|---|
| U1 | NodeMCU v2 ESP8266 (ตัวแคบ "Amica", แถวขาห่าง 0.9") | 1 | `NodeMCU V2 ESP8266 CP2102` | [pinout v2](https://mischianti.org/nodemcu-v2-and-v2-1-high-resolution-pinout-and-specs) |
| — | หัวชาร์จมือถือ USB 5V **1A ขึ้นไป** (มี มอก.) + สาย USB | 1 | `หัวชาร์จ USB 5V 1A มอก.` (หรือใช้ของเก่าที่มีอยู่) | — |
| K1, K2 | รีเลย์ Songle SRD-05VDC-SL-C (คอยล์ 5V) | 2 | `รีเลย์ SRD-05VDC-SL-C` | [Songle (LCSC)](https://www.lcsc.com/datasheet/C35449.pdf) |
| Q1, Q2 | ทรานซิสเตอร์ NPN S8050 TO-92 | 2 | `S8050 TO-92` | [S8050 (LCSC)](https://www.lcsc.com/datasheet/C2844046.pdf) |
| D1, D2 | ไดโอด 1N4007 | 2 | `1N4007` | [Vishay](https://www.vishay.com/docs/88503/1n4001.pdf) |
| C1 | ตัวเก็บประจุ 220µF 16V (Ø6.3 mm, ขาห่าง 2.5 mm) | 1 | `220uF 16V 6.3x11` | — |
| R1, R2 | ตัวต้านทาน 1k 1/4W | 2 | `ตัวต้านทาน 1k 1/4W` | — |
| R3, R4 | ตัวต้านทาน 10k 1/4W | 2 | `ตัวต้านทาน 10k 1/4W` | — |
| R5 | ตัวต้านทาน 4.7k 1/4W — **ไม่ต้องใส่** (เผื่อจอไม่มี pull-up) | 0–1 | `ตัวต้านทาน 4.7k` | — |
| J1 | เทอร์มินอลขันสกรู KF301-2P ระยะ 5.08 mm | 1 | `KF301-2P 5.08` | [KF301-2P (LCSC, รุ่น 5.0 mm)](https://www.lcsc.com/product-detail/C474881.html) |
| J2 | เทอร์มินอลขันสกรู KF301-3P ระยะ 5.08 mm | 1 | `KF301-3P 5.08` | [KF301-3P (LCSC, รุ่น 5.0 mm)](https://www.lcsc.com/product-detail/C474882.html) |
| J6 | เทอร์มินอลขันสกรู KF301-2P ระยะ 5.08 mm (5V IN) | 1 | `KF301-2P 5.08` | — |
| J4 | pin header ตัวผู้ 1×4 2.54 mm + สาย dupont เมีย-เมีย 4 เส้น | 1 | `pin header 2.54`, `สาย dupont` | — |
| — | โมดูลเสียง Ai-Thinker VC-02-Kit | 1 | `VC-02-Kit` | [Ai-Thinker VC docs](https://docs.ai-thinker.com/en/vc/) |
| J5 | female header 1×4 2.54 mm + จอ OLED 0.96" I2C SSD1306 (4 ขา, **GND VCC SCL SDA**) | 1 + 1 | `OLED 0.96 I2C SSD1306` | [SSD1306 module notes](https://docs.circuit.rocks/displays/oled-ssd1306/) |
| — | female header 1×15 2.54 mm (ซ็อกเก็ต NodeMCU) | 2 | `female header 1x15 2.54` | — |
| H1, H2 | น็อต M3 + เสารอง | 2 | `เสารองปริ้น M3` | — |

หมายเหตุการซื้อ:
- **NodeMCU:** ต้องเป็นตัวแคบ (แถวขาห่างประมาณ 23 mm) ร้านมักเขียนว่า "V2" หรือ "CP2102" ส่วนตัวที่เขียนว่า "V3 / LoLin / CH340" ส่วนใหญ่เป็นตัวกว้าง (แถวขาห่างประมาณ 28 mm) เสียบไม่ลง
- **KF301:** ลิงก์ LCSC เป็นรุ่นระยะ 5.0 mm แต่ร้านในไทยขายระยะ 5.08 mm ซึ่งตรงกับบอร์ด
- **S8050:** ต้องเรียงขาเป็น E-B-C เมื่อหันด้านแบนเข้าหาตัว (ดูใน datasheet ของยี่ห้อที่ซื้อ)
- **ราคา/สเปกของแต่ละยี่ห้อต่างกัน** ให้ใช้ datasheet ของยี่ห้อที่ซื้อจริงเป็นหลัก

## วิธีสร้างไฟล์ใหม่

ไฟล์ KiCad ทุกไฟล์ (`.kicad_sch`, `.kicad_pcb`, `lib/`) **สร้างจาก script** โดยมี `scripts/design.py` เป็นแหล่งข้อมูลหลัก ถ้าจะแก้วงจรให้แก้ที่ script ไม่ใช่แก้ใน GUI (ถ้าแก้ใน GUI จะถูกเขียนทับตอน generate ครั้งถัดไป)

```sh
cd hardware/wallbox-2ch
KPY="$LOCALAPPDATA/Programs/KiCad/10.0/bin/python.exe"
$KPY -I scripts/gen_lib.py     # NodeMCU symbol + footprint
$KPY -I scripts/gen_sch.py     # schematic
$KPY -I scripts/check_parity.py  # จะ export netlist ไปไว้ที่ build/net.net (gen_pcb ใช้ไฟล์นี้)
$KPY -I scripts/gen_pcb.py     # วางชิ้นส่วน + ลากสาย + pour GND (เติม zone ผ่าน kicad-cli)
bash scripts/run_checks.sh     # check_design → ERC → parity → DRC → check_pcb
```

| Script | หน้าที่ |
|---|---|
| `design.py` | รายการชิ้นส่วน, nets, net class |
| `check_design.py` | assert invariant: ไฟ 220V แตะได้แค่ J1/J2/relay, ไม่มีวงจรแปลงไฟบ้านบนบอร์ด, base pull-down, TX/RX ไขว้ถูก, pin map ตรง firmware, boot-strap pin ว่าง |
| `gen_sch.py` / `check_parity.py` | สร้าง schematic / ตรวจว่า netlist ตรงกับ `design.py` |
| `gen_pcb.py` / `drc_summary.py` | สร้าง PCB (พิกัดและเส้นทางสายเขียนไว้ในไฟล์) / รัน DRC พร้อม schematic parity |
| `check_pcb.py` | สิ่งที่ DRC ตรวจไม่ได้: มี slot คั่นระหว่าง COM กับขาคอยล์, มีป้ายชื่อขา header, ไม่มี pour ใต้เสาอากาศ |

## กฎ DRC (`wallbox-2ch.kicad_dru`)

- net class `AC` (AC_L, AC_N, LAMP1, LAMP2 และขา NC ของ relay): แทร็ก 2.5 mm, ระยะห่างระหว่าง AC ด้วยกัน 3 mm
- AC ↔ ฝั่งไฟต่ำ: **clearance + creepage 6 mm**
- ข้อยกเว้น 1: AC ที่อยู่ใน rule area `RLY_EXC` เทียบกับ **ขาคอยล์ของ relay หรือสายคอยล์ที่อยู่ใน courtyard ของ relay ทั้งเส้น** อนุญาต 3 mm (เพราะขาของ SRD) ข้อยกเว้นนี้ไม่ครอบคลุม zone และไม่ครอบคลุมชิ้นส่วนอื่น
- ข้อยกเว้น 2: pad ของ terminal 5.08 mm ห่างกัน 2.48 mm อยู่แล้วโดยโครงสร้าง (อนุญาต 2 mm ภายใน courtyard ของ J1/J2)
- มีร่อง (slot) 1 mm ใต้ relay ทั้งสองตัว ทั้งระหว่างคอยล์กับ bus AC และระหว่างขา COM กับขาคอยล์ (แนวตั้ง)
- GND pour อยู่เฉพาะฝั่ง logic ทั้งสองชั้น ห่างทองแดง AC ทุกจุด ≥ 6 mm (รวมถึงขา COM ของ relay) และไม่มี pour ใต้เสาอากาศของ NodeMCU (ส่วนที่ยื่นเลยขา 1 ออกไป)

DRC ปัจจุบัน: error 0, unconnected 0, schematic parity ผ่าน; เหลือแค่ warning ของ silkscreen (ทับขอบบอร์ด/ทับกัน)

## ข้อจำกัดที่รู้อยู่แล้ว

- **ขนาด 113.5 × 55 mm** — เกิน 100 × 100 mm เล็กน้อย บางโรงงาน (เช่น JLCPCB) คิดราคาถูกสุดเฉพาะบอร์ด ≤ 100 × 100 mm ถ้าจะลดอีก ต้องย้ายจอไปไว้ใต้ NodeMCU (ต้องจัดสายใหม่)
- ความสูง: NodeMCU บน female header สูงรวม ~25 mm — ยังไม่ได้วัดกับกล่องจริง
- กระแสรวมช่วงพีค (relay 2 ตัว ~150 mA + WiFi ~300 mA + VC-02 + OLED) ประมาณ 0.6 A → ใช้หัวชาร์จ 1A ขึ้นไป ถ้าจ่ายผ่านช่อง USB ของ NodeMCU กระแสทั้งหมดจะไหลผ่านไดโอดบน NodeMCU (ปกติรับได้ ~1A)
- ไม่มีฟิวส์บนบอร์ด: วงจรหลอดใช้เบรกเกอร์บ้าน ส่วนหัวชาร์จมีฟิวส์ภายในอยู่แล้ว
- firmware ยังไม่มีโค้ดขับจอ OLED (งานแยก)
- ตำแหน่งด้านเข้าสายของ terminal block (J1 หันซ้าย, J2 หันขึ้น) อิงจาก footprint มาตรฐาน — ตรวจกับของจริงก่อนสั่ง
