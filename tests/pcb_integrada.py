"""Ensaio misto da ligação J1 → registradores, MSI, painel e eletroímã."""
import argparse
from collections import defaultdict
from pathlib import Path
import json

from pinos import mapping, msi_gates
from pcb_spice import pi, power_circuit, run


def digital(net):
    return {"+5V":"logic_one","GND":"logic_zero"}.get(net, "d_"+net.lower())


def vector(nodes):
    return "["+" ".join(nodes)+"]"


def lut_gates(nets):
    fixed={"+5V":1,"GND":0}
    lines=[]
    for idx,(inputs,outputs,operation) in enumerate(msi_gates(nets)):
        if inputs==["CAP_RC"]:
            continue  # Primeiro Schmitt de CAP é analógico.
        used=list(dict.fromkeys(net for net in inputs if net not in fixed))
        active=[(i,net) for i,net in enumerate(outputs) if net!="-"]
        if not active:
            continue
        if not used:
            for i,net in active:
                source = "logic_one" if operation(*(fixed[m] for m in inputs))[i] else "logic_zero"
                lines.append(f"Aconst_{idx}_{i} {source} {digital(net)} BUFFER")
            continue
        combinations=[]
        for number in range(2**len(used)):
            current=fixed | {net:(number>>i)&1 for i,net in enumerate(used)}
            combinations.append(operation(*(current[m] for m in inputs)))
        table="".join("".join(str(values[i]) for values in combinations) for i,_ in active)
        lines.append(f'.model LUT_{idx} d_genlut(rise_delay=[{" ".join(["18n"]*len(active))}] '
                     f'fall_delay=[{" ".join(["18n"]*len(active))}] table_values="{table}")')
        lines.append(f'Agate_{idx} {vector(map(digital,used))} '
                     f'{vector(digital(net) for _,net in active)} LUT_{idx}')
    return lines


def input_stage(paths, nets):
    circuit=["Vcc supply5 0 5","Alogic [supply5 0] [logic_one logic_zero] COMP_HC"]
    for ref,pin,res,pull in (("DATA",3,36,5),("SCLK",4,37,6),("LOAD",5,38,7),("WINDOW",6,39,8)):
        src,dest = nets["J1",pin],nets[f"R{res}",2]
        assert src == nets[f"R{res}",1] == nets[f"R{pull}",1]
        circuit.extend([
            f"Rg_{ref} stim_{ref} j1_{ref} 65",
            f"Cj_{ref} j1_{ref} 0 20p",
            pi(ref+"src",f"j1_{ref}",f"pin_{ref}","0",paths["sinais"][src]),
            f"R{pull} pin_{ref} 0 10k",
            f"R{res} pin_{ref} pre_{ref} 2.2k",
            pi(ref,f"pre_{ref}",f"v_{ref}","0",paths["sinais"][dest]),
            f"Cload_{ref} v_{ref} 0 {23 if ref in ('SCLK','LOAD') else 12}p",
        ])
        if ref!="WINDOW":
            circuit.append(f"Ain_{ref} [v_{ref}] [{digital(dest)}] COMP_HCT")
        else:
            # O primeiro Schmitt de WINDOW reside no próprio 74HCT14.
            circuit.append(f"Ain_{ref} v_{ref} quiet_window HYST_HCT")
            circuit.append("Awindow [quiet_window] [d_window] COMP_HC")
    circuit.extend([
        "R18 v_LOAD rc_in 10k",
        pi("capture","rc_in","rc_hct","0",paths["sinais"]["CAP_RC"]),
        "C3 rc_hct 0 1n",
        "Acapture rc_hct cap_hyst HYST_HCT",
        "Afirst [cap_hyst] [d_cap_to_inv] COMP_HC",
        "Acapfirst d_cap_to_inv d_cap_inv INVERTER",
    ])
    return circuit


