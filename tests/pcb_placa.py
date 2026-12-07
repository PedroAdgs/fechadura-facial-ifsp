"""Confere terminais da PCB contra a netlist e extrai RLC dos caminhos roteados."""

import argparse
from collections import Counter, defaultdict
import csv
import heapq
import json
import math
from pathlib import Path
import xml.etree.ElementTree as ET

import pcbnew as pcb


LAYERS = (pcb.F_Cu, pcb.B_Cu)
COPPER_MM = 0.035
RESISTIVITY = 0.020  # ohm mm²/m, cobre aquecido
VIA = (0.0017, 1e-9, 0.15e-12, 0)
PATHS = {
    "potencia": {
        "fonte": ("J2.1", "F1.1"), "fusivel": ("F1.2", "J3.1"),
        "positivo": ("J3.2", "J4.1"), "dreno": ("J4.2", "Q1.2"),
        "retorno": ("Q1.3", "J2.2"),
        "clamp_p": ("J4.1", "D1.1"), "clamp_n": ("J4.2", "D1.2"),
        "comando": ("R1.2", "Q1.1"),
    },
    "sinais": {
        "SRC_SCLK": ("J1.4", "R37.1"), "SCLK": ("R37.2", "U2.11"),
        "SRC_LOAD": ("J1.5", "R38.1"), "LOAD": ("R38.2", "U2.12"),
        "CAP_RC": ("R18.2", "U4.1"), "CAP": ("U4.4", "U3.7"),
        "SRC_DATA": ("J1.3", "R36.1"), "DATA": ("R36.2", "U1.14"),
        "SRC_WINDOW": ("J1.6", "R39.1"), "WINDOW": ("R39.2", "U4.11"),
    },
    "alimentacao": {
        "entrada_buck": ("F1.2", "U21.1"), "camera": ("U21.3", "J1.1"),
        "logica": ("U21.3", "U4.14"), "logica_distante": ("U21.3", "U15.16"),
        "gnd_camera": ("U21.4", "J1.2"), "gnd_logica": ("U21.4", "U4.7"),
    },
}


def xy(point):
    return point.x, point.y


def segments_parameters(length, width):
    r = RESISTIVITY * length / (1000 * width * COPPER_MM)
    # Valores de ordem de grandeza, sem extração de campo ou acoplamento mútuo.
    l = length * (0.8 if width < 0.6 else 0.6) * 1e-9
    c = length * (0.12 if width < 0.6 else 0.21) * 1e-12
    return r, l, c, length


def validate(board, netlist):
    expected = {f"{p.get('ref')}.{p.get('pin')}": n.get("name")
                for n in netlist.findall("./nets/net") for p in n.findall("node")}
    components = {c.get("ref"): c.findtext("footprint")
                  for c in netlist.findall("./components/comp")}
    actual, pads, holes = {}, defaultdict(list), []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in components:
            assert ref in {"H1", "H2", "H3", "H4"}, f"Pegada extra: {ref}"
            assert len(fp.Pads()) == 1
            hole = next(iter(fp.Pads()))
            assert hole.GetAttribute() == pcb.PAD_ATTRIB_NPTH and pcb.ToMM(hole.GetDrillSize().x) == 3.2
            assert not hole.GetNetname()
            holes.append(ref)
            continue
        assert fp.GetFPIDAsString() == components[ref], f"Pegada de {ref} divergente"
        for pad in fp.Pads():
            key = f"{ref}.{pad.GetNumber()}"
            if key in actual:
                assert key in {"F1.1","F1.2"} and actual[key] == pad.GetNetname(), f"Pad duplicado: {key}"
            actual[key] = pad.GetNetname()
            pads[key].append(pad)
    diff = {k: (expected.get(k), actual.get(k)) for k in expected.keys() | actual.keys()
            if actual.get(k) != expected.get(k)}
    assert not diff, f"PCB diverge da netlist: {diff}"
    assert all(len(pads[key]) == 2 for key in ("F1.1","F1.2"))
    assert len(holes) == 4 and board.GetCopperLayerCount() == 2
    assert board.GetConnectivity().GetUnconnectedCount(False) == 0, "PCB com conexões abertas"
    return pads, sorted(holes)


def link(graph, a, b, values):
    if a != b:
        graph[a].append((b, values))
        graph[b].append((a, values))


def on_segment(p, a, b):
    if not (min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])):
        return False
    return (p[0]-a[0])*(b[1]-a[1]) == (p[1]-a[1])*(b[0]-a[0])


def route_graph(tracks, pads):
    graph, points, segments = defaultdict(list), defaultdict(set), []
    for track in tracks:
        start = xy(track.GetStart())
        if isinstance(track, pcb.PCB_VIA):
            for layer in LAYERS:
                points[layer].add(start)
            link(graph, (*start, LAYERS[0]), (*start, LAYERS[1]), VIA)
        else:
            assert not isinstance(track, pcb.PCB_ARC), "Exige extração geométrica para trilhas em arco"
            end = xy(track.GetEnd())
            layer = track.GetLayer()
            points[layer].update((start, end))
            segments.append((start, end, layer, pcb.ToMM(track.GetWidth())))
    for start, end, layer, width in segments:
        split = sorted(p for p in points[layer] if on_segment(p, start, end))
        for a, b in zip(split, split[1:]):
            length = math.dist(a, b) / pcb.FromMM(1)
            link(graph, (*a, layer), (*b, layer), segments_parameters(length, width))
    for name, pad in pads:
        center = xy(pad.GetPosition())
        for layer in LAYERS:
            if not pad.IsOnLayer(layer):
                continue
            node = (*center, layer)
            # O terminal liga-se à superfície do pad, mesmo se a trilha não termina no centro.
            link(graph, name, node, (0.00085, 0.5e-9, 0, 0))
            for x, y in points[layer]:
                if pad.HitTest(pcb.VECTOR2I(x, y)):
                    length = math.dist(center, (x,y))/pcb.FromMM(1)
                    link(graph, node, (x,y,layer), segments_parameters(length, 0.6))
    return graph


