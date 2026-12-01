# Saídas: Relatório de Cálculo, Lista de Material e DXF, Design Técnico

> Unit `saidas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `calcular.py`

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `main` | `(caminho, detalhado=False)` | `int` (0 ok, 1 erro) | grava arquivos ao lado do JSON `calcular.py:27-38` |
| `executar` | `(m, nome='modelo', base=None, detalhado=False)` | dict (abaixo) | núcleo do servidor e do MCP `calcular.py:41` |
| `comprimento` | `(m, b)` | m | distância entre nós `calcular.py:18` |
| `massa_linear` | `(s)` | kg/m | `calcular.py:23` |

Retorno de `executar` 🟢: `{texto, an, elu, els, ev, es, dim, peso_total, n_ok, n_falha}`; em erro `{erro}` ou `{erro, texto}`.

### `lista_material.py` (modelo em m; saída em m, mm e kg)

| Símbolo | Assinatura | Retorno |
|---------|-----------|---------|
| `lista` | `(m, comprimento_barra=6.0, corte_mm=3.0, perda_pct=0.0, agrupar_mm=1.0, sobra_min_mm=300.0, solda=None, unir_banzos=True, encaixe='eixo', folga_mm=0.0)` | dict (data-dictionary `saidas`) |
| `pecas_fisicas` | `(m, unir_banzos=True)` | `[{barras, L, corte, recuo_mm, secao, material, papel}]` |
| `conjuntos` | `(m, fis, marcas, solda=None)` | `(conjuntos, avulsas)` |
| `chapas_lista` | `(solda)` | `[{marca, t, dims_mm, qtd, kg_un, kg, area_mm2, nos}]` |
| `texto` / `csv_linhas` / `csv_plano` | `(r)` | `list[str]` / `list[list]` / `list[list]` |

`pecas_fisicas` e `_marcas` **mutam** as peças (`L`, `marca`, `L_eixo`) durante `lista`. 🟢 `lista_material.py:118,127,151,155`

### `dxf.py`

| Símbolo | Assinatura | Retorno |
|---------|-----------|---------|
| `exportar` | `(d, m, dim=None, escala=1000.0, textos=True, nos=False, por='perfil', altura_texto=None, vista='auto')` | `str` DXF |

`d` = JSON do modelo (só para ler `barras[].camada`); `m` = `Modelo`. 🟢 `dxf.py:26,40`

### Fachadas HTTP / MCP 🟢

- `api_lista_material(modelo, op)` `servidor.py:607-630`: `op` = `comprimento_barra`, `corte_mm`, `perda_pct`, `sobra_min_mm`, `unir_banzos`, `encaixe`, `folga_mm`, `solda` (bool ou `{eletrodo, w, padronizar, gussets, t_gusset}`). Acrescenta `texto`, `csv`, `csv_plano` e, se a solda foi pedida sem cálculo prévio, `aviso_solda`. `agrupar_mm` não é exposto.
- `api_dxf(modelo, op)` `servidor.py:633-644`: `op` = `taxas`, `escala`, `textos`, `nos`, `por`, `vista`. Com `taxas`, a razão de cada barra = máx(ELU, ELS) do último cálculo. `altura_texto` não é exposto.
- `servidor.api_calcular` e `mcp_calcmetal._executar` chamam `executar` sem `base`. `servidor.py:288`, `mcp_calcmetal.py:639`

## Fluxo Principal

### `executar` 🟢 `calcular.py:41-261`
1. `Analise(m)`; erro → `{erro}`.
2. Cabeçalho, perfis, painéis, barras, materiais, lista de material, cargas móveis, memória do vento, casos, combinações.
3. Separa ELU e ELS (RN-03).
4. 2ª ordem (`preparar_segunda_ordem`) se ligada; erro → `{erro, texto}`.
5. Envoltória ELU por barra e reações; deslocamentos e flechas ELS.
6. `dimensionar(an, elu, els_próprias)`; resumo OK / NÃO PASSA e detalhe das resistências.
7. `--detalhado`: reações por combinação. Tirantes desligados.
8. Com `base`: grava os 5 arquivos.

### `lista` 🟢 `lista_material.py:135-231`
1. `pecas_fisicas` (union-find de banzos) → aplica o encaixe → `_marcas`.
2. Por (perfil, aço): separa emendas, ordena decrescente, empacota first-fit e best-fit, escolhe o melhor, calcula limite, compra e aproveitamento, agrupa padrões.
3. Peso por marca, totais, chapas, conjuntos, solda.

### `exportar` 🟢 `dxf.py:25-83`
1. Decide 2D/3D, altura do texto e camadas.
2. HEADER (`AC1009`, `$INSUNITS`) → TABLES (LAYER) → ENTITIES (LINE, TEXT, POINT) → EOF.

## Fluxos Alternativos

- Modelo sem nós: pontos = [(0, 0, 0)], tamanho mínimo 1 m para a altura do texto. 🟢 `dxf.py:36-38`
- Perfil sem peças após o agrupamento: `aproveitamento` = 1,0. 🟢 `lista_material.py:202`
- `solda` pedida no servidor sem cálculo prévio: lista sem solda + `aviso_solda`. 🟢 `servidor.py:615,625-626`
- `taxas` pedidas no DXF sem cálculo prévio: DXF sem cores. 🟢 `servidor.py:640`
- Barra com erro no dimensionamento: fora de `dim` do DXF (cor da camada). 🟢 `servidor.py:641-642`

## Dependências

- `analise` (`Analise`, `preparar_segunda_ordem`, envoltórias), `dimensionamento.verificar.dimensionar`, `vento.relatorio`. 🟢
- `ligacoes`/`detalhamento` (`topologia`, `angulos_corte`, `papel_barras`, `recuos`, `ligacoes_soldadas`). 🟢 `lista_material.py:67`
- `modelo-e-arquivo` (`carregar`, `de_dict`). 🟢
- Somente biblioteca padrão (`math`, `re`, `csv`, `os`). 🟢

## Decisões de Design Identificadas

| Decisão | Evidência | Confiança |
|---------|-----------|-----------|
| `executar` como núcleo único para CLI, HTTP e MCP | `servidor.py:288`, `mcp_calcmetal.py:639` | 🟢 |
| Duas heurísticas de empacotamento + limite inferior em vez de otimização exata | `lista_material.py:51-60,181` | 🟢 |
| Marca ignora a ordem das pontas (espelhadas iguais) | `lista_material.py:119` | 🟢 |
| DXF R12 escrito à mão, sem biblioteca | `dxf.py` inteiro | 🟢 |
| Lista de material com solda depende do estado do último cálculo no servidor | `servidor.py:613-620` | 🟢 |

## Estado Interno

Sem estado próprio. As fachadas do servidor leem `ESTADO['res']` e `ESTADO['m']` sob `TRAVA`. 🟢 `servidor.py:613-614,638-639`

## Observabilidade

Sem logs. Falhas vão em `erro` (relatório), `aviso_solda` (lista) ou exceção (`ValueError` do encaixe). 🟢

## Riscos e Lacunas

- 🟡 O servidor troca 0 pelo padrão em `corte_mm`, `sobra_min_mm`, `comprimento_barra` e `escala` (`or`). Ver Q-01.
- 🟡 Solda e taxas vêm do último cálculo, que pode ser de outro modelo. Ver Q-02.
- 🟡 Peso do relatório (eixo) ≠ peso da lista (corte) quando encaixe ≠ eixo; mensagem do CLI omite `_lista_material.csv`. Ver Q-03.
- 🟡 DXF: `$INSUNITS` não existe no R12; ângulo do texto em 3D só no plano X-Y. Ver Q-04.
- 🟡 `executar` e `dxf` sem testes automáticos próprios. Ver Q-05.
- 🟡 `agrupar_mm = 0` gera divisão por zero (não exposto na API). 🟢 `lista_material.py:118`
