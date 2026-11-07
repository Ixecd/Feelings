#!/usr/bin/env python3
"""KiCad-10 .kicad_sch generator for tVNS T1 front-end. Label-based connectivity.
Handles multi-unit symbols (74HC04/08/00, LM393) by placing each unit separately.
Validate: kicad-cli sch export netlist --format kicadsexpr -o t1.net t1_frontend.kicad_sch
"""
import os, re

SYMS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols"
LIBFILE = {"Device":"Device.kicad_sym","Transistor_FET":"Transistor_FET.kicad_sym",
           "Transistor_BJT":"Transistor_BJT.kicad_sym","Amplifier_Operational":"Amplifier_Operational.kicad_sym",
           "Comparator":"Comparator.kicad_sym","Reference_Voltage":"Reference_Voltage.kicad_sym",
           "Regulator_Switching":"Regulator_Switching.kicad_sym",
           "Regulator_Linear":"Regulator_Linear.kicad_sym",
           "tvns_power":"tvns_power.kicad_sym",
           "74xx":"74xx.kicad_sym","Connector_Generic":"Connector_Generic.kicad_sym",
           "Connector":"Connector.kicad_sym","Analog_DAC":"Analog_DAC.kicad_sym",
           "power":"power.kicad_sym","Mechanical":"Mechanical.kicad_sym"}

def _extract(lib, name):
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, LIBFILE[lib])
    if not os.path.exists(p):
        p = os.path.join(SYMS, LIBFILE[lib])
    txt = open(p, encoding="utf-8").read()
    i = txt.find('(symbol "%s"' % name)
    if i < 0: raise SystemExit("not found %s:%s" % (lib, name))
    d = 0
    for j in range(i, len(txt)):
        if txt[j] == '(': d += 1
        elif txt[j] == ')':
            d -= 1
            if d == 0: return txt[i:j+1]

def _resolve(lib, name, d=0):
    blk = _extract(lib, name); m = re.search(r'\(extends "([^"]+)"\)', blk)
    if m and d < 6: return _resolve(lib, m.group(1), d+1)
    return blk, name

def lib_block(lib, name):
    blk, base = _resolve(lib, name)
    blk = re.sub(r'\(symbol "%s"' % re.escape(base), '(symbol "%s:%s"' % (lib, name), blk, count=1)
    blk = re.sub(r'\(symbol "%s_(\d+_\d+)"' % re.escape(base), lambda m: '(symbol "%s_%s"' % (name, m.group(1)), blk)
    return blk

def _subs(blk, base):
    out = []
    for m in re.finditer(r'\(symbol "%s_(\d+)_(\d+)"' % re.escape(base), blk):
        s = m.start(); d = 0
        for j in range(s, len(blk)):
            if blk[j] == '(': d += 1
            elif blk[j] == ')':
                d -= 1
                if d == 0: out.append((int(m.group(1)), blk[s:j+1])); break
    return out

def pins_units(lib, name):
    blk, base = _resolve(lib, name)
    common, units = {}, {}
    for u, sub in _subs(blk, base):
        for part in re.split(r'\(pin ', sub)[1:]:
            num = re.search(r'\(number\s+"([^"]+)"', part); at = re.search(r'\(at\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\)', part)
            if not (num and at): continue
            dst = common if u == 0 else units.setdefault(u, {})
            dst[num.group(1)] = (float(at.group(1)), float(at.group(2)))
    if not units: units = {1: common}; common = {}
    return common, units

def U_(n): return "00000000-0000-0000-0000-%012d" % n

def place(n, ref, lib, name, val, unit, x, y, fp):
    return f'''\t(symbol
\t\t(lib_id "{lib}:{name}")
\t\t(at {x} {y} 0)
\t\t(unit {unit})
\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)
\t\t(uuid "{U_(n)}")
\t\t(property "Reference" "{ref}" (at {x} {y-2.5} 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Value" "{val}" (at {x} {y+2.5} 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Footprint" "{fp}" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Datasheet" "~" (at {x} {y} 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(instances (project "feelings" (path "/{U_(1)}" (reference "{ref}") (unit {unit}))))
\t)'''

