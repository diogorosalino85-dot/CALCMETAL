# Dimensionamento (ELU e ELS)

> Unit `dimensionamento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/dimensionamento/comum.py`, `fsm.py`, `nbr14762.py`, `nbr8800.py`, `verificar.py`, `calcmetal/dados/fsm_cache.json`; ver `code-analysis.md` (módulo `dimensionamento`), `domain.md` (RN-DIM-01 a 16, RN-ELS-01 a 04), `flowcharts/dimensionamento.md`, ADR-003, ADR-004, ADR-005, ADR-015, ADR-018, ADR-019.

## Visão Geral

Verifica cada barra do modelo a partir dos esforços da `Analise`. No ELU usa a NBR 14762:2010 para formados a frio (Método da Resistência Direta, com tensões críticas local e distorcional pelo Método das Faixas Finitas próprio) e a NBR 8800:2024 para laminados, soldados, tubos circulares e barras maciças. No ELS verifica flechas e deslocamentos pela NBR 8800:2024, Tabela B.1. Devolve, por barra, a pior taxa, a verificação que governa, a taxa de cada verificação e o resultado do ELS. 🟢

## Responsabilidades

- Escolher a norma pelo tipo da seção. 🟢 `comum.py:6-12`
- Calcular as cargas críticas globais (flexão, torção e flexo-torção) e o momento crítico de FLT. 🟢 `comum.py:15-48`
- Calcular o parâmetro de monossimetria j e o Me de cantoneira simples (NBR 14762, Anexo E). 🟢 `comum.py:54-116`
- Calcular Cb, a curva χ de compressão e o módulo plástico Z. 🟢 `comum.py:119-179`
- Verificar as ligações de barras compostas (a/ri) e tratar compostos espaçados sem `a` como barras isoladas. 🟢 `comum.py:183-202`
- Obter as tensões críticas local e distorcional pelo FSM, com cache em memória e em disco. 🟢 `fsm.py:24-213`
- Calcular as resistências pela NBR 14762 (compressão, tração com Ct, flexão, cortante) e as interações. 🟢 `nbr14762.py`
- Calcular as resistências pela NBR 8800 (fator Q, compressão, flexão FLT/FLM/FLA/FLL, cortante, tração) e a interação. 🟢 `nbr8800.py`
- Determinar comprimentos de flambagem, nós travados, Cb por combinação e carga desestabilizante. 🟢 `verificar.py:57-191,234-262`
- Varrer combinações ELU × pontos da barra, guardar a pior taxa e a taxa por verificação, verificar esbeltez. 🟢 `verificar.py:252-286`
- Verificar ELS com função informada ou automática, incluindo balanço e prumada H/400. 🟢 `verificar.py:287-344`
- Prévia de troca de perfil com os mesmos esforços. 🟢 `verificar.py:212-216,302-320`

## Regras de Negócio

### Norma e coeficientes
- RN-01: NBR 14762 se `tipo` ∈ {U, Ue, Cr, Z, Ze, L, TR, CA, IE, 2L, 2U, CU, 2LF}; NBR 8800 para todos os outros, incluindo TC e barras maciças mesmo que formados a frio. 🟢 `comum.py:6-12` (ADR-004)
- RN-02: NBR 14762: γ compressão 1,20; flexão 1,10; tração no escoamento 1,10; ruptura fora da ligação 1,35; ruptura na ligação 1,65; cortante 1,10. 🟢 `nbr14762.py:15-16`
- RN-03: NBR 8800: γa1 = 1,10 em todas as resistências; ruptura na tração com 1,35. 🟢 `nbr8800.py:15,213`

