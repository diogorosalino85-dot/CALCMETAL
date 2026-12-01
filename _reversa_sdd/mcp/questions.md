# Servidor MCP do CalcMetal, Questões em Aberto

> Unit `mcp` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

Os quatro achados do Archaeologist (motor sem recarga, corrida com a interface, `dividir_barra` sem validação, `editar_barras` sem apagar campos) foram resolvidos pelas correções 9, 10, 11 e 12 e não se repetem aqui.

## Q-01 🔴 `calcular` põe barra com taxa 0 no topo das piores

**Fato (🟢):** `t_calcular` ordena por `-max(x.get('taxa_ELU') or 99, x.get('taxa_ELS') or 0)` (`mcp_calcmetal.py:660`). A intenção do `or 99` é pôr no topo a barra com erro (sem `taxa_ELU`). Mas `taxa_ELU` vem de `round(razao, 3)`. Uma barra com taxa < 0,0005 vira `0.0`, e `0.0 or 99` dá 99.

**Risco:** médio. Em treliças há barras de força nula. Elas aparecem como as "piores" e podem empurrar para fora da lista (`max_barras` 15) barras que realmente falham. O Claude então relata ao engenheiro uma lista errada.

**Pergunta:** corrigir para `99 if x.get('erro') else max(taxa_ELU, taxa_ELS or 0)`?

**Sugestão do Redator:** sim. Testar com uma treliça que tenha uma barra de força nula.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 `null` ainda apaga em `flambagem` e em `atualizar_campos`

**Fato (🟢):** a correção 12 trocou o `null` por `remover` explícito nos campos de `editar_barras`. Mas `null` numa chave do bloco `flambagem` ainda remove a chave (`mcp_calcmetal.py:412-418`). Em `atualizar_campos`, `null` remove o campo do modelo. A descrição do esquema `FLAMB` diz isso ("valor null remove a chave").

**Risco:** baixo. O cliente MCP só manda `flambagem` quando o Claude preenche o bloco. Mas um bloco com chaves vazias em `null` apagaria comprimentos de flambagem já definidos, e a taxa mudaria sem aviso.

**Pergunta:** manter o `null` nesses dois casos (decisão de 2026-11-29: "fica como observação") ou passar também para `remover` (`flambagem.<chave>` já existe)?

**Status:** ✅ decidido em 2026-11-30 (Revisor): passar `flambagem` e `atualizar_campos` para `remover`; `null` deixa de apagar (consistente com a correção 23).

## Q-03 🟡 Avisos de `mm.validar()` descartados

**Fato (🟢):** `_validar` calcula `mm.validar()` e devolve a lista, mas `publicar` a ignora (`mcp_calcmetal.py:136-143,113`). Só referência inexistente bloqueia. Outras exceções do `de_dict` (ex.: perfil com nome inválido) saem como `Erro:` genérico.

**Pergunta:** a ferramenta deve devolver esses avisos no resultado (sem bloquear), para o Claude repassar ao engenheiro?

**Status:** ✅ decidido em 2026-11-30 (Revisor): devolver os avisos de `mm.validar()` no resultado, sem bloquear.

## Q-04 🟡 Mudança em `servidor.py` exige reiniciar o MCP

**Fato (🟢):** `recarregar_motor` recarrega `calcmetal.*`, `calcular` e `perfil`, mas não `servidor.py`. O MCP usa `servidor.api_otimizar` e `servidor.lista_perfis`. Uma correção nessas funções só vale no MCP depois de `/mcp` (reiniciar).

**Risco:** baixo (só durante desenvolvimento).

**Pergunta:** documentar como limitação ou incluir `servidor` na recarga do lado do MCP?

**Status:** ✅ decidido em 2026-11-30 (Revisor): documentar como limitação conhecida (reiniciar o MCP após mudar `servidor.py`).

## Q-05 🟡 Arquivo local não é gravado quando há conflito

**Fato (🟢):** em `publicar`, `Conflito` é levantado antes de gravar `exemplos/_claude_atual.json`. Se as 3 tentativas falham, a cópia local fica com o modelo da última publicação bem-sucedida. Isso é coerente: a tela venceu. 🟡 Mas `ESTADO['modelo']` fica com o modelo rejeitado até o próximo `obter()`.

**Risco:** muito baixo. Toda ferramenta começa com `obter()`, que relê a tela.

**Status:** só registro; nenhuma decisão necessária.

## Q-06 🟡 Lacunas de teste

**Fato (🟢):** os 8 testes de `tests/test_mcp.py` não cobrem: repetição por conflito 409, `otimizar_perfis`, cargas trapezoidais em `dividir_barra`, `remover_cargas`, ligação com a interface aberta e a ordenação de `calcular` (Q-01).

**Pergunta:** incluir esses testes junto com a correção da Q-01?

**Status:** ✅ decidido em 2026-11-30 (Revisor): incluir os testes junto com a correção da Q-01.
