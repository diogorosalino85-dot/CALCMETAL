# ADR-012: Modelo vivo compartilhado entre a interface e o MCP

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito (com correções decididas)
- **Data / origem:** 🟢 2026-11 (antes de 2026-11-27)

## Contexto
O usuário quer pedir ao Claude para modelar e ver o resultado na tela que já está aberta, e continuar editando à mão.

## Decisão
- Servidor guarda `VIVO = {versao, modelo, origem, arq, calcular}`.
- Interface publica com debounce de 400 ms e consulta a cada 1,2 s.
- MCP descobre a interface por `.servidor_url`; sem interface, trabalha em memória e grava `exemplos/_claude_atual.json`.
- Último a gravar vence.

## Consequências
- 🟢 Edição conjunta sem reabrir arquivos.
- 🔴 Corrida silenciosa (correção 10: versão otimista com 409).
- 🔴 Ctrl+Z não desfaz a mudança do Claude (correção 13).
- 🔴 Motor do MCP não recarrega e pode dar números diferentes da tela (correção 9).

## Evidência
`servidor.py`, `mcp_calcmetal.py`, `web/app.js:84-109`
