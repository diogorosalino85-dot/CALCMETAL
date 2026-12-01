# Cargas de Área e Cargas Móveis, Tarefas de Implementação

> Unit `cargas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `modelo-e-arquivo` (`Modelo.carga_barra` com `a`/`b`, `Modelo.carga_pontual`, `de_dict`) disponível.
- [ ] Unit `analise` aceitando cargas trapezoidais parciais (`a`, `b`) e cargas pontuais.
- [ ] NBR 8800:2024 Anexo B (ações de ponte rolante) para a correção 5.

## Tarefas

- [ ] T-01, Implementar `_plano`, `_casco`, `_dentro`, `_cruza` e `geometria` com as mensagens de RN-01 a RN-04
  - Origem no legado: `calcmetal/paineis.py:35-116`
  - Critério de pronto: `test_nos_fora_do_plano`; área do painel 4 × 3 = 12 m²; ordem dos nós irrelevante
  - Confiança: 🟢

- [ ] T-02, Implementar `receptoras` (candidatas, filtros por ids e camada, automático pela direção predominante)
  - Origem no legado: `calcmetal/paineis.py:119-162`
  - Critério de pronto: `test_faixas_de_influencia_e_total` (terças 1, 2, 3) e `test_receptoras_por_camada`. Aplicar a decisão de Q-01
  - Confiança: 🟢 / 🟡 (Q-01)

- [ ] T-03, Implementar `_largura2` e a malha de 21 pontos por receptora, com a conferência de área de 2 %
  - Origem no legado: `calcmetal/paineis.py:165-183,250-263`
  - Critério de pronto: faixas 0,5 / 1,5 / 1,0 m no painel de teste; aviso quando as receptoras não cobrem o painel
  - Confiança: 🟢

- [ ] T-04, Implementar vetor e fator (`Z`, `normal`, `dentro`, `projetada`) numa única função
  - Origem no legado: `calcmetal/paineis.py:270-283,311-322`
  - Critério de pronto: `test_area_projetada_e_normal`; usada por 1 e 2 direções (remove a duplicação)
  - Confiança: 🟢

- [ ] T-05, Implementar q(s), `_integra_faixa` (24 subdivisões) e o trapézio equivalente; montar saída, resumo e `info`
  - Origem no legado: `calcmetal/paineis.py:223-234,284-308`
  - Critério de pronto: Σ F = `total_distribuido`; com `funcao`, `total_esperado` = distribuído
  - Confiança: 🟢

- [ ] T-06, Implementar `duas_direcoes`, `_seg_dist`, `_grade_2d` e `_distribuir_2d` (8 trechos por barra)
  - Origem no legado: `calcmetal/paineis.py:186-220,325-368`
  - Critério de pronto: `test_laje_duas_direcoes` (8 / 4 kN; M viga curta ≈ F·L/6). Aplicar a decisão de Q-03
  - Confiança: 🟢 / 🟡 (Q-03)

- [ ] T-07, Implementar `paineis.aplicar` e integrar em `de_dict` depois das cargas móveis
  - Origem no legado: `calcmetal/paineis.py:371-383`, `calcmetal/arquivo.py:68-80`
  - Critério de pronto: `m.info_paineis`, `m.avisos_paineis` preenchidos; avisos aparecem na análise
  - Confiança: 🟢

- [ ] T-08, Implementar `moveis.caminho` (orientação e continuidade)
  - Origem no legado: `calcmetal/moveis.py:27-57`
  - Critério de pronto: caminho [1, 2] com barra 2 de 3 → 2 aceito e invertido; barra que não continua → `ValueError`
  - Confiança: 🟢

- [ ] T-09, Implementar `moveis.posicoes` (passo padrão, entrada e saída do trem, limite de 80)
  - Origem no legado: `calcmetal/moveis.py:60-70`
  - Critério de pronto: S = 8, dmax = 2, passo 0,5 → 21 posições de −2,0 a 8,0
  - Confiança: 🟢

- [ ] T-10, Implementar `moveis.aplicar` (simetria, sentidos, casos, ação com grupo, `info_moveis`)
  - Origem no legado: `calcmetal/moveis.py:73-112`, `calcmetal/arquivo.py:69-71,81-83`
  - Critério de pronto: `test_trem_tipo`. Aplicar a decisão de Q-04
  - Confiança: 🟢 / 🟡 (Q-04)

- [ ] T-11, Correção 5 (decidida, pendente): ponte rolante pelo bloco `ponte`
  - Origem no legado: `calcmetal/moveis.py:73-112` (ponto de extensão); decisão em `code-analysis.md` (módulo `cargas`, Observações) e `domain.md` RN-CAR-08
  - Critério de pronto:
    - bloco `ponte` na carga móvel: tipo de comando (cabine/controle remoto ou botoeira), carga içada, peso do trole, peso da ponte;
    - impacto vertical automático (25 % ou 10 %, conforme o comando) sobre as rodas;
    - variantes por posição no mesmo grupo: `PR@s` (vertical + impacto), `PR@s T+`/`T−` (+ transversal ±10 %, com o torçor Fh × altura do topo do trilho ao centro de cisalhamento), `PR@s L+`/`L−` (+ longitudinal ±10 %); T e L não somam entre si (conferir no Anexo B);
    - variantes T/L só nas posições críticas (ex.: 10 de maior momento ou cortante do caso vertical) para conter o número de casos;
    - categoria `viga_rolamento` sem bloco `ponte` → aviso.
  - Confiança: 🔴 (percentuais e combinação T/L a confirmar no Anexo B)

## Tarefas de Teste

- [ ] TT-01, Faixas de influência e total — `tests/test_paineis.py:26-36`
- [ ] TT-02, Área projetada e direção normal — `tests/test_paineis.py:39-49`
- [ ] TT-03, Nós fora do plano — `tests/test_paineis.py:52-56`
- [ ] TT-04, Receptoras por camada — `tests/test_paineis.py:59-68`
- [ ] TT-05, Laje em 2 direções — `tests/test_paineis.py:141-...`
- [ ] TT-06, Trem-tipo — `tests/test_cargas_moveis.py:37-55`
- [ ] TT-07, Novo: aviso de cobertura > 2 % (receptoras que não alcançam a borda oposta com vizinha faltando)
- [ ] TT-08, Novo: trem assimétrico gera casos `inv`; `dois_sentidos: false` suprime
- [ ] TT-09, Novo: mais de 80 posições → passo refeito e exatamente 80 casos por sentido
- [ ] TT-10, Novo: caminho descontínuo → `ValueError` com a barra e o nó
- [ ] TT-11, Novo (após T-11): variantes de ponte e aviso de `viga_rolamento` sem `ponte`

## Ordem Sugerida

1. T-01 a T-05: painéis em 1 direção (base também do vento).
2. T-06: 2 direções.
3. T-07: integração na leitura.
4. T-08 a T-10: cargas móveis (independentes dos painéis).
5. T-11: ponte rolante, depois das cargas móveis estáveis.

## Lacunas Pendentes (🔴)

- Q-01 🟡: aviso para receptora pedida por id fora do painel?
- Q-02 🟡: painel côncavo (casco convexo).
- Q-03 🟡: conferência de área em 2 direções.
- Q-04 🟡: colisão de nomes de caso das cargas móveis.
- T-11 🔴: detalhes do Anexo B para a correção 5.

Detalhes em `questions.md`.
