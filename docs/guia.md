# Guia técnico da fechadura facial

## Finalidade

O protótipo demonstra como uma amostra biométrica pode alimentar um controlador construído com circuitos combinacionais, MSI e estado sequencial separado. A placa de visão mede presença e distância biométrica por similaridade. A placa lógica valida a faixa, compara, prioriza e comanda a saída. O projeto destina-se a reprodução em bancada e à continuidade de pesquisa.

![Cadeia de visão, sinais locais, blocos MSI e potência.](../entrega/arquitetura.png)

## Blocos de eletrônica digital

### Conversão de Gray e intertravamento

O bit mais significativo passa direto e dois XOR do 74HC86 recuperam os demais bits por paridade de prefixo. Uma porta NOR detecta o binário 000. A condição de porta fechada impede que a via facial libere uma porta aberta. Emergência e REX são avaliados em todos os setores.

| Setor nominal | Gray G2:G0 | Binário B2:B0 | Fechada |
|---:|:---:|:---:|:---:|
| 0° | 000 | 000 | 1 |
| 15° | 001 | 001 | 0 |
| 30° | 011 | 010 | 0 |
| 45° | 010 | 011 | 0 |
| 60° | 110 | 100 | 0 |
| 75° | 111 | 101 | 0 |
| 90° | 101 | 110 | 0 |
| Acima de 90° | 100 | 111 | 0 |

### Aritmética, comparação e exibição

O 74HC283 usa carry inicial zero e produz quatro bits de soma mais o carry final. Se C4 = 1, as quatro portas do 74HC32 forçam 1111. Assim, 14+1 produz 15 com C4=0 e 15+2 produz 15 com C4=1. O 74HC85 encadeado com igualdade de entrada em 1 compara o resultado com 1010. Nos vizinhos do limiar, 9 dá LT=1, 10 dá EQ=1, e 11 dá GT=1.

Para o ID, códigos 1–7 têm MSB zero e algum bit baixo setado. Códigos 8–9 têm MSB alto e bits 2 e 1 baixos. Isso justifica a expressão de faixa e a exclusão de zero. A aceitação de ID é combinacional e independente do cadastro feito na câmera.

O 74HC157 seleciona os caminhos simultaneamente nas quatro vias. Quando o nibble excede 9, gera-se a dezena e o segundo 283 adiciona 6 para produzir as unidades em BCD. O carry dessa segunda soma fica livre. O CD4511BE recebe unidades em modo transparente e usa o pino BL para apagamento. A tabela física da TI produz o 6 com segmento a apagado e o 9 com d apagado, padrão reproduzido pelos modelos. A dezena exibe 1 pelos segmentos b e c, ou fica apagada. Exemplos úteis para diagnóstico são 9 → (apagado,9), 10 → (1,0), 15 → (1,5).

### Registro, habilitação e prazo

Há três estados independentes. O primeiro é a palavra serial em trânsito, armazenada em dois 595. LOAD transfere a palavra em paralelo. O segundo é o ID mantido no 74HC173, atualizado na subida de CAP após o fechamento do latch. O terceiro inclui o watchdog e o flip-flop que rastreia se houve captura após o reset.

| MR | Na borda de CAP | E1/E2 | Conteúdo armazenado |
|:--:|:--:|:--:|---|
| 1 | qualquer | quaisquer | 0000 |
| 0 | subida | ambos 0 | D |
| 0 | subida | algum 1 | mantém |
| 0 | sem subida | quaisquer | mantém |

A condição de direção da saída é ortogonal ao armazenamento. Com OE1=OE2=0, Q dirige o estado. Com qualquer OE alto, Q se desliga e os resistores polarizam as redes receptoras. Uma porta entrada CMOS precisa de nível elétrico definido mesmo com o registrador em Z. Em Logisim, o teste do bloco isolado observa U (indeterminado em ausência de driver) como o efeito de saída desligada. O GHDL verifica Z explícito no barramento.

### Codificador de prioridade, Karnaugh e NAND

F significa candidato qualificado por ID, limiar, presença e validade. V é vida injetada, C é posição fechada, L indica lockdown ativo e E é a solicitação prioritária de saída (incêndio ou REX). Para reduzir a tabela a quatro variáveis, define-se X=F·V·C. A função de travamento no nível de sinal é $U=E+X\cdot\overline{L}$. O alarme é $A=F\cdot\overline{V}\cdot\overline{E}$.

Com a porta fechada a tabela mostra os 16 mintermos de F,V,L,E apresentados na proposta. Com a porta aberta, a coluna U passa a seguir E e a coluna A conserva seu valor.

