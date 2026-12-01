# ADR-019: Travamento lateral por nó, seguindo barras alinhadas

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-17

## Contexto
Informar Lz, Lt e Lb em cada barra é trabalhoso. Na prática o engenheiro sabe onde estão as contenções (terças, linhas de corrente).

## Decisão
- `no.travado = true`.
- Lz, Lt e Lb = distância entre nós travados, seguindo a barra mais alinhada (desvio ≤ 25°) até nó travado, apoio ou ponta livre. Ly não muda; valor explícito na barra prevalece.

## Consequências
- 🟢 Edição rápida pela paleta, comando TL e MCP.
- 🟡 Achado do exportador Revit: diagonal rasa rotulada pode seguir para o banzo e herdar o Lz dele (contornado no exportador com Kz/Kt).
- 🔴 Gerador de treliça trava o banzo inferior em todo nó (correção 7).

## Evidência
`verificar.comprimentos_travados`, memória `revit-exportador`