def register_stage(paths,nets):
    circuit=[]
    pin=lambda ref,index: digital(nets[ref,index])
    for ref in ("U1","U2"):
        prev=pin(ref,14)
        for stage,outpin in enumerate((15,1,2,3,4,5,6,7)):
            state=pin(ref,9) if stage==7 and nets[ref,9]!="-" else f"d_shift_{ref}_{stage}"
            # SRCLR afeta o registro de deslocamento. O latch só muda por LOAD.
            circuit.append(f"Ashift_{ref}_{stage} {prev} {pin(ref,11)} logic_zero d_mr {state} null DFF_HC")
            if nets[ref,outpin]!="-":
                circuit.append(f"Alatch_{ref}_{stage} {state} {pin(ref,12)} logic_zero logic_zero {pin(ref,outpin)} null DFF_HC")
            prev=state
    circuit.extend([
        "Acapdrive [d_cap] [cap_pre] DRIVE_5",
        pi("cap_out","cap_pre","cap_pin","0",paths["sinais"]["CAP"]),
        "Ccapload cap_pin 0 15p",
        "Acaprecv [cap_pin] [d_cap_clock] COMP_HC",
        "Ahasframe logic_one d_cap_clock logic_zero d_mr d_has_frame null DFF_HC",
        "Abus_enable [d_bus_off d_mr] d_bus_enable NOR_GATE",
        "Abus_enable_ana [d_bus_enable] [v_bus_enable] DRIVE_5",
    ])
    for i in range(4):
        circuit.extend([
            f"Aid_{i} {pin('U3',14-i)} d_cap_clock logic_zero {pin('U3',15)} id_stored{i} null DFF_HC",
            f"Aid_ana{i} [id_stored{i}] [id_driver{i}] DRIVE_5",
            f"Sid{i} id_driver{i} v_id{i} v_bus_enable 0 BUS_SWITCH",
            f"Rid{i} v_id{i} 0 47k", f"Cid{i} v_id{i} 0 8p",
            f"Aid_in{i} [v_id{i}] [{pin('U3',3+i)}] COMP_HC",
        ])
    for channel,inp in ((1,"v_tag_invert"),(2,"v_tag")):
        # Canais do HC123 têm disparos opostos, um por cada flanco de TAG.
        circuit.extend([
            f"Aw{channel} {inp} 0 v_mr wd{channel} WATCH_PULSE",
            f"Anw{channel} [wd{channel}] [wd{channel}_d] COMP_HC",
            f"Awdinv{channel} wd{channel}_d d_q{channel}_n INVERTER",
        ])
    circuit.extend([
        "Ataginv d_tag d_tag_invert INVERTER",
        "Atrigger1 [d_tag_invert d_reset_ok] d_trigger1 AND_GATE",
        "Atrigger2 [d_tag d_reset_ok] d_trigger2 AND_GATE",
        "Awatch [d_trigger2 d_trigger1 d_mr] [v_tag v_tag_invert v_mr] DRIVE_5",
    ])
    return circuit


class Stimuli:
    def __init__(self):
        self.events=defaultdict(list)

    def set(self, signal, time, value):
        history=self.events[signal]
        if not history:
            history.append((0,0))
        if history[-1][1]!=value:
            assert time==0 or history[-1][0]<time-8e-9
            if time==0:
                history[0]=(0,value)
            else:
                history.extend(((time-8e-9,history[-1][1]), (time,value)))

    def publish(self,t,word,open_window=True):
        self.set("WINDOW",t,0)
        for i in range(16):
            edge=t+(20+4*i)*1e-6
            self.set("DATA",edge,3.3*((word>>(15-i))&1))
            self.set("SCLK",edge+2e-6,3.3)
            self.set("SCLK",edge+4e-6,0)
        self.set("LOAD",t+86e-6,3.3)
        self.set("LOAD",t+186e-6,0)
        if open_window:
            self.set("WINDOW",t+206e-6,3.3)

    def sources(self):
        return [f"Vstim_{name} stim_{name} 0 PWL("
                +" ".join(f"{t:.11g} {v:g}" for t,v in history)+")"
                for name,history in self.events.items()]


