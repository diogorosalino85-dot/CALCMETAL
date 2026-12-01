# Saídas: Relatório de Cálculo, Lista de Material e DXF, Tarefas de Implementação

> Unit `saidas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `analise` (`Analise`, `preparar_segunda_ordem`, `info2`, envoltórias ELU/ELS).
- [ ] Unit `dimensionamento` (`dimensionar` com `razao`, `verif`, `comb`, `x`, `els`, `R`).
- [ ] Unit `ligacoes` (`topologia`, `angulos_corte`, `papel_barras`, `recuos`, `ligacoes_soldadas`).
- [ ] Unit `vento` (`relatorio`).

## Tarefas

- [ ] T-01, Implementar `executar`: seleção ELU/ELS, 2ª ordem e tratamento de erros
  - Origem no legado: `calcular.py:41-47,120-135`
  - Critério de pronto: RN-01 a RN-06; cenários "modelo inválido", "falha na 2a ordem" e "sem combinações ELS"
  - Confiança: 🟢

- [ ] T-02, Montar as seções do relatório (perfis, barras, materiais, vento, envoltória, deslocamentos, dimensionamento)
  - Origem no legado: `calcular.py:48-248`
  - Critério de pronto: RN-07 a RN-11; contagem `n_ok`/`n_falha` igual à regra RN-09
  - Confiança: 🟢

- [ ] T-03, Implementar o CLI e a gravação dos 5 arquivos
  - Origem no legado: `calcular.py:27-38,101-103,240,261`
  - Critério de pronto: RF-01, RN-12; mensagem final lista os 5 arquivos (decisão de Q-03)
  - Confiança: 🟢

- [ ] T-04, Implementar `pecas_fisicas` (union-find de banzos e percurso da cadeia)
  - Origem no legado: `calcmetal/lista_material.py:63-112`
  - Critério de pronto: RN-14 a RN-16; cenário "banzo contínuo vira uma peça"
  - Confiança: 🟢

- [ ] T-05, Implementar encaixe e marcas
  - Origem no legado: `calcmetal/lista_material.py:115-132,148-156`
  - Critério de pronto: RN-17 a RN-20; cenários "peças espelhadas" e "encaixe inválido"
  - Confiança: 🟢

- [ ] T-06, Implementar plano de corte, limite inferior, compra e aproveitamento
  - Origem no legado: `calcmetal/lista_material.py:34-60,159-213`
  - Critério de pronto: RN-21 a RN-27; cenário "emenda"; `otimo` correto num caso com solução conhecida
  - Confiança: 🟢

- [ ] T-07, Implementar chapas, conjuntos e solda
  - Origem no legado: `calcmetal/lista_material.py:214-366`
  - Critério de pronto: RN-28 a RN-32; duas treliças iguais recebem o mesmo `T<n>`
  - Confiança: 🟢

- [ ] T-08, Implementar `texto`, `csv_linhas` e `csv_plano`
  - Origem no legado: `calcmetal/lista_material.py:369-440`
  - Critério de pronto: colunas iguais às do data-dictionary `saidas`
  - Confiança: 🟢

- [ ] T-09, Implementar `exportar` (DXF R12)
  - Origem no legado: `calcmetal/dxf.py:14-83`
  - Critério de pronto: RN-33 a RN-39; cenário "DXF plano com taxas"; arquivo abre num CAD. Aplicar a decisão de Q-04
  - Confiança: 🟢

- [ ] T-10, Fachadas HTTP e MCP
  - Origem no legado: `servidor.py:607-644`, `mcp_calcmetal.py:626-645`
  - Critério de pronto: RF-06, RF-07. Aplicar as decisões de Q-01 e Q-02
  - Confiança: 🟢

- [ ] T-11, Testes de `executar` e `exportar`
  - Origem no legado: ausente (Q-05)
  - Critério de pronto: um teste por cenário de aceitação ainda sem cobertura
  - Confiança: 🟡
