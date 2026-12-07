"""Gera a BOM de entrega a partir da netlist, da PCB e da base de custos."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import pcbnew
import xlsxwriter


CLIPES = "https://www.littelfuse.com/assetdocs/littelfuse-fuse-clip-111-datasheet?assetguid=b1ca8750-5406-48d2-b921-b86728e90adf"
FUNCOES = {
    "U1": "Recepção serial e latch da palavra.",
    "U3": "Registro de ID com saídas de três estados.",
    "U4": "Condicionamento de entradas e sinais de captura.",
    "U5": "Monoestável de prazo da amostra.",
    "U6": "Soma do score e ajuste BCD. Código CD74HC283E em PDIP.",
    "U7": "Portas OU para saturação e qualificação.",
    "U8": "Comparação da pontuação com o limiar 10.",
    "U10": "Portas NAND de qualificação e decisão.",
    "U11": "Portas E de qualificação e validade.",
    "U12": "Condições de presença, visor e candidato.",
    "U14": "Conversão Gray-binário.",
    "U15": "Prioridade de incêndio, REX, lockdown e via facial.",
    "U16": "Portas NAND de três entradas do núcleo.",
    "U17": "Portas NOR de posição, painel e comando da bobina.",
    "U19": "Seleciona ID ou pontuação para o painel.",
    "U20": "Supervisor de subtensão. Versão DI/TO, ordem RESET/VDD/VSS.",
    "U23": "Driver BCD para o display de unidades.",
    "U24": "Memória da primeira captura depois do reset.",
    "D1": "Schottky de roda livre da bobina.",
    "D2": "Schottky para descarga dos capacitores do temporizador.",
    "Q1": "MOSFET da bobina. Pinos G/D/S. Aba ligada ao dreno.",
    "Q2": "NPN do piezo. Pinos C/B/E.",
    "DS1": "Vermelho, 0,56 pol., cátodo comum. DS1 unidades, DS2 dezenas.",
    "F1": "Por kit, 1 fusível retardado de 1,5 A (5 × 20 mm) e 2 clipes. Confira a furação.",
    "C1": "Filtro de 12 V. Respeite a polaridade.",
    "C2": "Filtro de 5 V. Respeite a polaridade.",
    "C3": "RC de captura. C0G na base de materiais.",
    "C4": "Filme de baixa fuga, passo 15 mm, corpo até 18 × 11 mm.",
    "C6": "Filtro dos três contatos de posição.",
    "C20": "Desacoplamento local. Montagem na face inferior.",
    "J1": "J1 câmera, J6 diagnóstico e J9 pontos de teste.",
    "J2": "J2 fonte, J3 corte físico e J4 eletroímã.",
    "J5": "Chicote do piezo ativo.",
    "J7": "Chaves BUS_OFF e DISP_SEL.",
    "J8": "J8 chaves LAB, J10 came Gray e J11 comandos.",
    "J12": "Diagnóstico de posição e prioridade.",
    "U21": "Borne para o chicote IN+, IN−, OUT+, OUT−.",
}
PREMISSAS_CURTAS = {
    "U1 U2": "Reserva local. A PCB usa PDIP.",
    "D2 D3": "Reserva para Schottky 1 A",
    "DS1 DS2": "Reserva para dois displays",
    "J1–J12": "Barras macho e bornes CC",
    "EXT6": "Contatos NC em CC e chaves NA",
    "EXT7": "Placa universal, cabos, adaptadores e came",
}


def ordem(ref):
    prefixo, numero = re.fullmatch(r"([A-Z]+)(\d+)", ref).groups()
    return prefixo, int(numero)


def expandir(refs):
    resultado = []
    for trecho in refs.split():
        esquerda, separador, direita = trecho.partition("–")
        if separador:
            prefixo, inicio = ordem(esquerda)
            outro, fim = ordem(direita)
            if prefixo != outro or inicio > fim:
                raise ValueError(f"Faixa inválida: {trecho}")
            resultado.extend(f"{prefixo}{n}" for n in range(inicio, fim + 1))
        else:
            resultado.append(trecho)
    return resultado


def abreviar(refs):
    trechos = []
    for ref in refs:
        if trechos:
            prefixo, fim = ordem(trechos[-1][-1])
            atual, numero = ordem(ref)
            if atual == prefixo and numero == fim + 1:
                trechos[-1].append(ref)
                continue
        trechos.append([ref])
    return ", ".join("–".join((t[0], t[-1])) if len(t) > 2 else ", ".join(t) for t in trechos)


def descrever(ref, valor, fp, n_pinos):
    if ref == "U21" or fp.startswith("TerminalBlock_"):
        return "Borne de parafuso horizontal", f"{n_pinos} vias, passo 5,08 mm"
    if ref.startswith("J"):
        return "Barra macho vertical", f"1 × {n_pinos}, passo 2,54 mm"
    if "DIP-" in fp:
        return valor, f"PDIP-{n_pinos}, fileiras a 7,62 mm"
    if "SOIC-" in fp:
        return valor, f"SOIC-{n_pinos}, 3,9 × 9,9 mm, passo 1,27 mm"
    if "TO-92_" in fp:
        return valor, "TO-92, pernas conformadas a 2,54 mm"
    if "TO-220" in fp:
        return valor, "TO-220-3 vertical"
    if ref.startswith("DS"):
        return valor.split(" · ")[0], "Display THT, 10 pinos"
    if ref == "F1":
        return "Fusível e clipes, kit 5 × 20 mm", "Clipes horizontais THT, 4 furos"
    if ref.startswith("R"):
        if "1206" in fp:
            return valor, "SMD 1206"
        return valor, "Axial DIN0207, passo 7,62 mm"
    if ref in {"D1", "D2", "D3"}:
        return valor, "DO-201AD, passo 12,70 mm" if ref == "D1" else "DO-41, passo 7,62 mm"
    if ref.startswith("C"):
        medidas = {
            "CP_Radial_D6.3mm_P2.50mm": "Eletrolítico radial, Ø 6,3 mm, passo 2,50 mm",
            "CP_Radial_D8.0mm_P3.50mm": "Eletrolítico radial, Ø 8 mm, passo 3,50 mm",
            "C_Disc_D5.0mm_W2.5mm_P2.50mm": "Cerâmico THT, passo 2,50 mm",
            "C_Rect_L18.0mm_W11.0mm_P15.00mm_FKS3_FKP3": "Filme THT, passo 15 mm",
            "C_0805_2012Metric": "Cerâmico SMD 0805",
        }
        return valor, medidas[fp.split(":", 1)[1]]
    raise ValueError(f"Encapsulamento sem descrição: {ref} ({fp})")


def inventariar(netlist, pcb):
    componentes = ET.parse(netlist).findall("./components/comp")
    esquema = {c.get("ref"): c for c in componentes}
    board = pcbnew.LoadBoard(str(pcb))
    pegadas = list(board.GetFootprints())
    placa = {f.GetReference(): f for f in pegadas}
    if len(componentes) != len(esquema) or len(pegadas) != len(placa):
        raise ValueError("Referência duplicada no esquemático ou na PCB")
    faltantes = esquema.keys() - placa.keys()
    furos = placa.keys() - esquema.keys()
    if faltantes or any(
        not all(p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH for p in placa[r].Pads())
        for r in furos
    ):
        raise ValueError(f"Divergência de referências. Ausentes: {faltantes}. Extras: {furos}")

    grupos = defaultdict(list)
    familias = {p: i for i, p in enumerate(("U", "Q", "D", "F", "DS", "R", "C", "J"))}
    for ref in sorted(esquema, key=lambda r: (familias[ordem(r)[0]], ordem(r)[1])):
        comp, fp = esquema[ref], placa[ref]
        valor, pegada = fp.GetValue(), fp.GetFPID().GetUniStringLibId()
        if valor != comp.findtext("value") or pegada != comp.findtext("footprint"):
            raise ValueError(f"Valor ou pegada divergente em {ref}")
        item, pacote = descrever(ref, valor, pegada, len({p.GetNumber() for p in fp.Pads()}))
        face = "Inferior" if fp.IsFlipped() else "Superior"
        url = CLIPES if ref == "F1" else comp.findtext("datasheet", "")
        grupos[item, pacote, pegada, face, url].append(ref)
    return grupos, esquema, sorted(furos, key=ordem)


def precos(caminho, esquema):
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        linhas = list(csv.DictReader(arquivo))
    cobertos = Counter()
    for linha in linhas:
        refs = linha["refs"]
        linha["quantidade"] = int(linha["quantidade"])
        linha["unitario_brl"] = Decimal(linha["unitario_brl"])
        linha["subtotal"] = linha["unitario_brl"] * linha["quantidade"]
        if refs.startswith("EXT"):
            linha["grupo"] = "Lote de bancada" if refs == "EXT7" else "Periféricos"
        else:
            lista = expandir(refs)
            if len(lista) != linha["quantidade"]:
                raise ValueError(f"Quantidade histórica inconsistente em {refs}")
            cobertos.update(lista)
            linha["grupo"] = "Periféricos" if refs == "U21" else "Componentes na PCB"
    if cobertos != Counter(esquema.keys()):
        raise ValueError("A base de preços não cobre cada referência elétrica uma vez")
    return linhas


def planilha(saida, grupos, esquema, furos, custos):
    cores = {"marinho": "#16314A", "azul": "#254C6A", "cinza": "#EEF3F6", "verde": "#146A68", "texto": "#182F40"}
    with xlsxwriter.Workbook(saida, {"strings_to_urls": False, "strings_to_formulas": False}) as livro:
        livro.set_properties({
            "title": "Lista de materiais | Fechadura eletrônica com reconhecimento facial",
            "author": "Grupo 2 · IFSP Câmpus Catanduva",
            "subject": "PCB 1.0, periféricos e base de custos de bancada",
        })
        base = {"font_name": "Liberation Sans", "font_size": 11, "font_color": cores["texto"], "valign": "vcenter"}
        titulo = livro.add_format(base | {"font_size": 22, "bold": True, "bg_color": cores["marinho"], "font_color": "white", "indent": 1})
        subtitulo = livro.add_format(base | {"font_size": 11, "font_color": cores["azul"]})
        cabecalho = livro.add_format(base | {"bg_color": cores["azul"], "font_color": "white", "bold": True, "text_wrap": True})
        destaque = livro.add_format(base | {"bg_color": cores["verde"], "font_color": "white", "bold": True})
        nota = livro.add_format(base | {"bg_color": cores["cinza"], "text_wrap": True, "indent": 1})
        moeda = '[$R$-416] #,##0.00_0'
        celulas = []
        for fundo in ("#FFFFFF", cores["cinza"]):
            comum = base | {"bg_color": fundo, "text_wrap": True}
            celulas.append({
                "texto": livro.add_format(comum),
                "recuo": livro.add_format(comum | {"indent": 1}),
                "qtd": livro.add_format(comum | {"align": "center"}),
                "valor": livro.add_format(comum | {"num_format": moeda, "align": "right"}),
                "link": livro.add_format(comum | {"font_color": "#126767", "underline": True}),
            })
        valor_total = livro.add_format(base | {"bg_color": cores["verde"], "font_color": "white", "bold": True, "num_format": moeda, "align": "right"})

        def folha(nome, nome_impresso, descricao, larguras):
            aba = livro.add_worksheet(nome)
            ultima = len(larguras) - 1
            for col, tamanho in enumerate(larguras):
                aba.set_column_pixels(col, col, tamanho)
            aba.hide_gridlines(2)
            aba.set_landscape()
            aba.set_paper(9)
            aba.set_margins(0.43, 0.43, 0.54, 0.5)
            aba.fit_to_pages(1, 0)
            aba.set_header("&L&9IFSP · Câmpus Catanduva&R&9Grupo 2 · PCB 1.0", {"margin": 0.24})
            aba.set_footer(f"&L&9{nome}&R&9&P / &N", {"margin": 0.22})
            aba.merge_range(0, 0, 0, ultima, nome_impresso, titulo)
            aba.set_row(0, 38)
            aba.merge_range(1, 0, 1, ultima, descricao, subtitulo)
            aba.set_row(1, 25)
            return aba

        def tabela(aba, colunas, linhas, alturas=26):
            aba.write_row(3, 0, colunas, cabecalho)
            aba.set_row(3, 27)
            for i, linha in enumerate(linhas, start=4):
                estilo = celulas[(i - 4) % 2]
                aba.write_row(i, 0, linha, estilo["texto"])
                aba.set_row(i, alturas)
            aba.freeze_panes(4, 0)
            aba.autofilter(3, 0, len(linhas) + 3, len(colunas) - 1)
            aba.repeat_rows(3)
            aba.print_area(0, 0, len(linhas) + 3, len(colunas) - 1)

        resumo = folha("Resumo", "Lista de materiais", "Fechadura eletrônica com reconhecimento facial  |  Proposta 2", [287, 138, 215, 352])
        resumo.merge_range("A4:D4", "Laboratório de Eletrônica Digital  ·  Engenharia de Controle e Automação", subtitulo)
        resumo.set_row(3, 22)
        resumo.merge_range("A6:D6", "Escopo e leitura da lista", cabecalho)
        resumo.set_row(5, 25)
        resumo.merge_range("A7:D8",
            f"Uma unidade da PCB 1.0. As {len(esquema)} referências elétricas foram confrontadas com a placa e agrupadas por valor, pegada e face. "
            f"Os {len(furos)} furos de montagem ({abreviar(furos)}) aparecem na lista de fixação.",
            nota)
        resumo.set_row(6, 20)
        resumo.set_row(7, 24)
        resumo.merge_range("A10:D11",
            "O borne U21 é um item soldado e o LM2596 é um módulo externo ligado por chicote. "
            "Para F1, cada kit corresponde a um fusível retardado e dois clipes. "
            "A pegada tem quatro furos de Ø 1,05 mm. A Littelfuse recomenda Ø 1,17 mm para a série 111 THT. Confirme o encaixe com a variante adquirida.",
            nota)
        resumo.set_row(9, 20)
        resumo.set_row(10, 25)
        resumo.merge_range("A13:D13", "Estimativa histórica de bancada  |  02 dez. 2026", cabecalho)
        resumo.set_row(12, 25)
        for i, (grupo, descricao) in enumerate((
            ("Componentes na PCB", "Subconjunto de preços históricos. O borne U21 pede cotação própria."),
            ("Periféricos", "Inclui o conversor LM2596 externo, precificado na referência U21."),
            ("Lote de bancada", "EXT7 inclui placa universal, cabos, adaptadores SOIC e came."),
        ), start=13):
            formato = celulas[i % 2]
            resumo.write(i, 0, grupo, formato["texto"])
            calculo = sum(c["subtotal"] for c in custos if c["grupo"] == grupo)
            resumo.write_formula(i, 1, f'=SUMIF(Orçamento!$H$5:$H${len(custos)+4},A{i+1},Orçamento!$E$5:$E${len(custos)+4})', formato["valor"], float(calculo))
            resumo.merge_range(i, 2, i, 3, descricao, formato["texto"])
            resumo.set_row(i, 24)
        resumo.write("A17", "Total da referência de bancada", destaque)
        resumo.write_formula("B17", "=SUM(B14:B16)", valor_total, float(sum(c["subtotal"] for c in custos)))
        resumo.merge_range("C17:D17", "Valores em reais. Preços e estoques sujeitos a nova cotação.", destaque)
        resumo.set_row(16, 28)
        resumo.merge_range("A19:D20",
            "A fabricação da PCB, a fixação, a montagem e o frete pedem orçamento próprio. "
            "A aba Itens externos detalha o que precisa ser selecionado ou cotado para a montagem em PCB.",
            nota)
        resumo.set_row(18, 20)
        resumo.set_row(19, 22)
        resumo.merge_range("A22:D22", "Fontes do levantamento", cabecalho)
        resumo.set_row(21, 23)
        resumo.merge_range("A23:D24",
            "hardware/fechadura.kicad_sch e hardware/fechadura.kicad_pcb · especificação elétrica e pegadas\n"
            "hardware/custos.csv · estimativa de bancada | docs/pcb.md · montagem e chicotes",
            nota)
        resumo.set_row(22, 22)
        resumo.set_row(23, 22)
        resumo.print_area("A1:D24")

        montagem = folha("Montagem PCB", "Componentes na PCB", "Quantidades por placa  |  Os códigos de CI e as pegadas seguem o projeto KiCad.", [120, 50, 241, 196, 72, 314])
        lista = []
        for (item, pacote, pegada, face, url), refs in grupos.items():
            nota_item = FUNCOES.get(refs[0], "")
            if item == "100 nF" and face == "Superior":
                nota_item = FUNCOES["C6"]
            lista.append((abreviar(refs), len(refs), item, pacote, face, nota_item))
        tabela(montagem, ["Referências", "Qtd.", "Componente ou valor", "Encapsulamento e encaixe", "Face", "Função ou conferência"], lista)
        for i, ((item, _, pegada, _, url), refs) in enumerate(grupos.items(), start=4):
            f = celulas[(i - 4) % 2]
            montagem.write_number(i, 1, len(refs), f["qtd"])
            montagem.write_comment(i, 3, pegada, {"author": "Pegada KiCad"})
            if url.startswith("https://"):
                montagem.write_url(i, 2, url, f["link"], item)
        montagem.set_tab_color(cores["azul"])

        n_montagem = len(furos)
        extensa = [
            ("U21", "1 un.", "Conversor buck LM2596 ajustável", "Módulo externo ligado ao borne U21. Saída nominal de 5,00 V."),
            ("EXT1 · J1", "1 un.", "Seeed XIAO ESP32S3 Sense", "SKU 113991115, com câmera e PSRAM."),
            ("EXT2 · J4", "1 un.", "Eletroímã de sobrepor IPEC M150", "Versão 12 V de regime contínuo, energizada para travar."),
            ("EXT3 · J2", "1 un.", "Fonte isolada 12 V CC / 2 A", "Alimentação externa da placa, do conversor e do atuador."),
            ("EXT4 · J5", "1 un.", "Piezo ativo 5 V", "Carga de até 20 mA para o driver BC337-40."),
            ("EXT5 · J10", "3 un.", "Microchaves com alavanca", "Contatos secos para as três pistas do came Gray."),
            ("EXT6 · J3", "2 contatos", "Vias normalmente fechadas de corte", "Incêndio e emergência em série. Especifique contato para interrupção da carga em CC."),
            ("EXT6 · J11", "3 canais", "Comandos por contato seco NA", "Incêndio, saída interna (REX) e lockdown, ativos ao fechar para GND."),
            ("EXT6 · J7", "2 un.", "Chaves de diagnóstico", "BUS_OFF e DISP_SEL, ativas ao fechar para +5 V."),
            ("EXT6 · J8", "3 chaves + 1 jumper", "Seletores LAB com habilitação removível", "LUX0, LUX1 e LIVE. A injeção de vida depende da habilitação física LAB."),
            ("EXT7", "1 conjunto", "Came e suporte de posição", "Três pistas de contato, conforme desenho e montagem do projeto."),
            ("J1–J12 · U21", "1 conjunto", "Chicotes e terminais correspondentes", "Dimensionar comprimentos e selecionar conectores para os periféricos usados."),
            ("PCB 1.0", "1 un.", "Placa nua FR-4 de duas camadas", "176 × 116 mm, 1,60 mm e cobre de 35 µm. Cotar pelo pacote de fabricação."),
            (abreviar(furos), f"{n_montagem} + {n_montagem}", "Espaçadores e parafusos M3", f"{n_montagem} espaçadores e {n_montagem} parafusos, adequados ao suporte. Furos de Ø 3,2 mm."),
        ]
        externos = folha("Itens externos", "Periféricos e montagem mecânica", "Quantidades para uma montagem de bancada em PCB  |  Selecionar os chicotes para os conectores usados.", [145, 123, 303, 422])
        tabela(externos, ["Referência associada", "Qtd. ou unidade", "Material", "Especificação"], extensa, 30)

        orcamento = folha("Orçamento", "Base de preços de bancada", "Consulta de 02 dez. 2026  |  R$ por unidade, kit ou lote, conforme a linha.", [112, 207, 50, 86, 86, 159, 185, 112])
        linhas = [(c["refs"], c["item"], c["quantidade"], None, None, c["tipo"],
                   PREMISSAS_CURTAS.get(c["refs"], c["evidencia"]),
                   c["grupo"]) for c in custos]
        tabela(orcamento, ["Referências", "Item histórico", "Qtd.", "Unitário", "Subtotal", "Tipo de preço", "Origem ou premissa", "Grupo"], linhas, 32)
        for i, c in enumerate(custos, start=4):
            f = celulas[(i - 4) % 2]
            orcamento.write(i, 1, c["item"], f["recuo"])
            orcamento.write_number(i, 2, c["quantidade"], f["qtd"])
            orcamento.write_number(i, 3, float(c["unitario_brl"]), f["valor"])
            orcamento.write_formula(i, 4, f"=ROUND(C{i+1}*D{i+1},2)", f["valor"], float(c["subtotal"]))
            if c["evidencia"].startswith("https://"):
                orcamento.write_url(i, 6, c["evidencia"], f["link"], "Abrir referência")
            elif c["refs"] in PREMISSAS_CURTAS:
                orcamento.write_comment(i, 6, c["evidencia"], {"author": "Base histórica de custos"})
        fim = len(custos) + 4
        orcamento.merge_range(fim, 0, fim, 3, "Total histórico de bancada", destaque)
        orcamento.write_formula(fim, 4, f"=SUM(E5:E{fim})", valor_total, float(sum(c["subtotal"] for c in custos)))
        orcamento.merge_range(fim, 5, fim, 7, "Inclui o lote EXT7. Fabricação, montagem e frete à parte.", destaque)
        orcamento.set_row(fim, 30)
        orcamento.print_area(0, 0, fim, 7)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("pcb", type=Path)
    parser.add_argument("custos", type=Path)
    parser.add_argument("saida", type=Path)
    args = parser.parse_args()
    grupos, esquema, furos = inventariar(args.netlist, args.pcb)
    custos = precos(args.custos, esquema)
    planilha(args.saida, grupos, esquema, furos, custos)
    print(f"BOM: {len(esquema)} referências elétricas em {len(grupos)} grupos, {len(furos)} furos mecânicos")


if __name__ == "__main__":
    main()
