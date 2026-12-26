# Actions: Combinações — janela própria, edição vertical e sugestões

> Identificador: `001-combinacoes-modo-aplicacao`
> Data: `2026-12-02`
> Roadmap: `_reversa_forward/001-combinacoes-modo-aplicacao/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 15 |
| Paralelizáveis (`[//]`) | 5 |
| Maior cadeia de dependência | 10 (T001, T005, T006, T007, T008, T009, T011, T012, T013, T014) |

Decisão de estrutura: a lógica da janela vive num arquivo novo `web/combinacoes.js`, para `app.js` (já com ~1800 linhas) só perder código. Funções puras (chave, resumo, sugestões, nome livre) ficam no topo do arquivo novo.

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar `combinacoes.js` só com helpers puros: `chaveComb(f)` (mesma regra de `acoes.chave`: fatores não nulos, sem chaves `_`, ordem alfabética do caso, `"<fator:g>*<caso>"` unidos por `" + "`), `resumoComb(modo, auto, desat, minhas)` (D-09), `sugestoes(auto, minhas, ignoradas)` (D-06), `nomeLivre(nome, minhas)` (D-08) | - | `[//]` | `web/combinacoes.js` | 🟢 | `[X]` |
| T002 | Incluir `<script src="combinacoes.js">` depois de `app.js` | T001 | - | `web/index.html` | 🟢 | `[X]` |
| T003 | Estilos novos: cartão vertical da combinação, linha "caso + fator", selo de origem (automática / minha), painel de sugestões, rodapé com resumo; classe `larga` com altura suficiente | - | `[//]` | `web/app.css` | 🟢 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T004 | Testes do contrato que a tela usa: (a) `de_dict` com `gerar_combinacoes` `true`, `"ELS"` e `false` mantém o resultado de antes (RF-09); (b) cópia de uma automática como manual + chave em `combinacoes_desativadas` não duplica a combinação (D-07); (c) `acoes.chave` dá `"1.25*CP + 1.5*SC"` (referência para `chaveComb`); (d) desativar todas as ELU gera `ValueError` | - | `[//]` | `tests/test_combinacoes_janela.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T005 | `abrirCombinacoes()`: abre `modal()` com classe `larga`, cria a cópia de trabalho (`gerar_combinacoes`, `combinacoes`, `combinacoes_desativadas`), chama `POST /api/combinacoes`, mostra o erro e a dica "Classifique os casos" se falhar; Aplicar grava no modelo com um `salvarEstado()` e `alterado(false)`; Cancelar e Esc descartam, com confirmação se houve alteração; Ctrl+Enter aplica (D-01, D-02, D-11) | T001, T003 | - | `web/combinacoes.js` | 🟢 | `[X]` |
| T006 | Seletor de modo com os rótulos "ELU e ELS automáticas", "Só ELS automática (ELU é minha)", "Nenhuma automática" (D-04), mapeados para `true`, `"ELS"`, `false`; mostra a contagem das combinações do usuário ao trocar (D-10) | T005 | - | `web/combinacoes.js` | 🟢 | `[X]` |
| T007 | Lista única: nome, tipo, expressão, origem; caixa de ativar/desativar nas automáticas (grava a chave na cópia de trabalho); resumo "N ELU e N ELS no cálculo"; aviso e botão Aplicar bloqueado quando ELU = 0 (D-09, RF-06) | T006 | - | `web/combinacoes.js` | 🟢 | `[X]` |
| T008 | Editor vertical: cartão por combinação do usuário com nome, tipo, linhas "caso (lista dos casos do modelo) + fator", "+ caso", remover linha, "+ combinação", remover combinação, "Apagar as minhas" com confirmação que diz a quantidade; fator vazio ou 0 remove o caso (D-05, RF-03, RF-11) | T007 | - | `web/combinacoes.js` | 🟢 | `[X]` |
| T009 | Painel de sugestões: lista as automáticas ainda não copiadas; "Aceitar" copia para as minhas (D-08) e, com modo `true`, desativa a chave da automática (D-07); "Aceitar e editar" abre o cartão da cópia; "Ignorar" esconde na sessão; "Copiar uma" individual na linha da lista (RF-04, RF-12) | T008 | - | `web/combinacoes.js` | 🟡 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T010 | `renderAcoes`: trocar o seletor `#ac-gerar` e o `#ac-combos` por um resumo ("N ELU e N ELS no cálculo", modo atual em texto) e o botão **Combinações** que chama `abrirCombinacoes()`; o resumo atualiza ao fechar a janela | T002, T005 | - | `web/app.js` | 🟢 | `[X]` |
| T011 | Remover `renderCombos`, `TIPOS_COMB`, `COMBOS`, `COMBOS_SEQ` e as chamadas restantes em `app.js`; conferir que nada mais usa `#ac-combos` nem `#ac-gerar` (`grep`) | T009, T010 | - | `web/app.js` | 🟢 | `[X]` |
| T012 | Remover as regras CSS mortas de `.tab-combos`, `details.combos` e `input[data-caso]` que ficaram sem uso | T011 | - | `web/app.css` | 🟢 | `[X]` |
| T013 | Garantir que o `confirmar()` (`#dialogo`) abre acima do `#modal` e recebe o foco; ajustar `z-index` se preciso (RF-08) | T012 | - | `web/app.css` | 🟡 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T014 | Rodar a suíte `pytest tests/` e corrigir qualquer regressão em `tests/test_acoes_vento.py`, `tests/test_correcoes_revisor.py` e no novo `tests/test_combinacoes_janela.py` | T004, T013 | `[//]` | `tests/` | 🟢 | `[X]` |
| T015 | Mensagens: caso apagado do modelo ("ignorado, sem cargas"), modelo sem casos classificados, nome vazio ou repetido, textos de ajuda curtos em cada bloco da janela | T009 | `[//]` | `web/combinacoes.js` | 🟢 | `[X]` |

## Notas de execução

- T009 (desvio de D-08): a cópia ganha o nome `MINHA_<nome da automática>` (ex.: `MINHA_ELU01`), não o nome da automática. Motivo: os nomes `ELUnn` mudam quando um caso entra ou sai, e `arquivo.de_dict` faz a manual sobrescrever a automática de mesmo nome; com o nome igual, uma automática diferente seria perdida em silêncio.
- T009 (desvio de RF-12/D-07): "sugestão" = automática da NBR que NÃO está no cálculo (modo `false`, ELU no modo `"ELS"`, ou desativada no modo `true`) e ainda não foi copiada. As que já estão no cálculo têm o botão "Copiar" na lista, que cria a cópia e desativa a chave da automática (D-07).
- T013: `#dialogo` (z-index 60) já fica acima de `#modal` (z-index 50); nenhuma mudança de CSS foi necessária.
- T014: `pytest` completo: 302 passaram. Teste de fumaça no navegador (servidor próprio na 8766, modelo `portico_galpao`): janela abre, Copiar mantém 25 ELU / 33 ELS, troca de modo, sugestões (58), Aplicar grava `gerar_combinacoes`, `combinacoes` e `combinacoes_desativadas`. Helpers JS conferidos em Node contra os mesmos exemplos de `acoes.chave`.
- Ctrl+Z após Aplicar e o `confirmar()` sobre a janela não foram exercitados no navegador.

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-to-do` | reversa |
| 2026-12-02 | T001-T015 executadas por `/reversa-coding` | reversa |
