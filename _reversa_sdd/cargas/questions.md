# Cargas de Área e Cargas Móveis, Questões em Aberto

> Unit `cargas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🟡 Receptora escolhida por id e descartada sem aviso

**Fato (🟢):** com `receptoras: {"barras": [...]}`, só ficam as barras que já são candidatas (pontas no plano e meio dentro do contorno). Uma barra pedida que não passa no filtro, ou que nem existe, some sem aviso (`paineis.py:135-137`). O mesmo vale para `camada`.

**Risco:** o usuário escolhe 5 terças, uma está 3 cm fora do plano (acima da tolerância de 2 cm); a carga dela vai para as vizinhas (faixas maiores) e a terça fica descarregada. Se a área continuar coberta, nem o aviso de 2 % aparece.

**Pergunta:** avisar em `avisos_paineis` quando uma barra pedida por id não for usada (e dizer o motivo: fora do plano, fora do contorno, inexistente)?

**Sugestão do Redator:** sim.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Painel côncavo vira o casco convexo

**Fato (🟢):** o contorno é sempre o casco convexo dos nós (`paineis.py:111`). Um painel em L recebe carga também no "vazio" do L.

**Risco:** carga a mais (a favor da segurança na estrutura, mas errada na distribuição). Em 1 direção só aparece o aviso de área se as receptoras não cobrirem o casco; em 2 direções, nenhum aviso.

**Pergunta:** manter o casco (e documentar "um painel por retângulo") ou aceitar polígonos côncavos pela ordem dos nós do JSON?

**Sugestão do Redator:** manter o casco e avisar quando algum nó do painel ficar no interior do casco (sinal de que o usuário quis um polígono côncavo).

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 Distribuição em 2 direções sem conferência

**Fato (🟢):** `_distribuir_2d` devolve `avisos` sempre vazio e `ignoradas = []` (`paineis.py:325-368`). A resultante é conservada pela construção (peso = área / nº de pontos), mas não se confere se cada parte do painel tem uma viga "razoável" por perto.

**Risco:** laje com uma viga faltando no contorno manda a carga daquele lado para a viga mais próxima, mesmo longe, sem aviso.

**Pergunta:** avisar quando a distância de algum ponto à receptora mais próxima passar de um limite (ex.: metade do menor lado do painel), ou quando um lado do contorno não tiver receptora?

**Sugestão do Redator:** avisar quando um lado do contorno não tiver barra receptora sobre ele.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Colisão de nomes de caso das cargas móveis

**Fato (🟢):**
- O nome do caso é `"<nome>@<s0:+.2f>"` (`moveis.py:94`). Com `passo` < 0,005 m, duas posições caem no mesmo nome e as cargas somam no mesmo caso.
- Duas cargas móveis com o mesmo `nome` (ou um `nome` igual ao de um caso já existente) também misturam cargas.

**Risco:** baixo (passo tão pequeno não é usual), mas o efeito é carga dobrada sem aviso.

**Pergunta:** recusar `nome` repetido e impor passo mínimo de 0,01 m (ou usar mais casas no nome)?

**Sugestão do Redator:** sim para as duas, com `ValueError` claro.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
