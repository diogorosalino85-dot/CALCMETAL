# Vento (NBR 6123:2023), Design Técnico

> Unit `vento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### Funções públicas

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `ErroVento` | `Exception` | — | erro de dados do vento `vento.py:69` |
| `s1_talude` | `(z, d, theta)` | float ≥ 1,0 | item 5.2-b, ponto B `vento.py:73` |
| `classe_por_dimensao` | `(maior: float)` | `'A'`/`'B'`/`'C'` | `vento.py:152` |
| `s2` | `(z, categoria, classe)` | float | categoria e classe em qualquer caixa `vento.py:156` |
| `pressao_dinamica` | `(V0, z, categoria='IV', classe='B', S1=1.0, grupo=3)` | `(q kN/m², Vk m/s, S2, S3)` | `vento.py:165` |
| `cpe_paredes` | `(h, a, b)` | `{A1B1, A2B2, C, D, A, B, C1D1, C2D2, medio}` | Tabela 6 `vento.py:180` |
| `cpe_telhado` | `(h, b, theta)` | `{EF, GH, EG, FH}` | Tabela 7 `vento.py:195` |
| `cpe_uma_agua` | `(theta)` | `{90H, 90L, 45H, 45L, 0a, 0b, -45H, -45L, -90H, -90L}` | Tabela 8 `vento.py:317` |
| `cpe_medio_telhado` | `(h, b, theta)` | float ou `None` | envoltória Tabela 7 `vento.py:330` |
| `identificar_barras` | `(m: Modelo, tol=0.02)` | `(barras: dict, b, h, avisos: list)` | só para o assistente `vento.py:94` |
| `papel_auto` | `(n: array 3)` | `'parede'`/`'telhado'` | `vento.py:362` |
| `aplicar_portico` | `(m: Modelo, cfg: dict)` | `(casos: dict, info: dict)` | **muta** `m` (cargas de barra) `vento.py:209` |
| `aplicar_paineis` | `(m, cfg, paineis: list[dict], camadas=None)` | `(casos, info)` | **muta** `m` `vento.py:367` |
| `memoria` / `relatorio` | `(info)` | `list[str]` | `relatorio is memoria` `vento.py:761,768` |
| `memoria_dados` | `(info)` | dict serializável | `vento.py:937` |

`casos` = `{nome: {"natureza": "variavel", "categoria": "vento", "grupo": "vento", "local"?: true}}`, pronto para `m.acoes`. 🟢

### Formato no JSON do modelo 🟢

Modo pórtico (`vento.py:212-216`):
```json
"vento": {
  "V0": 35, "S1": 1.0, "categoria": "IV", "classe": "auto", "grupo_S3": 3,
  "a": 30, "b": 15, "h": 6, "z": 7.5, "largura_influencia": 5,
  "zona": "intermediaria", "cpi": [0, -0.3],
  "barras": {"parede_esq": [1], "parede_dir": [2], "telhado_esq": [3, 4], "telhado_dir": [5, 6]},
  "cpe_paredes": {"A": 0.8}, "cpe_telhado": {},
  "assistente": {"topografia": "plano", "uf": "RJ"}
}
```
Modo painéis (`vento.py:368-371`):
```json
"vento": {
  "modo": "paineis", "V0": 40, "categoria": "III", "grupo_S3": 3, "cpi": [0, -0.3],
  "zona": "intermediaria", "papeis": {"1": "parede", "5": "telhado", "9": "nenhum"},
  "a": null, "b": null, "h": null, "z": null, "cpe_medio": true, "cpe_uma_agua": null
}
```
`assistente` é guardado só para a memória (topografia, dados do talude, estado). 🟢 `vento.py:583`

### `info` (gravado em `m.info_vento`) 🟢

| Campo | Pórtico | Painéis | Conteúdo |
|-------|---------|---------|----------|
| `q`, `Vk`, `S2`, `S3`, `classe`, `z`, `theta`, `a`, `b`, `h` | ✔ | ✔ | valores usados |
| `cpe_paredes`, `cpe_telhado` | ✔ | ✔ | já com as substituições do JSON |
| `entrada` | ✔ | ✔ | `_entrada(cfg)`: V0, S1, categoria, classe, grupo, cpi, zona, assistente, `cpe_*_usr` |
| `ext`, `z_auto` | ✔ | ✔ | zona de extremidade; z calculado |
| `Linf`, `memoria`, `cargas_barras` | ✔ | `Linf=0`, `memoria=[]` | `memoria` = `[(nome, cpi, (cpe_pe, cpe_pd, cpe_te, cpe_td))]`; `cargas_barras` = `[(nome, regiao, bid, cpe, cpi, [qx,qy,qz])]` |
| `modo` | — | `'paineis'` | ausente = pórtico |
| `eixo_a`, `uma_agua`, `cpe_uma_agua`, `tab8`, `centro`, `z0`, `h_auto` | — | ✔ | |
| `por_caso` | — | ✔ | `[{nome, cpi, local?, paineis: [{id, nome, papel, situacao, cpe, p, area, total, variavel}]}]` |
| `local`, `barras_locais` | — | ✔ | `{q, y_telhado, d_paredes, cpe_medio_telhado, cpe_medio_paredes}` ou `None`; lista ordenada de barras |
| `paineis_geo` | — | ✔ | `[{id, nome, papel, area, inclinacao, contorno}]` |

## Fluxo Principal

### Seleção do modo 🟢 `arquivo.py:85-92`
1. Depois dos painéis de carga e de `m.acoes` do JSON, se existe `vento`:
2. `modo == "paineis"` → `aplicar_paineis(m, vento, paineis, camadas)` (camadas = `{id_barra: camada}`); senão `aplicar_portico(m, vento)`.
3. `m.acoes.update(casos)`; `m.info_vento = info`. Exceção (`ErroVento`, `KeyError`) interrompe a leitura.

### `aplicar_portico` 🟢 `vento.py:209-276`
1. Lê a, b, h (troca se a < b). Junta as barras de `barras`; valida existência.
2. z = `z` informado ou maior cota das barras; classe automática por max(a, b, z).
3. `pressao_dinamica` → q, Vk, S2, S3.
4. `cpe_paredes(h, a, b)` + substituições; θ = média das inclinações do telhado; `cpe_telhado(h, b, θ)` + substituições.
5. Escolhe lateral (A1B1/A2B2) e longitudinal do telhado (EG/FH) pela zona; monta as 3 situações.
6. Para cada Cpi e situação: para cada região e barra, `qv = (Cpe − Cpi) · q · Linf · n_interna`; `m.carga_barra(nome, bid, qv, sistema='global')` (uniforme).
7. Registra o caso e a memória; devolve `(casos, info)`.

### `_normal_interna` 🟢 `vento.py:279-289`
- Parede: (+1, 0, 0) se o meio da barra está à esquerda do centro do vão (x de todos os nós), senão (−1, 0, 0).
- Telhado: d = direção da barra no plano XZ; n = (dz, 0, −dx); se nz ≥ 0, inverte (normal para baixo).

### `aplicar_paineis` 🟢 `vento.py:367-518`
1. Para cada painel: geometria (`paineis.geometria`) e contorno 3D; papel por `papeis` ou `papel_auto`; guarda os com papel.
2. Extensões: z0 (menor cota do modelo), caixa XY dos contornos, h e z automáticos; a, b, h, z do cfg prevalecem; valida b, h > 0.
3. `eixo_a` = X se Lx ≥ Ly. Classe, q, `cpe_paredes`, zona, centro = (meio X, meio Y, z0 + h/2).
4. Águas: descida horizontal (normal projetada) e inclinação; `uma_agua`; θ médio; `cpe_telhado`; `cpe_uma_agua`; linha da Tabela 8; `z_meio` = cota média do telhado.
5. Para cada direção w: classifica cada painel (RN-25 a RN-28) → `(p, g, papel, situacao, cpe)`; acumula o Cpe do painel em `env` para a envoltória.
6. Para cada Cpi: `_aplicar_coefs` com q.
7. Se `cpe_medio`: q_loc (classe A); faixas d e y; cpe médio do telhado; por painel, Cpe = função de borda sobre a envoltória; para cada Cpi, `_aplicar_coefs` com q_loc, acumulando as receptoras em `barras_locais`.
8. Monta `info` e devolve.

### `_aplicar_coefs` 🟢 `vento.py:537-561`
1. Para cada painel: Cpe número → carga `{caso, valor: (Cpe − Cpi)·q, direcao: 'dentro', centro}`; Cpe função → `{..., valor: 1.0, funcao: P ↦ (Cpe(P) − Cpi)·q}`.
2. `paineis.distribuir(m, painel_com_essa_carga, camadas)` → cargas trapezoidais nas receptoras; `m.carga_barra(caso, barra, qi, qf, 'global', a, b)`.
3. Se pedido, acumula as receptoras. Linha da memória: p = valor (ou total/área se função), Cpe = p/q + Cpi, área, total, `variavel`.

### Memória em texto 🟢 `vento.py:745-899`
1. `_cab`: dados de entrada (V0, categoria, classe, grupo, a, b, h, z, θ, zona).
2. `_mem_pressao`: S1 (por topografia), S2 com parâmetros e z usado, classe, S3 com descrição do grupo, Vk, q em N/m² e kN/m².
3. `_mem_tab6`, `_mem_tab7` ou `_mem_tab8`: linha h/b, linhas da tabela, fator de interpolação, valores adotados (`*` = do usuário).
4. Pórtico: Cpe por situação, Cpi, tabela de cargas por região (`w = Ce·q·L`), cargas por barra agrupadas por (caso, região, qx, qz).
5. Painéis: lista de painéis, regra por painel, Cpi, tabela por painel (`~` = valor médio de Cpe variável), seção VLOC (S2 classe A, faixas, cpe médios, barras), nota de distribuição.
6. Linha final "CONFERIR coeficientes... com as Tabelas ... da NBR 6123:2023".

### Assistente 🟢 `servidor.py:174-263`
1. Pórtico: modelo sem `vento` → `identificar_barras` → completa barras, b, h; z só se informado.
2. Sem pilares e sem h e z do usuário → `{pendente}`; h ≤ 0 → `{pendente}`.
3. S1 pela topografia (`plano` 1,0; `vale` 0,9; `talude` `s1_talude` com z_talude padrão = maior cota do modelo, arredondado a 3 casas).
4. Lê o modelo com o vento e devolve cfg, info resumido, casos com cargas por barra, detecção, avisos, `memoria` e `memoria_dados`.
5. Painéis: sem painéis → `{pendente}`; papel automático e inclinação por painel; lê com `gerar_combinacoes: false`; devolve `por_caso` e as memórias.

## Fluxos Alternativos

- **h/b > 6:** `ErroVento` em `_faixa_hb`, em qualquer modo (inclusive na memória). 🟢 `vento.py:177`
- **θ fora da tabela:** usa a linha extrema (Tabela 7: 0–60°; Tabela 8: 5–30°). A memória avisa "theta fora da tabela". 🟢 `vento.py:199,320,704-705,723-724`
- **Pórtico sem barras de telhado:** θ = 0; só paredes recebem vento. 🟢 `vento.py:246-247`
- **Painéis sem telhado:** h = maior cota − z0; `uma_agua = False`; θ = 0. 🟢 `vento.py:387,416-417`
- **Telhado plano (descida nula) em duas águas:** tratado como paralelo à cumeeira (EG/FH). 🟢 `vento.py:466`
- **`cpe_uma_agua` informado:** Tabela 8 ignorada; memória diz "a Tabela 8 NAO foi usada". 🟢 `vento.py:456-457,731-733`
- **Cpe médio do telhado não tabelado:** usa a envoltória das 4 direções. 🟢 `vento.py:496-497`
- **Categoria, classe ou `grupo_S3` fora das tabelas:** `KeyError` sem mensagem própria. 🟢 `vento.py:157-158,168` [Revisor 2026-11-30: 🟡→🟢] (Q-04)
- **Valores repetidos em `cpi`:** o mesmo nome de caso recebe as cargas duas vezes (somadas). 🟢 `vento.py:261-271,474-477` [Revisor 2026-11-30: 🟡→🟢] (Q-04)
- **`info` antigo sem `entrada`:** memória resumida; `memoria_dados` → `{}`. 🟢 `vento.py:763-764,939-940`

## Dependências

- `numpy` — vetores, interpolação, normais. 🟢
- `calcmetal.paineis` (`geometria`, `distribuir`) — geometria dos painéis e distribuição às barras (unit `cargas`). 🟢 `vento.py:355-359,539`
- `calcmetal.modelo.Modelo.carga_barra` — grava as cargas distribuídas (unit `modelo-e-arquivo`). 🟢
- Consumidores: `arquivo.de_dict`, `acoes.gerar` (pelo `grupo`), `analise` (`local`, `barras_locais`), `detalhamento.py:351`, `servidor.py` (assistente, relatório, `vento_dados`), `web/vento.js` e `web/memoria_vento.js`. 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Dois modos (pórtico e painéis) e VLOC só nos painéis | `vento.py:209,367,479-508` (ADR-008) | 🟢 |
| Edição de referência NBR 6123:2023 (S3 renumerado, cat. V, Tabelas 6–8 conferidas) | `vento.py:1-24,38-43` (ADR-007) | 🟢 |
| Todos os ventos num grupo exclusivo | `vento.py:271,477,505` (ADR-006) | 🟢 |
| Pressão positiva = para dentro; carga no sistema global | `vento.py:268-269,543-548` | 🟢 |
| Cpe como função do ponto (Tabela 8 por metade, faixas VLOC) distribuída pelos painéis | `vento.py:429-434,526-534,542-545` (ADR-009) | 🟢 |
| VLOC com classe A e S3 cheio (a favor da segurança) | `vento.py:482-483` | 🟢 |
| Nomes `TAB4`/`TAB5` da edição de 1988 mantidos, comentários com a numeração de 2023 | `vento.py:45,55` | 🟢 |
| `relatorio` mantido como alias de `memoria` para chamadores antigos | `vento.py:768` | 🟢 |
| Exigir alturas reais em modelo sem pilares | `servidor.py:196-201` (RN-VEN-06) | 🟢 |

## Estado Interno

Sem estado de módulo: tabelas são constantes. Cada chamada de `aplicar_*` acrescenta cargas ao `Modelo` recebido e devolve `info`, que `arquivo.de_dict` guarda em `m.info_vento` (vive com o modelo; recriado a cada leitura). 🟢

## Observabilidade

Sem logs. A rastreabilidade é a memória de cálculo (texto e dados), exibida no assistente, no relatório e no `_resultado.txt`. Avisos de `identificar_barras` voltam ao assistente. 🟢 `vento.py:564-567`, `servidor.py:222-225,368`

## Riscos e Lacunas

- 🟡 Pórtico: z para S2 é a cota absoluta, sem descontar a base (Q-01).
- 🟡 Tabela 8 aplicada sem conferir h/b < 2 (Q-02).
- 🔴 Larguras das faixas VLOC tiradas das figuras de 1988, a conferir com as de 2023 (RN-VEN-08, Q-03).
- 🟡 Entradas fora das tabelas dão `KeyError`; `cpi` repetido soma cargas (Q-04).
- 🟡 Modo pórtico sem VLOC: terças e travessas de pórtico plano não recebem sucção de borda (RN-VEN-07, aceito no ADR-008).
- 🟢 Correção 18 decidida e não implementada: memória e relatório ainda não trazem o aviso de conferir V0 no mapa (Figura 1 da 2023 = mapa de 1988; checar Emenda). Ver `tasks.md` T-13.