_L = [0]
def label(net, x, y):
    _L[0] += 1
    return f'''\t(label "{net}"
\t\t(at {x} {y} 0)
\t\t(effects (font (size 1.0 1.0)) (justify left bottom))
\t\t(uuid "{U_(700000+_L[0])}")
\t)'''

# ===== design: (ref, lib, sym, value, [(unit,x,y), ...]) =====
C = lambda *a: list(a)
COMPS = [
 ("Q1","Transistor_FET","BSS84","BSS84",C((1,60,40))),("Q2","Transistor_FET","BSS84","BSS84",C((1,60,70))),
 ("Q3","Transistor_FET","2N7002","2N7002",C((1,95,40))),("Q4","Transistor_FET","2N7002","2N7002",C((1,95,70))),
 ("Q5","Transistor_BJT","MMBT3904","MMBT3904",C((1,35,40))),("Q6","Transistor_BJT","MMBT3904","MMBT3904",C((1,35,70))),
 ("R1","Device","R","22k",C((1,75,20))),("R2","Device","R","22k",C((1,75,95))),
 ("D1","Device","D_Zener","12V",C((1,75,30))),("D2","Device","D_Zener","12V",C((1,75,85))),
 ("R3","Device","R","4.7k",C((1,25,40))),("R4","Device","R","4.7k",C((1,25,70))),
 ("R5","Device","R","100k",C((1,35,20))),("R6","Device","R","100k",C((1,35,95))),
 ("U3","Amplifier_Operational","MCP6001R","OPA171",C((1,60,130))),
 ("Q7","Transistor_FET","2N7002","2N7002",C((1,95,130))),("Q8","Transistor_BJT","MMBT3904","MMBT3904",C((1,35,130))),
 ("Q9","Transistor_FET","2N7002","2N7002",C((1,120,115))),
 ("R7","Device","R","2.2k",C((1,75,115))),("R8","Device","R","100k",C((1,110,140))),
 ("R9","Device","R","100R 1%",C((1,95,150))),("R10","Device","R","4.7k",C((1,135,105))),
 ("R11","Device","R","10k",C((1,25,130))),("R12","Device","R","100k",C((1,25,145))),
 ("C1","Device","C","0.47n",C((1,50,145))),
 ("RV1","Device","R_Potentiometer","1k",C((1,30,175))),
 ("R13","Device","R","100k 1%",C((1,45,175))),("R14","Device","R","10k 1%",C((1,55,175))),("R15","Device","R","10k",C((1,65,175))),
 ("C2","Device","C","4.7u/100V",C((1,130,40))),("D3","Device","D_Zener","36V",C((1,145,30))),("D4","Device","D_Zener","36V",C((1,145,50))),
 # --- low-side gate resistors + pulldowns ---
 ("R21","Device","R","22R",C((1,50,40))),("R22","Device","R","22R",C((1,50,70))),
 ("R23","Device","R","10k",C((1,45,55))),("R24","Device","R","10k",C((1,45,85))),
 # --- interface voltage sense: 4-resistor diff amp (bipolar, board-referenced) ---
 ("R31","Device","R","1M 0.1%",C((1,150,30))),("R32","Device","R","51k 0.1%",C((1,180,30))),
 ("R33","Device","R","1M 0.1%",C((1,150,60))),("R34","Device","R","51k 0.1%",C((1,180,60))),
 ("R35","Device","R","10k",C((1,120,90))),("R36","Device","R","10k",C((1,120,120))),
 ("R37","Device","R","100R",C((1,210,45))),
 ("C17","Device","C","100p",C((1,165,20))),("C18","Device","C","100p",C((1,165,50))),
 ("C19","Device","C","100n",C((1,225,45))),("C20","Device","C","100n",C((1,120,150))),
 ("C21","Device","C","100n",C((1,215,110))),
 ("U12","Amplifier_Operational","MCP6002-xSN","COS6002SR",None),
 ("J3","Connector_Generic","Conn_01x03","SENSE",C((1,360,270))),
 ("R43","Device","R","1k",C((1,240,270))),("C24","Device","C","100n",C((1,270,270))),
 # --- DAC 软调电流（MCP4725，3.3V 供电，I2C）---
 ("U14","Analog_DAC","MCP4725xxx-xCH","MCP4725",C((1,300,300))),
 ("R44","Device","R","62k 1%",C((1,330,300))),("R45","Device","R","10k",C((1,300,330))),
 ("R46","Device","R","10k",C((1,330,330))),("C25","Device","C","100n",C((1,360,300))),
 ("J5","Connector_Generic","Conn_01x03","VREF_SEL",C((1,390,330))),
 ("J6","Connector_Generic","Conn_01x04","I2C",C((1,420,330))),
 # logic (multi-unit)
 ("U1","74xx","74HC04","SN74HC04",None),               # 6 units, placed below
 ("U2","74xx","74LS08","SN74HC08",None),               # 4 units
 # safety
 ("U4","Comparator","LM393","LM393",None),             # 2 units
 ("U5","74xx","74HC00","SN74HC00",None),               # 4 units
 ("U6","74xx","74LS08","SN74HC08",None),               # 4 units
 ("U7","Reference_Voltage","TL431LP","TL431",C((1,270,300))),
 ("R16","Device","R","10k",C((1,250,250))),("R17","Device","R","39k 1%",C((1,250,320))),
 ("R18","Device","R","10k 1%",C((1,265,320))),("R19","Device","R","1k",C((1,285,300))),("R20","Device","R","10k",C((1,250,340))),
 ("J1","Connector_Generic","Conn_01x08","CTRL",C((1,360,180))),("J2","Connector_Generic","Conn_01x02","ELECTRODE",C((1,360,300))),
 ("C3","Device","C","100n",C((1,185,60))),("C4","Device","C","100n",C((1,185,105))),
 ("C5","Device","C","100n",C((1,320,60))),("C6","Device","C","100n",C((1,320,105))),
 ("C7","Device","C","100n",C((1,185,150))),("C8","Device","C","100n/50V",C((1,185,180))),
 # --- power: 1S Li-ion -> 30V boost (TPS61170) ---
 ("U9","tvns_power","TPS61170","TPS61170",C((1,600,80))),
 ("L1","Device","L","10uH",C((1,560,60))),
 ("D5","Device","D_Schottky","B360A",C((1,640,60))),
 ("R27","Device","R","234k",C((1,640,100))),
 ("R28","Device","R","10k",C((1,640,120))),
 ("R29","Device","R","10k",C((1,600,120))),
 ("C9","Device","C","4.7n",C((1,600,140))),
 ("C10","Device","C","10u",C((1,540,100))),
 ("C11","Device","C","22u/50V",C((1,680,80))),
 ("J4","Connector_Generic","Conn_01x02","BAT",C((1,540,140))),
 # --- power: 5V buck (LMR16006YQ5) + 3.3V LDO (AMS1117) ---
 ("U10","Regulator_Switching","LMR16006YQ5","LMR16006Y",C((1,720,80))),
 ("L2","Device","L","22uH",C((1,720,60))),
 ("D6","Device","D_Schottky","B360A",C((1,760,80))),
 ("C12","Device","C","100n",C((1,700,100))),
 ("C13","Device","C","4.7u/50V",C((1,680,120))),
 ("C14","Device","C","22u",C((1,780,100))),
 ("U11","Regulator_Linear","AMS1117-3.3","AMS1117-3.3",C((1,720,140))),
 ("C15","Device","C","10u",C((1,690,160))),
 ("C16","Device","C","10u",C((1,760,160))),
 # --- bench: 30V bleeder + test points ---
 ("R30","Device","R","1M",C((1,600,180))),
 ("TP1","Connector","TestPoint","VS",C((1,520,220))),
 ("TP2","Connector","TestPoint","+5V",C((1,570,220))),
 ("TP3","Connector","TestPoint","VDDA",C((1,620,220))),
 ("TP4","Connector","TestPoint","VBAT",C((1,670,220))),
 ("TP5","Connector","TestPoint","VZ_OUT",C((1,720,220))),
 # --- J1 电平转换（3.3V 进 / 5V 逻辑）+ 输入下拉 ---
 ("U13","74xx","74AHCT125","SN74AHCT125",None),
 ("R40","Device","R","100k",C((1,600,250))),("R41","Device","R","100k",C((1,640,250))),
 ("R42","Device","R","100k",C((1,680,250))),
 ("C22","Device","C","100n",C((1,720,250))),
 ("C23","Device","C","1u",C((1,760,250))),
 # --- Q7 栅极钳位 + buck FB 分压 ---
 ("D8","Device","D_Zener","12V",C((1,110,175))),
 ("R38","Device","R","54.9k 1%",C((1,700,200))),("R39","Device","R","10k 1%",C((1,740,200))),
 # --- bench input protection: polyfuse + TVS (VS / VBAT) ---
 ("F1","Device","Fuse","0.5A/30V",C((1,520,60))),("F2","Device","Fuse","0.1A/60V",C((1,520,90))),
 ("D7","Device","D_TVS","SMAJ5.0A",C((1,520,120))),
 # --- ERC power flags (no BOM / no board) ---
 ("#FLG1","power","PWR_FLAG","VS",C((1,760,60))),
 ("#FLG2","power","PWR_FLAG","+5V",C((1,760,90))),
 ("#FLG4","power","PWR_FLAG","VBAT",C((1,760,150))),
 ("#FLG5","power","PWR_FLAG","GND",C((1,760,180))),
]
# unit placements for the multi-unit ICs: ref -> [(unit,x,y),...]
UNITS = {
 "U1": [(1,200,40),(2,200,70),(3,200,100),(4,235,40),(5,235,70),(6,235,100)],
 "U2": [(1,200,160),(2,230,160),(3,200,190),(4,230,190)],
 "U4": [(1,470,150),(2,470,200)],
 "U5": [(1,270,40),(2,300,40),(3,270,70),(4,300,70)],
 "U6": [(1,270,160),(2,300,160),(3,270,190),(4,300,190)],
 "U12":[(1,190,30),(2,190,95)],
 "U13":[(1,600,200),(2,650,200),(3,600,240),(4,650,240)],
}
URES = {}
for _c in COMPS:
    URES[_c[0]] = _c[4] if _c[4] is not None else list(UNITS[_c[0]])

