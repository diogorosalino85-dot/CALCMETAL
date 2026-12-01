# Geradores Paramétricos: Galpão e Treliça, Tarefas de Implementação

> Unit `geradores` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `modelo-e-arquivo` (`arquivo.de_dict` aceita o JSON gerado).
- [ ] Unit `secoes` (nomes de perfil padrão e compostos 2L, 2LF, 2U, 2RED).
- [ ] Unit `acoes` (naturezas e categorias `metalica`, `industrializados`, `cobertura`, `vento`).
- [ ] Unit `vento` (bloco `vento` do pórtico) e unit `analise` (para os testes de equilíbrio).

## Tarefas

- [ ] T-01, Implementar a geometria do galpão (nós, pilares, vigas, flambagem)
  - Origem no legado: `calcmetal/geradores.py:14-38`
  - Critério de pronto: RN-01 a RN-06; 2 + 2·nd barras e 2 + 2·nd + 1 nós
  - Confiança: 🟢

- [ ] T-02, Implementar cargas e ações do galpão com `sc_area`
  - Origem no legado: `calcmetal/geradores.py:39-50,62-64`
  - Critério de pronto: RN-07 a RN-09; cenários "galpão com sobrecarga em projeção" e "inclinada"
  - Confiança: 🟢

- [ ] T-03, Implementar o bloco de vento do galpão
  - Origem no legado: `calcmetal/geradores.py:51-58`
  - Critério de pronto: RN-10 a RN-12; modelo gerado calcula com vento sem erro
  - Confiança: 🟢

- [ ] T-04, Implementar parâmetros e validação da treliça
  - Origem no legado: `calcmetal/geradores.py:103-116`
  - Critério de pronto: RN-13 a RN-17; cenário "parâmetros inválidos da treliça"
  - Confiança: 🟢

- [ ] T-05, Implementar nós da treliça nas três formas, com ponta triangular
  - Origem no legado: `calcmetal/geradores.py:117-142`
  - Critério de pronto: RN-18 a RN-21
  - Confiança: 🟢

- [ ] T-06, Implementar `_nos_travados` e o Lb do banzo inferior
  - Origem no legado: `calcmetal/geradores.py:67-86,164-172`
  - Critério de pronto: RN-24, RN-25; cenários "só nos apoios", "nós marcados" e "nó travado inválido"
  - Confiança: 🟢

- [ ] T-07, Implementar banzos, montantes e diagonais por tipo
  - Origem no legado: `calcmetal/geradores.py:143-192`
  - Critério de pronto: RN-22, RN-23, RN-26 a RN-29; equilíbrio Pratt/Howe/Warren; cópia independente dos dicionários
  - Confiança: 🟢

- [ ] T-08, Implementar cargas CP, SC agrupada e V da treliça, e a descrição
  - Origem no legado: `calcmetal/geradores.py:193-220`
  - Critério de pronto: RN-30 a RN-34; cenário "treliça duas águas com sobrecarga em projeção"
  - Confiança: 🟢

- [ ] T-09, Expor os geradores em `POST /api/gerar` e nas ferramentas MCP
  - Origem no legado: `servidor.py:882-884`, `mcp_calcmetal.py:284-297,748-760`
  - Critério de pronto: `{tipo, params}` devolve `{ok, modelo}`; MCP publica e resume; esquemas citam todos os parâmetros (ver Q-04)
  - Confiança: 🟢

- [ ] T-10, Reproduzir a suíte de testes
  - Origem no legado: `tests/test_geradores.py`
  - Critério de pronto: 7 testes (15 casos) passando
  - Confiança: 🟢
