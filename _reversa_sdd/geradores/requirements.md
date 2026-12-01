# Geradores Paramétricos: Galpão e Treliça

> Unit `geradores` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

A unit cria modelos prontos a partir de poucos parâmetros:
- **`galpao(p)`**: pórtico transversal de galpão em duas águas, no plano XZ, com cargas de telha e sobrecarga e, opcionalmente, o bloco de vento. 🟢 `geradores.py:7-59`
- **`trelica(p)`**: treliça plana biapoiada (Pratt, Howe ou Warren; banzos paralelos, uma água ou duas águas), no plano XZ, com cargas no banzo superior. 🟢 `geradores.py:89-220`

As duas funções são puras: recebem um dicionário e devolvem o **JSON do modelo CalcMetal** (o mesmo formato de `arquivo.de_dict`). Não criam `Modelo`, não calculam e não gravam nada. 🟢

Usuários: diálogos "Novo galpão" e "Nova treliça" da interface web (`POST /api/gerar`) e as ferramentas MCP `gerar_galpao` e `gerar_trelica`. 🟢

## Responsabilidades

- Gerar nós, barras, apoios e comprimentos de flambagem do pórtico de galpão. 🟢 `geradores.py:14-38`
- Gerar as cargas `TELHA` e `SC` do galpão, com a sobrecarga em projeção horizontal por padrão. 🟢 `geradores.py:39-50`
- Gerar o bloco `vento` do galpão quando pedido. 🟢 `geradores.py:51-58`
- Validar os parâmetros da treliça. 🟢 `geradores.py:110-115`
- Gerar a geometria da treliça para as três formas e os três tipos. 🟢 `geradores.py:116-192`
- Definir o travamento fora do plano do banzo inferior a partir dos nós marcados. 🟢 `geradores.py:67-86,164-172`
- Gerar as cargas `CP`, `SC` e `V` da treliça. 🟢 `geradores.py:193-208`
- Montar a descrição automática do modelo. 🟢 `geradores.py:42,209-217`

## Regras de Negócio

### Galpão: geometria
- RN-01: padrões: vão 10 m, pé-direito 5 m, altura da cumeeira 0,5 m **acima do beiral**, espaçamento 5 m, comprimento 30 m, base `engaste`, pilar `CA 250 x 85 x 25 x 3`, viga `Ue 250 x 85 x 25 x 3`, aço `ZAR-250`, telha 0,12 kN/m², sobrecarga 0,25 kN/m², 2 divisões por água, travamento 2,5 m (pilar) e 1,25 m (viga). 🟢 `geradores.py:14-17,28,31-33,39`
- RN-02: `divisoes_viga` vale no mínimo 1 (`max(1, int(...))`). 🟢 `geradores.py:16`
- RN-03: nós 1 (x = 0) e 2 (x = vão) na base, com apoio = `base`. Nós da viga a partir do id 3: 2·nd + 1 pontos de x = 0 a x = vão, com z = h + hc·(1 − |x − v/2| / (v/2)), arredondados a 6 casas. 🟢 `geradores.py:18-26`
- RN-04: barra 1 = pilar esquerdo (1 → 3); barra 2 = pilar direito (2 → último nó da viga); barras 3 em diante = segmentos da viga (`funcao: 'viga'`), sem rótulas. As nd primeiras são a água esquerda, as nd seguintes a direita. 🟢 `geradores.py:31-38`
- RN-05: Lz = Lt = Lb = `trav_pilar` nos pilares e = `trav_viga` nas vigas. Cada viga recebe sua própria cópia do dicionário. 🟢 `geradores.py:28-37`
- RN-06: totais: 2 + 2·nd barras e 2 + 2·nd + 1 nós. 🟢 `test_galpao_gera_e_calcula`