# ---- block-based re-layout (big spacing so the PCB drop is spread out) ----
BLOCKS = {
 "bridge": ["Q5","Q1","Q3","Q6","Q2","Q4","R3","R5","R1","D1","R4","R6","R2","D2","R21","R23","R22","R24"],
 "protect":["C2","D3","D4","J2"],
 "sink":   ["U3","Q7","Q8","Q9","D8","R9","R7","R8","R10","R11","R12","C1","RV1","R13","R14","R15"],
 "safety": ["U4","U5","U6","U7","R16","R17","R18","R19","R20","C23"],
 "logic":  ["U13","R40","R41","R42","C22","U1","U2"],
 "sense":  ["U12","R31","R32","R33","R34","R35","R36","R37","R43","U14","R44","R45","R46","C25",
            "C17","C18","C19","C20","C21","C24","J5","J6"],
 "io":     ["J1","J3"],
 "decoup": ["C3","C4","C5","C6","C7","C8"],
 "power":  ["U9","L1","D5","R27","R28","R29","C9","C10","C11","J4",
            "U10","L2","D6","C12","C13","C14","U11","C15","C16","R30",
            "F1","F2","D7","R38","R39","#FLG1","#FLG2","#FLG4","#FLG5"],
 "probe":  ["TP1","TP2","TP3","TP4","TP5"],
}
BLOCK_POS = {"bridge":(80,80),"protect":(80,400),"sink":(480,80),"logic":(880,80),
             "safety":(880,400),"sense":(480,400),"io":(1200,80),"decoup":(1200,300),
             "power":(480,600),"probe":(480,760)}
