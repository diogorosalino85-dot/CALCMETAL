# ADR-007: Edições de referência: NBR 6123:2023 e NBR 8800:2024

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-16 e 2026-11-17 (auditoria normativa)

## Contexto
Uma auditoria com uma revisão normativa assistida encontrou valores da edição antiga (S3, numeração das tabelas, flechas).

## Decisão
- Vento: S3 da Tabela 4 de 2023 (grupo 3 = 1,00 padrão), categoria V com S2 constante até 10 m, tabelas renumeradas (6/7/8), Tabela 8 de uma água real.
- Flechas: Tabela B.1 da NBR 8800:2024, com `pilar_andar` (h/500 + H/400) e `pilar_fechamento`.
- γg conferido com a imagem da Tabela 1 (industrializados 1,30; agrupadas 1,35).
- NBR 14762 continua na edição 2010.

## Consequências
- 🟢 Resultados de modelos antigos mudaram (ex.: grupo_S3 = 2 passou a 1,06; barras com λ > 200 passaram a reprovar).
- 🟡 Resquícios de 1988: nomes `TAB4`/`TAB5` no código, larguras de faixas VLOC e isopletas de V0 (`AV_UF`).
- 🔴 Correção 2 pede escolher a edição da NBR 8800 (2008 ou 2024) na calculadora de parafusos, para coincidir com a ART.

## Evidência
memória `calcmetal-sessao-2026-11-16`, `calcmetal-sessao-2026-11-17`, `vento.py`, `verificar.py`