### Instabilidade global (comum às duas normas)
- RN-04: Ny = π²EIy/Ly², Nz = π²EIz/Lz², Nt = (π²ECw/Lt² + GJ)/r0². Seção duplamente simétrica (|y0| e |z0| < 10⁻⁶·r0) → Ne = mín(Ny, Nz, Nt). Senão Ne = menor raiz real positiva da cúbica r0²(Ny−N)(Nz−N)(Nt−N) − N²y0²(Nz−N) − N²z0²(Ny−N) = 0, adimensionalizada por 1/máx(Ny, Nz, Nt); sem raiz → mín(Ny, Nz, Nt). 🟢 `comum.py:15-34`
- RN-05: Me de FLT = Cb·r0·√(N·Nt), com N do outro eixo (flexão em y' usa Iz e Lz). Perfis Z e Ze: Me × 0,5. 🟢 `comum.py:37-48`
- RN-06: cantoneira simples (`L`, `L lam`): Me = N·[√(j² + r0²·Nt/N) − |j|], sentido desfavorável, Cm = 1; |j| < 10⁻³·r0 → fórmula clássica com Cb. j integrado na geometria (Simpson nas cadeias, Gauss 2×2 nos retângulos), guardado em `sec._j`. 🟢 `comum.py:54-116`
- RN-07: Cb = 12,5·Mmáx/(2,5·Mmáx + 3·MA + 4·MB + 3·MC) ≤ 3,0, com MA, MB, MC interpolados a ¼, ½, ¾ do trecho; Mmáx < 10⁻¹² → 1,0. 🟢 `comum.py:119-127`
- RN-08: χ = 0,658^(λ0²) se λ0 ≤ 1,5; senão 0,877/λ0². 🟢 `comum.py:130-131`
- RN-09: Z por discretização (malha 40×40 por retângulo; passo de 1 mm nas cadeias) com linha neutra plástica de áreas iguais, nos eixos principais; fórmulas fechadas para TC, RED e 2RED. 🟢 `comum.py:134-179`

### Barras compostas
- RN-10: composto (seção com `r_comp`) comprimido: λi = a/ri ≤ ½·λmáx da composta; taxa = λi/(0,5·λmáx); sem `a` → não verifica (razão `None`). Entra só quando N < 0. 🟢 `comum.py:183-196`, `nbr14762.py:221-223`
- RN-11: composto espaçado (`espacado`: 2LF, 2RED) sem `a` → compressão = 2 × a de um perfil isolado, com os mesmos comprimentos. Com `a`, nunca abaixo de 2 isoladas. 🟢 `comum.py:199-202`, `nbr14762.py:198-203`, `nbr8800.py:208-211`

### FSM (ADR-005)
- RN-12: faixa finita clássica com 8 GDL, apoio simples, 1 meia-onda, ν = 0,3, Gauss de 5 pontos na largura, integração analítica no comprimento. λcr = 1/μmáx de (Kg − μK)x = 0. 🟢 `fsm.py:20-97`
- RN-13: malha só da 1ª cadeia não sólida (compostos: um perfil do par); pontos dos arcos a menos de 0,5·hmin do último mantido são descartados (hmin = perímetro/60); até 6 subfaixas por segmento. 🟢 `fsm.py:103-137`
- RN-14: curva de assinatura em 40 comprimentos log-espaçados de 0,05 a 30 × a maior dimensão do modelo; casos de tensão `N`, `+My`, `-My`, `+Mz`, `-Mz`, com tensão 1 na fibra mais comprimida. 🟢 `fsm.py:145-186`
- RN-15: 1º mínimo da curva = local; 2º mínimo = distorcional; mínimo ausente → σ = ∞ (o modo não governa). Seção sem cadeia de parede fina → `None` (sem redução local/distorcional). 🟢 `fsm.py:140-186`
- RN-16: cache em memória pela chave `(nome, round(E))` e em disco (`fsm_cache.json`) pela chave `nome|E|A|Iy|v1`. A entrada do disco não traz a curva. 🟢 `fsm.py:159-190` (ver Q-01)

### NBR 14762 (MRD, Anexo C)
- RN-17: compressão: NcRe = χ·A·fy, λ0 = √(A·fy/Ne). Local: λl ≤ 0,776 → NcRe; senão NcRe·(1 − 0,15/λl^0,8)/λl^0,8, com λl = √(NcRe/Nl). Distorcional: λd ≤ 0,561 → A·fy; senão A·fy·(1 − 0,25/λd^1,2)/λd^1,2, com λd = √(A·fy/Nd). NcRd = mín/1,20; modo `escoamento` se o mínimo ≥ 0,9999·A·fy. 🟢 `nbr14762.py:19-42`
- RN-18: tração (9.6.2): mín(A·fy/1,10; An0/Ag·A·fu/1,35; Ct·An/Ag·A·fu/1,65). O 3º termo só entra com `Ct_An` informado ou calculado pela `ligacao`. `Ct_An` informado prevalece sobre `ligacao`. 🟢 `nbr14762.py:45-54,204-208`
- RN-19: Ct automático: `todos` → 1,0. Cantoneira (L, 2L, 2LF), parafusada ou soldada: 1 − 1,2·x/Lc ∈ [0,4; 0,9]. U/Ue/2U soldado: 1 − 0,36·x/Lc ∈ [0,5; 0,9]. U/Ue/2U parafusado: 1 − 1,2·x/Lc ∈ [0,4; 0,9]. Tipo ausente = parafusada. Outro perfil → erro "informe Ct_An". Lc ≤ 0 → erro. x automático = menor distância do centroide a uma face externa; seção sem parede fina → erro "informe x". 🟢 `nbr14762.py:57-104`
- RN-20: flexão: FLT só no eixo de maior inércia (tolerância 0,1 %), exceto cantoneira (Anexo E). χFLT: λ0 ≤ 0,6 → 1; λ0 < 1,336 → 1,11·(1 − 0,278·λ0²); senão 1/λ0²; limitado a 1. Local: MRD como na compressão, sobre MRe. Distorcional: λd ≤ 0,673 → W·fy; senão W·fy·(1 − 0,22/λd)/λd. Calcula os sentidos + e − e fica com o menor; MRd = mín/1,10. 🟢 `nbr14762.py:107-139`
- RN-21: U/Ue fletido no eixo fraco não verifica FLT hoje. **Correção 20 decidida:** aplicar o Anexo E nesse caso, após validar 2 ou 3 terças. 🟢 (estado atual) `nbr14762.py:111-115`; decisão em `domain.md` seção 6
- RN-22: cortante: h/t ≤ 1,08·√(E·kv/fy) → 0,6·fy·h·t; ≤ 1,4·√(E·kv/fy) → 0,65·t²·√(kv·fy·E); senão 0,905·E·kv·t³/h; vezes o número de almas, /1,10. h = parte plana (desconta t + ri por canto, ri = `FATOR_RI`·t); kv = 5,0 em almas enrijecidas, 1,2 em mesas e abas livres. Tipo sem regra em `_almas` → V∞ (não verifica). 🟢 `nbr14762.py:142-190`
- RN-23: interação N + M (9.9): |N|/NRd + |My|/MyRd + |Mz|/MzRd, com NRd de compressão ou tração conforme o sinal. M + V na alma (9.8.4): √((My/M0)² + (Vz/VzRd)²), M0 = MyRd sem FLT. 🟢 `nbr14762.py:216-233`

### NBR 8800
- RN-24: fator Q (Anexo F). Qs por elemento AL: grupo 3 (cantoneira), 4 (mesa laminada), 5 (mesa soldada, kc = 4/√(h/tw) ∈ [0,35; 0,76]), 6 (alma de T). Qa pela largura efetiva da alma (AA, ca = 0,34). TC: D/t ≤ 0,11·E/fy → 1; ≤ 0,45·E/fy → 0,038·E/(fy·D/t) + 2/3; acima → erro "fora do escopo". Outros tipos → Q = 1. 🟢 `nbr8800.py:19-80`
- RN-25: compressão: NcRd = χ·Q·A·fy/1,10, λ0 = √(Q·A·fy/Ne). 🟢 `nbr8800.py:83-90`
- RN-26: flexão: Mpl = mín(Z·fy; 1,5·W·fy); σr = 0,3·fy. I/H e U laminado no eixo forte: FLT (λ = Lb/ry, λp = 1,76·√(E/fy), λr com β1 = (fy − σr)·W/(E·J), Mcr = Cb·π²·E·Iz/Lb²·√(Cw/Iz·(1 + 0,039·J·Lb²/Cw)), trecho inelástico × Cb e ≤ Mpl), FLM (λp = 0,38·√(E/fy); λr laminado 0,83·√(E/(fy − σr)), soldado 0,95·√(E/((fy − σr)/kc))) e FLA (λp = 3,76·√(E/fy), λr = 5,70·√(E/fy)). Eixo fraco: só FLM. MRd = menor modo/1,10. 🟢 `nbr8800.py:101-145,170-171`
- RN-27: alma esbelta (h/tw > 5,70·√(E/fy)) → erro "Anexo H nao implementado"; a barra fica sem verificação. 🟢 `nbr8800.py:139-140`
- RN-28: TC: FLL por D/t (≤ 0,07·E/fy → Mpl; ≤ 0,31·E/fy → (0,021·E/(D/t) + fy)·W; senão 0,33·E/(D/t)·W). RET, RED, 2RED: plastificação; RET no eixo forte também FLT pela curva da NBR 14762 sobre Mpl. 🟢 `nbr8800.py:146-160`
- RN-29: L laminada e T: flexão simplificada, χFLT × W·fy com Me da NBR 14762 (Anexo E para L). O código marca "CONFERIR". 🟡 `nbr8800.py:5-7,161-169`
- RN-30: cortante: λp = 1,10·√(kv·E/fy), λr = 1,37·√(kv·E/fy); Vpl = 0,6·Aw·fy; acima de λr → 1,24·(λp/λ)²·Vpl. I/U lam: Vz com Aw = d·tw, kv = 5; Vy com Aw = 2·bf·tf, kv = 1,2. TC: 0,6·fy·A/2. RET: 0,6·fy·A/1,5. RED/2RED: 0,6·fy·A·3/4. L lam e T por elemento. Outros → V∞. Todos /1,10. 🟢 `nbr8800.py:174-202`
- RN-31: tração: mín(A·fy/1,10; Ct_An·A·fu/1,35), `Ct_An` padrão 1,0. Ignora `ligacao` e `An0_Ag`. 🟢 `nbr8800.py:213` [Revisor 2026-11-30: 🟡→🟢; a divergência normativa segue em Q-02] (comportamento diferente da NBR 14762 para o mesmo JSON; ver Q-02)
- RN-32: interação (5.5.1.2): r = |N|/NRd; r ≥ 0,2 → r + 8/9·(my + mz); senão r/2 + my + mz. 🟢 `nbr8800.py:219-235`

### Comprimentos, Cb e carga desestabilizante
- RN-33: Ly = `Ly` ou Ky·L (Ky padrão 1,0). Lz e Lt = valor explícito, ou K·L se K informado, senão a distância entre nós travados (quando houver) ou L. Lb = `Lb` ou Lz. Explícitos prevalecem sobre K. 🟢 `verificar.py:57-68`
- RN-34: distância entre travados: de cada ponta, segue pela barra mais alinhada com desvio ≤ 25° até nó travado, apoio ou ponta sem continuação. Modelo sem `travados` → não aplica. A distância só substitui Lz/Lt quando a barra não tem `Lz`, `Kz`, `Lt`, `Kt` ou `Lb`. 🟢 `verificar.py:71-117,65` (ADR-019)
- RN-35: Cb, em ordem: `Cb` informado → fixo; balanço, aplicação `superior` ou trecho travado maior que a barra (> 1,001·L) → 1,0; Lb < 0,999·L → Cb de cada trecho (travamentos supostos igualmente espaçados, menor dos dois trechos no ponto de travamento); senão `cb()` do diagrama de My da combinação. 🟢 `verificar.py:180-191,254-262`
- RN-36: balanço = barra com uma ponta de grau 1, sem apoio e sem mola. 🟢 `verificar.py:169-177`
- RN-37: aplicação da carga: `aplicacao` informada; padrão `superior` para função `terca`, `centro` nas demais. `superior` → Cb = 1,0 e Lb, Lt da FLT × 1,2 (`K_DESESTABILIZANTE`). O Cb por trecho usa o Lb original. **Correções 3 e 4 decididas:** trocar pelo ajuste de Cb de Helwig/AISC (Cb/1,4) e citar a fonte como critério fora da NBR. 🟢 (estado atual) `verificar.py:48,234-240` (ADR-015)

### ELU
- RN-38: para cada combinação ELU e cada um dos n = 21 pontos: todas as verificações da norma; guarda a pior taxa (verificação, combinação, x) e, por verificação, a taxa máxima com combinação, x, Cb e esforços concomitantes (N, Vy, Vz, T, My, Mz). 🟢 `verificar.py:252-274`
- RN-39: combinações com casos locais (VLOC) só valem nas barras receptoras; nas demais são retiradas do ELU e do ELS. 🟢 `verificar.py:219-224`
- RN-40: esbeltez λ = máx(Ly/ry, Lz/rz). Com compressão (N mín < −0,1 %·A·fy): KL/r ≤ 200 entra na pior taxa (reprova). Com tração (N máx > 0,1 %·A·fy): L/r ≤ 300 só informa. 🟢 `verificar.py:46,249,275-286` (ADR-018)
- RN-41: `ValueError` ou `ZeroDivisionError` no cálculo das resistências → `r['erro']` com a mensagem; a barra não é verificada (sem `razao`). 🟢 `verificar.py:242-246`

### ELS
- RN-42: limites L/… por função: viga, viga_cobertura, terca, travessa 250; viga_piso 350; viga_apoia_pilar 500; balanco 250 sobre 2L; pilar 300; pilar_andar 500; pilar_fechamento 250; diagonal 0 (não verifica). Função desconhecida → 250. `limite_flecha` da barra prevalece. 🟢 `verificar.py:41-45,297`
- RN-43: função automática quando a barra não tem `funcao`: My e Mz liberados nas 2 pontas (treliça) → `diagonal`; vertical (|dz|/L > 0,9) → `pilar_andar` se `multipavimento`, senão `pilar`; balanço → `balanco`; demais → `viga`. 🟢 `verificar.py:51-54,291-296`
- RN-44: `multipavimento` = vigas horizontais não rotuladas nas 2 pontas em 2 ou mais níveis acima da base (tolerância 0,01 m). 🟢 `verificar.py:120-134`
- RN-45: medida do ELS: pilares → deslocamento horizontal (x, y) relativo entre as pontas; balanço (fora de pilar e diagonal) → deslocamento da ponta em relação à outra ponta, limite sobre 2L; demais → flecha relativa à corda (`flecha_relativa`). Pior entre as combinações ELS. 🟢 `verificar.py:298-326`
- RN-46: `pilar_andar` em multipavimento: também o deslocamento horizontal do topo da prumada em relação à base ≤ H/400 (prumada = barras verticais com o mesmo (x, y), tolerância 0,01 m). Se governar, substitui o resultado e o de andar fica em `els['andar']`. 🟢 `verificar.py:137-157,327-344`
- RN-47: sem combinações ELS ou com limite 0 → `els = None`. 🟢 `verificar.py:304-305` (ver RN-ELS-04 / correção 6 para o relatório)
- RN-48: `limite_flecha = 0` na barra não desliga o ELS: o `or` cai no padrão da função. Para desligar é preciso `funcao = diagonal`. 🟢 `verificar.py:304` [Revisor 2026-11-30: 🟡→🟢] (ver Q-03)

### Prévia de troca de perfil
- RN-49: `verificar_barra(sec=outro)` usa os mesmos esforços (exato em barra birrotulada, aproximado quando a rigidez redistribui) e escala as flechas pela razão das inércias: ky = Iy0/Iy, kz = Iz0/Iz; pilares × máx(ky, kz); `els.aprox = True`. 🟢 `verificar.py:212-216,302-320`

### Avisos
- RN-50: modelo com compostos do FSM (2L, 2LF, 2U, CU, IE) → aviso único em `an.avisos`: o FSM calcula um perfil do par e ignora a interação entre os dois (até 6 nomes listados). 🟢 `verificar.py:47,201-207`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Escolher a norma pelo tipo de seção (RN-01) | Must | `Ue` → "NBR 14762"; `W` e `TC` → "NBR 8800" |
| RF-02 | Calcular Ne pela cúbica de flexo-torção | Must | Ue confere com a fórmula fechada da NBR (`test_flexotorcao_igual_formula_fechada_nbr`) |
| RF-03 | Obter tensões críticas local e distorcional pelo FSM, com cache | Must | 2ª chamada com o mesmo perfil não recalcula; Ue 200x75x25x2,65 confere com `ferramentas/verificar_fsm.py` |
| RF-04 | Resistências NBR 14762 (compressão MRD, tração com Ct, flexão, cortante) | Must | `test_14762_compressao_fim_a_fim`, `test_cortante_14762_ue`, `test_tracao_ruptura_na_ligacao_gama_165` |
| RF-05 | Resistências NBR 8800 (Q, compressão, FLT/FLM/FLA, cortante, tração) | Must | W 150x13 A572 confere (`test_compressao_w150x13_a572`); exercícios do livro (`test_exercicios_livro.py`) |
| RF-06 | Interações N + M e M + V | Must | Taxa N+M = soma linear (14762) ou 5.5.1.2 (8800) |
| RF-07 | Cb por diagrama, por trecho e casos fixos (RN-35) | Must | Momento uniforme → 1,0; balanço → 1,0 (`test_cb_igual_1_em_balanco`) |
| RF-08 | Comprimentos por nós travados (RN-34) | Must | Banzo com nó travado no meio → Lz = L/2 sem K informado |
| RF-09 | Carga desestabilizante em terças (RN-37) | Must | Terça sem `aplicacao` → Lb × 1,2 e Cb = 1,0 |
| RF-10 | Barras compostas: a/ri e espaçados sem `a` (RN-10, RN-11) | Must | `test_ligacoes_barra_composta`, `test_espacados_sem_a_trabalham_como_barras_isoladas` |
| RF-11 | FLT de cantoneira pelo Anexo E | Must | `test_flt_cantoneira_anexo_e` |
| RF-12 | Varredura ELU com taxa por verificação e esforços concomitantes | Must | `por_verif` tem combinação, x, Cb e N, Vy, Vz, T, My, Mz |
| RF-13 | Esbeltez 200 reprova, 300 informa | Must | Barra comprimida com KL/r = 220 tem `razao` ≥ 1,1 |
| RF-14 | ELS por função com limites da Tabela B.1 | Must | Viga de 5 m: limite 20 mm (L/250) |
| RF-15 | Função ELS automática e multipavimento | Should | Montante de treliça → `diagonal`, sem ELS |
| RF-16 | H/400 da prumada em edifícios de 2+ pavimentos | Should | `els['global']` presente em `pilar_andar` |
| RF-17 | Prévia de troca de perfil | Should | `els.aprox = True`; perfil com o dobro de Iz → metade da flecha |
| RF-18 | Barra com erro de resistência fica marcada e não derruba o lote | Must | Perfil I com alma esbelta → `r['erro']` com "Anexo H" e as demais barras verificadas |
| RF-19 | Aviso de compostos no FSM | Could | Modelo com 2L → um aviso em `an.avisos` |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | FSM em cache por processo e em disco; o disco evita recalcular entre sessões | `fsm.py:159-190` | 🟢 |
| Desempenho | MyRd calculado uma vez por valor de Cb (`flex_cache`) | `verificar.py:247,265-267` | 🟢 |
| Desempenho | Comprimentos travados, grau dos nós, multipavimento e prumadas calculados uma vez por `dimensionar` | `verificar.py:194-209` | 🟢 |
| Desempenho | `_ler_disco` relê o `fsm_cache.json` inteiro a cada perfil fora do cache em memória | `fsm.py:168,196-203` | 🟢 |
| Confiabilidade | Gravação do `fsm_cache.json` não atômica; erros de leitura e de gravação ignorados | `fsm.py:196-213` | 🟢 |
| Robustez | Erro de resistência isolado por barra (`try/except`) | `verificar.py:242-246` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado uma barra Ue 200x75x25x2,65 biapoiada, comprimida, sem travamentos
Quando verificar_barra é chamado
Então norma = "NBR 14762"
E R.comp.modo é um de "global", "local", "distorcional" ou "escoamento"
E NcRd = mín(NcRe, NcRl, NcRdist)/1,20

Dado uma terça (funcao "terca") sem "aplicacao" e sem "Cb"
Quando verificar_barra é chamado
Então comp.aplicacao = "superior", comp.Lb = 1,2 × Lb original e todos os Cb = 1,0

Dado uma viga com Cb informado igual a 1,3
Quando verificar_barra é chamado
Então todos os pontos usam Cb = 1,3, mesmo em balanço

Dado um perfil CS com h/tw acima de 5,70·√(E/fy)
Quando dimensionar é chamado
Então a barra tem erro "alma esbelta (h/tw=...) - Anexo H nao implementado" e não tem "razao"
E as demais barras são verificadas

Dado uma cantoneira L com "ligacao": {"tipo": "parafusada", "Lc": 0}
Quando verificar_barra é chamado
Então erro "ligacao: informe Lc (comprimento da ligacao, m) ..."

Dado um perfil W com "ligacao" informada e sem "Ct_An"
Quando verificar_barra é chamado
Então NtRd = mín(A·fy/1,10; A·fu/1,35) (a ligação é ignorada na NBR 8800)

Dado uma barra comprimida com KL/r = 250
Quando verificar_barra é chamado
Então por_verif tem "esbeltez KL/r <= 200 (compressao)" com taxa 1,25 e a pior taxa ≥ 1,25

Dado uma barra tracionada com L/r = 350
Quando verificar_barra é chamado
Então por_verif tem "esbeltez L/r <= 300 (tracao, recomendacao)" com 1,167
E essa taxa não entra na pior taxa

Dado um modelo com vigas em 2 níveis e um pilar vertical sem "funcao"
Quando verificar_barra é chamado com combinações ELS
Então funcao = "pilar_andar", limite = h/500
E els.global tem o limite H/400 da prumada

Dado um modelo sem combinações ELS
Quando dimensionar é chamado
Então els = None em todas as barras

Dado 2LF sem "a"
Quando verificar_barra é chamado
Então NcRd = 2 × NcRd de uma cantoneira e o modo termina em "2 perfis isolados (sem a)"
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Escolha da norma, resistências 14762/8800, interações (RF-01 a RF-06) | Must | Núcleo do produto, chamado por `calcular.py`, servidor, MCP, otimização e capacidade |
| Cb, comprimentos, travados, desestabilizante (RF-07 a RF-09) | Must | Afetam toda viga e terça |
| Compostos e cantoneira (RF-10, RF-11) | Must | Treliças são o uso principal do usuário |
| Varredura ELU, esbeltez, erro por barra (RF-12, RF-13, RF-18) | Must | Resultado final da verificação |
| ELS por função (RF-14) | Must | Verificação obrigatória da norma |
| Função automática, H/400, prévia (RF-15 a RF-17) | Should | Há alternativa: informar `funcao` / recalcular |
| Aviso de compostos (RF-19) | Could | Só informa |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/dimensionamento/comum.py` | `norma_da_secao`, `cargas_globais`, `momento_critico_flt`, `parametro_j`, `momento_critico_cantoneira`, `cb`, `chi_compressao`, `modulo_plastico`, `ligacoes_composta`, `barras_isoladas` | 🟢 |
| `calcmetal/dimensionamento/fsm.py` | `_rigidez_faixa`, `_transf`, `ModeloFSM`, `modelo_da_secao`, `_minimos`, `tensoes_referencia`, `criticos`, `_ler_disco`, `_gravar_disco` | 🟢 |
| `calcmetal/dimensionamento/nbr14762.py` | `_mrd_local`, `compressao`, `tracao`, `excentricidade_ligacao`, `ct_ligacao`, `flexao`, `_almas`, `cortante`, `resistencias`, `verificar_ponto` | 🟢 |
| `calcmetal/dimensionamento/nbr8800.py` | `_qs_al`, `_bef_aa`, `fator_q`, `compressao`, `_interp`, `flexao`, `cortante`, `resistencias`, `verificar_ponto` | 🟢 |
| `calcmetal/dimensionamento/verificar.py` | `comprimentos`, `comprimentos_travados`, `multipavimento`, `colunas_globais`, `grau_nos`, `em_balanco`, `cb_trechos`, `dimensionar`, `verificar_barra` | 🟢 |
| `calcmetal/dados/fsm_cache.json` | cache em disco do FSM | 🟢 |