_NC, _DX, _DY = 5, 50, 50
def relayout():
    out = {}
    for b, (ox, oy) in BLOCK_POS.items():
        col = row = 0
        for ref in BLOCKS[b]:
            us = [u for u, _, _ in URES[ref]]; span = max(1, len(us))
            if col + span > _NC: col, row = 0, row + 1
            for i, uu in enumerate(us):
                out.setdefault(ref, []).append((uu, ox + (col + i) * _DX, oy + row * _DY))
            col += span
            if col >= _NC: col, row = 0, row + 1
    return out
LAYOUT = relayout()

FP = {
 "Q1":"Package_TO_SOT_SMD:SOT-23","Q2":"Package_TO_SOT_SMD:SOT-23",
 "Q3":"Package_TO_SOT_SMD:SOT-23","Q4":"Package_TO_SOT_SMD:SOT-23",
 "Q5":"Package_TO_SOT_SMD:SOT-23","Q6":"Package_TO_SOT_SMD:SOT-23",
 "Q7":"Package_TO_SOT_SMD:SOT-23","Q8":"Package_TO_SOT_SMD:SOT-23",
 "Q9":"Package_TO_SOT_SMD:SOT-23","U3":"Package_TO_SOT_SMD:SOT-23-5",
 "U4":"Package_SO:SOIC-8_3.9x4.9mm_P1.27mm","U7":"Package_TO_SOT_SMD:SOT-23",
 "U1":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm","U2":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
 "U5":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm","U6":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
 "J1":"Connector_PinHeader_2.54mm:PinHeader_1x08_P2.54mm_Vertical_SMD_Pin1Left",
 "J2":"Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical_SMD_Pin1Left",
 "RV1":"Potentiometer_SMD:Potentiometer_Bourns_3224W_Vertical",
 "R9":"Resistor_SMD:R_1206_3216Metric","R7":"Resistor_SMD:R_1206_3216Metric",
 "D8":"Diode_SMD:D_SOD-123",
 "U13":"Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
 "C2":"Capacitor_SMD:C_1812_4532Metric",
 "C10":"Capacitor_SMD:C_0805_2012Metric","C11":"Capacitor_SMD:C_1812_4532Metric",
 "C13":"Capacitor_SMD:C_1206_3216Metric","C14":"Capacitor_SMD:C_1210_3225Metric",
 "C15":"Capacitor_SMD:C_0805_2012Metric","C16":"Capacitor_SMD:C_0805_2012Metric",
 "D1":"Diode_SMD:D_SOD-123","D2":"Diode_SMD:D_SOD-123",
 "D3":"Diode_SMD:D_SMA","D4":"Diode_SMD:D_SMA",
 "J3":"Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
 "U9":"Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm",
 "L1":"Inductor_SMD:L_1210_3225Metric",
 "D5":"Diode_SMD:D_SMA",
 "U10":"Package_TO_SOT_SMD:SOT-23-6",
 "L2":"Inductor_SMD:L_1210_3225Metric",
 "D6":"Diode_SMD:D_SMA",
 "U11":"Package_TO_SOT_SMD:SOT-223-3_TabPin2",
 "TP1":"TestPoint:TestPoint_Pad_D1.5mm","TP2":"TestPoint:TestPoint_Pad_D1.5mm",
 "TP3":"TestPoint:TestPoint_Pad_D1.5mm","TP4":"TestPoint:TestPoint_Pad_D1.5mm",
 "TP5":"TestPoint:TestPoint_Pad_D1.5mm",
 "U12":"Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
 "F1":"Fuse:Fuse_1812_4532Metric","F2":"Fuse:Fuse_1812_4532Metric",
 "D7":"Diode_SMD:D_SMA",
 "J3":"Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical_SMD_Pin1Left",
 "J5":"Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical_SMD_Pin1Left",
 "J6":"Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical_SMD_Pin1Left",
 "U14":"Package_TO_SOT_SMD:SOT-23-6",
 "J4":"Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical_SMD_Pin1Left",
}
def fp_of(ref):
    if ref in FP: return FP[ref]
    if ref and ref[0]=="R": return "Resistor_SMD:R_0805_2012Metric"
    if ref and ref[0]=="C": return "Capacitor_SMD:C_0603_1608Metric"
    return ""

