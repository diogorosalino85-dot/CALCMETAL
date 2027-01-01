# Calculadora de Ligações e Detalhamento Automático de Soldas, Tarefas de Implementação

> Unit `ligacoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `secoes` (`Secao.geometria` com linha média e t; `A`; `norma_da_secao`).
- [ ] Unit `analise` (`eixos_locais`, `resultado(c).esforcos`, `combos_locais`, `barras_locais`) e envoltória ELU.
- [ ] Unit `dimensionamento` (`dim[bid]` com `razao`, `MyRd`, `R.MzRd`).
- [ ] Texto da NBR 8800:2024 6.3 (redução de ligação longa) e da 8800:2008 (0,4/0,5) para as correções 1 e 2.

## Tarefas

- [ ] T-01, Implementar `_v`, a tabela de parafusos e eletrodos, os coeficientes e `calcular`
  - Origem no legado: `calcmetal/ligacoes.py:28-44,178-185`
  - Critério de pronto: RN-01 a RN-04; tipo inválido → `ValueError`; `razao_max` = 0 sem verificações
  - Confiança: 🟢

- [ ] T-02, Implementar `parafusos` (NBR 8800 e NBR 14762)
  - Origem no legado: `calcmetal/ligacoes.py:47-109`
  - Critério de pronto: RN-05 a RN-16 com um caso manual por norma; interação linear sem qualificação. Aplicar as decisões de Q-05 e Q-06
  - Confiança: 🟢

- [ ] T-03, Implementar `solda_filete`
  - Origem no legado: `calcmetal/ligacoes.py:112-147`
  - Critério de pronto: RN-17 a RN-20; sem metal da solda na 14762 com t ≤ 2,5 mm
  - Confiança: 🟢

- [ ] T-04, Implementar `placa_base` (C1)
  - Origem no legado: `calcmetal/ligacoes.py:150-175`
  - Critério de pronto: RN-21 a RN-24; aviso C2/C3/T1–T3 sempre presente; tp,min fora de `razao_max`. Aplicar a decisão de Q-04
  - Confiança: 🟢 / 🟡 (Q-04)

- [ ] T-05, Implementar `topologia`, `recuos`, `angulos_corte`, `papel_barras` e `_ext_secao`
  - Origem no legado: `calcmetal/detalhamento.py:53-104,153-239`
  - Critério de pronto: RN-25 a RN-31; terça que atravessa o nó não vira banzo; pilar propagado pelos trechos verticais
  - Confiança: 🟢

- [ ] T-06, Implementar `ligacoes_soldadas`: classificação, esforço, cordão, avisos, folga, excentricidade, acréscimo no banzo, padronização e resumo
  - Origem no legado: `calcmetal/detalhamento.py:107-150,333-595`
  - Critério de pronto: RN-32 a RN-50 e RN-55 a RN-58; testes TT-03 a TT-08. Aplicar as decisões de Q-01 e Q-02
  - Confiança: 🟢 / 🟡 (Q-01, Q-02)

- [ ] T-07, Implementar `chapa_gusset`, `_normal_no`, `_casco` e `texto`
  - Origem no legado: `calcmetal/detalhamento.py:242-330,598-647`
  - Critério de pronto: RN-51 a RN-54 e RN-59; chapa só nos nós marcados
  - Confiança: 🟢

- [ ] T-08, Correção 1 (decidida, pendente): redução de Fv em ligação longa
  - Origem no legado: `calcmetal/ligacoes.py:89-92`; RN-LIG-08 em `domain.md`
  - Critério de pronto:
    - `parafusos` recebe o comprimento do grupo na direção da força (entrada nova, ex. `Lg` em mm);
    - Lg > 950 mm → Fv,Rd × 0,833 (conferir o texto da NBR 8800:2024), com a redução registrada na fórmula;
    - sem `Lg`, aviso para informar o comprimento.
  - Confiança: 🔴 (implementação nova)

- [ ] T-09, Correção 2 (decidida, pendente): edição da NBR 8800 para parafusos
  - Origem no legado: `calcmetal/ligacoes.py:7-9,91`; RN-LIG-07 em `domain.md`
  - Critério de pronto:
    - entrada nova (ex. `edicao` = `2008` | `2024`, padrão 2024);
    - 2008: Fv,Rd = 0,4 / 0,5·Ab·fub/1,35; 2024: 0,45 / 0,56; γa2 = 1,35 nas duas;
    - a fórmula e o relatório citam a edição usada, para bater com a ART.
  - Confiança: 🔴 (implementação nova)

- [ ] T-10, Integrar `api_ligacao`, `api_ligacoes_auto` (texto, CSV) e o MCP `ligacao`
  - Origem no legado: `servidor.py:580-604`, `mcp_calcmetal.py:564-566,749-754`
  - Critério de pronto: RN-60 a RN-62; sem cálculo → `ValueError`. Aplicar a decisão de Q-03
  - Confiança: 🟢 (spec principal em `servidor-http` e `mcp`)

## Tarefas de Teste

- [ ] TT-01, Novo: parafusos NBR 8800 e NBR 14762 contra cálculo manual (corte, contato, esmagamento, rasgamento, interação)
- [x] TT-02, solda NBR 8800 e NBR 14762 (L/t < 25 e ≥ 25, força normal, t ≤ 2,5 mm); placa de base C1 — `tests/test_ligacoes_solda_placa.py`
- [ ] TT-03, Banzo contínuo e comprimento da solda — `tests/test_detalhamento.py:24`
- [ ] TT-04, Padronização pelo maior comprimento — `tests/test_detalhamento.py:39`
- [ ] TT-05, Seleção mantém o banzo do modelo — `tests/test_detalhamento.py:50`
- [ ] TT-06, Excentricidade no nó K (CIDECT) e sem excentricidade com folga — `tests/test_detalhamento.py:86,102`
- [ ] TT-07, Momento no plano entra na solda — `tests/test_detalhamento.py:130`
- [ ] TT-08, Gusset só quando pedido, Whitmore — `tests/test_detalhamento.py:149`
- [ ] TT-09, Lista de material: marcas, cortes, encaixe de topo — `tests/test_detalhamento.py:56,139,164` (spec em `saidas`)
- [ ] TT-10, Novo (após T-08): grupo com Lg = 1000 mm reduz Fv,Rd para 83,3 %
- [ ] TT-11, Novo (após T-09): mesma ligação com `edicao` 2008 e 2024

## Ordem Sugerida

1. T-01 a T-04: calculadora (independente do modelo; fácil de testar à mão), com TT-01 e TT-02.
2. T-08 e T-09: correções 1 e 2 sobre a calculadora já testada.
3. T-05: topologia (também usada pela lista de material).
4. T-06 e T-07: detalhamento.
5. T-10: fachadas.

## Lacunas Pendentes (🔴)

- T-08 🔴: correção 1, ligação longa.
- T-09 🔴: correção 2, edição da NBR 8800.
- Q-01 🟡: avisos globais sempre vazio.
- Q-02 🟡: nó `emenda + apoio` sem soldadas some.
- Q-03 🟡: aço do gusset fora da API.
- Q-04 🟡: placa de base, conferir σc,Rd e atrito.
- Q-05 🟡: nome de parafuso desconhecido.
- Q-06 🟡: texto da fórmula de rasgamento com s = 0.

Detalhes em `questions.md`.
