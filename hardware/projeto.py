"""Lista de componentes e redes do esquema. Pinagem por função, conferida nos datasheets."""
from dataclasses import dataclass

V = "+5V"
G = "GND"

@dataclass
class Device:
    page: str
    ref: str
    part: str
    pos: tuple
    pins: tuple
    nets: tuple
    source: str = ""
    footprint: str = ""

pages = {
    "energia": "Alimentação, saída de emergência e potência",
    "visao": "Interface de visão e registro",
    "prazo": "Supervisor, captura e expiração",
    "score": "Aritmética e qualificação da amostra",
    "decisao": "Posição, prioridade e decisão NAND",
    "painel": "Diagnóstico decimal",
    "capacitores": "Desacoplamento local",
}
parts = []

def device(page, ref, part, x, y, names, nets, source="", footprint=""):
    pin_defs = []
    for p in names.split():
        name, kind = p.split(":") if ":" in p else (p, "i")
        pin_defs.append((name, kind))
    nets = tuple(nets.split()) if isinstance(nets, str) else tuple(nets)
    assert len(nets) == len(pin_defs), (ref, len(nets), len(pin_defs))
    assert all(n != "-" or k in ("o", "t", "p")
               for (_, k), n in zip(pin_defs, nets)), ref
    parts.append(Device(page, ref, part, (x, y), tuple(pin_defs), nets, source, footprint))

def chip(page, ref, part, x, y, names, nets, ds, package=""):
    names = names.split()
    for k, name in enumerate(names):
        if name in ("VCC", "GND", "VDD", "VSS"):
            names[k] += ":s"
    package = package or f"Package_DIP:DIP-{len(names)}_W7.62mm"
    device(page, ref, part, x, y, " ".join(names), nets, ds, package)

def resistor(page, ref, value, x, y, a, b):
    device(page, ref, value, x, y, "~:p ~:p", [a, b],
           footprint="Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal")

def capacitor(page, ref, value, x, y, a, b, polar=False):
    pins = "+:p -:p" if polar else "~:p ~:p"
    device(page, ref, value, x, y, pins, [a, b])

def conn(page, ref, part, x, y, signals):
    names = " ".join(f"{pin}:p" for pin, _ in signals)
    device(page, ref, part, x, y, names, [net for _, net in signals])

def diode(page, ref, part, x, y, cathode, anode):
    device(page, ref, part, x, y, "K:p A:p", [cathode, anode])

def pair_series(page, prefix, count, value, x, y, pairs, step=8):
    for i, (a,b) in enumerate(pairs):
        resistor(page, f"{prefix}{count+i}", value, x, y+i*step, a, b)

ti = "https://www.ti.com/lit/ds/symlink/"
nexperia = "https://assets.nexperia.com/documents/data-sheet/"
mcp = "https://ww1.microchip.com/downloads/en/DeviceDoc/11187f.pdf"
hc595 = "QB:o QC:o QD:o QE:o QF:o QG:o QH:o GND QH_SER:o CLR_N SCLK LOAD OE_N DATA QA:o VCC"
hc283 = "S1:o B1 A1 S0:o A0 B0 CIN GND COUT:o S3:o B3 A3 S2:o A2 B2 VCC"
quad = "1A 1B 1Y:o 2A 2B 2Y:o GND 3Y:o 3A 3B 4Y:o 4A 4B VCC"
triple = "1A 1B 2A 2B 2C 2Y:o GND 3Y:o 3A 3B 3C 1Y:o 1C VCC"
schmitt = "1A 1Y:o 2A 2Y:o 3A 3Y:o GND 4Y:o 4A 5Y:o 5A 6Y:o 6A VCC"

p = "energia"
conn(p, "J2", "Fonte isolada 12 V / 2 A", 35, 35, [("12V","+12V"),("0V",G)])
device(p, "F1", "Fusível 1,5 A T", 79, 35, "~:p ~:p", ["+12V","12V_F"])
device(p, "U21", "LM2596 ajustado em 5,00 V", 138, 35, "IN+:s IN-:s OUT+:a OUT-:p",
       ["12V_F",G,V,G], ti+"lm2596.pdf")
