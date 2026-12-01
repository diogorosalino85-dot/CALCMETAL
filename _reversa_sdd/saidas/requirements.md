# Saídas: Relatório de Cálculo, Lista de Material e DXF

> Unit `saidas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

A unit transforma o modelo calculado em entregáveis:
- **Relatório de cálculo** (`calcular.executar` e o CLI `calcular.py`): análise, 2ª ordem, envoltórias, deslocamentos e dimensionamento, em texto e CSV. É o núcleo usado também pelo servidor HTTP e pelo MCP. 🟢
- **Lista de material** (`lista_material.lista`): peças físicas, marcas, plano de corte em barras comerciais, chapas, conjuntos de fabricação e solda. 🟢
- **Exportação DXF** (`dxf.exportar`): desenho R12 ASCII das barras, com camadas, textos e cor pela taxa de utilização. 🟢

## Responsabilidades

- Rodar a análise, a 2ª ordem e o dimensionamento e montar o relatório em texto. 🟢 `calcular.py:41-248`
- Gravar os arquivos do CLI ao lado do modelo (`_resultado.txt` e quatro CSV). 🟢 `calcular.py:101-103,240,261`
- Agrupar barras em peças físicas (banzo contínuo = uma peça) e calcular o comprimento de corte. 🟢 `lista_material.py:63-112,148-155`
- Atribuir marcas de fabricação (B1, P1, M1, D1...). 🟢 `lista_material.py:115-132`
- Montar o plano de corte por perfil e aço, com limite inferior e indicação de ótimo. 🟢 `lista_material.py:34-60,159-204`
- Agrupar chapas de ligação e conjuntos de fabricação (treliças T1, T2...). 🟢 `lista_material.py:234-366`
- Exportar a lista em texto e CSV. 🟢 `lista_material.py:369-440`
- Gerar o DXF R12 das barras. 🟢 `dxf.py:25-83`

## Regras de Negócio

### Relatório: execução
- RN-01: `executar(m, nome, base=None, detalhado=False)`. Sem `base`, nada é gravado em disco. 🟢 `calcular.py:41-43`
- RN-02: erro na montagem da análise (`ErroAnalise`, `ErroAcoes`, `ErroVento`, `ValueError`) → `{'erro': str}` sem texto. 🟢 `calcular.py:44-47`
- RN-03: combinações ELU = as do tipo `ELU` (tipo ausente conta como ELU); sem nenhuma, usa todos os casos. ELS = combinações cujo tipo começa com `ELS`; sem nenhuma, usa as ELU. 🟢 `calcular.py:120-123`
- RN-04: sem combinações ELS próprias, o título vira "DESLOCAMENTOS - SEM COMBINACOES ELS: usando as N combinacoes ELU (flechas conservadoras)". 🟢 `calcular.py:172-175`
- RN-05: a 2ª ordem é ligada por padrão (`opcoes_analise.segunda_ordem`, padrão `true`), com imperfeições (padrão `true`) e redução de rigidez (padrão `auto`). 🟢 `calcular.py:126-130`
- RN-06: erro na 2ª ordem → `{'erro': 'Analise de 2a ordem: ...', 'texto': <relatório parcial>}`. 🟢 `calcular.py:131-133`
- RN-07: classe de deslocabilidade pelo B2 máximo: pequena ≤ 1,10 < média ≤ 1,40 < grande. 🟢 code-analysis `saidas` item 8
- RN-08: o dimensionamento usa as combinações ELU e, para o ELS, só combinações ELS próprias. Sem elas, o ELS do dimensionamento recebe lista vazia. 🟢 `calcular.py:189`
- RN-09: uma barra passa se ELU ≤ 100 % **e** ELS ≤ 100 % (quando houver ELS). Barra com erro conta como falha. 🟢 `calcular.py:196-204`
- RN-10: `--detalhado` acrescenta as reações por combinação. 🟢 code-analysis `saidas` item 12
- RN-11: unidades do relatório: kN, m, kN·m; deslocamentos em mm; pesos em kg. 🟢 code-analysis `saidas` item 1
- RN-12: CSV com separador `;` e codificação UTF-8 com BOM (`utf-8-sig`). 🟢 `calcular.py:101-103,240,261`
- RN-13: o peso total do relatório usa o comprimento entre nós. 🟢 code-analysis `saidas`

### Lista de material: peças e marcas
- RN-14: com `unir_banzos` (padrão), barras do par colinear de um banzo contínuo, com mesmo perfil e mesmo aço, viram uma peça (union-find). 🟢 `lista_material.py:76-80`
- RN-15: a cadeia é percorrida de ponta a ponta quando tem exatamente 2 pontas. Ângulo de corte e recuo vêm da 1ª e da última barra. Sem 2 pontas (peça isolada usa os recuos da barra), o corte fica 90°/90°. 🟢 `lista_material.py:90-107`
- RN-16: papel da peça: `P` se contém pilar; senão `B` se contém banzo; senão o papel da barra (`M`, `D`). 🟢 `lista_material.py:108-111`
- RN-17: comprimento de corte por `encaixe`: `eixo` = L entre nós; `topo` = L − Σr − folga_mm × (nº de pontas soldadas); `sobreposta` = L + Σr. Só contam pontas com recuo > 0. Mínimo 1 mm. Outro valor → `ValueError`. 🟢 `lista_material.py:148-155`
- RN-18: L arredondado a `agrupar_mm`. Ângulos arredondados a 1° e **ordenados**: peças espelhadas têm a mesma marca. 🟢 `lista_material.py:118-120`
- RN-19: chave da marca = (papel, perfil, aço, L, ângulos). Nome `<papel><n>`, numerado por papel na ordem B, P, M, D; dentro, por perfil e L decrescente. 🟢 `lista_material.py:122-125`
- RN-20: massa linear = `massa` da seção, ou A × 7850 kg/m³ se ausente. 🟢 `lista_material.py:30-31`

### Lista de material: plano de corte
- RN-21: agrupamento por (perfil, aço). Barra comercial Lc (padrão 6 m), serra `corte_mm` (padrão 3 mm) por peça. 🟢 `lista_material.py:135,159-160`
- RN-22: peça > Lc vira emenda: ⌊L/Lc⌋ barras inteiras + o resto no plano, se resto > serra. 🟢 `lista_material.py:171-177`
- RN-23: empacotamento decrescente em first-fit e best-fit. Fica o de menos barras; empate → o de maior sobra. 🟢 `lista_material.py:180-182`
- RN-24: limite inferior = máx(⌈Σ(L+serra)/Lc⌉; nº de peças maiores que meia barra + ⌈Σ das que não cabem na maior folga delas / Lc⌉), mais as barras inteiras das emendas. `otimo` = plano igual ao limite. 🟢 `lista_material.py:51-60,184`
- RN-25: peso de compra = nº de barras × Lc × kg/m × (1 + perda %). Aproveitamento = ΣL / (nº de barras × Lc). 🟢 `lista_material.py:187,202`
- RN-26: sobras ≥ `sobra_min_mm` (padrão 300 mm) são listadas como aproveitáveis. 🟢 `lista_material.py:190`
- RN-27: o plano sai agrupado por padrão de corte idêntico (n × cortes + sobra), em ordem decrescente de n. 🟢 `lista_material.py:192-203`

### Lista de material: chapas, conjuntos e solda
- RN-28: chapas (gussets) agrupadas por espessura e envolvente arredondada a 5 mm, marca `G<n>`. 🟢 code-analysis `saidas`
- RN-29: conjunto = componente conexa com ≥ 3 barras no mesmo plano (sem pilares). Tolerâncias: 1° na normal, 1 mm no offset. Cada barra vai para o plano com mais barras. 🟢 code-analysis `saidas`
- RN-30: conjuntos de mesma assinatura (marcas e quantidades + chapas) recebem o mesmo nome `T<n>`. Peso de içamento = perfis + chapas + solda. 🟢 code-analysis `saidas`
- RN-31: peças fora de conjuntos vão para `avulsas`. 🟢 code-analysis `saidas`
- RN-32: com `solda` (saída de `detalhamento.ligacoes_soldadas`): total geral = perfis + chapas + metal depositado; resumo da solda por perna e tipos. Sem solda, solda = 0. 🟢 `lista_material.py:219-230`

### DXF
- RN-33: formato R12 ASCII (`$ACADVER AC1009`). 🟢 `dxf.py:48`
- RN-34: vista 2D (x, z) → (X, Y) se `vista='xz'`, ou se `vista='auto'` e todos os nós têm o mesmo y. Senão, 3D. 🟢 `dxf.py:28-31`
- RN-35: coordenadas × `escala` (padrão 1000, m → mm). `$INSUNITS` = 4 (mm) se escala = 1000, senão 6 (m). 🟢 `dxf.py:49,62-63`
- RN-36: uma camada por perfil, ou pela camada do CalcMetal com `por='camada'` (se a barra não tiver camada, usa o perfil). Nome saneado: só A–Z, 0–9, `_-$`, maiúsculas, até 31 caracteres; vazio → `CALCMETAL`. Cores 1–6 em rodízio. Camadas fixas `TEXTO_PERFIS` (7) e `NOS` (8). 🟢 `dxf.py:14-16,42-53`
- RN-37: com `dim` {barra: razão}: verde (3) < 0,9 ≤ amarelo (2) ≤ 1,0 < vermelho (1). Barra fora de `dim` → cor da camada. 🟢 `dxf.py:19-22,59-61`
- RN-38: texto no meio da barra `"<id>: <perfil>"`, mais `" (<taxa>%)"` com `dim`. Ângulo no plano X-Y, virado 180° fora de (−90°, 90°]. Altura padrão = maior dimensão/150 (mín. 1 m) × escala. 🟢 `dxf.py:36-39,64-74`
- RN-39: `nos=True`: `POINT` + texto `N<id>` na camada `NOS`, altura 0,8 × a do texto. 🟢 `dxf.py:75-81`

## Requisitos Funcionais

- RF-01: CLI `python calcular.py <modelo>.json [--detalhado]` imprime o relatório e grava `_resultado.txt`, `_envoltoria.csv`, `_materiais.csv`, `_lista_material.csv`, `_dimensionamento.csv`. Código de saída 1 em erro. 🟢 `calcular.py:27-38`
- RF-02: `executar` devolve `{texto, an, elu, els, ev, es, dim, peso_total, n_ok, n_falha}`. 🟢 data-dictionary `saidas`
- RF-03: `lista(m, comprimento_barra, corte_mm, perda_pct, agrupar_mm, sobra_min_mm, solda, unir_banzos, encaixe, folga_mm)` devolve perfis, marcas, plano, chapas, conjuntos e totais. 🟢 `lista_material.py:135-231`
- RF-04: `texto(r)`, `csv_linhas(r)` e `csv_plano(r)` exportam a lista. 🟢 `lista_material.py:369-440`
- RF-05: `exportar(d, m, dim, escala, textos, nos, por, altura_texto, vista)` devolve o texto DXF. 🟢 `dxf.py:25`
- RF-06: o servidor expõe `/api/lista_material` (com solda opcional a partir do último cálculo) e `/api/dxf` (com taxas opcionais do último cálculo). 🟢 `servidor.py:607-644`
- RF-07: o MCP expõe `lista_material` e usa `executar` no `calcular`. 🟢 `mcp_calcmetal.py:626-645`

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência | Confiança |
|------|--------------------|-----------|-----------|
| Interoperabilidade | CSV abre no Excel pt-BR (`;` e BOM) | `calcular.py:101` | 🟢 |
| Interoperabilidade | DXF R12 lido por qualquer CAD | `dxf.py:48` | 🟢 |
| Determinismo | Marcas e plano estáveis para o mesmo modelo (ordenação explícita) | `lista_material.py:122-123,180` | 🟢 |
| Sem efeito colateral | `executar` sem `base` não grava arquivos; `lista` não altera o modelo | `calcular.py:41-43` | 🟢 |

## Critérios de Aceitação

```gherkin
Cenário: relatório completo pelo CLI
  Dado um modelo válido com combinações ELU e ELS
  Quando rodo "python calcular.py modelo.json"
  Então o relatório é impresso
  E os arquivos _resultado.txt, _envoltoria.csv, _materiais.csv, _lista_material.csv e _dimensionamento.csv são gravados
  E o código de saída é 0

