# Delta de dados — 001-combinacoes-modo-aplicacao

Nenhuma mudança de formato. Campos do JSON do modelo (`_reversa_sdd/interface-web/design.md#Combinações`):

| Campo | Antes | Depois |
|-------|-------|--------|
| `gerar_combinacoes` | `true` \| `"ELS"` \| `false` | igual |
| `combinacoes` | `{nome: {_tipo?, caso: fator}}` | igual |
| `combinacoes_desativadas` | lista de chaves (expressão) | igual; passa a receber também a chave da automática cuja cópia foi aceita como "minha" com `gerar_combinacoes: true` (D-07) |

Estado só de tela (não gravado no arquivo): cópia de trabalho da janela, filtro da lista, sugestões ignoradas na sessão.

Migração: nenhuma. Sem novos campos, sem remoções.
