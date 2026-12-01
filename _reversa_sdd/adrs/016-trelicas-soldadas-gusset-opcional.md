# ADR-016: Ligações de treliça soldadas, gusset só por escolha do usuário

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-27

## Contexto
As treliças do usuário são soldadas na obra ou na serralheria, sem CNC. Chapas de ligação aumentam custo e só fazem sentido em nós específicos.

## Decisão
- Detalhamento automático de dois cordões de filete por barra, padronizados em tipos S1, S2...
- Verificação de comprimento disponível, ângulo mínimo e folga CIDECT, com excentricidade e momento no banzo.
- Gusset **nunca** automático; o programa só sugere nós "sem banzo". A escolha fica em `M.detalhamento`.

## Consequências
- 🟢 Lista de material inclui solda e chapas.
- 🟡 Flexão fora do plano só gera aviso.
- 🟡 Geometria estimada pelos eixos concorrentes.

## Evidência
`detalhamento.py`, memória `calcmetal-sessao-2026-11-27`