### Galpão: cargas e ações
- RN-07: `TELHA`: q = −telha·espaçamento (kN/m) em Z global, em todas as vigas, por metro de barra inclinada (o peso existe na área inclinada). 🟢 `geradores.py:45`
- RN-08: `SC`: q = −sobrecarga·espaçamento·f em Z global, com f = cos θ se `sc_area` = `projecao` (padrão) e f = 1 se `sc_area` começar com "inc" (`inclinada`). cos θ = (v/2) / √((v/2)² + hc²). Base: NBR 8800 Anexo B (sobrecarga em projeção horizontal). 🟢 `geradores.py:41,46,62-64`
- RN-09: ações: `PP` permanente/metálica, `TELHA` permanente/industrializados, `SC` variável/cobertura. `peso_proprio: 'PP'`, `material_padrao` = aço, `gerar_combinacoes: true`. 🟢 `geradores.py:42-50`

### Galpão: vento
- RN-10: só quando `p.vento` é verdadeiro (dicionário não vazio). Padrões: V0 35, S1 1,0, categoria `IV`, `classe: 'auto'`, grupo_S3 3, zona `intermediaria`, cpi `[0.2, -0.3]`. 🟢 `geradores.py:51-57`
- RN-11: a = máx(comprimento, vão), b = mín(comprimento, vão), h = pé-direito, largura_influencia = espaçamento. 🟢 `geradores.py:55-56`
- RN-12: mapa de barras: `parede_esq: [1]`, `parede_dir: [2]`, `telhado_esq` e `telhado_dir` = vigas de cada água. 🟢 `geradores.py:58`

### Treliça: parâmetros e validação
- RN-13: padrões: tipo `Pratt`, forma `Banzos paralelos`, vão 12 m, altura 1,2 m, altura_alta 2,0 m, lado_alto `direita`, 8 painéis, banzos `Ue 100 x 50 x 17 x 2`, diagonal e montante `U 75 x 40 x 2`, aço `ZAR-250`, carga_perm 0,6 kN/m, sobrecarga 1,25 kN/m, sucção 0, lig_banzos e lig_alma 0. 🟢 `geradores.py:103-109,143-146,193`
- RN-14: `tipo` passa por `capitalize()`. Forma: contém "uma" → uma água; contém "duas" → duas águas; senão banzos paralelos. `lado_alto` diferente de "esquerda" = direita. 🟢 `geradores.py:103-109`
- RN-15: em banzos paralelos, `altura_alta` é ignorada (h2 = h). 🟢 `geradores.py:108`
- RN-16: `ValueError` se: vão ≤ 0 ou painéis < 2; altura < 0, h2 ≤ 0, ou altura ≤ 0 em banzos paralelos; forma inclinada com h2 ≤ altura. 🟢 `geradores.py:110-115`
- RN-17: número de painéis ímpar soma 1: sempre há nó no meio do vão. 🟢 `geradores.py:116`

### Treliça: geometria
- RN-18: dx = vão/n. Banzo inferior: nós 1..n+1 em z = 0. 🟢 `geradores.py:117,128-131`
- RN-19: altura do banzo superior no painel i: z = h + (h2 − h)·t, com t = 1 − |i − n/2|/(n/2) (duas águas), i/n (uma água, alto à direita), 1 − i/n (alto à esquerda), 0 (paralelos). 🟢 `geradores.py:119-126`
- RN-20: ponto do banzo superior com z < 10⁻⁶ reaproveita o nó do banzo inferior (ponta triangular). 🟢 `geradores.py:133-137`
- RN-21: apoios: nó 1 `[1,1,1,1,0,0]`; nó n+1 `[0,1,1,0,0,0]` (móvel em X); demais `livre`. 🟢 `geradores.py:129`

