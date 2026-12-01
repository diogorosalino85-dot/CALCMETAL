# Vento (NBR 6123:2023), Tarefas de Implementação

> Unit `vento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Texto da NBR 6123:2023 (Tabelas 1, 2, 4, 6, 7, 8, Figura 1 e figuras das faixas de cpe médio) para conferência.
- [ ] Unit `modelo-e-arquivo` (`Modelo.carga_barra`, `de_dict`) disponível.
- [ ] Unit `cargas` (`paineis.geometria`, `paineis.distribuir` com Cpe função do ponto) disponível para o modo painéis.
- [ ] Unit `acoes` respeitando `grupo`; unit `analise` respeitando `local` e `barras_locais`.

## Tarefas

- [ ] T-01, Declarar as tabelas `TAB1`, `FR`, `S3_GRUPOS`, `TAB4`, `TAB5`, `TAB8`, `CPE_MEDIO_TAB7`, `CPE_MEDIO_UMA_AGUA` e `ErroVento`
  - Origem no legado: `calcmetal/vento.py:30-70,295-314`
  - Critério de pronto: valores idênticos ao legado; S3 da edição 2023; D = −0,3 na linha h/b > 3/2, a/b ≥ 2
  - Confiança: 🟢

- [ ] T-02, Implementar `s2`, `pressao_dinamica`, `classe_por_dimensao` e `s1_talude`
  - Origem no legado: `calcmetal/vento.py:73-91,152-170`
  - Critério de pronto: `test_s2_referencia_e_tabela`, `test_pressao_dinamica`, `test_s2_categoria_v_constante_ate_10m`; S1 de talude nunca < 1,0. Aplicar a decisão de Q-04 (mensagens para categoria/classe/grupo inválidos)
  - Confiança: 🟢 / 🟡 (Q-04)

- [ ] T-03, Implementar `_faixa_hb`, `cpe_paredes`, `cpe_telhado`, `cpe_uma_agua`, `cpe_medio_telhado`
  - Origem no legado: `calcmetal/vento.py:173-205,317-341`
  - Critério de pronto: `test_cpe_paredes_linha_conhecida_e_interpolacao`, `test_cpe_telhado_interpolacao`, `test_vento_uma_agua_tabela8`; h/b > 6 → `ErroVento`. Aplicar a decisão de Q-02
  - Confiança: 🟢 / 🟡 (Q-02)

- [ ] T-04, Implementar `aplicar_portico` e `_normal_interna`
  - Origem no legado: `calcmetal/vento.py:209-289`
  - Critério de pronto: `test_vento_direcoes_e_equilibrio` (cargas por barra, espelho V90D, equilíbrio das reações). Aplicar a decisão de Q-01 (z relativo à base)
  - Confiança: 🟢 / 🟡 (Q-01)

- [ ] T-05, Implementar `identificar_barras`
  - Origem no legado: `calcmetal/vento.py:94-149`
  - Critério de pronto: pórtico com pilares → paredes e telhado preenchidos; treliça sem pilares → aviso "Nenhum pilar identificado..."; montante de ponta de treliça não vira parede
  - Confiança: 🟢

- [ ] T-06, Implementar a geometria e a classificação do modo painéis (papéis, extensões, z0, h, z, eixo_a, águas, uma água)
  - Origem no legado: `calcmetal/vento.py:355-424`
  - Critério de pronto: caixa 20 × 10 × 5 → a 20, b 10, h 5, `uma_agua` falso; sem painel com papel → `ErroVento`
  - Confiança: 🟢

- [ ] T-07, Implementar as 4 direções com as regras de parede (barlavento, sotavento, lateral) e telhado (Tabela 7 ou 8)
  - Origem no legado: `calcmetal/vento.py:425-478`
  - Critério de pronto: `test_vento_pelos_paineis` (situações e totais por painel)
  - Confiança: 🟢

- [ ] T-08, Implementar `_aplicar_coefs` (Cpe número ou função → `paineis.distribuir` → cargas trapezoidais globais)
  - Origem no legado: `calcmetal/vento.py:537-561`
  - Critério de pronto: p · área = total em todas as linhas (`test_memoria_de_calculo_vento_paineis_total_confere`)
  - Confiança: 🟢

- [ ] T-09, Implementar os casos VLOC (`_envoltoria`, `_f_parede`, `_f_telhado`, `_dist_contorno`, q classe A, `local: true`, `barras_locais`)
  - Origem no legado: `calcmetal/vento.py:344-352,479-508,521-534`
  - Critério de pronto: `test_vento_cpe_medio_local`; `cpe_medio: false` não gera VLOC. Larguras conforme a decisão de Q-03
  - Confiança: 🟢 / 🔴 (Q-03)

- [ ] T-10, Montar `info` dos dois modos e integrar em `de_dict` (`m.acoes.update`, `m.info_vento`)
  - Origem no legado: `calcmetal/vento.py:273-276,509-518`, `calcmetal/arquivo.py:85-92`
  - Critério de pronto: campos da tabela `info` de `design.md`; casos de vento aparecem em `m.acoes` com grupo `vento`
  - Confiança: 🟢

- [ ] T-11, Implementar a memória em texto (`_entrada`, `_n`, `_mem_*`, `_cab`, `_memoria_portico`, `_memoria_paineis`, `memoria`, alias `relatorio`)
  - Origem no legado: `calcmetal/vento.py:564-924`
  - Critério de pronto: `test_memoria_de_calculo_vento_portico` (S2, Vk e q iguais aos do cálculo; Tabelas 6 e 7; "CARGAS APLICADAS NAS BARRAS"; `relatorio is memoria`)
  - Confiança: 🟢

- [ ] T-12, Implementar `memoria_dados` (inclui curva S2(z) de 40 pontos e bloco `local`)
  - Origem no legado: `calcmetal/vento.py:926-1021`
  - Critério de pronto: `test_memoria_dados_ilustrada_serializavel` (`json.dumps` sem erro; q, Vk, S2 iguais a `info`)
  - Confiança: 🟢

- [ ] T-13, Correção 18 (decidida, pendente): aviso de V0 na memória e no relatório
  - Origem no legado: `calcmetal/vento.py:749` (`_cab`), `web/vento.js:6-8` (`AV_UF`)
  - Critério de pronto: a linha de V0 diz "Figura 1 da NBR 6123:2023 (mesmo mapa da edição de 1988); conferir a posição da obra no mapa e se saiu Emenda com o mapa revisado"; o comentário de `AV_UF` cita a edição 2023
  - Confiança: 🟢 (decisão do usuário, domain.md seção 6 item 4)

- [ ] T-14, Integrar o assistente (pórtico e painéis) com a proteção de modelo sem pilares
  - Origem no legado: `servidor.py:174-263`
  - Critério de pronto: treliça sem pilares e sem h/z → `pendente`; S1 por topografia; resposta com `memoria` e `memoria_dados`
  - Confiança: 🟢 (spec principal em `servidor-http`)

## Tarefas de Teste

- [ ] TT-01, Pressão dinâmica e S2 (incluindo categoria V e limite zg) — `tests/test_acoes_vento.py:8-28`
- [ ] TT-02, Interpolação de Cpe nas Tabelas 6, 7 e 8 — `tests/test_acoes_vento.py:31-42`, `tests/test_paineis.py:133-138`
- [ ] TT-03, Pórtico: cargas, espelho e equilíbrio — `tests/test_acoes_vento.py:84-103`
- [ ] TT-04, Painéis: situações, totais e sentido — `tests/test_paineis.py:95-113`
- [ ] TT-05, VLOC: cpe médio, `local`, `barras_locais`, desligamento — `tests/test_paineis.py:116-130`
- [ ] TT-06, Memória em texto e em dados — `tests/test_acoes_vento.py:106-140`
- [ ] TT-07, Novo: h/b > 6 → `ErroVento` com a mensagem
- [ ] TT-08, Novo: `s1_talude` nas 4 faixas de θ e limite inferior 1,0
- [ ] TT-09, Novo: modelo sem pilares no assistente → `pendente`
- [ ] TT-10, Novo: combinação com VLOC não altera reações nem barras não receptoras (`analise.envoltoria`)

## Ordem Sugerida

1. T-01 a T-03: tabelas e funções puras, testáveis sem modelo.
2. T-04 e T-05: modo pórtico (depende só de `Modelo.carga_barra`).
3. T-06 a T-09: modo painéis e VLOC (depende de `paineis.distribuir` com Cpe função do ponto).
4. T-10: integração na leitura do arquivo.
5. T-11 a T-13: memória (depende do formato de `info`).
6. T-14: assistente no servidor.

## Lacunas Pendentes (🔴)

- Q-01 🟡: z do modo pórtico relativo à cota da base?
- Q-02 🟡: validar h/b < 2 na Tabela 8?
- Q-03 🔴: larguras das faixas VLOC conforme as figuras da edição 2023.
- Q-04 🟡: mensagens para entradas fora das tabelas e `cpi` repetido.

Detalhes em `questions.md`.