capacitor(p, "C1", "100 µF / 25 V", 210, 30, "12V_F", G, True)
capacitor(p, "C2", "470 µF / 10 V", 210, 43, V, G, True)
for i, (x, net) in enumerate(((250, "+12V"), (250,G), (250,"12V_F")), 1):
    device(p, f"#FLG0{i}", "PWR_FLAG", x, 26+13*i, "~:a", [net])
conn(p, "J3", "Contatos NC em série (incêndio e emergência)", 35, 82,
     [("12V_F","12V_F"),("RETORNO","MAG_PLUS")])
conn(p, "J4", "Eletroímã IPEC M150 12 V", 138, 82, [("+","MAG_PLUS"),("-","MAG_LOW")])
diode(p, "D1", "1N5822", 222, 82, "MAG_PLUS", "MAG_LOW")
resistor(p, "R1", "1,5 kΩ", 30, 117, "COIL", "GATE")
resistor(p, "R2", "100 kΩ", 30, 128, "GATE", G)
device(p, "Q1", "IRLZ44NPBF", 95, 120, "G:p D:p S:p", ["GATE","MAG_LOW",G],
       "https://www.infineon.com/part/IRLZ44N", "Package_TO_SOT_THT:TO-220-3_Vertical")
resistor(p, "R3", "1,2 kΩ", 30, 152, "ALARM", "BZ_BASE")
resistor(p, "R4", "100 kΩ", 30, 163, "BZ_BASE", G)
device(p, "Q2", "BC337-40", 95, 155, "C:p B:p E:p", ["BZ_LOW","BZ_BASE",G],
       "https://www.onsemi.com/pdf/datasheet/bc337-fsc-d.pdf", "Package_TO_SOT_THT:TO-92_Inline_Wide")
conn(p, "J5", "Buzzer ativo piezo 5 V", 167, 155, [("+",V),("-","BZ_LOW")])
conn(p, "J6", "Diagnóstico 5 V", 235, 137,
     [(s,s) for s in ["UNLOCK","ALARM","COIL","PRES_ACTIVE","ACTIVE","GND"]])

p = "visao"
conn(p, "J1", "XIAO ESP32S3 Sense", 34, 39,
     [("5V",V),("GND",G),("D0_GPIO1","SRC_DATA"),("D1_GPIO2","SRC_SCLK"),
      ("D3_GPIO4","SRC_LOAD"),("D4_GPIO5","SRC_WINDOW")])
pair_series(p, "R", 5, "10 kΩ", 39, 76, [(f"SRC_{s}",G) for s in ["DATA","SCLK","LOAD","WINDOW"]])
pair_series(p, "R", 36, "2,2 kΩ", 246, 35, [(f"SRC_{s}",s) for s in ["DATA","SCLK","LOAD","WINDOW"]], 12)
chip(p, "U1", "SN74HCT595N", 104, 53, hc595,
     "ID_D1 ID_D2 ID_D3 S0 S1 S2 S3 GND SERIAL_HI RESET_OK SCLK LOAD GND DATA ID_D0 +5V",
     ti+"sn74hct595.pdf")
chip(p, "U2", "SN74HCT595N", 182, 53, hc595,
     "PRESENT CANDIDATE TAG - - - - GND - RESET_OK SCLK LOAD GND SERIAL_HI - +5V",
     ti+"sn74hct595.pdf")