def path_values(graph, start, stop):
    heap = [(0, 0, start, (0,0,0,0))]
    visited, counter = set(), 0
    while heap:
        _, _, node, values = heapq.heappop(heap)
        if node == stop:
            return values
        if node in visited:
            continue
        visited.add(node)
        for other, edge in graph[node]:
            if other not in visited:
                counter += 1
                combined = tuple(a+b for a,b in zip(values,edge))
                heapq.heappush(heap, (combined[0], counter, other, combined))
    raise AssertionError(f"Sem trilha própria, fora do plano, de {start} a {stop}")


def report(board, pads, holes, folder):
    tracks_by_net, pads_by_net = defaultdict(list), defaultdict(list)
    widths, drills, count = Counter(), Counter(), Counter()
    physical_pads = [(k, i, p) for k, group in pads.items() for i, p in enumerate(group, 1)]
    for pad_name,_,pad in physical_pads:
        pads_by_net[pad.GetNetname()].append((pad_name,pad))
    for track in board.GetTracks():
        net = track.GetNetname()
        tracks_by_net[net].append(track)
        if isinstance(track, pcb.PCB_VIA):
            drills[f"{pcb.ToMM(track.GetFrontWidth()):g}/{pcb.ToMM(track.GetDrillValue()):g}"] += 1
            count["vias"] += 1
        else:
            width = pcb.ToMM(track.GetWidth())
            # As redes lógicas de alimentação permitem alívio curto junto ao pad.
            limit = {"+5V":0.33, "GND":0.27}.get(net,0.25)
            if net in {"+12V","12V_F","MAG_PLUS","MAG_LOW"}:
                limit = 0.9
            assert width >= limit, (net, width, limit)
            if net in {"+5V","GND"} and width<0.45:
                assert pcb.ToMM(track.GetLength())<1, (net, width, track.GetLength())
            widths[f"{width:g}"] += 1
            count["segmentos"] += 1
    cache, rlc, details = {}, {}, []
    for group, pairs in PATHS.items():
        rlc[group] = {}
        for label, (start, end) in pairs.items():
            net = pads[start][0].GetNetname()
            assert pads[end][0].GetNetname() == net
            if net not in cache:
                cache[net] = route_graph(tracks_by_net[net], pads_by_net[net])
            r,l,c,length = path_values(cache[net], start, end)
            assert r>0 and l>0 and c>0 and length>0, (label,r,l,c,length)
            rlc[group][label] = [r,l,c]
            details.append((group,label,net,start,end,round(length,3),r,l,c))
    with (folder/"caminhos.csv").open("w",newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("bloco","caminho","rede","origem","destino","comprimento_mm","R_ohm","L_H","C_F"))
        writer.writerows(details)
    (folder/"parasitas.json").write_text(json.dumps(rlc,indent=2)+"\n")
    with (folder/"pads.csv").open("w",newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("pad","ilha_do_pad","rede","x_mm","y_mm","tecnologia"))
        for label,index,pad in sorted(physical_pads):
            x,y=map(pcb.ToMM,xy(pad.GetPosition()))
            writer.writerow((label,index,pad.GetNetname(),x,y,"SMD" if pad.GetAttribute()==pcb.PAD_ATTRIB_SMD else "PTH"))
    stats = {
        "referencias_eletricas": len({k.split(".")[0] for k in pads}),
        "circuitos_integrados":sum(f"U{i}.1" in pads for i in range(1,25) if i != 21),
        "terminais":len(pads), "ilhas":len(physical_pads),
        "ilhas_smd":sum(p.GetAttribute()==pcb.PAD_ATTRIB_SMD for _,_,p in physical_pads),
        "pads_sem_conexao_intencional": sum(group[0].GetNetname().startswith("unconnected-") for group in pads.values()),
        "redes_com_dois_ou_mais_pads":sum(len({label for label,_ in branch})>1 for branch in pads_by_net.values()),
        "furos_montagem_mm": {"3.2":holes}, "camadas_cobre":2,
        "segmentos_por_largura_mm":dict(widths), "vias_por_diametro_e_furo_mm":dict(drills),
        **count, "caminhos_rlc":len(details)
    }
    (folder/"placa.json").write_text(json.dumps(stats,indent=2)+"\n")
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("placa",type=Path)
    parser.add_argument("netlist",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    board = pcb.LoadBoard(str(args.placa))
    netlist = ET.parse(args.netlist)
    pads,holes=validate(board,netlist)
    stats=report(board,pads,holes,args.output)
    # Controle negativo, exclusivamente em memória: a troca de pads fica demonstrável.
    pads["J2.1"][0].SetNet(pads["J2.2"][0].GetNet())
    try:
        validate(board,netlist)
    except AssertionError as exc:
        assert "J2.1" in str(exc), exc
    else:
        raise AssertionError("Mutação de pinagem de J2 não detectada")
    print(f"PCB_TERMINAIS={stats['terminais']}  PCB_ILHAS={stats['ilhas']}  PCB_CAMINHOS_RLC={stats['caminhos_rlc']}  PCB_MUTACOES=1")


if __name__ == "__main__":
    main()
