# Exportador Revit → CalcMetal, Design Técnico

> Unit `exportador-revit` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Arquitetura

```
Revit (pyRevit)                         Python puro (testável)
┌──────────────────────────┐            ┌──────────────────────────────┐
│ botão "Exportar CalcMetal"│            │ revit_calcmetal.py           │
│  (extensão pyRevit, fora) │──ids──┐    │  converter(pecas, apoios,    │
└──────────────────────────┘       ▼    │            travas, ...)      │
                          revit_extrair.py ──────▶  gravar(modelo, caminho)
                          exportar(doc, ids, caminho)  └──────────┬────┘
                          coletar(doc, ids)                       ▼
                                                  exemplos/importados/*.json
                                                  (aberto no CalcMetal)
```
🟢 Sem servidor HTTP: o JSON é aberto depois pela interface do CalcMetal. Não passa por `arquivo.carregar` na exportação.

## Fluxo de `exportar(doc, ids, caminho, **opcoes)` 🟢 `revit_extrair.py:139-147`

1. `coletar(doc, ids)` → `(pecas, apoios, travas, ignorados)`.
2. `RC.converter(pecas, apoios, travas, descricao='Exportado do Revit: <doc.Title>', **opcoes)`.
3. `RC.gravar(modelo, caminho)`: JSON UTF-8, `ensure_ascii=False`, `indent=1`.
4. Retorna o resumo: `arquivo`, `pecas_revit`, `nos`, `barras`, `apoios`, `travados`, `perfis` (ordenados), `avisos`, `ignorados`.

`opcoes` repassa `tol`, `tol_apoio`, `tol_trava`, `apoio`, `aco`.

## Contrato de entrada do conversor (mm) 🟢 `revit_calcmetal.py:5-12`

| Lista | Campos |
|-------|--------|
| `pecas` | `id`, `tipo` (`viga`/`contraventamento`/`pilar`), `p1`, `p2` `[x,y,z]`, `perfil` `{familia, dims, nome}`, `secao_local` `{y:[min,max], z:[min,max], cy, cz}` ou `None` |
| `apoios` | `id`, `x:[min,max]`, `y:[min,max]`, `ztopo` |
| `travas` | `id`, `p1`, `p2` |

`secao_local` vem de `revit_extrair.secao_local`: vértices das arestas teseladas dos sólidos (`DetailLevel = Fine`) projetados em `y`/`z` locais relativos a `p1`, e centroide ponderado pelo volume. 🟢 `revit_extrair.py:51-79`

## Parâmetros de `converter` 🟢 `revit_calcmetal.py:30-32,188-189`

| Parâmetro | Padrão | Uso |
|-----------|--------|-----|
| `tol` | 20 mm | união de nós, partição, pareamento de cantoneiras, planta do pilar |
| `tol_apoio` | 60 mm | distância vertical nó ↔ topo do pilar |
| `tol_trava` | 150 mm | distância barra ↔ trava |
| `apoio` | `'deslizante'` | `'articulado'` torna todos articulados |
| `aco` | `None` | grava `material_padrao` |
| `descricao` | `'Exportado do Revit'` | campo `descricao` |

## Algoritmo de `converter` 🟢 `revit_calcmetal.py:188-291`

1. **Pares de L** (`_par_cantoneiras`): varredura O(n²); cada L procura o primeiro L seguinte com as mesmas pontas.
2. **Barras brutas:** por grupo, `_composta(g)` dá `(nome, beta)`; `ni`/`nf` via `_Nos.id` (busca linear, primeiro ponto dentro de `tol`).
3. **Partição:** para cada barra bruta, nós com `_sobre(p, a, c, tol)` não nulo, ordenados por `t`. Cada trecho guarda `parte=(i, n)` (não vai ao JSON).
4. **Apoios:** um nó por pilar (RN-REV-18). Ordem de `apoiados` = ordem dos pilares no documento.
5. **Travas:** `_dist_segmentos` (menor distância entre segmentos, com ponto mais próximo na barra); marca a ponta mais próxima.
6. **JSON de nós:** `{id, x, y, z}` em m; `apoio`; `travado: true`.
7. **JSON de barras:** `{id, ni, nf, secao}` + `beta` se ≠ 0 + `lib_i`/`lib_f`/`flambagem` se contraventamento + `revit`.
8. **Conectividade:** union-find sobre as barras; grupos sem nó apoiado geram aviso.
9. **Avisos** de compostos e de cargas; montagem da saída.

