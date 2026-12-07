"""Posicionamento inicial a partir da netlist KiCad e importação da sessão roteada."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET

import pcbnew as pcb
from modelos_3d import attach as attach_3d

ROOT = Path(__file__).resolve().parent
ORIGIN = (25,25)
SIZE = (176,116)
BOARD_HOLES = ((4.5,4.5),(171.5,4.5),(4.5,111.5),(171.5,111.5))
POWER = {"+12V","12V_F","MAG_PLUS","MAG_LOW"}
PLACEMENT = {
    "J2":(12.6,9), "F1":(40,19), "U21":(26,9), "J3":(64,7.8), "J4":(82,7.8),
    "D1":(72,17), "C1":(65,24), "C2":(42,29),
    "Q1":(80,25), "R1":(70,30,180), "R2":(78,31),
    "J1":(6,38), "J7":(6,99), "J8":(6,75), "J9":(24,110,90),
    "J10":(138,11,90), "J11":(151,23,90), "J12":(170,41),
    "J6":(170,77), "J5":(164,106,90), "Q2":(155,100),
    "R3":(160,91,180), "R4":(160,107,180),
    "U1":(31,35), "U2":(44,36), "U3":(59,44),
    "U4":(27,64), "U5":(48,77), "U6":(72,37), "U7":(89,37),
    "U8":(105,35), "U9":(72,62), "U10":(87,63), "U11":(102,61),
    "U12":(117,62), "U13":(136,36), "U14":(152,38), "U15":(132,63),
    "U16":(144,64), "U17":(156.5,62), "U18":(119,36),
    "U19":(72,88), "U20":(16,62), "U22":(87,88), "U23":(102,87),
    "U24":(27,86), "DS1":(143,102), "DS2":(124,102),
    "R5":(9.5,35), "R6":(9.5,41), "R7":(9.5,47), "R8":(9.5,53),
    "R36":(19.5,37), "R37":(19.5,43), "R38":(19.5,49), "R39":(19.5,55),
    "R9":(54.5,34), "R10":(60,51), "R11":(60,56), "R12":(60,61),
    "R13":(10,96), "R14":(10,103), "R15":(10,73), "R16":(10,79), "R17":(10,85),
    "R18":(31,58,180), "C3":(15,68),
    "C4":(39,65), "C5":(40,90), "R19":(59,68), "R20":(59,87),
    "D2":(57,74), "D3":(57,80),
    "R21":(128,17), "R22":(141,18), "R23":(155,17),
    "C6":(130,25), "C7":(138,25), "C8":(145,25),
    "R24":(164,23), "R25":(164,28), "R26":(164,33),
    "R27":(116,89), "R28":(121,89), "R29":(126,89), "R30":(131,89),
    "R31":(136,89), "R32":(141,89), "R33":(146,89),
    "R34":(123,113), "R35":(128,113),
}

def mm(x,y):
    return pcb.VECTOR2I(pcb.FromMM(x),pcb.FromMM(y))

def absolute(x,y):
    return mm(x+ORIGIN[0],y+ORIGIN[1])

def foot(name,library_path):
    library, part = name.split(":")
    folder = ROOT / "IFSP_LED.pretty" if library=="IFSP_LED" else library_path / (library+".pretty")
    item = pcb.FootprintLoad(str(folder),part)
    if item is None:
        raise ValueError(f"Pegada indisponível: {name}")
    item.SetFPIDAsString(name)
    return item

def set_text(item,size,stroke):
    item.SetTextSize(mm(size,size))
    item.SetTextThickness(pcb.FromMM(stroke))

def text(board,label,x,y,layer=pcb.F_SilkS,size=1.0):
    item=pcb.PCB_TEXT(board)
    item.SetText(label)
    item.SetLayer(layer)
    item.SetPosition(absolute(x,y))
    if layer == pcb.B_SilkS:
        item.SetMirrored(True)
    set_text(item,size,0.15 if size>=1 else 0.12)
    board.Add(item)

def at(item,coords):
    x,y,*r=coords
    item.SetOrientationDegrees(r[0] if r else 0)
    item.SetPosition(absolute(x,y))

def supply_spines(board):
    """Caminhos dedicados à câmera e ao retorno do eletroímã."""
    routes = [
        ("+5V",pcb.B_Cu,[(36.16,9),(33.16,12),(20,12),(7,25),(7,37),(6,38)]),
        ("GND",pcb.F_Cu,[(41.24,9),(43.24,11),(39.24,15),(22,15),(3,34),(3,39.54),(4,40.54),(6,40.54)]),
        ("GND",pcb.B_Cu,[(85.08,25),(91,19.08),(91,5.6),(87.3,1.9),
                         (20.68,1.9),(17.68,4.9),(17.68,9)]),
    ]
    for name,layer,points in routes:
        for start,end in zip(points,points[1:]):
            track=pcb.PCB_TRACK(board)
            track.SetStart(absolute(*start))
            track.SetEnd(absolute(*end))
            track.SetLayer(layer)
            track.SetWidth(pcb.FromMM(1.2))
            track.SetNet(board.FindNet(name))
            track.SetLocked(True)
            board.Add(track)

def make_board(netlist,library_path):
    document=ET.parse(netlist)
    mapping={}
    board=pcb.BOARD()
    board.SetCopperLayerCount(2)
    nets={}
    for net in document.findall("./nets/net"):
        name=net.get("name")
        info = pcb.NETINFO_ITEM(board,name)
        board.Add(info)
        nets[name]=info
        for pin in net.findall("node"):
            mapping[(pin.get("ref"),pin.get("pin"))]=info

    devices={}
    deferred=[]
    footprints = document.findall("./components/comp")
    references = {el.get("ref") for el in footprints}
    decouplers = {f"C{i}" for i in range(20,44)}
    assert set(PLACEMENT) | decouplers == references, (references-set(PLACEMENT)-decouplers,set(PLACEMENT)-references)
    for item in footprints:
        ref=item.get("ref")
        fp=foot(item.findtext("footprint"),library_path)
        fp.SetReference(ref)
        fp.SetValue(item.findtext("value"))
        path=pcb.KIID_PATH()
        for uuid in (item.find("sheetpath").get("tstamps")+item.findtext("tstamps")).strip("/").split("/"):
            path.push_back(pcb.KIID(uuid))
        fp.SetPath(path)
        fp.SetSheetfile(item.find("./property[@name='Sheetfile']").get("value"))
        fp.SetSheetname(item.find("./property[@name='Sheetname']").get("value"))
        fp.GetField("Datasheet").SetText(item.findtext("datasheet",""))
        fp.Value().SetVisible(False)
        board.Add(fp)
        devices[ref]=fp
        model_pins = {p for r,p in mapping if r==ref}
        assert {pad.GetNumber() for pad in fp.Pads()} == model_pins,(ref,model_pins)
        for pad in fp.Pads():
            pad.SetNet(mapping[ref,pad.GetNumber()])
            if (ref,pad.GetNumber()) in {("U4","13"),("J1","2"),("U11","7"),("U15","8")}:
                pad.SetLocalZoneConnection(pcb.ZONE_CONNECTION_FULL)
        if ref in decouplers:
            deferred.append(fp)
        else:
            at(fp,PLACEMENT[ref])
            if ref in {f"R{i}" for i in range(27,36)}:
                fp.Flip(fp.GetPosition(),pcb.FLIP_DIRECTION_LEFT_RIGHT)
            set_text(fp.Reference(),1.0,0.15)

    for fp in deferred:
        ref=fp.GetReference()
        num=int(ref[1:])-19
        u=devices[f"U{num}"]
        vcc=[p for p in u.Pads() if p.GetNetname()=="+5V"]
        assert vcc, u.GetReference()
        pad=vcc[0].GetPosition()
        x,y=pcb.ToMM(pad.x)-ORIGIN[0],pcb.ToMM(pad.y)-ORIGIN[1]
        if num in (3,5):
            coords = (x-0.6,y-0.4)
        elif num==20:
            coords=(x,y+3.3)
        elif num==21:
            coords=(x,y+5.3)
        else:
            coords=(x-2.9,y-1.3)
        at(fp,coords)
        fp.Flip(fp.GetPosition(),pcb.FLIP_DIRECTION_LEFT_RIGHT)
        fp.Reference().SetVisible(False)
        if ref!="C39":  # O lado B.Fab conserva a referência no local apertado.
            text(board,ref,coords[0],coords[1]+1.55,pcb.B_SilkS,1.0)

    for ref,coords in {"J11":(157.7,21), "U5":(48,70), "J3":(58.8,5), "J4":(76.8,5)}.items():
        devices[ref].Reference().SetPosition(absolute(*coords))

    for i,(x,y) in enumerate(BOARD_HOLES,1):
        fp=foot("MountingHole:MountingHole_3.2mm_M3",library_path)
        fp.SetReference(f"H{i}")
        fp.SetAttributes(pcb.FP_BOARD_ONLY|pcb.FP_EXCLUDE_FROM_BOM|pcb.FP_EXCLUDE_FROM_POS_FILES)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        at(fp,(x,y))
        board.Add(fp)
    w,h=SIZE
    outline=pcb.PCB_SHAPE(board)
    outline.SetShape(pcb.SHAPE_T_RECT)
    outline.SetStart(absolute(0,0))
    outline.SetEnd(absolute(w,h))
    outline.SetWidth(pcb.FromMM(0.05))
    outline.SetLayer(pcb.Edge_Cuts)
    board.Add(outline)
    title=board.GetTitleBlock()
    title.SetTitle("IFSP | Fechadura com visão — placa de bancada")
    title.SetRevision("PCB 1.0")
    board.SetTitleBlock(title)
    text(board,"IFSP  |  FECHADURA FACIAL",117,8,size=1.6)
    text(board,"PCB 1.0   •   BANCADA 5 V / 12 V",115,12,size=1.0)
    text(board,"12 V",15.1,15.8)
    text(board,"LM2596",33.6,15.8)
    text(board,"CORTE NC",66.5,1.45)
    text(board,"MAGNETO",84.5,1.45)
    supply_spines(board)
    attach_3d(board)
    return board

def add_ground(board):
    gnd=board.FindNet("GND")
    for layer in (pcb.F_Cu,pcb.B_Cu):
        zone=pcb.ZONE(board)
        zone.SetLayer(layer)
        zone.SetZoneName("Retorno GND")
        zone.SetNetCode(gnd.GetNetCode())
        zone.SetLocalClearance(pcb.FromMM(0.25))
        zone.SetMinThickness(pcb.FromMM(0.25))
        zone.SetPadConnection(pcb.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(pcb.FromMM(0.25))
        zone.SetThermalReliefSpokeWidth(pcb.FromMM(0.45))
        zone.SetIslandRemovalMode(pcb.ISLAND_REMOVAL_MODE_ALWAYS)
        poly=zone.Outline()
        poly.NewOutline()
        w,h=SIZE
        for x,y in ((0.7,0.7),(w-0.7,0.7),(w-0.7,h-0.7),(0.7,h-0.7)):
            point=absolute(x,y)
            poly.Append(point.x,point.y)
        board.Add(zone)

def import_session(input_board,session,output):
    board=pcb.LoadBoard(str(input_board))
    if not pcb.ImportSpecctraSES(board,str(session)):
        raise RuntimeError("Falha ao importar sessão Specctra")
    add_ground(board)
    board.BuildConnectivity()
    if not pcb.ZONE_FILLER(board).Fill(board.Zones()):
        raise RuntimeError("Falha no preenchimento das zonas")
    pcb.SaveBoard(str(output),board)

def dsn_rules(file):
    """Preserva o DSN exportado e explicita as classes do projeto em micrômetros."""
    data=file.read_text()
    import re
    data=data.replace("(width 200)","(width 250)").replace("(clearance 200)","(clearance 230)")
    data=data.replace("(clearance 50 (type smd_smd))","(clearance 230 (type smd_smd))")
    start=data.index("    (class kicad_default")
    stop=data.index("      (circuit",start)
    for net in sorted(POWER | {"+5V","GND"}):
        prefix=data[start:stop]
        edited, count=re.subn(r"(?<=\s)"+re.escape(net)+r"(?=\s)","",prefix)
        assert count==1,(net,count)
        data=data[:start]+edited+data[stop:]
        stop=start+len(edited)
    end=data.index("  (wiring",stop)
    closing=data.rindex("  )",stop,end)
    entries=[]
    for name,nets,width in [
        ("Potencia", " ".join(sorted(POWER)),900),
        ("Alimentacao", "+5V GND",450),
    ]:
        entries.append(f'    (class {name} {nets} (circuit (use_via "Via[0-1]_600:300_um")) '
                       f'(rule (width {width}) (clearance 230)))\n')
    file.write_text(data[:closing]+"".join(entries)+data[closing:])

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="op",required=True)
    place=sub.add_parser("place")
    place.add_argument("netlist",type=Path)
    place.add_argument("board",type=Path)
    place.add_argument("dsn",type=Path)
    place.add_argument("--library",type=Path,default=Path("/usr/share/kicad/footprints"))
    merge=sub.add_parser("merge")
    merge.add_argument("board",type=Path)
    merge.add_argument("session",type=Path)
    merge.add_argument("output",type=Path)
    args=cli.parse_args()
    if args.op=="place":
        board=make_board(args.netlist,args.library)
        pcb.SaveBoard(str(args.board),board)
        if not pcb.ExportSpecctraDSN(board,str(args.dsn)):
            raise RuntimeError("Falha na exportação DSN")
        dsn_rules(args.dsn)
    else:
        import_session(args.board,args.session,args.output)

if __name__=="__main__":
    main()