| m | F | V | L | E | U | A |
|---:|:-:|:-:|:-:|:-:|:-:|:-:|
| 0 |0|0|0|0|0|0|
| 1 |0|0|0|1|1|0|
| 2 |0|0|1|0|0|0|
| 3 |0|0|1|1|1|0|
| 4 |0|1|0|0|0|0|
| 5 |0|1|0|1|1|0|
| 6 |0|1|1|0|0|0|
| 7 |0|1|1|1|1|0|
| 8 |1|0|0|0|0|1|
| 9 |1|0|0|1|1|0|
|10 |1|0|1|0|0|1|
|11 |1|0|1|1|1|0|
|12 |1|1|0|0|1|0|
|13 |1|1|0|1|1|0|
|14 |1|1|1|0|0|0|
|15 |1|1|1|1|1|0|

| Karnaugh U, C=1 | LE=00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| FV=00 | 0 | 1 | 1 | 0 |
| 01 | 0 | 1 | 1 | 0 |
| 11 | 1 | 1 | 1 | 0 |
| 10 | 0 | 1 | 1 | 0 |

| Karnaugh A | LE=00 | 01 | 11 | 10 |
|---|---:|---:|---:|---:|
| FV=00 | 0 | 0 | 0 | 0 |
| 01 | 0 | 0 | 0 | 0 |
| 11 | 0 | 0 | 0 | 0 |
| 10 | 1 | 0 | 0 | 1 |

Para U, o octeto das colunas 01 e 11 fornece E. O par m12,m13 fornece FV com L negado. Para A, a adjacência por borda entre m8 e m10 cancela L. A tabela de prioridade resume o maior pedido e vale para todas as sobreposições.

| Maior pedido | Entrada ativa | A2:A0 ativos baixos | GS / EO | Comando U |
|---|---|:---:|:---:|:---:|
| Incêndio | I7 | 000 | 0 / 1 | 1 |
| REX | I6 | 001 | 0 / 1 | 1 |
| Lockdown | I5 | 010 | 0 / 1 | 0 |
| Facial elegível | I4 | 011 | 0 / 1 | 1 |
| Nenhum | todas altas | 111 | 1 / 0 | 0 |
| EI desabilitado | qualquer | 111 | 1 / 1 | estado do CI, EI aterrado na placa |

Com I0–I3 altas, A1 é o complemento de E. Para realizar U com NAND, forme $N=\operatorname{NAND}(F,V,C)$, inverta N unindo entradas, e aplique $M=\operatorname{NAND}(\overline{N},\overline{L})$. A última porta é $U=\operatorname{NAND}(A1,M)$. Para A, inverta V com NAND, use $P=\operatorname{NAND}(F,\overline{V},A1)$ e inverta P. Na placa, a porta 4 de U18 inverte N com as entradas unidas. U16, U18 e U10 formam o núcleo com NAND. A terceira NOR de U17 inverte a dezena e permite aproveitar uma porta que estava ociosa.

## Seleção do módulo de visão

| Critério | HuskyLens K210 SEN0305 | ESP32-CAM original AI-Thinker | XIAO ESP32S3 Sense selecionada |
|---|---|---|---|
| Sensor e processamento | K210 e câmera integrada | ESP32 LX6 e OV2640, PSRAM varia com a placa | S3R8, 8 MB PSRAM, SKU com OV3660 atual ou OV2640 antigo |
| Cadastro, ID e presença | Cadastro na própria câmera, nativo. ID e geometria via bloco | Implementações legadas Espressif mostram viabilidade condicionada. O exemplo em versões atuais muda por alvo e não oferece uma solução direta para o original | Detector MSR01/MNP01, base local na flash e resultado de FaceRecognition112V1S8 |
| Score de reconhecimento | Ausente na API de blocos do protocolo K210 | Depende do modelo legado e da versão, com custo maior de manutenção e latência a caracterizar | Similaridade retornada pela biblioteca Espressif de identificação, quantizada em quatro bits |
| Prova de vida | Ausente na interface documentada | Ausente nos exemplos relevantes | Injeção elétrica de bancada, V=0 em modo normal |
| Ligação | I²C ou UART, precisa ponte adicional | GPIO compartilhadas com câmera, flash e SD. Barramento requer mapa da placa | Quatro sinais de 3,3 V. Câmera no conector próprio. HCT na placa lógica |
| Compra | R$ 577,92 na pesquisa RoboCore, com ponte adicional | Variante econômica, preço e módulo USB variam | Referência nacional de R$ 169,00, SKU com canal alternativo via distribuidor |

