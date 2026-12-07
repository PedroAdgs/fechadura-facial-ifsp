SHELL := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c

GHDL ?= ghdl
NGSPICE ?= ngspice
ARDUINO ?= arduino-cli
ARDUINO_CONFIG ?=
LOGISIM_JAR ?=
KICAD ?= kicad-cli
CXX ?= g++
VHDL := vhdl/msi.vhd vhdl/controlador.vhd
SCH := hardware/fechadura.kicad_sch
CIRC := logisim/fechadura.circ
FQBN := esp32:esp32:XIAO_ESP32S3:PSRAM=opi
BUILD := build
ENTREGA := entrega

.PHONY: all fontes vhdl logisim kicad firmware protocolo spice mutacoes verificar diagramas
all: verificar

$(BUILD):
	mkdir -p $@

fontes:
	python3 hardware/gerar.py
	python3 logisim/gerar.py

vhdl: | $(BUILD)
	mkdir -p $(BUILD)/ghdl
	$(GHDL) --version > $(BUILD)/ghdl-versao.txt
	$(GHDL) -a --std=08 --workdir=$(BUILD)/ghdl $(VHDL) tests/tb_blocos.vhd tests/tb_integracao.vhd
	$(GHDL) -e --std=08 --workdir=$(BUILD)/ghdl tb_blocos
	$(GHDL) -e --std=08 --workdir=$(BUILD)/ghdl tb_integracao
	$(GHDL) -r --std=08 --workdir=$(BUILD)/ghdl tb_blocos --assert-level=error | tee $(BUILD)/blocos.log
	$(GHDL) -r --std=08 --workdir=$(BUILD)/ghdl tb_integracao --assert-level=error --vcd=$(BUILD)/integracao.vcd | tee $(BUILD)/integracao.log
	$(GHDL) --synth --std=08 --workdir=$(BUILD)/ghdl controlador > $(BUILD)/controlador-sintese.vhd

$(BUILD)/casos-logisim.tsv: tests/referencia.py | $(BUILD)
	python3 $< $@

logisim: $(BUILD)/casos-logisim.tsv
	test -f "$(LOGISIM_JAR)" || (echo 'Defina LOGISIM_JAR com o caminho do JAR do Logisim Evolution 5.0.0'; exit 1)
	java -jar "$(LOGISIM_JAR)" --version > $(BUILD)/logisim-versao.txt
	java -Djava.awt.headless=true -cp "$(LOGISIM_JAR)" tests/SimulaLogisim.java $(CIRC) $< $(BUILD)/capturas | tee $(BUILD)/logisim.log

kicad: | $(BUILD)
	$(KICAD) version > $(BUILD)/kicad-versao.txt
	$(KICAD) sch erc --exit-code-violations -o $(BUILD)/erc.rpt $(SCH)
	$(KICAD) sch export netlist --format kicadxml -o $(BUILD)/fechadura.net.xml $(SCH)
	python3 tests/pinos.py $(BUILD)/fechadura.net.xml $(BUILD)/interconexoes.csv | tee $(BUILD)/pinos.log
	$(KICAD) sch export pdf --no-background-color --exclude-pdf-property-popups --exclude-pdf-hierarchical-links --exclude-pdf-metadata -o $(BUILD)/esquematico.pdf $(SCH)

protocolo: | $(BUILD)
	$(CXX) -std=c++17 -Wall -Wextra -Werror tests/protocolo.cpp -o $(BUILD)/teste_protocolo
	$(BUILD)/teste_protocolo | tee $(BUILD)/protocolo.log

firmware: | $(BUILD)
	$(ARDUINO) $(if $(ARDUINO_CONFIG),--config-file "$(ARDUINO_CONFIG)") core list | tee $(BUILD)/arduino-versao.txt
	grep -Eq '^esp32:esp32[[:space:]]+3[.]0[.]7[[:space:]]' $(BUILD)/arduino-versao.txt
	$(ARDUINO) $(if $(ARDUINO_CONFIG),--config-file "$(ARDUINO_CONFIG)") compile --fqbn "$(FQBN)" --output-dir $(BUILD)/firmware firmware/visao 2>&1 | tee $(BUILD)/firmware.log