chip(p, "U3", "74HC173D", 104, 126,
     "OE1_N OE2_N Q0:t Q1:t Q2:t Q3:t CAP GND E1_N E2_N D3 D2 D1 D0 MR VCC",
     "BUS_OFF MR ID0 ID1 ID2 ID3 CAP GND GND GND ID_D3 ID_D2 ID_D1 ID_D0 MR +5V",
     nexperia+"74HC_HCT173.pdf", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm")
pair_series(p, "R", 9, "47 kΩ", 181, 108, [(f"ID{i}",G) for i in range(4)])
conn(p, "J7", "Chaves diagnóstico (fechar para +5V)", 181, 159,
     [("+5V",V),("BUS_OFF","BUS_OFF"),("DISP_SEL","DISP_SEL")])
pair_series(p, "R", 13, "10 kΩ", 248, 151, [("BUS_OFF",G),("DISP_SEL",G)])
conn(p, "J8", "Chaves LAB com jumper removível", 32, 143,
     [("+5V",V),("LUX0","LUX0"),("LUX1","LUX1"),("LIVE","LIVE")])
pair_series(p, "R", 15, "10 kΩ", 44, 161, [(s,G) for s in ["LUX0","LUX1","LIVE"]])

p = "prazo"
chip(p, "U20", "MCP100-475DI/TO", 31, 32, "RESET_N:o VDD VSS", "RESET_OK +5V GND",
     mcp, "Package_TO_SOT_THT:TO-92_Inline_Wide")
chip(p, "U4", "SN74HCT14N", 103, 59, schmitt,
     "CAP_RC CAP_INV CAP_INV CAP RESET_OK MR GND WINDOW_OK WINDOW_N WINDOW_N WINDOW - GND +5V",
     ti+"sn74hct14.pdf")
resistor(p, "R18", "10 kΩ", 30, 85, "LOAD", "CAP_RC")
capacitor(p, "C3", "1 nF", 30, 96, "CAP_RC", G)
chip(p, "U5", "74HC123D", 181, 59,
     "1A 1B 1RD_N 1Q_N:o 2Q:o 2CEXT:p 2REXT:p GND 2A 2B 2RD_N 2Q_N:o 1Q:o 1CEXT:p 1REXT:p VCC",
     "TAG +5V RESET_OK Q1_N - GND W2_RC GND GND TAG RESET_OK Q2_N - GND W1_RC +5V",
     nexperia+"74HC_HCT123.pdf", "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm")
resistor(p, "R19", "470 kΩ", 177, 114, V, "W1_RC")
resistor(p, "R20", "470 kΩ", 244, 114, V, "W2_RC")
capacitor(p, "C4", "4,7 µF filme / 16 V+", 177, 128, "W1_RC",G)
capacitor(p, "C5", "4,7 µF filme / 16 V+", 244, 128, "W2_RC",G)
diode(p, "D2", "1N5819", 177, 149, V, "W1_RC")
diode(p, "D3", "1N5819", 244, 149, V, "W2_RC")
chip(p, "U24", "SN74HC74N", 101, 111,
     "1CLR_N 1D 1CLK 1PRE_N 1Q:o 1Q_N:o GND 2Q_N:o 2Q:o 2PRE_N 2CLK 2D 2CLR_N VCC",
     "RESET_OK +5V CAP +5V HAS_FRAME - GND - - +5V GND GND GND +5V", ti+"sn74hc74.pdf")
conn(p, "J9", "Pontos de teste de temporização", 80, 147,
     [(s,s) for s in ["GND","LOAD","CAP","TAG","FRESH","RESET_OK"]])

p = "score"
chip(p, "U6", "CD74HC283E", 34, 52, hc283,
     "SUM1 LUX1 S1 SUM0 S0 LUX0 GND GND COUT SUM3 GND S3 SUM2 S2 GND +5V", ti+"cd74hc283.pdf")
chip(p, "U7", "SN74HC32N", 110, 52, quad,
     "SUM0 COUT SAT0 SUM1 COUT SAT1 GND SAT2 SUM2 COUT SAT3 SUM3 COUT +5V", ti+"sn74hc32.pdf")
chip(p, "U8", "CD74HC85E", 187, 52,
     "B3 LT_IN EQ_IN GT_IN GT:o EQ:o LT:o GND B0 A0 B1 A1 A2 B2 A3 VCC",
     "+5V GND +5V GND - - LT10 GND GND SAT0 +5V SAT1 SAT2 GND SAT3 +5V", ti+"cd74hc85.pdf")
chip(p, "U9", "SN74HC32N", 34, 119, quad,
     "ID1 ID2 ID12 ID0 ID3 ID03 GND IDNZ ID03 ID12 M12 M1 M2 +5V", ti+"sn74hc32.pdf")
chip(p, "U10", "SN74HC00N", 110, 119, quad,
     "ID3 ID12 IDLE9 LT10 LT10 SCORE_OK GND NLIVE LIVE LIVE ALARM ALARM_N ALARM_N +5V",
     ti+"sn74hc00.pdf")
chip(p, "U11", "SN74HC08N", 187, 119, quad,
     "IDLE9 IDNZ ID_OK M12 M3 TENS_RAW GND WINDOW_FRESH WINDOW_OK FRESH ACTIVE WINDOW_FRESH HAS_FRAME +5V",
     ti+"sn74hc08.pdf")
chip(p, "U12", "SN74HC11N", 253, 119, triple,
     "ACTIVE PRESENT DISP_VALID ID_OK SCORE_OK F GND PRES_ACTIVE ACTIVE PRESENT +5V DISP_VALID CANDIDATE +5V",
     ti+"sn74hc11.pdf")

p = "decisao"
conn(p, "J10", "Came Gray: três contatos para GND", 34, 32,
     [(s,s) for s in ["GR0","GR1","GR2","GND"]])
pair_series(p, "R", 21, "10 kΩ", 34, 53, [(V,f"GR{i}") for i in range(3)])
for i in range(3):
    capacitor(p, f"C{6+i}", "100 nF", 99, 42+i*10, f"GR{i}", G)
chip(p, "U13", "SN74HCT14N", 172, 46, schmitt,
     "GR0 NG0 NG0 BGRAY0 GR1 NG1 GND BGRAY1 NG1 NG2 GR2 B2 NG2 +5V", ti+"sn74hct14.pdf")
chip(p, "U14", "SN74HC86N", 244, 46, quad,
     "B2 BGRAY1 B1 B1 BGRAY0 B0 GND - GND GND - GND GND +5V", ti+"sn74hc86.pdf")
conn(p, "J11", "Contatos secos NA para GND", 34, 96,
     [(s,s) for s in ["FIRE_N","REX_N","LOCK_N","GND"]])
pair_series(p, "R", 24, "10 kΩ", 34, 123, [(V,s) for s in ["FIRE_N","REX_N","LOCK_N"]])
chip(p, "U15", "SN74HC148N", 103, 104,
     "I4_N I5_N I6_N I7_N EI_N A2_N:o A1_N:o GND A0_N:o I0_N I1_N I2_N I3_N GS_N:o EO_N:o VCC",
     "I4_N LOCK_N REX_N FIRE_N GND CODE2_N CODE1_N GND CODE0_N +5V +5V +5V +5V GS_N EO_N +5V",
     ti+"sn74hc148.pdf")
chip(p, "U16", "SN74HC10N", 175, 104, triple,
     "F LIVE F NLIVE CODE1_N ALARM_N GND FACE_N ELIGIBLE LOCK_N +5V I4_N CLOSED +5V",
     ti+"sn74hc10.pdf")
chip(p, "U17", "SN74HC27N", 244, 104, triple,
     "B2 B1 MR UNLOCK GND COIL GND TENS TENS_N GND GND CLOSED B0 +5V", ti+"sn74hc27.pdf")
chip(p, "U18", "SN74HC00N", 103, 163, quad,
     "CODE1_N FACE_N UNLOCK Q1_N Q2_N FRESH GND TENS_N DISP_VALID TENS_RAW ELIGIBLE I4_N I4_N +5V",
     ti+"sn74hc00.pdf")
conn(p, "J12", "Posição e causa (GS, EO ativos baixos)", 211, 158,
     [(s,s) for s in ["B0","B1","B2","CLOSED","CODE0_N","CODE1_N","CODE2_N","GS_N","EO_N","GND"]])

p = "painel"
chip(p, "U19", "SN74HC157N", 39, 51,
     "SEL 1A 1B 1Y:o 2A 2B 2Y:o GND 3Y:o 3B 3A 4Y:o 4B 4A G_N VCC",
     "DISP_SEL ID0 SAT0 M0 ID1 SAT1 M1 GND M2 SAT2 ID2 M3 SAT3 ID3 GND +5V",
     ti+"sn74hc157.pdf")
chip(p, "U22", "CD74HC283E", 120, 51, hc283,
     "BCD1 TENS_RAW M1 BCD0 M0 GND GND GND - BCD3 GND M3 BCD2 M2 TENS_RAW +5V",
     ti+"cd74hc283.pdf")
chip(p, "U23", "CD4511BE", 202, 51,
     "B C LT_N BL_N LE D A VSS e:o d:o c:o b:o a:o g:o f:o VDD",
     "BCD1 BCD2 +5V DISP_VALID GND BCD3 BCD0 GND SEGE SEGD SEGC SEGB SEGA SEGG SEGF +5V",
     ti+"cd4511b.pdf")
for idx, letter in enumerate("ABCDEFG"):
    resistor(p, f"R{27+idx}", "2,2 kΩ", 38+70*(idx//4), 96+10*(idx%4),
             f"SEG{letter}", f"UN_{letter}")
resistor(p, "R34", "2,7 kΩ", 38, 156, "TENS","DE_B")
resistor(p, "R35", "2,7 kΩ", 38, 167, "TENS","DE_C")
display = "e:p d:p CC1:p c:p dp:p b:p a:p CC2:p f:p g:p"
dsp = "https://www.kingbrightusa.com/images/catalog/spec/sc56-11srwa.pdf"
device(p, "DS1", "SC56-11SRWA · unidades", 206, 115, display,
       "UN_E UN_D GND UN_C - UN_B UN_A GND UN_F UN_G", dsp)
device(p, "DS2", "SC56-11SRWA · dezenas", 143, 152, display,
       "- - GND DE_C - DE_B - GND - -", dsp)

for i, part in enumerate(sorted((p for p in parts if p.ref.startswith("U")),
                                key=lambda p: int(p.ref[1:]))):
    capacitor("capacitores", f"C{20+i}", "100 nF", 26+55*(i//6), 34+23*(i%6), V, G)

assert len({p.ref for p in parts}) == len(parts)

# Interfaces de chicote. U21 é um módulo externo ligado por borne.
def terminal(size):
    return (f"TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-"
            f"{size}-5.08_1x{size:02}_P5.08mm_Horizontal")

def pin_header(size):
    return f"Connector_PinHeader_2.54mm:PinHeader_1x{size:02}_P2.54mm_Vertical"

pcb_footprints = {
    "F1": "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal",
    "U21": terminal(4),
    "D1": "Diode_THT:D_DO-201AD_P12.70mm_Horizontal",
    "D2": "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal",
    "D3": "Diode_THT:D_DO-41_SOD81_P7.62mm_Horizontal",
    "C1": "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm",
    "C2": "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm",
    "C3": "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm",
    "C4": "Capacitor_THT:C_Rect_L18.0mm_W11.0mm_P15.00mm_FKS3_FKP3",
    "C5": "Capacitor_THT:C_Rect_L18.0mm_W11.0mm_P15.00mm_FKS3_FKP3",
    **{f"C{i}": "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm" for i in range(6,9)},
    **{f"C{i}": "Capacitor_SMD:C_0805_2012Metric" for i in range(20,44)},
    **{f"R{i}": "Resistor_SMD:R_1206_3216Metric" for i in range(27,36)},
    **{f"DS{i}": "IFSP_LED:SC56-11SRWA" for i in (1,2)},
}
for part in parts:
    if part.ref.startswith("J"):
        pcb_footprints[part.ref] = terminal(2) if part.ref in {"J2","J3","J4"} else pin_header(len(part.pins))
    part.footprint = pcb_footprints.get(part.ref,part.footprint)
    assert part.ref.startswith("#") or part.footprint, part.ref
