# ADR-018: Esbeltez 200 reprova na compressão; 300 na tração só informa

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-16

## Contexto
A auditoria normativa apontou que barras comprimidas muito esbeltas passavam só pela resistência.

## Decisão
- KL/r > 200 na compressão reprova a barra.
- L/r > 300 na tração só informa.
- Axial abaixo de 0,1 % de A·fy é tratado como nulo.

## Consequências
- 🟢 Mãos-francesas e diagonais esbeltas passaram a reprovar em modelos antigos.

## Evidência
`verificar.py`, memória `calcmetal-sessao-2026-11-16`