### Treliça: barras
- RN-22: ordem dos ids: banzo inferior, banzo superior, montantes, diagonais. 🟢 `geradores.py:171-192`
- RN-23: banzos: `funcao: 'viga'`, sem rótulas. Banzo superior: Lz = Lt = Lb = comprimento real do segmento (travado pelas terças em todos os nós). 🟢 `geradores.py:161-163,173-174`
- RN-24: banzo inferior: travado fora do plano só nos apoios (0 e n) e nos nós de `trav_banzo_inf`. Lz = Lt = Lb de cada barra = soma dos comprimentos do trecho entre os dois nós travados que a contêm. Vazio = só os apoios (Lb = vão em banzo reto). 🟢 `geradores.py:164-172` (decisão do usuário 2026-11-29, correção 7)
- RN-25: `trav_banzo_inf` aceita número, lista, ou texto separado por espaço ou `;`, com vírgula decimal. Valor não numérico, não inteiro ou fora de 0..n → `ValueError` com mensagem explicativa. 🟢 `geradores.py:67-86`
- RN-26: banzos recebem `flambagem.a = lig_banzos` se > 0. 🟢 `geradores.py:163,170`
- RN-27: montantes: Pratt e Howe em todos os nós de altura não nula; Warren só em i = 0 e n, e também em i = 1 / n − 1 quando a ponta é triangular. Nó de altura nula não tem montante. 🟢 `geradores.py:176-181`
- RN-28: diagonais puladas no painel da ponta triangular. "Esquerda" = i < n // 2. Pratt: esquerda sup(i) → inf(i+1), direita inf(i) → sup(i+1) (tracionadas sob gravidade). Howe: o espelho. Warren: alternadas, começando inf(0) → sup(1). 🟢 `geradores.py:182-192`
- RN-29: montantes e diagonais: `funcao: 'diagonal'`, `lib_i = lib_f = 'rotula'` e `flambagem: {a: lig_alma}` se lig_alma > 0. Cada barra recebe sua própria cópia (`copy.deepcopy`). 🟢 `geradores.py:147-149,181,192`

### Treliça: cargas e ações
- RN-30: `CP`: q = −carga_perm (kN/m) em Z global nas barras do banzo superior, por metro de barra. 🟢 `geradores.py:194`
- RN-31: `SC`: q = −sobrecarga·f por barra do banzo superior, f = |Δx|/L (cos θ) em `projecao` (padrão) ou 1 em `inclinada`. Barras com a mesma intensidade (arredondada a 4 casas) ficam numa só carga. 🟢 `geradores.py:195-202`
- RN-32: `V` (só se succao_vento ≠ 0): q = +|succao| em Z global no banzo superior, ação variável/vento, grupo `vento`. Vertical, não normal ao banzo (aproximação documentada). 🟢 `geradores.py:206-208`
- RN-33: ações `PP`, `CP` (permanente/industrializados), `SC` (variável/cobertura); `gerar_combinacoes: true`. 🟢 `geradores.py:203-205,220`
- RN-34: descrição conforme a forma (tipo, vão, alturas, painéis), acrescida de "; banzo inf. travado so nos apoios" ou "; banzo inf. travado nos paineis …". 🟢 `geradores.py:209-217`

## Requisitos Funcionais

- RF-01: gerar o JSON de um pórtico de galpão em duas águas a partir de parâmetros opcionais. 🟢
- RF-02: gerar o JSON de uma treliça Pratt, Howe ou Warren, em três formas, a partir de parâmetros opcionais. 🟢
- RF-03: permitir escolher a área de referência da sobrecarga (`projecao` ou `inclinada`). 🟢
- RF-04: permitir marcar nós travados do banzo inferior da treliça. 🟢
- RF-05: permitir informar o espaçamento das ligações de perfis compostos (2L, 2LF, 2U, 2RED). 🟢
- RF-06: o modelo gerado deve ser aceito por `arquivo.de_dict` e calculável. 🟢 testes

## Requisitos Não Funcionais

- RNF-01: funções puras, sem estado nem E/S; podem ser chamadas em paralelo pelas threads do servidor. 🟢
- RNF-02: unidades kN e m; cargas distribuídas em kN/m; telha e sobrecarga do galpão em kN/m². 🟢

## Critérios de Aceitação

