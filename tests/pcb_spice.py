"""Ensaios elétricos e mistos, com parasitas derivados do cobre roteado."""
import argparse
import json
from math import exp, log
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def cases():
    # Extremos correlacionados de alimentação, frio/quente, tolerância elétrica e ambiente.
    yield from [
        ("nominal",12,30,0.10,27,3.30,1,1,1,0.45,1),
        ("alimentacao_min",11.4,36,0.02,-10,2.64,1.05,1.10,1.05,0.32,2),
        ("alimentacao_max",12.6,24,0.30,60,3.60,.95,.90,.95,.60,2),
        ("carga_franca",12.6,24,0.02,60,2.64,1.05,1.10,1.05,.60,3),
        ("indutancia_alta",11.4,24,.30,-10,3.30,.95,.90,.95,.32,3),
    ]


def pi(label,start,end,ground,parameters,factor=1):
    r,l,c=parameters
    return f"X{label} {start} {end} {ground} PI R={r*factor:.9g} L={l*factor:.9g} C={c*factor:.9g}"


def power_circuit(paths, supply, resistance, inductance, temp, fault, drive, nc_control):
    traces = paths["potencia"]
    blocks = {
        "fonte":("v12","fuse1","0"), "fusivel":("fuse2","j3_1","0"),
        "positivo":("j3_2","coilp","0"), "dreno":("coilm","q_d","0"),
        "retorno":("q_s","0","0"), "clamp_p":("coilp","d_k","0"), "clamp_n":("coilm","d_a","0"),
    }
    bus = "\n".join(pi(label,*nodes,traces[label]) for label,nodes in blocks.items())
    gate_force = "Rfalha q_d q_s 0.022" if fault else ""
    return f""".temp {temp}
VSUP v12 0 {supply}
{bus}
Rfuse fuse1 fuse2 .077
Vnc nc 0 {nc_control}
Snc j3_1 j3_2 nc 0 CONTATO
{drive}
Rgate cmd gate_start 1.5k
Rgate_pd gate_start q_s 100k
{pi("gate","gate_start","gate","q_s",traces["comando"])}
Mreal q_d gate q_s IRL_APROX
{gate_force}
Bvgs vgs 0 V=V(gate)-V(q_s)
Bvds vds 0 V=V(q_d)-V(q_s)
Lload coilp coil_internal {inductance}
Rload coil_internal coilm {resistance}
Dclamp d_a d_k D5822
Rdc dr_ref 0 20meg
Rbridge j3_2 dr_ref 20meg"""


def power(paths, supply, resistance, inductance, temp, fault, output):
    control = "0" if fault else "PWL(0 5 44.999m 5 45m 0 79.999m 0 80m 5)"
    circuit = power_circuit(paths,supply,resistance,inductance,temp,fault,
                            f"Vcoil_cmd cmd q_s {control}","PWL(0 5 119.999m 5 120m 0)")
    return f"""* Alimentação e acionamento, parasitas do layout
.include hardware/spice/modelos.lib
{circuit}
.tran 1u 240m
.control
run
meas tran corrente find i(Lload) at=35m
meas tran pico max v(vds) from=44m to=180m
meas tran pico_neg min v(vds) from=119m to=180m
meas tran dreno_gnd_min min v(q_d) from=119m to=180m
meas tran gate_on find v(vgs) at=100m
meas tran gate_max max v(vgs) from=44m to=180m
meas tran gate_min min v(vgs) from=44m to=180m
meas tran i_liberado find i(Lload) at=75m
meas tran i_final find i(Lload) at=235m
meas tran queda_trilhas find v(q_s) at=35m
meas tran soltura when i(Lload)=0.04 fall={"1" if fault else "2"}
set wr_vecnames
set wr_singlescale
wrdata {output} v(vds) i(Lload) v(vgs) v(nc)
quit
.endc
.end
"""