### `_composta(g)` (par de cantoneiras) 🟢 `revit_calcmetal.py:158-177`
- `b`, `t` = `dims` da primeira peça.
- Para `k ∈ {y, z}`: largura total = `max(hi) - min(lo)` das duas peças; escolhe o `k` de maior largura (empate → `y`).
- `fora(s)`: `|c_k - meio| > |centro_caixa - meio|`. Ambos fora → `2LF`; senão `2L`.
- Nome: `<tipo> <b>x<b>x<t>` + ` e<round(e,1)>` se `e > 0.5`.

### Apoio deslizante 🟢 `revit_calcmetal.py:241-249`
`dv = nf - ni` da primeira barra que toca o nó; `livre = 0 (X)` se `|dv_x| ≥ |dv_y|`, senão `1 (Y)`. Nó sem barra → livre em X.

## Saída (JSON do modelo CalcMetal) 🟢 `revit_calcmetal.py:286-291`

```json
{
  "descricao": "Exportado do Revit: <título>",
  "avisos_importacao": ["..."],
  "peso_proprio": "PP",
  "nos": [{"id": 1, "x": 0.0, "y": 0.0, "z": 0.0, "apoio": "articulado", "travado": true}],
  "barras": [{"id": 1, "ni": 1, "nf": 2, "secao": "2LF 30x30x2 e11",
              "lib_i": "rotula", "lib_f": "rotula",
              "flambagem": {"Kz": 1.0, "Kt": 1.0}, "revit": [3, 4]}],
  "cargas_barras": [], "cargas_nodais": [], "acoes": {},
  "gerar_combinacoes": true,
  "material_padrao": "<só se aco>"
}
```
`avisos_importacao` e `revit` são campos extras; o CalcMetal mostra os avisos na interface e ignora `revit` no cálculo. 🟡

## Correspondência família Revit → perfil 🟢 `revit_extrair.py:35-48`, `revit_calcmetal.py:64-82`

| Família (contém, maiúsculas) | Parâmetros do tipo (mm) | Nome CalcMetal |
|------------------------------|-------------------------|----------------|
| `ENRIJECIDO-UE` | Altura, Largura, Comprimento da aba, t | `Ue hxbxdxt` |
| `SIMPLES-U` | Altura, Largura, t | `U hxbxt` |
| `CANTONEIRA` (com `b` e `t`) | b, t | `L bxt` (par → `2LF`/`2L`) |
| `TUBULARRETANGULAR` (sem espaços) | Altura, Largura, t | `TR hxbxt` |
| outra, tipo `W…X…`/`HP…X…` | nome do tipo | `W 200 X 26.6` |
| outra | nome do tipo | nome do tipo (ou `DEFINIR`) |

`t` = `Espessura nominal da parede` ou `Espessura da parede do projeto`. Famílias de origem: ArcelorMittal (U, Ue), Gerdau (cantoneiras, catálogo W). 🟡 origem pela memória do projeto

## Interfaces

- **Agente pyRevit:** `run_query` com o workspace na pasta `ferramentas`; `import revit_extrair; revit_extrair.exportar(doc, ids, caminho)`. 🟢 memória `revit-exportador`
- **Botão:** `<extensão pyRevit do usuário>\...\Exportar CalcMetal.pushbutton\script.py` (IronPython), caminho do CalcMetal na variável `CALCMETAL`. Fora do projeto. 🟡

## Decisões de Design

| Decisão | Motivo | Confiança |
|---------|--------|-----------|
| API do Revit em vez de IFC | IFC perde eixo, perfil, conectividade e modelo analítico | 🟢 memória |
| Conversor separado do extrator | testar sem Revit | 🟢 |
| Contraventamento com `Kz = Kt = 1` | contornar o encadeamento ≤ 25° de `comprimentos_travados` | 🟢 comentário `:260-262` |
| Pilar não exportado = apoio | treliça de cobertura apoiada em pilares de concreto ou aço | 🟡 |
| 1º apoio articulado, demais deslizantes | evitar empuxo horizontal falso entre apoios | 🟡 |
| Cargas não exportadas | aplicadas no CalcMetal (painéis, vento) | 🟢 |

## Dívidas Técnicas

- 🔴 Parâmetro ausente no tipo → `None` em `dims` → `TypeError` em `_g` (Q-01).
- 🟡 Nome de perfil sem validação contra o catálogo (Q-01).
- 🟡 Direção livre do apoio deslizante pela primeira barra, só X/Y global (Q-02).
- 🟡 Trava marca a ponta da barra, não o cruzamento; qualquer peça de quadro não-concreto conta como trava (Q-03).
- 🟡 Par de cantoneiras sem conferir se as duas têm as mesmas dimensões (Q-04).
- 🟡 `revit_extrair.py` sem teste (exige Revit). O comentário do topo de `revit_calcmetal.py` lista a regra de contraventamento duas vezes (linhas 16 e 20).
