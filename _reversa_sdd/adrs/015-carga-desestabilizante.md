# ADR-015: Carga desestabilizante na mesa superior

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Substituição decidida (correções 3 e 4), não implementada
- **Data / origem:** 🟢 critério atual desde 2026-11-16; decisão em 2026-11-29

## Contexto
Terças carregadas pela telha na mesa superior têm FLT pior que a de carga no centro de cisalhamento. A NBR 14762 e a NBR 8800 não trazem um fator para isso.

## Decisão
- **Atual:** `aplicacao = 'superior'` (padrão em `terca`): Cb = 1,0 e Lb, Lt × 1,2; balanço × 1,4 na calculadora. Memória atribui à "aprox. AS 4100".
- **Decidido:** trocar pelo ajuste de Cb do comentário do AISC 360 (Helwig, Frank & Yura, 1997): Cb × 1,4^(−2y/ho), ou seja, Cb/1,4 com carga na mesa superior. Citar na memória como critério complementar fora da NBR.

## Consequências
- 🔴 Balanço com 1,4 está contra a segurança (AS 4100 pede 2,0) até a correção.
- 🟡 Origem do 1,2 provavelmente BS 5950 Tab. 13, não AS 4100.

## Evidência
`verificar.py`, `capacidade.py:122-148`
