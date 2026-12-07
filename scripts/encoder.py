"""Desenha um gabarito paramétrico, sem assumir tolerância mecânica."""
import math
from pathlib import Path
import sys

def point(radius,angle):
    a=math.radians(angle)
    return f"{63+radius*math.sin(a):.3f},{72-radius*math.cos(a):.3f}"

def band(r0,r1,a0,a1):
    return (f"M {point(r0,a0)} L {point(r1,a0)} A {r1},{r1} 0 0 1 {point(r1,a1)} "
            f"L {point(r0,a1)} A {r0},{r0} 0 0 0 {point(r0,a0)} Z")

out=['''<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="148mm" viewBox="0 0 210 148">
<rect width="210" height="148" fill="white"/>
<g fill="#172c40" font-family="DejaVu Sans" font-size="3.6">
<text x="12" y="13" font-size="5.5" font-weight="700">Gabarito de bancada · sensor angular Gray</text>
<text x="119" y="29" font-weight="700">Disco de referência Ø100 mm</text>
<text x="119" y="38">Centro no eixo da folha ou bancada.</text>
<text x="119" y="44">Pistas G2, G1 e G0 nos raios 22, 32 e 42 mm.</text>
<text x="119" y="50">Branco: contato fechado ao GND (bit 0).</text>
<text x="119" y="56">Azul: contato aberto, pull-up (bit 1).</text>
<text x="119" y="65">Fixe três seguidores na mesma radial.</text>
<text x="119" y="71">Ajuste a fase de cada pista com multímetro.</text>
<text x="119" y="77">Use um came escalonado ou trilhas condutivas.</text>
<text x="119" y="83">Escolha curso e pressão dos contatos em ensaio.</text>
<text x="119" y="93">Setores de 15° com centro em 0° até 105°.</text>
<text x="119" y="99">Impressão em escala 100%; confira a régua.</text>
<text x="119" y="119">50 mm</text>
</g>
<line x1="119" y1="124" x2="169" y2="124" stroke="#172c40" stroke-width="0.4"/>
<path d="M 119,122 v4 M 169,122 v4" stroke="#172c40" stroke-width="0.4"/>
<circle cx="63" cy="72" r="50" fill="none" stroke="#172c40" stroke-width=".35"/>
<circle cx="63" cy="72" r="2.5" fill="none" stroke="#172c40" stroke-width=".35"/>''']
for sector in range(8):
    code=sector^(sector>>1)
    center=15*sector
    for i, radius in enumerate((42,32,22)):
        fill="#32698d" if code>>i&1 else "#fff"
        out.append(f'<path d="{band(radius-4,radius+4,center-7.5,center+7.5)}" fill="{fill}" stroke="#172c40" stroke-width=".28"/>')
    x,y=point(47,center).split(",")
    out.append(f'<text x="{x}" y="{y}" text-anchor="middle" font-family="DejaVu Sans" font-size="2.1">{code:03b}</text>')
out.append("</svg>")
Path(sys.argv[1]).write_text("\n".join(out))