A HuskyLens 2 pode mostrar uma confiança na tela, segundo a DFRobot. O protocolo e a API públicos para reconhecimento descrevem ID, posição e landmarks, sem confirmação de score exportado e PAD. Trata-se de outra câmera, com preço significativamente maior.

A Espressif distribuiu exemplos de reconhecimento para o ESP-EYE original em releases legados do ESP-WHO. Arduino-ESP32 3.0.7 seleciona o reconhecimento no S3 no exemplo oficial e incorpora os cabeçalhos ESP-DL utilizados neste projeto. O CameraWebServer de Arduino 3.3.8 inspecionado no ambiente tem streaming e não contém a chamada facial usada aqui. ESP-WHO e ESP-DL recentes oferecem reconhecimento e similaridade no S3 com ESP-IDF e seriam a rota de migração para pesquisa. Fixou-se 3.0.7 para reprodução da compilação da implementação entregue.

Uma placa S3 N16R8 genérica foi encontrada por R$ 109,90 no Brasil. A pinagem externa e o modelo de sensor variam entre clones. A XIAO tem energia, pinagem e SKU publicados, cabe no mesmo contrato de quatro fios e evita uma ponte. A troca pode reduzir a BOM se uma placa nacional específica for qualificada. Uma câmera USB com computador já existente teria baixo custo marginal no laboratório, mas adicionaria o computador ao sistema e mudaria a validação embarcada.

### Firmware e identificação

A câmera produz quadros RGB565 de 240×240. A primeira rede detecta candidatos e a segunda refina as caixas e landmarks. Com um único rosto, o firmware extrai similaridade do modelo quantizado FaceRecognition112V1S8. O limiar interno da biblioteca é configurado no extremo inferior para obter o candidato da busca. O 74HC85 aplica o limiar acadêmico. A amostra carrega o rótulo numérico cadastrado 1–9, independentemente da numeração interna da biblioteca. Sem resultado finito ou com mais de um rosto, candidato, ID e score caem para zero. A validade de idade da captura é 750 ms no instante do envio, conforme timestamp do driver.

Para cadastrar, alimente a XIAO isoladamente via USB em bancada, com J1 desacoplado. Abra o terminal a 115200 e feche D5 a GND. Aguarde a mensagem de modo administrativo, posicione um único rosto e envie um caractere E. A gravação usa a partição de dados fr. X apaga o último modelo. Afaste o jumper para voltar a publicar resultados. Os modelos contêm vetores biométricos. Faça o primeiro cadastro em flash dedicada e apague a partição antes de transferir a placa a outra pessoa. O sketch opera localmente, sem ativar rede Wi-Fi, BLE ou servidor de streaming.

A similaridade do modelo mede proximidade entre vetores. Quantização, limiar 10 e adição de LUX de bancada servem para estudar a aritmética. Para atribuir efeito a LUX, é necessário testar a distribuição genuínos/impostores com iluminação controlada, estimar curvas ROC e repetir em dados separados. Fotos ou telas podem gerar detecção, ID e score. Piscar e movimento simples não substituem um ensaio PAD.

## Uso do Logisim e do VHDL

Abra logisim/fechadura.circ no Logisim Evolution 5.0.0. O painel exibe barramentos, duas posições do display, estado da bobina, motivo codificado e saídas de diagnóstico. Use a ferramenta de interação. Coloque RESET=1 e depois 0. Verifique INCENDIO_N, REX_N e LOCKDOWN_N em 1. Com INJETAR=1, WINDOW=0, GRAY=0 e VIDA=1, use QUADRO=0x0EF9. Mude LOAD de 0 a 1, pulse CAP e desça LOAD. Suba WINDOW e dê três bordas de subida de TICK. O ativo é 1 e o ID é 9. DISP_SEL=1 e LUX2=3 mostram 15. Ative LOCKDOWN_N em 0 e depois REX_N em 0. Verifique a causa 2 e 1 e o destravamento conduzido apenas no segundo caso. Para testar atualização, use outro valor de TAG. Para testar expiração, conte 100 bordas após a amostra se tornar recente.

O modo de injeção escreve no latch da interface virtual e usa o mesmo 173, watchdog e núcleo. Com INJETAR=0, simule diretamente os 16 pulsos SCLK e as linhas DATA, LOAD e CAP. Os modelos de prazo colocam CAP e TICK como sinais de ensaio ao invés de imitar uma forma RC analógica.

![Captura renderizada pelo motor do Logisim, em cenário de score saturado a 15.](../entrega/capturas/Painel_de_bancada.png)

![7400-equivalentes na decisão, com a saída do codificador à direita do bloco de prioridade.](../entrega/capturas/Nucleo_NAND.png)

