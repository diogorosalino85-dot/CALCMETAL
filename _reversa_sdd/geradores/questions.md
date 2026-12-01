# Geradores Paramétricos: Galpão e Treliça, Questões em Aberto

> Unit `geradores` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

Duas observações do Archaeologist já foram resolvidas no código e não se repetem aqui: o travamento do banzo inferior (correção 7, `trav_banzo_inf`) e a sobrecarga em projeção horizontal (`sc_area`). A docstring da treliça ainda cita só "Banzos paralelos" e "Uma agua", mas o esquema MCP e a interface já oferecem "Duas aguas".

## Q-01 🟡 `galpao` não valida parâmetros

**Fato (🟢):** `galpao` não tem nenhuma validação. `galpao({'vao': -5})` devolve um modelo com 7 nós. `base` aceita qualquer texto. A `trelica` valida (RN-16).

**Risco:** baixo a médio. Pela interface o erro aparece depois, no cálculo, com mensagem menos clara. Pelo MCP um agente pode gerar e publicar um modelo absurdo.

**Pergunta:** acrescentar validação como na treliça (vão, pé-direito e espaçamento > 0; altura da cumeeira ≥ 0; base em `engaste`/`articulado`)?

**Sugestão do Redator:** sim, com `ValueError` e mensagem em português.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Tipo de treliça desconhecido não gera erro

**Fato (🟢):** `tipo` passa por `capitalize()` e não é conferido. "Xyz" gera montantes em todos os nós (regra Pratt/Howe) e diagonais alternadas (regra Warren), com a descrição "Trelica Xyz".

**Risco:** baixo pela interface (lista fechada); médio pelo MCP.

**Pergunta:** rejeitar tipos fora de Pratt/Howe/Warren com `ValueError`?

**Sugestão do Redator:** sim. Mesmo tratamento para `forma` sem "uma", "duas" ou "paralel".

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 Caso `V` da treliça vertical em banzo inclinado

**Fato (🟢):** `succao_vento` vira q = +|w| em Z global no banzo superior (`geradores.py:207`). Em banzo inclinado falta a componente horizontal w·sen θ, e a vertical fica w em vez de w·cos θ. A docstring declara a aproximação.

**Risco:** baixo com inclinações pequenas (cos 10° = 0,985); cresce em coberturas íngremes. A componente horizontal muda o esforço nos apoios e no banzo inferior.

**Pergunta:** aplicar a sucção normal a cada barra (como `vento._normal_interna`), ou manter vertical e mostrar o aviso na interface?

**Sugestão do Redator:** aplicar normal ao banzo. O vento completo continua nos painéis de carga.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Esquemas MCP desatualizados

**Fato (🟢):** a descrição de `gerar_galpao` não cita `sc_area` nem `zona` (dentro de `vento`). A de `gerar_trelica` não cita `sc_area` (`mcp_calcmetal.py:748-760`). A interface oferece os dois (`app.js:1791,1844`).

**Risco:** baixo. Um agente MCP não sabe que pode escolher a área da sobrecarga nem a zona do vento; o padrão é usado.

**Pergunta:** atualizar os textos dos esquemas?

**Sugestão do Redator:** sim; incluir também na tarefa de correções do MCP do roteiro.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-05 🟡 Altura `h` do vento do galpão = pé-direito

**Fato (🟢):** o bloco de vento usa `h = pe_direito` (cota do beiral), sem somar `altura_cumeeira` (`geradores.py:55`).

**Risco:** baixo com cumeeira baixa (padrão 0,5 m). A NBR 6123 usa a altura da edificação para S2 e para as tabelas de Cpe (h/b). Com cumeeira alta, q e os coeficientes ficam contra a segurança.

**Pergunta:** usar h = pé-direito + altura da cumeeira (topo), ou a média, ou manter o beiral?

**Sugestão do Redator:** topo (pé-direito + cumeeira), a favor da segurança. Conferir junto com `vento` Q-01 (z do pórtico).

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