spice: | $(BUILD)
	$(NGSPICE) -b -o $(BUILD)/ngspice.log hardware/potencia.cir
	python3 tests/spice.py $(BUILD)/ngspice.log

mutacoes: $(BUILD)/casos-logisim.tsv
	GHDL="$(GHDL)" LOGISIM_JAR="$(abspath $(LOGISIM_JAR))" python3 tests/mutacoes.py | tee $(BUILD)/mutacoes.log

verificar: vhdl logisim kicad protocolo firmware spice mutacoes

$(BUILD)/arquitetura.pdf: docs/arquitetura.dot | $(BUILD)
	dot -Tpdf $< -o $@

diagramas: vhdl spice $(BUILD)/arquitetura.pdf
	python3 scripts/wave.py $(BUILD)/integracao.vcd $(BUILD)/onda.dat
	gnuplot docs/ondas.gp
	python3 scripts/encoder.py $(BUILD)/came.svg
	rsvg-convert -f pdf -o $(BUILD)/came.pdf $(BUILD)/came.svg

PCB := hardware/fechadura.kicad_pcb
PCB_BUILD := $(BUILD)/pcb
PCB_OUT := $(ENTREGA)/pcb
FREEROUTING ?= freerouting-cli
BOM_BUILD := $(BUILD)/bom
BOM_PYTHON ?= python3
BOM_LOCALE ?= pt_BR.UTF-8

.PHONY: pcb-validar pcb-simular pcb-cam pcb-render pcb-entrega pcb-posicionar pcb-rotear bom

bom: $(ENTREGA)/bom.xlsx $(ENTREGA)/bom.pdf

$(ENTREGA)/bom.xlsx: scripts/bom.py $(PCB_BUILD)/esquema.xml $(PCB) hardware/custos.csv
	mkdir -p $(ENTREGA)
	$(BOM_PYTHON) $< $(PCB_BUILD)/esquema.xml $(PCB) hardware/custos.csv $@

$(ENTREGA)/bom.pdf: $(ENTREGA)/bom.xlsx
	mkdir -p $(BOM_BUILD)
	LC_ALL=$(BOM_LOCALE) libreoffice "-env:UserInstallation=file://$(abspath $(BOM_BUILD)/perfil-lo)" --headless --convert-to pdf --outdir $(BOM_BUILD) $<
	cp $(BOM_BUILD)/bom.pdf $@

$(PCB_BUILD):
	mkdir -p $@

