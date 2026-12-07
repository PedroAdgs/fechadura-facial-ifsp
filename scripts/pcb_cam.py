"""Conferência de contorno, furação e netlist no pacote de fabricação."""

import argparse
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile


GERBERS = {
    "F_Cu.gtl":"Copper,L1,Top", "B_Cu.gbl":"Copper,L2,Bot",
    "F_Mask.gts":"Soldermask,Top", "B_Mask.gbs":"Soldermask,Bot",
    "F_Paste.gtp":"Paste,Top", "B_Paste.gbp":"Paste,Bot",
    "F_Silkscreen.gto":"Legend,Top", "B_Silkscreen.gbo":"Legend,Bot",
    "Edge_Cuts.gm1":"Profile,NP",
}


def ipc_netlist(path):
    names, pads, plated, holes, vias = {}, defaultdict(list), [], [], 0
    for line in path.read_text().splitlines():
        if line.startswith("P  NNAME"):
            alias,full = line[8:].split(maxsplit=1)
            names[alias]=full.strip()
        elif line[:3] in {"317","327","367"}:
            x,y=map(int,re.search(r"X([+-]\d{6})Y([+-]\d{6})",line).groups())
            coords=(x*.00254,-y*.00254)
            ref=line[20:26].strip()
            if line.startswith("317"):
                plated.append(coords)
            if line.startswith("367"):
                assert ref in {"H1","H2","H3","H4"}
                holes.append(coords)
            elif ref=="VIA":
                vias+=1
            else:
                pin=line[27:31].strip()
                name=line[3:17].strip()
                pads[ref+"."+pin,names.get(name,name)].append(coords)
    return pads, plated, holes, vias


def drill(path):
    data=path.read_text()
    assert re.search(r"^METRIC$",data,re.M)
    return [(float(x),-float(y)) for x,y in re.findall(r"^X([+\d.\-]+)Y([+\d.\-]+)$",data,re.M)]


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("build",type=Path)
    args=cli.parse_args()
    folder=args.build/"gerber"
    for ext,func in GERBERS.items():
        data=(folder/f"fechadura-{ext}").read_text()
        assert f"%TF.FileFunction,{func}" in data and data.rstrip().endswith("M02*"), ext
    outline=(folder/"fechadura-Edge_Cuts.gm1").read_text()
    vertices=[tuple(map(int,pair)) for pair in re.findall(r"^X(-?\d+)Y(-?\d+)D0[12]\*$",outline,re.M)]
    assert len(vertices)==5 and vertices[0]==vertices[-1]
    xs,ys=zip(*vertices)
    size=[(max(xs)-min(xs))/1e6,(max(ys)-min(ys))/1e6]
    assert size==[176.0,116.0], size
    spec=json.loads((folder/"fechadura-job.gbrjob").read_text())
    assert spec["GeneralSpecs"]["LayerNumber"]==2

    pads,plated,holes,vias=ipc_netlist(folder/"fechadura.d356")
    source=defaultdict(list)
    with (args.build/"pads.csv").open() as file:
        for pad in csv.DictReader(file):
            source[pad["pad"],pad["rede"]].append(tuple(float(pad[f"{axis}_mm"]) for axis in "xy"))
    assert set(source)==set(pads), (set(source)-set(pads),set(pads)-set(source))
    for pin,points in source.items():
        ipc=sorted(pads[pin])
        assert len(ipc)==len(points) and all(math.dist(a,b)<.002 for a,b in zip(sorted(points),ipc)), (pin,points,ipc)
    stats=json.loads((args.build/"placa.json").read_text())
    assert vias==stats["vias"]
    pth=drill(folder/"fechadura-PTH.drl")
    count=len(pth)
    assert count==stats["ilhas"]-stats["ilhas_smd"]+vias
    # Pareia registros por posição, tolerando o arredondamento imperial do IPC.
    remaining=pth[:]
    for pos in plated:
        nearest=min(remaining,key=lambda point: math.dist(pos,point))
        assert math.dist(pos,nearest)<.002, pos
        remaining.remove(nearest)
    assert not remaining
    npth=drill(folder/"fechadura-NPTH.drl")
    assert len(npth)==len(holes)==4 and all(math.dist(a,b)<.002 for a,b in zip(sorted(holes),sorted(npth)))
    assert "T1C3.200" in (folder/"fechadura-NPTH.drl").read_text()
    report={"arquivos_gerber":len(GERBERS),"pads_ipc":stats["ilhas"],"vias_ipc":vias,
            "furos_metalizados":count,"furos_nao_metalizados":len(npth),"contorno_mm":size}
    (args.build/"cam.json").write_text(json.dumps(report,indent=2)+"\n")
    note=(
        "IFSP | Fechadura facial | PCB 1.0 | Protótipo acadêmico\n"
        "176 x 116 mm | FR-4 | 2 camadas | 1,60 mm | 35 µm de cobre por face\n"
        "Unidades métricas, mesma origem para cobre, perfil e furação.\n"
        "PTH e NPTH separados. Furos H1 a H4 de 3,2 mm. Vias de 0,60/0,30 mm.\n"
        "Pastas F/B são opcionais para o estêncil. Cobre, máscara e legenda estão separados.\n"
        "fechadura.d356 é a netlist de teste elétrico para conferência CAM.\n"
        "Consultar docs/pcb.md na raiz do repositório para detalhes do projeto.\n"
    )
    items=["fechadura-"+name for name in GERBERS] + ["fechadura-job.gbrjob","fechadura-PTH.drl","fechadura-NPTH.drl","fechadura.d356"]
    with ZipFile(args.build/"fabricacao.zip","w",ZIP_DEFLATED) as archive:
        for name in items:
            archive.write(folder/name,name)
        archive.writestr("LEIA-ME.txt",note)
    print(f"CAM_IPC={stats['ilhas']} ilhas, {vias} vias; Excellon {count} PTH + 4 NPTH; {len(GERBERS)} Gerbers")


if __name__=="__main__":
    main()
