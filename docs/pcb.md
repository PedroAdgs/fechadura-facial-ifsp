---
title: "Fechadura facial · PCB 1.0"
subtitle: "Montagem e verificação digital do protótipo acadêmico"
lang: pt-BR
geometry: margin=20mm
---

## Arquivos e configuração

Abra `hardware/fechadura.kicad_pro` e `hardware/fechadura.kicad_pcb` no KiCad 10.0.8. A biblioteca de pegadas dos displays está em `hardware/IFSP_LED.pretty`. Consulte os [desenhos de montagem](../entrega/pcb/), o [cobre](../entrega/pcb/cobre.pdf) e as [curvas ngspice](../entrega/pcb/ondas.pdf). Os arquivos PNG foram renderizados no KiCad. A pasta `hardware/modelos3d/` contém os modelos de visualização dos displays DS1, DS2 e do fusível F1 com clipes. Os modelos representam as dimensões externas e usam detalhes gráficos simplificados. [Kingbright, SC56-11SRWA](https://www.kingbrightusa.com/images/catalog/spec/sc56-11srwa.pdf) · [Littelfuse, clipes série 111](https://www.littelfuse.com/assetdocs/littelfuse-fuse-clip-111-datasheet?assetguid=b1ca8750-5406-48d2-b921-b86728e90adf)

A placa é FR-4 de **176 × 116 mm**, duas faces de cobre de **35 µm**, espessura nominal de **1,60 mm**. Use quatro espaçadores e parafusos M3. As vias são 0,60/0,30 mm. Os Gerbers X2 incluem duas camadas de cobre, máscaras, legendas, pastas de solda e perfil. O Excellon métrico usa a mesma origem do Gerber e separa furação metalizada de não metalizada. O arquivo IPC-D-356 transfere redes e coordenadas para conferência CAM.

Sinais usam trilhas de 0,25 mm. As redes lógicas de alimentação usam 0,45 mm com alívios menores que 1 mm próximos de alguns pads. A alimentação de 12 V e as redes de potência da bobina usam 0,90 mm. O positivo e o retorno da câmera, assim como o retorno dedicado de potência de Q1, usam 1,20 mm. As duas faces incluem áreas de GND. Quatro pads de terra com espaço insuficiente para alívio térmico têm ligação direta ao plano. A montagem manual pode exigir maior capacidade térmica nesses pontos.

![Face superior renderizada no KiCad.](../entrega/pcb/frente.png)

## Montagem e chicotes

Comece com os SMD da face inferior, C20 a C43 (0805) e R27 a R35 (1206). Na face superior, solde U3 e U5 (SOIC-16), depois passivos, soquetes DIP opcionais e conectores. Use DIP com 7,62 mm entre fileiras. Q1 é IRLZ44NPBF TO‑220 com G/D/S nos pinos 1/2/3. A aba de Q1 está no dreno. Q2 e U20 são TO‑92 com pernas conformadas para passo de 2,54 mm. Q2 exige C/B/E. U20 exige a versão **MCP100-475DI/TO**, com RESET/VDD/VSS no sentido numerado pela pegada. Compare a face plana com o desenho, pois a variante H tem outra pinagem.

C4/C5 são filme de 4,7 µF, passo de 15 mm, com corpo até 18 × 11 mm. Um exemplo dimensional é o WIMA MKS4C044704D00KSSD de 63 V. F1 usa clipes horizontais de quatro furos, tipo Littelfuse 111, para fusível retardado 5 × 20 mm de 1,5 A. Os dois furos de cada clipe pertencem à mesma rede. Confira os eletrolíticos e a faixa do cátodo dos diodos. DS1 é unidades e DS2 dezenas. O ponto na serigrafia indica pino 1. A pegada segue as dimensões do Kingbright SC56-11SRWA. [Kingbright](https://www.kingbrightusa.com/images/catalog/spec/sc56-11srwa.pdf) · [WIMA](https://www.wima.de/wp-content/uploads/media/WIMA_Main_Catalogue_2026.pdf) · [Microchip](https://ww1.microchip.com/downloads/en/devicedoc/11187f.pdf)

| Interface | Ordem por número de pino |
|---|---|
| J2 – Fonte isolada externa de 12 V | +12 V, GND |
| U21 – chicote do buck LM2596 externo | IN+, IN−, OUT+, OUT− |
| J3 – corte físico | +12 V protegido, retorno dos contatos NC |
| J4 – IPEC M150 | positivo da bobina, retorno chaveado |
| J1 – XIAO ESP32S3 Sense | 5 V, GND, DATA D0, SCLK D1, LOAD D3, WINDOW D4 |
| J5 – piezo ativo | +5 V, retorno chaveado pelo BC337 |
| J6 – diagnóstico de 5 V | UNLOCK, ALARM, COIL, PRES_ACTIVE, ACTIVE, GND |
| J7 – painel | +5 V, BUS_OFF, DISP_SEL |
| J8 – laboratório | +5 V, LUX0, LUX1, LIVE |
| J9 – sondas | GND, LOAD, CAP, TAG, FRESH, RESET_OK |
| J10 – Gray para contatos secos | GR0, GR1, GR2, GND |
| J11 – controles NA para GND | FIRE_N, REX_N, LOCK_N, GND |
| J12 – posição e prioridade | B0, B1, B2, CLOSED, CODE0_N, CODE1_N, CODE2_N, GS_N, EO_N, GND |

Use bornes horizontais de passo 5,08 mm em J2, J3, J4 e U21. Oriente as entradas de fio conforme o desenho mecânico e preveja o raio de dobra do chicote por cima da placa. A câmera, fonte, buck e eletroímã ficam em suportes separados. Ajuste o buck para 5,00 V com a placa e a câmera desacopladas. Para cadastro via USB, desconecte J1. Mantenha cabos curtos para DATA, SCLK, LOAD, WINDOW e GND. Use contatos NC com aptidão para interrupção da carga em corrente contínua em J3 e conserve o dispositivo independente de saída física. A BOM acadêmica existente estima R$ 715,28 com periféricos e montagem em placa universal. A fabricação da PCB, os espaçadores e o frete requerem orçamento próprio.

## Metodologia de verificação

A paridade do KiCad confronta o PCB com o esquema. Um verificador separado lê todos os terminais, mede as larguras de trilhas e extrai 24 caminhos da malha de cobre. Uma terceira leitura confere contorno, pads, coordenadas, vias e furação dos arquivos CAM. Para reproduzir no Fedora, use KiCad 10 com as bibliotecas de pegadas/3D e o módulo Python `pcbnew`, ngspice 47 com XSPICE, gnuplot, Pandoc, XeLaTeX e Poppler.

```sh
make pcb-validar
make pcb-simular NGSPICE=/caminho/ngspice
make -j3 pcb-entrega NGSPICE=/caminho/ngspice
```

`make pcb-rotear FREEROUTING=/caminho/freerouting-cli` gera uma nova candidata em `build/pcb/`. O posicionamento é scriptado, com rotas de potência travadas. A placa validada está no arquivo editável do projeto. Nova rota exige novo DRC e novos testes. [KiCad CLI](https://docs.kicad.org/10.0/en/cli/cli.html) · [Freerouting 2.6.0](https://github.com/freerouting/freerouting/releases/tag/v2.6.0)

### Modelos ngspice

Os decks usam resistência derivada do comprimento e largura reais, cobre aquecido com resistividade 0,020 Ω·mm²/m, e circuitos equivalentes em $\pi$ para indutância e capacitância. As vias e terminais contribuem com resistências e indutâncias aproximadas. O modelo de retorno usa trilhas, sem crédito para os planos de GND paralelos. Acoplamento entre trilhas, conectores, correntes de modo comum e efeito do plano para alta frequência exigem medição.

Os ensaios elétricos variam 11,4–12,6 V, −10 a 60 °C no estágio de potência, carga de 24–36 Ω e 20–300 mH, saída GPIO de 2,64–3,60 V e tolerâncias do RC. Indutância da bobina, carga de 550 mA da câmera, parâmetros de cabo, capacitâncias parasitas e modelo VDMOS são premissas. O LM2596 é representado por uma fonte regulada equivalente, sem chaveamento, e o MCP100-475 por limiar e atraso da folha de dados. O limite de 40 mA é um marco da simulação, sem correlação medida com a abertura mecânica. O ensaio RC do 74HC123 inclui corrente de fuga reversa de D2/D3 como variável de sensibilidade. A exatidão de prazo depende de diodo, temperatura, capacitor e limiar interno. [Infineon](https://www.infineon.com/part/IRLZ44N) · [Nexperia](https://assets.nexperia.com/documents/data-sheet/74HC_HCT123.pdf) · [Vishay](https://www.vishay.com/docs/88525/1n5817.pdf)

O ensaio misto lê as ligações pelo número de pino na netlist KiCad. Modelos funcionais XSPICE implementam as portas, transporte serial, latches e registradores. O 173 inclui chave analógica e resistores de 47 kΩ no estado de alta impedância. Os blocos MSI usam tabelas locais por encapsulamento. A recepção, o RC de CAP e o acionamento usam componentes analógicos equivalentes. Na saída do reset, o canal do 74HC123 pode disparar de acordo com TAG. O HC74 mantém HAS_FRAME em zero até a primeira captura e impede que esse pulso habilite a via facial. A prova de vida continua sendo uma entrada de laboratório.

Na revisão da placa, o MCP100-475 elevou o mínimo do limiar de reset para 4,50 V, em linha com o mínimo de alimentação especificado para o SN74HCT14. A revisão mantém a pinagem D do TO‑92. A margem durante transientes depende da diferença instantânea entre os pontos de alimentação e do tempo de resposta do supervisor. [Microchip, tabela elétrica](https://ww1.microchip.com/downloads/en/devicedoc/11187f.pdf#page=2) · [TI, SN74HCT14](https://www.ti.com/lit/ds/symlink/sn74hct14.pdf)

## Validação física futura

Com autorização de bancada, verifique continuidade, polaridade, corrente de repouso e tensão no conector J1. Use fonte isolada com limitação de corrente. Meça LOAD/CAP, janela, duração do watchdog e transientes do conversor com a câmera em funcionamento. Com a trava instalada em suporte de ensaio, registre corrente, temperatura, VDS e tensão da fonte de Q1 com sonda diferencial. Meça o tempo mecânico de liberação nas interrupções lógica e física e com a via de potência simulada em falha por um gabarito controlado. Valide a posição da porta com o came montado e a interface independente de evacuação. A segurança biométrica, a instalação institucional e a conformidade dependem dessas avaliações próprias.