Cenário: modelo inválido
  Dado um modelo cuja montagem gera ErroAnalise
  Quando chamo executar(m)
  Então recebo {"erro": <mensagem>} sem "texto"

Cenário: falha na 2a ordem
  Dado um modelo instável na 2a ordem
  Quando chamo executar(m)
  Então recebo "erro" iniciando por "Analise de 2a ordem"
  E "texto" com o relatório até aquele ponto

Cenário: sem combinações ELS
  Dado um modelo só com combinações ELU
  Quando chamo executar(m)
  Então a seção de deslocamentos usa as combinações ELU com o título "SEM COMBINACOES ELS"
  E o dimensionamento não calcula ELS

Cenário: banzo contínuo vira uma peça
  Dado um banzo de 3 barras colineares, mesmo perfil e aço
  Quando chamo lista(m)
  Então existe uma peça B com o comprimento somado e os cortes das pontas extremas

Cenário: peças espelhadas
  Dadas duas diagonais iguais com cortes 45°/60° e 60°/45°
  Quando chamo lista(m)
  Então as duas recebem a mesma marca D<n>

Cenário: emenda
  Dada uma peça de 14 m e Lc = 6 m
  Quando chamo lista(m)
  Então ela conta 2 barras inteiras e um resto de 2 m no plano
  E a marca tem "emenda": true