def receiver(paths, gpio, cscale, rscale, extra, output):
    names=paths["sinais"]
    return f"""* Recepção e CAP com tolerâncias
.include hardware/spice/modelos.lib
Vsrc source 0 PULSE(0 {gpio} 2u 8n 8n 2u 8u)
Rgpio source cable 65
Lcable cable j1 {120e-9*extra:.8g}
Ccable j1 0 {20e-12*extra:.8g}
{pi("src","j1","r37p1","0",names["SRC_SCLK"])}
R6 r37p1 0 {10000*rscale}
R37 r37p1 sclk_start {2200*rscale}
{pi("sclk","sclk_start","sclk","0",names["SCLK"])}
Cclock sclk 0 23p
VLOAD source_l 0 PULSE(0 {gpio} 12u 8n 8n 100u 200u)
Rgl source_l out_l 65
Lcablel out_l jload {120e-9*extra:.8g}
Ccablel jload 0 {20e-12*extra:.8g}
{pi("src_l","jload","r38p1","0",names["SRC_LOAD"])}
R7 r38p1 0 {10000*rscale}
R38 r38p1 load_start {2200*rscale}
{pi("load","load_start","load","0",names["LOAD"])}
Cload load 0 23p
R18 load cap_start {10000*rscale}
{pi("cap","cap_start","cap_rc","0",names["CAP_RC"])}
C3 cap_rc 0 {1e-9*cscale:.10g}
Cin cap_rc 0 10p
.tran 5n 145u
.control
run
meas tran clock_alto find v(sclk) at=3.5u
meas tran clock_baixo find v(sclk) at=5u
meas tran clock_subida when v(sclk)=2 rise=1
meas tran clock_descida when v(sclk)=.8 fall=1
meas tran load_latch when v(load)=2 rise=1
meas tran cap_mais_cedo when v(cap_rc)=1.2 rise=1
meas tran cap_mais_tarde when v(cap_rc)=2.1 rise=1
meas tran cap_rearma when v(cap_rc)=.5 fall=1
set wr_vecnames
set wr_singlescale
wrdata {output} v(sclk) v(load) v(cap_rc)
quit
.endc
.end
"""


def watchdog(rscale,cscale,factor,temp,output):
    # Limiar equivalente à constante K do datasheet, t = K*R*C.
    vtrip=1-exp(-factor)
    leakage={-10:0.2e-6,27:2e-6,60:6e-6}[temp]
    return f"""* Dois canais do watchdog. A descarga interna é uma aproximação RC.
.include hardware/spice/modelos.lib
.model DRC D(Is={leakage:g} N=1.18 Rs=.12 Cjo=95p BV=40 IBV=0.5m)
VCC vcc 0 PWL(0 5 3.200s 5 3.201s 0 3.300s 0)
V1 p1 0 PWL(0 0 49.99m 0 50m 5 51m 5 51.01m 0 799.99m 0 800m 5 801m 5 801.01m 0)
V2 p2 0 PWL(0 0 399.99m 0 400m 5 401m 5 401.01m 0)
R19 vcc rc1 {470e3*rscale:.8g}
R20 vcc rc2 {470e3*rscale:.8g}
C4 rc1 0 {4.7e-6*cscale:.8g}
C5 rc2 0 {4.7e-6*cscale:.8g}
D2 rc1 vcc DRC
D3 rc2 vcc DRC
S1 rc1 0 p1 0 CHAVE_RAPIDA
S2 rc2 0 p2 0 CHAVE_RAPIDA
Bfresh fresh 0 V=V(vcc)>4 && ((V(rc1)<V(vcc)*{vtrip:.8g}) || (V(rc2)<V(vcc)*{vtrip:.8g})) ? 5 : 0
Bstress stress 0 V=max(V(rc1),V(rc2))-V(vcc)
.tran 150u 3.3s
.control
run
meas tran incio_ativo find v(fresh) at=20m
meas tran ativo_sinal find v(fresh) at=810m
meas tran timeout when v(fresh)=2.5 fall=1 td=.805s
meas tran sobretensao max v(stress) from=3.2s to=3.25s
meas tran apos_queda find v(fresh) at=3.25s
set wr_vecnames
set wr_singlescale
wrdata {output} v(fresh) v(rc1) v(rc2) v(vcc)
quit
.endc
.end
"""


