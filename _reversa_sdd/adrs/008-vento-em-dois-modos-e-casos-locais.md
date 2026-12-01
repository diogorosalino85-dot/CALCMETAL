# ADR-008: Vento em modo pórtico e modo painéis, com casos locais VLOC

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 modo pórtico na origem; painéis em 2026-11-14; VLOC em 2026-11-17

## Contexto
Pórticos planos de galpão são o caso mais comum, mas coberturas 3D com terças precisam de vento por superfície e da sucção de borda (item 6.1.1), que vale só para vedações e seus apoios.

## Decisão
- Modo pórtico (`aplicar_portico`): barras de parede e telhado indicadas, 3 situações × Cpi.
- Modo painéis (`aplicar_paineis`): 4 direções × Cpi sobre os painéis de carga.
- Casos VLOC (cpe médio, classe A) marcados `local: true`: só entram nas barras receptoras e ficam fora das reações e deslocamentos.

## Consequências
- 🟢 Terças e travessas recebem a sucção de borda sem penalizar a estrutura principal.
- 🟡 O modo pórtico não tem VLOC.
- 🟡 Larguras de faixas a conferir.

## Evidência
`vento.py`, `analise.py` (`combos_locais`, `barras_locais`)
