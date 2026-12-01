# Dicionário de Dados — CalcMetal

> Gerado pelo Reversa (Arqueólogo). Não há banco de dados: as entidades são dataclasses Python e o formato JSON do modelo.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

---

## Entidades em memória (`calcmetal/modelo.py`) 🟢

### Material
| Campo | Tipo | Obrig. | Padrão | Unidade |
|-------|------|--------|--------|---------|
| nome | str | não | `'Aco'` | — |
| E | float | não | 200e6 | kN/m² |
| G | float | não | 77e6 | kN/m² |
| gamma | float | não | 78.5 | kN/m³ |
| fy | float | não | 250e3 | kN/m² |
| fu | float | não | 400e3 | kN/m² |

### Secao
| Campo | Tipo | Obrig. | Padrão | Unidade / nota |
|-------|------|--------|--------|----------------|
| nome | str | sim | — | chave no dicionário de seções |
| A | float | sim | — | m² |
| Iy, Iz | float | sim | — | m⁴, eixos principais |
| J | float | sim | — | m⁴ torção |
| Cw | float | não | 0 | m⁶ empenamento |
| alpha | float | não | 0 | graus, giro principal × geométrico (L, Z) |
| Wy, Wz | float | não | 0 | m³ módulo elástico |
| ry, rz | float | não | 0 | m |
| y0, z0 | float | não | 0 | m, centro de cisalhamento |
| r0 | float | não | 0 | m, raio polar ao CC |
| yc, zc | float | não | 0 | m, centroide no sistema da geometria |
| massa | float | não | 0 | kg/m |
| tipo | str | não | `''` | família (Ue, U, L, W...) |
| dims | list | não | [] | m |
| fonte | str | não | `'usuario'` | origem |
| geometria | list | não | [] | contorno para desenho/FSM |
| *peso* (prop.) | float | — | — | kN/m |

### No
| Campo | Tipo | Obrig. | Padrão |
|-------|------|--------|--------|
| id | int | sim | — |
| x, y, z | float | sim | — (m) |
| apoio | Bool6 | não | LIVRE |
| molas | Vec6 | não | zeros (kN/m ou kN·m/rad) |

### Barra
| Campo | Tipo | Obrig. | Padrão | Nota |
|-------|------|--------|--------|------|
| id | int | sim | — | |
| ni, nf | int | sim | — | nós inicial/final |
| secao | str | sim | — | nome da seção |
| material | str | não | `'Aco'` | |
| beta | float | não | 0 | graus |
| lib_i, lib_f | Bool6 | não | LIVRE | liberações (N, Vy, Vz, T, My, Mz) |
| dim | dict | não | {} | parâmetros de flambagem (JSON `flambagem`) |
| funcao | str? | não | None | função ELS |
| limite_flecha | float? | não | None | ex. 250 → L/250 |
| so_tracao | bool | não | False | tirante |

### CargaNodal / CargaDistribuida / CargaPontual
| Entidade | Campos |
|----------|--------|
| CargaNodal | caso: str, no: int, F: (Fx, Fy, Fz, Mx, My, Mz) globais |
| CargaDistribuida | caso, barra, qi: (qx, qy, qz) kN/m, qf (None = uniforme), sistema `'global'`/`'local'`, a, b (m a partir de ni; None = barra toda) |
| CargaPontual | caso, barra, a (m de ni), F: (Fx, Fy, Fz), sistema |

### Modelo
| Campo | Tipo | Padrão |
|-------|------|--------|
| nos | dict[int, No] | {} |
| barras | dict[int, Barra] | {} |
| secoes | dict[str, Secao] | {} |
| materiais | dict[str, Material] | {'Aco': Material()} |
| cargas_nodais / cargas_dist / cargas_pont | list | [] |
| caso_peso_proprio | str? | `'PP'` |
| combinacoes | dict[str, dict[caso, fator]] | {} |
| tipo_combinacao | dict[str, str] | {} (ELU, ELS_rara, ...) |
| acoes | dict[caso, {natureza, categoria, ...}] | {} |
| info_vento | dict? | None |
| opcoes_analise | dict | {} (segunda_ordem, imperfeicoes, reducao_rigidez) |
| travados | set[int] | nós com travamento lateral |
| *avisos_perfis*, *avisos_combinacoes*, *acoes_moveis* | dinâmicos 🟡 | criados em `de_dict`/`moveis` |

---

## Formato JSON do modelo (`calcmetal/arquivo.py`) 🟢

| Chave raiz | Tipo | Obrig. | Padrão | Descrição |
|------------|------|--------|--------|-----------|
| nos | list | **sim** | — | `{id, x, y, z, apoio?, molas?, travado?}` |
| barras | list | **sim** | — | `{id, ni, nf, secao, material?, beta?, lib_i?, lib_f?, flambagem?, funcao?, limite_flecha?, so_tracao?, camada?}` |
| peso_proprio | str/null | não | `"PP"` | nome do caso de peso próprio |
| materiais | dict | não | {} | nome → {E, G, gamma, fy, fu} |
| material_padrao | str | não | `"Aco"` | |
| secoes | dict | não | {} | nome → `"auto"` ou {A, Iy, Iz, J} |
| flambagem_padrao | dict | não | {} | mesclado em cada barra |
| cargas_nodais | list | não | [] | `{caso, no, Fx..Mz}` |
| cargas_barras | list | não | [] | `{caso, barra (int ou lista), q, qf?, sistema?, a?, b?}` |
| cargas_pontuais | list | não | [] | `{caso, barra (int ou lista), a, F, sistema?}` |
| cargas_moveis | list | não | — | ver módulo `cargas` |
| paineis | list | não | — | ver módulo `cargas` |
| acoes | dict | não | {} | caso → {natureza, categoria} |
| analise | dict | não | {} | opções de análise |
| vento | dict | não | — | `modo: "paineis"` ou pórtico; ver módulo `vento` |
| combinacoes | dict | não | {} | nome → {caso: fator, `_tipo`?} |
| gerar_combinacoes | bool/"ELS" | não | false | |
| combinacoes_desativadas | list[str] | não | [] | chaves de expressão (`acoes.chave`) |

### Valores de `apoio`
`"livre"`, `"engaste"`, `"articulado"`, `"rolete_z"`, ou lista de 6 (1 = impedido).

### Valores de `lib_i` / `lib_f`
`"nenhuma"`, `"rotula"`, ou lista de 6.

### Tabela `ACOS` (`materiais.py`) — fy / fu em MPa
ASTM A36 250/400 · ASTM A570 GR36 250/365 · ASTM A572 GR50 345/450 · A572-GR42 290/415 · A588 345/485 · ASTM A500 GRB 290/400 · COS-AR-COR 400 250/380 · COS-AR-COR 400E 300/380 · COS-AR-COR 500 375/490 · COS-CIVIL 300 300/400 · COS-CIVIL 350 350/490 · CSN-COR 420 300/420 · USI-SAC-300 300/400 · USI-SAC-350 350/485 · USI-LN 380 380/490 · ZAR-230 230/310 · ZAR-250 250/360 · ZAR-280 280/380 · ZAR-345 345/430 · ZAR-400 400/450.

