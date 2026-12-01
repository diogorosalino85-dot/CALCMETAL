# ADR-004: Norma de dimensionamento escolhida pelo tipo de seção

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
O mesmo modelo mistura formados a frio (NBR 14762) e laminados ou soldados (NBR 8800).

## Decisão
- `comum.norma_da_secao`: tipos U, Ue, Cr, Z, Ze, L, TR, CA, IE, 2L, 2U, CU, 2LF → NBR 14762:2010; todos os outros → NBR 8800:2024.
- Tubo circular e barras maciças vão para a 8800 mesmo quando formados a frio.
- 2RED (barras redondas) vai para a 8800.

## Consequências
- 🟢 Escolha automática, sem campo no JSON.
- 🟡 Não há como forçar a norma de uma barra.
- 🟡 Comportamentos diferentes para o mesmo JSON (ex.: Ct na tração).

## Evidência
`dimensionamento/comum.py`
