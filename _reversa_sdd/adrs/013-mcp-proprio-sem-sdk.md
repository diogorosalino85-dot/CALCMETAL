# ADR-013: Servidor MCP próprio, sem SDK

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢

## Contexto
Evitar dependências externas e manter o MCP no mesmo `.venv` do motor.

## Decisão
- JSON-RPC 2.0 por stdio, uma mensagem por linha, implementado à mão.
- `sys.stdout` redirecionado para stderr; só `_OUT` fala o protocolo.
- 24 ferramentas; toda alteração em cópia, validada antes de publicar.

## Consequências
- 🟢 Nenhuma dependência nova.
- 🟡 Ferramenta desconhecida responde erro JSON-RPC `-32601`, não `isError`.
- 🟡 `.mcp.json` com caminhos absolutos da máquina.

## Evidência
`mcp_calcmetal.py`
