# Calculadora de Ligações e Detalhamento Automático de Soldas, Design Técnico

> Unit `ligacoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `ligacoes.py` (entrada em kN, mm, MPa)

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `parafusos` | `(p)`: `norma, d, n, planos, rosca_no_plano, parafuso \| fub, t, fu, e, s, Fv, Ft` | `{verificacoes, avisos, Ab_mm2, fub}` | `d` e `t` obrigatórios `ligacoes.py:47` |
| `solda_filete` | `(p)`: `norma, w, L, fw \| eletrodo, t, fu, fy, F, direcao` | `{verificacoes, avisos, tef_mm}` | `w`, `L`, `t` obrigatórios `ligacoes.py:112` |
| `placa_base` | `(p)`: `N, d, bf, B, Lp, fy, fck, A2_A1, V, mu` | `{verificacoes, avisos, tp_min_mm, l_max_mm, m, n, n1}` | `N`, `d`, `bf`, `B`, `Lp` obrigatórios `ligacoes.py:150` |
| `calcular` | `(tipo, p)` | resultado + `tipo`, `razao_max` | `ValueError` para tipo inválido `ligacoes.py:178` |

Item de `verificacoes`: `{nome, Sd, Rd, razao, formula}` (kN, ou MPa na pressão do concreto). 🟢

### `detalhamento.py` (modelo em kN e m; saída em kN e mm)

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `topologia` | `(m)` | `(P, nos)`; `nos[nid] = {bs, d, par, banzo, soldadas, cdir}` | `detalhamento.py:153` |
| `recuos` | `(m)` | `{bid: [r_i, r_f]}` mm | `detalhamento.py:73` |
| `angulos_corte` | `(m)` | `{bid: [θ_i, θ_f]}` graus | `detalhamento.py:201` |
| `papel_barras` | `(m)` | `{bid: 'P'\|'B'\|'M'\|'D'}` | `detalhamento.py:213` |
| `chapa_gusset` | `(gn, t)` | `{no, t, area_mm2, kg, dims_mm, contorno, verificacoes, razao, avisos}` | `detalhamento.py:281` |
| `ligacoes_soldadas` | `(m, env, barras=None, eletrodo='E70XX', w=None, padronizar=True, an=None, combos=None, dim=None, gussets=None, t_gusset=3.0, fy_gusset=None, fu_gusset=None)` | dict (abaixo) | não altera `m` `detalhamento.py:333` |
| `texto` | `(r)` | `list[str]` | `detalhamento.py:598` |

`env` = `r['ev']['barras']`: por barra, `{N, Vy, Vz, My, Mz}` como `[mín, ..., máx]` (índices 0 e 2). 🟢 `detalhamento.py:143-150`

Saída de `ligacoes_soldadas` 🟢 `detalhamento.py:588-595`:
- `nos[]`: `{no, tipo, banzo, gusset, sugerir_gusset, barras[], avisos[]}`.
- `ligacoes[]`: `{no, barra, perfil, banzo, banzo_id, gusset, theta, h0, hb, cos, tb, F, comb, M_plano, Nt, Nc, N, V, Nmin, Nmax, t, fy, fu, norma, w, l_nec, l_disp, status, tipo, l, L_total, razao, sobreposicao_mm?, d_gusset?, avisos[]}`. Status ∈ {`ok`, `nao atende`, `nao cabe`, `verificar`, `sem dados`}.
- `tipos[]`: `{tipo, perfil, banzo, w, l, cordoes, n, F_max, razao, norma, t, verificacoes, avisos, nos[]}`.
- `excentricidades[]`: `{no, barras[2], folga_concentrica, g_min, e, dN, M, comb, banzos[]}`.
- `banzos[]`: `{barra, perfil, M, no, comb, eixo?, MRd?, razao?, delta?, razao_e?}`.
- `chapas[]`, `t_gusset`, `eletrodo`, `padronizado`, `resumo{n_nos, n_ligacoes, n_tipos, n_detalhes_sem_padronizar, solda_m, metal_depositado_kg, solda_m_por_perna, n_problemas, n_chapas, chapas_kg}`, `avisos` (sempre `[]`).

### Fachadas HTTP / MCP 🟢

| Rota / ferramenta | Entrada | Saída |
|-------------------|---------|-------|
| `/api/ligacao`, MCP `ligacao` | `{tipo, params}` | resultado de `calcular` |
| `/api/ligacoes_auto` | `{barras, eletrodo, w, padronizar, gussets, t_gusset}` | resultado de `ligacoes_soldadas` + `texto` + `csv` |
| `/api/lista_material` | `op.solda = true \| {eletrodo, w, padronizar, gussets, t_gusset}` | lista com a solda (spec em `saidas`) |

CSV: colunas `no; barra; perfil; banzo; theta_graus; tipo; F_kN; w_mm; cordoes; l_mm; L_total_mm; uso_pct; status; avisos` (avisos unidos por ` | `; floats com vírgula). 🟢 `servidor.py:597-603`

## Fluxo Principal

### `parafusos` 🟢 `ligacoes.py:47-109`
1. Lê os parâmetros com os padrões; busca fub, alta resistência e qualificação na tabela.
2. Ab = π·d²/4; esforços por parafuso e plano.
3. NBR 14762: corte, tração (se Ft), aviso t > 4,75, esmagamento, rasgamento, interação (se Ft e Fv), avisos de e e s.
4. NBR 8800: corte (0,45/0,56), tração (se Ft), contato com furo + 2 mm, interação quadrática, aviso de s.

### `solda_filete` 🟢 `ligacoes.py:112-147`
1. tef = 0,7·w; fw do eletrodo ou informado.
2. NBR 14762: metal-base (normal, ou paralelo por L/t); metal da solda se t > 2,5 mm.
3. NBR 8800: metal da solda; metal-base por escoamento ao corte; avisos de perna mínima e L < 4w.

### `placa_base` 🟢 `ligacoes.py:150-175`
1. A2/A1 limitado; σc,Rd e σSd.
2. m, n, n', l_max, tp,min.
3. Verificação da pressão; atrito se V ≠ 0; aviso C1.

### `ligacoes_soldadas` 🟢 `detalhamento.py:333-595`
1. Seleção, conjunto de gussets, `topologia`, dados das barras (eixos locais, extensão, norma, área, fy/fu em MPa).
2. Combinações locais e barras locais (VLOC), quando há análise.
3. Para cada nó com 2+ barras:
   1. Classifica (RN-33); trata gusset (plano, barras do plano, fora do plano).
   2. Aplica a seleção; trata apoio; nó sem soldadas → só registra se `emenda`.
   3. Referência: banzo, ou gusset virtual (`ext = (0, 0, t_g)`, NBR 8800, aço do banzo ou informado).
   4. Para cada barra soldada: θ, h0, hb, plano barra-banzo; esforço (envoltória ou por combinação); t, fy, fu, norma, perna; `l_nec`; avisos e status.
   5. Folga entre vizinhas do mesmo lado; excentricidade; ΔN0; M no banzo; sobreposição.
   6. Registra o nó; guarda os dados do gusset.
4. Acréscimo η + M/MRd por banzo.
5. Padronização S1, S2...
6. Chapas (`chapa_gusset`).
7. Por ligação: l adotado, `L_total`, razão final, `nao cabe`; remove vetores internos (`u`, `a`, `npl`).
8. Resumo.

### `topologia` 🟢 `detalhamento.py:153-198`
1. Coordenadas; barras que chegam em cada nó; direções unitárias saindo do nó.
2. Para cada par (i, j) com d_i·d_j ≤ −cos 3°: chave (oblíquas no nó, oblíquas nas outras pontas, menor área). Fica a maior chave.
3. Sem par: banzo = maior área.

### `chapa_gusset` 🟢 `detalhamento.py:281-330`
1. Ligações com hb; base (e1, e2) no plano; direções 2D.
2. Para cada barra: d_i pelas vizinhas a menos de 90°; l (adotado, necessário ou 40 mm); 4 cantos da região soldada; Whitmore.
3. Casco convexo, área (fórmula do laço), dimensões, kg, avisos.

## Fluxos Alternativos

- **Barra sem esforço ou perfil sem geometria:** status `sem dados`; fica fora das folgas (falta h0, hb ou tb). 🟢 `detalhamento.py:444-448,490`
- **Barra perpendicular ao plano (u ≈ 0):** fora do cálculo de folga (‖u‖ ≤ 0,5). 🟢 `detalhamento.py:490`
- **Barras em lados opostos do banzo:** sem verificação de folga entre elas. 🟢 `detalhamento.py:494-495`
- **Ângulos degenerados (sen ≈ 0):** par ignorado na folga. 🟢 `detalhamento.py:501-502`
- **Gusset com todas as barras colineares:** ignorado, com aviso. 🟢 `detalhamento.py:389-390`
- **Gusset sem barras com geometria:** chapa vazia com aviso "sem barras com geometria". 🟢 `detalhamento.py:288-290`
- **Sem análise (`an`/`combos`):** envoltória conservadora para F, Nt/Nc e ΔN0. 🟢 `detalhamento.py:453,469-470,515-516`
- **Banzo sem `dim` ou com erro:** item de `banzos` sem `razao_e`. 🟢 `detalhamento.py:538-539`
- **MRd indisponível (chave ausente):** sem acréscimo. 🟢 `detalhamento.py:542-545`
- **Parafusos com s = 0:** contato e rasgamento usam só a borda. O texto da fórmula da NBR 14762 ainda imprime mín(e; −d/2). 🟢 `ligacoes.py:78-80,98` (ver Q-06)

## Dependências

- `calcmetal.elemento.eixos_locais`. 🟢
- `calcmetal.dimensionamento.comum.norma_da_secao`. 🟢
- `calcmetal.analise.Analise` (`resultado(c).esforcos(bid, 3)`, `combos_locais`, `barras_locais`). 🟢
- Resultados do dimensionamento (`dim[bid]`: `razao`, `MyRd{...}.MRd`, `R.MzRd.MRd`, `erro`). 🟢
- `Secao.geometria` (linha média com `pts` e `t`), `Secao.A`. 🟢
- `numpy`, `math`. 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Treliças soldadas, gusset só quando o usuário pede | `detalhamento.py:340-342,384-386` (ADR-016) | 🟢 |
| Banzo contínuo pelo par colinear com mais diagonais (terça não corta o banzo) | `detalhamento.py:179-191` | 🟢 |
| Detalhamento reaproveita a calculadora (`solda_filete`) | `detalhamento.py:116-119` | 🟢 |
| Norma da solda pelo tipo de seção (14762 se uma é formada a frio) | `detalhamento.py:451` (ADR-004) | 🟢 |
| 2 cordões, momento no plano como binário com braço hb | `detalhamento.py:454-465` | 🟢 |
| Folga mínima t1 + t2 (CIDECT), excentricidade convertida em momento no banzo | `detalhamento.py:489-528` | 🟢 |
| Padronização pelo maior l do grupo | `detalhamento.py:550-561` | 🟢 |
| Geometria estimada com eixos concorrentes no nó, sem detalhe real de corte | `detalhamento.py:19` | 🟢 |
| Placa de base só C1, com aviso fixo | `ligacoes.py:150-175` | 🟢 |
| Parafusos NBR 8800 com 0,45/0,56 (2024) fixo | `ligacoes.py:91` | 🟢 / 🔴 (correção 2) |

## Estado Interno

- Nenhum estado de módulo. `cache_esf` vive só dentro de uma chamada de `ligacoes_soldadas`. 🟢 `detalhamento.py:352`
- `ligacoes_soldadas` não altera o modelo. 🟢
- `chapa_gusset` grava `d_gusset` no dict da ligação recebido. 🟢 `detalhamento.py:307`

## Observabilidade

Sem logs. Avisos por verificação, por ligação e por nó; `texto(r)` e CSV para o usuário. 🟢

## Riscos e Lacunas

- 🔴 Ligação longa sem redução de Fv (correção 1). Ver `tasks.md` T-08.
- 🔴 Edição da NBR 8800 fixa nos parafusos (correção 2). Ver `tasks.md` T-09.
- 🟢 `avisos` globais sempre vazio (Q-01). [Revisor 2026-11-30]
- 🟡 Nó `emenda + apoio` sem barras soldadas some da saída (Q-02).
- 🟡 Aço do gusset não configurável pelo servidor nem pelo MCP (Q-03).
- 🟡 Placa de base: fórmula de σc,Rd e atrito marcados "confira" no código (Q-04).
- 🟡 Nome de parafuso desconhecido aceito em silêncio (Q-05).
- 🟡 Texto da fórmula de rasgamento com s = 0 (Q-06).
- 🟡 Flexão fora do plano não entra no cordão, só no aviso.
- 🟡 Excentricidade estimada pelos eixos do modelo, sem o corte real das peças.