def supply(paths, input_v, temp, degradation, output):
    # Conversor ajustado representa saída regulada e perda de headroom.
    threshold,hold={-10:(4.75,.700),27:(4.625,.350),60:(4.50,.150)}[temp]
    return f"""* Distribuição e reset com carga da câmera e interrupção da fonte
.include hardware/spice/modelos.lib
.temp {temp}
Vsource src 0 PWL(0 0 8m {input_v} 799m {input_v} 800m 3.2 900m 3.2 902m {input_v})
Rsource src conn .11
{pi("in","conn","fuse1","0",paths["potencia"]["fonte"])}
Rfuse fuse1 fuse2 .077
{pi("buckin","fuse2","buck_in","0",paths["alimentacao"]["entrada_buck"])}
Cin buck_in 0 100u
Breg v_ideal 0 V=min(5.03,max(0,V(buck_in)-1.55))
Rreg v_ideal v_out {0.115*degradation}
{pi("cam","v_out","cam_p","0",paths["alimentacao"]["camera"])}
{pi("gcam","cam_n","0","0",paths["alimentacao"]["gnd_camera"])}
{pi("log","v_out","log_p","0",paths["alimentacao"]["logica"])}
{pi("glog","log_n","0","0",paths["alimentacao"]["gnd_logica"])}
Rbulk v_out cb .08
C2 cb 0 470u
Ccam cam_p cam_n 22u
Clog log_p log_n 2.3u
Icam cam_p cam_n PWL(0 0 5m 0 8m .16 744m .16 744.005m .55 760m .55 760.005m .16)
Ilogic log_p log_n PWL(0 0 5m 0 8m .035 744m .035 744.005m .13 760m .13 760.005m .035)
Bcam v_cam 0 V=V(cam_p)-V(cam_n)
Blog v_log 0 V=V(log_p)-V(log_n)
* Equivalente interno do MCP100-475, com VTRIP e tRPU da folha de dados.
Bvalid valid 0 V=V(v_log)>{threshold:g} ? 5 : 0
Bdischarge dis 0 V=5-V(valid)
Rtimer valid por 100k
Ctimer por 0 {hold/(-100e3*log(.37)):.9g}
Spor por 0 dis 0 CHAVE_RAPIDA
Breset reset_ok 0 V=(V(por)>3.15 && V(valid)>2.5) ? 5 : 0
.tran 30u 1.65
.control
run
meas tran v_cam_min min v(v_cam) from=745m to=759m
meas tran v_log_min min v(v_log) from=745m to=759m
meas tran queda find v(reset_ok) at=801m
meas tran primeiro when v(reset_ok)=2.5 rise=1
meas tran segundo when v(reset_ok)=2.5 rise=2
meas tran v_apos find v(v_log) at=1.64s
set wr_vecnames
set wr_singlescale
wrdata {output} v(v_log) v(v_cam) v(reset_ok) v(buck_in)
quit
.endc
.end
"""


