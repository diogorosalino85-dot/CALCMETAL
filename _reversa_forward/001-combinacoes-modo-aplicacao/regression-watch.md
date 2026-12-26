# Regression watch — 001-combinacoes-modo-aplicacao

| ID | Origem | Regra esperada após a mudança | Tipo de verificação | Sinal de violação |
|---|---|---|---|---|
| W001 | `_reversa_sdd/interface-web/design.md#Combinações` | `gerar_combinacoes` continua com os 3 valores `true`, `"ELS"`, `false`, gravados pela janela | presença | JSON gravado com outro valor ou campo novo obrigatório |
| W002 | `_reversa_sdd/interface-web/design.md#Combinações` | A aba Ações não tem mais `#ac-gerar` nem tabela de combinações; só resumo e botão "Combinações…" | ausência | `renderCombos` ou `#ac-gerar` reaparecem no código |
| W003 | `_reversa_sdd/interface-web/requirements.md#RF-IW-C3` | Alterações de combinação entram no Ctrl+Z, com um `salvarEstado()` por Aplicar | redação | edição de combinação sem `salvarEstado()` |
| W004 | `_reversa_sdd/domain.md#RN-ACO-08` | Combinação copiada de automática é desativada pela chave e tem nome `MINHA_<nome>`, nunca o nome da automática | presença | duas combinações com a mesma `chave` no cálculo, ou manual com nome `ELUnn` |
| W005 | `_reversa_sdd/domain.md#RN-MOD-04` | A janela bloqueia Aplicar sem ELU; `de_dict` continua lançando erro se nenhuma ELU sobrar | presença | Aplicar aceito com 0 ELU |

## Histórico de re-extrações
(vazio)

## Arquivadas
(vazio)

## Observações
- `web/combinacoes.js:chaveComb` replica `calcmetal/acoes.py:chave` (6 algarismos significativos). Se `chave` mudar, atualizar os dois.