NETS = {
 "VS":   [("Q1","2"),("Q2","2"),("R1","1"),("R2","1"),("D1","2"),("D2","2"),
          ("U3","5"),("C8","1"),("D5","1"),("C11","1"),("R27","1"),
          ("U10","5"),("U10","4"),("C13","1"),("R30","1"),("TP1","1"),("F2","2"),("#FLG1","1")],
 "GND":  [("#FLG5","1"),("D7","2"),("Q5","2"),("Q6","2"),("R5","2"),("R6","2"),("U3","2"),("R9","2"),("R8","2"),
          ("Q8","2"),("R12","2"),("C1","2"),("RV1","1"),("R14","2"),
          ("U1","7"),("U2","7"),("U1","9"),("U1","11"),("U1","13"),
          ("U5","7"),("U6","7"),("U5","9"),("U5","10"),("U5","12"),("U5","13"),
          ("U6","4"),("U6","5"),("U6","9"),("U6","10"),("U6","12"),("U6","13"),
          ("U4","4"),("U4","5"),("U4","6"),("U7","2"),("R18","2"),
          ("J1","4"),("C3","2"),("C4","2"),("C5","2"),("C6","2"),("C7","2"),("C8","2"),
          ("R23","2"),("R24","2"),("U12","4"),("R36","2"),("C19","2"),("C20","2"),
          ("C21","2"),("C24","2"),("J3","2"),("R40","2"),("R41","2"),("R42","2"),("C22","2"),
          ("R39","2"),("C23","2"),("U14","2"),("C25","2"),("J6","2"),("U14","6"),("U13","1"),("U13","4"),("U13","10"),("U13","13"),("U13","12"),("U13","7"),
          ("C9","2"),("C10","2"),("C11","2"),("R28","2"),("U9","3"),("J4","2"),
          ("U10","2"),("C13","2"),("C14","2"),("D6","2"),("U11","1"),("C15","2"),("C16","2"),
          ("R30","2")],
 "VBAT": [("F1","2"),("U9","6"),("U9","5"),("L1","1"),("C10","1"),("TP4","1"),("#FLG4","1")],
 "VBAT_IN":[("J1","2"),("J4","1"),("F1","1"),("D7","1")],
 "VS_IN": [("J1","1"),("F2","1")],
 "BOOST_SW":   [("L1","2"),("U9","4"),("D5","2")],
 "BOOST_FB":   [("U9","1"),("R27","2"),("R28","1")],
 "BOOST_COMP": [("U9","2"),("R29","1")],
 "BOOST_RC":   [("R29","2"),("C9","1")],
 "BUCK_SW":    [("U10","6"),("L2","1"),("D6","1"),("C12","2")],
 "BUCK_CB":    [("U10","1"),("C12","1")],
 "BUCK_FB":    [("U10","3"),("R38","2"),("R39","1")],
 "+5V":  [("J1","3"),("U1","14"),("U2","14"),("U5","14"),("U6","14"),("U4","8"),
          ("R16","1"),("R19","1"),("R20","1"),("RV1","3"),
          ("C3","1"),("C4","1"),("C5","1"),("C6","1"),("C7","1"),("#FLG2","1"),
          ("L2","2"),("C14","1"),("U11","3"),("C15","1"),("TP2","1"),("R38","1"),
          ("U13","14"),("C22","1")],
 "VDDA": [("R10","1"),("U11","2"),("C16","1"),("TP3","1"),("U12","8"),("R35","1"),("C21","1"),
          ("U14","3"),("R45","1"),("R46","1"),("C25","1"),("J6","1")],
 "A1":   [("U2","8"),("R3","1"),("R21","1")],
 "A2":   [("U2","11"),("R4","1"),("R22","1")],
 "LG1":  [("R22","2"),("Q3","1"),("R23","1")],
 "LG2":  [("R21","2"),("Q4","1"),("R24","1")],
 "G1":   [("Q1","1"),("R1","2"),("D1","1"),("Q5","3")],
 "G2":   [("Q2","1"),("R2","2"),("D2","1"),("Q6","3")],
 "MID1": [("Q1","3"),("Q3","3"),("C2","1")],
 "MID2": [("Q2","3"),("Q4","3"),("D3","2"),("D4","2"),("J2","2"),("R33","1")],
 "B":    [("Q3","2"),("Q4","2"),("Q7","3")],
 "S":    [("Q7","2"),("R9","1"),("U3","4"),("Q9","2"),("U4","3"),("D8","2"),("R43","1")],
 "SDA":  [("U14","4"),("R45","2"),("J6","3")],
 "SCL":  [("U14","5"),("R46","2"),("J6","4")],
 "VREF_OUT":[("U14","1"),("R44","1")],
 "QG":   [("Q7","1"),("R7","2"),("R8","1"),("D8","1")],
 "OUT":  [("U3","1"),("R7","1")],
 "INP":  [("U3","3"),("Q8","3"),("R15","2"),("C1","1")],
 "LH1B": [("R3","2"),("Q5","1"),("R5","1")],
 "LH2B": [("R4","2"),("Q6","1"),("R6","1")],
 "ENB":  [("R11","1"),("Q9","1"),("U1","6")],
 "QDB":  [("Q8","1"),("R11","2"),("R12","1")],
 "VN":   [("RV1","2"),("R13","1")],
 "VN_MAN":[("R13","2"),("J5","1")],
 "VN_DAC":[("R44","2"),("J5","3")],
 "VN2":  [("J5","2"),("R14","1"),("R15","1")],
 "EL1":  [("C2","2"),("D3","1"),("D4","1"),("J2","1"),("R31","1")],
 "AWD":  [("R10","2"),("Q9","3")],
 "VZP":   [("R31","2"),("R32","1"),("U12","2"),("C17","1")],
 "VZN":   [("R33","2"),("R34","1"),("U12","3"),("C18","1")],
 "VZ_OUT":[("U12","1"),("R32","2"),("C17","2"),("R37","1")],
 "VREF":  [("R35","2"),("R36","1"),("U12","5"),("C20","1")],
 "VREF_B":[("U12","6"),("U12","7"),("R34","2"),("C18","2")],
 "ADC_IN":[("R37","2"),("C19","1"),("J3","1"),("TP5","1")],
 "I_SENSE":[("R43","2"),("C24","1"),("J3","3")],
 "IN1":  [("J1","5"),("U13","2"),("R40","1")],
 "IN2":  [("J1","6"),("U13","5"),("R41","1")],
 "IN1_L":[("U13","3"),("U1","1"),("U2","2")],
 "IN2_L":[("U13","6"),("U1","3"),("U2","5")],
 "EN_MCU_L":[("U13","8"),("U6","1")],
 "IN1B": [("U1","2"),("U2","13")],
 "IN2B": [("U1","4"),("U2","10")],
 "N1":   [("U2","3"),("U2","9")],
 "N2":   [("U2","6"),("U2","12")],
 "EN_MCU":  [("J1","7"),("U13","9"),("R42","1")],
 "EN_SAFE": [("U5","3"),("U5","4"),("U6","2")],
 "EN_OUT":  [("U6","3"),("U1","5"),("U2","1"),("U2","4")],
 "TRIP_CMP":[("U4","1"),("R16","2"),("U5","1")],
 "QLB":     [("U5","6"),("U5","2")],
 "TRIP_RST":[("U5","5"),("J1","8"),("R20","2"),("C23","1")],
 "VREF60":  [("U4","2"),("R17","2"),("R18","1")],
 "TL_K":    [("U7","1"),("U7","3"),("R19","2"),("R17","1")],
}

