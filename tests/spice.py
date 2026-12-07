import re
import sys
from pathlib import Path

log = Path(sys.argv[1]).read_text()
measurements = {name:float(value) for name,value in
                re.findall(r"^(\w+)\s+=\s+([0-9.eE+\-]+)",log,re.M)}
assert 4.5 < measurements["gate_dc"] < 5
assert 0.38 < measurements["current_dc"] < 0.42
assert 12 < measurements["v_dreno"] < 15
assert 0.060 < measurements["normal_10pct"] < 0.080
assert 0.150 < measurements["emerg_10pct"] < 0.170
assert 10e-6 < measurements["cap_min"] < measurements["cap_max"] < 100e-6
print("MEDIDAS_SPICE=7")
for name,value in measurements.items():
    print(f"{name}={value:.7g}")