```gherkin
Cenário: galpão com sobrecarga em projeção
  Dado galpao({'vao': 12, 'pe_direito': 6, 'divisoes_viga': 3, 'vento': {'V0': 35}})
  Quando o modelo é carregado e o caso SC é analisado
  Então há 8 barras e 9 nós
  E a soma das reações verticais de SC é 0,25·5·12 = 15 kN

Cenário: galpão com sobrecarga inclinada
  Dado galpao({'vao': 12, 'pe_direito': 6, 'divisoes_viga': 3, 'sc_area': 'inclinada'})
  Quando o caso SC é analisado
  Então a soma das reações vale 15·√(1 + (0,5/6)²)

Cenário: treliça em equilíbrio
  Dado trelica({'tipo': T, 'vao': 12, 'altura': 1.2, 'paineis': 8}) com T em Pratt, Howe, Warren
  Quando o caso SC é analisado
  Então a soma das reações é 1,25·12 = 15 kN
  E o banzo inferior no meio do vão está tracionado

Cenário: treliça duas águas com sobrecarga em projeção
  Dado trelica({'forma': 'Duas aguas', 'vao': 12, 'altura': 0.5, 'altura_alta': 2, 'sobrecarga': 1.25})
  Quando o caso SC é analisado
  Então a soma das reações é 1,25·12 = 15 kN

Cenário: banzo inferior travado só nos apoios (padrão)
  Dado trelica({'vao': 12, 'altura': 1.2, 'paineis': 8})
  Então as 8 barras do banzo inferior têm Lz = Lb = 12 m
  E as do banzo superior têm Lz = 1,5 m
  E a descrição contém "so nos apoios"

Cenário: banzo inferior com nós marcados
  Dado trav_banzo_inf = "2 4 6" (ou "2;4;6", [2,4,6], ["2","4","6"])
  Então todas as barras do banzo inferior têm Lz = 3 m
  E com trav_banzo_inf = 3, Lt = 4,5 m nas 3 primeiras e 7,5 m nas 5 seguintes

Cenário: nó travado inválido
  Dado trav_banzo_inf em "9", "2.5", "x" ou "-1" com 8 painéis
  Quando trelica é chamada
  Então ocorre ValueError

Cenário: parâmetros inválidos da treliça
  Dado vão ≤ 0, ou painéis < 2, ou forma inclinada com altura_alta ≤ altura
  Quando trelica é chamada
  Então ocorre ValueError

Cenário: perfis compostos
  Dado lig_banzos 0,6 e lig_alma 0,4
  Então banzos têm flambagem.a = 0,6 e diagonais/montantes a = 0,4, rotulados
  E alterar o dicionário de uma diagonal não altera outra
  E sem esses parâmetros nenhuma barra tem a chave 'a'
```

## Prioridade (MoSCoW)

| Item | Prioridade | Motivo |
|---|---|---|
| `trelica` (geometria, travamento, cargas) | Must | Produto principal do usuário (treliças de formados a frio); interface e MCP |
| `galpao` (geometria e cargas) | Must | Interface e MCP; testado |
| Bloco `vento` do galpão | Should | Opcional; o vento também pode ser configurado depois |
| `sc_area` = `inclinada` | Could | Alternativa ao padrão normativo |
| Caso `V` simplificado da treliça | Could | Aproximação; o vento real vem dos painéis de carga |

## Rastreabilidade de Código

| Arquivo | Função / Trecho | Cobertura |
|---|---|---|
| `calcmetal/geradores.py` | `galpao` (7-59) | 🟢 |
| `calcmetal/geradores.py` | `_cos_sc` (62-64) | 🟢 |
| `calcmetal/geradores.py` | `_nos_travados` (67-86) | 🟢 |
| `calcmetal/geradores.py` | `trelica` (89-220) | 🟢 |
| `servidor.py` | `/api/gerar` (882-884) | 🟢 |
| `mcp_calcmetal.py` | `t_gerar_galpao`, `t_gerar_trelica` (284-297), esquemas (748-760) | 🟢 |
| `web/app.js` | diálogos de galpão e treliça (≈1783-1847) | 🟢 |
| `tests/test_geradores.py` | 7 testes (15 casos com parametrização) | 🟢 |
