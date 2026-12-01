# Otimização de Perfis e Calculadora de Capacidade, Design Técnico

> Unit `otimizacao` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `otimizar.py`

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `analisar` | `(m)` | `(an: Analise, elu: list, els: list)` | `elu` pode conter variantes de 2ª ordem `otimizar.py:17` |
| `razao_total` | `(r: dict)` | float | `otimizar.py:29` |
| `familia` | `(nome)` | str | 1ª palavra do nome `otimizar.py:37` |
| `candidatos_da_familia` | `(nome, lista, sec0=None)` | `list[str]` | ordenada por peso `otimizar.py:50` |
| `_prefiltro` | `(an, elu, ids, s, mat)` | bool | True = vale verificar `otimizar.py:71` |
| `otimizar` | `(m, lista, limite=1.0, por_barra=False, barras=None, max_iter=5, progresso=None)` | dict resumo | **muta** `m` (`barras[].secao`, `secoes`) `otimizar.py:89` |

### `capacidade.py`

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `_viga` | `(L, vinc, EI, q=0, P=0, a=None, ne=60)` | `(x, M, V, w)` arrays | `capacidade.py:35` |
| `_segmentos` | `(L, pos)` | `[(s0, s1)]` | ignora posições fora de (0, L) `capacidade.py:72` |
| `_comp_flamb` | `(L, vinc, pos)` | float | `capacidade.py:78` |
| `capacidade` | `(sec, mat, L, vinculo='biapoiada', tipo='q', eixo='forte', a=None, N_fixo=0, q_fixo=0, trav_lateral=None, trav_plano=None, lateral_torcao=True, aplicacao='centro', gama=1.4, peso_proprio=True, lim_flecha=250, ne=60, memoria=True, beta=0, unidade='kN')` | dict | `capacidade.py:91` |
| `curva` | `(sec, mat, vinculo, frac_lateral, frac_plano, Lmin=0.5, Lmax=12, passo=0.5, a_frac=None, **kw)` | `[{L, elu, els, max}]` | `capacidade.py:290` |

Saída de `capacidade`: `{norma, perfil, kg_m, unidade, max, governa, elu, elu_calculo, crit_elu, x_elu, els, flecha_lim, Ly, Lz, Lt, Cb[], segmentos[], Ne_y, Ne_z, beta, NcRd, modo_c, NtRd, MyRd[], modo_My[], MzRd, VzRd, VyRd, pp, memoria?}`. Unidades internas: kN, m. 🟢 `capacidade.py:220-228`

### Fachadas HTTP / MCP 🟢

| Rota / ferramenta | Entrada | Saída |
|-------------------|---------|-------|
| `api_otimizar` | `modelo, por_barra, barras, limite` | `{modelo, trocas, sem_solucao, iteracoes, convergiu, peso_antes (kgf), peso_depois (kgf)}` |
| `t_otimizar_perfis` (MCP) | idem | idem (via `api_otimizar`) |
| `api_capacidade` | `{perfil, aco, L, vinculo, tipo, eixo, beta, a, N_fixo, q_fixo, trav_lateral, trav_plano, lateral_torcao, aplicacao, gama, peso_proprio, lim_flecha, unidade, comparar[], curva{ativa, Lmin, Lmax, passo}}` | `{resultados: [capacidade + curva, ...]}` |

Atenção: no servidor, `lim_flecha` ausente vira 0 (sem ELS), diferente do padrão 250 da função. 🟢 `servidor.py:553`

## Fluxo Principal

### `otimizar` 🟢 `otimizar.py:89-174`
1. Seleção e grupos (por `secao` ou por id); guarda os perfis originais da seleção.
2. Candidatos por grupo (`candidatos_da_familia` com a seção do modelo como `sec0`).
3. Peso antes (todas as barras).
4. Análise e dimensionamento originais → `dim0`, `rz0`.
5. Laço (até `max_iter`):
   1. Rodada > 1: refaz `analisar` e `dimensionar`; calcula `grau_nos`.
   2. Para cada grupo: pula se rodada > 1 e taxa ≤ limite; `p_min` = peso atual (rodada > 1) ou −1; percorre os candidatos: pula peso ≤ `p_min` ou reprovado no pré-filtro; `verificar_barra(sec=s)` em todas as barras do grupo; primeiro com pior taxa ≤ limite é a escolha.
   3. Sem escolha → `sem_solucao` e mais pesado; com escolha → sai de `sem_solucao`.
   4. Escolha diferente do atual → aplica (registra a seção em `m.secoes`), `mudou`, `progresso`.
6. Análise e dimensionamento finais; peso depois.
7. "Nunca piora" (RN-11) → restaura os originais, `dim0`, `rz0`, `sem = {}`.
8. Monta `trocas` (todos os grupos) e acrescenta a `sem_solucao` os grupos com taxa > limite.

