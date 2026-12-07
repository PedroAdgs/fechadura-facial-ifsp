"""Amostras em degraus do VCD real do testbench GHDL."""
from pathlib import Path
import sys

source, output = map(Path,sys.argv[1:3])
ordered = "sclk load cap window id_bus sat valid fresh unlock coil fire_n rex_n lock_n alarm reset".split()
codes = {}
values = {name:"NaN" for name in ordered}
header = True
top = False
time = 0

with source.open() as src, output.open("w") as dst:
    dst.write("us " + " ".join(ordered) + "\n")
    for raw in src:
        row = raw.strip()
        if row.startswith("$scope"):
            top = row.split()[2]=="tb_integracao"
        elif row.startswith("$var") and top:
            _,_,_,code,name,*_ = row.split()
            name=name.split("[")[0]
            if name in ordered:
                codes[code]=name
        elif row.startswith("$enddefinitions"):
            header=False
        elif not header and row.startswith("#"):
            dst.write(f"{time/1e9:g} " + " ".join(str(values[n]) for n in ordered) + "\n")
            time=int(row[1:])
        elif not header and row and not row.startswith("$"):
            bits, code = row[1:].split() if row[0]=="b" else (row[0],row[1:])
            if code in codes:
                values[codes[code]]=int(bits,2) if set(bits)<={"0","1"} else "NaN"
    dst.write(f"{time/1e9:g} " + " ".join(str(values[n]) for n in ordered) + "\n")