---

## Entidades da análise (`calcmetal/analise.py`) 🟢

### Resultado
| Campo | Tipo | Descrição |
|-------|------|-----------|
| nome | str | caso, combinação ou variante de 2ª ordem |
| analise | Analise | referência |
| u | ndarray (6·nós) | deslocamentos globais |
| reacoes | dict[nó, ndarray 6] | apoios e molas |
| forcas_ext | dict[barra, ndarray 12] | forças nas extremidades, locais |
| cargas_loc | dict[barra, list] | (fator, qa, qb, a, b); força concentrada: (fator, P, None, a, None) |
| N2 | dict[barra, float]? | normal de 2ª ordem (ativa P-δ interno) |
| fator_E | float | redução de rigidez usada (1,0 ou 0,8) |
| iteracoes | int | iterações da 2ª ordem |

### Analise.info2 (após `preparar_segunda_ordem`)
| Chave | Tipo | Descrição |
|-------|------|-----------|
| B2 | dict[variante, float] | amplificação por variante |
| B2max | float | maior B2 |
| classe | `pequena` \| `media` \| `grande` | deslocabilidade |
| reducao | float | 1,0 ou 0,8 (ou valor fixo) |
| imperfeicoes | bool | |
| n_elu | int | nº de variantes ELU |
| direcoes | list[`X`\|`Y`] | direções das forças nocionais |

### Envoltória (`Analise.envoltoria`)
| Chave | Formato |
|-------|---------|
| barras[bid][comp] | [mín, comb_mín, máx, comb_máx], comp ∈ N, Vy, Vz, T, My, Mz |
| flecha[bid] | (flecha_rel_máx m, comb) |
| reacoes[nó][gdl] | [mín, cmín, máx, cmáx] |
| desloc[nó] | (\|d\| máx m, comb) |

### Opções de análise (JSON `analise` → `Modelo.opcoes_analise`)
🟡 Chaves citadas no comentário de `modelo.py`: `segunda_ordem`, `imperfeicoes`, `reducao_rigidez`. O uso real fica em quem chama `preparar_segunda_ordem` (ver módulos `dimensionamento` e `saidas`).

---

## Seções e catálogo (`calcmetal/secoes.py`) 🟢

