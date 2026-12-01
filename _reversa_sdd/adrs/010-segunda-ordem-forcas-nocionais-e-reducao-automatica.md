# ADR-010: 2ª ordem com forças nocionais e redução de rigidez automática

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
A NBR 8800 4.9.7 exige imperfeições geométricas e redução de rigidez conforme a deslocabilidade. O usuário não quer configurar isso por modelo.

## Decisão
- Forças nocionais = 0,3 % da carga gravitacional do nó, nas direções com extensão do modelo.
- B2 por variante; classe pequena/média/grande (1,1 / 1,4).
- Redução `auto`: 1,0 se pequena, 0,8 nas outras. Grande deslocabilidade só avisa.
- ELS sem imperfeições nem redução.
- P-δ interno: tração resolvida direto (tridiagonal); compressão por iteração, e se divergir a barra reprova sem abortar (2026-11-14).

## Consequências
- 🟢 2ª ordem ligada por padrão no relatório, no MCP e na otimização.
- 🟢 Correção de 2026-11-16: desconto N·(u − u(0)) em vez de N·(u − corda).
- 🟡 Grande deslocabilidade não bloqueia o cálculo.

## Evidência
`analise.py`, memória `calcmetal-sessao-2026-11-16`
