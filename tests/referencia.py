"""Oráculo comportamental independente para os cenários do Logisim."""
from itertools import product
from pathlib import Path
import sys

DIGITS = (126,48,109,121,51,91,31,112,127,115)
GRAY_ORDER = (0,1,3,2,6,7,5,4)

def encoder(requests, enabled=True):
    winner = max(requests, default=-1) if enabled else -1
    return {"COD_N": 7 if winner == -1 else 7-winner,
            "GS_N": int(winner == -1), "EO_N": int(winner >= 0 or not enabled)}

def decision(f, live, closed, fire_n, rex_n, lock_n):
    requests = []
    if not fire_n:
        requests.append(7)
    if not rex_n:
        requests.append(6)
    if not lock_n:
        requests.append(5)
    if all((f, live, closed)):
        requests.append(4)
    winner = max(requests, default=-1)
    return encoder(requests) | {"DESTRAVA": int(winner in (7,6,4)),
                               "ALARME": int(f and not live and winner < 6)}

def emit(file):
    def row(circuit, inn, out):
        encode = lambda data: ",".join(f"{k}={v}" for k,v in data.items())
        file.write(f"{circuit}\t{encode(inn)}\t{encode(out)}\n")

    for a,g in enumerate(GRAY_ORDER):
        row("Gray_binario",{"GRAY":g},{"ANGULO":a,"FECHADA":int(a==0)})
    for id_num in range(16):
        row("Faixa_ID",{"ID":id_num},{"ID_OK":int(id_num in range(1,10))})
    for a,b in product(range(16),repeat=2):
        m = min(15,a+b)
        row("Soma_e_limiar",{"BRUTO":a,"LUX":b},
            {"SAT":m,"CARRY":int(a+b>=16),"LIMIAR":int(m>=10)})
        for sel,show in product(range(2),repeat=2):
            chosen = (a,b)[sel]
            row("Diagnostico",{"ID":a,"SAT":b,"SEL":sel,"MOSTRA":show},
                {"SELEC":chosen,"UNIDADES":chosen%10,"DEZENA":int(chosen>=10)*show,
                 "SEG":DIGITS[chosen%10]*show})
    for pins in range(256):
        active = [i for i in range(8) if pins // 2**i % 2 == 0]
        for disabled in range(2):
            row("HC148_prioridade",{"I_N":pins,"EI_N":disabled},encoder(active,not disabled))
    for flags in product(range(2),repeat=6):
        row("Nucleo_NAND",dict(zip(("F","VIDA","FECHADA","INCENDIO_N","REX_N","LOCKDOWN_N"),flags)),
            decision(*flags))

    for en1,en2,oe1,oe2,d in product(range(2),range(2),range(2),range(2),range(16)):
        row("Registro_HC173",{"MR":1,"CAP":0,"D":d,"E1_N":en1,"E2_N":en2,"OE1_N":oe1,"OE2_N":oe2},{})
        row("Registro_HC173",{"MR":0},{})
        stored = 0 if en1 or en2 else d
        row("Registro_HC173",{"CAP":1},{"Q":"U" if oe1 or oe2 else stored,
                                      "CONECTADO":int(not(oe1 or oe2))})
        row("Registro_HC173",{"E1_N":0,"E2_N":0,"OE1_N":0,"OE2_N":0,"D":15-d},{"Q":stored})
        row("Registro_HC173",{"CAP":0},{"Q":stored})
        row("Registro_HC173",{"CAP":1},{"Q":15-d})
    row("Registro_HC173",{"MR":1},{"Q":0})

    r = lambda inn,out: row("Painel_de_bancada",inn,out)
    r({"RESET":1,"DATA":0,"SCLK":0,"LOAD":0,"CAP":0,"WINDOW":0,"TICK":0,"INJETAR":0,"QUADRO":0,
       "GRAY":0,"LUX2":0,"VIDA":0,"INCENDIO_N":1,"REX_N":1,"LOCKDOWN_N":1,"BUS_OFF":0,"DISP_SEL":0},
      {"FRESH":0,"AMOSTRA":0,"DESTRAVA":0,"BOBINA":0,"ALARME":0})
    r({"INCENDIO_N":0},{"DESTRAVA":1,"BOBINA":0,"COD_N":0})
    r({"RESET":0,"INCENDIO_N":1,"VIDA":1},{"FRESH":0,"AMOSTRA":0,"DESTRAVA":0,"BOBINA":1})
    tag = 0

    def publish(id_num,score,flags, serial=False, flip=True):
        nonlocal tag
        tag ^= flip
        word = 2048*tag + 512*flags + 16*score + id_num
        r({"WINDOW":0,"INJETAR":int(not serial),"LOAD":0,"CAP":0,"TICK":0},
          {"AMOSTRA":0,"DESTRAVA":0,"SEG":0})
        if serial:
            for k in range(15,-1,-1):
                r({"DATA":word//2**k%2},{"AMOSTRA":0})
                r({"SCLK":1},{})
                r({"SCLK":0},{})
        else:
            r({"QUADRO":word},{})
        r({"LOAD":1},{"AMOSTRA":0})
        r({"CAP":1,"LOAD":0},{"ID_BUS":id_num,"AMOSTRA":0})
        r({"CAP":0,"WINDOW":1},{})
        for _ in range(3):
            r({"TICK":1},{})
            r({"TICK":0},{})

    publish(9,15,3,serial=True)
    r({"DISP_SEL":1,"LUX2":3},{"DESTRAVA":1,"AMOSTRA":1,"SAT":15,"DEZENA":1,"SEG":91,"COD_N":3})
    for id_num in range(16):
        publish(id_num,10,3)
        r({},{"DESTRAVA":int(id_num in range(1,10))})
    publish(1,9,3)
    r({"LUX2":0},{"DESTRAVA":0,"SAT":9,"DEZENA":0})
    r({"LUX2":1},{"DESTRAVA":1,"SAT":10,"DEZENA":1,"SEG":126})
    r({"BUS_OFF":1},{"DESTRAVA":0})
    r({"BUS_OFF":0,"GRAY":4},{"ANGULO":7,"FECHADA":0,"DESTRAVA":0})
    r({"GRAY":0,"LOCKDOWN_N":0},{"COD_N":2,"DESTRAVA":0})
    r({"REX_N":0},{"COD_N":1,"DESTRAVA":1})
    r({"INCENDIO_N":0},{"COD_N":0,"DESTRAVA":1})
    r({"INCENDIO_N":1,"REX_N":1,"LOCKDOWN_N":1,"VIDA":0},{"ALARME":1,"DESTRAVA":0})
    publish(0,0,1)
    r({},{"PRESENTE":1,"ALARME":0,"AMOSTRA":0})
    publish(0,0,0)
    r({},{"PRESENTE":0,"AMOSTRA":0,"DESTRAVA":0})
    r({"VIDA":1},{})
    publish(4,11,3)
    for _ in range(99):
        r({"TICK":1},{"FRESH":1,"DESTRAVA":1})
        r({"TICK":0},{})
    r({"TICK":1},{"FRESH":0,"DESTRAVA":0,"BOBINA":1,"SEG":0})
    r({"TICK":0},{})
    publish(4,11,3,flip=False)
    r({},{"FRESH":0,"DESTRAVA":0})
    publish(4,11,3)
    r({},{"FRESH":1,"DESTRAVA":1})
    r({"WINDOW":0},{"FRESH":1,"DESTRAVA":0})
    r({"RESET":1},{"FRESH":0,"DESTRAVA":0,"BOBINA":0})
    r({"RESET":0,"WINDOW":1},{})
    for _ in range(3):
        r({"TICK":1},{})
        r({"TICK":0},{})
    r({},{"FRESH":tag,"AMOSTRA":0,"DESTRAVA":0,"BOBINA":1})

if __name__ == "__main__":
    with Path(sys.argv[1]).open("w") as handle:
        emit(handle)