![CI equivalente 74283, saturação por portas OR e comparador 7485.](../entrega/capturas/Soma_e_limiar.png)

O código HDL usa entidades separadas para o 283, 85, 148, 157, 173, dois 595, decisão, painel e prazo. O projeto está em VHDL-2008. O nível superior usa o CAP gerado no hardware RC ou fornecido pelo ambiente de simulação. A síntese GHDL preserva a semântica da porta tristate em VHDL. Um mapa para FPGA deve relocalizar tristate interno se a arquitetura do FPGA não o oferecer. O produto desta etapa é o esquemático discreto e a implementação de referência.

## Construção em bancada

### Alimentação e sinais

1. Use fonte externa isolada 12 V CC/2 A. Ligue J2 respeitando a polaridade, instale F1 retardado de 1,5 A e mantenha a trava desligada enquanto regula o módulo U21 a 5,00 V. Verifique VCC entre 4,9 e 5,1 V no protótipo. Aponte positivos e negativos dos eletrolíticos antes de ligar.
2. Posicione os desacoplamentos de 100 nF junto aos CIs U1…U24. Use trilhas curtas de retorno para a lógica e caminho dedicado até o ponto comum para a bobina. Use bornes e fio de corrente apropriada para J2/J3/J4. Evite matriz de contatos para o ramo de 12 V da carga.
3. Monte e teste reset, LOAD/CAP e os pares de 595. Para J1, reserve cabeamento curto com GND na mesma ligação. Use energia pela placa ou USB para cadastro isolado, conforme o guia. O conversor recebe orçamento de 0,7 A a 5 V para câmera, lógica, display e alarme de teste. O projeto prevê menos de 0,9 A em 12 V em operação nominal com margem de conversão, sujeito à confirmação de corrente e inrush.
4. Conecte J10 a três contatos secos do came e a GND. Em bancada, três chaves simples permitem repetir os oito códigos. Use o gabarito no apêndice, depois ajuste centro, fase e pressão dos contatos. Registre sinal e ângulo com erro quantificado. J11 usa contatos NA para GND. J3 usa contatos NC em série independentes, próprios para interrupção em CC na corrente especificada.
5. Verifique display, TP e ponto de referência. Observe COUT, limiar, CAP, FRESH, seleção, pinos de OE, código, sinal ALARM e dreno. Comece com carga resistiva de ensaio. Para testar a sequência facial, instale o jumper LAB apenas em montagem sem responsabilidade sobre uma porta. O piezo é ativo de 5 V, até 20 mA. Q2 é um BC337-40 dedicado ao alarme. Com 1,2 kΩ na base, a lógica fornece cerca de 2,3 mA no pior nível alto carregado adotado, com β forçado próximo de 10 para 20 mA.
6. Instale D1 com faixa no positivo da carga. O diodo pode ficar no conector próximo à bobina para reduzir área de comutação. Compare queda de tensão na fiação e subida de corrente com o orçamento. O contato NC externo interrompe a alimentação mesmo se Q1 estiver mantido em condução. A bobina então descarrega pelo diodo. O estado físico depende da instalação, do magnetismo residual e da mecânica.

O orçamento de 12 V usa até 0,5 A no eletroímã, 0,7 A no ramo de 5 V e rendimento estimado de 80%, resultando em 0,5 + 3,5/(12×0,8) = 0,865 A. O MOSFET de 55 V tem RDS(on) garantida com gate excitado em 4 V segundo sua ficha. A 0,5 A e 35 mΩ, a dissipação nominal seria aproximadamente 9 mW a frio. A resistência aumenta com temperatura. Verifique componentes genuínos, e o valor de gate em temperatura e sob falha. R1 limita a corrente inicial de carga do gate a cerca de 3,3 mA. R2 mantém a descarga na falta de driver. O diodo de 3 A, 40 V está dimensionado para a descarga do ramo e reduz sobretensão. Seu clamp de baixa tensão aumenta o tempo de extinção da corrente.

As entradas HCT têm margem com GPIO de 3,3 V (VIH de 2 V no HCT com VCC nominal). O dimensionamento considera a queda do GPIO e o pull-down de 10 kΩ, que demanda cerca de 0,33 mA. A série de 2,2 kΩ limita injeção e, com a capacitância de entrada pequena, cabe na margem de 2 µs do SCLK. Tensões de 5 V nunca retornam ao GPIO da XIAO. Resistores de 47 kΩ no ID impõem aproximadamente 0,11 mA em nível alto e o fan-out máximo do caminho de dados segue baixo. Cabos longos, ESD e ambiente predial demandam interface própria. Os segmentos têm correntes de ordem de 1 mA com 2,2 kΩ. A dezena demanda no máximo cerca de 2,5 mA total com 2,7 kΩ por segmento.

