# Vento (NBR 6123:2023), Questões em Aberto

> Unit `vento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🟡 Modo pórtico: z para S2 não desconta a cota da base

**Fato (🟢):** no modo pórtico, sem `z` informado, z = maior cota **absoluta** das barras com vento (`vento.py:230`). No modo painéis, z e h são medidos a partir de z0 = menor cota do modelo (`vento.py:382,387-388`).

**Risco:** um pórtico modelado com a base acima de z = 0 (ex.: pilares sobre mezanino a +3,00 m) tem z maior que a altura real; S2 e q ficam **maiores**, a favor da segurança. Base abaixo de zero (ex.: z = −1,0 para bloco) subestima z, contra a segurança. O assistente mostra o z usado, mas o JSON editado à mão não avisa.

**Pergunta:** descontar a menor cota dos nós (como no modo painéis) quando `z` não for informado?

**Sugestão do Redator:** sim, z = maior cota − menor cota dos nós, e mostrar "z0" na memória do pórtico.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Tabela 8 aplicada sem conferir h/b < 2

**Fato (🟢):** o comentário do código diz que a Tabela 8 vale para h/b < 2 (`vento.py:295`), mas `aplicar_paineis` usa a Tabela 8 em qualquer telhado de uma água com h/b ≤ 6 (`vento.py:416,422,458-465`). θ fora de 5–30° usa a linha extrema; a memória avisa, o cálculo não.

**Risco:** baixo em galpões (h/b quase sempre < 1). Em torre estreita com telhado de uma água, Cpe fora do campo de validade da norma.

**Pergunta:** recusar (`ErroVento`) ou só avisar na memória quando h/b ≥ 2 ou θ fora de 5–30°?

**Sugestão do Redator:** aviso em `info` e na memória; erro não, porque o usuário pode substituir com `cpe_uma_agua`.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🔴 Larguras das faixas VLOC (RN-VEN-08)

**Fato (🟢):** paredes d = mín(0,2b; h); telhado y = mín(h; 0,15b) em todo o contorno de cada água (`vento.py:484-485`). O próprio código pede "CONFERIR" (`vento.py:22-23,898`). Os valores vêm das figuras da edição de 1988.

**Risco:** faixa estreita demais subestima a sucção nas terças e travessas de borda.

**Pergunta:** conferir as figuras das Tabelas 6, 7 e 8 da NBR 6123:2023 (texto disponível na acervo de normas do usuário) e confirmar ou corrigir as duas larguras?

**Sugestão do Redator:** conferência pelo usuário com a figura da norma; o Revisor pode fazer a leitura do texto e trazer as figuras para a decisão.

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.

## Q-04 🟡 Entradas inválidas sem mensagem e `cpi` repetido

**Fato (🟢):**
- `categoria` fora de I–V, `classe` fora de A/B/C ou `grupo_S3` fora de 1–5 geram `KeyError` cru (`vento.py:157-158,168`).
- `cpi: [0, 0]` gera dois laços com o mesmo nome de caso: as cargas são gravadas duas vezes no mesmo caso e somam (`vento.py:261-270,474-476`).

**Risco:** mensagem de erro sem contexto na interface; carga de vento dobrada sem aviso se o JSON tiver Cpi repetido.

**Pergunta:** validar essas entradas com `ErroVento` citando as opções, e remover Cpi repetidos (ou recusar)?

**Sugestão do Redator:** sim para as duas; Cpi repetido sai com aviso.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
