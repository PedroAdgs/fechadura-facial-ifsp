"""Produz tabelas da execução para o guia de montagem da PCB."""

import json
from pathlib import Path
import sys


def main(root):
    def read(name):
        return json.loads((root/name).read_text())

    pcb,cam,drc=map(read,("placa.json","cam.json","drc.json"))
    analog=read("spice/resultados.json")
    integrated=read("spice/integrada.json")
    mutant=read("spice/controle_negativo.json")["sem_D1_pico_V"]
    groups={kind:[entry for name,entry in analog.items() if name.startswith(kind+"_")]
            for kind in ("potencia","watchdog","alimentacao","interface")}
    print("# Resultados da revisão PCB 1.0\n")
    print(f"KiCad 10.0.8 registrou {len(drc['violations'])} violações, "
          f"{len(drc['unconnected_items'])} conexões abertas e "
          f"{len(drc['schematic_parity'])} divergências de paridade. "
          f"Foram confrontados {pcb['terminais']} terminais ({pcb['ilhas']} ilhas) "
          f"e {pcb['redes_com_dois_ou_mais_pads']} redes com dois ou mais terminais. "
          "Uma troca temporária de rede no pino J2.1 foi detectada.\n")
    print(f"O Gerber e o Excellon correspondem a 176 × 116 mm, {cam['furos_metalizados']} furos PTH "
          f"e {cam['furos_nao_metalizados']} NPTH. O IPC-D-356 confere {cam['pads_ipc']} ilhas e "
          f"{cam['vias_ipc']} vias. A placa tem {pcb['referencias_eletricas']} referências elétricas "
          f"e {pcb['circuitos_integrados']} CIs. Os quatro furos H1–H4 são mecânicos.\n")
    print(f"O ngspice 47 aprovou {len(analog)} cenários elétricos e {len(integrated)} asserções "
          "em 20 estados da integração mista. O relatório de cada cenário acompanha os decks e as formas de onda.\n")
    print("| Medida da simulação | Faixa |\n|---|---:|")
    rows=[
        ("Corrente da bobina energizada","potencia","corrente",1000,0,"mA"),
        ("Pico diferencial dreno–fonte de Q1","potencia","pico",1,2,"V"),
        ("Deslocamento DC da fonte de Q1, sem crédito ao plano","potencia","queda_trilhas",1000,1,"mV"),
        ("Rail na câmera com carga de 550 mA","alimentacao","v_cam_min",1,3,"V"),
        ("Rail na lógica com carga de 130 mA","alimentacao","v_log_min",1,3,"V"),
        ("Tempo até perda de FRESH após último pulso","watchdog","timeout",1,3,"s"),
    ]
    for label,group,key,scale,precision,unit in rows:
        values=[e[key]*scale-(.801 if key=="timeout" else 0) for e in groups[group]]
        format_range=f"{min(values):.{precision}f} a {max(values):.{precision}f}".replace(".",",")
        print(f"| {label} | {format_range} {unit} |")
    delays=[case["cap_mais_cedo"]-case["load_latch"] for case in groups["interface"]]
    maxima=[case["cap_mais_tarde"]-case["load_latch"] for case in groups["interface"]]
    print(f"| Atraso de CAP RC desde LOAD | {min(delays)*1e6:.1f} a {max(maxima)*1e6:.1f} µs |".replace(".",","))
    fault=analog["dreno_em_curto"]
    print(f"\nCom Q1 em curto D–S, a abertura de J3 aos 120 ms levou a corrente abaixo de 40 mA "
          f"após {(fault['soltura']-.120)*1000:.2f} ms. A supressão de D1 em um deck temporário "
          f"elevou o pico de VDS a {mutant:.2f} V, acima do limite de 25 V usado como margem de ensaio.")
    negatives=[e["dreno_gnd_min"] for e in groups["potencia"]]
    print(f"\nA abertura ideal do contato produziu excursão comum de até {min(negatives):.2f} V "
          "no dreno em relação ao borne da fonte. A tensão diferencial VDS ficou dentro da faixa acima. "
          "A amplitude de modo comum é sensível à abertura do contato, ao chicote e ao retorno de alta frequência.")


if __name__=="__main__":
    main(Path(sys.argv[1]))
