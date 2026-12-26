# Investigação — 001-combinacoes-modo-aplicacao

## Estado atual (🟢 lido no código)
- Seletor `#ac-gerar` (3 modos) em `web/app.js:691-697`; `renderCombos` (`:164-268`) desenha, conforme o modo, a lista de automáticas com caixas e/ou o editor das "minhas".
- Editor das "minhas": uma `<th>` e um `<input data-caso>` por caso de carga (`:199,204`), dentro de `.tab-combos{overflow:auto}`: rola para o lado.
- Backend já aceita as manuais junto das automáticas em `true` (`calcmetal/arquivo.py:108-122`, decisão Q-01 já implementada). A tela esconde as manuais nesse modo e só mostra um aviso (`:211-215`), origem da confusão.
- `/api/combinacoes` (`servidor.py:166-175`) devolve `casos` e `auto` (nome, tipo, fatores, chave, ativa) com todas as automáticas; serve de fonte das sugestões.

## Alternativas avaliadas
1. **Janela modal larga (escolhida):** já existe `modal()` e o padrão de `abrirJson` (cópia de trabalho + Aplicar). Funciona no pywebview.
2. Painel lateral permanente: ocupa o espaço do CAD e repete o problema de largura.
3. `window.open`: bloqueado ou instável no pywebview.
4. Transpor a matriz (casos nas linhas, combinações nas colunas): troca o problema de lugar quando há muitas combinações.

## Padrões aplicáveis
- Cópia de trabalho com Aplicar/Cancelar: `abrirJson` (`web/app.js:1683`).
- Desfazer: `salvarEstado()` (RF-IW-C3).
- Diálogo de confirmação não nativo: `confirmar()` / `#dialogo` (`web/app.css:136`).

## Fontes
`_reversa_sdd/interface-web/design.md`, `_reversa_sdd/acoes/requirements.md` (RN-06 a RN-20), `_reversa_sdd/acoes/questions.md` (Q-01).