def run(spice, folder, name, deck):
    path=folder/f"{name}.cir"
    logfile=folder/f"{name}.log"
    path.write_text(deck)
    result=subprocess.run([spice,"-b","-o",str(logfile),str(path)],text=True,
                          stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
    log=logfile.read_text() if logfile.is_file() else result.stdout
    if result.returncode or re.search(r"(^Error:|failed!|timestep too small|simulation interrupted)",
                                     log,re.M|re.I):
        raise RuntimeError(f"{name}: {logfile}\n{log[-4000:]}")
    return {k:float(v) for k,v in re.findall(r"^(\w+)[ \t]*=[ \t]+([\d.eE+-]+)",log,re.M)}


def numbers(out, labels):
    return [out[key] for key in labels.split()]


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("parasitas",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--spice",default="ngspice")
    args=cli.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    paths=json.loads(args.parasitas.read_text())
    passed={}
    for label,v,r,l,t,gpio,rs,cs,bs,k,cable in cases():
        tag=f"potencia_{label}"
        result=run(args.spice,args.out,tag,power(paths,v,r,l,t,False,args.out/f"{tag}.dat"))
        i,p,n,vg,off,end,delta,when = numbers(result,"corrente pico pico_neg gate_on i_liberado i_final queda_trilhas soltura")
        assert .27<i<.56 and 11<p<25 and n>-1.5 and vg>4.5, (tag,result)
        assert -2<result["gate_min"] and result["gate_max"]<6, (tag,result)
        # 75 ms é bem após a primeira abertura para a faixa ensaiada.
        assert abs(off)<.10 and abs(end)<.001 and 0<=delta<.10 and .120<when<.175,(tag,result)
        passed[tag]=result
        tag=f"interface_{label}"
        result=run(args.spice,args.out,tag,receiver(paths,gpio,cs,rs,cable,args.out/f"{tag}.dat"))
        high,low,rise,fall,latch,early,late,rearm=numbers(result,"clock_alto clock_baixo clock_subida clock_descida load_latch cap_mais_cedo cap_mais_tarde cap_rearma")
        assert high>2.15 and low<.65 and rise<2.5e-6 and fall<4.6e-6,(tag,result)
        assert latch+1e-6<early<late<100e-6 and rearm<157e-6,(tag,result)
        passed[tag]=result
        tag=f"watchdog_{label}"
        result=run(args.spice,args.out,tag,watchdog(rs,cs,k,t,args.out/f"{tag}.dat"))
        boot,on,timeout,surge,off=numbers(result,"incio_ativo ativo_sinal timeout sobretensao apos_queda")
        assert boot<.1 and on>4.9 and .40<timeout-.801<1.55 and 0<surge<.75 and off<.1,(tag,result)
        passed[tag]=result
        tag=f"alimentacao_{label}"
        result=run(args.spice,args.out,tag,supply(paths,v,t,bs,args.out/f"{tag}.dat"))
        vo,vl,down,first,second,again=numbers(result,"v_cam_min v_log_min queda primeiro segundo v_apos")
        delay={-10:.700,27:.350,60:.150}[t]
        assert min(vo,vl,again)>4.75 and down<.1 and 0<first-delay<.025 and .900<second-delay<.940,(tag,result)
        passed[tag]=result

    tag="dreno_em_curto"
    result=run(args.spice,args.out,tag,power(paths,12.6,24,.30,60,True,args.out/f"{tag}.dat"))
    assert result["gate_on"]<.1 and result["i_liberado"]>.4 and result["i_final"]<.001 and .12<result["soltura"]<.17,result
    passed[tag]=result
    (args.out/"resultados.json").write_text(json.dumps(passed,indent=2)+"\n")
    print(f"NGSPICE_ANALOGICO={len(passed)} cenários aprovados")
    with TemporaryDirectory(prefix="ifsp-spice-") as temporary:
        root=Path(temporary)
        deck=power(paths,12,30,.10,27,False,root/"mutacao.dat")
        assert "Dclamp d_a d_k D5822" in deck
        faulty=run(args.spice,root,"sem_d1",deck.replace("Dclamp d_a d_k D5822","* D1 ausente"))
        assert faulty["pico"]>25, faulty
        (args.out/"controle_negativo.json").write_text(json.dumps({"sem_D1_pico_V":faulty["pico"]})+"\n")
        print(f"NGSPICE_MUTACAO=1 detectada, VDS sem D1: {faulty['pico']:.2f} V")

if __name__=="__main__":
    main()