def experiment():
    stim=Stimuli()
    for key in "FIRE_N REX_N LOCK_N".split():
        stim.set(key,0,5)
    for key in "RESET_OK LIVE DISP_SEL LUX0 LUX1 GR0 GR1 GR2 BUS_OFF DATA SCLK LOAD WINDOW".split():
        stim.set(key,0,0)
    stim.set("RESET_OK",.150,5)
    stim.publish(.200,0x0ED5)  # ID 5, score 13, candidato presente
    stim.set("LIVE",.240,5)
    stim.set("DISP_SEL",.242,5)
    stim.set("LOCK_N",.270,0)
    stim.set("REX_N",.300,0)
    stim.set("FIRE_N",.330,0)
    stim.set("REX_N",.350,5)
    stim.set("FIRE_N",.350,5)
    stim.set("LOCK_N",.350,5)
    stim.set("GR0",.380,5)
    stim.set("GR0",.410,0)
    stim.set("BUS_OFF",.440,5)
    stim.set("BUS_OFF",.470,0)
    stim.publish(.500,0x0675)  # ID 5, score 7
    stim.publish(.550,0x0E95)  # ID 5, score 9
    stim.set("LUX0",.570,5)
    stim.set("LUX1",.570,5)
    stim.publish(.600,0x06F5)  # saturação com 15 + 3
    stim.publish(.650,0x0EFD)  # ID 13 inválido
    stim.publish(.700,0x0000)  # sem rosto
    stim.publish(.750,0x0EF5,open_window=False)
    stim.set("WINDOW",.780,3.3)
    stim.set("RESET_OK",1.92,0)
    stim.set("RESET_OK",2.00,5)

    # As expectativas usam os conectores e saídas observáveis.
    checks=[
        ("reset",.030,{"coil_cmd":0,"mag_i":0,"unlock":0,"has_frame":0,"fresh":0}),
        ("sem_amostra",.180,{"coil_cmd":5,"mag_i":.395,"has_frame":0,"active":0,"fresh":5}),
        ("janela_fechada",.20019,{"active":0,"idnum":5,"unlock":0}),
        ("sem_vida",.220,{"alarm":5,"unlock":0,"mag_i":.395}),
        ("face_autorizada",.260,{"unlock":5,"mag_i":0,"tens":5,"code":3,"seg_a":5,"seg_d":5}),
        ("lockdown",.292,{"unlock":0,"code":2,"mag_i":.395}),
        ("saida_interna",.320,{"unlock":5,"code":1,"mag_i":0}),
        ("emergencia",.345,{"unlock":5,"code":0,"mag_i":0}),
        ("porta_aberta",.402,{"unlock":0,"mag_i":.395}),
        ("alta_impedancia",.460,{"unlock":0,"idnum":0,"mag_i":.395}),
        ("score_insuficiente",.530,{"unlock":0,"alarm":0,"satnum":7}),
        ("compensacao",.590,{"unlock":5,"satnum":12,"tens":5}),
        ("saturacao",.625,{"unlock":5,"satnum":15,"tens":5}),
        ("id_invalido",.675,{"unlock":0,"idnum":13,"alarm":0}),
        ("sem_rosto",.725,{"unlock":0,"active":5,"disp_valid":0}),
        ("comunicacao_interrompida",.770,{"active":0,"unlock":0}),
        ("antes_da_expiracao",1.520,{"active":5,"unlock":5,"mag_i":0}),
        ("apos_a_expiracao",1.615,{"active":0,"unlock":0,"mag_i":.395}),
        ("novo_reset",1.980,{"active":0,"coil_cmd":0,"mag_i":0}),
        ("reinicio_sem_replay",2.050,{"active":0,"has_frame":0,"coil_cmd":5,"unlock":0}),
    ]
    return stim,checks


