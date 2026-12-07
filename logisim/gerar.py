"""Gera o projeto Logisim Evolution 5.0.0 com subcircuitos e painel."""
from pathlib import Path
import xml.etree.ElementTree as E

root = E.Element("project", version="1.0", source="5.0.0")
libraries = ["Wiring", "Gates", "Plexers", "Arithmetic", "Memory", "I/O", "TTL", "BFH-Praktika", "Base"]
for i, name in enumerate(libraries):
    E.SubElement(root, "lib", name=str(i), desc="#" + name)
E.SubElement(root,"main",name="Painel_de_bancada")
circuits = {}

def attr(node, **attrs):
    for name, value in attrs.items():
        E.SubElement(node,"a",name=name,val=str(value))

def loc(x,y):
    return f"({x},{y})"

def specs(words):
    return {w.split(":")[0]: int(w.split(":")[1]) if ":" in w else 1 for w in words.split()}

class Circuit:
    def __init__(self, name, ins, outs, caption=""):
        self.name = name
        self.i, self.o = specs(ins), specs(outs)
        self.element = E.SubElement(root,"circuit",name=name)
        self.nets = {"ZERO":1,"ONE":1,**self.i,**self.o}
        self.pins = {}
        self.appearance = None
        if name != "Painel_de_bancada":
            width = max(220, 15*max(len(n) for n in self.i | self.o))
            width = (width+9)//10*10
            height = max(len(self.i),len(self.o))*20+50
            self.appearance = E.SubElement(self.element,"appear")
            E.SubElement(self.appearance,"rect",x="50",y="50",width=str(width),
                         height=str(height),fill="#eef5f7",stroke="#284d60",
                         **{"stroke-width":"2"})
            self.aptext(name.replace("_"," "),50+width//2,69,14,"middle")
            self.layout = {}
            for ns, xs in ((self.i,50),(self.o,50+width)):
                for k,n in enumerate(ns):
                    self.layout[n] = (xs-50,40+20*k)
                    self.aptext(n,xs+8 if ns is self.i else xs-8,94+20*k,11,
                                "start" if ns is self.i else "end")
            E.SubElement(self.appearance,"circ-anchor",x="47",y="47",
                         width="6",height="6",facing="east")
        if caption:
            self.label(60,30,caption,15)
        circuits[name] = self

    def aptext(self,s,x,y,size,anchor):
        el=E.SubElement(self.appearance,"text",x=str(x),y=str(y),fill="#193346",
                        **{"font-size":str(size),"font-family":"SansSerif","text-anchor":anchor})
        el.text=s

    def comp(self,name,x,y,lib,**attrs):
        el=E.SubElement(self.element,"comp",name=name,loc=loc(x,y))
        if lib is not None:
            el.set("lib",str(lib))
        attr(el,**attrs)
        return el

    def wire(self,x,y,a,b):
        if (x,y)!=(a,b):
            assert x==a or y==b
            E.SubElement(self.element,"wire",{"from":loc(x,y),"to":loc(a,b)})

    def label(self,x,y,s,size=13):
        self.comp("Text",x,y,8,text=s,font=f"SansSerif plain {size}",halign="left")

    def tunnel(self,n,x,y,d="east",w=None):
        if w is not None:
            assert n not in self.nets or self.nets[n]==w,(n,w,self.nets.get(n))
            self.nets[n]=w
        self.comp("Tunnel",x,y,0,label=n,facing=d,width=self.nets.setdefault(n,1),
                  labelfont="SansSerif plain 11")

    def pin(self,n,x,y):
        self.pins[n]=(x,y)
        inp=n in self.i
        self.comp("Pin",x,y,0,label=n,width=self.nets[n],facing="east" if inp else "west",
                  type="input" if inp else "output",
                  **({"initial":"0x1"} if inp and n in ("RESET","INCENDIO_N","REX_N","LOCKDOWN_N") else {}))
        end=x+30 if inp else x-30
        self.wire(x,y,end,y)
        self.tunnel(n,end,y,"west" if inp else "east")
        if self.appearance is not None:
            a,b=self.layout[n]
            E.SubElement(self.appearance,"circ-port",x=str(46+a),y=str(86+b-40),
                         width="8",height="8",dir="in" if inp else "out",pin=f"{x},{y}")

    def edge_pins(self,rin=60,rout=860,y=90,step=30):
        for keys,x in ((self.i,rin),(self.o,rout)):
            for k,n in enumerate(keys):
                self.pin(n,x,y+step*k)

    def constants(self,x,y):
        for i,n in enumerate(("ZERO","ONE")):
            self.comp("Constant",x,y+30*i,0,value=hex(i))
            self.wire(x,y+30*i,x+20,y+30*i)
            self.tunnel(n,x+20,y+30*i,"west")

    def block(self,name,x,y,connections=None):
        c=circuits[name]
        self.comp(name,x,y,None)
        for n in c.i | c.o:
            net=(connections or {}).get(n,n)
            if net is None:
                continue
            dx,dy=c.layout[n]
            sign=-1 if n in c.i else 1
            end=x+dx+sign*20
            self.wire(x+dx,y+dy,end,y+dy)
            self.tunnel(net,end,y+dy,"east" if sign<0 else "west",(c.i|c.o)[n])

    def gate(self,kind,x,y,out,*inputs):
        if kind=="NOT":
            self.comp("NOT Gate",x,y,1,size=20)
            ports=[(-20,0)]
        else:
            length=60 if kind=="XOR" else 50
            if kind in ("NAND","NOR"):
                length+=10
            self.comp(kind+" Gate",x,y,1,inputs=len(inputs),size=50)
            offsets={2:[-20,20],3:[-20,0,20],4:[-20,-10,10,20]}[len(inputs)]
            ports=[(-length,dy) for dy in offsets]
        for (dx,dy),n in zip(ports,inputs):
            self.tunnel(n,x+dx,y+dy)
        self.tunnel(out,x,y,"west")

    def ttl(self,name,x,y,pins,label):
        self.comp(name,x,y,6,ShowInternalStructure="true",label={"74HC283":"SOMADOR","74HC85":"COMPARADOR","74HC157":"SELETOR"}.get(label,label))
        size=len(pins)
        for i,n in enumerate(pins):
            if n is None:
                continue
            lower=i<size//2
            xp=x+(20*i+10 if lower else size*10-(i-size//2)*20-10)
            top=y+(30 if lower else -30)
            end=y+(60+30*(i%2))*(1 if lower else -1)
            self.wire(xp,top,xp,end)
            self.tunnel(n,xp,end,"north" if lower else "south")

    def split(self,bus,x,y,nets,join=False):
        self.comp("Splitter",x,y,0,incoming=len(nets),fanout=len(nets),
                  facing="west" if join else "east",appear="center",spacing=2)
        self.tunnel(bus,x,y,"west" if join else "east",len(nets))
        for bit,net in enumerate(nets):
            if net is not None:
                self.tunnel(net,x+(-20 if join else 20),y+20*(bit-len(nets)//2),
                            "east" if join else "west")

    def reg(self,x,y,data,out,width,clock,enable,reset,label=""):
        self.comp("Register",x,y,4,width=width,appearance="logisim_evolution",label=label)
        self.tunnel(out,x+60,y+30,"west",width)
        self.tunnel(data,x,y+30,"east",width)
        self.tunnel(enable,x,y+50)
        self.tunnel(clock,x,y+70)
        self.tunnel(reset,x+30,y+90,"north")

c=Circuit("Gray_binario","GRAY:3","ANGULO:3 FECHADA","Posição da folha · XOR em cascata")
c.edge_pins(rout=790)
c.split("GRAY",260,110,["G0","G1","G2"])
c.gate("XOR",490,110,"B1","G2","G1")
c.gate("XOR",490,210,"B0","B1","G0")
c.gate("NOR",500,320,"FECHADA","G2","B1","B0")
c.split("ANGULO",650,110,["B0","B1","G2"],join=True)

c=Circuit("Soma_e_limiar","BRUTO:4 LUX:4","SAT:4 CARRY LIMIAR","74×283, OR de saturação e 74×85")
c.edge_pins(rout=1040)
c.constants(70,230)
c.split("BRUTO",210,120,[f"S{k}" for k in range(4)])
c.split("LUX",210,250,[f"L{k}" for k in range(4)])
c.ttl("74283",360,130,["SUM1","L1","S1","SUM0","S0","L0","ZERO",None,
                        "CARRY","SUM3","L3","S3","SUM2","S2","L2",None],"74HC283")
for k in range(4):
    c.gate("OR",560,280+80*k,f"T{k}",f"SUM{k}","CARRY")
c.split("SAT",800,300,[f"T{k}" for k in range(4)],join=True)
c.ttl("7485",700,130,["ONE","ZERO","ONE","ZERO",None,None,"LT",None,
                       "ZERO","T0","ONE","T1","T2","ZERO","T3",None],"74HC85")
c.gate("NOT",850,260,"LIMIAR","LT")

c=Circuit("Faixa_ID","ID:4","ID_OK","Identificador entre 1 e 9")
c.edge_pins(rout=850)
c.split("ID",190,130,["D0","D1","D2","D3"])
c.gate("OR",390,95,"ID12","D1","D2")
c.gate("OR",390,165,"ID03","D0","D3")
c.gate("OR",570,95,"IDNZ","ID12","ID03")
c.gate("NAND",570,165,"IDLE9","D3","ID12")
c.gate("AND",730,125,"ID_OK","IDNZ","IDLE9")

c=Circuit("HC148_prioridade","I_N:8 EI_N","COD_N:3 GS_N EO_N",
          "74HC148 · entradas ativas em 0, precedência de I7 até I0")
c.edge_pins(rout=1190)
c.split("I_N",175,175,[f"I{k}" for k in range(8)])
c.gate("NOT",340,95,"PREFIX8","EI_N")
for idx,k in enumerate(range(7,-1,-1)):
    x=450+(idx//4)*380
    y=100+(idx%4)*125
    c.gate("NOT",x-90,y+55,f"REQ{k}",f"I{k}")
    c.gate("AND",x+70,y,f"PREFIX{k}",f"I{k}",f"PREFIX{k+1}")
    c.gate("AND",x+70,y+55,f"WIN{k}",f"REQ{k}",f"PREFIX{k+1}")
for k in range(3):
    c.gate("NOR",880,640+85*k,f"CODE{k}",*[f"WIN{j}" for j in range(8) if j&(1<<k)])
c.gate("OR",700,640,"GS_N","EI_N","PREFIX0")
c.gate("NOT",700,730,"EO_N","PREFIX0")
c.split("COD_N",1030,715,["CODE0","CODE1","CODE2"],join=True)

c=Circuit("Nucleo_NAND","F VIDA FECHADA INCENDIO_N REX_N LOCKDOWN_N",
          "COD_N:3 GS_N EO_N DESTRAVA ALARME","Emergência › saída interna › lockdown › via facial")
c.edge_pins(rout=1110)
c.constants(80,320)
c.gate("NAND",330,115,"I4_N","F","VIDA","FECHADA")
c.gate("NAND",330,215,"ELEGIVEL","I4_N","I4_N")
c.gate("NAND",520,215,"FACIAL_N","ELEGIVEL","LOCKDOWN_N")
c.split("I_N",540,450,["ONE","ONE","ONE","ONE","I4_N","LOCKDOWN_N","REX_N","INCENDIO_N"],join=True)
c.block("HC148_prioridade",670,360,{"EI_N":"ZERO"})
c.split("COD_N",925,370,[None,"COD1_N",None])
c.gate("NAND",1010,125,"DESTRAVA","COD1_N","FACIAL_N")
c.gate("NAND",330,300,"NVIDA","VIDA","VIDA")
c.gate("NAND",650,285,"ALARME_N","F","NVIDA","COD1_N")
c.gate("NAND",1010,280,"ALARME","ALARME_N","ALARME_N")

c=Circuit("Registro_HC173","D:4 CAP MR E1_N E2_N OE1_N OE2_N","Q:4 CONECTADO",
          "74HC173 · retenção, reset assíncrono e isolamento do barramento")
c.edge_pins(rout=850)
c.gate("NOR",320,120,"CAP_EN","E1_N","E2_N")
c.gate("NOR",330,280,"CONECTADO","OE1_N","OE2_N")
c.reg(440,140,"D","MEM",4,"CAP","CAP_EN","MR","D × 4")
c.comp("Controlled Buffer",680,180,1,width=4)
c.tunnel("MEM",660,180)
c.tunnel("CONECTADO",670,190,"north")
c.tunnel("Q",680,180,"west")

c=Circuit("Serial_HCT595","DATA SCLK LOAD RESET INJETAR QUADRO:16","FRAME:16",
          "Dois 74HCT595 · deslocamento série e latch paralelo")
c.edge_pins(rout=1080)
c.constants(90,310)
c.comp("Shift Register",360,150,4,length=16,parallel="true",appearance="classic")
c.tunnel("DATA",360,150)
c.tunnel("ONE",360,140)
c.tunnel("SCLK",360,160)
c.tunnel("RESET",370,170,"north")
c.tunnel("ZERO",370,130,"south")
for k in range(16):
    c.wire(380+10*k,170,380+10*k,190)
    c.tunnel(f"SHIFT{k}",380+10*k,190,"north")
c.split("SHIFT",600,340,[f"SHIFT{k}" for k in range(16)],join=True)
c.comp("Multiplexer",790,150,2,width=16,select=1,enable="false")
c.tunnel("SHIFT",760,140,w=16)
c.tunnel("QUADRO",760,160,w=16)
c.tunnel("INJETAR",770,170,"north")
c.tunnel("WORD",790,150,"west",16)
c.reg(925,120,"WORD","FRAME",16,"LOAD","ONE","ZERO","Latch de saída")

c=Circuit("Prazo_da_amostra","TAG TICK RESET","FRESH RESTAM:7",
          "Modelo discreto do 74HC123 · 100 passos de 10 ms")
c.edge_pins(rout=790)
c.constants(70,245)
c.reg(232,95,"TAG","SYNC1",1,"TICK","ONE","RESET")
c.reg(400,95,"SYNC1","SYNC2",1,"TICK","ONE","RESET")
c.reg(568,95,"SYNC2","ANTERIOR",1,"TICK","ONE","RESET")
c.gate("XOR",720,226,"RECARREGA","SYNC2","ANTERIOR")
c.comp("Constant",550,250,0,width=7,value="0x64")
c.tunnel("PRAZO",550,250,"west",7)
c.comp("Counter",660,310,4,width=7,max="0x64",appearance="classic")
for n,x,y,d,w in [("PRAZO",630,310,"east",7),("TICK",640,330,"north",1),
                   ("RESET",650,330,"north",1),("RECARREGA",630,300,"east",1),
                   ("ZERO",640,290,"south",1),("FRESH",630,320,"east",1),
                   ("RESTAM",660,310,"west",7)]:
    c.tunnel(n,x,y,d,w)
c.split("RESTAM",395,340,[f"B{k}" for k in range(7)])
c.gate("OR",565,405,"NZ0","B0","B1","B2","B3")
c.gate("OR",565,485,"NZ1","B4","B5","B6")
c.gate("OR",735,475,"FRESH","NZ0","NZ1")

c=Circuit("Diagnostico","ID:4 SAT:4 SEL MOSTRA","SELEC:4 UNIDADES:4 DEZENA SEG:7",
          "74HC157 · binário para dois dígitos BCD · decodificador 4511")
c.edge_pins(rout=1100)
c.constants(75,260)
c.split("ID",190,120,[f"D{k}" for k in range(4)])
c.split("SAT",190,250,[f"T{k}" for k in range(4)])
c.ttl("74157",330,130,["SEL","D0","T0","M0","D1","T1","M1",None,"M2",
                       "T2","D2","M3","T3","D3","ZERO",None],"74HC157")
c.split("SELEC",560,150,[f"M{k}" for k in range(4)],join=True)
c.gate("OR",400,240,"M12","M1","M2")
c.gate("AND",565,240,"TENS_RAW","M3","M12")
c.gate("AND",740,240,"DEZENA","TENS_RAW","MOSTRA")
c.ttl("74283",630,365,["BCD1","TENS_RAW","M1","BCD0","M0","ZERO","ZERO",None,
                        None,"BCD3","ZERO","M3","BCD2","M2","TENS_RAW",None],"BCD")
c.split("UNIDADES",930,320,[f"BCD{k}" for k in range(4)],join=True)
c.comp("BCD_to_7_Segment_decoder",360,540,7)
c.tunnel("UNIDADES",370,620,"north",4)
for a,(dx,dy) in zip("abcdefg",[(20,0),(30,0),(20,60),(10,60),(0,60),(10,0),(0,0)]):
    x,y=360+dx,540+dy
    end=y+(-30 if dy==0 else 10)
    c.wire(x,y,x,end)
    c.tunnel("RAW_"+a,x,end,"south" if dy==0 else "north")
# Ajuste dos glifos específicos do CD4511B da TI: 6 sem a, 9 sem d.
for bit in range(4):
    c.gate("NOT",440+145*(bit//2),745+55*(bit%2),f"NBCD{bit}",f"BCD{bit}")
c.gate("NAND",790,745,"NAO6","NBCD3","BCD2","BCD1","NBCD0")
c.gate("NAND",790,835,"NAO9","BCD3","NBCD2","NBCD1","BCD0")
for k,a in enumerate("abcdefg"):
    glyph = {"a":("NAO6",), "d":("NAO9",)}.get(a,())
    c.gate("AND",700+160*(k//4),490+65*(k%4),"s_"+a,"RAW_"+a,"MOSTRA",*glyph)
c.split("SEG",1080,560,["s_"+a for a in "gfedcba"],join=True)

c=Circuit("Painel_de_bancada",
          "RESET DATA SCLK LOAD CAP WINDOW TICK INJETAR QUADRO:16 GRAY:3 LUX2:2 VIDA INCENDIO_N REX_N LOCKDOWN_N BUS_OFF DISP_SEL",
          "ANGULO:3 FECHADA PRESENTE FRESH AMOSTRA DESTRAVA ALARME BOBINA COD_N:3 GS_N EO_N ID_BUS:4 SAT:4 SELEC:4 UNIDADES:4 DEZENA SEG:7",
          "Fechadura eletrônica com reconhecimento facial · bancada IFSP")
c.label(55,61,"1. Publique com WINDOW=0: injete QUADRO ou desloque DATA; depois LOAD, CAP e WINDOW=1.")
c.label(55,82,"2. Alterne TAG (bit 11) e pulse TICK três vezes. A contagem expira após 100 pulsos sem transição.")
c.label(55,103,"3. Incêndio, REX e lockdown são ativos em 0. VIDA é injeção de bancada.")
for k,n in enumerate(c.i):
    c.pin(n,80,155+30*k)
for k,n in enumerate(c.o):
    c.pin(n,1480,155+25*k)
c.constants(80,710)
c.block("Serial_HCT595",280,125)
c.split("FRAME",600,340,
        [f"D{k}" for k in range(4)]+[f"S{k}" for k in range(4)]+[None,"PRESENT","CAND","TAG",None,None,None,None])
c.split("ID_D",725,215,[f"D{k}" for k in range(4)],join=True)
c.split("BRUTO",725,305,[f"S{k}" for k in range(4)],join=True)
c.split("LUX2",680,460,["L0","L1"])
c.split("LUX",780,490,["L0","L1","ZERO","ZERO"],join=True)
c.block("Prazo_da_amostra",282,340,{"RESTAM":"RESTANTE"})
c.block("Registro_HC173",860,115,{"D":"ID_D","MR":"RESET","E1_N":"ZERO","E2_N":"ZERO",
                                 "OE1_N":"BUS_OFF","OE2_N":"RESET","Q":"ID_BUS",
                                 "CONECTADO":None})
# Leitura do receptor com pull-downs. A saída ID_BUS continua observável antes da polarização.
c.split("ID_BUS",1190,150,[None]*4)
for k in range(4):
    yy=110+20*k
    xx=1235+25*k
    c.comp("Pull Resistor",xx,yy,0,pull="0",facing="south")
    c.wire(1210,yy,xx,yy)
    c.wire(xx,yy,1330,yy)
c.split("ID",1350,150,[None]*4,join=True)
c.block("Soma_e_limiar",860,360,{"CARRY":None})
c.block("Faixa_ID",860,505)
c.block("Gray_binario",280,500)
c.reg(615,535,"ONE","HAS_FRAME",1,"CAP","ONE","RESET","PRIMEIRA_CAP")
c.gate("AND",810,635,"ATIVA","HAS_FRAME","WINDOW","FRESH")
c.gate("AND",990,635,"AMOSTRA","ATIVA","CAND","PRESENT")
c.gate("AND",990,700,"PRESENTE","ATIVA","PRESENT")
c.gate("AND",1215,630,"F","AMOSTRA","ID_OK","LIMIAR")
c.block("Nucleo_NAND",280,785)
c.block("Diagnostico",865,785,{"SEL":"DISP_SEL","MOSTRA":"AMOSTRA"})
c.gate("NOR",720,955,"BOBINA","DESTRAVA","RESET")
c.split("SEG",1270,845,["s_"+a for a in "gfedcba"])
for x,ten in ((1280,True),(1360,False)):
    y=980
    c.comp("7-Segment Display",x,y,5,decimalPoint="false")
    for a,(dx,dy) in zip("abcdefg",[(20,0),(30,0),(20,60),(10,60),(0,60),(10,0),(0,0)]):
        delta=20+10*(dx//10)
        end=y+dy+(-delta if dy==0 else delta)
        c.wire(x+dx,y+dy,x+dx,end)
        c.tunnel(("DEZENA" if a in "bc" else "ZERO") if ten else "s_"+a,
                 x+dx,end,"south" if dy==0 else "north")
c.label(1260,1125,"Indicação decimal")

E.indent(root)
filename=Path(__file__).with_name("fechadura.circ")
E.ElementTree(root).write(filename,encoding="utf-8",xml_declaration=True)