MECH = [  # no-pin parts: mounting holes + fiducials (schematic 2D位置无电学意义)
 ("H1","MountingHole:MountingHole_2.7mm_M2.5",1210,620),("H2","MountingHole:MountingHole_2.7mm_M2.5",1390,620),
 ("H3","MountingHole:MountingHole_2.7mm_M2.5",1210,760),("H4","MountingHole:MountingHole_2.7mm_M2.5",1390,760),
 ("FID1","Fiducial:Fiducial_1mm_Mask2mm",1300,590),("FID2","Fiducial:Fiducial_1mm_Mask2mm",1210,690),
 ("FID3","Fiducial:Fiducial_1mm_Mask2mm",1390,690),
]

def build(path):
    libs = {}
    for _r, lib, nm, _v, _u in COMPS: libs["%s:%s" % (lib, nm)] = lib_block(lib, nm)
    for _nm in ("MountingHole","Fiducial"):
        libs["Mechanical:%s" % _nm] = lib_block("Mechanical", _nm)
    libtxt = "\n".join("\t\t" + s.replace("\n", "\n\t\t") for s in libs.values())
    body = ""; n = 0
    coord = {}; conf = []; pincoord = {}
    for ref, lib, nm, val, _ignore in COMPS:
        common, pu = pins_units(lib, nm)
        units = list(LAYOUT[ref])
        maxu = max(pu.keys())
        if maxu not in {u for u, _, _ in units}:
            units = units + [(maxu, units[0][1], units[0][2] + 35)]
        for unit, x, y in units:
            n += 1
            body += place(n, ref, lib, nm, val, unit, x, y, fp_of(ref)) + "\n"
            pins = pu.get(unit, {})
            for pin, (px, py) in pins.items():
                pincoord[(ref, pin)] = (round(x+px, 3), round(y-py, 3))
    for _ref, _fp, _x, _y in MECH:
        n += 1
        _nm = "Fiducial" if _ref.startswith("FID") else "MountingHole"
        body += place(n, _ref, "Mechanical", _nm, "FID" if _ref.startswith("FID") else "M2.5",
                      1, _x, _y, _fp) + "\n"
    bad = []
    for net, nodes in NETS.items():
        for ref, pin in nodes:
            if (ref, pin) not in pincoord: bad.append((net, ref, pin)); continue
            c = pincoord[(ref, pin)]
            if c in coord and coord[c] != net: conf.append((c, coord[c], net))
            coord[c] = net
            body += label(net, c[0], c[1]) + "\n"
    if bad: raise SystemExit("BAD pins: %s" % bad)
    if conf: print("!! COORD CONFLICTS (%d): %s" % (len(conf), conf[:12]))
    else: print("no coord conflicts")
    out = f'''(kicad_sch
\t(version 20260306)
\t(generator "eeschema")
\t(generator_version "10.0")
\t(uuid "{U_(1)}")
\t(paper "A0")
\t(lib_symbols
{libtxt}
\t)
{body}\t(sheet_instances
\t\t(path "/" (page "1"))
\t)
\t(embedded_fonts no)
)
'''
    open(path, "w").write(out)
    print("wrote", path, "| instances", n, "| labels", _L[0], "| nets", len(NETS))

if __name__ == "__main__":
    build("t1_frontend.kicad_sch")