def make_deck(paths,nets,stim,checks,output,watch_period):
    probe = {"unlock":"UNLOCK","alarm":"ALARM","active":"ACTIVE","coil_cmd":"COIL",
             "has_frame":"HAS_FRAME","fresh":"FRESH","tens":"TENS","disp_valid":"DISP_VALID",
             "seg_a":"SEGA","seg_d":"SEGD"}
    probe.update({f"id{i}":f"ID{i}" for i in range(4)})
    probe.update({f"sat{i}":f"SAT{i}" for i in range(4)})
    probe.update({f"cod{i}":f"CODE{i}_N" for i in range(3)})
    io=[f"Aprobe {vector(digital(net) for net in probe.values())} {vector(probe)} DRIVE_5"]
    for key in stim.events.keys()-{"DATA","SCLK","LOAD","WINDOW"}:
        io.append(f"Astim_{key} [stim_{key}] [{digital(key)}] COMP_HC")
    measures=[
        f"meas tran {case}_{name} find {('i(Lload)' if name=='mag_i' else 'v('+name+')')} at={time:g}"
        for case,time,values in checks for name in values
    ]
    coil=power_circuit(paths,12,30,.10,27,False,"Bcoil_cmd cmd q_s V=V(coil_cmd)","5")
    sections=[
        "* Integração mista pela netlist física, com modelos funcionais MSI",
        ".include hardware/spice/modelos.lib",
        ".model INVERTER d_inverter(rise_delay=12n fall_delay=12n)",
        ".model BUFFER d_buffer(rise_delay=12n fall_delay=12n)",
        ".model NOR_GATE d_nor(rise_delay=12n fall_delay=12n)",
        ".model AND_GATE d_and(rise_delay=12n fall_delay=12n)",
        ".model BUS_SWITCH SW(Ron=35 Roff=5G Vt=2.5 Vh=.1)",
        ".model HYST_HCT hyst(in_low=1.05 in_high=1.75 hyst=.35 out_lower_limit=0 out_upper_limit=5 input_domain=.03 fraction=false)",
        f".model WATCH_PULSE oneshot(cntl_array=[0 5] pw_array=[{watch_period:g} {watch_period:g}] clk_trig=2.5 pos_edge_trig=true retrig=true out_low=0 out_high=5 rise_time=10n fall_time=10n)",
        *stim.sources(), *input_stage(paths,nets), *register_stage(paths,nets), *lut_gates(nets),*io,
        "Bidnum idnum 0 V=(V(id0)+2*V(id1)+4*V(id2)+8*V(id3))/5",
        "Bsatnum satnum 0 V=(V(sat0)+2*V(sat1)+4*V(sat2)+8*V(sat3))/5",
        "Bcode code 0 V=(V(cod0)+2*V(cod1)+4*V(cod2))/5",
        coil, ".tran 10u 2.06",
        ".control", "run", *measures,
        "set wr_vecnames","set wr_singlescale",
        f"linearize v(unlock) v(alarm) v(active) v(fresh) v(coil_cmd) v(vds) i(Lload) v(idnum) v(satnum)",
        f"wrdata {output} v(unlock) v(alarm) v(active) v(fresh) v(coil_cmd) v(vds) i(Lload) v(idnum) v(satnum)",
        "quit",".endc",".end",
    ]
    return "\n".join(sections)+"\n"


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist",type=Path)
    parser.add_argument("parasitas",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--spice",default="ngspice")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    _,nets=mapping(args.netlist)
    paths=json.loads(args.parasitas.read_text())
    watchdog=json.loads((args.out/"resultados.json").read_text())["watchdog_nominal"]
    stimulus,checks=experiment()
    measures=run(args.spice,args.out,"integrada",
                 make_deck(paths,nets,stimulus,checks,args.out/"integrada.dat",watchdog["timeout"]-.801))
    discrepancies=[]
    for case,_,expected in checks:
        for signal,value in expected.items():
            measured=measures[f"{case}_{signal}"]
            if abs(measured-value)>(.025 if signal=="mag_i" else .2):
                discrepancies.append((case,signal,value,measured))
    assert not discrepancies, discrepancies
    (args.out/"integrada.json").write_text(json.dumps(measures,indent=2)+"\n")
    print(f"NGSPICE_INTEGRACAO={len(checks)} estados, {len(measures)} asserções")


if __name__=="__main__":
    main()
