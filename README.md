# Fechadura eletrônica com reconhecimento facial

Projeto do **Grupo 2** para o Laboratório de Eletrônica Digital de Engenharia de Controle e Automação do **IFSP Câmpus Catanduva**.

A câmera **Seeed XIAO ESP32S3 Sense** detecta rostos e publica uma amostra com presença, candidato, ID e similaridade. A lógica discreta da placa recebe a amostra e decide se libera o eletroímã, sinaliza alarme ou mantém a porta travada.

![Vista 3D do controlador de duas camadas no KiCad](entrega/pcb/perspectiva.png)

## Como funciona

O firmware envia 16 bits por J1 para dois 74HCT595. A borda de `LOAD` publica o quadro e gera `CAP` para o 74HC173 capturar o ID. O 74HC123 verifica a renovação da amostra pela alternância de `TAG`. A lógica também exige `WINDOW` ativa e uma captura após o reset. Quando o barramento do 74HC173 entra em alta impedância, resistores de 47 kΩ mantêm as entradas receptoras em zero.

A via facial exige uma amostra válida e recente, um único rosto candidato, ID entre **1 e 9**, score de **pelo menos 10**, porta fechada e prova de vida. A prova de vida é uma entrada física de bancada. No Logisim, a chave virtual `VIDA` representa essa entrada. A posição vem de um sensor Gray de três bits, e o painel mostra o ID ou o score saturado em decimal.

| Prioridade | Pedido | Comportamento |
| --- | --- | --- |
| 1 | Incêndio | Libera a porta. J3 também permite cortar fisicamente a alimentação da bobina. |
| 2 | Saída interna (REX) | Libera a porta mesmo com lockdown ativo ou falha da câmera. |
| 3 | Lockdown | Bloqueia a entrada facial. |
| 4 | Facial | Libera quando todas as condições da via facial são atendidas. |
| 5 | Repouso | Mantém a bobina energizada para travar, com alimentação e reset estáveis. |

O [diagrama de arquitetura](entrega/arquitetura.png) liga essas funções aos CIs. A [especificação](docs/especificacao.md) define o quadro serial, as temporizações e as regras de decisão.

## Demonstração rápida no Logisim

