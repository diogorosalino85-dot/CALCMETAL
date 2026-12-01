# Saídas: Relatório de Cálculo, Lista de Material e DXF, Questões em Aberto

> Unit `saidas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

A observação do Archaeologist sobre o título "DESLOCAMENTOS - ELS" com combinações ELU já foi corrigida no código (`calcular.py:172-175`). Não se repete aqui.

## Q-01 🟡 Zero vira o valor padrão nas fachadas do servidor

**Fato (🟢):** `api_lista_material` usa `float(op.get('corte_mm') or 3.0)`, e o mesmo padrão em `comprimento_barra`, `sobra_min_mm` e `perda_pct` (`servidor.py:621-624`). `api_dxf` faz o mesmo com `escala` (`servidor.py:643`).

**Risco:** baixo. Serra 0 mm vira 3 mm; sobra mínima 0 vira 300 mm. O usuário não consegue pedir esses valores e não recebe aviso. Em `perda_pct` e `folga_mm` o padrão já é 0, então não há efeito.

**Pergunta:** aceitar 0 nesses campos (testar `is None`), ou manter e documentar que 0 = padrão?

**Sugestão do Redator:** testar `is None` em `corte_mm` e `sobra_min_mm`. Manter `or` em `comprimento_barra` e `escala`, onde 0 não faz sentido.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Solda e taxas vêm do último cálculo, que pode ser de outro modelo

**Fato (🟢):** `api_lista_material` com `solda` usa `ESTADO['m']` e `ESTADO['res']` do último cálculo (`servidor.py:613-620`), não o `modelo` recebido. `api_dxf` com `taxas` usa `ESTADO['res']['dim']` por id de barra (`servidor.py:637-642`).

**Risco:** médio. Se o usuário editou o modelo depois de calcular, a solda e as cores do DXF correspondem à versão antiga. Barras renumeradas recebem a taxa de outra barra.

**Pergunta:** conferir se o modelo atual é o mesmo do último cálculo (ex. versão ou hash) e avisar quando não for?

**Sugestão do Redator:** comparar um hash do modelo; se diferente, omitir solda/taxas e devolver aviso "recalcule o modelo".

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 Dois pesos totais e mensagem do CLI incompleta

**Fato (🟢):** o peso total do relatório usa o comprimento entre nós (RN-13). A lista de material usa o comprimento de corte, que muda com `encaixe ≠ eixo` (RN-17). A mensagem final do CLI lista 4 arquivos e omite `_lista_material.csv`, que é gravado (`calcular.py:37,101`).

**Risco:** baixo. No CLI o encaixe é sempre `eixo`, então os totais batem. Na interface, os dois números podem diferir sem explicação.

**Pergunta:** rotular o total da lista como "peso de corte" quando encaixe ≠ eixo, e corrigir a mensagem do CLI?

**Sugestão do Redator:** sim nos dois casos. É só texto.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 DXF: `$INSUNITS` no R12 e ângulo do texto em 3D

**Fato (🟢):** o cabeçalho grava `$INSUNITS` (`dxf.py:49`), variável que não existe no R12 (surgiu no R2000). Em 3D, o ângulo do texto usa só X-Y (`dxf.py:66`); barras verticais em 3D ganham texto horizontal.

**Risco:** baixo. Leitores costumam ignorar a variável. O texto em 3D fica legível, mas fora do eixo da barra.

**Pergunta:** remover `$INSUNITS` (ou migrar para R2000) e orientar o texto em 3D?

**Sugestão do Redator:** manter R12 e remover `$INSUNITS`. Texto em 3D pode continuar como está.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-05 🟡 `executar` e `dxf` sem testes próprios

**Fato (🟢):** `tests/` cobre a lista de material (`test_detalhamento.py:56-165`). `executar` só é exercitado indiretamente pelo MCP (`test_mcp.py:39`). Não há teste de `dxf.exportar`.

**Risco:** médio. O relatório é o principal entregável; uma regressão no texto ou no CSV passaria sem aviso.

**Pergunta:** criar testes para os cenários de aceitação de `executar` e `exportar` (T-11)?

**Sugestão do Redator:** sim, com um modelo pequeno (pórtico plano) e checagens por substring.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
