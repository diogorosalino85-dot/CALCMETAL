# ADR-006: Grupos mutuamente exclusivos e combinação identificada pela chave

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
Ventos em direções diferentes e posições de uma carga móvel nunca acontecem juntos. Além disso, os nomes `ELU01...` mudam quando um caso entra ou sai, e o usuário perdia as combinações que tinha desativado.

## Decisão
- Campo `grupo` nas ações (padrão = nome do caso): casos do mesmo grupo nunca entram na mesma combinação.
- Todo vento no grupo `vento`; cada carga móvel no seu grupo.
- Combinação automática identificada pela expressão ordenada (`acoes.chave`). `combinacoes_desativadas` guarda a chave, não o nome.

## Consequências
- 🟢 Desativações sobrevivem a mudanças no modelo.
- 🟡 Componentes que **devem** somar (ex.: vertical + transversal de ponte rolante) não podem ficar em casos próprios no mesmo grupo. Por isso a correção 5 usa variantes por posição.
- 🟡 Não gera subconjuntos de grupos secundários nem permanentes parcialmente favoráveis.

## Evidência
`acoes.py`, `code-analysis.md` (módulos acoes e cargas)
