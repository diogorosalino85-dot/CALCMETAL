# Dimensionamento (ELU e ELS), Questões em Aberto

> Unit `dimensionamento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🔴 Cache do FSM

**Fato (🟢):** o cache em memória usa a chave `(sec.nome, round(E))` (`fsm.py:165`), sem as dimensões. O cache em disco usa `nome|E|A|Iy|v1` (`fsm.py:169`). O arquivo `fsm_cache.json` é regravado inteiro com `open(..., 'w')`, sem escrita atômica, e erros de leitura e de gravação são ignorados (`fsm.py:196-213`).

**Risco:** o usuário edita um perfil de "Meus perfis" e mantém o nome. O servidor (ou o processo do MCP) continua usando as tensões críticas local e distorcional antigas até reiniciar. O resultado da compressão e da flexão fica errado sem aviso. O arquivo corrompido só custa tempo, porque vira `{}` e o cache recomeça.

**Pergunta:** incluir A e Iy (ou as dimensões) também na chave em memória, como no disco, e gravar o arquivo de forma atômica (temporário + `os.replace`)?

**Sugestão do Redator:** sim nas duas partes. Usar a mesma chave do disco nos dois caches.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🔴 Tração na NBR 8800 ignora `ligacao` e `An0_Ag`

**Fato (🟢):** `nbr8800.resistencias` calcula NtRd = mín(A·fy/1,10; `Ct_An`·A·fu/1,35), com `Ct_An` padrão 1,0 (`nbr8800.py:213`). Os campos `ligacao` e `An0_Ag` são lidos em `comprimentos`, mas só a NBR 14762 os usa.

**Risco:** uma cantoneira laminada parafusada com `ligacao` informada é verificada como se a área líquida efetiva fosse a bruta, sem aviso. O mesmo JSON dá resultados diferentes conforme o perfil seja formado a frio ou laminado.

**Pergunta:** implementar Ct pela NBR 8800 (5.2.5, Tabela 5) a partir de `ligacao`, ou ao menos avisar quando `ligacao`/`An0_Ag` vier num perfil da NBR 8800?

**Sugestão do Redator:** primeiro o aviso, que é simples. Depois o Ct da NBR 8800 para cantoneiras e U laminados.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 `limite_flecha = 0` não desliga o ELS

**Fato (🟢):** `lim = getattr(b, 'limite_flecha', None) or LIMITES_PADRAO.get(funcao, 250)` (`verificar.py:297`). Zero é falso em Python, então cai no padrão da função.

**Risco:** baixo. O usuário que quer dispensar a flecha de uma barra precisa usar `funcao = diagonal`, o que muda também o rótulo da função no relatório.

**Pergunta:** `limite_flecha = 0` deve significar "não verificar"?

**Sugestão do Redator:** sim, trocando o `or` por um teste de `None`. Documentar na ajuda do campo.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 L laminada e T na flexão

**Fato (🟢):** a flexão de L laminada e T é simplificada (χFLT × W·fy com Me da NBR 14762) e marcada "CONFERIR" (`nbr8800.py:5-7,161-169`). No eixo fraco, a NBR 8800 passa `Lz` como `Lb` e usa `Lt` como comprimento de flambagem do outro eixo (`nbr8800.py:163,215`). A NBR 14762, no mesmo caso, usa `Ly` (`nbr14762.py:211`).

**Risco:** quando Ly ≠ Lt (por exemplo, Ky ≠ 1 ou nós travados só em um plano), o Me da cantoneira laminada no eixo fraco sai diferente do da cantoneira formada a frio com a mesma geometria.

**Pergunta:** usar `Ly` no eixo fraco também na NBR 8800? E qual referência adotar para validar a flexão de L laminada e T (AISC 360 F9/F10, por exemplo)?

**Sugestão do Redator:** alinhar com a NBR 14762 (usar `Ly`) e validar contra 2 exemplos do AISC 360 antes de tirar o "CONFERIR".

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.