Cenário: encaixe inválido
  Quando chamo lista(m, encaixe="meio")
  Então recebo ValueError

Cenário: DXF plano com taxas
  Dado um modelo com todos os nós em y = 0 e dim {1: 0.5, 2: 1.2}
  Quando chamo exportar(d, m, dim)
  Então o DXF tem AC1009, as linhas em (x, z), a barra 1 com cor 3 e a barra 2 com cor 1
  E o texto da barra 2 termina com "(120%)"
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| `executar` e relatório (RN-01 a RN-13) | Must | Usado pelo CLI, servidor e MCP |
| Peças, marcas e plano de corte (RN-14 a RN-27) | Must | Base da compra de material |
| CSV do CLI | Should | Alternativa: texto do relatório |
| Conjuntos, chapas e solda (RN-28 a RN-32) | Should | Depende do detalhamento opcional |
| DXF (RN-33 a RN-39) | Should | Saída de desenho; há fallback manual |
| `--detalhado` (RN-10) | Could | Uso raro |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|----------------|-----------|
| `calcular.py` | `main`, `executar`, `comprimento`, `massa_linear` | 🟢 |
| `calcmetal/lista_material.py` | `lista`, `pecas_fisicas`, `_marcas`, `_empacotar`, `_limite_inferior`, `conjuntos`, `_planos_conjuntos`, `chapas_lista`, `texto`, `csv_linhas`, `csv_plano` | 🟢 |
| `calcmetal/dxf.py` | `exportar`, `_camada`, `_cor_taxa` | 🟢 |
| `servidor.py` | `api_lista_material`, `api_dxf` (fachadas) | 🟢 |
| `tests/test_detalhamento.py` | testes da lista de material | 🟢 |
