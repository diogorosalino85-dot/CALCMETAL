# ADR-011: Tirantes só à tração por iteração de conjunto ativo

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-17

## Contexto
Tirantes de arco e contraventamentos em X não resistem à compressão. No modelo da treliça em arco, um tirante comprimido derrubava a 2ª ordem.

## Decisão
- Campo `so_tracao` na barra.
- Combinação: iteração até 40 vezes; comprimido fica com 1e-6 da rigidez axial.
- 2ª ordem: tirante comprimido com N = 0 e rigidez axial desligada.
- Casos isolados continuam lineares (aviso).

## Consequências
- 🟢 Superposição deixa de valer nas combinações com tirantes.
- 🟡 A envoltória por caso não representa os tirantes; só as combinações.

## Evidência
`analise._combinacao_so_tracao`
