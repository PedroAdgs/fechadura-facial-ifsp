"""Troca um ponto por vez em cópias isoladas e exige uma falha funcional."""
from pathlib import Path
from shutil import copytree
import os
import subprocess
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LOGS = ROOT / "build/mutacoes"
LOGS.mkdir(parents=True,exist_ok=True)
GHDL = os.environ.get("GHDL","ghdl")
JAR = os.environ["LOGISIM_JAR"]
CASES = ROOT / "build/casos-logisim.tsv"

def invoke(cmd,cwd,log):
    result = subprocess.run(cmd,cwd=cwd,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
    log.write(result.stdout)
    return result

def must_fail(result,diagnostic,name):
    assert result.returncode != 0 and diagnostic in result.stdout,(name,result.stdout)
    print("DETECTADA",name)

mutants = [
    ("saturacao","controlador.vhd","total(k) or co","total(k) and co","tb_blocos","saturation/threshold"),
    ("prioridade","msi.vhd","for k in 7 downto 0","for k in 0 to 7","tb_blocos","priority 148"),
    ("polaridade_incendio","controlador.vhd","fire_n & rex_n","(not fire_n) & rex_n","tb_blocos","decision/overlap"),
    ("lockdown","controlador.vhd","req_n or not lockdown_n","req_n","tb_blocos","decision/overlap"),
    ("faixa_id","controlador.vhd"," and not (id(3) and (id(2) or id(1)))","","tb_integracao","ID range"),
    ("saida_registro","msi.vhd","(oe1_n or oe2_n) = '0'","(oe1_n and oe2_n) = '0'","tb_blocos","tristate"),
]

with TemporaryDirectory(prefix="ifsp-mutacoes-") as work:
    wd=Path(work)
    for name,filename,before,after,tb,diagnostic in mutants:
        case=wd/name
        case.mkdir()
        for src in ("msi.vhd","controlador.vhd"):
            original = (ROOT / "vhdl" / src).read_text()
            if src==filename:
                assert original.count(before)==1,(name,before)
                original=original.replace(before,after)
            (case / src).write_text(original)
        with (LOGS / f"{name}.log").open("w",encoding="utf-8") as log:
            compile_result=invoke([GHDL,"-a","--std=08","msi.vhd","controlador.vhd",
                                   str(ROOT / f"tests/{tb}.vhd")],case,log)
            assert compile_result.returncode==0,(name,compile_result.stdout)
            result=invoke([GHDL,"-r","--std=08",tb,"--assert-level=error"],case,log)
            must_fail(result,diagnostic,name)

    for name,cname,component,changes in [
        ("logisim_saturacao","Soma_e_limiar","OR Gate",{"name":"AND Gate"}),
        ("logisim_polaridade","Nucleo_NAND","NAND Gate",{"name":"NOR Gate"}),
    ]:
        parsed=ET.parse(ROOT/"logisim/fechadura.circ")
        sub=parsed.find(f"./circuit[@name='{cname}']")
        element=sub.find(f"./comp[@name='{component}']")
        element.attrib.update(changes)
        copy=wd/(name+".circ")
        parsed.write(copy,encoding="utf-8",xml_declaration=True)
        with (LOGS/(name+".log")).open("w",encoding="utf-8") as log:
            result=invoke(["java","-Djava.awt.headless=true","-cp",JAR,str(ROOT/"tests/SimulaLogisim.java"),
                           str(copy),str(CASES)],wd,log)
            must_fail(result,"AssertionError: Linha",name)

    case=copytree(ROOT/"hardware",wd/"pino",ignore=lambda p,n:["__pycache__"] if "__pycache__" in n else [])
    file=case/"score.kicad_sch"
    original=file.read_text()
    key=str(uuid5(NAMESPACE_URL,"ifsp-led-visao/U8/10/net"))
    lines=original.splitlines(keepends=True)
    index,= [i for i,line in enumerate(lines) if key in line]
    assert 'global_label "SAT0"' in lines[index]
    lines[index]=lines[index].replace('global_label "SAT0"','global_label "SAT1"')
    file.write_text("".join(lines))
    with (LOGS/"kicad_pino.log").open("w",encoding="utf-8") as log:
        result=invoke(["kicad-cli","sch","export","netlist","--format","kicadxml","-o",
                       "mutante.xml","fechadura.kicad_sch"],case,log)
        assert result.returncode==0,result.stdout
        result=invoke(["python3",str(ROOT/"tests/pinos.py"),"mutante.xml"],case,log)
        must_fail(result,"('U8', 10)", "kicad_pino")
print("MUTACOES_DETECTADAS=9")
