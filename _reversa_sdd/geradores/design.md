# Geradores Paramétricos: Galpão e Treliça, Design Técnico

> Unit `geradores` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `calcmetal/geradores.py` 🟢

| Função | Entrada | Saída | Erros |
|---|---|---|---|
| `galpao(p: dict) -> dict` | parâmetros opcionais (ver requirements RN-01) | JSON do modelo | nenhum próprio; `float()`/`int()` de valor inválido propaga `ValueError`/`TypeError` |
| `trelica(p: dict) -> dict` | parâmetros opcionais (RN-13) | JSON do modelo | `ValueError` (RN-16, RN-25) |
| `_cos_sc(p, cos_t) -> float` | `p.sc_area`, cosseno da barra | 1,0 ou `cos_t` | — |
| `_nos_travados(v, n) -> set[int]` | `trav_banzo_inf`, nº de painéis | posições travadas, sempre com 0 e n | `ValueError` |

### Estrutura do JSON devolvido 🟢

| Campo | galpao | trelica |
|---|---|---|
| `descricao` | `Galpao gerado: vao …, pe-direito …, porticos a cada …` | por forma + observação do travamento |
| `peso_proprio` | `PP` | `PP` |
| `material_padrao` | `aco` | `aco` |
| `nos` | `{id, x, y: 0, z, apoio?}` | idem |
| `barras` | `{id, ni, nf, secao, funcao, flambagem}` | idem + `lib_i`, `lib_f` em montantes/diagonais |
| `cargas_barras` | `{caso, barra: [ids], q: [qx, qy, qz]}` TELHA, SC | CP, SC (1 ou mais grupos), V? |
| `acoes` | PP, TELHA, SC | PP, CP, SC, V? |
| `gerar_combinacoes` | `true` | `true` |
| `vento` | se `p.vento` | — |

### Fachadas 🟢
- HTTP: `POST /api/gerar` com `{tipo: 'galpao'|'trelica', params}` → `{ok: true, modelo}`. Tipo desconhecido → `KeyError`, devolvido como erro pelo tratador geral. `servidor.py:882-884`
- MCP: `gerar_galpao` e `gerar_trelica` com `{parametros}`. Publicam o modelo na interface (`publicar(m, arq=None)`) e devolvem `_resumo(m)`. `mcp_calcmetal.py:284-297`
- Interface: diálogos "Novo galpão" e "Nova treliça". Convertem unidades da tela (`UN_TRELICA`: L = comprimento, Q = carga linear) antes de enviar; chamam `carregarModelo(r.modelo, null)` (modelo sem arquivo). `web/app.js:1783-1847`

## Fluxo Principal

### `galpao` 🟢 `geradores.py:7-59`
1. Ler parâmetros com padrões; nd = máx(1, divisoes_viga).
2. Criar nós 1 e 2 (base) e os 2·nd + 1 nós da viga (ids 3…).
3. Criar pilares (barras 1 e 2) e segmentos da viga (3…), separando água esquerda e direita.
4. cos θ = (v/2)/√((v/2)² + hc²); fator da SC por `_cos_sc`.
5. Montar cargas TELHA e SC (uma carga cada, todas as vigas), ações e flag de combinações.
6. Se `vento`, acrescentar o bloco `vento` com dimensões e mapa de barras.

### `trelica` 🟢 `geradores.py:89-220`
1. Ler tipo, forma, alturas, painéis; validar (RN-16); tornar n par.
2. Criar nós do banzo inferior (com apoios) e do banzo superior (reaproveitando nós de altura nula); guardar coordenadas em `coord`.
3. Calcular o conjunto de nós travados do banzo inferior (`_nos_travados`).
4. Criar barras do banzo inferior com Lb pelo trecho entre travados; depois banzo superior com Lb = comprimento do segmento.
5. Criar montantes (regra por tipo) e diagonais (regra por tipo e lado), rotulados.
6. Montar CP, SC agrupada pela intensidade (cos de cada barra) e, se houver sucção, V.
7. Montar descrição e devolver o dicionário.

```mermaid
flowchart TD
  A[p] --> B{valida}
  B -- erro --> X[ValueError]
  B --> C[nós banzo inf + apoios]
  C --> D[nós banzo sup, ponta triangular reusa nó]
  D --> E[_nos_travados]
  E --> F[barras banzos com flambagem]
  F --> G[montantes e diagonais rotulados]
  G --> H[CP, SC por cos θ, V?]
  H --> I[JSON do modelo]
```

## Fluxos Alternativos

- Ponta triangular (altura = 0 em forma inclinada): nó do banzo superior coincide com o inferior; sem montante nesse nó; diagonal do painel da ponta pulada; na Warren, montante extra no nó vizinho. 🟢 `geradores.py:133-137,176-184`
- `trav_banzo_inf` vazio ou `None`: só apoios travados; descrição "so nos apoios". 🟢
- Galpão sem `vento` (ou `{}`): sem bloco de vento. 🟢 `geradores.py:51-52`
- Forma uma água com `lado_alto: 'esquerda'`: t = 1 − i/n. 🟢

## Dependências

- Nenhuma dependência interna em tempo de execução (só `copy` e `re`). 🟢
- O JSON gerado depende do contrato de `arquivo.de_dict` (unit `modelo-e-arquivo`), dos nomes de perfil de `secoes`, das categorias de ação de `acoes` e do bloco `vento` da unit `vento`. 🟢

## Decisões de Design Identificadas

- Geradores devolvem dicionário, não `Modelo`: o mesmo JSON serve à interface (que carrega e permite editar antes de calcular) e ao MCP. 🟢
- Banzo superior travado em todos os nós (terças); banzo inferior só nos apoios e nós marcados. Sob sucção o banzo inferior comprime; Lb = painel superestimaria a resistência. 🟢 decisão do usuário 2026-11-29 (correção 7 do roteiro, implementada)
- Telha por área inclinada; sobrecarga por projeção horizontal (padrão), conforme NBR 8800 Anexo B e NBR 6120. 🟢 decisão do usuário 2026-11-29, implementada
- Número de painéis par para garantir nó na cumeeira e simetria das diagonais. 🟢
- Cópia profunda dos dicionários de flambagem/rótula por barra, para que editar uma barra na interface não altere outras. 🟢 teste
- Montantes recebem `funcao: 'diagonal'`: o papel `M` da lista de material vem da topologia geométrica (`detalhamento.topologia`), não da função. 🟡
- Apoio do nó 1 impede a rotação em torno de X para evitar mecanismo de torção no modelo 3D de barras planas. 🟡

## Estado Interno

Nenhum. Funções puras. 🟢

## Observabilidade

Nenhum log. A descrição do modelo registra forma, dimensões e travamento do banzo inferior. 🟢

## Riscos e Lacunas

- 🟡 `galpao` não valida parâmetros (vão ≤ 0 gera modelo). Ver `questions.md` Q-01.
- 🟡 `tipo` desconhecido na treliça vira modelo híbrido sem erro. Q-02.
- 🟡 Caso `V` da treliça vertical em Z global, sem componente horizontal em banzo inclinado. Q-03.
- 🟡 Esquemas MCP desatualizados (`sc_area`, `zona`). Q-04.
- 🟡 `h` do vento do galpão = pé-direito, não a altura da cumeeira. Q-05.
- O esquema visual da treliça em `app.js` reimplementa a geometria só para ilustração; pode divergir do gerador se um dos dois mudar. 🟡
