# Otimização de Perfis e Calculadora de Capacidade, Tarefas de Implementação

> Unit `otimizacao` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Units `analise` (2ª ordem) e `dimensionamento` (`verificar_barra` com `sec=`, `dimensionar`, `resistencias`, `verificar_ponto`, `_flex_y`) disponíveis.
- [ ] Unit `secoes` (`por_nome`, `peso`, `tipo`, catálogo e perfis do usuário).
- [ ] Comentário do AISC 360 (ajuste de Cb para carga na mesa superior, Helwig, Frank & Yura 1997) para a correção 3.

## Tarefas

- [ ] T-01, Implementar `analisar` e `razao_total`
  - Origem no legado: `calcmetal/otimizar.py:17-34`
  - Critério de pronto: mesmas combinações ELU/ELS e mesmas opções de 2ª ordem do relatório; erro → ∞
  - Confiança: 🟢

- [ ] T-02, Implementar `candidatos_da_familia` (inclui `CA` a partir de Ue/UENR) e o cache de seções
  - Origem no legado: `calcmetal/otimizar.py:37-68`
  - Critério de pronto: ordem por peso; atual sempre presente; U não entra para Ue. Aplicar a decisão de Q-02
  - Confiança: 🟢 / 🟡 (Q-02)

- [ ] T-03, Implementar `_prefiltro`
  - Origem no legado: `calcmetal/otimizar.py:71-86`
  - Critério de pronto: nunca descarta um candidato que `verificar_barra` aprovaria (condição necessária)
  - Confiança: 🟢

- [ ] T-04, Implementar o laço monotônico de `otimizar` (rodada 1 livre; seguintes só sobem; `sem_solucao`; 5 rodadas)
  - Origem no legado: `calcmetal/otimizar.py:89-155`
  - Critério de pronto: `test_otimizar_terca`. Aplicar a decisão de Q-01
  - Confiança: 🟢 / 🟡 (Q-01)

- [ ] T-05, Implementar a verificação final, a regra "nunca piora" e o resumo
  - Origem no legado: `calcmetal/otimizar.py:156-179`
  - Critério de pronto: modelo aprovado sem ganho de peso → originais restaurados e `mantido_original`
  - Confiança: 🟢

- [ ] T-06, Implementar `_viga`, `_segmentos` e `_comp_flamb`
  - Origem no legado: `calcmetal/capacidade.py:35-88`
  - Critério de pronto: biapoiada q = 1, L = 6 → M máx = 4,5, flecha = 5L⁴/384 (EI = 1); balanço P = 1 → M = L no engaste
  - Confiança: 🟢

- [ ] T-07, Implementar `capacidade`: β, comprimentos, resistências por trecho, Cb, esforços com B1, razão e bisseção
  - Origem no legado: `calcmetal/capacidade.py:91-201`
  - Critério de pronto: casos de RF-07, RF-09, RF-11; peso próprio sozinho reprovando → `elu = 0`. Remover o código morto de `capacidade.py:129-130`
  - Confiança: 🟢

- [ ] T-08, Implementar o ELS, o resultado e `governa`
  - Origem no legado: `calcmetal/capacidade.py:203-225`
  - Critério de pronto: RF-08; balanço com limite 2L/lim; `q+N` só com λ = 0 quando a flecha fixa passa do limite
  - Confiança: 🟢

- [ ] T-09, Correções 3 e 4 (decididas, pendentes): carga desestabilizante
  - Origem no legado: `calcmetal/capacidade.py:29-31,123-125,256`; regra equivalente no dimensionamento (RN-DIM-10, unit `dimensionamento`)
  - Critério de pronto:
    - trocar o fator sobre Lb (1,2; balanço 1,4) pelo ajuste de Cb do comentário do AISC 360: Cb × 1,4^(−2y/ho), isto é, Cb/1,4 com carga na mesa superior;
    - enquanto o fator existir, balanço com carga superior não pode usar 1,4 (AS 4100 pede 2,0);
    - a memória registra o critério como complementar, fora da NBR, citando a fonte (não mais "aprox. AS 4100"; o 1,2 vem provavelmente da BS 5950, Tabela 13).
  - Confiança: 🔴 (implementação nova; validar com casos manuais)

- [ ] T-10, Implementar `_memoria` (kN/kgf) e `curva`
  - Origem no legado: `calcmetal/capacidade.py:232-303`
  - Critério de pronto: seções da memória na ordem de RN-28; curva omite vãos com erro
  - Confiança: 🟢

- [ ] T-11, Integrar `api_otimizar` (cópia, kgf) e `api_capacidade` (comparação, limite de 200 pontos)
  - Origem no legado: `servidor.py:271-283,539-577`
  - Critério de pronto: RF-06, RF-13. Aplicar a decisão de Q-03
  - Confiança: 🟢 (spec principal em `servidor-http`)

## Tarefas de Teste

- [ ] TT-01, Otimização da terça — `tests/test_regressao.py:195-210`
- [ ] TT-02, Ferramenta MCP registrada — `tests/test_mcp.py:25`
- [ ] TT-03, Novo: "nunca piora" (modelo aprovado, lista só com perfis mais leves reprovados)
- [ ] TT-04, Novo: grupo impossível → `sem_solucao` e perfil mais pesado
- [ ] TT-05, Novo: `por_barra` e `barras` limitam a troca às barras escolhidas
- [ ] TT-06, Novo (Q-04): calculadora — ELU de viga biapoiada contra cálculo manual, ELS contra 5qL⁴/384EI, K por vínculo, `governa`
- [ ] TT-07, Novo (Q-04): calculadora — compressão com N ≥ Ne → instabilidade; β = 90° igual a `eixo='fraco'`
- [ ] TT-08, Novo (após T-09): carga na mesa superior com o ajuste de Cb, comparada com 2 ou 3 casos manuais

## Ordem Sugerida

1. T-06 a T-08 e T-10: calculadora (independente do modelo; fácil de testar à mão).
2. T-09: correções 3 e 4, junto com a mesma mudança no dimensionamento.
3. T-01 a T-05: otimização (depende de análise e dimensionamento completos).
4. T-11: fachadas.

## Lacunas Pendentes (🔴)

- Q-01 🟡: grupo que passa depois da reanálise listado em `sem_solucao`.
- Q-02 🟡: cache `_SEC` sem invalidação.
- Q-03 🟡: `lim_flecha` ausente no servidor desliga o ELS.
- Q-04 🟡: calculadora sem testes.
- T-09 🔴: correções 3 e 4.

Detalhes em `questions.md`.