$(PCB_BUILD)/esquema.xml: $(wildcard hardware/*.kicad_sch) | $(PCB_BUILD)
	$(KICAD) sch export netlist --format kicadxml -o $@ $(SCH)

pcb-validar: $(PCB_BUILD)/esquema.xml
	$(KICAD) sch erc --exit-code-violations -o $(PCB_BUILD)/erc.rpt $(SCH)
	$(KICAD) pcb drc --schematic-parity --severity-all --exit-code-violations --format json -o $(PCB_BUILD)/drc.json $(PCB)
	python3 tests/pinos.py $< $(PCB_BUILD)/interconexoes.csv
	python3 tests/pcb_placa.py $(PCB) $< $(PCB_BUILD)

pcb-simular: pcb-validar
	python3 tests/pcb_spice.py $(PCB_BUILD)/parasitas.json $(PCB_BUILD)/spice --spice "$(NGSPICE)"
	python3 tests/pcb_integrada.py $(PCB_BUILD)/esquema.xml $(PCB_BUILD)/parasitas.json $(PCB_BUILD)/spice --spice "$(NGSPICE)"

pcb-cam: pcb-validar
	mkdir -p $(PCB_BUILD)/gerber
	$(KICAD) pcb export gerbers -o $(PCB_BUILD)/gerber/ -l F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts --subtract-soldermask --check-zones $(PCB)
	$(KICAD) pcb export drill -o $(PCB_BUILD)/gerber/ --excellon-units mm --excellon-separate-th $(PCB)
	$(KICAD) pcb export ipcd356 -o $(PCB_BUILD)/gerber/fechadura.d356 $(PCB)
	$(KICAD) pcb export pdf --mode-single -l Edge.Cuts,F.Fab,F.Silkscreen --sketch-pads-on-fab-layers --no-property-popups -o $(PCB_BUILD)/montagem-frente.pdf $(PCB)
	$(KICAD) pcb export pdf --mode-single -l Edge.Cuts,B.Fab,B.Silkscreen --sketch-pads-on-fab-layers --mirror --no-property-popups -o $(PCB_BUILD)/montagem-verso.pdf $(PCB)
	$(KICAD) pcb export pdf --mode-multipage -l F.Cu,B.Cu --cl Edge.Cuts --no-property-popups -o $(PCB_BUILD)/cobre.pdf $(PCB)
	python3 scripts/pcb_cam.py $(PCB_BUILD)

pcb-render: | $(PCB_BUILD)
	mkdir -p $(PCB_BUILD)/render
	$(KICAD) pcb render --side top --width 1600 --height 1150 --background opaque -o $(PCB_BUILD)/render/frente.png $(PCB) > $(PCB_BUILD)/render/top.log 2>&1
	$(KICAD) pcb render --side bottom --width 1600 --height 1150 --background opaque -o $(PCB_BUILD)/render/verso.png $(PCB) > $(PCB_BUILD)/render/bottom.log 2>&1
	$(KICAD) pcb render --side top --rotate '23,0,-17' --width 1600 --height 1150 --background opaque -o $(PCB_BUILD)/render/perspectiva.png $(PCB) > $(PCB_BUILD)/render/angulo.log 2>&1

pcb-entrega: pcb-simular pcb-cam pcb-render
	mkdir -p $(PCB_OUT)
	gnuplot docs/pcb-ondas.gp
	python3 scripts/pcb_resultados.py $(PCB_BUILD) > $(PCB_BUILD)/resultados.md
	cp $(PCB_BUILD)/render/{frente,verso,perspectiva}.png $(PCB_OUT)/
	pandoc -f markdown --resource-path=docs --pdf-engine=xelatex docs/pcb.md $(PCB_BUILD)/resultados.md -o $(PCB_BUILD)/guia-base.pdf
	pdfunite $(PCB_BUILD)/{guia-base,ondas,montagem-frente,montagem-verso,cobre}.pdf $(PCB_OUT)/guia-pcb.pdf
	cp $(PCB_BUILD)/{fabricacao.zip,placa.json,cam.json,caminhos.csv,pads.csv,drc.json,erc.rpt,montagem-frente.pdf,montagem-verso.pdf,cobre.pdf,ondas.pdf} $(PCB_OUT)/
	tar -czf $(PCB_OUT)/ngspice.tar.gz hardware/spice/modelos.lib $(PCB_BUILD)/spice $(PCB_BUILD)/parasitas.json

pcb-posicionar: $(PCB_BUILD)/esquema.xml
	python3 hardware/pcb.py place $< $(PCB_BUILD)/posicionamento.kicad_pcb $(PCB_BUILD)/posicionamento.dsn

pcb-rotear: pcb-posicionar
	"$(FREEROUTING)" -de $(PCB_BUILD)/posicionamento.dsn -do $(PCB_BUILD)/roteamento.ses --router.autorouter.max_passes=24 --router.max_threads=4 --router.optimizer.enabled=false
	python3 hardware/pcb.py merge $(PCB_BUILD)/posicionamento.kicad_pcb $(PCB_BUILD)/roteamento.ses $(PCB_BUILD)/candidata.kicad_pcb