O MCP100-475 limpa a lógica durante subtensão e segura reset após a recuperação de VCC. A revisão PCB adotou a faixa de disparo de 4,50–4,75 V, compatível com o mínimo nominal de 4,50 V da família HCT. Os detalhes dos transientes, aquisição e montagem estão no guia da PCB. Um HC74 desarmado só habilita a via quando CAP sobe. O HC123 usa 470 kΩ e 4,7 µF de baixa fuga por canal, com CEXT aterrada conforme recomendação. A estimativa típica $0{,}45RC$ dá 0,99 s. D2 e D3 desviam a descarga dos capacitores ao barramento na queda da alimentação. O circuito RC de CAP tem constante aproximada de 12,2 µs e saída quadrada pelos Schmitt. A margem prevista deve ser medida no hardware.

### Plano de validação física

| Ensaio | Critério e evidência a coletar |
|---|---|
| Elétrica sem atuador | Ajuste dos 5 V. Mínimo/máximo durante rampas e conexão da câmera. Estabilidade de RESET_OK e liberação do gate. Osciloscópio em DATA/SCLK/LOAD/CAP/WINDOW/TAG. |
| Idade e intermitência | Desconexão, perda de clock, TAG preso, resets isolados e em sequência. Medir tempo máximo de expiração com tolerância do RC e testar uso térmico. Confirmar prioridade de REX e fogo. |
| Sensor angular | Medir todos os setores e histerese. Verificar contato aberto, preso, pista desalinhada e igualdade aparente 000 com falhas múltiplas. |
| Corrente e calor | Medir corrente e temperatura em regime contínuo, surto de alimentação, aquecimento do buck, diodo, MOSFET e fiação. Medir tensão máxima no dreno ao abrir e estabilização do retorno. |
| Liberação | Medir tempo elétrico e mecânico com carga mecânica representativa, sem responsabilidade por evacuação. Ensaiar remoção dos 12 V, queda dos 5 V com 12 V presentes e corte do contato NC com MOSFET mantido ligado. |
| Visão | Medir taxa de aquisição, latência, efeito de múltiplos rostos e exposição, funcionamento de cada variante de sensor, comportamento de reinicialização e persistência do cadastro. Fazer avaliação controlada de falsos aceites e rejeições. |

## Limites e continuidade de pesquisa

A alimentação normal mantém o eletroímã travado. Falta de 12 V o libera após decaimento elétrico e magnético. Um sistema fail-secure reteria o bloqueio na falta de energia e exigiria solução mecânica independente para egressos. Para qualquer uso predial, a saída deve ser possível sem rosto e sem depender de firmware, GPIO ou de um único MOSFET. Curto no MOSFET, contato soldado, ligação indevida ou falha de fixação precisam de análise com a equipe institucional. Critérios de incêndio, acessibilidade, evacuação e instalação são responsabilidade de projeto específico da rota e de validação pelas instâncias competentes.

O tag e o watchdog dão prazo de frescor. Um emissor com acesso ao cabeamento pode fabricar TAG e conteúdo, e um cabo com falhas parciais pode produzir palavra alterada. O canal não autentica a origem. O valor de bancada também pode elevar o score. Desabilitar o jumper mantém a autorização facial inativa. Uma aplicação futura exige canal autenticado ou proteção física apropriada, auditoria de falhas, antirreplay e um detector PAD com avaliação independente. O alarme local indica falha na condição V do experimento, sem evidência de ataque real.

Biometria vinculada a pessoa natural é dado pessoal sensível segundo a LGPD. Antes de coletar amostras institucionais, defina controlador e acessos, finalidade, hipótese legal para dados sensíveis, necessidade, prazo de retenção, proteção dos vetores, direitos dos titulares, transparência e alternativa de acesso. Cadastro, remoção, reposição, perda da placa e descarte demandam procedimentos e responsáveis. A porta USB administrativa e o jumper devem ser internos ao laboratório, com controle físico. O fluxo acadêmico não inclui telemetria de alunos ou trânsito de dados biométricos pela rede.

Linhas de pesquisa incluem estimativa de FMR e FNMR com amostras separadas e avaliação de diferentes grupos, PAD com ataques de apresentação representativos, influência da iluminação com curvas de distribuição e migração para ESP-IDF contemporâneo. Avaliação de campo requer continuidade institucional, participação autorizada e análise de acessibilidade.
