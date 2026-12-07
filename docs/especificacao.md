# Especificação canônica

## Escopo e requisitos

O protótipo de bancada da disciplina de Laboratório de Eletrônica Digital, Engenharia de Controle e Automação, IFSP, usa lógica dedicada de 5 V e um módulo embarcado de visão. O modo normal conserva a entrada facial inibida na ausência de um detector de ataques de apresentação validado. A injeção de prova de vida e compensação tem finalidade acadêmica.

| Requisito | Regra verificável |
|---|---|
| R1 — Emergência | Incêndio destrava por nível. Tem prioridade máxima. O circuito inclui uma interrupção independente em série com a alimentação da bobina. |
| R2 — Saída | REX destrava por nível, mesmo sob lockdown e com falha da visão. |
| R3 — Lockdown | Bloqueia entrada externa. A ordem é incêndio, REX, lockdown, facial, repouso. |
| R4 — Facial | Exige candidato de um único rosto, ID 1–9, amostra ativa/recente, score ≥10, prova de vida e posição 0. |
| R5 — Alarme | Indica candidato com ID e score aprovados sem prova de vida, inclusive sob lockdown. Incêndio e REX suprimem a indicação. Posição independe do alarme. |
| R6 — Diagnóstico | Exibe ID ou score saturado, em decimal 0–15, com apagamento fora de uma amostra válida. Observam-se posição, fechado, presença, validade e a causa selecionada. |
| R7 — Potência | Eletroímã de regime contínuo energiza para travar. Perda da alimentação ou reset desenergiza a bobina. Verificar tempo de liberação e magnetismo residual em bancada. |
| R8 — Inicialização e falha | Enquanto reset ou janela inválida, ou após expiração, a amostra facial perde efeito. Incêndio e REX seguem independentes da visão. |

## Fronteira elétrica e temporal

O módulo-base é a XIAO ESP32S3 Sense com câmera e PSRAM. J1 leva 5 V, GND, DATA (D0/GPIO1), SCLK (D1/GPIO2), LOAD (D3/GPIO4) e WINDOW (D4/GPIO5). As quatro saídas de 3,3 V têm pull-down de 10 kΩ no lado da câmera, resistores série de 2,2 kΩ e entram em HCT com terra comum. O conector é interno ao protótipo.

Cada transação (MSB primeiro) atualiza um par de 74HCT595. O primeiro recebe o byte inferior. O segundo recebe o superior via saída serial do primeiro.

| Bits | Campo |
|---|---|
| 15–12 | Reservados, zero |
| 11 | TAG, alternado a cada publicação |
| 10 | CANDIDATE, exatamente um rosto e resultado finito da busca por cadastrados |
| 9 | PRESENT, pelo menos um rosto detectado |
| 8 | Reservado, zero |
| 7–4 | SCORE bruto, quantização por arredondamento de 15 vezes a similaridade limitada ao intervalo [0,1] |
| 3–0 | FACE_ID, 0 se sem candidato, 1–9 para cadastrados, gravados como rótulos no banco do modelo. Resultados fora da faixa são descartados no emissor e bloqueados pelo receptor. |

- Baixe WINDOW e aguarde pelo menos 20 µs. Desloque 16 bits com SCLK inicialmente baixo e margens de pelo menos 2 µs. LOAD tem borda de subida após o último bit e permanece alto por pelo menos 100 µs.
- Um filtro RC seguido de dois Schmitt deriva CAP da borda de LOAD para o 74HC173. A margem de LOAD permite estabilizar os 595, capturar ID e assentar a aritmética antes da subida de WINDOW. A validação da bancada deve medir CAP, setup, hold e atraso até WINDOW.
- A saída de TAG armazenada dispara os canais do 74HC123 em bordas opostas. FRESH dura nominalmente cerca de 1 s a partir da última transição. O modelo digital sincroniza TAG em dois flip-flops e conta 100 pulsos de 10 ms a partir da transição sincronizada. A tolerância analógica e o limite de tempo precisam de medição.
- O receptor combina FRESH, WINDOW e HAS_FRAME, armado exclusivamente pela primeira borda CAP após reset. O visor e a identidade perdem efeito durante a mudança. O firmware abre WINDOW somente após publicar o estado completo. Captura sem rosto, com vários rostos, falha de captura ou cadastro publica zero para candidato, ID e score. Uma visão congelada, desligada ou sem transições em TAG expira. Combinações de falhas que mantêm ou falsificam atividade exigem proteção adicional em implantação.
- O firmware mantém LUX e LIVENESS fora do conector. O jumper LAB alimenta as chaves locais LUX0, LUX1 e V. Sem o jumper, pull-downs aplicam 0. LUX3 e LUX2 são aterrados. A soma tem finalidade acadêmica. LIVENESS é uma variável injetada na bancada.
- O 173 captura na borda de CAP com E1/E2 em zero. MR é ativo alto e assíncrono. OE1 é controlado por BUS_OFF e OE2 por reset. Resistores de 47 kΩ levam a zero as quatro linhas quando estão em alta impedância. Ensaios de E1/E2 e ambos os OE ocorrem no bloco isolado.
- A entrada de habilitação de cadastro D5/GPIO6 é local ao módulo. O cadastro é solicitado entre frames por terminal USB local com habilitação física. O terminal não autoriza acesso.

## Circuito lógico

- Gray refletido de três bits, B2=G2, B1=G2 xor G1, B0=B1 xor G0. A ordem é 000,001,011,010,110,111,101,100. Os setores são fechado, 15°, 30°, 45°, 60°, 75°, 90° e acima de 90°. A associação é nominal. Três contatos secos para GND, com pull-ups e filtro, produzem o código em um came de três pistas. Um conector aberto resolve para um setor diferente de zero. O valor monitora posição mecânica.
- O 283 soma dois nibbles com carry inicial zero. OR de cada bit com carry final produz min(15,S+L). O 85 recebe a soma saturada e 1010. Cascata GT, EQ, LT igual a 0,1,0. Inverte-se LT para obter ≥.
- Para o ID, ID_OK = (D0+D1+D2+D3) · !(D3·(D2+D1)). F exige ID_OK, score aprovado, CANDIDATE e amostra ativa.
- O 148 tem EI ativo baixo, entradas e código ativos baixos e máxima prioridade em I7. I7/I6 recebem incêndio/REX, I5 recebe lockdown e I4 recebe NAND(F,V,FECHADO). I0–I3 ficam em nível alto. EGRESS = !CODE_N[1], pois somente I7 e I6 produzem bit 1 em zero. GS e EO ficam disponíveis para diagnóstico.
- O núcleo NAND implementa UNLOCK = EGRESS + F·V·FECHADO·LOCKDOWN_N e ALARM = F·!V·!EGRESS. O fechamento só condiciona a via facial.
- O 157 seleciona ID (S=0) ou soma saturada (S=1). O resultado D entra em um conversor binário-BCD. TENS=D3·(D2+D1) e UNITS=(D+6·TENS) mod 16. O 4511 decodifica unidades em cátodo comum e apaga com BL baixo. A dezena acende apenas segmentos b e c quando TENS e validade estão ativos.
- A eletrônica fornece UNLOCK, alarme e um dreno de potência. COIL = RESET_OK · !UNLOCK. Uma janela longa de emergência ou REX mantém a bobina desligada. Em repouso ela pode ficar ligada continuamente.
