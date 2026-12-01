# ADR-005: Método das Faixas Finitas próprio, com cache em disco

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
O MRD da NBR 14762 precisa das tensões críticas local e distorcional de qualquer seção, inclusive perfis do usuário. Tabelas fixas não cobrem isso, e um programa externo (CUFSM) quebraria o fluxo.

## Decisão
- Implementar o FSM clássico (Cheung; Schafer/CUFSM) em `fsm.py`: 1º mínimo da curva de assinatura = local, 2º = distorcional.
- Composto: só um perfil do par.
- Cache em memória por (nome, E) e em disco (`fsm_cache.json`) por nome|E|A|Iy.

## Consequências
- 🟢 Qualquer seção de parede fina é dimensionável pelo MRD.
- 🟢 Conferido por `ferramentas/verificar_fsm.py` contra teoria de placas e Euler.
- 🟡 A interação entre os dois perfis de um composto não é considerada (aviso).
- 🟡 Cache em memória sem as dimensões: um perfil do usuário editado com o mesmo nome reutiliza valores antigos até reiniciar.

## Evidência
`fsm.py`, `ferramentas/verificar_fsm.py`
