# ADR-017: Otimização monotônica, por família, que nunca piora

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
Trocar perfis em estrutura hiperestática muda os esforços. Uma busca livre pode oscilar e não convergir.

## Decisão
- Candidatos da mesma família, do mais leve ao mais pesado; agrupamento padrão pelo perfil original (fabricação).
- 1ª rodada escolhe o mais leve que passa; nas seguintes, só sobem os grupos reprovados.
- Até 5 rodadas; se o original passava e o resultado é pior, restaura o original.

## Consequências
- 🟢 Convergência garantida.
- 🟡 Não volta para perfil mais leve se a redistribuição permitir.
- 🟡 Não troca de família (Ue por U).

## Evidência
`otimizar.py`
