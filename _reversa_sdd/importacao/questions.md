# Importação do mCalcLSF, Questões em Aberto

> Unit `importacao` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

Já resolvidos pela correção 21 (2026-11-30) e não repetidos aqui: carga trapezoidal (agora `q`/`qf`), molas sem conversão (agora ×`KGF`), sinal das cargas (confirmado igual). O achado I7 (caixa do nome do aço) não tem efeito: `materiais.material()` também ignora caixa.

## Q-01 🔴 Códigos de direção 7 e 8 das cargas distribuídas

**Fato (🟢):** os dois são importados como vertical global com o mesmo valor. Em barra inclinada sai aviso. Qualquer outro código é descartado com aviso.

**Lacuna:** não se sabe se um deles é "por comprimento real" e o outro "por projeção horizontal". Em barra inclinada com ângulo θ, a carga em projeção lida como comprimento real fica maior que a real por 1/cos θ (cerca de 10% a 25°).

**Pergunta:** gerar no mCalcLSF um `.lsf` de teste com uma barra inclinada, uma carga de cada código, e comparar as reações?

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.

## Q-02 🟡 Associação por posição (perfil ↔ barra, nó ↔ índice)

**Fato (🟢):** o perfil da k-ésima barra é o k-ésimo nome em `LSF2Dimensionamento` (passo 14). Os índices `ni/nf` das barras são posições na lista de pontos, não ids de entidade.

**Risco:** se o mCalcLSF gravar as listas em ordens diferentes (por exemplo, depois de apagar e recriar barras), os perfis ficam trocados sem aviso.

**Pergunta:** importar um projeto em que barras foram apagadas e conferir os perfis contra o mCalcLSF? Alternativa: comparar a contagem de perfis com a de barras e avisar quando diferir.

**Sugestão do Redator:** aviso quando `len(perfis) != len(barras)` (custo baixo).

**Status:** decidido em 2026-11-30: implementar o aviso quando `len(perfis) != len(barras)`. ✅ Implementado em 2026-11-30 (`ferramentas/importar_lsf.py`, testes em `tests/test_importar_lsf.py`).

## Q-03 🟡 Combinações e cargas concentradas sem teste

**Fato (🟢):** o layout de `LSF2Combinacoes` (`[?, ncomb, ?, nestados, …]`) e os índices de força/momento de `CConcentrada` (`v[4..6]`, `v[8..10]`) foram inferidos. Não há teste que cubra nenhum dos dois.

**Risco:** momento ou combinação lidos do campo errado em um projeto que use recursos ainda não vistos.

**Pergunta:** usar um `.lsf` real com momento concentrado e combinações para criar um teste de regressão?

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.

## Q-04 🟡 Aviso repetido de barra inclinada e de molas

**Fato (🟢):** o aviso de código 7/8 sai uma vez **por carga**, e o de molas uma vez **por nó**. Num telhado com muitas barras inclinadas e várias hipóteses, a lista de avisos fica longa e esconde avisos únicos (perfil não reconhecido, aço).

**Sugestão do Redator:** agrupar em um aviso com a lista de barras/nós.

**Status:** decidido em 2026-11-30: agrupar em um aviso de barras inclinadas e um de molas, cada um com a lista. ✅ Implementado em 2026-11-30 (`ferramentas/importar_lsf.py`, testes em `tests/test_importar_lsf.py`).

## Q-05 🟡 Alteração do importador exige reiniciar o servidor

**Fato (🟢):** `/api/importar_lsf` faz `import importar_lsf` (fica no cache) e acrescenta `ferramentas` a `sys.path` a cada chamada. A recarga automática do motor não inclui o módulo.

**Risco:** baixo; só para quem edita o importador com a interface aberta.

**Status:** registrado; sem ação sugerida.