1. Clone o repositório ou use **Code → Download ZIP** no GitHub. Abra [fechadura.circ](logisim/fechadura.circ) no [Logisim Evolution 5.0.0](https://github.com/logisim-evolution/logisim-evolution/releases/tag/v5.0.0) e selecione o circuito `Painel_de_bancada`.
2. Com a ferramenta **Interagir**, coloque `WINDOW`, `LOAD`, `CAP`, `TICK`, `BUS_OFF`, `VIDA` e `LUX2` em 0. Deixe `INCENDIO_N`, `REX_N` e `LOCKDOWN_N` em 1 e `GRAY=000`. Leve `RESET` a 1 e volte a 0.
3. Coloque `INJETAR=1` e `QUADRO=0x0EF9` (3833 em decimal). O quadro contém TAG 1, presença e candidato ativos, score 15 e ID 9. Suba `LOAD`, depois `CAP`. Retorne ambos a 0, suba `WINDOW` e dê três pulsos completos de `TICK` (0 → 1 → 0).
4. Com `VIDA=0`, observe `ALARME=1` e `DESTRAVA=0`. Mude para `VIDA=1` e observe `DESTRAVA=1` e `BOBINA=0`. Com `DISP_SEL=0`, o visor mostra **9**. Selecione `DISP_SEL=1` e `LUX2=3` para mostrar **15**, o resultado da soma saturada.
5. Ative `LOCKDOWN_N=0` e observe código **010** e `DESTRAVA=0`. Mantendo o lockdown, ative `REX_N=0` e observe código **001** e `DESTRAVA=1`. Em seguida, ative `INCENDIO_N=0` e observe a prioridade máxima, código **000**.
6. Retorne as três entradas ativas em zero a 1. Com `GRAY=001`, a posição deixa de ser fechada e bloqueia a via facial. Volte a `GRAY=000` e baixe `WINDOW` para invalidar a amostra de imediato. Para ver o prazo de validade, mantenha `WINDOW=1` e o TAG fixo e avance até completar 100 pulsos após o recarregamento do temporizador. `FRESH` cai e o visor apaga.

![Painel Logisim com a amostra injetada, score saturado em 15 e sinal de liberação ativo](entrega/capturas/Painel_de_bancada.png)

## Arquivos do projeto

| Componente | Onde abrir |
| --- | --- |
| Firmware da câmera e protocolo de 16 bits | [Sketch Arduino](firmware/visao/visao.ino) e [protocolo em C++](firmware/visao/protocolo.hpp) |
| Lógica digital | [Projeto Logisim](logisim/fechadura.circ), [controlador VHDL](vhdl/controlador.vhd) e [blocos MSI](vhdl/msi.vhd) |
| Esquemático e placa | [Projeto KiCad](hardware/fechadura.kicad_pro), [esquemático editável](hardware/fechadura.kicad_sch), [PCB de duas camadas](hardware/fechadura.kicad_pcb) e [esquemático em PDF](entrega/esquematico.pdf) |
| Componentes, pinagem e fabricação | [BOM](entrega/bom.xlsx), [interconexões](entrega/interconexoes.csv), [guia da PCB](docs/pcb.md) e [Gerber, Excellon e IPC-D-356](entrega/pcb/fabricacao.zip) |
| Simulação elétrica | [Estágio de potência](hardware/potencia.cir), [netlists da PCB](entrega/pcb/spice), [modelos XSPICE](hardware/spice/modelos.lib) e [formas de onda](entrega/pcb/ondas.pdf) |
| Verificações e referências | [Testes](tests), [guia técnico](docs/guia.md), [VCD de integração](entrega/integracao.vcd) e [datasheets](docs/referencias.md) |

O arquivo `hardware/fechadura.kicad_pro` reúne as bibliotecas locais, o esquema hierárquico e a PCB. Use **Alt+3** no Editor de PCB para visualizar o modelo 3D. Abra [frente](entrega/pcb/frente.png) e [verso](entrega/pcb/verso.png) no navegador para consultar a placa sem instalar o KiCad.

## Reproduzir as verificações

Execute os comandos na raiz do projeto. O ambiente de referência usa Linux, GNU Make, Python 3, compilador C++17 e as versões abaixo.

| Ferramenta | Versão usada | Alvos |
| --- | --- | --- |
| [GHDL](https://github.com/ghdl/ghdl/releases/tag/v6.0.0) | 6.0.0 | `vhdl`, `mutacoes` |
| [Logisim Evolution](https://github.com/logisim-evolution/logisim-evolution/releases/tag/v5.0.0) e JDK | 5.0.0 e OpenJDK 25 | `logisim`, `mutacoes` |
| [KiCad](https://www.kicad.org/download/) com bibliotecas padrão | 10.0.8 | `kicad`, `pcb-validar`, `pcb-simular`, `pcb-cam` |
| [ngspice com XSPICE](https://ngspice.sourceforge.io/xspice.html) | 47 | `spice`, `pcb-simular` |
| [Arduino CLI](https://arduino.github.io/arduino-cli/) e [Arduino-ESP32](https://github.com/espressif/arduino-esp32/releases/tag/3.0.7) | CLI 1.4.1, core 3.0.7 | `firmware` |

```bash
git clone https://github.com/PedroAdgs/fechadura-facial-ifsp.git
cd fechadura-facial-ifsp

# Use o arquivo logisim-evolution-5.0.0-all.jar da página da versão.
export LOGISIM_JAR=/caminho/para/logisim-evolution-5.0.0-all.jar
make vhdl logisim protocolo
make kicad
make spice pcb-simular pcb-cam
```

Passe `GHDL=/caminho/ghdl`, `NGSPICE=/caminho/ngspice` ou `KICAD=/caminho/kicad-cli` ao `make` para instalações fora do `PATH`. Os logs, o VCD e os arquivos de simulação saem em `build/`. O alvo `pcb-simular` verifica a paridade entre esquema e placa, extrai os parasitas das trilhas e regenera os circuitos ngspice a partir da geometria. Qualquer alteração no roteamento exige repetir essa sequência.

Para rodar só a netlist integrada publicada, execute na raiz, com ngspice no `PATH`:

```bash
mkdir -p build/pcb/spice
ngspice -b -o build/pcb/spice/integrada.log entrega/pcb/spice/integrada.cir
```

### Compilar o firmware

Com o Arduino CLI instalado, use o core **3.0.7** em um ambiente isolado. Essa versão fornece as bibliotecas de visão usadas pelo sketch.

```bash
sdk="$(pwd)/build/arduino-3.0.7"
mkdir -p "$sdk/data" "$sdk/downloads" "$sdk/user"
cat > "$sdk/config.yml" <<YAML
board_manager:
  additional_urls:
    - https://espressif.github.io/arduino-esp32/package_esp32_index.json
directories:
  data: $sdk/data
  downloads: $sdk/downloads
  user: $sdk/user
YAML
arduino-cli --config-file "$sdk/config.yml" core update-index
arduino-cli --config-file "$sdk/config.yml" core install esp32:esp32@3.0.7
export ARDUINO_CONFIG="$sdk/config.yml"

make firmware
make verificar
```

`make firmware` compila para `esp32:esp32:XIAO_ESP32S3:PSRAM=opi`. `make verificar` executa as verificações digitais, a compilação, a simulação de potência e os testes de mutação. A revisão da geometria e o ensaio elétrico integrado ficam em `make pcb-simular`.

Para regenerar a planilha de materiais, use `make bom` com LibreOffice e um Python com `pcbnew` e `xlsxwriter`. Indique o interpretador com `BOM_PYTHON=/caminho/python`. As instruções para regenerar os desenhos, as vistas 3D e o pacote CAM estão no [guia da PCB](docs/pcb.md).

## Resultados da revisão

Os logs registram a execução em um clone limpo da revisão [`05eb636`](https://github.com/PedroAdgs/fechadura-facial-ifsp/commit/05eb6369dd6df42c540bfb259c69b155136fde33). Os caminhos locais foram substituídos por exemplos.

- [Verificação geral](entrega/testes/verificar.log) com VHDL, Logisim, KiCad, protocolo C++, firmware, potência e mutações.
- [Verificação da PCB](entrega/testes/pcb.log) com paridade KiCad, extração RLC, ngspice e geração CAM.

| Verificação | Resultado |
| --- | --- |
| VHDL com GHDL | 4.936 casos de bloco, 62 de integração e síntese do controlador |
| Logisim e protocolo C++ | 3.125 casos no circuito e 7.467 na interface simulada |
| KiCad e inspeção da netlist | 9.280 casos sobre a netlist, zero erros ou avisos no ERC e zero violações, conexões abertas ou divergências de paridade no DRC |
| Testes de mutação | 9 alterações deliberadas detectadas |
| ngspice | 21 cenários elétricos na PCB e 66 verificações em 20 estados da integração mista |

Os resultados cobrem compilação e simulações. Montagem, energização e operação física, desempenho biométrico e avaliação para uso institucional dependem de ensaios próprios. A prova de vida demonstrada é uma condição injetada no experimento.
