"""Confere a exportação KiCad e interpreta a lógica pelas posições físicas dos pinos."""
import csv
from itertools import product
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "hardware"))
from projeto import parts
from referencia import decision, DIGITS

OFF = "-"
VCC = "+5V"
GND = "GND"

def mapping(filename):
    root = ET.parse(filename).getroot()
    nets = {}
    for net in root.findall("./nets/net"):
        name = net.attrib["name"]
        for pin in net.findall("node"):
            key = pin.get("ref"),int(pin.get("pin"))
            assert key not in nets, ("pino repetido", key)
            nc = "no_connect" in pin.get("pintype", "")
            assert not nc or len(net.findall("node")) == 1
            nets[key] = OFF if nc else name
    return root,nets

def verify_layout(root,nets,output=None):
    expected = {(p.ref,i):net for p in parts if not p.ref.startswith("#")
                for i,net in enumerate(p.nets,1)}
    assert nets.keys() == expected.keys(), (nets.keys()-expected.keys(),expected.keys()-nets.keys())
    wrong = [(k,expected[k],v) for k,v in nets.items() if expected[k] != v]
    assert not wrong, ("Ligações divergentes (pino, esperado, exportado)",wrong)
    components = root.findall("./components/comp")
    u_count = sum(c.get("ref").startswith("U") for c in components)
    connected = sum(net!=OFF for net in nets.values())
    print(f"COMPONENTES_ESQUEMA={len(components)} U={u_count} NODES={len(nets)} "
          f"LIGADOS={connected} SEM_CONEXAO={len(nets)-connected}")
    if output:
        with Path(output).open("w",encoding="utf-8",newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["Folha","Ref","Componente","Pino","Função","Rede","Terminais associados"])
            by_net = {}
            for (ref,pin),net in nets.items():
                if net != OFF:
                    by_net.setdefault(net,[]).append((ref,pin))
            for p in parts:
                if p.ref.startswith("#"):
                    continue
                for no,(function,_) in enumerate(p.pins,1):
                    net = nets[p.ref,no]
                    others = " ".join(f"{r}.{n}" for r,n in by_net.get(net,[]) if (r,n)!=(p.ref,no))
                    writer.writerow([p.page,p.ref,p.part,no,function,net,others])

def assert_interface(nets):
    # Ligações declaradas a partir das funções das folhas de dados.
    def check(ref, expected):
        for number,name in expected.items():
            assert nets[ref,number]==name, (ref,number,name,nets[ref,number])
    check("J1",{1:VCC,2:GND,3:"SRC_DATA",4:"SRC_SCLK",5:"SRC_LOAD",6:"SRC_WINDOW"})
    check("U1",{14:"DATA",11:"SCLK",12:"LOAD",9:"SERIAL_HI",10:"RESET_OK",
                15:"ID_D0",1:"ID_D1",2:"ID_D2",3:"ID_D3",4:"S0",5:"S1",6:"S2",7:"S3"})
    check("U2",{14:"SERIAL_HI",11:"SCLK",12:"LOAD",1:"PRESENT",2:"CANDIDATE",3:"TAG"})
    check("U3",{1:"BUS_OFF",2:"MR",7:"CAP",9:GND,10:GND,15:"MR",
                **{3+i:f"ID{i}" for i in range(4)},**{14-i:f"ID_D{i}" for i in range(4)}})
    check("U5",{1:"TAG",2:VCC,3:"RESET_OK",4:"Q1_N",6:GND,7:"W2_RC",9:GND,10:"TAG",
                11:"RESET_OK",12:"Q2_N",14:GND,15:"W1_RC"})
    check("U20",{1:"RESET_OK",2:VCC,3:GND})
    check("U24",{1:"RESET_OK",2:VCC,3:"CAP",4:VCC,5:"HAS_FRAME",10:VCC,13:GND})
    check("U23",{1:"BCD1",2:"BCD2",3:VCC,4:"DISP_VALID",5:GND,6:"BCD3",7:"BCD0",
                 9:"SEGE",10:"SEGD",11:"SEGC",12:"SEGB",13:"SEGA",14:"SEGG",15:"SEGF"})
    check("DS1",{1:"UN_E",2:"UN_D",3:GND,4:"UN_C",5:OFF,6:"UN_B",7:"UN_A",8:GND,9:"UN_F",10:"UN_G"})
    check("DS2",{3:GND,4:"DE_C",6:"DE_B",8:GND})
    check("U21",{1:"12V_F",2:GND,3:VCC,4:GND})
    check("J3",{1:"12V_F",2:"MAG_PLUS"})
    check("J4",{1:"MAG_PLUS",2:"MAG_LOW"})
    check("D1",{1:"MAG_PLUS",2:"MAG_LOW"})
    check("D2",{1:VCC,2:"W1_RC"})
    check("D3",{1:VCC,2:"W2_RC"})
    check("Q1",{1:"GATE",2:"MAG_LOW",3:GND})
    check("Q2",{1:"BZ_LOW",2:"BZ_BASE",3:GND})

