# Calculadora de Ligações e Detalhamento Automático de Soldas, Questões em Aberto

> Unit `ligacoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

As correções 1 (ligação longa) e 2 (edição da NBR 8800) já foram decididas. Estão em `tasks.md` (T-08 e T-09) e não se repetem aqui.

## Q-01 🟡 `avisos` globais sempre vazio

**Fato (🟢):** `ligacoes_soldadas` cria `avisos_g = []` (`detalhamento.py:368`) e devolve esse valor em `avisos` (`detalhamento.py:595`). Nada é acrescentado à lista.

**Risco:** baixo. Um consumidor que leia só `avisos` acha que não há problema. Os avisos reais ficam em `nos[].avisos` e `ligacoes[].avisos`.

**Pergunta:** remover o campo, ou preenchê-lo com um resumo (ex. "N ligações não atendem", "N banzos passam de 100 % com a excentricidade")?

**Sugestão do Redator:** preencher com o resumo. Assim a interface mostra um alerta sem percorrer todas as ligações.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Nó `emenda + apoio` sem barras soldadas some da saída

**Fato (🟢):** um nó sem soldadas só é registrado se `par and tipo == 'emenda'` (`detalhamento.py:407-410`). Se o nó também tem apoio, `tipo` já virou `emenda + apoio` (`detalhamento.py:404-405`), e o nó é descartado com os dois avisos (emenda e placa de base).

**Risco:** o usuário não vê o aviso de emenda nem o de placa de base nesse nó.

**Pergunta:** registrar todo nó com aviso, mesmo sem soldadas (testar `tipo.startswith('emenda')` ou `av` não vazio)?

**Sugestão do Redator:** registrar sempre que houver aviso.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 Aço do gusset fora da API

**Fato (🟢):** `ligacoes_soldadas` aceita `fy_gusset` e `fu_gusset` (`detalhamento.py:334`). `api_ligacoes_auto` e `api_lista_material` não os repassam (`servidor.py:592-595,617-620`). Na prática, a chapa usa sempre o aço do banzo.

**Risco:** chapa de aço diferente do banzo (ex. chapa ASTM A36 com banzo ZAR 345) verificada com o fy errado. Pode ficar contra a segurança.

**Pergunta:** expor `fy_gusset` e `fu_gusset` (ou um nome de aço do modelo) na API, no MCP e na interface?

**Sugestão do Redator:** sim, por nome de material do modelo.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Placa de base: conferir σc,Rd e atrito

**Fato (🟢):** σc,Rd = mín(0,85·fck/(1,4·1,4)·√(A2/A1); 1,7·fck/1,96) e atrito = μ·N/1,4 (`ligacoes.py:160,173`). O próprio código marca "confira" nos dois pontos (`ligacoes.py:40,173`).

**Risco:** o coeficiente γn = 1,4 e o divisor 1,4 do atrito podem não coincidir com o texto da NBR 8800:2024 6.6.5 e 6.7.

**Pergunta:** conferir contra o texto da 2024 e ajustar, ou manter como pré-dimensionamento com o aviso atual?

**Sugestão do Redator:** conferir junto com as correções 1 e 2, que já exigem abrir a 8800:2024.

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.

## Q-05 🟡 Nome de parafuso desconhecido aceito em silêncio

**Fato (🟢):** um `parafuso` fora da tabela usa `fub` informado ou 415 MPa, sem alta resistência e com qualificação (`ligacoes.py:56`). Não há aviso.

**Risco:** um erro de digitação (ex. "A325") calcula como parafuso comum de 415 MPa. O resultado fica a favor da segurança no fub, mas usa 0,45 em vez de 0,56 sem avisar.

**Pergunta:** gerar erro ou aviso quando o nome não existe?

**Sugestão do Redator:** aviso quando o nome não existe e não há `fub`; erro só se nenhum dos dois for válido.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-06 🟡 Texto da fórmula de rasgamento com s = 0 (NBR 14762)

**Fato (🟢):** o cálculo usa `min(e, s − d/2 if s else e)` (`ligacoes.py:78`). A fórmula impressa usa `min(e, s − d/2)` (`ligacoes.py:80`): com s = 0 mostra um valor negativo, mas o Rd está certo.

**Risco:** só de apresentação no memorial.

**Pergunta:** usar no texto o mesmo valor do cálculo?

**Sugestão do Redator:** sim.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