### `capacidade` 🟢 `capacidade.py:91-229`
1. Valida L e vínculo; norma pela seção (`nbr14762` ou `nbr8800`).
2. β (ou `eixo`), cos/sen com zero numérico; posição padrão de P.
3. Ly, Lz, Lt; `R = resistencias(sec, mat, comp)` com Lb = Lz.
4. Trechos entre travamentos laterais: fator de altura; Lb e Lt por trecho; resistência do trecho (reaproveita R quando iguais).
5. Esforços unitários (`_viga` para q = 1 e, se `P`, para P = 1); trecho de cada ponto.
6. Cb por trecho (diagrama do tipo de carga; balanço 1,0); `MyRd` por trecho = `_flex_y(Cb)`.
7. Ne,y e Ne,z.
8. `esforcos(λ)` (RN-22, RN-23) e `razao(λ)` (RN-24).
9. Bisseção (RN-25); critério e posição determinantes em 0,999999·λ.
10. ELS (RN-26); resultado e `governa` (RN-27).
11. Memória (opcional).

### `_viga` 🟢 `capacidade.py:35-69`
1. Malha uniforme + nó em `a`; rigidez de viga 4 × 4 por elemento; carga distribuída consistente.
2. P no nó mais próximo de `a`.
3. Vínculos por GDL fixo; resolve o sistema reduzido.
4. Forças de extremidade por elemento → M e V nos nós; w = deslocamentos verticais.

## Fluxos Alternativos

- **Modelo sem combinações:** ELU = todos os casos; ELS vazia. 🟢 `otimizar.py:20`
- **Candidato com nome inválido:** ignorado. 🟢 `otimizar.py:62-65`
- **Lista sem perfis da família:** só o atual concorre. 🟢 `otimizar.py:56`
- **Atingiu 5 rodadas com trocas:** `convergiu = false`; resultado da última rodada (sujeito à regra "nunca piora"). 🟢 `otimizar.py:123,173`
- **Calculadora com `tracao`:** sem B1; ELS só se houver peso próprio. 🟢 `capacidade.py:156,165-166,205`
- **Peso próprio sozinho reprova:** λ_ELU = 0; critério de razão(0). 🟢 `capacidade.py:184-186,201`
- **Flecha unitária nula:** λ_ELS = None (ELS não governa). 🟢 `capacidade.py:214`
- **Vão da curva com erro numérico:** omitido. 🟢 `capacidade.py:300-301`

## Dependências

- `calcmetal.analise.Analise` (`preparar_segunda_ordem`, `resultado`). 🟢
- `calcmetal.dimensionamento.verificar` (`verificar_barra`, `grau_nos`, `dimensionar`). 🟢
- `calcmetal.dimensionamento.nbr14762` / `nbr8800` (`resistencias`, `verificar_ponto`, `_flex_y`), `comum` (`norma_da_secao`, `cb`). 🟢
- `calcmetal.secoes` (`por_nome`, `peso`, `tipo`). 🟢
- `numpy`. 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Otimização monotônica, por família, que nunca piora | `otimizar.py:120-166` (ADR-017) | 🟢 |
| Agrupamento padrão pelo perfil original (fabricação) | `otimizar.py:5-6,100` | 🟢 |
| Prévia de `verificar_barra(sec=...)` com esforços atuais + análise refeita por rodada | `otimizar.py:6-7,127,142` | 🟢 |
| Pré-filtro por interação linear com escoamento (1,7 para laminados) | `otimizar.py:71-86` | 🟢 |
| Calculadora com as mesmas rotinas de resistência do dimensionamento | `capacidade.py:22-23,102,120` (ADR-004) | 🟢 |
| B1 por plano com Cm = 1 (a favor da segurança), sem B2 | `capacidade.py:149-170` | 🟢 |
| Carga desestabilizante por fator sobre Lb (1,2; balanço 1,4) | `capacidade.py:29-31,123-125` (ADR-015; correções 3 e 4 decididas) | 🟢 / 🔴 |
| γg = 1,25 fixo na calculadora | `capacidade.py:32` | 🟢 |

## Estado Interno

- `_SEC` (módulo `otimizar`): dict nome → `Secao`, sem invalidação, vida do processo. 🟢 `otimizar.py:41`
- `otimizar` altera `m.barras[].secao` e acrescenta seções em `m.secoes`. 🟢
- `capacidade` não tem estado. 🟢

## Observabilidade

`progresso(msg)` opcional ("rodada N: grupo -> perfil"). A calculadora produz a memória em texto. Sem logs. 🟢 `otimizar.py:154-155`

## Riscos e Lacunas

- 🟡 Grupo com perfil mais pesado que passa depois da reanálise continua em `sem_solucao` (Q-01).
- 🟡 Cache `_SEC` não relê perfis do usuário editados durante a sessão (Q-02).
- 🟡 Após a 1ª rodada o perfil só sobe: não volta a um mais leve quando a redistribuição permitiria (ADR-017).
- 🟡 Só troca dentro da família (Ue não vira U).
- 🔴 Fator de altura da carga desestabilizante: 1,4 no balanço está contra a segurança; correções 3 e 4 decididas (ajuste de Cb de Helwig/AISC e citação da fonte na memória). Ver `tasks.md` T-09.
- 🟡 Código morto em `capacidade.py:129-130` (recalcula o mesmo Lb).
- 🟡 Servidor: `lim_flecha` ausente → 0 (sem ELS), diferente do padrão 250 da função (Q-03).
- 🟡 Calculadora sem testes automatizados (Q-04).
