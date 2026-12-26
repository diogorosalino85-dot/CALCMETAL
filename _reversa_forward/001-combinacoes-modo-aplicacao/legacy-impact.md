# Legacy impact — 001-combinacoes-modo-aplicacao

> Data: 2026-12-02 · Feature: `001-combinacoes-modo-aplicacao`
> Política de edição do legado: `allowLegacyEdits: true`, `allowedPaths`: `calcmetal/**`, `web/**`, `tests/**`, `ferramentas/**`, `*.py`, `.gitignore`, `requirements.txt`, `README.md`, `LICENSE`, `COMO USAR.txt`. Todas as escritas ficaram em `web/**` e `tests/**`.

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|---|---|---|---|---|
| `web/app.js` | interface-web: `renderAcoes`, `renderCombos` | regra-alterada / componente-extinto | MEDIUM | `renderCombos`, `TIPOS_COMB`, `COMBOS` e o seletor `#ac-gerar` saíram; `renderAcoes` chama `renderResumoCombos()` |
| `web/combinacoes.js` | interface-web | componente-novo | MEDIUM | Janela "Combinações": modo, lista única, editor vertical, sugestões, Aplicar/Cancelar |
| `web/index.html` | interface-web | componente-novo (carga do script) | LOW | `<script src="combinacoes.js">` depois de `app.js` |
| `web/app.css` | interface-web | regra-alterada | LOW | Estilos novos `cb-*`; removidos `.tab-combos`, `details.combos` |
| `tests/test_combinacoes_janela.py` | testes | componente-novo | LOW | Contrato dos 3 modos, cópia sem duplicar, chave, todas ELU desativadas |

## Diff conceitual
Só a camada web mudou. A aba Ações mostra o resumo e o botão; a edição passou para uma janela com cópia de trabalho (Aplicar grava, Cancelar descarta). `acoes.py`, `arquivo.py`, `modelo.py` e `servidor.py` não foram tocados; o formato JSON é o mesmo.

## Preservadas
- RN-ACO-01 a 08, RN-06 a RN-17 de `_reversa_sdd/acoes/requirements.md`: geração, grupos, chave e desativação.
- RN-MOD-04 (todas as ELU desativadas é erro) e RN-19 (manuais somadas às automáticas com `true`).
- Contrato `POST /api/combinacoes`.

## Modificadas
- Comportamento de interface descrito em `_reversa_sdd/interface-web/design.md#Combinações` (seletor de 3 valores na aba, tabela com uma coluna por caso, botões "Copiar as automáticas" / "Copiar para editar como minhas" / "Apagar as minhas" na aba): substituído pela janela.
- RF-IW-C3: o editor de combinações agora usa um `salvarEstado()` por **Aplicar** (antes, a cada edição).
