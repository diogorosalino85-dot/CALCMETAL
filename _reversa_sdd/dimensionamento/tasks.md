# Dimensionamento (ELU e ELS), Tarefas de Implementação

> Unit `dimensionamento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `secoes` pronta (`Secao` com propriedades principais, `geometria`, `r_comp`, `secao_componente`, `espacado`, `FATOR_RI`).
- [ ] Unit `analise` pronta (`esforcos` em n pontos com deslocamentos locais, `deslocamento`, `flecha_relativa`, combinações locais).
- [ ] Unit `modelo-e-arquivo` pronta (`dim`/`flambagem`, `funcao`, `limite_flecha`, `travados`, liberações).
- [ ] `numpy` e `scipy`.
- [ ] Textos da NBR 14762:2010 (9.6 a 9.9, Anexos C e E) e da NBR 8800:2024 (5.2 a 5.5, Anexos D e F, Tabela B.1).

## Tarefas

- [ ] T-01, Implementar `norma_da_secao`, `cargas_globais` (cúbica adimensionalizada) e `chi_compressao`
  - Origem no legado: `calcmetal/dimensionamento/comum.py:6-34,130-131`
  - Critério de pronto: Ue confere com a fórmula fechada de Ne da NBR; seção duplamente simétrica devolve mín(Ny, Nz, Nt)
  - Confiança: 🟢

- [ ] T-02, Implementar `momento_critico_flt`, `parametro_j` e `momento_critico_cantoneira`
  - Origem no legado: `calcmetal/dimensionamento/comum.py:37-116`
  - Critério de pronto: Z com Me × 0,5; cantoneira de abas iguais com j ≠ 0 no eixo perpendicular à simetria; `test_flt_cantoneira_anexo_e` passa
  - Confiança: 🟢

- [ ] T-03, Implementar `cb`, `modulo_plastico`, `ligacoes_composta` e `barras_isoladas`
  - Origem no legado: `calcmetal/dimensionamento/comum.py:119-127,134-202`
  - Critério de pronto: `test_cb`, `test_modulo_plastico_retangulo_e_i` e `test_ligacoes_barra_composta` passam
  - Confiança: 🟢

- [ ] T-04, Implementar a faixa finita (`_rigidez_faixa`, `_transf`, `ModeloFSM`)
  - Origem no legado: `calcmetal/dimensionamento/fsm.py:20-100`
  - Critério de pronto: placa simplesmente apoiada comprimida dá k ≈ 4 no mínimo da curva
  - Confiança: 🟢

- [ ] T-05, Implementar `modelo_da_secao`, `tensoes_referencia`, `_minimos` e `criticos` (sem cache)
  - Origem no legado: `calcmetal/dimensionamento/fsm.py:103-190`
  - Critério de pronto: Ue 200x75x25x2,65 confere com `ferramentas/verificar_fsm.py` (local e distorcional nos 5 casos)
  - Confiança: 🟢

- [ ] T-06, Acrescentar o cache em memória e em disco do FSM
  - Origem no legado: `calcmetal/dimensionamento/fsm.py:159-213`
  - Critério de pronto: 2ª chamada não monta o modelo; arquivo com `inf` relido corretamente. Aplicar a decisão de Q-01 (chave e gravação atômica)
  - Confiança: 🟢 (comportamento atual) / 🔴 (decisão de Q-01)

- [ ] T-07, Implementar a compressão e a tração da NBR 14762 (`_mrd_local`, `compressao`, `tracao`)
  - Origem no legado: `calcmetal/dimensionamento/nbr14762.py:15-54`
  - Critério de pronto: `test_14762_compressao_fim_a_fim`, `test_tracao`, `test_tracao_ruptura_na_ligacao_gama_165`
  - Confiança: 🟢

- [ ] T-08, Implementar `excentricidade_ligacao` e `ct_ligacao`
  - Origem no legado: `calcmetal/dimensionamento/nbr14762.py:57-104`
  - Critério de pronto: limites [0,4; 0,9] e [0,5; 0,9]; `todos` → 1,0; erros de Lc e de tipo com as mensagens de RN-19
  - Confiança: 🟢

- [ ] T-09, Implementar a flexão e o cortante da NBR 14762 (`flexao`, `_almas`, `cortante`)
  - Origem no legado: `calcmetal/dimensionamento/nbr14762.py:107-190`
  - Critério de pronto: menor dos sentidos + e −; FLT só no eixo forte (exceto cantoneira); `test_cortante_14762_ue`
  - Confiança: 🟢

- [ ] T-10, Implementar `resistencias` e `verificar_ponto` da NBR 14762, incluindo o caso `espacado`
  - Origem no legado: `calcmetal/dimensionamento/nbr14762.py:193-233`
  - Critério de pronto: `test_compostos_resistem_mais_que_o_perfil_isolado`, `test_espacados_sem_a_trabalham_como_barras_isoladas`
  - Confiança: 🟢

- [ ] T-11, Implementar o fator Q da NBR 8800 (`_qs_al`, `_bef_aa`, `fator_q`) e a compressão
  - Origem no legado: `calcmetal/dimensionamento/nbr8800.py:19-90`
  - Critério de pronto: `test_compressao_w150x13_a572`; TC acima de 0,45·E/fy dá erro
  - Confiança: 🟢

- [ ] T-12, Implementar a flexão da NBR 8800 (FLT, FLM, FLA, FLL, plastificação, simplificado de L lam e T)
  - Origem no legado: `calcmetal/dimensionamento/nbr8800.py:93-171`
  - Critério de pronto: `test_flexao_8800_coerencia`; alma esbelta dá "Anexo H nao implementado"; exercícios de `test_exercicios_livro.py`. Resolver Q-04 antes de fechar o caso L lam / T
  - Confiança: 🟢 (I/H, TC, RET) / 🟡 (L lam, T)

- [ ] T-13, Implementar o cortante, `resistencias` e `verificar_ponto` da NBR 8800
  - Origem no legado: `calcmetal/dimensionamento/nbr8800.py:174-235`
  - Critério de pronto: interação com o limiar 0,2; 2RED sem `a` = 2 barras isoladas. Aplicar a decisão de Q-02 na tração
  - Confiança: 🟢 / 🔴 (Q-02)

- [ ] T-14, Implementar `comprimentos` e `comprimentos_travados`
  - Origem no legado: `calcmetal/dimensionamento/verificar.py:57-117`
  - Critério de pronto: travado só vale sem `Lz`/`Kz`/`Lt`/`Kt`/`Lb`; caminho para em nó travado, apoio ou desvio > 25°
  - Confiança: 🟢

- [ ] T-15, Implementar `multipavimento`, `colunas_globais`, `grau_nos`, `em_balanco` e `cb_trechos`
  - Origem no legado: `calcmetal/dimensionamento/verificar.py:120-191`
  - Critério de pronto: treliça plana não conta como nível; `test_cb_igual_1_em_balanco`; `cb_trechos` usa o menor Cb no ponto de travamento
  - Confiança: 🟢

- [ ] T-16, Implementar `verificar_barra`: combinações locais, aplicação da carga, resistências, varredura ELU, esbeltez
  - Origem no legado: `calcmetal/dimensionamento/verificar.py:212-286`
  - Critério de pronto: critérios de aceitação de `requirements.md` (terça desestabilizante, Cb fixo, esbeltez 200/300, erro por barra)
  - Confiança: 🟢

- [ ] T-17, Implementar o ELS de `verificar_barra` (função automática, balanço, pilares, H/400, prévia)
  - Origem no legado: `calcmetal/dimensionamento/verificar.py:287-344`
  - Critério de pronto: montante de treliça sem ELS; pilar de edifício com `els.global`; prévia com `aprox = True`. Aplicar a decisão de Q-03
  - Confiança: 🟢 / 🔴 (Q-03)

- [ ] T-18, Implementar `dimensionar` com pré-cálculo e aviso de compostos
  - Origem no legado: `calcmetal/dimensionamento/verificar.py:194-209`
  - Critério de pronto: aviso aparece uma vez; resultado idêntico ao de chamar `verificar_barra` barra a barra
  - Confiança: 🟢

- [ ] T-19, Correções decididas que tocam a unit (só depois de reproduzir o legado)
  - Correção 20: Anexo E em U/Ue no eixo fraco (`nbr14762.py:111-118`, `comum.py`). Validar 2 ou 3 terças fora do programa; registrar no histórico do motor
  - Correções 3 e 4: Cb/1,4 (Helwig/AISC) no lugar do fator 1,2 (`verificar.py:48,234-262`, `capacidade.py:124-125`); citar a fonte na memória
  - Remover a linha duplicada `verificar.py:258`
  - Critério de pronto: `test_regressao.py` atualizado com os novos valores e a mudança anotada
  - Confiança: 🟢 (decisões registradas em `domain.md` seção 6 e na memória `handoff-reversa-2026-11-29`)

## Tarefas de Teste

- [ ] TT-01, Rodar `tests/test_dimensionamento.py` (15 testes) contra a reimplementação.
- [ ] TT-02, Rodar `tests/test_regressao.py` (valores congelados do FSM, `cb_trechos` e `dimensionar`).
- [ ] TT-03, Rodar `tests/test_exercicios_livro.py` (NBR 8800 contra exercícios resolvidos).
- [ ] TT-04, Caso de erro: alma esbelta, Lc = 0, perfil sem Ct automático, TC fora do escopo; cada um com a mensagem de RN-19, RN-24 ou RN-27.
- [ ] TT-05, Barra comprimida com KL/r > 200 reprova; tracionada com L/r > 300 não reprova.
- [ ] TT-06, Modelo de 2 pavimentos: função automática `pilar_andar` e verificação H/400.
- [ ] TT-07, Prévia de troca: flecha escalada pela razão das inércias.
- [ ] TT-08, VLOC: barra não receptora ignora as combinações locais.

## Tarefas de Migração de Dados

- [ ] TM-01, `calcmetal/dados/fsm_cache.json` pode ser descartado: é regenerado sob demanda. Se for mantido, conservar o formato de RN-16 (números como texto, chave `nome|E|A|Iy|v1`). Mudar a chave exige trocar o sufixo `v1`.

## Ordem Sugerida

1. T-01 a T-03 (funções comuns): base das duas normas.
2. T-04 a T-06 (FSM): a NBR 14762 depende dele.
3. T-07 a T-10 (NBR 14762) e T-11 a T-13 (NBR 8800): podem correr em paralelo.
4. T-14 e T-15 (geometria do modelo): independentes das normas.
5. T-16 a T-18 (`verificar_barra` e `dimensionar`): dependem de tudo acima.
6. T-19 por último, com a regressão do legado já verde.

## Lacunas Pendentes (🔴)

- Q-01 Cache do FSM: chave em memória sem dimensões e gravação não atômica.
- Q-02 Tração da NBR 8800: usar `ligacao` e `An0_Ag` como na NBR 14762?
- Q-03 `limite_flecha = 0`: deve desligar o ELS?
- Q-04 L laminada e T na flexão: comprimento do eixo fraco e validação do método simplificado.
- Correção 20 e correções 3/4: validação externa antes de liberar.
