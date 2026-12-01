# ADR-003: Rigidez geométrica sem o termo de torção

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 comentário em `elemento.py:63-67`

## Contexto
O elemento de pórtico não tem grau de liberdade de empenamento. Com o termo N·(Iy+Iz)/A na rigidez geométrica, perfis formados a frio abertos apresentavam "flambagem por torção pura" espúria com poucos kN (exemplo do código: banzo [75x40x1.2 com ~6 kN), e a 2ª ordem falhava.

## Decisão
- Retirar o termo de torção da matriz geométrica.
- Verificar a flambagem por torção e por flexo-torção no dimensionamento, com Cw (`comum.cargas_globais`).

## Consequências
- 🟢 A 2ª ordem global deixa de falhar em treliças de formados a frio.
- 🟡 A análise não capta instabilidade torcional global; ela fica inteiramente a cargo da verificação por barra.

## Evidência
`elemento.py:63-67`, `comum.py`
