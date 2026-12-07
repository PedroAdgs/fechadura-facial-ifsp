"""Gerador do esquema nativo KiCad. Edite projeto.py para alterações reproduzíveis."""
from collections import defaultdict
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
import json
import re

from projeto import pages, parts

HERE = Path(__file__).resolve().parent
LIB = "IFSP_LED"
VERSION = 20250114
GRID = 1.27
SHAPES = {"i": "input", "o": "output", "t": "tri_state",
          "p": "passive", "s": "power_in", "a": "power_out"}

def ident(text):
    return re.sub(r"[^A-Za-z0-9+_-]", "_", text)

def quote(s):
    return json.dumps(s, ensure_ascii=False)

def uid(key):
    return str(uuid5(NAMESPACE_URL, "ifsp-led-visao/" + key))

def pt(x, y):
    return f"{x:.2f} {y:.2f}"

def snap(x):
    return round(x / GRID) * GRID

def prop(key, val, x, y, size=1.15, hide=False):
    return (f'(property "{key}" {quote(val)} (at {pt(x,y)} 0) (effects '
            f'(font (size {size} {size})) {"(hide yes)" if hide else ""}))')

def pin_positions(pins, group):
    if len(pins) == 1:
        left, right = [0], []
    elif len(pins) == 2:
        left, right = [0], [1]
    else:
        left = [i for i, (_, kind) in enumerate(pins) if kind == "i"]
        right = [i for i, (_, kind) in enumerate(pins) if kind in ("o","t")]
        other = [i for i in range(len(pins)) if i not in left + right]
        if not left and not right:
            left, right = list(range((len(pins)+1)//2)), list(range((len(pins)+1)//2,len(pins)))
        else:
            for i in other:
                (left if len(left) <= len(right) else right).append(i)
    max_pins = max(len(left), len(right))
    half_height = GRID if group in ("pass", "flag") else (max_pins + 1) * GRID
    half_width = (1 if group == "pass" else 7) * GRID
    result = {}
    for sign, side in ((-1,left),(1,right)):
        for row, i in enumerate(side):
            result[i] = (sign*(half_width+2*GRID), (len(side)-1-2*row)*GRID,
                         0 if sign < 0 else 180)
    return result, half_width, half_height

def shape(p, name):
    if name == "PWR_FLAG":
        return "flag"
    if len(p.pins) == 2 and p.ref.startswith(("R","C","F","D")):
        return "pass"
    return "box"

def symbol(p, qualified=False):
    name = ident(p.part)
    group = shape(p,name)
    pos, w, h = pin_positions(p.pins,group)
    ref = "U" if p.ref.startswith("#") else re.match("[A-Z]+",p.ref)[0]
    libname = f"{LIB}:{name}" if qualified else name
    extra = "(power)" if group == "flag" else ""
    pin_display = "(pin_numbers hide) (pin_names hide)" if group in ("pass","flag") else "(pin_names (offset 0.70))"
    if group == "flag":
        draw = "(polyline (pts (xy -1.27 0) (xy 0 1.27) (xy 1.27 0) (xy 0 -1.27) (xy -1.27 0)) (stroke (width 0.20) (type default)) (fill (type none)))"
    elif group == "pass" and p.ref.startswith("C"):
        draw = ("(polyline (pts (xy -1.27 -1.38) (xy -1.27 1.38)) "
                "(stroke (width 0.25) (type default)) (fill (type none))) "
                "(polyline (pts (xy 1.27 -1.38) (xy 1.27 1.38)) "
                "(stroke (width 0.25) (type default)) (fill (type none)))")
        if p.pins[0][0] == "+":
            draw += (" (polyline (pts (xy -2.85 1.2) (xy -2.85 2.15)) "
                     "(stroke (width 0.18) (type default)) (fill (type none)))"
                     " (polyline (pts (xy -3.30 1.68) (xy -2.40 1.68)) "
                     "(stroke (width 0.18) (type default)) (fill (type none)))")
    elif group == "pass" and p.ref.startswith("D"):
        draw = ("(polyline (pts (xy -1.27 -1.27) (xy -1.27 1.27)) "
                "(stroke (width 0.24) (type default)) (fill (type none))) "
                "(polyline (pts (xy 1.27 -1.27) (xy -1.27 0) (xy 1.27 1.27) (xy 1.27 -1.27)) "
                "(stroke (width 0.24) (type default)) (fill (type none)))")
    else:
        draw = (f"(rectangle (start {pt(-w,h)}) (end {pt(w,-h)}) "
                "(stroke (width 0.25) (type default)) (fill (type background)))")
    lines = [f'(symbol {quote(libname)} {extra} {pin_display}',
             "(in_bom yes) (on_board yes)",
             prop("Reference", ref, 0, h+2.54, hide=group=="flag"),
             prop("Value", p.part, 0, -h-2.54),
             prop("Footprint", "", 0, 0, hide=True),
             prop("Datasheet", p.source, 0, 0, hide=True),
             f'(symbol "{name}_0_1" {draw})', f'(symbol "{name}_1_1"']
    for i, (label, kind) in enumerate(p.pins):
        x,y,angle = pos[i]
        lines.append(f'(pin {SHAPES[kind]} line (at {pt(x,y)} {angle}) (length 2.54) '
                     f'(name {quote(label)} (effects (font (size 0.95 0.95)))) '
                     f'(number "{i+1}" (effects (font (size 0.85 0.85)))))')
    return "\n".join(lines + ["))"])

def start(page, libs):
    label = pages.get(page, "Controlador para reconhecimento facial")
    return [f"(kicad_sch (version {VERSION}) (generator eeschema)",
            f'(uuid "{uid(page)}") (paper "A4")',
            f'(title_block (title {quote(label)}) (rev "1.0") '
            '(company "IFSP · Laboratório de Eletrônica Digital") (comment 1 "Protótipo acadêmico"))',
            "(lib_symbols", *(symbol(p,True) for p in libs.values()), ")"]

def write(page, entries):
    f = "fechadura.kicad_sch" if page == "root" else page+".kicad_sch"
    (HERE / f).write_text("\n".join(entries + [")",""]), encoding="utf-8")

def place(p, page):
    group = shape(p,ident(p.part))
    x,y = (snap(k) for k in p.pos)
    positions, w, h = pin_positions(p.pins,group)
    caption_gap = h + (1.70 if group=="pass" else 2.54)
    el = [f'(symbol (lib_id "{LIB}:{ident(p.part)}") (at {pt(x,y)} 0) (unit 1)',
          f'(in_bom yes) (on_board yes) (dnp no) (uuid "{uid(p.ref)}")',
          prop("Reference",p.ref,x,y-caption_gap,hide=group=="flag"),
          prop("Value",p.part,x,y+caption_gap,1.04),
          prop("Footprint",p.footprint,x,y,hide=True),
          prop("Datasheet",p.source,x,y,hide=True)]
    for i in range(1,len(p.pins)+1):
        el.append(f'(pin "{i}" (uuid "{uid(f"{p.ref}/pin{i}")}"))')
    el.append(f'(instances (project "fechadura" (path "/{uid("root")}/{uid("sheet-"+page)}" '
              f'(reference "{p.ref}") (unit 1)))))')
    for i, net in enumerate(p.nets):
        px,py,direction = positions[i]
        a,b = x+px,y-py
        key = f"{p.ref}/{i+1}"
        if net == "-":
            el.append(f'(no_connect (at {pt(a,b)}) (uuid "{uid(key+"/nc")}"))')
            continue
        end = a+(-2 if direction==0 else 2)*GRID
        el.append(f'(wire (pts (xy {pt(a,b)}) (xy {pt(end,b)})) (stroke (width 0) (type default)) '
                  f'(uuid "{uid(key+"/wire")}"))')
        angle = 180 if direction == 0 else 0
        justify = "right" if angle == 180 else "left"
        el.append(f'(global_label {quote(net)} (shape passive) (at {pt(end,b)} {angle}) '
                  f'(effects (font (size 0.94 0.94)) (justify {justify})) (uuid "{uid(key+"/net")}"))')
    return el

def annotation(content, x,y,size=1.27):
    return (f'(text {quote(content)} (at {pt(x,y)} 0) (effects (font (size {size} {size})) '
            f'(justify left)) (uuid "{uid(content+str(x)+str(y))}"))')

descriptions = {
    "energia": "J3 interrompe fisicamente a alimentação da bobina; use contatos NC apropriados para CC indutiva.",
    "visao": "J1 a 3,3 V nos sinais. J8 só é instalado na bancada. CAP captura ID após LOAD.",
    "prazo": "O supervisor libera RESET_OK; as duas bordas de TAG renovam o prazo com U5.",
    "score": "COUT satura a soma de 4 bits. LT10 é ativo alto abaixo de 10.",
    "decisao": "Ordenação no 148: I7 incêndio, I6 REX, I5 lockdown, I4 facial.",
    "painel": "Correção BCD com +6 a partir de 10. O dígito superior acende b e c.",
    "capacitores": "Instale C20 em U1, C21 em U2, e assim sucessivamente até C43 em U24, junto aos pinos de alimentação.",
}

by_page = defaultdict(list)
all_lib = {}
for p in parts:
    all_lib.setdefault(p.part,p)
    by_page[p.page].append(p)

root = start("root",{})
root.append(annotation("Fechadura eletrônica com visão embarcada",23,22,2.5))
root.append(annotation("Controlador MSI de bancada · entrada facial condicionada à prova de vida",23,33,1.6))
for i, (page,label) in enumerate(pages.items(), 1):
    x,y = snap(23+84*((i-1)%3)),snap(52+35*((i-1)//3))
    root.append(f'(sheet (at {pt(x,y)}) (size {pt(71.12,20.32)}) (stroke (width 0.25) (type default)) '
                f'(fill (color 0 0 0 0.0)) (uuid "{uid("sheet-"+page)}") '
                + prop("Sheetname",label,x+31,y-2.54)
                + prop("Sheetfile",page+".kicad_sch",x+25,y+22.86)
                + f'(instances (project "fechadura" (path "/{uid("root")}" (page "{i+1}")))))')
write("root",root)

for page, chunk in by_page.items():
    entries = start(page,{p.part:p for p in chunk})
    entries.append(annotation(descriptions[page],16,16,1.35))
    for p in chunk:
        entries.extend(place(p,page))
    write(page,entries)

(HERE / (LIB+".kicad_sym")).write_text(
    '(kicad_symbol_lib (version 20241209) (generator kicad_symbol_editor)\n'
    + "\n".join(symbol(p) for p in all_lib.values()) + "\n)\n",encoding="utf-8")
(HERE / "sym-lib-table").write_text(
    '(sym_lib_table (version 7) (lib (name "IFSP_LED") (type "KiCad") '
    '(uri "${KIPRJMOD}/IFSP_LED.kicad_sym") (options "") (descr "Símbolos do controlador")))\n')