### Propriedades devolvidas por `parede_fina` / `retangulos` / `_finalizar`
| Chave | Unidade | Descrição |
|-------|---------|-----------|
| A | m² | área |
| Iy, Iz | m⁴ | inércias principais (y' forte) |
| J | m⁴ | torção (Saint-Venant ou Bredt) |
| Cw | m⁶ | empenamento |
| alpha | graus | giro principal × geométrico |
| Wy, Wz | m³ | módulos elásticos (fibra extrema) |
| ry, rz | m | raios de giração |
| y0, z0 | m | centro de cisalhamento − centroide, eixos principais |
| r0 | m | raio de giração polar ao CC |
| yc, zc | m | centroide no sistema da geometria |
| Iyy_geo, Izz_geo, Iyz_geo | m⁴ | inércias nos eixos geométricos (uso interno) |

### Atributos dinâmicos de `Secao` (perfis compostos) 🟢
| Atributo | Tipo | Descrição |
|----------|------|-----------|
| r_comp | float m | menor raio de giração de um perfil isolado |
| componente | str | nome do perfil isolado |
| secao_componente | Secao | seção do perfil isolado |
| espacado | bool | True em 2LF e 2RED |

### `Secao.geometria`
Lista de cadeias `{pts: [[y, z]...] (m), t: [espessura por segmento], fechada: bool}` (formados a frio) ou contornos `{pts, solido: true}` (laminados, maciços, tubos).

### `catalogo.json` (gerado por `ferramentas/importar_catalogo_mcalc.py`)
Chave = nome normalizado (`_chave`). Valor:
| Campo | Tipo | Descrição |
|-------|------|-----------|
| tipo | str | W, HP, IPE, HE, HL, HD, CS, CVS, VS, I lam, U lam, L lam, WT |
| dims | list mm | dimensões passadas ao construtor |
| props | dict | propriedades de catálogo (prevalecem) |
| origem | str | texto mostrado em `fonte` |

### `perfis_usuario.json`
Chave = nome livre. Valor: `{familia: <código FAMILIAS>, dims: [mm...], ri?: mm}`.

### `FAMILIAS` (código → rótulo, campos, aceita ri, construtor)
Ue, U, Ze, Z, Cr, L, TR, CA, IE, 2L, 2U, 2LF, 2RED, CU, I, ULAM, T, LLM, TUBO, RET, RED. Detalhe das dimensões em `code-analysis.md`, módulo `secoes`.

---

## Dimensionamento (`calcmetal/dimensionamento/`) 🟢

### Parâmetros `flambagem` da barra (→ `Barra.dim`)
| Chave | Tipo | Padrão | Descrição |
|-------|------|--------|-----------|
| Ky, Kz, Kt | float | 1,0 | coeficientes de flambagem |
| Ly, Lz, Lt | float m | K·L ou distância entre travados | comprimentos explícitos (prevalecem) |
| Lb | float m | Lz | distância entre travamentos para FLT |
| Cb | float | calculado | fixo |
| Ct_An | float | None | Ct·An/Ag (ruptura na ligação) |
| ligacao | dict | None | `{tipo: parafusada\|soldada, Lc: m, todos: bool, An_Ag: float, x: m}` |
| An0_Ag | float | 1,0 | An0/Ag fora da ligação (NBR 14762) |
| a | float m | None | espaçamento das ligações entre perfis compostos |
| aplicacao | `centro`\|`superior`\|`inferior` | `superior` se função `terca`, senão `centro` | altura da carga (FLT) |

### Resultado de `verificar_barra` (por barra)
| Chave | Tipo | Descrição |
|-------|------|-----------|
| barra, perfil, norma, L | — | identificação |
| comp | dict | comprimentos usados (Ly, Lz, Lt, Lb, Cb, ..., aplicacao, L_trav, Lt_flt) |
| erro | str? | erro no cálculo das resistências |
| R | dict | resistências (NcRd, NtRd, VyRd, VzRd, MzRd, MyRd_semFLT, lig, ct) |
| razao | float | pior taxa ELU |
| verif, comb, x | str, str, float | verificação, combinação e posição da pior taxa |
| por_verif | dict | verificação → (taxa, comb, x, Cb, esforços concomitantes) |
| MyRd | dict | Cb → resultado da flexão em y |
| els | dict? | `{desloc, comb, limite, razao, tipo, L_lim, aprox, balanco, global?, andar?}` |
| funcao | str | função ELS usada |
| esbeltez | float | maior KL/r |

### Resultado da compressão (NBR 14762)
NcRd, modo (`global`/`local`/`distorcional`/`escoamento`), chi, lam0, Ne, Nl, Ndist, lam_l, lam_d, NcRe, NcRl, NcRdist.

### Resultado da flexão (NBR 14762)
MRd, modo (`FLT`/`escoamento`/`local`/`distorcional`), chi_flt, Me, Ml, Mdist, sentido (`+`/`-`).

### `fsm_cache.json`
Chave `"<nome>|<E>|<A>|<Iy>|v1"` → `{N|+My|-My|+Mz|-Mz: {local: [σ kN/m², L m], dist: [σ, L]}}` (valores como texto).

### Constantes
| Nome | Valor |
|------|-------|
| LAM_COMP / LAM_TRAC | 200 / 300 |
| K_DESESTABILIZANTE | 1,2 |
| ANG_CONTINUA | 25° |
| LIMITE_GLOBAL | 400 (H/400) |
| NBR 14762 γ | comp 1,20; flex 1,10; trac 1,10 / 1,35 / 1,65; cort 1,10 |
| NBR 8800 γa1 | 1,10 |

---

## Ações e combinações (`calcmetal/acoes.py`) 🟢

### Classificação de caso (JSON `acoes[caso]`)
| Campo | Tipo | Obrig. | Valores |
|-------|------|--------|---------|
| natureza | str | sim | `permanente` \| `variavel` |
| categoria | str | sim | permanente: metalica, pre_moldada, industrializados, moldada_local, industrializados_adicoes, geral, agrupadas, indireta. Variável: uso_residencial, uso_comercial, deposito, cobertura, vento, temperatura, temperatura_equipamentos, truncada, passarela, viga_rolamento, ponte_rolante_pilares |
| grupo | str | não | padrão = nome do caso; casos do mesmo grupo são exclusivos |
| psi | [ψ0, ψ1, ψ2] | não | substitui a tabela |
| gama | float ou [desf, fav] | não | substitui a tabela |
| local | bool | não | caso de vento com cpe médio (só barras receptoras) — usado em `analise` |

### Combinação gerada
| Campo | Tipo | Descrição |
|-------|------|-----------|
| tipo | `ELU` \| `ELS_rara` \| `ELS_freq` \| `ELS_qp` | |
| fatores | dict[caso, float] | |
| descricao | str | `"1.25*PP + 1.5*SC"` |

Combinação manual no JSON: `combinacoes[nome] = {caso: fator, _tipo?: tipo}`.

---

## Vento (`calcmetal/vento.py`) 🟢

### JSON `vento`
| Chave | Tipo | Modo | Padrão | Descrição |
|-------|------|------|--------|-----------|
| modo | str | — | (pórtico) | `"paineis"` para 3D |
| V0 | float m/s | ambos | **obrigatório** | velocidade básica |
| S1 | float | ambos | 1,0 | fator topográfico |
| categoria | I–V | ambos | IV | rugosidade |
| classe | auto/A/B/C | ambos | auto | |
| grupo_S3 | 1–5 | ambos | 3 | |
| cpi | list | ambos | [0, −0,3] | um caso por valor |
| zona | intermediaria/extremidade | ambos | intermediaria | |
| a, b, h | float m | pórtico: **obrigatórios**; painéis: opcionais | auto | dimensões da edificação |
| z | float m | ambos | auto | cota para S2 |
| largura_influencia | float m | pórtico | **obrigatório** | |
| barras | dict | pórtico | — | {parede_esq, parede_dir, telhado_esq, telhado_dir}: listas de ids |
| papeis | dict | painéis | auto | id do painel → parede/telhado/nenhum |
| cpe_paredes, cpe_telhado | dict | ambos | tabela | substituem coeficientes |
| cpe_uma_agua | float | painéis | — | Cpe uniforme forçado |
| cpe_medio | bool | painéis | true | gera VLOC |
| assistente | dict | ambos | {} | dados do assistente (topografia, z/d/θ do talude) para a memória |

### `Modelo.info_vento` (retorno de `aplicar_*`)
Comum: q, Vk, S2, S3, classe, z, theta, a, b, h, cpe_paredes, cpe_telhado, Linf, memoria, ext, entrada, z_auto.
Pórtico: cargas_barras [(caso, região, barra, cpe, cpi, [qx, qy, qz])].
Painéis: modo, eixo_a, uma_agua, cpe_uma_agua, tab8, por_caso [{nome, cpi, paineis[{id, nome, papel, situacao, cpe, p, area, total, variavel}], local?}], centro, local {q, y_telhado, d_paredes, cpe_medio_telhado, cpe_medio_paredes}, barras_locais, z0, h_auto, paineis_geo.

### Nomes de casos gerados
- Pórtico: `V90E cpi+0.0`, `V90D cpi-0.3`, `V0 cpi+0.0`...
- Painéis: `V+X cpi+0.0`, `V-Y cpi-0.3`..., `VLOC cpi+0.0` (local).
Todos: `{natureza: variavel, categoria: vento, grupo: vento}`; VLOC também `local: true`.

---

## Cargas: painéis e cargas móveis (`calcmetal/paineis.py`, `calcmetal/moveis.py`) 🟢

### JSON `paineis[]`
| Campo | Tipo | Obrig. | Padrão | Observação |
|---|---|---|---|---|
| id | int | sim | — | usado em mensagens e nas cargas geradas |
| nome | str | não | "" | |
| nos | list[int] | sim | — | ≥ 3 nós coplanares; contorno = casco convexo |
| receptoras | null / {camada} / {barras} | não | null (automático) | |
| distribuicao | 1 / 2 / "duas" / "bidirecional" / "2d" | não | 1 | 2 = laje apoiada no contorno |
| cargas | list | não | [] | ver abaixo |

### JSON `paineis[].cargas[]`
| Campo | Tipo | Obrig. | Padrão | Observação |
|---|---|---|---|---|
| caso | str | sim | — | sem caso, a carga é ignorada |
| valor | float kN/m² | sim | — | 0 é ignorado; > 0 = para baixo / pressão |
| direcao | "Z" / "normal" / "dentro" | não | "Z" | `dentro` é interno (vento) |
| area | "real" / "projetada" | não | "real" | projetada × \|nz\| |
| centro | [x, y, z] | não | centro do painel | só com `dentro` |
| funcao | callable(ponto 3D) → kN/m² | não | — | só em memória (vento), não vem do JSON |

### Carga gerada por painel (retorno de `distribuir`)
`{caso, barra, qi: [qx, qy, qz], qf: [qx, qy, qz], painel}` em kN/m globais. Em 2 direções também `a`, `b` (m a partir de ni do trecho).

### `info` do painel (`Modelo.info_paineis[]`)
| Campo | Tipo | Observação |
|---|---|---|
| id, nome | | |
| area | m² | superfície real |
| area_projetada | m² | area × \|nz\| |
| inclinacao | graus | acos(\|nz\|) |
| receptoras | list[int] | |
| ignoradas | list[int] | candidatas não paralelas (1 direção, automático) |
| contorno | list[[x, y, z]] | vértices do casco em coordenadas globais |
| cargas | list | {caso, valor, direcao, area_tipo, total_esperado, total_distribuido} |
| distribuicao | 2 | só em 2 direções |

`Modelo.avisos_paineis`: list[str] (cobertura de área fora de 98–102 %).

### JSON `cargas_moveis[]`
| Campo | Tipo | Obrig. | Padrão | Observação |
|---|---|---|---|---|
| nome | str | não | `MOV<k>` | prefixo dos casos |
| barras | list[int] | sim | — | caminho contínuo, na ordem do percurso |
| cargas | list[{F: [Fx, Fy, Fz] kN, d: m}] | sim | — | d = distância à 1ª roda |
| passo | float m | não | máx(0,25; S/20) | refeito se passar de 80 posições |
| sistema | "global" / "local" | não | "global" | sistema de F |
| dois_sentidos | bool / null | não | null | null = só se o trem for assimétrico |
| acao | dict | não | {natureza: variavel, categoria: viga_rolamento} | `grupo` = nome se ausente |

### Casos gerados por carga móvel
- Nome: `"<nome>@<s0:+.2f>"` (ida) ou `"<nome>@<s0:+.2f> inv"` (volta). s0 = posição da 1ª roda em m; pode ser negativa.
- `Modelo.acoes_moveis[caso]` = ação (copiada para `Modelo.acoes`).
- `Modelo.info_moveis[]`: {nome, comprimento, passo, n_casos, sentidos, barras}.

## Otimização e capacidade (`calcmetal/otimizar.py`, `calcmetal/capacidade.py`) 🟢

### Parâmetros de `otimizar(m, lista, ...)`
| Parâmetro | Tipo | Padrão | Observação |
|---|---|---|---|
| lista | iterable[str] | — | nomes de perfis candidatos (catálogo + usuário) |
| limite | float | 1,0 | taxa máxima ELU/ELS |
| por_barra | bool | false | false = grupo por perfil original |
| barras | iterable[int] / None | todas | seleção |
| max_iter | int | 5 | rodadas |
| progresso | callable(str) | None | |

### Retorno de `otimizar`
| Campo | Tipo | Observação |
|---|---|---|
| trocas | list[{grupo, barras, de, para, razao}] | um por grupo |
| sem_solucao | list[{grupo, barras}] | nenhum perfil da família passa |
| iteracoes | int | |
| convergiu | bool | última rodada sem mudança |
| mantido_original | bool | original já passava e o resultado não era melhor |
| peso_antes, peso_depois | float kN | todas as barras; o servidor converte para kgf |
| dim | dict | resultado de `dimensionar` final |

### Entrada da calculadora (`capacidade(...)` / corpo de `api_capacidade`)
| Campo | Tipo | Padrão | Observação |
|---|---|---|---|
| perfil | str | — | `api_capacidade` |
| aco | str | ASTM A36 | `api_capacidade` |
| L | float m | — | 0 < L ≤ 100 |
| vinculo | biapoiada / biengastada / apoio_engaste / balanco | biapoiada | |
| tipo | compressao / tracao / q / P / N+q / q+N | q | |
| eixo | forte / fraco | forte | fraco = β 90° |
| beta | float graus | 0 | giro do perfil |
| a | float m | L/2 (balanço: L) | posição de P |
| N_fixo | float kN | 0 | em `N+q` |
| q_fixo | float kN/m | 0 | em `q+N` |
| trav_lateral | list[float m] | [] | posições; definem Lz, Lb, Lt |
| trav_plano | list[float m] | [] | posições; definem Ly |
| lateral_torcao | bool | true | travamento lateral também impede torção |
| aplicacao | centro / inferior / superior | centro | superior = desestabilizante |
| gama | float | 1,4 | majoração da variável |
| peso_proprio | bool | true | γg = 1,25 |
| lim_flecha | float | 250 (função) / 0 (API sem valor) | L/lim; 0 = sem ELS |
| unidade | kN / kgf | kN | só a memória |
| comparar | list[str] | [] | até 5 perfis (API) |
| curva | {ativa, Lmin, Lmax, passo} | {true, 0,5, 12, 0,5} | máx 200 pontos (API) |

### Saída de `capacidade`
norma, perfil, kg_m, unidade (kN/m ou kN), max, governa (ELU/ELS), elu, elu_calculo, crit_elu, x_elu, els, flecha_lim (m), Ly, Lz, Lt, Cb[], segmentos[(s0, s1)], Ne_y, Ne_z, beta, NcRd, modo_c, NtRd, MyRd[], modo_My[], MzRd, VzRd, VyRd, pp (kN/m), memoria (str), curva[{L, elu, els, max}] (API).

## Ligações (`calcmetal/ligacoes.py`, `calcmetal/detalhamento.py`) 🟢

### Entrada `parafusos` (kN, mm, MPa)
| Campo | Tipo | Padrão | Observação |
|---|---|---|---|
| norma | '8800' / '14762' | '8800' | |
| d | float mm | obrigatório | diâmetro |
| n | int | 1 | parafusos |
| planos | int | 1 | planos de corte |
| rosca_no_plano | bool | true | |
| parafuso | nome de `PARAFUSOS` | ASTM A325 (d <= 24) | |
| fub | float MPa | da tabela | substitui |
| t | float mm | obrigatório | menor espessura ligada |
| fu | float MPa | 400 | chapa |
| e | float mm | 1,5d | borda, na direção da força |
| s | float mm | 3d | entre centros |
| Fv, Ft | float kN | 0 | totais |

### Entrada `solda`
| Campo | Tipo | Padrão |
|---|---|---|
| norma | '8800' / '14762' | '8800' |
| w | float mm | obrigatório (perna) |
| L | float mm | obrigatório (comprimento total) |
| t | float mm | obrigatório |
| fw / eletrodo | MPa / E60XX, E70XX | E70XX = 485 |
| fu, fy | MPa | 400, 250 |
| F | kN | 0 |
| direcao | paralela / normal | paralela (só 14762) |

### Entrada `placa_base`
| Campo | Tipo | Padrão |
|---|---|---|
| N | kN | obrigatório |
| V | kN | 0 |
| d, bf | mm (pilar) | obrigatórios |
| B, Lp | mm (placa; B ∥ bf, Lp ∥ d) | obrigatórios |
| fy | MPa (placa) | 250 |
| fck | MPa | 25 |
| A2_A1 | 1 a 4 | 1 |
| mu | atrito | 0,4 |

### Saída de `calcular`
`{tipo, verificacoes[{nome, Sd, Rd, razao, formula}], avisos[], razao_max}` + extras: `Ab_mm2`, `fub` (parafusos); `tef_mm` (solda); `tp_min_mm`, `l_max_mm`, `m`, `n`, `n1` (placa).

### Parâmetros de `ligacoes_soldadas`
| Parâmetro | Tipo | Padrão | Observação |
|---|---|---|---|
| env | dict | — | `r['ev']['barras']`, envoltória ELU |
| barras | list[int] | todas | barras cujas soldas calcular |
| eletrodo | str | E70XX | |
| w | float mm | auto | perna fixa |
| padronizar | bool | true | l = maior do tipo |
| an, combos | Analise, list | None | esforços por combinação na ponta |
| dim | dict | None | acréscimo no banzo |
| gussets | list[int] | None | nós com chapa |
| t_gusset | float mm | 3,0 | |
| fy_gusset, fu_gusset | MPa | aço do banzo | |

### Ligação (item de `ligacoes[]`)
no, barra, perfil, banzo (perfil ou "gusset t mm"), banzo_id, gusset, theta (°), h0, hb, tb (mm), cos, F (kN), comb, M_plano, Nt, Nc, N, V, Nmin, Nmax, t, fy, fu, norma, w, l_nec, l_disp, l, L_total (mm), tipo (S1...), razao, status (`ok` / `nao atende` / `nao cabe` / `verificar` / `sem dados`), sobreposicao_mm, d_gusset, avisos[].

### Resultado de `ligacoes_soldadas`
| Campo | Conteúdo |
|---|---|
| nos | [{no, tipo, banzo, gusset, sugerir_gusset, barras, avisos}] |
| ligacoes | itens acima |
| tipos | [{tipo, perfil, banzo, w, l, cordoes, n, F_max, razao, norma, t, verificacoes, avisos, nos}] |
| excentricidades | [{no, barras[2], folga_concentrica, g_min, e, dN, M, comb, banzos}] |
| banzos | [{barra, perfil, M, no, comb, eixo?, MRd?, razao?, delta?, razao_e?}] |
| chapas | [{no, t, area_mm2, kg, dims_mm, contorno, verificacoes, razao, avisos}] |
| t_gusset, eletrodo, padronizado | |
| resumo | n_nos, n_ligacoes, n_tipos, n_detalhes_sem_padronizar, solda_m, metal_depositado_kg, solda_m_por_perna, n_problemas, n_chapas, chapas_kg |
| avisos | list (sempre vazia hoje) |

## Saídas (`calcular.py`, `calcmetal/lista_material.py`, `calcmetal/dxf.py`) 🟢

### Parâmetros de `lista_material.lista`
| Parâmetro | Tipo | Padrão | Observação |
|---|---|---|---|
| comprimento_barra | float m | 6,0 | barra comercial |
| corte_mm | float mm | 3,0 | serra por peça |
| perda_pct | float % | 0 | só no peso de compra |
| agrupar_mm | float mm | 1,0 | arredondamento para marca |
| sobra_min_mm | float mm | 300 | sobra aproveitável |
| solda | dict | None | `ligacoes_soldadas` |
| unir_banzos | bool | true | banzo contínuo = 1 peça |
| encaixe | eixo / topo / sobreposta | eixo | |
| folga_mm | float mm | 0 | só em `topo` |

### Peça física
{barras (ordem), L (m, de corte), L_eixo, corte [°, °], recuo_mm [, ], secao, material, papel (P/B/M/D), marca}.

### Marca (`marcas[]`)
marca, papel, perfil, material, L, corte_graus [2], qtd, barras, L_eixo, recuo_mm, pecas_modelo, kg_un, kg, emenda.

### Perfil (`perfis[]`)
perfil, material, kg_m, n_pecas, comprimento, kg, barras_comerciais, limite_inferior, otimo, kg_compra, aproveitamento, emendas, pecas [{L, qtd, barras, kg, emenda}], plano [{pecas [{marca, L}], sobra, n}], sobras_aproveitaveis.

### Resultado de `lista`
perfis, pecas, marcas, total_kg, total_compra_kg, comprimento_barra, corte_mm, perda_pct, sobra_min_mm, encaixe, folga_mm, chapas [{marca G<n>, t, dims_mm, qtd, kg_un, kg, area_mm2, nos}], total_chapas_kg, conjuntos [{conjunto T<n>, qtd, kg_un, kg, kg_perfis, kg_chapas, kg_solda, solda_m, n_chapas, dims_mm, pecas, instancias}], avulsas [{marca, qtd}], total_solda_kg, total_geral_kg, solda? {eletrodo, total_m, por_perna_m, metal_depositado_kg, n_ligacoes, n_tipos, n_problemas, tipos}.

### Retorno de `calcular.executar`
| Campo | Conteúdo |
|---|---|
| texto | relatório completo |
| an | Analise |
| elu, els | listas de combinações usadas |
| ev, es | envoltórias ELU e ELS |
| dim | resultado de `dimensionar` |
| peso_total | kg (comprimento entre nós) |
| n_ok, n_falha | contagem |
| erro | só em falha |

### Arquivos do CLI
| Arquivo | Colunas |
|---|---|
| `_resultado.txt` | relatório |
| `_envoltoria.csv` | barra, perfil, L_m, Nmin, comb, Nmax, comb, Vy, comb, Vz, comb, T, comb, My, comb, Mz, comb, flecha_mm, comb_ELS |
| `_materiais.csv` | perfil, material, quantidade, comprimento_m, kg_por_m, peso_kg |
| `_lista_material.csv` | ver `csv_linhas` |
| `_dimensionamento.csv` | barra, perfil, norma, ELU_%, verificacao, combinacao, x_m, ELS_%, situacao |

### Parâmetros de `dxf.exportar`
| Parâmetro | Padrão | Observação |
|---|---|---|
| d | — | JSON do modelo (camadas) |
| dim | None | {barra: razão} para cor e texto |
| escala | 1000 | m → mm |
| textos | true | perfil no meio da barra |
| nos | false | pontos e números dos nós |
| por | perfil | perfil / camada |
| altura_texto | maior dimensão/150 | em m |
| vista | auto | auto / xz |


---

## Geradores (`calcmetal/geradores.py`) 🟢

Os dois geradores devolvem um dicionário no formato JSON do modelo. Campos preenchidos:

| Campo | galpao | trelica |
|---|---|---|
| descricao | `Galpao gerado: vao …, pe-direito …, porticos a cada …` | conforme a forma |
| peso_proprio | `PP` | `PP` |
| material_padrao | `aco` (ZAR-250) | `aco` (ZAR-250) |
| nos | base com `apoio = base`; viga `livre` | nó 1 `[1,1,1,1,0,0]`, nó n+1 `[0,1,1,0,0,0]`, demais `livre` |
| barras | pilares (`pilar`), vigas (`viga`) | banzos (`viga`), montantes e diagonais (`diagonal`, rotuladas) |
| cargas_barras | TELHA, SC | CP, SC, V? |
| acoes | PP, TELHA, SC | PP, CP, SC, V? |
| gerar_combinacoes | true | true |
| vento | se `p.vento` | — |

### Parâmetros de `galpao(p)`
| Chave | Tipo | Padrão |
|---|---|---|
| vao | m | 10 |
| pe_direito | m | 5 |
| altura_cumeeira | m (acima do beiral) | 0,5 |
| espacamento | m | 5 |
| comprimento | m | 30 |
| base | engaste / articulado | engaste |
| perfil_pilar | str | CA 250 x 85 x 25 x 3 |
| perfil_viga | str | Ue 250 x 85 x 25 x 3 |
| aco | str | ZAR-250 |
| telha | kN/m² | 0,12 |
| sobrecarga | kN/m² | 0,25 |
| divisoes_viga | int ≥ 1 (por água) | 2 |
| trav_pilar | m | 2,5 |
| trav_viga | m | 1,25 |
| vento | {V0 35, categoria IV, S1 1,0, grupo_S3 3, cpi [0,2, −0,3], zona intermediaria} ou nulo | nulo |

### Bloco `vento` gerado pelo galpão
V0, S1, categoria, `classe: 'auto'`, grupo_S3, a = máx(comprimento, vão), b = mín(comprimento, vão), h = pé-direito, largura_influencia = espacamento, zona, cpi, barras {parede_esq [1], parede_dir [2], telhado_esq, telhado_dir}.

### Parâmetros de `trelica(p)`
| Chave | Tipo | Padrão |
|---|---|---|
| tipo | Pratt / Howe / Warren | Pratt |
| forma | Banzos paralelos / Uma agua / Duas aguas | Banzos paralelos |
| vao | m > 0 | 12 |
| altura | m ≥ 0 (lado baixo) | 1,2 |
| altura_alta | m > altura (inclinada) | 2,0 |
| lado_alto | direita / esquerda | direita |
| paineis | int ≥ 2, arredondado para par | 8 |
| banzo_sup, banzo_inf | str | Ue 100 x 50 x 17 x 2 |
| diagonal, montante | str | U 75 x 40 x 2 |
| aco | str | ZAR-250 |
| carga_perm | kN/m | 0,6 |
| sobrecarga | kN/m | 1,25 |
| succao_vento | kN/m (para cima) | 0 |
| lig_banzos | m (`a` dos banzos compostos) | 0 |
| lig_alma | m (`a` de diagonais e montantes compostos) | 0 |

### Endpoint e ferramentas
| Entrada | Corpo | Resposta |
|---|---|---|
| `POST /api/gerar` | `{tipo: galpao/trelica, params}` | `{ok, modelo}` |
| MCP `gerar_galpao` | `{parametros}` | `{ok, ...resumo}` (publica na tela) |
| MCP `gerar_trelica` | `{parametros}` | `{ok, ...resumo}` (publica na tela) |


---

## Servidor HTTP (`servidor.py`, `janela.py`) 🟢

### Constantes e arquivos
| Nome | Valor |
|---|---|
| PORTA | 8765 (tenta até 8784) |
| endereço | 127.0.0.1 |
| WEB | `web/` (estáticos) |
| PASTA_MODELOS | `exemplos/` (leitura e escrita de modelos) |
| ARQ_URL | `.servidor_url` (URL da instância, lida pelo MCP) |
| LOG da janela | `janela_erro.log` |
| Perfis.vis | `C:\Program Files\Stabile\mCalcLSF\Perfis\Listas\Perfis.vis` (opcional) |
| MRU do mCalcLSF | `%APPDATA%\Stabile64\Lsf1\Lsf.mru` |
| TIPOS_MIME | html, js, css (utf-8), svg, png, ico; resto `application/octet-stream` |

### `ESTADO`
| Campo | Tipo | Origem |
|---|---|---|
| res | dict de `calcular.executar` ou None | `/api/calcular` |
| m | Modelo ou None | `/api/calcular` |
| relatorio_html | str | `/api/relatorio_temp` |

### `VIVO`
| Campo | Tipo | Padrão |
|---|---|---|
| versao | int (incrementa a cada POST) | 0 |
| modelo | dict JSON do modelo | None |
| origem | str (`ui`, `claude`…) | '' |
| arq | str ou None | None |
| calcular | bool (pede cálculo ao receptor) | false |

### Envelope de resposta
| Campo | Quando |
|---|---|
| ok | sempre (true / false) |
| erro | ok = false: `str(exceção)` |
| detalhe | ok = false: últimos 1500 caracteres do traceback |
Status HTTP sempre 200, exceto 404 de rota ou arquivo inexistente.

### Resposta de `/api/calcular` (ok = true)
| Campo | Conteúdo |
|---|---|
| lista_material | perfis, marcas, conjuntos, avulsas, total_kg, total_compra_kg, comprimento_barra |
| moveis | `info_moveis` |
| tirantes_inativos | {barra: [combinações]} |
| texto | relatório completo |
| avisos | avisos da análise |
| info2 | dados da 2ª ordem |
| peso_total, n_ok, n_falha | |
| dim | {barra: {razao, verif, comb, x, norma, perfil, por_verif, por_verif_comb, sd_verif, els {razao, tipo, L_lim, desloc, comb, limite}, det}} ou {erro, perfil, norma} |
| dim.det | NcRd, modo_c, chi, lam0, Ne, NtRd, VzRd, VyRd, MzRd, MyRd, modo_My, Nl, Ndist, comp, L, Ly, Lz, Lt, Lb, modo_Mz, MyRd_cb [[Cb, MRd, modo]] |
| eixos | {barra: matriz R 3×3} |
| combinacoes | [{nome, tipo: ELU / ELS / caso}] |
| reacoes_env | reações mín/máx |
| vento | {q, Vk, S2, S3, classe, theta} ou null |
| relatorio | `dados_relatorio` |

### `dados_relatorio`
secoes {nome: tipo, fonte, A, Iy, Iz, J, Cw, Wy, Wz, ry, rz, kg_m}, barras [{id, ni, nf, perfil, material, L, kg}], casos [{nome, natureza, categoria}], combinacoes [{nome, tipo, fatores}], envoltoria, reacoes, flechas {barra: {f, comb}}, desloc_max {no, d, comb}, segunda_ordem, n_elu, n_els, vento_dados, vento_texto.

### Resposta de `/api/trocar_perfil`
barra, atual {nome, kg_m, razao, verif, els}, confiavel (bool, treliça), candidatos [{nome, kg_m, h, b (mm), razao, verif, comb, els, ok, norma}], total, nao_avaliados, tempo_esgotado.

### Parâmetros de `/api/capacidade`
| Campo | Padrão |
|---|---|
| perfil | obrigatório |
| aco | ASTM A36 |
| L | obrigatório, 0 < L ≤ 100 m |
| vinculo | biapoiada |
| a | None |
| tipo | q |
| eixo | forte |
| N_fixo, q_fixo | 0 (kN) |
| lateral_torcao | true |
| aplicacao | centro |
| gama | 1,4 |
| peso_proprio | true |
| lim_flecha | 0 |
| beta | 0 |
| unidade | kN (ou kgf, só na memória) |
| trav_lateral, trav_plano | [] (m) |
| comparar | até 5 perfis |
| curva | {ativa true, Lmin 0,5, Lmax 12, passo 0,5}, máx. 200 pontos |

### Opções padrão
| Endpoint | Padrões |
|---|---|
| `/api/lista_material` | comprimento_barra 6, corte_mm 3, perda_pct 0, sobra_min_mm 300, unir_banzos true, encaixe eixo, folga_mm 0, solda {eletrodo E70XX, padronizar true, t_gusset 3} |
| `/api/ligacoes_auto` | eletrodo E70XX, padronizar true, t_gusset 3 |
| `/api/dxf` | escala 1000, textos true, nos false, por perfil, vista auto, taxas false |
| `/api/trocar_perfil` | filtro mesmo_tipo, max_ok 8, tempo 20 s |
| `/api/resultado` | n 21 |
| `/api/geometrias` | até 500 nomes |


---

## Servidor MCP (`mcp_calcmetal.py`) 🟢

### Estado do processo
| Campo | Tipo | Descrição |
|---|---|---|
| `ESTADO.modelo` | dict \| None | último modelo lido ou publicado (formato do arquivo `.json`) |
| `ESTADO.arq` | str \| None | caminho relativo a `exemplos/`; `None` = modelo sem nome |

### Constantes
| Nome | Valor | Uso |
|---|---|---|
| `PASTA` | `<raiz>/exemplos` | única pasta de leitura e escrita de modelos |
| `ARQ_URL` | `<raiz>/.servidor_url` | URL do servidor HTTP em execução |
| `ARQ_LOCAL` | `exemplos/_claude_atual.json` | cópia gravada a cada `publicar` |
| `TOL` | 1e-3 m | tolerância por coordenada para nó coincidente |
| timeout HTTP | 1,5 s | `_http` |
| `ROT` | inicio, fim, ambas, nenhuma | mapeia para `lib_i`/`lib_f` = `rotula` |

### Modelo vazio (`_vazio`)
| Campo | Padrão |
|---|---|
| descricao | `modelo do Claude` |
| peso_proprio | `PP` |
| material_padrao | `ZAR-250` |
| nos, barras, cargas_barras, cargas_nodais | `[]` |
| acoes | `{}` |
| gerar_combinacoes | `true` |
| analise | `{}` |

### Corpo de `POST /api/vivo` enviado pelo MCP
| Campo | Tipo | Descrição |
|---|---|---|
| modelo | dict \| null | `null` em `calcular` (só pede o recálculo) |
| origem | `"claude"` | a interface só recarrega quando a origem não é `ui` |
| calcular | bool | a interface roda `calcular()` ao receber |
| arq | str \| null | opcional; ausente mantém o arquivo atual |

### Entradas de carga em `adicionar_cargas`
| Tipo | Detecção | Campos | Destino |
|---|---|---|---|
| móvel | `tipo movel` ou `rodas` | nome, barras (caminho), rodas [{F, d}], passo, dois_sentidos, sistema, acao | `cargas_moveis` |
| concentrada | `tipo pontual` ou `F` + `barra` | caso, barra, a (m), F [3], sistema | `cargas_pontuais` |
| nodal | `tipo nodal` ou `no` | caso, no (id ou [x,y,z]), Fx..Mz | `cargas_nodais` |
| distribuída | demais | caso, barras/barra, q [3], qf, a, b, sistema | `cargas_barras` |

### Saída de `calcular`
| Campo | Descrição |
|---|---|
| barras_ok, barras_que_falham, total_barras | contagens |
| peso_total_kg | 1 casa decimal |
| segunda_ordem | {B2max, classe} ou null |
| avisos | até 15 |
| combinacoes_ELU | quantidade |
| piores_barras[] | barra, perfil, taxa_ELU, verificacao, comb, taxa_ELS, flecha_mm, limite_mm (ou erro) |

### Padrões das ferramentas
| Ferramenta | Padrões |
|---|---|
| `calcular` | max_barras 15 |
| `dividir_barra` | partes 2 |
| `remover` | nos_soltos true |
| `buscar_perfis` | limite 40 |
| `otimizar_perfis` | por_barra false, limite 1,0 |
| `lista_material` | comprimento_barra 6, corte_mm 3, perda_pct 0 |
| `salvar_modelo` | arquivo = `arq` atual ou `modelo_claude`; sobrescrever false |


---

## Interface web (`web/`) 🟢

### Campos do modelo mantidos pela interface
Campos que a interface grava no JSON do modelo e que o motor ignora ou usa só de forma indireta.

| Campo | Tipo | Padrão | Uso |
|---|---|---|---|
| `camadas` | lista `{nome, cor, visivel, bloqueada}` | `[{Geral, #475467, true, false}]` | edição e visualização; não altera o cálculo |
| `camada_atual` | str | `Geral` | camada das barras novas |
| `barra.camada` | str | ausente = `Geral` | |
| `cotas` | lista `{a, b, d}` | — | comando COTA. `a`/`b` = `{no}` ou `{p: [x,y,z]}`; `d` = deslocamento da linha de cota |
| `combinacoes_desativadas` | lista de chaves | ausente | combinações automáticas desmarcadas |
| `combinacoes[nome]._tipo` | `ELU`, `ELS_rara`, `ELS_freq`, `ELS_qp` | `ELU` | tipo de uma combinação do usuário |
| `no.travado` | bool | ausente | travamento lateral (vinculação) |
| `barra.beta` | graus em [0, 360) | ausente = 0 | giro da seção |
| `vento.assistente` | objeto | — | respostas do assistente: `uf`, `topografia`, `theta_talude`, `d_talude`, `z_talude`, `aberturas`, `b`, `h`, `z`, `barras_manuais` |
| `vento.modo` | `barras` \| `paineis` | `paineis` se houver painéis, senão `barras` | |
| `vento.papeis` | `{id_painel: 'parede'\|'telhado'\|'nenhum'}` | `{}` | papel de cada painel no vento |
| `avisos_importacao` | lista | — | lida para mostrar aviso após importar `.lsf` |

### Normalização ao carregar (`normalizar`, `app.js:35`)
| Campo | Valor quando ausente |
|---|---|
| `nos`, `barras`, `cargas_barras`, `cargas_nodais` | `[]` |
| `acoes` | `{}` |
| `peso_proprio` | `'PP'` |
| `gerar_combinacoes` | `true` (só se também não houver `combinacoes`) |
| `analise` | `{}` |

### Apoios (`APOIOS`, `app.js:23`)
| Nome | Vetor [ux, uy, uz, rx, ry, rz] |
|---|---|
| `livre` | 0,0,0,0,0,0 |
| `engaste` | 1,1,1,1,1,1 |
| `articulado` | 1,1,1,0,0,0 |
| `rolete_z` | 0,0,1,0,0,0 |
| `personalizado` | qualquer outro vetor (só exibição) |

### Categorias de ação nas listas (`app.js:19-20`)
- Permanentes: `metalica`, `pre_moldada`, `industrializados`, `moldada_local`, `industrializados_adicoes`, `geral`, `agrupadas`, `indireta`.
- Variáveis: `uso_residencial`, `uso_comercial`, `deposito`, `cobertura`, `vento`, `temperatura`, `temperatura_equipamentos`, `truncada`, `passarela`, `viga_rolamento`, `ponte_rolante_pilares`.
- Caso novo sem classificação: PP → permanente/metalica; demais → variável/uso_comercial.

### Painel de carga (`M.paineis[]`, criado em `paineis.js:29`)
| Campo | Tipo | Valor inicial |
|---|---|---|
| `id` | int | max + 1 |
| `nome` | str | `''` |
| `nos` | lista de ids (≥ 3), ordenada | nós selecionados |
| `receptoras` | `null` \| `{camada}` \| `{barras: [...]}` | `null` |
| `cargas[]` | `{caso, valor (kN/m²), direcao, area}` | `{1º caso não PP ou 'G', 0, 'Z', 'real'}` |

### Estado `CAD` (`cad.js:5`)
| Campo | Padrão | Descrição |
|---|---|---|
| `selB`, `selN` | `Set` vazio | barras e nós selecionados |
| `orto`, `osnap`, `grade`, `passo` | false, true, true, false | modos (F8, F3, F7, F9) |
| `esp` | 1,0 m | espaçamento da grade |
| `plano` | `{modo: 'auto', nivel: null}` | plano de trabalho |
| `cmd`, `ultimoCmd` | null | comando ativo e último comando |
| `pilhaDesf`, `pilhaRef` | `[]` | instantâneos JSON (máx. 150) |
| `perfilAtual` | null | perfil das próximas barras |
| `medidas` | `[]` | cotas temporárias do DIST |
| `ferramenta` | null | ferramenta da paleta de vinculação |
| `escolha` | null | escolha de barras para o campo de uma carga |

### Constantes
| Nome | Valor | Arquivo |
|---|---|---|
| `TOL` (nó coincidente) | 1e-4 m | `cad.js:13` |
| `TOL_INT` (interseção) | 1e-3 m | `cad.js:122` |
| raio de snap em nó / meio | 11 px | `cad.js` |
| raio de snap sobre barra | 7 px | `cad.js` |
| movimento mínimo para arrasto | 4 px | `cad.js` |
| intervalo do modelo ao vivo | 1 200 ms | `app.js:109` |
| atraso de publicação ao vivo | 400 ms | `app.js:87` |
| atraso das prévias | painéis 300, vento 400, assistente 350, calculadora 450 ms | |
| pontos por diagrama | 21 | `/api/resultado` |
| `LIM_ALERTA` | 0,85 | `relatorio.js:78` |
| perfil padrão de barra nova | `Ue 200 x 75 x 25 x 2.65` | `cad.js:229` |
| 1 kgf | 9,80665 N | `unidades.js:7` |

### Parâmetros da calculadora (`CALC.p`, `calculadora.js:6`)
| Campo | Padrão |
|---|---|
| perfil | `Ue 150 x 60 x 20 x 2` |
| aco | `ASTM A36` |
| L | 5 m |
| vinculo | `biapoiada` |
| tipo | `q` |
| beta | 0 |
| un | `kgf` |
| N_fixo / q_fixo | 10 / 1 |
| lateral_torcao | true |
| aplicacao | `centro` |
| gama | 1,4 |
| peso_proprio | true |
| lim_flecha | 250 |
| Lmin / Lmax / passo | 0,5 / 12 / 0,5 m |

### Chaves do `localStorage`
`calcmetal.unidades`, `calcmetal.largura.<lado>`, `cm_aba_esq`, `cm_aba_dir`, `cm_oculto_esquerda`, `cm_oculto_direita`, `cm_recolher_ao_calcular`, `cm_subaba`, `cm_calc`.

### Parâmetros do hash da URL
| Parâmetro | Efeito |
|---|---|
| `arq` | abre `exemplos/<arq>` |
| `un=F,L` | unidades (ex.: `kgf,cm`) |
| `aba_esq` | aba do painel esquerdo |
| `vento`, `uf` | abre o assistente de vento |
| `gerador=trelica` + `forma`, `tipo`, `altura`, `altura_alta`, `lado_alto`, `paineis` | abre o gerador de treliça |
| `vazio` | modelo vazio |
| `vista` | `3d`, `xz`, `xy`, `yz` |
| `cmds` | comandos CAD separados por `|` |
| `autoteste` | roda `CAD.autoteste` |
| `calc` + `comp`, `comb`, `modo`, `sel`, `aba`, `relatorio` | calcula e configura a exibição |

---

## Módulo `importacao`

### Entidades do `.lsf` usadas (índices na lista de valores)

| Entidade/Bloco | Campo | Índice | Tipo | Uso no CalcMetal | Confiança |
|---|---|---|---|---|---|
| `Ponto` | x, y, z (m) | 1-3 | float | `nos[].x/y/z` | 🟢 |
| `Ponto` | (restrito, mola) × 6 | 5-16 | int/float | `apoio`, `molas` (sem conversão) | 🟢 |
| `Linha` | nó inicial, nó final (0-based) | 1, 2 | int | `ni`, `nf` (+1) | 🟡 |
| `Linha` | tipo (3 = treliça) | 4 | int | `lib_i/lib_f = 'rotula'` | 🟡 |
| `CDistribuida` | barra, estado | 1, 2 | int | `barra` (+1), `caso` | 🟢 |
| `CDistribuida` | q1, q2 (kgf/m) | 5, 6 | float | `q[2] = q1·KGF`; q2 ignorado | 🟢 |
| `CDistribuida` | código de direção | 7 | int | só 7 e 8 aceitos | 🔴 |
| `CConcentrada` | nó, estado | 1, 2 | int | `no` (+1), `caso` | 🟢 |
| `CConcentrada` | Fx, Fy, Fz / Mx, My, Mz | 4-6 / 8-10 | float | × KGF | 🟡 |
| `LSF2Dimensionamento` | nome do perfil (passo 14) | 3 + 14k | str | `barras[k].secao` | 🟡 |
| `LSF2Estados` | nomes das hipóteses | strings | str | nomes de caso | 🟢 |
| `LSF2PesoProprio` | nome do PP | string | str | descartado / `PP` | 🟢 |
| `LSF2Combinacoes` | ncomb, nestados, (nome, (ativo, fator, ?, ?)×n, 5 campos) | 1, 3, 4+ | misto | `combinacoes` ELU | 🟡 |
| `LSF2LSFDATA` | `CFG_aco=…` | strings | str | `material_padrao` | 🟢 |
| `Dados` | inteiro 256 = kgf | qualquer | int | só aviso | 🟡 |

### Saída de `importar()` (subconjunto do JSON do modelo)

| Campo | Tipo | Valor gerado |
|---|---|---|
| `descricao` | str | `Importado de <arquivo>` |
| `avisos_importacao` | list[str] | avisos + flambagem não importada |
| `peso_proprio` | str | `'PP'` |
| `material_padrao` | str | `CFG_aco` ou `ZAR-230` |
| `nos[]` | `{id, x, y, z, apoio?[6], molas?[6]}` | id sequencial |
| `barras[]` | `{id, ni, nf, secao, material, lib_i?, lib_f?, _tipo?}` | `secao='DEFINIR'` sem perfil |
| `cargas_barras[]` | `{caso, barra, q:[0,0,qz]}` | kN/m |
| `cargas_nodais[]` | `{caso, no, Fx?…Mz?}` | kN, kN·m |
| `acoes{}` | `{natureza, categoria, grupo?, _obs?}` | por `classificar()` |
| `combinacoes{}` | `{'mCalc <nome>': {caso: fator, _tipo:'ELU'}}` | opcional |
| `gerar_combinacoes` | `'ELS'` \| `true` | `'ELS'` se houver combinações importadas |

### Entrada do catálogo (`catalogo.json`, chave = nome normalizado)

| Campo | Tipo | Descrição |
|---|---|---|
| `tipo` | str | `W`, `HP`, `IPE`, `HE…`, `CS`, `CVS`, `VS`, `U lam`, `L lam`, `WT` |
| `dims` | list[float] (mm) | 4 valores (d, bf, tf, tw) ou 2 para `L lam` (aba, espessura) |
| `origem` | str | `mCalcLSF <grupo>` |
| `props?` | `{A, Iy, Iz, Wy, Wz, J, Cw, massa}` | SI (m², m⁴, m³, m⁶, kg/m); só W/HP; `Wz` calculado |