def msi_gates(nets):
    gates = []
    def add(ref, ins, outs, operator):
        input_names = [nets[ref,n] for n in ins]
        output_names = [nets[ref,n] for n in outs]
        assert OFF not in input_names, (ref, ins)
        gates.append((input_names,output_names,operator))

    quad = [((1,2),3),((4,5),6),((9,10),8),((12,13),11)]
    triple = [((1,2,13),12),((3,4,5),6),((9,10,11),8)]
    nand = lambda *a: (int(not all(a)),)
    nor = lambda *a: (int(not any(a)),)
    logical_or = lambda *a: (int(any(a)),)
    logical_and = lambda *a: (int(all(a)),)
    xor = lambda a,b: (a^b,)
    for ref,group,fn in [(7,quad,logical_or),(9,quad,logical_or),(10,quad,nand),
                         (11,quad,logical_and),(12,triple,logical_and),(14,quad,xor),
                         (16,triple,nand),(17,triple,nor),(18,quad,nand)]:
        for ins,out in group:
            add(f"U{ref}",ins,[out],fn)
    invert = lambda a: (1-a,)
    for ref in ["U4","U13"]:
        for i,o in ((1,2),(3,4),(5,6),(9,8),(11,10),(13,12)):
            add(ref,[i],[o],invert)
    value = lambda bits: sum(bit<<i for i,bit in enumerate(bits))
    bits = lambda n,w: tuple(n>>i&1 for i in range(w))
    for adder in ("U6","U22"):
        add(adder,[5,3,14,12,6,2,15,11,7],[4,1,13,10,9],
            lambda *a: bits(value(a[:4])+value(a[4:8])+a[8],5))
    def hc85(*a):
        x,y = value(a[:4]),value(a[4:8])
        if x==y:
            return (0,1,0) if a[9] else (1-a[8],0,1-a[10])
        return int(x>y),0,int(x<y)
    add("U8",[10,12,13,15,9,11,14,1,2,3,4],[5,6,7],hc85)
    def hc148(ei,*a):
        active = max((i for i,b in enumerate(a) if b==0),default=-1)
        return (1,1,1,1,1) if ei else (*bits(7-active if active>=0 else 7,3),
                                       int(active<0),int(active>=0))
    add("U15",[5,10,11,12,13,1,2,3,4],[9,7,6,14,15],hc148)
    for x,y,z in [(2,3,4),(5,6,7),(11,10,9),(14,13,12)]:
        add("U19",[x,y,1,15],[z],lambda a,b,sel,off:(0 if off else (a,b)[sel],))
    def cd4511(*p):
        n=value(p[:4])
        assert p[6]==0, "Latch CD4511 fora do modo transparente"
        result=127 if not p[4] else DIGITS[n] if p[5] and n<10 else 0
        return bits(result,7)[::-1]
    add("U23",[7,1,2,6,3,4,5],[13,12,11,10,9,15,14],cd4511)
    return gates

def simulate(nets):
    gates = msi_gates(nets)
    value = lambda bits: sum(bit<<i for i,bit in enumerate(bits))
    bits = lambda n,w: tuple(n>>i&1 for i in range(w))
    base = {VCC:1,GND:0,"CAP_RC":0}
    keys = "RESET_OK WINDOW Q1_N Q2_N HAS_FRAME PRESENT CANDIDATE DISP_SEL LIVE FIRE_N REX_N LOCK_N GR0 GR1 GR2 LUX0 LUX1 ID0 ID1 ID2 ID3 S0 S1 S2 S3".split()
    resolved = set(keys)|base.keys()
    plan = []
    while gates:
        for gate in gates[:]:
            ins,outs,fn=gate
            if set(ins)<=resolved:
                plan.append(gate)
                resolved.update(outs)
                gates.remove(gate)
                break
        else:
            raise AssertionError(f"Redes sem fonte ou ciclo: {gates}")

    n=0
    def case(identifier, score, light, sense, flags=(1,1,1,1,1,1,0,1,1,1,1,1)):
        nonlocal n
        reset_ok,window,fresh,seen,pres,cand,sel,live,fire,rex,lock,_ = flags
        e = base | dict(zip(keys, [reset_ok,window,1-fresh,1,seen,pres,cand,sel,live,fire,rex,lock,
                                   *bits(sense,3),*bits(light,2),*bits(identifier,4),*bits(score,4)]))
        for ins,outs,fn in plan:
            for out,outval in zip(outs,fn(*(e[i] for i in ins))):
                if out!=OFF:
                    e[out]=outval
        active=all((window,fresh,seen))
        valid=active and pres and cand
        sat=min(15,score+light)
        f=all((valid,sat>=10,identifier in range(1,10)))
        angle=(0,1,3,2,6,7,5,4).index(sense)
        ref=decision(f,live,angle==0,fire,rex,lock)
        selected=(identifier,sat)[sel]
        assert value([e[f"SAT{i}"] for i in range(4)])==sat
        assert value([e[f"B{i}"] for i in range(3)])==angle
        assert (e["UNLOCK"],e["ALARM"],e["COIL"],e["PRES_ACTIVE"])==(
            ref["DESTRAVA"],ref["ALARME"],int(reset_ok and not ref["DESTRAVA"]),int(active and pres))
        assert value([e[f"CODE{i}_N"] for i in range(3)]) == ref["COD_N"]
        assert (e["GS_N"],e["EO_N"]) == (ref["GS_N"],ref["EO_N"])
        assert e["TENS"]==int(valid and selected>=10)
        assert value([e["SEG"+s] for s in "GFEDCBA"])==DIGITS[selected%10]*int(valid)
        n += 1

    for id_num,score,light in product(range(16),range(16),range(4)):
        case(id_num,score,light,0)
    for gray in range(8):
        for status in product(range(2),repeat=10):
            window,fresh,seen,pres,cand,sel,live,fire,rex,lock=status
            case(9,15,3,gray,(1,window,fresh,seen,pres,cand,sel,live,fire,rex,lock,1))
        for fire,rex,lock in product(range(2),repeat=3):
            case(0,0,0,gray,(0,0,0,0,0,0,0,1,fire,rex,lock,1))
    print(f"CASOS_NETLIST={n}")

if __name__=="__main__":
    root,nets = mapping(sys.argv[1])
    verify_layout(root,nets,sys.argv[2] if len(sys.argv)>2 else None)
    assert_interface(nets)
    simulate(nets)
