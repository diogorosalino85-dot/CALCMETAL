# Adendo 001 — Combinações: janela própria, edição vertical e sugestões

> Feature: `001-combinacoes-modo-aplicacao`
> Data: 2026-12-02
> Cenário: legado

## Vigência

Vigente desde 2026-12-02.

## Resumo da entrega

A gestão das combinações saiu da aba Ações e foi para uma janela própria, aberta pelo botão "Combinações…". A tabela com uma coluna por caso de carga foi trocada por um editor vertical (linhas "caso × fator"). A janela traz uma lista única com a origem de cada combinação (automática ou minha) e sugestões da NBR 8681. O formato do arquivo e o backend não mudaram. 15 de 15 ações concluídas.

## Impacto por artefato da extração

| Artefato | Seção | Tipo de impacto | Delta |
|---|---|---|---|
| `_reversa_sdd/interface-web/design.md` | `#Combinações` (tabela dos 3 modos, `renderCombos`) | regra-alterada | A aba Ações tem só o resumo "N ELU e N ELS no cálculo" e o botão. `renderCombos`, `TIPOS_COMB`, `COMBOS` e o seletor `#ac-gerar` não existem mais; a lógica está em `web/combinacoes.js` (`abrirCombinacoes`, `renderResumoCombos`). Os 3 valores de `gerar_combinacoes` continuam, com os rótulos "ELU e ELS automáticas", "Só ELS automática (ELU é minha)" e "Nenhuma automática" |
| `_reversa_sdd/interface-web/design.md` | estrutura de arquivos de `web/` | componente-novo | `web/combinacoes.js` carregado depois de `app.js`; helpers puros `chaveComb`, `resumoComb`, `sugestoesComb`, `nomeCopiaComb` |
| `_reversa_sdd/interface-web/requirements.md` | `RF-IW-C3` | regra-alterada | O editor de combinações grava uma cópia de trabalho; só **Aplicar** altera o modelo, com um `salvarEstado()` (Ctrl+Z desfaz a sessão inteira). Cancelar descarta |
| `_reversa_sdd/interface-web/design.md` | `#Combinações` (botões da aba) | componente-extinto | "Copiar as automáticas", "Copiar para editar como minhas" e "Apagar as minhas combinações" saíram da aba. Existem na janela como "Copiar" (por combinação), "Aceitar todas" e "Apagar as minhas" |
| `_reversa_sdd/domain.md` | `RN-ACO-08` (chave) | regra-nova | Copiar uma automática cria a combinação `MINHA_<nome>` e desativa a chave da automática, para a expressão não entrar duas vezes. O nome da cópia nunca é `ELUnn` (manual com o nome de uma automática a sobrescreve em `arquivo.de_dict`) |
| `_reversa_sdd/domain.md` | `RN-MOD-04` | regra-nova (interface) | A janela bloqueia **Aplicar** com 0 ELU e a aba avisa quando não há ELU; o erro de `de_dict` continua como rede de segurança |
| `_reversa_sdd/acoes/requirements.md` | `RN-19` | regra-nova (interface) | "Sugestão" = automática da NBR que não está no cálculo (modo `false`, ELU no modo `"ELS"`, ou desativada no modo `true`) e ainda não foi copiada. Sem endpoint novo: usa `auto` de `POST /api/combinacoes` |

## Regras sob vigilância

W001, W002, W003, W004, W005: ver `_reversa_forward/001-combinacoes-modo-aplicacao/regression-watch.md`.

## Fontes

- `_reversa_forward/001-combinacoes-modo-aplicacao/requirements.md`
- `_reversa_forward/001-combinacoes-modo-aplicacao/roadmap.md`
- `_reversa_forward/001-combinacoes-modo-aplicacao/actions.md` (inclui as notas dos dois desvios)
- `_reversa_forward/001-combinacoes-modo-aplicacao/legacy-impact.md`
- `_reversa_forward/001-combinacoes-modo-aplicacao/regression-watch.md`
- `_reversa_forward/001-combinacoes-modo-aplicacao/progress.jsonl`
