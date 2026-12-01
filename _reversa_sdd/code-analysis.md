# Análise de Código — CalcMetal

> Gerado pelo Reversa (Arqueólogo). Nível: completo. Organização das specs: por módulo.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Dicionário de dados completo: `data-dictionary.md`. Fluxogramas: `flowcharts/<modulo>.md`.

---

## Módulo `modelo-e-arquivo`

**Arquivos:** `calcmetal/modelo.py` (227 l.), `calcmetal/arquivo.py` (120 l.), `calcmetal/materiais.py` (20 l.), `calcmetal/__init__.py`.

**Propósito:** representar o modelo estrutural em memória (unidades internas fixas) e convertê-lo a partir do JSON próprio do CalcMetal, aplicando nessa conversão os pré-processadores de carga (cargas móveis, painéis, vento) e as combinações.

### Convenções (🟢 `modelo.py:1-15`)
- Unidades internas sempre **kN, m, rad**; E e G em kN/m²; peso específico em kN/m³; fy/fu em kN/m² (MPa × 1000).
- Eixo local x da barra: de `ni` para `nf`.
  - Barra não vertical: y = Z_global × x (horizontal), z = x × y (aponta para cima).
  - Barra vertical: y = Y_global, z = x × y.
  - `beta` (graus) gira a seção em torno de x depois disso.
- `Iy` = inércia em torno do eixo local y (flexão no plano x-z, eixo forte quando a altura está em z).
- GDL por nó: (ux, uy, uz, rx, ry, rz).

### Constantes de vínculo (🟢 `modelo.py:22-25`, `arquivo.py:7-9`)
| Nome | Valor (6 GDL) | Nome JSON |
|------|---------------|-----------|
| `LIVRE` | todos livres | `"livre"` |
| `ENGASTE` | todos impedidos | `"engaste"` |
| `ARTICULADO` | translações impedidas | `"articulado"` |
| — | só uz impedido | `"rolete_z"` |
| `ROTULA` | libera My e Mz numa extremidade | `"rotula"` (em `lib_i`/`lib_f`) |

Também aceito: lista de 6 booleanos/0-1.

### Funções principais
| Função | Arquivo | Assinatura | Retorno |
|--------|---------|------------|---------|
| `carregar` | arquivo.py:18 | `(caminho)` | `Modelo` (lê UTF-8 com BOM) |
| `de_dict` | arquivo.py:24 | `(d: dict)` | `Modelo` |
| `Modelo.validar` | modelo.py:195 | `()` | `list[str]` de erros |
| `Modelo.gerar_combinacoes` | modelo.py:166 | `(somente=None \| 'ELS')` | — (preenche `combinacoes`) |
| `Modelo.casos` | modelo.py:185 | property | lista de casos com carga (PP primeiro) |
| `Secao.peso` | modelo.py:64 | property | kN/m |
| `materiais.material` | materiais.py:15 | `(nome)` | `Material` ou `ValueError` |

### Pipeline de `de_dict` (🟢 `arquivo.py:24-120`)
Ordem fixa — importa porque cada etapa depende da anterior:
1. `peso_proprio` (padrão `"PP"`; `null` desliga).
2. `materiais` do JSON.
3. `secoes`: valor `"auto"`/`null` resolve pelo nome (`secoes.por_nome`); senão propriedades A, Iy, Iz, J explícitas.
4. `nos` (apoio, molas, flag `travado` → `m.travados`).
5. `barras`: seção não declarada é resolvida pelo nome. Se o nome é "suspeito" (`secoes.nome_suspeito`), gera aviso. Material ausente cai em `material_padrao` e, se não existir, é buscado na tabela `ACOS`. `flambagem` da barra é mesclada sobre `flambagem_padrao`.
6. `cargas_nodais`, `cargas_barras` (campo `barra` aceita lista → replica a carga), `cargas_pontuais`.
7. `cargas_moveis` → `moveis.aplicar` (gera casos por posição e `acoes_moveis`).
8. `avisos_perfis` montados.
9. `paineis.aplicar` (cargas de área → cargas lineares nas barras).
10. `acoes` + `acoes_moveis`; `analise` → `opcoes_analise`.
11. `vento`: modo `"paineis"` → `vento.aplicar_paineis` (usa `camada` de cada barra); senão `vento.aplicar_portico`. Casos de vento entram em `acoes`.
12. `combinacoes` do usuário: `_tipo` explícito, senão `ELS_rara` se o nome começa com "ELS", senão `ELU`. Casos que não existem mais são descartados com aviso; combinação que fica vazia sai.
13. `gerar_combinacoes`: `true` substitui tudo; `"ELS"` gera só ELS e mantém as manuais. `combinacoes_desativadas` remove combinações automáticas pela **expressão** (`acoes.chave`), não pelo nome.

### Regras de negócio
- 🟢 Peso próprio, se não classificado, entra como `permanente`/`metalica` (`modelo.py:171-172`).
- 🟢 Todo caso com carga precisa de classificação em `acoes`, senão `ErroAcoes` (`modelo.py:173-175`).
- 🟢 Desativar todas as ELU é erro: "Todas as combinações ELU foram desativadas" (`arquivo.py:118-119`).
- 🟢 Peso linear da seção: `massa` (kg/m) ou `A × 7850`, vezes g = 9,80665 (`modelo.py:66`).
- 🟢 Validação (`modelo.py:195-227`): nó inexistente, `ni == nf`, seção/material inexistente, torção liberada nas duas pontas, axial liberado nas duas pontas, carga em nó/barra inexistente, combinação citando caso sem carga, modelo sem apoio nem mola.
- 🟢 `so_tracao`: tirante sai da análise se comprimido (implementação em `analise`).

### Material padrão (🟢 `modelo.py:29-35`)
E = 200 GPa, G = 77 GPa, γ = 78,5 kN/m³, fy = 250 MPa, fu = 400 MPa. Tabela `ACOS` com 20 aços (ASTM, COS-AR-COR, USI, ZAR...), busca sem diferenciar maiúsculas.

### Observações
- 🟡 `Modelo` recebe atributos dinâmicos fora do dataclass: `avisos_perfis`, `avisos_combinacoes`, `acoes_moveis`. Quem consome deve usar `getattr` com padrão.
- 🟡 `LIBS` só conhece `"nenhuma"` e `"rotula"`; os nomes `"inicio"/"fim"/"ambas"` do MCP são traduzidos antes, em `mcp_calcmetal.py` (`_aplicar_rotula`).

---

## Módulo `analise`

**Arquivos:** `calcmetal/elemento.py` (146 l.), `calcmetal/analise.py` (779 l.).

**Propósito:** análise linear elástica de pórticos espaciais pelo método da rigidez direta (elemento Euler-Bernoulli de 12 GDL), com 2ª ordem P-Δ/P-δ, tirantes só à tração, forças nocionais, envoltória e consultas de esforços e flechas ao longo das barras.

### Elemento (`elemento.py`) 🟢
| Função | Faz |
|--------|-----|
| `eixos_locais(pi, pj, beta)` | matriz R 3×3 dos eixos locais e L. Barra vertical quando \|x·Z\| > 0,9999. `ValueError` se L < 1e-9. |
| `matriz_transformacao(R)` | T 12×12 (R em 4 blocos). |
| `rigidez_local(E,G,A,Iy,Iz,J,L)` | rigidez clássica: EA/L, GJ/L, flexão em torno de z (uy, rz) e de y (uz, ry, sinais opostos). |
| `geometrica_local(N,L,...)` | rigidez geométrica consistente (6/5, L/10, 2L²/15, −L²/30) × N/L. N > 0 = tração. |
| `carga_equivalente_local(qa,qb,L)` | forças nodais de carga linear (uniforme + triangular). |
| `forca_pontual_local(P,a,L)` | funções de forma de Hermite. |
| `carga_parcial_local(qa,qb,L,a,b)` | trecho a..b por Gauss-Legendre de 5 pontos (exato para carga linear × cúbica). |
| `condensar(k,p,lib)` | condensação estática dos GDL liberados (rótulas). `ValueError("Liberacoes tornam a barra instavel")` se krr singular. |

**Decisão de projeto 🟢 (`elemento.py:63-67`):** o termo de torção N·(Iy+Iz)/A foi retirado da rigidez geométrica. Sem grau de empenamento, ele gerava "flambagem por torção pura" espúria com poucos kN em perfis formados a frio abertos (exemplo citado no código: banzo [75x40x1.2 com ~6 kN). A flambagem por torção e flexo-torção é verificada no dimensionamento (com Cw).

### Análise (`analise.py`)

#### Montagem (`Analise.__init__` → `_montar`) 🟢
1. `modelo.validar()`; erros → `ErroAnalise("Modelo invalido: ...")`.
2. Para cada barra: R e L com `beta + secao.alpha`; rigidez local; liberações.
   - **Treliça automática:** se My e Mz estão liberados nas duas pontas e a torção não, libera também a torção no fim (barra só axial) (`analise.py:239-240`).
3. Molas somadas na diagonal; matriz esparsa CSR.
4. Apoios → GDL restritos.
5. **Modelo plano XZ automático** (`_eh_plano_xz`): todos os nós com o mesmo y, sem `alpha`, `beta` múltiplo de 90°, sem cargas fora do plano → trava uy, rx, rz de todos os nós e avisa.
6. **Rotações sem rigidez** (nó só com barras rotuladas): autovalores do bloco 3×3 de rotação; λ < 1e-9·escala recebe rigidez artificial 1e-6·escala e aviso.
7. Fatoração LU esparsa (`splu`) de Kff. Pivô < 1e-11·máx ou não finito → `ErroAnalise("Estrutura hipostatica (mecanismo)")`.
8. Se falhar: `_estabilizar_rotacoes` (até 4000 GDL). Modo nulo com translação → erro com os GDL envolvidos; só rotação → rigidez desprezível e aviso.

#### Cargas por caso (`_montar_vetor_cargas`) 🟢
- Nodais somadas direto.
- Distribuídas: global → local por R; barra inteira ou trecho a..b.
- **Peso próprio** (caso `caso_peso_proprio`): q = −A·γ em z global em todas as barras.
- Pontuais: global → local; `a` limitado a [0, L].
- Forças equivalentes condensadas pelas liberações da barra e levadas ao global.
- Cache por `(caso, bruto)`.

#### Resolução 🟢
- `caso(nome)`: u = LU⁻¹ P; reações = (K u − P) nos GDL restritos, menos a parcela das molas nos GDL livres; forças de extremidade = k_loc · T · u − p_eq.
- `combinacao(nome)`: superposição linear dos casos × fatores. Com tirantes → `_combinacao_so_tracao`.
- `resultado(nome)`: variante de 2ª ordem (se mapeada) → combinação → caso.

#### Tirantes só à tração (`_combinacao_so_tracao`) 🟢
Iteração de conjunto ativo (até 40): tirante com alongamento < −1e-12 fica com 1e-6 da rigidez axial; repete até o conjunto não mudar. Não estabilizou → aviso. Casos isolados continuam lineares (aviso no início).

#### 2ª ordem (`_resolver_2a`, `segunda_ordem`) 🟢
- Iteração em N: K = redução·k_full + N·Kg(N=1), condensada; até 80 iterações, tolerância 1e-7 relativa.
- N da barra = (f6 − f0)/2; tirante comprimido tem N = 0 e rigidez axial desligada.
- Fatoração falha → `ErroAnalise("INSTABILIDADE: a estrutura perde a rigidez em 2a ordem")`.
- Não convergiu → `ErroAnalise("2a ordem nao convergiu - possivel instabilidade global")`.
- Até 3000 GDL: Cholesky de Kff; falha → "matriz de rigidez tangente nao positiva definida".

#### Forças nocionais e deslocabilidade (`preparar_segunda_ordem`) 🟢 — NBR 8800 4.9.7.1
- Direções: X se há extensão em x; Y se há extensão em y e o modelo não é plano XZ.
- Força nocional por nó = **0,003 × carga gravitacional** do nó (`analise.py:565`), no sentido da resultante horizontal, ou nos dois sentidos se ela for nula. Nome da variante: `"<comb> NX+"`, `"NX-"`, `"NY+"`...
- **B2** = deslocamento horizontal máx. de 2ª ordem / 1ª ordem, por variante.
- Classe: **pequena** se B2máx ≤ 1,1; **média** se ≤ 1,4; **grande** acima (aviso: "exige analise rigorosa").
- Redução de rigidez `auto`: 1,0 se pequena, **0,8** se média ou grande.
- ELS em 2ª ordem sem imperfeições nem redução.

#### Esforços ao longo da barra (`Resultado.esforcos`) 🟢
- Integra numa malha fina de 801 pontos (trapézios acumulados) e interpola nos pontos pedidos. Cache por (barra, n).
- N > 0 = tração. Convenção vetorial de face positiva.
- Flechas: integração dupla da curvatura com os deslocamentos das pontas como condição de contorno.
- **P-δ interno** (se `N2`):
  - tração: solução direta por diferenças finitas (tridiagonal, `solve_banded`), porque a iteração simples diverge para N > π²EI/L²;
  - compressão: iteração simples (até 100); se diverge, usa os momentos de 1ª ordem e avisa que a barra flamba (ela reprova na compressão no dimensionamento).
  - Correção documentada (`analise.py:121-125`): desconta N·(u − u(0)) e não N·(u − corda), senão sobrava N·Δ na ponta final.
- `flecha_relativa`: maior flecha em relação à corda, planos y e z locais.

#### Envoltória (`envoltoria(nomes, n=41)`) 🟢
Mín./máx. por componente (N, Vy, Vz, T, My, Mz) com a combinação que os gera; flecha relativa máx.; reações por GDL; deslocamento máx. por nó.
**Casos locais de vento** (`acoes[caso]['local']`, cpe médio): combinações que os contêm só entram nas barras receptoras (`info_vento.barras_locais`) e ficam fora das reações e dos deslocamentos.

### Erros e avisos
| Tipo | Mensagem (início) | Origem |
|------|-------------------|--------|
| ErroAnalise | "Modelo invalido:" | `__init__` |
| ErroAnalise | "Estrutura hipostatica (mecanismo)" | `_fatorar`, `_estabilizar_rotacoes` |
| ErroAnalise | "INSTABILIDADE: ..." | `_resolver_2a` |
| ErroAnalise | "2a ordem nao convergiu" | `_resolver_2a` |
| aviso | "Modelo plano XZ sem cargas fora do plano" | `_montar` |
| aviso | "Rotacoes sem rigidez estabilizadas" | `_montar` |
| aviso | "barra(s) so a tracao (tirantes)" | `__init__` |
| aviso | "Estrutura de GRANDE deslocabilidade" | `preparar_segunda_ordem` |
| aviso | "compressao N = ... acima da carga critica" | `esforcos` |

### Observações
- 🟡 Desempenho tratado no código: cache de vetores de carga, de esforços e de dados fixos da 2ª ordem; integração vetorizada (comentário: "era o gargalo da envoltoria").
- 🔴 `_eh_plano_xz` lê `m.plano_automatico` via `getattr` (padrão True), mas esse campo não existe no dataclass nem no JSON lido por `arquivo.py`. Não está claro quem o define.
- 🟡 Em `_eh_plano_xz`, os ramos `global` e `local` de carga distribuída têm a mesma condição: carga local em y também tira o modelo do plano, o que é conservador.

---

## Módulo `secoes`

**Arquivos:** `calcmetal/secoes.py` (765 l.), `calcmetal/dados/catalogo.json`, `calcmetal/dados/perfis_usuario.json`, `perfil.py` (CLI de consulta).

**Propósito:** calcular as propriedades geométricas das seções (motor de parede fina e composição de retângulos), construir cada família de perfil a partir das dimensões, interpretar o perfil pelo nome e manter o catálogo e os perfis do usuário.

### Convenções 🟢 (`secoes.py:1-15`)
- Sistema da seção: plano y-z; z = altura (alma em z), y = horizontal. Igual ao eixo local da barra com beta = 0.
- **Entradas em mm, saídas em m** (A m², I/J m⁴, Cw m⁶, W m³).
- Formados a frio (NBR 6355): parede fina pela linha média, cantos arredondados com raio interno `ri` (padrão `ri = t`, `FATOR_RI = 1.0`), cada canto discretizado em 8 segmentos (`NSEG_ARCO`).
- Laminados/soldados: composição de retângulos sem raios de concordância, ou valores de catálogo.
- Propriedades nos **eixos principais** (y', z'); `alpha` = giro dos eixos principais em relação aos geométricos. A análise usa `beta + alpha`.
- ρ aço = 7850 kg/m³; `massa = A × 7850`.

### Algoritmos 🟢
| Função | Algoritmo |
|--------|-----------|
| `arredondar(pts, rm)` | troca cada canto da poligonal por arco de raio rm (linha média); reduz o raio se a tangente passar da metade do segmento. |
| `parede_fina(cadeias, setorial=True)` | A, centroide e inércias por integral exata de funções lineares por segmento (`_int2`); J aberto = Σ L·t³/3; J fechado (Bredt) = 4·Am² / Σ(L/t). Centro de cisalhamento e Cw por **coordenada setorial**, só para uma única cadeia aberta. Fibras extremas = linha média ± t/2. |
| `_finalizar(...)` | eixos principais: θ = ½·atan(2Iyz/(Izz−Iyy)); com eixos inclinados, y' é sempre o eixo forte. Wy, Wz pelas fibras extremas; r0 = √(ry² + rz² + y0² + z0²). |
| `retangulos(rets, J, Cw, sc)` | Steiner por retângulo; J aproximado = Σ lo·cu³·(1/3 − 0,21·cu/lo·(1 − cu⁴/(12·lo⁴))) quando não é informado. |

### Famílias (`FAMILIAS`, construtores) 🟢
| Código | Perfil | Dimensões (mm) | ri | Construtor |
|--------|--------|----------------|----|-----------|
| Ue | U enrijecido FF | bw, bf, D, t | sim | `u_enrijecido` |
| U | U simples FF | bw, bf, t | sim | `u_simples` |
| Ze | Z enrijecido 90° FF | bw, bf, D, t | sim | `z_enrijecido` |
| Z | Z simples FF | bw, bf, t | sim | `z_enrijecido` com D = 0 |
| Cr | Cartola FF | bw, bf, D, t | sim | `cartola` |
| L | Cantoneira FF | b1, b2, t | sim | `cantoneira_ff` |
| TR | Tubo retangular / BOX | h, b, t | sim | `tubo_retangular` (Cw = 0) |
| CA | Caixa 2 Ue | bw, bf, D, t | sim | `caixa_2ue` (Cw = 0) |
| IE | I enrijecido 2 Ue | bw, bf, D, t | sim | `i_enrijecido` |
| 2L | 2 cantoneiras costa com costa | b1, b2, t, E | sim | `dupla_cantoneira` |
| 2U | I de 2 U costa com costa | bw, bf, t, E | sim | `duplo_u` |
| 2LF | 2 cantoneiras de frente (treliça) | b1, b2, t, E | sim | `cantoneiras_frente` |
| 2RED | 2 barras redondas afastadas | D, E | não | `barras_redondas_duplas` |
| CU | Caixa 2 U | bw, bf, t | sim | `caixa_2u` (Cw = 0) |
| I | I soldado | d, bf, tf, tw | não | `perfil_i` |
| ULAM | U laminado | d, bf, tf, tw | não | `u_laminado` |
| T | T | d, bf, tf, tw | não | `perfil_t` |
| LLM | Cantoneira laminada | b1, b2, t | não | `cantoneira_laminada` |
| TUBO | Tubo circular | D, t | não | `tubo_circular` (exato) |
| RET | Barra chata | b, h | não | `chapa` (exato) |
| RED | Barra redonda | D | não | `barra_redonda` (exato) |

### Fórmulas e aproximações 🟢
- I soldado: J = (2·bf·tf³ + (d − tf)·tw³)/3; Cw = tf·bf³·(d − tf)²/24.
- IE e 2U: Cw ≈ Iz·h0²/4, h0 = bw − t (duplamente simétrico, aproximação pelas mesas); J = 2 × J de um perfil.
- 2L: J = 2·J₁; Cw = 0 (empenamento desprezível); centro de cisalhamento no encontro das abas.
- 2LF: Cw = 2·Iyy₁·c² (cada cantoneira fletindo com o giro do par); `espacado = True`.
- 2RED: A = 2A₁, Iy = 2I₁, Iz = 2(I₁ + A₁c²), J = 4I₁, Cw = 2I₁c²; `espacado = True`.
- U laminado: Cw e centro de cisalhamento pela linha média com espessuras diferentes (`parede_fina` com t por segmento).

### Perfis compostos (`_composto`) 🟢
Atributos dinâmicos acrescentados à `Secao`: `r_comp` (menor raio de giração de um perfil isolado), `componente`, `secao_componente`, `espacado` (True em 2LF e 2RED: sem ligação a cada `a`, trabalham como 2 barras isoladas). Usados pelo dimensionamento (verificação das ligações entre perfis).

### Regra do afastamento (`_livre`) 🟢
- No editor de perfis, o último campo dos compostos é a **largura total E** do conjunto; E = 0 = encostados. Afastamento livre = E − ocupado (2·b2, 2·bf ou 2·D).
- E menor que a soma dos dois perfis → `ValueError`.
- No **nome** (ex. `2L 60x40x2 e8`), `e` é o afastamento livre entre os perfis. São duas convenções diferentes para a mesma grandeza.

### Resolução pelo nome (`por_nome`) 🟢
Ordem de busca:
1. **Perfis do usuário** (`perfis_usuario.json`, nome exato ou com espaços normalizados).
2. **Catálogo** (`catalogo.json`): chave normalizada (`_chave`: maiúsculas, vírgula → ponto, `X` → ` X `). Tenta também o formato do mCalcLSF `W 150 24` → `W 150 X 24`. Tipos aceitos: W, HP, IPE, HE, HL, HD, CS, CVS, VS, I lam, U lam, L lam, WT. Os valores de catálogo (`props`) prevalecem sobre o cálculo sem raios; `fonte = "catalogo (...)"`.
3. **Compostos** por regex `2L`, `2LF`, `2U`, `2RED` (+ `e` opcional).
4. **Tipo + números**: U/[, UE/UENR, CR/CART, ZE/ZS/Z90, Z (3 ou 4), L/LFF (2 ou 3), BOX/TR/TQ (3; BOX/TQ com 2 = quadrado), TUBO/TC, CA, CU, IENR/IE, I/VS/CS/CVS/PS, LLM/LLAM, ULAM, T/WT, RET/CH/FB, RED/BR.
5. Não reconhecido → `ValueError("Perfil ... nao reconhecido (tipo X com N dimensoes)")`.

Detalhes 🟢: `L 50x2` = abas iguais; `L 60x40x2` = b1 60, b2 40; `RET 50 x 6.35` cria `chapa(b = 6.35, h = 50)` (o 1º número é a altura).

### `nome_suspeito(nome)` 🟢
True quando o nome não está nos perfis do usuário nem no catálogo e sobra texto além do tipo, das dimensões e do `e`. Exemplo do código: `2L 30 x 2.25 (meu)` depois que o perfil do usuário foi renomeado. Gera aviso em `arquivo.de_dict`.

### Perfis do usuário 🟢
- `construir(nome, familia, dims, ri)`: valida família, número de dimensões, finitas e > 0 (só o `E` dos compostos pode ser 0).
- `salvar_perfil_usuario`: normaliza espaços, valida construindo, grava `{familia, dims, ri?}` em `perfis_usuario.json` (indent 1, UTF-8).
- `excluir_perfil_usuario`: remove ou `ValueError("Perfil ... nao encontrado")`.

### Observações
- 🟡 `catalogo()` usa cache global `_CATALOGO`: mudanças em `catalogo.json` só valem depois de reiniciar o processo (ou chamar `/api/recarregar`, a confirmar no módulo `servidor-http`).
- 🟡 `perfis_usuario()` relê o arquivo a cada chamada (sem cache); `por_nome` chama `_do_usuario` primeiro, então cada resolução de nome lê o disco.
- 🔴 `perfis_usuario.json` é gravado sem escrita atômica: uma falha no meio da gravação corrompe o arquivo, e `perfis_usuario()` devolve `{}` em silêncio (`except (OSError, ValueError)`).

---

## Módulo `dimensionamento`

**Arquivos:** `calcmetal/dimensionamento/comum.py` (202 l.), `fsm.py` (213 l.), `nbr14762.py` (233 l.), `nbr8800.py` (235 l.), `verificar.py` (348 l.), `calcmetal/dados/fsm_cache.json`.

**Propósito:** verificar cada barra no ELU (NBR 14762:2010 para formados a frio, NBR 8800:2024 para laminados e soldados) e no ELS (flechas e deslocamentos, NBR 8800:2024 Tabela B.1), a partir dos esforços da `Analise`.

### Escolha da norma (`comum.norma_da_secao`) 🟢
- **NBR 14762** se `tipo` ∈ {U, Ue, Cr, Z, Ze, L, TR, CA, IE, 2L, 2U, CU, 2LF}.
- **NBR 8800** para todos os outros (W, HP, IPE, HE, HL, HD, CS, CVS, VS, PS, I, U lam, L lam, T/WT, TC, RET, RED, 2RED).
- 🟡 TUBO circular (TC) e barras maciças vão para a NBR 8800 mesmo quando formados a frio.

### Funções comuns (`comum.py`) 🟢
| Função | Fórmula / regra |
|--------|-----------------|
| `cargas_globais` | Ny = π²EIy/Ly², Nz = π²EIz/Lz², Nt = (π²ECw/Lt² + GJ)/r0². Ne = menor raiz real positiva da cúbica de flexo-torção r0²(Ny−N)(Nz−N)(Nt−N) − N²y0²(Nz−N) − N²z0²(Ny−N) = 0 (adimensionalizada); seção duplamente simétrica → min(Ny, Nz, Nt). |
| `momento_critico_flt` | Me = Cb·r0·√(N·Nt), N do outro eixo. Perfis Z/Ze: × 0,5. |
| `parametro_j` | parâmetro de monossimetria j (NBR 14762 Anexo E), integrado na geometria (Simpson nas cadeias, Gauss 2×2 nos retângulos), cache em `sec._j`. |
| `momento_critico_cantoneira` | Me = N·[√(j² + r0²Nt/N) − \|j\|] (sentido desfavorável, Cm = 1); j ≈ 0 → fórmula clássica com Cb. |
| `cb(M)` | Cb = 12,5·Mmáx / (2,5Mmáx + 3MA + 4MB + 3MC) ≤ 3,0; M ≈ 0 → 1,0. |
| `chi_compressao(λ0)` | 0,658^(λ0²) se λ0 ≤ 1,5; senão 0,877/λ0². |
| `modulo_plastico` | Z por discretização (malha 40×40 em retângulos, passo 1 mm nas cadeias) com linha neutra plástica de áreas iguais; fórmulas fechadas para TC, RED, 2RED. |
| `ligacoes_composta` | barra composta comprimida: λi = a/ri ≤ ½·λmáx da composta; sem `a` → não verifica. |
| `barras_isoladas` | 2LF/2RED (`espacado`) sem `a` → resistência de 2 barras isoladas. |

### FSM — Método das Faixas Finitas (`fsm.py`) 🟢
- Formulação clássica (Cheung; Schafer/CUFSM): faixa com 8 GDL, apoio simples, 1 meia-onda, ν = 0,3. Integração de Gauss (5 pontos) na largura e analítica no comprimento.
- Problema de autovalor generalizado (Kg − μK)x = 0; λcr = 1/μmáx.
- Malha: 1ª cadeia não sólida da seção (compostos: só **um** perfil do par); arcos simplificados (pontos a menos de 0,5·hmin, hmin = perímetro/60); até 6 subfaixas por segmento.
- Curva de assinatura em 40 comprimentos log-espaçados de 0,05 a 30 × dimensão máxima.
- Casos de tensão de referência: `N`, `+My`, `-My`, `+Mz`, `-Mz` (1 na fibra mais comprimida).
- **1º mínimo = local; 2º mínimo = distorcional.** Sem mínimo → σ = ∞ (não governa).
- Cache em memória por `(nome, E)` e em disco (`fsm_cache.json`) por `nome|E|A|Iy|v1`.

### NBR 14762 (`nbr14762.py`) — MRD, Anexo C 🟢
Coeficientes: compressão γ = 1,20; flexão 1,10; tração 1,10 (escoamento), 1,35 (ruptura fora da ligação), 1,65 (ruptura na ligação); cortante 1,10.

| Esforço | Regra |
|---------|-------|
| Compressão | NcRe = χ·A·fy (χ por λ0 = √(A·fy/Ne)). Local MRD: λl ≤ 0,776 → NcRe; senão NcRe·(1 − 0,15/λl^0,8)/λl^0,8. Distorcional: λd ≤ 0,561 → A·fy; senão A·fy·(1 − 0,25/λd^1,2)/λd^1,2. NcRd = mín(global, local, distorcional)/1,20; modo `escoamento` se ≈ A·fy. |
| 2LF | NcRd ≥ 2 × NcRd de uma cantoneira; sem `a` vale exatamente 2 isoladas. |
| Tração (9.6.2) | mín(A·fy/1,10; An0/Ag·A·fu/1,35; Ct·An·fu/1,65 se informado ou calculado). |
| Ct (`ct_ligacao`) | todos conectados → 1,0. Cantoneira (L, 2L, 2LF): 1 − 1,2x/Lc ∈ [0,4; 0,9]. U/Ue/2U soldado: 1 − 0,36x/Lc ∈ [0,5; 0,9]. U parafusado: 1 − 1,2x/Lc ∈ [0,4; 0,9]. Outros perfis → erro "informe Ct_An". `x` automático = menor distância do centroide a uma face externa. Lc ≤ 0 → erro. |
| Flexão | FLT só em torno do eixo de maior inércia (exceto cantoneira: Anexo E). χFLT: λ0 ≤ 0,6 → 1; < 1,336 → 1,11(1 − 0,278λ0²); senão 1/λ0². Local: MRD como na compressão. Distorcional: λd ≤ 0,673 → W·fy; senão W·fy(1 − 0,22/λd)/λd. Menor entre os sentidos + e −; MRd = mín/1,10. |
| Cortante | h/t ≤ 1,08√(Ekv/fy) → 0,6fy·h·t; ≤ 1,4√ → 0,65t²√(kv·fy·E); senão 0,905E·kv·t³/h. kv = 5,0 (almas enrijecidas), 1,2 (mesas/abas livres). Nº de almas por tipo (`_almas`). |
| Interação | N+M (9.9): \|N\|/NRd + \|My\|/MyRd + \|Mz\|/MzRd. M+V alma (9.8.4): √((My/M0)² + (Vz/VzRd)²), M0 = MyRd sem FLT. |

### NBR 8800 (`nbr8800.py`) 🟢
γa1 = 1,10.
- **Fator Q (Anexo F):** Qs por elementos AL (grupos 3 cantoneira, 4 mesa laminada, 5 mesa soldada com kc = 4/√(h/tw) ∈ [0,35; 0,76], 6 alma de T); Qa por largura efetiva da alma (AA, ca = 0,34). Tubo circular: D/t > 0,45E/fy → erro "fora do escopo".
- **Compressão:** NcRd = χ·Q·A·fy/1,10, λ0 = √(Q·A·fy/Ne).
- **Flexão:** Mpl = mín(Z·fy, 1,5·W·fy); σr = 0,3fy.
  - I/H/U lam, eixo forte: FLT (λp = 1,76√(E/fy), λr pela fórmula com β1, Mcr com Cb), FLM, FLA. **Alma esbelta (h/tw > 5,70√(E/fy)) → erro "Anexo H nao implementado".**
  - Eixo fraco: só FLM.
  - TC: FLL por D/t. RET/RED/2RED: plastificação (+ FLT simplificada em RET no eixo forte).
  - L lam e T: **simplificado** (χFLT × W·fy com Me da NBR 14762) — o próprio código marca "CONFERIR".
- **Cortante:** λp = 1,10√(kvE/fy), λr = 1,37√. I: alma Aw = d·tw, kv = 5; mesas 2·bf·tf, kv = 1,2. TC: 0,6fy·A/2. RET: 0,6fy·A/1,5. RED: 0,6fy·A·3/4.
- **Tração:** mín(A·fy/1,10; Ct_An·A·fu/1,35).
- **Interação (5.5.1.2):** NSd/NRd ≥ 0,2 → r + 8/9(my + mz); senão r/2 + my + mz.

### Verificação de cada barra (`verificar.py`) 🟢

#### Parâmetros por barra (`flambagem` no JSON)
Ky, Kz, Kt (padrão 1,0); Ly, Lz, Lt explícitos prevalecem; Lb (padrão = Lz); Cb fixo; Ct_An; `ligacao`; An0_Ag; `a` (compostos); `aplicacao` (`centro`/`superior`/`inferior`).

#### Comprimentos (`comprimentos`, `comprimentos_travados`)
- Ly = Ky·L. Lz e Lt = distância entre **nós travados** (`travado`) se houver, senão L.
- A distância entre travados segue a linha da barra pelas barras alinhadas (desvio ≤ 25°, a mais alinhada) até um nó travado, apoio ou ponta livre.

#### Cb
1. Cb informado → fixo.
2. Balanço, carga `superior` ou trecho travado maior que a barra → 1,0.
3. Lb < L → Cb de cada trecho (travamentos supostos igualmente espaçados), menor dos dois trechos no ponto de travamento.
4. Senão → `cb()` do diagrama de My.

#### Carga desestabilizante
`aplicacao = "superior"` (padrão para função `terca`): Cb = 1,0 e Lb, Lt da FLT × **1,2** (aproximação AS 4100).

#### ELU
- Para cada combinação ELU e cada um dos n = 21 pontos: todas as verificações da norma; guarda a pior taxa e, por verificação, a taxa máxima com combinação, x, Cb e esforços concomitantes.
- **Esbeltez:** KL/r ≤ 200 na compressão **reprova**; L/r ≤ 300 na tração só informa. Esforço axial < 0,1 % de A·fy = nulo.
- Erro de resistência (`ValueError`, `ZeroDivisionError`) → `r['erro']` e a barra não é verificada.

#### ELS
| Função | Limite padrão (L/…) |
|--------|---------------------|
| viga, viga_cobertura, terca, travessa | 250 |
| viga_piso | 350 |
| viga_apoia_pilar | 500 |
| balanco | 250 sobre **2L** |
| pilar | 300 (deslocamento horizontal entre pontas) |
| pilar_andar | 500 entre pisos + **H/400** do topo da prumada |
| pilar_fechamento | 250 |
| diagonal | 0 (não verifica) |

Função automática: barra de treliça (My e Mz liberados nas 2 pontas) → `diagonal`; vertical → `pilar_andar` se o modelo tiver vigas em 2 ou mais níveis (`multipavimento`), senão `pilar`; ponta livre → `balanco`; demais → `viga`.

Prévia de troca de perfil (`sec` diferente): usa os mesmos esforços e escala as flechas pela razão das inércias (`els.aprox = True`).

### Avisos
- Perfis compostos (2L, 2LF, 2U, CU, IE): FSM calcula só um perfil do par; a interação entre os dois não é considerada.

### Observações
- 🟡 NBR 8800 ignora `ligacao` e `An0_Ag` na tração (só usa `Ct_An`, padrão 1,0); a NBR 14762 calcula Ct pela ligação. Comportamentos diferentes para o mesmo JSON.
- 🟡 Cache FSM em memória por `(nome, E)`, sem as dimensões: se um perfil do usuário for editado mantendo o nome, o mesmo processo reutiliza as tensões críticas antigas. O cache em disco inclui A e Iy e não tem esse problema.
- 🟡 `fsm_cache.json` é regravado inteiro a cada perfil novo, sem escrita atômica; erros de gravação são ignorados.
- 🟡 Entradas lidas do cache em disco não trazem a `curva` de assinatura (só local e distorcional).
- 🟡 Linha duplicada sem efeito em `verificar.py:257-258` (`cbs = [1.0] * n`).

---

## Módulo `acoes`

**Arquivo:** `calcmetal/acoes.py` (136 l.).

**Propósito:** classificar os casos de carga e gerar as combinações normais ELU e ELS (NBR 8681:2003 / NBR 8800:2024, Tabelas 1 e 2).

### Classificação de um caso (`_info`) 🟢
- `{"natureza": "permanente", "categoria": <GAMA_G>, "gama"?: [desf, fav]}`
- `{"natureza": "variavel", "categoria": <PSI>, "grupo"?: str, "psi"?: [ψ0, ψ1, ψ2], "gama"?: γq}`
- Categoria inválida → `ErroAcoes` com a lista de opções. Variável com `psi` explícito aceita categoria livre.
- `grupo` padrão = nome do próprio caso. **Casos do mesmo grupo são mutuamente exclusivos** (ex.: ventos em direções diferentes, posições de carga móvel).

### Coeficientes 🟢 (conferidos no código "com a imagem da Tabela 1 em 2026-11-17")
| Permanente (`GAMA_G`) | desfav. | fav. |
|-----------------------|---------|------|
| metalica | 1,25 | 1,0 |
| pre_moldada, industrializados | 1,30 | 1,0 |
| moldada_local, agrupadas | 1,35 | 1,0 |
| industrializados_adicoes | 1,40 | 1,0 |
| geral | 1,50 | 1,0 |
| indireta | 1,20 | 0,0 |

γq (`GAMA_Q`): vento 1,4; temperatura 1,2; temperatura_equipamentos 1,5; truncada 1,2; demais **1,5**.

| Variável (`PSI`) | ψ0 | ψ1 | ψ2 |
|------------------|----|----|----|
| uso_residencial | 0,5 | 0,4 | 0,3 |
| uso_comercial | 0,7 | 0,6 | 0,4 |
| deposito | 0,8 | 0,7 | 0,6 |
| cobertura | 0,8 | 0,7 | 0,6 |
| vento | 0,6 | 0,3 | 0,0 |
| temperatura, temperatura_equipamentos | 0,6 | 0,5 | 0,3 |
| truncada | 0,8 | 0,7 | 0,6 (o código pede para conferir) |
| passarela | 0,6 | 0,4 | 0,3 |
| viga_rolamento | 1,0 | 0,8 | 0,5 |
| ponte_rolante_pilares | 0,7 | 0,6 | 0,4 |

### Geração (`gerar(casos)`) 🟢
- **ELU** = Σγg·G + γq1·Q1 + Σγqj·ψ0j·Qj.
  - Para cada variável principal Q1: uma combinação só com ela e uma para cada escolha de **um caso de cada um dos outros grupos** (produto cartesiano) como secundário.
  - Q1 de categoria `vento`: combinação extra com **todas as permanentes favoráveis** (γf, sucção) e sem secundárias.
  - Sem variáveis: só permanentes desfavoráveis.
- **ELS_rara** = ΣG + Q1 + Σψ1j·Qj.
- **ELS_freq** = ΣG + ψ1·Q1 + Σψ2j·Qj.
- **ELS_qp** = ΣG + Σψ2j·Qj, um caso de cada grupo.
- Fatores arredondados a 6 casas; fatores nulos saem; combinações repetidas (mesmo tipo e fatores) são descartadas.
- Nomes `ELU01`, `ELU02`, ..., `ELS_rara01`... por ordem de geração. Saída: `{nome: {tipo, fatores, descricao}}`.

### `chave(f)` 🟢
Identificador estável da combinação, independente do nome e da ordem: `"1.25*CP + 1.5*SC"` (ordenado, sem chaves que começam com `_`, sem zeros). É o que `combinacoes_desativadas` guarda.

### Observações
- 🟡 Nas ELU, as permanentes são **todas desfavoráveis ou todas favoráveis** (esta só com vento principal). Não há combinação com parte das permanentes favorável e parte desfavorável, nem permanente favorável com variável principal que não seja vento.
- 🟡 As secundárias entram sempre como "nenhuma" ou "uma de **cada** outro grupo"; subconjuntos de grupos (ex.: só um dos dois grupos secundários) não são gerados. Quando uma variável secundária alivia a barra, a combinação sem ela só existe na forma "só a principal".
- 🟢 Por isso os nomes `ELU01...` mudam quando se acrescenta ou remove um caso; o programa identifica combinações desativadas pela `chave`, não pelo nome.

---

## Módulo `vento`

**Arquivo:** `calcmetal/vento.py` (1021 l., o maior módulo do núcleo).

**Propósito:** gerar os casos de vento da NBR 6123:2023 para edificações de planta retangular com telhado de uma ou duas águas, em dois modos (pórtico plano e painéis 3D), e produzir a memória de cálculo em texto e em dados para a interface.

### Fórmulas 🟢
- Vk = V0 · S1 · S2 · S3; q = 0,613 · Vk² (N/m²) → kN/m².
- **S1** informado, ou `s1_talude(z, d, θ)` (item 5.2-b, ponto B): θ ≤ 3° → 1,0; 6° ≤ θ ≤ 17° → 1 + (2,5 − z/d)·tg(θ − 3°); θ ≥ 45° → 1 + (2,5 − z/d)·0,31; interpolação linear entre as faixas; nunca < 1,0. Vale (5.2-c) → 0,9 (só na memória).
- **S2** = b · Fr · (z/10)^p (Tabelas 1 e 2), z limitado a zg; **categoria V: S2 constante até 10 m** (5.3.3).
- Classe automática pela maior dimensão max(a, b, z): A ≤ 20 m, B ≤ 50 m, C > 50 m.
- **S3** (Tabela 4, edição 2023, grupos renumerados): 1 → 1,11; 2 → 1,06; **3 → 1,00 (padrão)**; 4 → 0,95; 5 → 0,83.
- Ce = Cpe − Cpi; p = Ce · q; (+) pressão para dentro, (−) sucção. **Cpi padrão = [0; −0,3]**, cada valor gera um caso.

### Tabelas transcritas 🟢 (conferidas no código "com o texto da NBR 6123:2023 (2026-11-17)")
- `TAB1`: b, p por categoria I–V e classe A/B/C; zg = 250/300/350/420/500 m. `FR`: A 1,00; B 0,98; C 0,95.
- `TAB4` (= Tabela 6, paredes): por faixa h/b (≤ 1/2; ≤ 3/2; ≤ 6) e a/b (3/2 ou 2, interpolado): A1B1, A2B2, C, D (α = 0), A, B, C1D1, C2D2 (α = 90), médio.
- `TAB5` (= Tabela 7, duas águas): por faixa h/b e θ: EF, GH (α = 90), EG, FH (α = 0).
- `TAB8` (= Tabela 8, uma água, θ 5–30°): 90H, 90L, 45H, 45L, 0a, 0b, −45H, −45L, −90H, −90L.
- `CPE_MEDIO_TAB7`: envoltória do cpe médio da Tabela 7 (None = não tabelado); uma água: −2,0.
- **h/b > 6 → `ErroVento`** ("fora das Tabelas 6/7").
- Os nomes `TAB4`/`TAB5` seguem a numeração da edição de 1988; os comentários indicam a de 2023.

### Modo pórtico (`aplicar_portico`) 🟢 — JSON `vento` sem `modo`
- Entrada: V0, S1, categoria (padrão IV), classe (padrão auto), grupo_S3, **a, b, h** (dimensões reais da edificação), `largura_influencia` (m), `zona` (`intermediaria`/`extremidade`), cpi, `barras` {parede_esq, parede_dir, telhado_esq, telhado_dir}, `cpe_paredes`/`cpe_telhado` (substituem a tabela), `z` opcional.
- a e b trocados se a < b. z para S2 = `z` informado ou a maior cota das barras com vento.
- θ = média das inclinações das barras do telhado.
- Situações: **V90E** (vento da esquerda: A, B, EF, GH), **V90D** (espelhado), **V0** (longitudinal: paredes A1B1 ou A2B2 conforme a zona; águas EG ou FH).
- Carga por barra = Ce · q · L_influência na normal **para dentro** (`_normal_interna`: paredes por x em relação ao centro; telhado com normal apontando para baixo).
- Casos `"<sit> cpi<±0.0>"` classificados como `variavel/vento/grupo vento` (todos exclusivos entre si).
- `identificar_barras(m)`: detecta paredes (barras quase verticais nas extremidades em x, nascendo na base, altura ≥ máx(2 m; ½ altura)) e telhado (barras inclinadas sem outra acima). Avisa se o modelo não está no plano XZ, se não achou telhado ou pilares. 🟡 Usada pelo assistente (servidor/MCP), não por `aplicar_portico`.

### Modo painéis (`aplicar_paineis`) 🟢 — JSON `vento.modo = "paineis"`
- Painéis com papel `parede`/`telhado` (`papeis` no JSON ou automático: normal quase horizontal → parede). Nenhum → erro.
- a, b, h, z automáticos a partir dos contornos (h = menor cota do telhado − z0; z = maior cota − z0), ou informados.
- **4 direções** V+X, V−X, V+Y, V−Y × cada Cpi.
- Paredes: barlavento (n·w < −0,7) → C ou A; sotavento (> 0,7) → D ou B; demais laterais → A1B1/A2B2 ou C1D1/C2D2, conforme o vento seja paralelo à maior dimensão (α = 0) ou não, e a zona.
- Telhado:
  - **uma água** (todas as descidas no mesmo sentido): Tabela 8 — α = 90/−90 por metade alta/baixa (cota média), α = 0 por faixa até b/2 do oitão de barlavento. `cpe_uma_agua` no JSON força um valor uniforme (compatibilidade).
  - **duas águas**: paralela à cumeeira → EG (extremidade) ou FH; água contra o vento → EF; a favor → GH.
- Cpe pode ser função do ponto; a distribuição vai para as barras receptoras via `paineis.distribuir`.

### Casos locais VLOC (cpe médio) 🟢 — só no modo painéis, `cpe_medio` padrão true
- Item 6.1.1: zonas de alta sucção junto às arestas, **só para vedações e seus apoios** (terças, travessas).
- q com **classe A** (elementos de vedação).
- Paredes: cpe médio da Tabela 6 numa faixa d = mín(0,2b; h) das arestas verticais.
- Telhado: cpe médio (Tabela 7 interpolada ou −2,0 em uma água) numa faixa y = mín(h; 0,15b) ao longo do contorno de cada água.
- Fora das faixas: **envoltória** (menor Ce) das 4 direções.
- Casos `"VLOC cpi..."` com `local: true`; as barras receptoras vão para `info.barras_locais`. A análise e o dimensionamento usam essas combinações só nessas barras.
- 🟡 O próprio código pede "CONFERIR" as larguras das faixas.

### Memória de cálculo 🟢
- `memoria(info)` (alias `relatorio`): texto passo a passo com fórmulas, números substituídos e item/tabela da norma, decimal com vírgula. Seções: dados de entrada, S1, S2, classe, S3, Vk, q, Tabelas 6/7/8 com interpolação, Cpe por situação, Cpi, cargas por região ou painel, VLOC.
- `memoria_dados(info)`: os mesmos passos em estrutura de dados para `web/memoria_vento.js` (inclui curva S2(z) com 40 pontos).
- `info` antigo sem `entrada` → memória resumida.

### Observações
- 🟡 No modo pórtico não há casos VLOC (cpe médio): as terças e travessas de um pórtico plano não recebem a sucção local das bordas.
- 🟡 No modo pórtico, os Cpe das paredes usam o `h` informado, mas S2 usa a maior cota das barras; os dois podem divergir de propósito (beiral × topo).
- 🟢 Todos os casos de vento estão no mesmo `grupo: "vento"` e, portanto, nunca são combinados entre si.

---

## Módulo `cargas`

Arquivos: `calcmetal/paineis.py` (383 linhas), `calcmetal/moveis.py` (112 linhas). Testes: `tests/test_paineis.py`, `tests/test_cargas_moveis.py`.

Os dois arquivos transformam cargas "de alto nível" do JSON em cargas de barra do `Modelo`. Os dois rodam dentro de `arquivo.de_dict` 🟢 (`arquivo.py:68-81`): primeiro `moveis.aplicar` (só se houver `cargas_moveis`), depois `paineis.aplicar` (sempre). Depois `m.acoes` recebe `m.acoes_moveis`.

### Painéis de carga (`paineis.py`) 🟢

Carga por área (kN/m²) num polígono plano definido por nós. Ela vai para as barras receptoras como cargas lineares globais.

#### Geometria (`geometria(m, painel)`) 🟢 `paineis.py:96-116`
- Nós inexistentes ou menos de 3 nós distintos: `ValueError`.
- Plano médio por SVD (`_plano`): centro = média; normal = 3º vetor singular, orientada com nz ≥ 0 (desempate por ny, nx); e1 = 1º vetor singular, e2 = n × e1.
- Coplanaridade: desvio máximo ≤ máx(`TOL_PLANO` = 0,02 m; 0,5 % da maior dimensão). Senão, erro "crie um painel por água".
- Contorno = **casco convexo** 2D (Andrew, anti-horário) dos nós projetados. A ordem dos nós no JSON não importa, e um painel côncavo vira convexo.
- Área = fórmula do laço (shoelace) no plano, ou seja, área real inclinada.

#### Barras receptoras (`receptoras`) 🟢 `paineis.py:119-162`
- Candidatas: as duas pontas a ≤ máx(TOL_PLANO; 1 mm) do plano, e ponto médio dentro do contorno (tol 1e-4).
- `receptoras.barras` (lista de ids): filtra candidatas por id.
- `receptoras.camada`: filtra pela camada da barra (`camadas` vem de `barras[].camada` no JSON).
- Distribuição em 2 direções: todas as candidatas.
- Automático (1 direção): para cada candidata, peso = soma dos comprimentos das candidatas com ângulo a ≤ `ANG_PARALELO` = 10°. A de maior peso define a direção predominante. Ficam as paralelas a ela; as outras vão para `ignoradas` (ex.: banzos).
- 🟡 Barra escolhida por id mas fora do plano é descartada sem aviso.

#### Distribuição em 1 direção (`distribuir`) 🟢 `paineis.py:237-308`
1. Para cada receptora, 21 pontos (`amostras`) ao longo da barra. Em cada ponto, `_largura2` dá a faixa de influência para os dois lados da perpendicular `d`:
   - distância até a borda do contorno (`_cruza` com cada aresta);
   - distância até a receptora vizinha;
   - vizinha antes da borda (ou sobre ela): metade da distância; senão, até a borda (beiral, balanço da telha);
   - ponto fora do contorno: largura 0.
2. Conferência: área distribuída = Σ ∫ largura ds (trapézios). Diferença > 2 % da área do painel gera aviso "confira se as barras receptoras cobrem o painel".
3. Para cada carga do painel (ignora valor 0 ou sem caso):
   - Vetor: `Z` = (0, 0, −1); `normal` = −n (valor > 0 = pressão contra a estrutura); `dentro` = ±n apontando para `centro` (padrão: centro do painel), uso do vento.
   - `area = projetada`: fator |nz| (kN/m² de projeção para kN/m² de superfície).
   - q(s) = valor · fator · largura(s). Com `funcao` (uso interno do vento, f(ponto 3D) → kN/m²), integra f ao longo da faixa com `NSUB_FAIXA` = 24 subdivisões.
   - **Trapézio equivalente**: F = ∫q dx, Mo = ∫q·x dx; qf = 6(Mo − F·L/3)/L², qi = 2F/L − qf. Mesma resultante e mesmo ponto de aplicação.
   - Saída: `{caso, barra, qi[3], qf[3], painel}` em kN/m globais (escalar × vetor).
4. Resumo por carga: `total_esperado` = valor · fator · área (ou o total distribuído, quando há `funcao`) e `total_distribuido`.

#### Distribuição em 2 direções (`_distribuir_2d`) 🟢 `paineis.py:325-368`
- Ativada por `distribuicao` ∈ {2, "duas", "bidirecional", "2d"}.
- Grade `NGRADE_2D` × `NGRADE_2D` = 80 × 80 no retângulo envolvente. Cada ponto dentro do contorno vai para a receptora **mais próxima** (`_seg_dist`). Equivale às charneiras / bissetrizes (triângulos e trapézios).
- Peso de cada ponto = área exata / nº de pontos (soma = área exata).
- Cada barra é dividida em `TRECHOS_2D` = 8 trechos. Cada trecho recebe um trapézio com a mesma resultante e o mesmo centro, com `a`/`b` (m a partir de ni). Assim o momento no vão de cargas triangulares não fica subestimado.
- 🟡 Não há conferência de área em 2 direções (lista `avisos` volta vazia).

#### Aplicação (`aplicar(m, d)`) 🟢 `paineis.py:371-383`
- Zera `m.info_paineis` e `m.avisos_paineis`.
- Para cada painel: `distribuir`, depois `m.carga_barra(caso, barra, qi, qf, 'global', a, b)`.
- Um `ValueError` de um painel interrompe a leitura do modelo inteiro. Em `servidor.api_paineis` o erro é capturado por painel (`ok: false`) para a prévia.

#### Outros consumidores 🟢
- `vento.py:356` usa `geometria`; `vento.py:539` usa `distribuir` com cargas `{direcao: 'dentro', funcao: Cpe(ponto)}`.
- `servidor.api_paineis`: prévia (contorno, receptoras, totais, cargas) sem vento e sem combinações, para desenhar e "explodir" o painel em cargas de barra.
- `analise.py:210`: `avisos_paineis` entram nos avisos da análise.

### Cargas móveis (`moveis.py`) 🟢

Trem-tipo (rodas de ponte rolante, talha, veículo) percorrendo um caminho de barras. Cada posição vira um caso de carga.

#### `caminho(m, barras)` 🟢 `moveis.py:27-57`
- Barras inexistentes ou lista vazia: `ValueError`.
- Orienta cada barra pelo nó compartilhado com a anterior: `inv = True` se o percurso entra pelo nó final. A 1ª barra é invertida quando só o seu ni toca a 2ª barra.
- Barra que não toca o nó atual: `ValueError` "não continua o caminho".
- Retorna `[(id, L, invertida)]`.

#### `posicoes(cm, S)` 🟢 `moveis.py:60-70`
- Sem rodas: `ValueError`.
- passo = `passo` do JSON ou máx(0,25 m; S/20).
- Posições da 1ª roda: de −dmax até S. O trem entra e sai inteiro (dmax = maior `d`).
- Limite `MAX_POSICOES` = 80 por sentido. Se passar, o passo é refeito = (S + dmax)/79.

#### `aplicar(m, d)` 🟢 `moveis.py:73-112`
- Nome padrão `MOV<k>`.
- Simetria: compara o conjunto (F, d) com o espelhado (F, dmax − d). Trem assimétrico percorre também o sentido contrário. `dois_sentidos` true/false força.
- Para cada sentido e posição s0: caso `"<nome>@<s0:+.2f>"`, com sufixo `" inv"` no sentido contrário.
  - Posição da roda: s = s0 + d (ida) ou S − (s0 + d) (volta).
  - Roda fora de [0, S] é ignorada.
  - Localiza a barra pela abscissa acumulada; distância a partir de ni = t, ou L − t em barra invertida.
  - `m.carga_pontual(caso, barra, a, F, sistema)`; `sistema` padrão `global`.
- Só posições com pelo menos 1 roda viram caso.
- Ação de cada caso: `acao` do JSON ou `{natureza: variavel, categoria: viga_rolamento}`, com `grupo` = nome. Mesmo grupo = **mutuamente exclusivos** nas combinações automáticas; a envoltória cobre todas as posições.
- `m.info_moveis`: `{nome, comprimento, passo, n_casos, sentidos, barras}` (exposto pelo servidor em `servidor.py:331`).

### Constantes 🟢

| Constante | Valor | Arquivo | Uso |
|---|---|---|---|
| `TOL_PLANO` | 0,02 m | paineis | nó fora do plano / barra no plano |
| `ANG_PARALELO` | 10° | paineis | receptoras automáticas paralelas |
| `NSUB_FAIXA` | 24 | paineis | integração de `funcao` na faixa |
| `NGRADE_2D` | 80 | paineis | grade da distribuição em 2 direções |
| `TRECHOS_2D` | 8 | paineis | trapézios por barra (2 direções) |
| `amostras` | 21 | paineis | pontos por barra (1 direção) |
| `MAX_POSICOES` | 80 | moveis | posições por sentido |

### Observações
- 🟡 Em 1 direção, cada barra recebe **um único** trapézio equivalente. Se a faixa varia de forma não linear ao longo da barra (contorno irregular, vizinha inclinada), a resultante e o centro são preservados, mas o diagrama de momentos é aproximado. Em 2 direções isso foi tratado com 8 trechos.
- 🟡 A lógica de vetor/fator está duplicada: inline em `distribuir` e em `_vetor_e_fator` (usada só por `_distribuir_2d`).
- 🟡 A direção `dentro` e o campo `centro` não aparecem no docstring do formato JSON. São de uso do vento.
- 🟡 Casco convexo: um painel em L (côncavo) é tratado como o seu casco. A área a mais só gera aviso de cobertura em 1 direção.
- 🟡 Trem assimétrico com 80 posições gera até 160 casos por carga móvel. Isso multiplica as combinações ELU/ELS.
- 🔴 **Ponte rolante incompleta** (resposta do usuário em 2026-11-29). Não há impacto vertical, força transversal nem frenagem (NBR 8800 Anexo B).
  - Contorno atual: somar o impacto em Fz e pôr as horizontais em Fx/Fy. Esse contorno tem 3 limitações:
    - F leva as três componentes juntas num único trem. A horizontal fica sempre no mesmo sentido e sempre junto com a vertical. Não dá para inverter o sentido nem combinar com e sem horizontal.
    - A força vai para o eixo da barra, não para o topo do trilho. A torção pela excentricidade se perde.
    - Fadiga (Anexo K) e flechas de viga de rolamento (Anexo C) não são verificadas.
  - Implementação pedida pelo usuário:
    - Bloco `ponte` no JSON da carga móvel: tipo de comando (cabine/controle remoto ou botoeira), carga içada, peso do trole, peso da ponte.
    - Gerar automaticamente: impacto de 25 % ou 10 % sobre as rodas; caso transversal ±10 % nos dois sentidos; caso longitudinal ±10 %. Todos no mesmo grupo de posição.
    - Categoria `viga_rolamento` sem bloco `ponte`: mostrar aviso.
  - ⚠️ Conflito com o motor de combinações: casos com o mesmo `grupo` são mutuamente exclusivos (`acoes.gerar`). Se transversal e longitudinal ficarem como casos próprios no grupo da posição, nunca somam com a vertical.
  - Recomendação (2026-11-29): **variantes por posição**, sem mexer em `acoes.gerar`. Cada posição gera `PR@s` (vertical + impacto), `PR@s T+` / `T-` (vertical + impacto + transversal) e `PR@s L+` / `L-` (vertical + impacto + longitudinal), todos no mesmo grupo. Transversal e longitudinal não somam entre si (confirmar no Anexo B).
    - Custo: até 5× mais casos. Gerar as variantes T/L só nas posições críticas (ex.: as 10 de maior momento ou cortante do caso vertical) ou com passo maior.
    - Os casos T± levam também o momento torçor Fh × (altura do topo do trilho em relação ao centro de cisalhamento).

---

## Módulo `otimizacao`

Arquivos: `calcmetal/otimizar.py` (179 linhas), `calcmetal/capacidade.py` (303 linhas). Teste: `tests/test_regressao.py` (usa `analisar` e `otimizar`).

Dois serviços sobre o dimensionamento:
- `otimizar`: dimensionamento automático do modelo inteiro (perfil mais leve da mesma família).
- `capacidade`: calculadora de barra isolada, sem montar modelo (aba Calculadora).

### Dimensionamento automático (`otimizar.py`) 🟢

#### `analisar(m)` 🟢 `otimizar.py:17-26`
- Mesmas opções do relatório. ELU = combinações do tipo ELU (ou todos os casos, se não houver combinações). ELS = combinações cujo tipo começa com `ELS`.
- `segunda_ordem` (padrão true): `an.preparar_segunda_ordem(elu, els_extras, imperfeicoes=True, reducao_rigidez='auto')`.
- Retorna `(an, elu, els)`.

#### Candidatos (`candidatos_da_familia`) 🟢 `otimizar.py:50-68`
- Mesmo `tipo` de seção que o perfil atual (Ue, U, L, W...), ordenados do mais leve ao mais pesado (`peso`, kN/m).
- Caixa `CA`: acrescenta `CA <dims>` para cada Ue/UENR da lista (mesma série de dimensões).
- O perfil atual sempre concorre, então o grupo nunca fica sem opção.
- Nome não reconhecido pelo construtor é ignorado.
- `_SEC`: cache global nome → `Secao` (vida do processo). 🟡 Um perfil de usuário editado depois não é relido nesse cache.

#### Pré-filtro (`_prefiltro`) 🟢 `otimizar.py:71-86`
- Condição necessária barata: |N|/(A·fyd) + |My|/(k·Wy·fyd) + |Mz|/(k·Wz·fyd) > 1 em algum de 21 pontos de alguma combinação ELU → descarta sem verificar.
- fyd = fy/1,1; k = 1,0 (NBR 14762) ou 1,7 (laminados, fator de forma).
- Seção sem Wy ou Wz: passa no filtro.

#### Laço (`otimizar`) 🟢 `otimizar.py:89-174`
- Grupos: por perfil original (padrão, prático para fabricação) ou por barra (`por_barra`). `barras` limita a seleção.
- Taxa de um grupo = maior `razao_total` das barras = máx(razão ELU, razão ELS); erro = ∞.
- **Estratégia monotônica** (garante convergência):
  - Rodada 1: com os esforços atuais, escolhe o mais leve que passa (taxa ≤ `limite`).
  - Rodadas seguintes (análise refeita): só troca grupos que não passam, e só por perfil **mais pesado** que o atual.
  - Verificação de candidato: `verificar_barra(..., sec=s)`, prévia com os mesmos esforços e flechas corrigidas pela inércia.
  - Nenhum candidato passa → grupo vai para `sem_solucao` e recebe o mais pesado da família.
  - Para quando nada muda ou em `max_iter` = 5 rodadas.
- Verificação final com análise refeita.
- **Nunca piora**: se o original já passava e o resultado é mais pesado ou não passa, restaura os perfis originais (`mantido_original = true`).
- Retorno: `{trocas[{grupo, barras, de, para, razao}], sem_solucao[{grupo, barras}], iteracoes, convergiu, mantido_original, peso_antes, peso_depois, dim}`. Pesos em kN (Σ peso·L de **todas** as barras do modelo).
- `progresso(msg)` opcional: "rodada N: grupo -> perfil".

#### Fachadas 🟢
- `servidor.api_otimizar(modelo, por_barra, barras, limite)`: roda em cópia, devolve o modelo com os perfis trocados (não altera o cálculo atual). Pesos convertidos para kgf (× 1000/9,80665). Lista de candidatos = `lista_perfis()` (catálogo + perfis do usuário).
- `mcp_calcmetal.t_otimizar_perfis` → `api_otimizar`.

### Calculadora de capacidade (`capacidade.py`) 🟢

Barra reta isolada, vão L, vínculo típico, travamentos e um tipo de carga. Devolve a carga **característica** máxima pelo ELU e pelo ELS, o critério que governa e a memória. Usa as mesmas rotinas de resistência do dimensionamento (`nbr14762` / `nbr8800`, escolhida por `norma_da_secao`).

#### Esforços (`_viga`) 🟢 `capacidade.py:35-69`
- Viga de Euler-Bernoulli por elementos finitos 1D (`ne` = 60 elementos; 30 na curva), EI = 1. Nó extra na posição de P.
- Vínculos: `biapoiada`, `biengastada`, `apoio_engaste`, `balanco` (engaste em x = 0, livre em L).
- Retorna x, M, V, w para carga unitária. Superposição linear depois.

#### Comprimentos de flambagem (`_comp_flamb`) 🟢 `capacidade.py:78-88`
- Sem travamento: K·L, com `K_VINC` (NBR 8800 Tab. E.1): biapoiada 1,0; biengastada 0,65; apoio+engaste 0,80; balanço 2,10.
- Com travamentos: maior trecho com K = 1; no balanço, o trecho da ponta livre usa K = 2,1.
- Ly ← `trav_plano`; Lz ← `trav_lateral`; Lt = Lz se `lateral_torcao`, senão K·L.

#### FLT por trecho 🟢 `capacidade.py:122-148`
- Trechos entre travamentos laterais, cada um com Lb, Lt e Cb próprios.
- Lb = comprimento do trecho × `K_ALTURA`: centro/inferior 1,0; superior 1,2 (carga desestabilizante, aprox. AS 4100). Balanço com carga na mesa superior: 1,4.
- Cb pelo diagrama do tipo de carga no trecho (21 pontos, `comum.cb`). Balanço: Cb = 1,0.
- 🟡 Linhas 129-130: o ramo `if len(segs) == 1 and vinculo != 'balanco'` recalcula o mesmo valor de Lb (código morto).

#### Giro do perfil (β) 🟢
- Carga vertical decomposta: z' × cos β (My, Vz, flecha com Iy) e y' × sen β (Mz, Vy, flecha com Iz). Flexão oblíqua.
- `eixo = 'fraco'` sem β → β = 90° (compatibilidade com versão anterior).

#### Tipos de carga e ELU 🟢 `capacidade.py:153-201`
| tipo | variável λ | fixo |
|---|---|---|
| `compressao` | N de compressão | — |
| `tracao` | N de tração | — |
| `q` | q (kN/m) vertical | — |
| `P` | P (kN) em x = a (padrão: L/2; balanço: L) | — |
| `N+q` | q | `N_fixo` de compressão |
| `q+N` | N de compressão | `q_fixo` |

- Esforços de cálculo: N = γ·λ (ou γ·N_fixo); qd = `GAMA_G` (1,25) · peso próprio + γ · q; Pd = γ·λ. γ padrão 1,4.
- Amplificação **B1 = 1/(1 − Nsd/Ne)** por plano, com Cm = 1 (a favor da segurança). Ne,y = π²EIy/Ly²; Ne,z = π²EIz/Lz². Nsd ≥ Ne → instabilidade (razão ∞).
- Razão = maior `mod.verificar_ponto(R, N, Vy, Vz, My, Mz, MyRd do trecho)` em todos os pontos.
- **Bisseção** do fator λ: dobra `hi` até falhar (limite 1e7), 48 iterações ou tolerância relativa 1e-6. Se λ = 0 já falha (peso próprio sozinho), λ_ELU = 0.

#### ELS 🟢 `capacidade.py:203-218`
- Só com `lim_flecha` > 0 e carga transversal (ou peso próprio).
- Flecha limite = L/lim (balanço: 2L/lim). Padrão `lim_flecha` = 250.
- Flecha resultante dos 2 planos: k = hypot(cos β/(E·Iy), sen β/(E·Iz)).
- λ_ELS = (limite − flecha fixa)/flecha unitária, ≥ 0. Em `q+N`, só confere se a flecha fixa já passa do limite (λ = 0).
- Resultado = mín(λ_ELU, λ_ELS); `governa` = ELU ou ELS.

#### Saída e memória 🟢
- Campos: norma, perfil, kg_m, unidade, max, governa, elu, elu_calculo (= elu·γ), crit_elu, x_elu, els, flecha_lim, Ly, Lz, Lt, Cb[], segmentos[], Ne_y, Ne_z, beta, NcRd, modo_c, NtRd, MyRd[], modo_My[], MzRd, VzRd, VyRd, pp.
- `_memoria`: texto em português com vírgula decimal; `unidade = 'kgf'` converte só a memória (KGF = 1/0,00980665). Seções: dados, comprimentos de flambagem, resistências, ELU (esforços no nível máximo, B1, Ne, verificação determinante), ELS, resultado.
- `curva(...)`: carga máxima × vão de Lmin a Lmax (padrão 0,5–12 m, passo 0,5), travamentos nas mesmas frações do vão; ignora vãos com erro.

#### Fachada 🟢 `servidor.api_capacidade`
- 0 < L ≤ 100 m, senão `ValueError`.
- Perfil principal com memória + até 5 perfis de comparação (erro em comparação não derruba o resto).
- Curva limitada a 200 pontos. Cargas fixas chegam sempre em kN (a interface converte de kgf).

### Constantes 🟢
| Constante | Valor | Arquivo |
|---|---|---|
| `K_VINC` | biapoiada 1,0 · biengastada 0,65 · apoio_engaste 0,80 · balanco 2,10 | capacidade |
| `K_ALTURA` | centro 1,0 · inferior 1,0 · superior 1,2 (balanço superior 1,4) | capacidade |
| `GAMA_G` | 1,25 | capacidade |
| `KGF` | 1/0,00980665 kgf/kN | capacidade |
| `max_iter` | 5 | otimizar |
| fator de forma do pré-filtro | 1,0 (formado a frio) / 1,7 (laminado) | otimizar |

### Observações
- 🟡 `otimizar` só troca dentro da mesma família (tipo de seção). Ele não troca Ue por U, por exemplo.
- 🟡 Em rodadas > 1 o perfil só cresce. Se uma redistribuição de esforços tornar possível voltar a um perfil mais leve, isso não acontece.
- 🟡 A prévia de `verificar_barra(sec=...)` usa os esforços do perfil anterior. Em estruturas hiperestáticas a troca muda a rigidez, por isso a análise é refeita a cada rodada.
- 🟡 Na calculadora, γg = 1,25 fixo (estrutura metálica). Não é configurável como γ da variável.
- 🟡 `capacidade` usa Cm = 1 e B1 por plano, sem B2 (barra isolada, sem deslocabilidade).
- 🟡 Fator para carga desestabilizante (resposta do usuário em 2026-11-29). O usuário aceita o fator como critério conservador fora da NBR, com estas ressalvas:
  - O código aplica 1,2 sobre Lb em qualquer vão com carga na mesa superior, exceto balanço. No balanço com carga na mesa superior aplica 1,4. A memória atribui o fator à "aprox. AS 4100".
  - Segundo o usuário, o par 1,2 / 1,4 vem da BS 5950 (Tabela 13). O kl da AS 4100 vale 1,4 entre contenções e 2,0 em balanço. Origem do 1,2 a confirmar.
  - **Balanço com 1,4 fica contra a segurança.** A AS 4100 pede 2,0. Correção pedida.
  - Alternativa preferida pelo usuário: o ajuste de Cb do comentário do AISC 360 (Helwig, Frank & Yura, 1997), Cb × 1,4^(−2y/ho), que dá Cb/1,4 com carga na mesa superior. Fica dentro da base normativa da NBR.
  - A memória deve registrar que é critério complementar fora da NBR, citando a fonte.

---

## Módulo `ligacoes`

Arquivos: `calcmetal/ligacoes.py` (185 linhas), `calcmetal/detalhamento.py` (647 linhas). Teste: `tests/test_detalhamento.py`.

> 🟢 `detalhamento.py` não constava no mapa do Scout (criado depois, em 2026-11-27). Foi incluído neste módulo porque é a aplicação automática da calculadora de solda nas treliças.

Unidades: entrada da calculadora em kN, mm e MPa; modelo em kN e m. `mat.fy`/`mat.fu` do modelo estão em kPa e são divididos por 1000.

### Calculadora de ligações (`ligacoes.py`) 🟢

Saída padrão de cada verificação (`_v`): `{nome, Sd, Rd, razao = Sd/Rd (∞ se Rd ≤ 0), formula}`. `calcular(tipo, p)` despacha `parafusos` / `solda` / `placa_base`, acrescenta `tipo` e `razao_max`. Tipo inválido: `ValueError`.

#### Parafusos (`parafusos(p)`) 🟢 `ligacoes.py:47-109`
- Padrões: `norma` 8800, `n` 1, `planos` 1, parafuso `ASTM A325 (d <= 24)`, `fu` 400, e = 1,5d, s = 3d, `rosca_no_plano` true. `fub` explícito substitui o da tabela.
- Esforços por parafuso: Fv,Sd = Fv/(n·planos) (corte, por plano); Ft,Sd = Ft/n. Contato usa Fv/n.
- **NBR 8800** (`norma` ≠ '14762'):
  - Ft,Rd = 0,75·Ab·fub/1,35.
  - Fv,Rd = 0,56·Ab·fub/1,35 (alta resistência com rosca fora do plano) ou 0,45·Ab·fub/1,35.
  - Furo = d + 1,5 + 2 mm (borda danificada). lf = mín(e − furo/2; s − furo). Fc,Rd = mín(1,2·lf·t·fu; 2,4·d·t·fu)/1,35.
  - Tração + corte: (Ft,Sd/Ft,Rd)² + (Fv,Sd/Fv,Rd)² ≤ 1.
  - Aviso s < 3d.
- **NBR 14762** (`norma` = '14762'):
  - Ft,Rd = 0,75·Ab·fub/1,35; Fv,Rd = 0,4 (rosca) ou 0,5 · Ab·fub/1,35.
  - Esmagamento: α = mín(3; 0,183·t + 1,53) (t limitado a 4,75); F = α·d·t·fu/1,55.
  - Rasgamento: t·mín(e; s − d/2)·fu/1,45.
  - Tração + corte: quadrática se o parafuso tem qualificação estrutural; linear se não tem.
  - Avisos: t > 4,75 mm (use a 8800), e < 1,5d, s < 3d.
- Retorna também `Ab_mm2`, `fub`.

Tabela `PARAFUSOS` (fub MPa, alta resistência, qualificação): A307 415 · ISO 4.6 400 · A325 (d ≤ 24) 825 · A325 (d > 24) 725 · ISO 8.8 800 · A490 1035 · ISO 10.9 1000 · sem qualificação 300.

#### Solda de filete (`solda_filete(p)`) 🟢 `ligacoes.py:112-147`
- tef = 0,7·w. Eletrodos: E60XX 415, E70XX 485 MPa (padrão E70XX). `fw` explícito substitui.
- **NBR 8800**: solda Fw,Rd = 0,6·Aw·fw/1,35 (Aw = tef·L); metal-base 0,6·fy·t·L/1,10. Avisos: perna mínima pela Tabela 10 (3/5/6/8 mm para t ≤ 6,35/12,5/19/>19) e L < 4w.
- **NBR 14762**: metal-base normal t·L·fu/1,55; paralelo (1 − 0,01·L/t)·t·L·fu/1,65 se L/t < 25, senão 0,75·t·L·fu/2,00; solda (só t > 2,5 mm) 0,75·tef·L·fw/1,65.
- Retorna também `tef_mm`.

#### Placa de base (`placa_base(p)`) 🟢 `ligacoes.py:150-175`
- Só compressão centrada (caso C1). Sempre devolve aviso para conferir os casos C2/C3 e T1–T3 da NBR 8800:2024 6.7.
- A2/A1 limitado a [1; 4]. σc,Rd = mín(0,85·fck/(1,4·1,4)·√(A2/A1); 1,7·fck/1,96). σSd = N/(B·Lp).
- m = (Lp − 0,95d)/2; n = (B − 0,8bf)/2; n' = √(d·bf)/4; l_max = máx(m, n, n').
- tp,min = l_max·√(2·σSd·1,10/fy) (informativo, não vira verificação).
- Com V: atrito μ·N/1,4 (μ padrão 0,4), sem chumbadores ao corte.

### Detalhamento automático de ligações soldadas (`detalhamento.py`) 🟢

Treliças soldadas (formados a frio ou laminados), sem chapa por padrão. Ponto de entrada: `ligacoes_soldadas(m, env, ...)`.

#### Topologia (`topologia(m)`) 🟢 `detalhamento.py:153-198`
- Para cada nó: barras que chegam e direção de cada uma saindo do nó.
- **Banzo contínuo** = par colinear (desvio ≤ `TOL_COLINEAR` = 3°). Entre vários pares, escolhe pela chave (nº de barras oblíquas 10–80° no nó; nº de oblíquas nos nós da outra ponta das duas barras; menor área do par). Assim uma terça que atravessa o nó não corta o banzo.
- Sem par: banzo = barra de maior área; as outras são soldadas nela.
- Usado também por `recuos`, `angulos_corte` e `papel_barras` (consumidos por `lista_material`).

#### Funções auxiliares 🟢
- `recuos(m)`: recuo da ponta soldada = (h0/2)/sen θ (mm), para corte das peças.
- `angulos_corte(m)`: 90° (corte reto) ou θ (barra × banzo) nas pontas soldadas.
- `papel_barras(m)`: `P` pilar (vertical ±5° tocando apoio, propagado pelos trechos verticais colineares), `B` banzo, `M` montante (vertical), `D` diagonal.
- `_ext_secao(s)`: extensão em y e z e espessura (mm) pela `Secao.geometria` (linha média + t). Sem geometria → None.

#### Esforço na solda 🟢 `detalhamento.py:443-470`
- Sem análise: envoltória ELU da barra, F = √(N² + Vy² + Vz²) com os máximos absolutos (conservador: podem vir de combinações diferentes).
- Com análise (`an`, `combos`) e geometria: por combinação, na ponta que toca o nó, cada cordão recebe hypot(|N|/2 + M_plano/hb; V/2). F = 2 × maior valor. Combinações locais (VLOC) só valem nas barras locais.
- Momento fora do plano: só gera aviso (status `verificar`) se a barra não é rotulada (lib 4 e 5) e M > `M_AVISO` = 0,05 kN·m.

#### Dimensionamento do cordão 🟢 `detalhamento.py:116-140`
- `N_CORDOES` = 2 (um em cada aba/borda); cada um verificado com F/2 e direção paralela pela `ligacoes.solda_filete`.
- t = menor espessura (barra, banzo); fy/fu = menores; norma 14762 se uma das duas seções é formada a frio.
- Perna automática: t arredondado para cima a 0,5 mm; na 8800, mínimo da Tabela 10.
- l = menor múltiplo de `PASSO_MM` = 5 mm, a partir de máx(4w; `L_MIN_MM` = 40 mm), até 3000 mm. Não atende → status `nao atende`.

#### Verificações de detalhamento 🟢 `detalhamento.py:474-528`
- Comprimento disponível ≈ h0/sen θ. Cordão maior → status `nao cabe`.
- θ < `ANG_MIN` = 30° → aviso "solda difícil" (exceto com gusset).
- **Folga entre barras vizinhas do mesmo lado do banzo** (nó concêntrico, CIDECT): g = (h0/2)·sen(θ1+θ2)/(sen θ1·sen θ2) − h1/(2 sen θ1) − h2/(2 sen θ2).
  - g < `G_MIN_FATOR`·(t1 + t2) (fator 1,0) → excentricidade necessária e = (h1/(2 sen θ1) + h2/(2 sen θ2) + g_min)·sen θ1·sen θ2/sen(θ1+θ2) − h0/2.
  - Momento no banzo M = e·ΔN0, com ΔN0 = maior |N1·cos1 + N2·cos2| entre as combinações (ou envoltória conservadora). Dividido entre os dois lados do banzo.
  - g < 0 → `sobreposicao_mm`.
- **Acréscimo no banzo**: com `dim`, η_e = η + M/MRd, MRd no eixo do plano da treliça (mínimo de MyRd, ou MzRd).

#### Classificação do nó 🟢
`banzo continuo`, `emenda` (perfis diferentes no par: aviso para verificar à parte), `sem banzo` (sugere gusset), `gusset`, `apoio` / `<tipo> + apoio` (aviso para verificar placa de base).

#### Chapa de ligação opcional (`chapa_gusset`) 🟢 `detalhamento.py:281-330`
- Só nos nós que o usuário marca (`gussets`). Nada é colocado automaticamente.
- Plano do nó = plano com mais barras (±5°). Barras fora do plano: aviso, ligação não calculada. Todas colineares: gusset ignorado.
- Cada barra começa a d_i do nó para não encostar nas vizinhas: d_i ≥ (hb_i/2 + hb_j/2 + `FOLGA_GUSSET`)/sen φ (φ < 90°), folga 10 mm.
- Contorno = casco convexo das pontas soldadas com margem. Área, dimensões envolventes, kg (7,85e-6 kg/mm³).
- **Whitmore**: b_w = hb + 2·l·tan 30°; Rd = b_w·t·fy/1,10 para Nt e Nc. Compressão: aviso para conferir flambagem da chapa.
- Padrão t = 3 mm; aço = aço do banzo, salvo `fy_gusset`/`fu_gusset`.

#### Padronização 🟢 `detalhamento.py:550-568`
- Grupos por (perfil da barra, perfil do banzo, perna). Tipo `S1`, `S2`... com l = maior l do grupo (`padronizar` true) e verificação com o maior F.
- Resumo: nº de nós, ligações, tipos, detalhes sem padronizar, solda total (m) e por perna, metal depositado ≈ Σ 0,5·w²·L·7,85e-6 kg, nº de problemas, chapas e kg.
- `texto(r)`: relatório em texto (tipos, por nó, excentricidades, banzos, chapas, avisos).

#### Fachadas 🟢
- `servidor.api_ligacao` / MCP `ligacao` → `ligacoes.calcular`.
- `servidor.api_ligacoes_auto`: exige cálculo prévio (`ESTADO['res']`); devolve resultado + `texto` + `csv` (separador `;`, vírgula decimal).
- `servidor.api_lista_material` com `solda`: inclui as soldas na lista de material.

### Constantes 🟢
| Constante | Valor | Arquivo |
|---|---|---|
| `GA1`, `GA2`, `GW2` | 1,10 · 1,35 · 1,35 | ligacoes |
| `GAMA_C`, `GAMA_N` | 1,4 · 1,4 | ligacoes |
| `TOL_COLINEAR` | 3° | detalhamento |
| `ANG_MIN` | 30° | detalhamento |
| `L_MIN_MM` / `PASSO_MM` | 40 / 5 mm | detalhamento |
| `N_CORDOES` | 2 | detalhamento |
| `M_AVISO` | 0,05 kN·m | detalhamento |
| `G_MIN_FATOR` | 1,0 | detalhamento |
| `FOLGA_GUSSET` | 10 mm | detalhamento |

### Observações
- 🟡 NBR 8800 parafusos, Fv,Rd 0,45 / 0,56 (resposta do usuário em 2026-11-29). O usuário considera os valores coerentes com o AISC 360-16 (0,450 / 0,563), base da NBR 8800:2024. O texto oficial da 2024 não foi conferido.
  - 🔴 **Ligação longa sem redução.** O código não reduz Fv para 83,3 % quando o grupo de parafusos tem comprimento > 950 mm (`ligacoes.py:89-92` não recebe esse comprimento). Fica contra a segurança em ligações longas.
  - 🔴 **Edição da norma fixa.** A calculadora não permite escolher entre 8800:2008 (0,4 / 0,5) e 8800:2024 (0,45 / 0,56). O usuário pede essa opção, para não misturar edições com a norma citada na ART.
  - γa2 = 1,35 continua igual nas duas edições.
- 🟡 Parafusos NBR 14762: a fórmula impressa do rasgamento usa `min(e, s - d/2)` mesmo com s = 0, então o texto pode mostrar valor negativo. O cálculo (`Fras`) trata s = 0 corretamente.
- 🟡 Placa de base: só caso C1; tp,min é informativo e não entra em `razao_max`.
- 🟡 `ligacoes_soldadas` devolve `avisos` globais sempre vazio (`avisos_g` nunca é preenchido).
- 🟡 Solda: a flexão fora do plano não entra no cálculo do cordão, só no aviso.
- 🟡 Excentricidade: geometria estimada com eixos concorrentes no nó do modelo, sem detalhe real de corte.

---

## Módulo `saidas`

Arquivos: `calcmetal/lista_material.py` (440 linhas), `calcmetal/dxf.py` (83 linhas), `calcular.py` (261 linhas).

Saídas do modelo calculado: relatório de cálculo (texto + CSV), lista de material com plano de corte e exportação DXF.

### Relatório de cálculo (`calcular.py`) 🟢

- CLI: `python calcular.py <modelo>.json [--detalhado]`. Ao lado do arquivo grava `_resultado.txt`, `_envoltoria.csv`, `_materiais.csv`, `_lista_material.csv` e `_dimensionamento.csv` (separador `;`, UTF-8 com BOM).
- `executar(m, nome, base=None, detalhado=False)` é o núcleo, usado também por `servidor.api_calcular`. Sem `base` não grava arquivos.
- Erro na montagem (`ErroAnalise`, `ErroAcoes`, `ErroVento`, `ValueError`) → `{'erro'}`. Erro na 2ª ordem → `{'erro', 'texto'}` parcial.

#### Sequência do relatório 🟢 `calcular.py:48-248`
1. Cabeçalho, contagens, unidades (kN, m, kN·m; deslocamentos em mm; pesos em kg) e avisos da análise.
2. Perfis (A, Iy, Iz, J, Cw, kg/m, kN/m, origem, α).
3. Painéis de carga (área, área projetada, inclinação, total esperado × distribuído).
4. Barras (ni, nf, perfil, material, L, peso) e resumo de materiais por (perfil, material).
5. Lista de material (`lista_material.lista(m)` com padrões) e cargas móveis.
6. Memória do vento (`vento.relatorio`), casos com ação, combinações.
7. **ELU** = combinações do tipo ELU (ou todos os casos). **ELS** = combinações ELS (ou as ELU, se não houver).
8. 2ª ordem (padrão ligada): `preparar_segunda_ordem`; imprime B2 máximo, classe de deslocabilidade (pequena ≤ 1,10 < média ≤ 1,40 < grande), forças nocionais 0,3 %, redução de rigidez 80 %, 5 maiores B2.
9. Envoltória ELU por barra (Nmin, Nmax, |Vy|, |Vz|, |T|, |My|, |Mz| com combinação determinante) e reações min/max.
10. Deslocamentos ELS: flecha por barra (mm, L/f, combinação) e maior deslocamento nodal.
11. Dimensionamento (`verificar.dimensionar`): ELU %, situação, verificação determinante, ELS %; resumo OK / NÃO PASSA; detalhe das resistências (NcRd com χ, λ0, Ne, Nl, Ndist; NtRd, VzRd, VyRd, MzRd; MyRd na faixa de Cb; taxas por verificação; solicitantes no ponto crítico; ELS e deslocamento entre pisos h/500 e topo H/400).
12. `--detalhado`: reações por combinação.
13. Tirantes desligados por compressão.

- Retorno: `{texto, an, elu, els, ev, es, dim, peso_total, n_ok, n_falha}`.

### Lista de material (`lista_material.py`) 🟢

#### Peças físicas (`pecas_fisicas`) 🟢 `lista_material.py:63-112`
- Com `unir_banzos` (padrão): barras do par colinear de um banzo contínuo (`detalhamento.topologia`), com mesmo perfil e aço, viram uma peça só (union-find).
- A cadeia é percorrida de ponta a ponta. Ângulo de corte e recuo vêm da 1ª e da última barra (`detalhamento.angulos_corte`, `recuos`).
- Papel da peça: `P` se contém pilar, senão `B` se contém banzo, senão o papel da barra (`M`, `D`).

#### Comprimento de corte (encaixe) 🟢 `lista_material.py:148-155`
- `eixo` (padrão): entre nós.
- `topo`: para na face do banzo. L − Σr − folga_mm por ponta soldada.
- `sobreposta`: passa até a face oposta. L + Σr.
- r = (h0/2)/sen θ. Mínimo 1 mm.

#### Marcas (`_marcas`) 🟢 `lista_material.py:115-132`
- L arredondado a `agrupar_mm` (padrão 1 mm). Ângulos das pontas arredondados a 1° e **ordenados**, então peças espelhadas recebem a mesma marca.
- Chave: (papel, perfil, aço, L, ângulos). Nome `<papel><n>`: B1, D3... Ordem: B, P, M, D; dentro, por perfil e L decrescente.

#### Plano de corte 🟢 `lista_material.py:159-204`
- Por (perfil, aço), barra comercial Lc (padrão 6 m), serra `corte_mm` (padrão 3 mm) por peça.
- Peça > Lc: emenda. floor(L/Lc) barras inteiras + resto no plano (se resto > serra).
- **Empacotamento** decrescente em duas versões, first-fit e best-fit. Fica a de menos barras; empate → a de maior sobra (mais aproveitável).
- **Limite inferior** (`_limite_inferior`): máx(⌈Σ(L+serra)/Lc⌉; nº de peças > meia barra + barras para as que não cabem na maior folga dessas). Plano = limite → `otimo: true`.
- Compra = nº de barras × Lc × kg/m × (1 + perda %).
- Aproveitamento = Σ L / (nº de barras × Lc).
- Sobras ≥ `sobra_min_mm` (padrão 300 mm) listadas como aproveitáveis.
- Plano agrupado por padrão de corte idêntico (n × [cortes] sobra).

#### Conjuntos de fabricação (`conjuntos`) 🟢 `lista_material.py:234-349`
- `_planos_conjuntos`: planos candidatos a partir de pares não colineares em cada nó (sem pilares). Cada barra vai para o plano com mais barras. Componentes conexas com ≥ 3 barras = conjunto (treliça). Tolerância: 1° na normal, 1 mm no offset.
- Conjuntos com a mesma assinatura (marcas e quantidades + chapas por espessura e envolvente a 5 mm) recebem o mesmo nome `T1`, `T2`...
- Peso de içamento = perfis + chapas + solda. Dimensões no plano (eixo e1 = maior peça).
- Peças fora de conjuntos → `avulsas`.

#### Chapas e solda 🟢
- `chapas_lista(solda)`: gussets agrupados por espessura e envolvente arredondada a 5 mm, marca `G<n>`.
- Com `solda` (resultado de `detalhamento.ligacoes_soldadas`): totais de solda por perna, metal depositado, tipos. Total geral = perfis + chapas + solda.

#### Exportação 🟢
- `texto(r)`: tabela por perfil, peças por marca, plano de corte, chapas, conjuntos, peso total, solda.
- `csv_linhas(r)`: marca, perfil, material, quantidade, comprimento_mm, comprimento_eixo_mm, corte_1/2_graus, kg_unit, kg, emenda, barras.
- `csv_plano(r)`: perfil, material, quantidade_barras, cortes, sobra_mm.

### Exportação DXF (`dxf.py`) 🟢

- `exportar(d, m, dim=None, escala=1000, textos=True, nos=False, por='perfil', altura_texto=None, vista='auto')` → texto DXF **R12 ASCII** (`AC1009`).
- Vista: modelo plano XZ (todos os y iguais) ou `vista='xz'` → 2D (x, z) → (X, Y). Senão, 3D.
- Unidade: mm (escala 1000, `$INSUNITS` 4); outra escala → 6 (metros).
- Camadas: uma por perfil, ou pela camada do CalcMetal (`por='camada'`), nome saneado (A–Z, 0–9, `_-$`, maiúsculas, 31 caracteres). Cores 1–6 em rodízio. Fixas: `TEXTO_PERFIS` (7), `NOS` (8).
- Barra = `LINE`. Com `dim` {barra: razão}: cor pela taxa, verde < 0,9 ≤ amarelo ≤ 1,0 < vermelho.
- Texto no meio da barra: `"<id>: <perfil> (<taxa>%)"`, girado com a barra e mantido legível (−90° a 90°). Altura padrão = maior dimensão/150.
- `nos=True`: `POINT` + texto `N<id>`.

### Observações
- 🟡 Sem combinações ELS, o relatório mostra "DESLOCAMENTOS - ELS" calculados com as combinações **ELU** (`calcular.py:116`). O dimensionamento, por outro lado, usa só combinações ELS (lista vazia). O título pode enganar.
- 🟡 Em 3D, o ângulo do texto no DXF considera só o plano X-Y.
- 🟡 `$INSUNITS` não existe no formato R12. Os leitores costumam ignorar.
- 🟡 O relatório no terminal (`main`) não lista o `_lista_material.csv` entre os arquivos gerados, embora ele seja gravado.
- 🟡 O peso da lista de material usa o comprimento de corte (após o encaixe); o resumo de materiais do relatório usa o comprimento entre nós. Os dois totais diferem quando `encaixe ≠ eixo`. No CLI o encaixe é sempre `eixo`.

---


---

## Módulo `geradores`

Arquivo: `calcmetal/geradores.py` (165 linhas). Duas funções puras que recebem um dicionário de parâmetros e devolvem o **JSON do modelo CalcMetal** (o mesmo formato de `arquivo.de_dict`). Não criam objetos `Modelo`, não calculam e não gravam nada.

Chamado por:
- `servidor.py:810-812`: `POST /api/gerar` com `{tipo: 'galpao'|'trelica', params}`. Devolve `{ok, modelo}`. Tipo desconhecido → `KeyError` → erro via `_erro`.
- `mcp_calcmetal.py:263-275`: ferramentas `gerar_galpao` e `gerar_trelica`. Publicam o modelo na tela (`publicar(m, arq=None)`) e devolvem `_resumo(m)`.
- `web/app.js:1753` (diálogo "Novo galpão") e `web/app.js:1801` (diálogo "Nova treliça"). O esquema visual da treliça (`app.js:1756`) reimplementa a mesma geometria só para ilustração.

### `galpao(p)` 🟢 `geradores.py:6-55`

Pórtico transversal de galpão no plano XZ, cobertura em duas águas.

#### Parâmetros e padrões 🟢
| Chave | Padrão | Uso |
|---|---|---|
| vao | 10 m | distância entre pilares |
| pe_direito | 5 m | cota do beiral |
| altura_cumeeira | 0,5 m | altura da cumeeira **acima** do beiral |
| espacamento | 5 m | distância entre pórticos = largura de influência das cargas |
| comprimento | 30 m | só entra no vento (dimensões a, b) |
| base | `engaste` | apoio dos dois pilares (`engaste` ou `articulado`) |
| perfil_pilar | `CA 250 x 85 x 25 x 3` | |
| perfil_viga | `Ue 250 x 85 x 25 x 3` | |
| aco | `ZAR-250` | `material_padrao` |
| telha | 0,12 kN/m² | |
| sobrecarga | 0,25 kN/m² | |
| divisoes_viga | 2 | barras por água (mínimo 1) |
| trav_pilar | 2,5 m | Lz = Lt = Lb dos pilares |
| trav_viga | 1,25 m | Lz = Lt = Lb das vigas |
| vento | ausente | `{V0, categoria, S1, grupo_S3, cpi, zona}` ou nulo |

#### Geometria 🟢
- Nós 1 (x = 0) e 2 (x = vão) na base, com o apoio `base`.
- Viga: 2·nd + 1 pontos de x = 0 a x = vão. z = h + hc·(1 − |x − v/2| / (v/2)). Nós a partir do id 3. Coordenadas arredondadas a 6 casas.
- Barra 1: pilar esquerdo (nó 1 → 3). Barra 2: pilar direito (nó 2 → último ponto da viga).
- Barras 3 em diante: segmentos da viga, `funcao: 'viga'`, sem rótulas (pórtico rígido). As nd primeiras formam a água esquerda; as nd seguintes, a direita.
- Totais: 2 + 2·nd barras e 2 + 2·nd + 1 nós.

#### Cargas e ações 🟢
- `TELHA`: q = −telha·espacamento (kN/m) em Z global em todas as vigas.
- `SC`: q = −sobrecarga·espacamento (kN/m) em Z global em todas as vigas.
- A carga é por metro **de barra** (inclinada), não por metro de projeção horizontal. O teste `test_galpao_gera_e_calcula` confirma: reação = 0,25·5·12·√(1 + (0,5/6)²).
- Ações: `PP` permanente/metálica, `TELHA` permanente/industrializados, `SC` variável/cobertura. `peso_proprio: 'PP'`, `gerar_combinacoes: true`.

#### Vento (opcional) 🟢 `geradores.py:47-54`
Quando `vento` vem preenchido, gera o bloco `vento` do modelo (ver módulo `vento`):
- V0 (35), S1 (1,0), categoria (`IV`), `classe: 'auto'`, grupo_S3 (3), zona (`intermediaria`), cpi (`[0.2, -0.3]`).
- a = máx(comprimento, vão), b = mín(comprimento, vão), h = pé-direito.
- largura_influencia = espacamento.
- Mapa de barras: `parede_esq: [1]`, `parede_dir: [2]`, `telhado_esq` e `telhado_dir` = vigas de cada água.

### `trelica(p)` 🟢 `geradores.py:58-165`

Treliça plana biapoiada no plano XZ. Banzos contínuos; diagonais e montantes rotulados nas duas pontas.

#### Parâmetros e padrões 🟢
| Chave | Padrão | Uso |
|---|---|---|
| tipo | `Pratt` | `Pratt`, `Howe` ou `Warren` (aplica `capitalize()`) |
| forma | `Banzos paralelos` | contém "uma" → uma água; contém "duas" → duas águas; senão paralelos |
| vao | 12 m | |
| altura | 1,2 m | altura no apoio (lado baixo). Pode ser 0 em treliça inclinada (ponta triangular) |
| altura_alta | 2,0 m | lado alto (uma água) ou cumeeira (duas águas). Ignorada em banzos paralelos |
| lado_alto | `direita` | só uma água; qualquer valor diferente de "esquerda" = direita |
| paineis | 8 | ímpar → soma 1 (sempre há nó no meio do vão) |
| banzo_sup, banzo_inf | `Ue 100 x 50 x 17 x 2` | |
| diagonal, montante | `U 75 x 40 x 2` | |
| aco | `ZAR-250` | |
| carga_perm | 0,6 kN/m | caso `CP` no banzo superior |
| sobrecarga | 1,25 kN/m | caso `SC` no banzo superior |
| succao_vento | 0 | caso `V` para cima, se ≠ 0 |
| lig_banzos, lig_alma | 0 | espaçamento `a` (m) das ligações de perfis compostos (2L, 2LF, 2U, 2RED). 0 = não informado |

#### Validações 🟢 `geradores.py:73-78`
- vão ≤ 0 ou painéis < 2 → `ValueError`.
- altura < 0, altura_alta ≤ 0, ou altura ≤ 0 em banzos paralelos → `ValueError`.
- Treliça inclinada com altura_alta ≤ altura → `ValueError`.

#### Geometria 🟢
- dx = vão / n.
- Banzo inferior: nós 1..n+1 em z = 0.
- Altura do banzo superior no painel i: z = h + (h2 − h)·t, com t = 1 − |i − n/2| / (n/2) (duas águas), i/n ou 1 − i/n (uma água, conforme o lado alto) e 0 (paralelos).
- Ponto do banzo superior com z < 10⁻⁶ reaproveita o nó do banzo inferior (ponta triangular).
- Apoios: nó 1 com `[1,1,1,1,0,0]` (fixo, com giro em torno de X impedido); nó n+1 com `[0,1,1,0,0,0]` (móvel em X). Os demais `livre`.

#### Barras 🟢
Ordem dos ids: banzo inferior, banzo superior, montantes, diagonais.
- **Banzos**: `funcao: 'viga'`, sem rótulas. Flambagem Lz = Lt = Lb = comprimento real do segmento (travado fora do plano em todos os nós), mais `a = lig_banzos` se > 0.
- **Montantes**: Pratt e Howe em todos os nós de altura não nula. Warren só nas extremidades (i = 0 e n), e também em i = 1 / n − 1 quando a ponta é triangular.
- **Diagonais**: puladas no painel da ponta triangular (já fechado pelos banzos e pelo montante).
  - Pratt: descem em direção ao centro (tracionadas sob gravidade). Esquerda sup(i) → inf(i+1); direita inf(i) → sup(i+1).
  - Howe: espelho da Pratt (comprimidas sob gravidade).
  - Warren: alternadas, começando inf(0) → sup(1).
  - "Esquerda" = i < n // 2.
- Montantes e diagonais: `funcao: 'diagonal'`, `lib_i = lib_f = 'rotula'`, e `flambagem: {a: lig_alma}` se lig_alma > 0. Cada barra recebe sua própria cópia do dicionário (`copy.deepcopy`); o teste verifica isso.

#### Cargas e ações 🟢
- `CP` e `SC`: q = −valor (kN/m) em Z global nas barras do banzo superior. Por metro de barra (inclinada nas formas uma/duas águas).
- `V` (se succao_vento ≠ 0): q = +|succao| em Z, ação variável/vento, grupo `vento`.
- Ações: `PP` permanente/metálica, `CP` permanente/industrializados, `SC` variável/cobertura. `gerar_combinacoes: true`.
- Descrição automática conforme a forma, com tipo, vão, alturas e nº de painéis.

### Observações
- 🟡 `galpao` não valida nada: vão negativo ou zero gera modelo (confirmado: `galpao({'vao': -5})` devolve 7 nós). A `trelica` valida.
- 🟡 `tipo` desconhecido na treliça não gera erro: vira `Xyz`, com montantes em todos os nós (regra Pratt/Howe) e diagonais alternadas (regra Warren). Confirmado em execução.
- 🟡 Montantes recebem `funcao: 'diagonal'`. O papel `M` da lista de material vem de outra lógica (geométrica, em `detalhamento.topologia`), não da função.
- ✅ **Decidido pelo usuário (2026-11-29): o padrão de travamento do banzo inferior deve mudar.** Hoje a treliça gera Lz = Lt = Lb = comprimento do painel no banzo inferior, como se ele fosse travado fora do plano em todos os nós. Sob sucção do vento a força inverte e o banzo inferior comprime. Em galpão comum ele só é travado nas linhas de corrente, nas mãos-francesas ligadas às terças ou no contraventamento, em geral a cada 2 a 4 painéis. Lb = painel superestima muito a resistência à compressão fora do plano, e esse costuma ser o caso que governa sob vento.
  - Novo padrão: banzo inferior travado fora do plano só nos apoios e nos nós marcados pelo usuário como travados. Lb = distância entre esses pontos.
  - Alternativa aceita: manter o padrão atual, com aviso na calculadora quando o banzo inferior comprimir em alguma combinação e o travamento não tiver sido informado explicitamente.
- ✅ **Decidido pelo usuário (2026-11-29): telha e sobrecarga são casos diferentes.**
  - Telha (peso próprio): o peso existe na área inclinada. Por metro de barra inclinada está correto (`TELHA` do galpão, `CP` da treliça).
  - Sobrecarga de cobertura: a NBR 8800 (Anexo B, mínimo 0,25 kN/m²) e a NBR 6120 definem a sobrecarga em projeção horizontal. Por comprimento inclinado ela fica multiplicada por 1/cos θ: +0,5 % com 10 %, +3,5 % com 15°, +15 % com 30°. Correção: aplicar a `SC` dos geradores em projeção horizontal (q·cos θ por metro de barra), ou oferecer a opção "projeção / inclinada" com padrão "projeção". Os painéis de carga já têm `area: 'projetada'` (fator |nz|). A correção é só nos geradores.
  - Vento verificado 🟢: não usa essa rotina. No pórtico, `vento.aplicar_portico` aplica (Cpe − cpi)·q·Linf na normal da barra (`_normal_interna`, `vento.py:279-292`), por metro de barra inclinada. Nos painéis, `_aplicar_coefs` usa `direcao: 'dentro'` (normal ao painel). As duas rotinas estão corretas.
  - 🟡 Exceção: o caso `V` do gerador de treliça (`succao_vento`) é vertical em Z global (`geradores.py:155`), não normal ao banzo. É uma carga simplificada informada em kN/m. Em banzo inclinado falta a componente horizontal w·sen θ, e a vertical fica w em vez de w·cos θ.
- 🟡 No vento do galpão, `h` = pé-direito (cota do beiral), não a altura da cumeeira nem a média. A docstring do galpão não cita `zona`; a ferramenta MCP também não.
- 🟡 A docstring da `trelica` lista só "Banzos paralelos" e "Uma agua"; o código e a descrição do MCP aceitam também "Duas aguas".
- 🟡 O apoio do nó 1 da treliça impede a rotação em torno de X (4º grau). O do nó n+1 não. Como o modelo é plano XZ, isso só evita mecanismo de torção das barras no 3D.
- Testes: `tests/test_geradores.py` (5 casos: galpão gera e calcula; equilíbrio de Pratt, Howe e Warren com banzo inferior tracionado; compostos com `a` e cópia independente). Todos passam.


---

## Módulo `servidor-http`

Arquivos: `servidor.py` (878 linhas) e `janela.py` (48 linhas). Lançadores: `abrir_interface.bat` (janela própria, `pythonw janela.py`) e `abrir_no_navegador.bat` (`python servidor.py`).

O servidor é uma fachada HTTP fina sobre o motor (`calcmetal.*`, `calcular`, `perfil`). Usa só a biblioteca padrão (`http.server.ThreadingHTTPServer`) e serve a interface estática de `web/`. Não há framework, autenticação nem testes automatizados.

### Inicialização 🟢

#### `servidor.main()` 🟢 `servidor.py:863-874`
1. `recarregar_motor()`: registra a data dos `.py` do motor.
2. `criar_servidor()`.
3. Abre o navegador em 0,8 s, a menos que receba `--sem-navegador`.
4. `serve_forever()`. Ao sair (inclusive Ctrl+C), `liberar_url`.

#### `criar_servidor()` 🟢 `servidor.py:833-850`
- Tenta as portas `PORTA` (8765) até 8784, sempre em `127.0.0.1`. Nenhuma livre → `SystemExit`.
- `Servidor.allow_reuse_address = os.name != 'nt'`. No Windows, `SO_REUSEADDR` deixaria duas instâncias abrirem a mesma porta; sem ele, a porta ocupada dá erro e o laço tenta a próxima.
- Grava a URL em `.servidor_url` (raiz do projeto). É por esse arquivo que o servidor MCP acha a interface.
- `liberar_url(url)` apaga `.servidor_url` só se o conteúdo ainda for desta instância.

#### `janela.main()` 🟢 `janela.py:12-31`
- Cria o servidor, roda `serve_forever` numa thread daemon e abre uma janela pywebview (`CalcMetal`, 1400×900, mínimo 900×600, maximizada).
- `ALLOW_DOWNLOADS = True`: salvar modelo ou relatório abre o "Salvar como" do Windows.
- `OPEN_EXTERNAL_LINKS_IN_BROWSER = True`: links e pop-ups (relatório para imprimir) vão para o navegador padrão.
- `private_mode=False`: o `localStorage` (preferências da interface) persiste entre sessões.
- Falha ao criar a janela (ex.: sem WebView2) → traceback em `janela_erro.log` e `MessageBoxW` indicando `abrir_no_navegador.bat`. Não abre o navegador sozinho, ao contrário do que diz a docstring.
- Ao fechar a janela: `srv.shutdown()` e `liberar_url`.

### Estado global 🟢 `servidor.py:21-26`
| Nome | Conteúdo |
|---|---|
| `ESTADO` | `{res, m, relatorio_html}`: resultado e modelo do **último** cálculo (`api_calcular`), compartilhado por todas as requisições |
| `VIVO` | `{versao, modelo, origem, arq, calcular}`: modelo "ao vivo" trocado entre a interface e o MCP |
| `TRAVA` | `threading.Lock` de `ESTADO` e `VIVO` |
| `TRAVA_MOTOR` | lock da recarga do motor |
| `_LISTA` | cache da lista de perfis |
| `_SEC_TROCA` | cache nome → `Secao` (ou `None` se não constrói) da troca de perfil |

### Recarga do motor sem reiniciar 🟢 `servidor.py:60-96`
- `_mtime_motor()`: maior mtime entre `calcular.py`, `perfil.py` e todos os `.py` de `calcmetal/`.
- `recarregar_motor(forcar)`: se o mtime aumentou (ou `forcar`), apaga `calcmetal*` de `sys.modules`, reimporta `secoes`, `geradores`, `arquivo.de_dict` e `verificar`, recarrega `calcular` e `perfil`, e zera `_LISTA`, `_SEC_TROCA` e `ESTADO`. O próprio `servidor.py` não é recarregado.
- Na primeira chamada só registra o mtime (devolve `False`).
- Chamada automática antes de `/api/calcular`, `/api/otimizar`, `/api/capacidade`, `/api/paineis`, `/api/vento_assistente`, `/api/ligacao`, `/api/lista_material`, `/api/dxf` e `/api/cargas_vento`. Forçada em `/api/recarregar`.

### Lista de perfis (`lista_perfis`) 🟢 `servidor.py:99-130`
1. Se existir `C:\Program Files\Stabile\mCalcLSF\Perfis\Listas\Perfis.vis` (cp1252), lê os grupos U, UENR, CART, ZS, L, BOX, TUBO e CA e monta nomes `U`, `Ue`, `Cr`, `Ze`, `L`, `BOX`, `TUBO`, `CA` com 3, 4 ou 2 dimensões.
2. Compostos derivados: `2L…` e `2U…` a partir de L e U, e `CU…` a partir de U.
3. Todo o `S.catalogo()` (troca `' X '` por `' x '`).
4. Barras redondas maciças `RED` e `2RED`: bitolas CA-50/CA-60 (5 a 32 mm) e redondo em polegadas (6,35 a 50,8 mm).
5. Ordena por família e dimensões numéricas. Fica em cache até a recarga do motor.

`GRUPOS` 🟢 `servidor.py:134-141`: Formados a frio, Compostos (2 perfis), Tubos e caixas, Laminados W/HP, Laminados europeus, Soldados, U e cantoneiras laminados, Barras. `perfis_agrupados()` põe "Meus perfis" (★) primeiro e o resto em `Outros` se o prefixo não for conhecido.

### Endpoints

#### GET 🟢 `servidor.py:651-715`
| Rota | Parâmetros | Resposta |
|---|---|---|
| `/api/vivo` | `desde` | só `{versao}` se não mudou; senão `{versao, modelo, origem, arq, calcular}` |
| `/api/arquivos` | — | `.json` de `exemplos/` (recursivo, caminhos com `/`) |
| `/api/modelo` | `arq` | JSON do arquivo (utf-8-sig), restrito a `exemplos/` |
| `/api/perfil` | `nome` | `{nome, tipo, fonte, props, peso, svg}` |
| `/api/perfis` | — | `{nomes, itens, grupos}` |
| `/api/familias` | — | famílias de perfil do usuário (`S.FAMILIAS`) e "meus perfis" |
| `/api/lsf_recentes` | — | arquivos existentes de `%APPDATA%\Stabile64\Lsf1\Lsf.mru` |
| `/api/acos` | — | tabela `ACOS` |
| `/relatorio_temp` | — | HTML guardado por `POST /api/relatorio_temp` |
| outros | — | arquivo estático de `web/` (`/` → `index.html`), `Cache-Control: no-store`, MIME por extensão |

#### POST 🟢 `servidor.py:717-825`
Corpo JSON lido por `Content-Length`.
| Rota | Corpo | Função / efeito |
|---|---|---|
| `/api/recarregar` | — | `recarregar_motor(forcar=True)` |
| `/api/calcular` | `{modelo}` | `api_calcular`: guarda em `ESTADO` |
| `/api/vivo` | `{modelo?, arq?, origem, calcular}` | publica o modelo ao vivo e incrementa a versão |
| `/api/resultado` | `{nome, n=21}` | esforços e deslocamentos de um caso/combinação do último cálculo; `__ENV_ELU__` = envoltória ELU ponto a ponto |
| `/api/paineis` | `{modelo}` | prévia dos painéis de carga (`paineis.distribuir`) |
| `/api/cargas_vento` | `{modelo}` | cargas geradas pelo vento, sem os casos próprios do usuário |
| `/api/ligacao` | `{tipo, params}` | `ligacoes.calcular` |
| `/api/ligacoes_auto` | `{opcoes}` | `detalhamento.ligacoes_soldadas` com o último cálculo, + texto + CSV (`;`, decimal com vírgula) |
| `/api/lista_material` | `{modelo, opcoes}` | `lista_material.lista`, + texto, CSV e CSV do plano; solda só se houver cálculo |
| `/api/dxf` | `{modelo, opcoes}` | `dxf.exportar`; `taxas` usa máx(ELU, ELS) do último cálculo |
| `/api/capacidade` | parâmetros da calculadora | `api_capacidade` |
| `/api/otimizar` | `{modelo, por_barra, barras, limite}` | `otimizar.otimizar`; devolve o modelo com os perfis trocados |
| `/api/trocar_perfil` | `{barra, filtro, so_meus, h_max, b_max}` | `api_trocar` |
| `/api/salvar` | `{arq, modelo}` | grava o JSON (indent 1) em `exemplos/`; acrescenta `.json` |
| `/api/importar_lsf` | `{caminho}` | `ferramentas/importar_lsf.importar` (qualquer caminho) |
| `/api/combinacoes` | `{modelo}` | casos e combinações automáticas, com flag `ativa` |
| `/api/vento_assistente` | `{modelo, cfg}` | assistente NBR 6123 |
| `/api/geometrias` | `{nomes}` | geometria de até 500 perfis (erro por perfil não derruba o resto) |
| `/api/perfil_previa` | `{nome, familia, dims, ri}` | `S.construir` sem gravar |
| `/api/perfil_salvar` | idem | `S.salvar_perfil_usuario`; limpa os caches FSM e de troca |
| `/api/perfil_excluir` | `{nome}` | `S.excluir_perfil_usuario`; limpa os caches |
| `/api/gerar` | `{tipo, params}` | `geradores.galpao` ou `geradores.trelica` |
| `/api/relatorio_temp` | `{html}` | guarda o HTML do relatório em `ESTADO` |
| `/api/relatorio_salvar` | `{arq}` | grava o texto do último cálculo em `exemplos/` |
| outra | — | 404 |

#### Erros 🟢 `servidor.py:647-648`
Toda exceção vira **HTTP 200** com `{ok: false, erro, detalhe}`, onde `detalhe` são os últimos 1500 caracteres do traceback. A interface decide pelo campo `ok`, não pelo status.

### Serialização (`_num`) 🟢 `servidor.py:31-46`
Converte recursivamente `np.bool_`, `np.floating`, `np.integer` e `ndarray` para tipos JSON. NaN e ±inf viram `null`. Chaves de dicionário viram `str`.

### Funções de API

#### `api_calcular(modelo)` 🟢 `servidor.py:300-354`
1. `de_dict` → `calcular.executar(m, descricao[:60])`. Erro → `{ok: false, erro, texto}`.
2. Guarda `(r, m)` em `ESTADO`.
3. Por barra: `razao`, `verif`, `comb`, `x`, `norma`, `perfil`, `por_verif`, `els`, `det` (NcRd, modo, χ, λ0, Ne, NtRd, VzRd, VyRd, MzRd, menor MyRd entre os Cb e seu modo, Nl, Ndist, comp, L, Ly, Lz, Lt, Lb, modo_Mz, MyRd por Cb), `por_verif_comb`, `sd_verif` (comb, x, Cb e solicitantes por verificação).
4. Resposta: `lista_material` (parcial), `moveis`, `tirantes_inativos`, `texto`, `avisos`, `info2`, `peso_total`, `n_ok`, `n_falha`, `dim`, `eixos` (matriz R de cada barra), `combinacoes` (ELU, ELS e casos), `reacoes_env`, `vento` (q, Vk, S2, S3, classe, θ), `relatorio` (`dados_relatorio`).

#### `dados_relatorio(m, r)` 🟢 `servidor.py:357-388`
Seções (kg/m = massa ou A·7850), barras (L, kg), casos com natureza e categoria (o caso de peso próprio sem ação vira permanente/metálica), combinações, envoltória, reações, flechas, maior deslocamento nodal, 2ª ordem (padrão ligada), nº de combinações ELU/ELS e memória do vento (dados e texto).

#### `api_vento_assistente(modelo, cfg)` 🟢 `servidor.py:170-224`
- `cfg.modo == 'paineis'` → `_vento_paineis`.
- Identifica barras de parede e telhado, b e h (`vento.identificar_barras`). Usa os do usuário quando informados.
- **Proteção de segurança:** modelo sem pilares (ex.: só a treliça) exige h e z informados. As cotas do modelo não são as da edificação, e usá-las subestimaria S2 e q. Devolve `pendente` com a instrução da pergunta 5.
- h ≤ 0 → `pendente`.
- S1 pela topografia: `vale` 0,9; `talude` = `s1_talude(z, d, θ)` arredondado a 3 casas; `plano` 1,0.
- Sem barras de parede nem de telhado → `ValueError`.
- Devolve cfg completada, info (q, Vk, S1, S2, S3, classe, z, θ, a, b, h, Linf, Cpe), casos com as cargas por barra, detecção, avisos e memória.

#### `_vento_paineis(base, cfg)` 🟢 `servidor.py:227-260`
Sem painéis → `pendente`. Mesmo S1 por topografia. Por painel: papel automático (`papel_auto` da normal), inclinação e área. Devolve `por_caso`, painéis, avisos (inclusive `avisos_paineis`) e memória.

#### `api_otimizar(modelo, por_barra, barras, limite)` 🟢 `servidor.py:284-297`
Chama `otimizar.otimizar(m, lista_perfis(), limite, por_barra, barras)`. Copia o modelo e troca as `secao`. Pesos convertidos de kN para kg (× 1000/9,80665). Não altera `ESTADO`.

#### `api_trocar(barra, filtro, so_meus, h_max, b_max, max_ok=8, tempo=20)` 🟢 `servidor.py:417-483`
Prévia de troca de perfil com os esforços **atuais** da barra, sem refazer a análise.
- Exige cálculo anterior e barra existente.
- Candidatos: grupo do perfil atual (ou "Meus perfis"). `mesmo_tipo` também exige o mesmo `tipo` de seção. `todos` libera o grupo. Filtros de altura e largura externas máximas (mm, `_dims_mm`).
- **Pré-filtro barato** (condição necessária): com fyd = fy/1,1, máx sobre os pontos ELU de N/(A·fyd) + My/(k·Wy·fyd) + Mz/(k·Wz·fyd), k = 1,0 (NBR 14762) ou 1,7 (laminados, cobre o fator de forma plástico). > 1 → pula.
- Ordem do mais leve ao mais pesado. Para quando achar 8 que passam ou após 20 s. Verificação completa com `verificar_barra(..., sec=s)`. Passa se ELU ≤ 1 e ELS ≤ 1.
- `confiavel` = barra rotulada em My e Mz nas duas pontas (treliça). Em estrutura hiperestática, trocar o perfil muda os esforços, e a prévia não considera isso.

#### `api_capacidade(c)` 🟢 `servidor.py:538-578`
- 0 < L ≤ 100 m, senão `ValueError`. Aço padrão ASTM A36. γ padrão 1,4.
- Cargas fixas sempre em kN; `unidade` só muda a memória.
- Perfil principal com memória + até 5 de comparação. Erro num perfil de comparação não derruba o resto; erro no principal propaga.
- Curva carga máxima × vão: Lmin 0,5, Lmax 12, passo 0,5; no máximo 200 pontos (o passo aumenta). Travamentos passados como fração de L.

#### Outras 🟢
- `api_combinacoes`: recria o modelo com `gerar_combinacoes = True` e sem desativações, e marca `ativa` por `acoes.chave`.
- `api_resultado`: `__ENV_ELU__` = mín/máx ponto a ponto sobre as combinações ELU; senão, um caso ou combinação com esforços (n pontos), deslocamentos e reações.
- `api_paineis`: modelo sem vento nem painéis, sem combinações. Erro por painel não derruba os outros.
- `api_cargas_vento`: refaz o modelo com vento e devolve só as cargas dos casos que não são do usuário (exclui casos de cargas próprias, de painéis e o peso próprio).
- `api_ligacoes_auto`: soldas das treliças com envoltória ELU, eletrodo E70XX, `t_gusset` 3 mm, padronização ligada.
- `api_lista_material`: comprimento de barra 6 m, serra 3 mm, sobra mínima 300 mm, encaixe `eixo`. Solda sem cálculo → `aviso_solda`.
- `api_dxf`: escala 1000, textos ligados, `por` perfil, vista automática.

### Segurança 🟢 / 🟡
- 🟢 Escuta só em `127.0.0.1`.
- 🟢 Escrita restrita a `exemplos/` por `_dentro` (`realpath` + prefixo com `os.sep`): `/api/salvar`, `/api/relatorio_salvar`. Leitura de modelo também.
- 🟡 **Sem verificação de `Origin` nem de `Host`**, e o corpo é lido como JSON qualquer que seja o `Content-Type`. Uma página aberta no navegador do usuário pode enviar POST para `127.0.0.1:<porta>` sem preflight de CORS. Não lê a resposta, mas dispara os efeitos (gravar em `exemplos/`, importar um caminho, trocar o modelo ao vivo, recarregar o motor).
- 🟡 `/api/relatorio_temp` guarda HTML arbitrário, servido depois em `/relatorio_temp` com a mesma origem da interface. Combinado com o item anterior, uma página externa poderia injetar script na origem local, que então leria as APIs. Risco de XSS armazenado.
- 🟡 Sem checagem de `Host`, o servidor fica sujeito a DNS rebinding: um site remoto passaria a ler as respostas.
- 🟡 `/api/importar_lsf` aceita qualquer caminho do disco (só leitura e parse do `.lsf`).
- 🟡 O filtro de arquivo estático compara `realpath` com o prefixo de `web` **sem** `os.sep`. Uma pasta irmã chamada `web…` (ex.: `webx`) passaria. Hoje não existe nenhuma.
- 🟡 A resposta de erro inclui traceback (`detalhe`). Aceitável em uso local.

### Observações
- 🟡 Docstring do módulo diz "Abre http://127.0.0.1:8765". Na máquina do usuário a 8765 costuma estar ocupada por outro programa, e o servidor sobe na 8766 ou seguinte (ver memória "Porta do servidor").
- 🟡 `ESTADO` é único e global. O último `/api/calcular`, de qualquer cliente, vira a base de `/api/resultado`, `/api/trocar_perfil`, `/api/ligacoes_auto`, solda da lista de material, taxas do DXF e `/api/relatorio_salvar`.
- 🟡 A recarga do motor zera `ESTADO`. Depois de editar um `.py`, o próximo `/api/calcular` recarrega e recalcula. Mas `/api/resultado` e `/api/trocar_perfil` não chamam `recarregar_motor`, e um `/api/dxf` ou `/api/lista_material` que recarregue apaga o resultado em uso pela tela ("Calcule o modelo primeiro").
- 🟡 A recarga apaga `calcmetal*` de `sys.modules` sem esperar requisições em andamento (`ThreadingHTTPServer`). Um cálculo concorrente pode misturar versões de módulos. Só afeta desenvolvimento.
- 🟡 `/api/relatorio_salvar` sem cálculo anterior dá `TypeError` (`None['texto']`), devolvido como erro genérico. Grava com qualquer extensão.
- 🟡 `/api/gerar` com `tipo` desconhecido → `KeyError: 'xyz'` como mensagem de erro.
- 🟡 `lista_perfis` depende de um caminho fixo do mCalcLSF (`C:\Program Files\Stabile\...`). Sem o programa instalado, ficam só catálogo, compostos derivados e barras redondas.
- 🟡 `janela.py` não chama `recarregar_motor()` antes de servir. O primeiro endpoint de cálculo só registra o mtime. Efeito igual ao de `servidor.main`.
- Sem testes automatizados para o servidor e a janela.


---

## Módulo `mcp`

Arquivos: `mcp_calcmetal.py` (860 linhas) e `.mcp.json` (registro no Claude Code). Testes: `tests/test_mcp.py` (3 testes, sem a interface).

Servidor MCP (Model Context Protocol) próprio, sem SDK nem dependências externas. Transporte stdio, JSON-RPC 2.0, uma mensagem por linha. Expõe 24 ferramentas para o Claude modelar, calcular, dimensionar e otimizar. Reaproveita o motor (`calcmetal.*`, `calcular`) e funções de `servidor.py` (`api_otimizar`, `lista_perfis`).

### Registro 🟢
- `.mcp.json`: servidor `calcmetal` com o Python do `.venv` e o caminho absoluto do script. Não funciona em outra máquina ou pasta sem edição.
- `COMO USAR.txt` (linhas 94-106) traz o mesmo bloco para o Claude Desktop.

### Canal stdio 🟢 `mcp_calcmetal.py:24-25, 833-856`
- `_OUT = sys.stdout` guarda o canal do protocolo. Depois `sys.stdout = sys.stderr`: todo `print` do motor vai para stderr e não corrompe o JSON-RPC.
- `main` lê o stdin em UTF-8, linha a linha. Linha vazia ou JSON inválido é ignorada sem resposta.
- Mensagem sem `id` (notificação) nunca recebe resposta, nem em caso de erro.
- Erros: `KeyError` → código `-32601`; qualquer outra exceção → `-32603`.
- Serialização com `default=_numpy_ok`: escalar numpy → `item()`, array → `tolist()`, resto → `str`.

### Despacho `tratar(msg)` 🟢 `:806-830`
| Método | Resposta |
|---|---|
| `initialize` | ecoa o `protocolVersion` do cliente (padrão `2024-11-05`); `capabilities {tools: {}}`; `serverInfo {calcmetal, 1.0}`; `instructions` = `INSTRUCOES` |
| `ping` | `{}` |
| `tools/list` | 24 ferramentas, `inputSchema` montado de `FERRAMENTAS` |
| `tools/call` | executa `f[4](arguments)`. Sucesso: `content` com texto JSON indentado e `isError false`. Exceção: traceback em stderr e `Erro: <msg>` com `isError true` |
| outro, com `id` | `KeyError` → `-32601` |

- 🟢 Ferramenta desconhecida levanta `KeyError` fora do `try` interno. Vira erro JSON-RPC `-32601`, não `isError`.

### Modelo de trabalho: interface ou local 🟢 `:52-123`
Estado do processo: `ESTADO = {modelo, arq}`.

- `_url()` lê `.servidor_url`, gravado pelo `servidor.py` ao subir. Sem o arquivo, não há interface.
- `_http(caminho, corpo, timeout=1.5)`: GET ou POST JSON. **Qualquer exceção devolve `None`** (servidor caído, porta errada, `.servidor_url` velho).
- `_interface_ligada()`: `GET /api/vivo?desde=999999999` responde só a versão. Resposta não nula = interface ligada.
- `obter()` segue esta prioridade:
  1. `GET /api/vivo?desde=-1` com `modelo` não nulo: adota o modelo e o `arq` da interface.
  2. Senão, `ESTADO['modelo']` já em memória.
  3. Senão, `exemplos/_claude_atual.json`.
  4. Senão, `_vazio()`.
- `_vazio(descricao)`: `peso_proprio 'PP'`, `material_padrao 'ZAR-250'`, listas vazias, `acoes {}`, `gerar_combinacoes true`, `analise {}`.
- `publicar(m, arq=_MANTER, calcular=False, validar=True)`:
  - Com `validar`, roda `_validar` (`de_dict` numa cópia). `KeyError` vira `ValueError('modelo invalido: referencia inexistente ...')`.
  - Atualiza `ESTADO`. A sentinela `_MANTER` mantém o arquivo; `None` = modelo novo sem nome.
  - Envia `POST /api/vivo {modelo, origem 'claude', calcular[, arq]}`.
  - Sempre grava `exemplos/_claude_atual.json` (erro de disco é ignorado).
  - Devolve `True` se a interface recebeu.
- 🟢 Padrão de edição: toda ferramenta que altera faz `copy.deepcopy(obter())`, muda a cópia e chama `publicar`. Se a validação falha, nada muda.

### Utilidades de geometria 🟢 `:126-204`
- `TOL = 1e-3` m: dois pontos a menos de 1 mm **em cada coordenada** são o mesmo nó.
- `_no_em(m, p, apoio)` reaproveita ou cria o nó (`id = max + 1`). Nó existente recebe o apoio, se informado.
- `_ref_no(m, v)`: lista `[x,y,z]` → `_no_em`; inteiro → o nó precisa existir.
- `ROT`: `inicio`/`fim`/`ambas`/`nenhuma` → `lib_i`/`lib_f` = `'rotula'` ou ausente.
- `_resumo(m)`: arquivo, descrição, contagens, faixa de coordenadas, apoios diferentes de livre, perfis com ids compactados, casos usados, ações, vento, nº de painéis, material.
- `_compactar(ids)`: `[1,2,3,5]` → `"1-3, 5"`.

### Ferramentas (24) 🟢 `:683-783`
| Grupo | Ferramenta | Função | Observação |
|---|---|---|---|
| Leitura | `estado` | `t_estado` | resumo + `interface_aberta` |
| | `ler_modelo` | `t_ler_modelo` | `completo` ou filtro por ids; sem filtro inclui cargas e ações |
| Modelo | `novo_modelo` | `t_novo_modelo` | `arq=None`, sem validar |
| | `definir_modelo` | `t_definir_modelo` | substitui tudo e valida |
| | `atualizar_campos` | `t_atualizar_campos` | proíbe `nos`/`barras`; `null` remove o campo |
| | `gerar_galpao` / `gerar_trelica` | `geradores.galpao/trelica` | `arq=None` |
| Arquivo | `listar_modelos` | `t_listar_modelos` | `.json` de `exemplos/`, exceto os que começam com `_` |
| | `abrir_modelo` | `t_abrir_modelo` | só dentro de `exemplos/`, sem validar |
| | `salvar_modelo` | `t_salvar_modelo` | nome padrão: `arq` atual ou `modelo_claude` |
| Geometria | `adicionar_nos` | `t_adicionar_nos` | `y` padrão 0 |
| | `adicionar_barras` | `t_adicionar_barras` | `padrao` mesclado; exige `secao` e pontas distintas |
| | `editar_nos` | `t_editar_nos` | x, y, z, apoio, molas, travado |
| | `editar_barras` | `t_editar_barras` | flambagem mesclada chave a chave; `so_tracao` |
| | `dividir_barra` | `t_dividir_barra` | ver abaixo |
| | `remover` | `t_remover` | ver abaixo |
| Cargas | `definir_acoes` | `t_definir_acoes` | `update` do dicionário |
| | `adicionar_cargas` | `t_adicionar_cargas` | detecta o tipo; ver abaixo |
| | `remover_cargas` | `t_remover_cargas` | por caso, ou todas sem caso |
| Cálculo | `calcular` | `t_calcular` | resumo e piores barras |
| | `resultado_barra` | `t_resultado_barra` | detalhe de uma barra |
| | `otimizar_perfis` | `t_otimizar_perfis` | publica o modelo otimizado |
| Perfis | `buscar_perfis` | `t_buscar_perfis` | todos os termos contidos no nome |
| | `propriedades_perfil` | `t_propriedades_perfil` | cm, cm², cm⁴, cm⁶, kg/m |
| Outros | `ligacao` | `ligacoes.calcular` | parafusos, solda, placa_base |
| | `lista_material` | `lista_material.lista` | padrão 6 m, corte 3 mm, perda 0 % |

### Algoritmos

#### `t_dividir_barra` 🟢 `:397-468`
1. Frações: `posicoes` ou `i/partes` (padrão 2 partes). Cria ou reaproveita os nós intermediários.
2. Remove a barra e recria os trechos com todos os campos. O primeiro trecho mantém o id original; os outros recebem ids novos.
3. Rótulas: `lib_i` só no primeiro trecho, `lib_f` só no último.
4. Cargas:
   - **Concentrada**: vai para o trecho que contém `a`, com `a` reescrito a partir do início do trecho.
   - **Móvel**: no caminho, o id é trocado pela sequência dos trechos.
   - **Distribuída com `a`/`b`**: recortada por trecho em `[max(a, f0·L), min(b, f1·L)]`. A trapezoidal é interpolada nas pontas do recorte.
   - **Distribuída uniforme sem trecho**: só acrescenta os trechos novos à lista `barra`.
   - **Trapezoidal sem trecho**: uma carga por trecho, com `q`/`qf` interpolados em `f0`/`f1`.

#### `t_remover` 🟢 `:471-495`
- Remover um nó remove todas as barras ligadas a ele.
- Barras removidas saem das listas `barra` das cargas distribuídas. Carga que fica sem barra é apagada.
- Cargas concentradas da barra são apagadas. Carga móvel que passa por qualquer barra removida é apagada **inteira**.
- `nos_soltos` (padrão `true`): nós sem barra **e** sem apoio também saem, com as cargas nodais deles.

#### `t_adicionar_cargas` 🟢 `:505-547`
Detecção, nesta ordem:
1. `tipo 'movel'` ou chave `rodas` → `cargas_moveis` (nome padrão: `caso` ou `MOV<n>`).
2. `tipo 'pontual'` ou (`F` e `barra`) → `cargas_pontuais`.
3. `tipo 'nodal'` ou chave `no` → `cargas_nodais` (só componentes não nulas).
4. Demais → distribuída em `cargas_barras` (`barras` lista ou `barra`).

No fim, avisa os casos sem classificação em `acoes`. O caso de peso próprio e as cargas móveis ficam de fora do aviso.

#### `t_calcular` 🟢 `:577-610`
- `_executar` roda `calcular.executar(de_dict(cópia), descrição[:60])` com o stdout capturado.
- Em erro, devolve `{ok false, erro, trecho_relatorio}` com os últimos 3000 caracteres.
- Avisa a interface com `POST /api/vivo {modelo: None, calcular: true}`. A interface recalcula e pinta as taxas.
- Por barra: taxa ELU (3 casas), verificação crítica, combinação, taxa ELS, flecha e limite em mm.
- Ordena pela maior entre taxa ELU e ELS. **Barra com erro de dimensionamento vai para o topo** (sem `taxa_ELU` conta como 99).
- Devolve as `max_barras` (padrão 15) piores, peso total, B2max e classe de 2ª ordem, até 15 avisos e o nº de combinações ELU.

#### `t_resultado_barra` 🟢 `:613-642`
Refaz **a análise inteira** a cada chamada. Envoltória ELU de N, Vy, Vz, T, My, Mz em 21 pontos por combinação. Devolve L, comprimentos de flambagem, taxa por verificação (com Cb), resistências (NcRd e modo, NtRd, MyRd por trecho, MzRd, VzRd, VyRd) e ELS.

#### `t_otimizar_perfis` 🟢 `:645-654`
Importa `servidor` e chama `api_otimizar`. Publica o modelo otimizado com `calcular=True`, sem validar. Lista só as trocas em que o perfil mudou.

#### `t_buscar_perfis` 🟢 `:657-663`
`"Ue 150x60"` vira os termos `ue`, `150`, `60` (o `x` é separador). Todos precisam aparecer no nome. Limite padrão 40.

### `INSTRUCOES` 🟢 `:29-49`
Texto enviado no `initialize`: normas, convenções (kN, m, Z para cima, N > 0 tração, plano XZ), apoios, rótulas, nomes de perfil, classificação das ações, funções ELS da NBR 8800:2024 Tab. B.1, fluxo típico e a regra "barra nova não é dividida nos nós que cruza".

### Segurança 🟢 / 🟡
- 🟢 Abrir e salvar ficam restritos a `exemplos/` por `_dentro` (`realpath` + prefixo com `os.sep`). A extensão `.json` é forçada. Testado: `../fora` dá erro.
- 🟢 `salvar_modelo` não sobrescreve outro arquivo sem `sobrescrever=true`. Regravar o próprio `arq` é permitido.
- 🟡 O MCP confia em `.servidor_url` e envia o modelo para qualquer URL escrita nesse arquivo. Hoje só o `servidor.py` grava o arquivo.

### Observações
- 🟡 **Corrida com a interface: o último a gravar vence.** A interface publica com 400 ms de atraso e consulta a cada 1,2 s. Se o Claude ler o modelo antes de uma edição da tela ser publicada, ele publica por cima dela. A tela recarrega o modelo do Claude e a edição some (Ctrl+Z recupera).
- 🟡 **Motor sem recarga.** `calcular`, `resultado_barra` e `otimizar_perfis` rodam no processo MCP, que importa o motor uma vez só. Depois de editar um `.py`, o MCP usa o código antigo até ser reiniciado (`/mcp` no Claude Code). A interface já terá recarregado e pode mostrar números diferentes dos do Claude.
- 🟡 Com a interface aberta, `calcular` roda duas vezes: uma no MCP e outra na tela.
- 🟡 `resultado_barra` refaz a análise inteira a cada barra consultada. Fica lento em modelos grandes.
- 🟡 `_validar` só pega referência inexistente (`KeyError` no `de_dict`). A lista de `mm.validar()` é calculada e descartada. Outras exceções do `de_dict`, como perfil com nome inválido, saem como `Erro:` genérico.
- 🟡 `dividir_barra` não valida `posicoes`. 0, 1 ou valor repetido gera trecho de comprimento zero (`ni == nf`). Valor fora de 0..1 cria nó fora da barra.
- 🟡 `editar_barras` não consegue apagar `funcao`, `limite_flecha`, `beta`, `material` nem `camada`, porque `null` é ignorado. Só a flambagem aceita `null` para remover chave.
- 🟡 `remover`, com `nos_soltos` no padrão, apaga nós criados de propósito por `adicionar_nos` antes de receberem barras, junto com as cargas nodais deles.
- 🟡 Ferramenta desconhecida responde com erro JSON-RPC `-32601`, não com resultado `isError`. Funciona, mas foge da recomendação do MCP.
- 🟡 `.mcp.json` usa caminhos absolutos da máquina do usuário.
- 🟡 `_resumo` importa `secoes` sem usar.
- Os testes cobrem o protocolo, o fluxo modelar → calcular → dividir → remover e a proteção do salvar. Não cobrem a ligação com a interface, `otimizar_perfis`, cargas trapezoidais em `dividir_barra` nem `remover_cargas`.

### Decisões do usuário sobre os achados (resposta do usuário em 2026-11-29)
O usuário decidiu corrigir os quatro achados. O Reversa só documenta. A implementação fica para o `/reversa-forward` ou para uma edição direta.

1. 🔴 **Motor sem recarga no MCP** (o mais grave). Em programa de dimensionamento, números diferentes entre o Claude e a tela são perigosos.
   - Correção escolhida: antes de cada ferramenta que calcula (`calcular`, `resultado_barra`, `otimizar_perfis`, `lista_material`), rodar a mesma checagem que o servidor já usa: `_mtime_motor()` e `recarregar_motor()` (`servidor.py:62-97`).
   - Alternativa mais robusta: o MCP pede o cálculo ao servidor, e passa a existir um só motor. 🟡 Sem a interface aberta não há servidor, e o MCP precisaria manter o motor próprio como reserva.
2. 🟡 **Corrida com a interface**: controle de versão otimista.
   - Cada modelo publicado em `/api/vivo` recebe um número de `versao`.
   - `publicar(m)` envia a versão que leu. Se o servidor já estiver numa versão mais nova, responde **409**. O MCP relê o modelo, reaplica a alteração e tenta de novo.
   - A tela faz o mesmo. Se chegar uma versão de fora com um campo em edição, o valor digitado não pode ser perdido.
   - É o menos urgente, porque o Ctrl+Z recupera. Mas a perda hoje é silenciosa: o usuário pode nem perceber que a edição sumiu.
3. 🟡 **`dividir_barra` sem validação** (`mcp_calcmetal.py:405`):
   - exigir 0 < f < 1 em `posicoes`;
   - eliminar posições repetidas, com trecho mínimo de cerca de 1 mm;
   - exigir `partes` inteiro ≥ 2.

   Entrada inválida deve gerar erro com mensagem clara. Barra de comprimento zero deixa a matriz de rigidez singular ou produz resultados absurdos.
4. 🟡 **`editar_barras` não apaga campos**: novo parâmetro com lista explícita, `remover: ["funcao", "limite_flecha", ...]`.
   - **Não** usar `null` para apagar, como o bloco `flambagem` já faz. Clientes MCP costumam mandar `null` em todo campo opcional não preenchido, e isso apagaria dados sem querer.
   - 🟡 Pela mesma razão, o `null` que hoje remove chaves da `flambagem` em `editar_barras` e campos do modelo em `atualizar_campos` corre o mesmo risco. Fica como observação: o usuário não decidiu sobre esses casos.


---

## Módulo `interface-web`

Arquivos: `web/index.html` (226 linhas), `web/app.css` (346) e 11 scripts em `web/` (cerca de 6 000 linhas). `perfis.html` (raiz) não faz parte da interface: é a saída estática de `python perfil.py` (🟢 `perfil.py:5, 114`).

Interface de página única em JavaScript puro, sem framework, sem bundler e sem dependências externas. Servida pelo `servidor.py` e aberta no navegador ou na janela do `janela.py` (pywebview). Não há testes automatizados de JavaScript. Existe um autoteste embutido (`#autoteste` na URL, `CAD.autoteste`).

### Arquitetura 🟢
- Scripts clássicos (não ES modules), carregados em ordem fixa por `index.html:215-225`: `unidades` → `app` → `cad` → `camadas` → `vinculos` → `memoria_vento` → `relatorio` → `vento` → `paineis` → `calculadora` → `ferramentas`.
- Todo o estado fica em variáveis globais. Os scripts seguintes leem e alteram o estado de `app.js`. A ordem de carga é um contrato implícito.
- Extensão por *monkey patch*: `vinculos.js:265` substitui `renderSelecao` para acrescentar o cartão "Vinculação". `ferramentas.js:283` registra ações em `window.ACOES_EXTRA`.
- O modelo `M` usa **o mesmo formato JSON do arquivo**, sempre em kN e m. A conversão de unidades é só de exibição (`UN`).
- O motor de cálculo roda só no servidor. A interface envia o modelo inteiro em cada chamada (`POST {modelo: M}`).

### Estado global 🟢 `app.js:5-12`, `cad.js:5-12`
| Variável | Conteúdo |
|---|---|
| `M` | modelo atual (formato do JSON) |
| `ARQ` | arquivo atual, relativo a `exemplos/` |
| `RES` | resposta de `/api/calcular` |
| `DIAG` | resposta de `/api/resultado` da combinação exibida |
| `DESATUALIZADO` | modelo mudou depois do último cálculo |
| `SEL` | `{tipo: 'barra'\|'no'\|'painel', id}` |
| `ACOS` | aços de `/api/acos` |
| `cam` | câmera: `yaw`, `pitch`, escala `s`, deslocamento `px/py`, centro `c` |
| `CAD` | seleção (`selB`, `selN`), modos ORTO/OSNAP/GRADE/PASSO, plano, comando ativo, pilhas de desfazer/refazer, perfil atual, medidas |
| `VIVO_V`, `VIVO_APLICANDO` | versão do modelo ao vivo e trava contra eco |
| `VENTO_G`, `PAIN`, `AV`, `CALC`, `REL`, `PERFIS`, `TROCA`, `COMBOS` | caches de prévias e de painéis específicos |

### Cliente HTTP `api(url, corpo)` 🟢 `app.js:25-31`
- Sem `corpo`: GET. Com `corpo`: POST JSON.
- Lança `Error(j.erro)` só quando `j.ok === false` **e** não há o campo `texto`. Assim `/api/calcular` devolve o erro junto com o texto do motor, e a interface mostra os dois.
- Não há tempo limite nem nova tentativa. Erro de rede vira exceção, que cada chamador trata (quase sempre `status(msg, 'erro')`).

### Rotas usadas pela interface 🟢
| Rota | Método | Chamador |
|---|---|---|
| `/api/vivo` | GET `?desde=` / POST | `consultarVivo`, `publicarVivo`, `iniciar` |
| `/api/arquivos`, `/api/modelo?arq=` | GET | `acaoAbrir`, `iniciar` |
| `/api/salvar` | POST | `acaoSalvar` |
| `/api/lsf_recentes`, `/api/importar_lsf` | GET / POST | `acaoImportar` |
| `/api/acos`, `/api/perfis`, `/api/familias` | GET | `iniciar`, `carregarPerfis` |
| `/api/perfil`, `/api/perfil_previa`, `/api/perfil_salvar`, `/api/perfil_excluir` | GET / POST | navegador e editor de perfis |
| `/api/geometrias` | POST | `buscarGeometrias` (modo sólido), calculadora |
| `/api/calcular`, `/api/resultado` | POST | `calcular`, `carregarDiag`, relatório |
| `/api/combinacoes` | POST | `renderCombos` |
| `/api/otimizar`, `/api/trocar_perfil` | POST | `otimizarPerfis`, `buscarTroca` |
| `/api/cargas_vento`, `/api/vento_assistente` | POST | prévia de vento, memória, assistente |
| `/api/paineis` | POST | `atualizarPaineis` |
| `/api/capacidade` | POST | calculadora |
| `/api/ligacao`, `/api/ligacoes_auto`, `/api/lista_material`, `/api/dxf`, `/api/recarregar` | POST | menu Ferramentas |
| `/api/gerar` | POST | geradores de galpão e treliça |
| `/api/relatorio_temp`, depois GET `/relatorio_temp` | POST / GET | relatório e memória do vento dentro do pywebview |

- 🟢 `/api/relatorio_salvar` existe no servidor (`servidor.py:816`), mas nenhum script da interface o chama.
- 🟢 `/api/ligacoes_auto` não envia o modelo: o servidor usa o último cálculo. Por isso a interface exige `RES.ok` antes (`ferramentas.js:148`).

### Ciclo de vida 🟢 `app.js:2137-2177`
1. `ligar()`: liga os eventos e restaura abas, painéis e larguras do `localStorage`.
2. Carrega perfis e aços em paralelo.
3. `GET /api/vivo?desde=-1`. Se houver modelo (página recarregada ou modelo do Claude), adota esse modelo. Senão abre `exemplos/portico_galpao.json`. Em erro, modelo vazio.
4. Automação pelo *hash* da URL (lista abaixo).
5. `setInterval(consultarVivo, 1200)` roda desde a carga do script (`app.js:109`).

### `carregarModelo(m, arq)` 🟢 `app.js:60-82`
- `normalizar`: garante `nos`, `barras`, `cargas_barras`, `cargas_nodais`, `acoes`, `analise`. Sem `peso_proprio` → `'PP'`. Sem `gerar_combinacoes` e sem `combinacoes` → `true`.
- Zera `RES`, `DIAG`, `SEL`. Chama `CAD.aoCarregar`, que **limpa as pilhas de desfazer e refazer**.
- Reagenda as prévias de painéis e vento. Redesenha tudo.
- Câmera: se todos os nós têm o mesmo `y`, vista XZ (`yaw = pitch = 0`). Senão, perspectiva padrão.
- Com `M.avisos_importacao`, mostra aviso de importação.
- Termina com `publicarVivo()`.

### Modelo ao vivo (sincronia com o Claude) 🟢 `app.js:84-109`
- `publicarVivo`: com atraso de 400 ms (*debounce*), `POST /api/vivo {modelo, origem 'ui', arq}`. Guarda a versão devolvida. Não publica enquanto `VIVO_APLICANDO` estiver ligado.
- `consultarVivo` (a cada 1,2 s): `GET /api/vivo?desde=VIVO_V`.
  - Versão igual ou menor, ou resposta sem `origem`: nada.
  - `origem 'ui'`: só atualiza a versão.
  - Outra origem com modelo diferente (comparação por `JSON.stringify`): `salvarEstado()`, carrega o modelo, mantém a câmera se o modelo antigo e o novo têm nós, e mostra "Modelo atualizado pelo Claude".
  - `calcular: true` na resposta: roda `calcular()`.
  - Todo erro é engolido em silêncio.
- 🔴 **Defeito:** o comentário diz "Ctrl+Z desfaz a alteração do Claude". Mas `carregarModelo` chama `CAD.aoCarregar`, que zera `pilhaDesf` logo depois do `salvarEstado()` (`cad.js:1106`). O estado salvo se perde, e o Ctrl+Z não desfaz a mudança do Claude.
- `alterado(redesenhar)` 🟢 `app.js:110-117`: marca o resultado como desatualizado (se havia `RES`), publica ao vivo, reagenda painéis e vento, atualiza contadores e casos.

### Desfazer e refazer 🟢 `cad.js:173-180`
- Instantâneo completo: `JSON.stringify(M)`. Pilha de no máximo 150 estados. Nova operação limpa o refazer.
- `restaurar` limpa a seleção, redesenha e chama `alterado()`.
- Usam `salvarEstado`: comandos CAD, paleta de vinculação, otimização, troca de perfil, criação de painel, apagar combinações.
- 🟡 Edições nas tabelas de nós e barras (`tabela`, `app.js:227`), no editor de combinações e no JSON não chamam `salvarEstado`. Elas não entram no Ctrl+Z.

### Tabelas editáveis 🟢 `app.js:227-300`
- `tabela(cols, linhas, onChange, onDel, onSel)` monta `input` ou `select` por coluna. O evento `change` grava no objeto e chama `alterado`.
- Nós: id, x, y, z (na unidade da interface), apoio (`livre`, `engaste`, `articulado`, `rolete_z`; vetor fora do padrão aparece como `personalizado`).
- Barras: id, ni, nf, perfil (com `datalist`), camada, β, rótula i e f.
- 🔴 Editar o `id` de um nó ou barra na tabela não atualiza as referências (`barras.ni/nf`, cargas, painéis). Excluir uma linha de nó não remove as barras ligadas a ele. O modelo pode ficar com referências quebradas, e o erro só aparece no cálculo.
- Filtro por id (`3, 10-20`) ou por texto, e opção "só seleção" (`filtrarTabelas`, `app.js:1669`).

### Editor CAD (`cad.js`) 🟢
**Linha de comando.** `def(nomes, fábrica, descrição)` registra o comando e seus apelidos. Enter ou espaço com a linha vazia repete o último comando. Uma tecla digitada fora de campo vai para a linha de comando.

| Comando | Apelidos | Função |
|---|---|---|
| BARRA | B, L, LINHA, LINE | barras em sequência; `F`/`C` fecha, `D`/`U` desfaz o último trecho; 1º botão direito recomeça, 2º termina |
| NO | N, NÓ, PONTO, PO | cria nó (divide a barra sob o ponto) |
| APAGAR | E, DEL, ERASE | apaga a seleção |
| MOVER / COPIAR | M, MOVE / CO, CP, COPY | base → destino; COPIAR repete até Enter |
| ESPELHAR | MI, MIRROR | eixo no plano de trabalho; pergunta se apaga os originais |
| MATRIZ | MA, AR, ARRAY | N cópias com deslocamento constante |
| DIVIDIR | DIV, DIVIDE | partes iguais (padrão 2) |
| PERFIL | P | perfil da seleção e das próximas barras |
| APOIO | AP | E/A/R/L |
| ROTULA | RT, RÓTULA | I/F/A/N (padrão Ambas) |
| CARGA | CA | caso (padrão SC) e q global (padrão 0,0,−1) |
| ESTICAR / APARAR | EX, ES, EXTEND / TR, APA, TRIM | limites = barras, como no AutoCAD |
| COTA | CT, COT, DIM | cota gravada em `M.cotas` |
| CAMADA | CM, LAYER, LA | com seleção, move; sem seleção, define a atual; `O`/`M` oculta/mostra |
| PLANO | PL, UCS | plano de trabalho |
| GRADE | GR, GRID | espaçamento da grade |
| ZOOM, DESFAZER, REFAZER | Z / U, UNDO / RE, REDO | |
| DIST | DI, MEDIR, ME | mede; várias seguidas; Esc apaga |
| LISTA | LI, LIST | propriedades da seleção |
| TODOS | ALL | seleciona tudo |
| AJUDA | ?, HELP | lista dos comandos |
| GIRAR | GI, BETA | soma um ângulo a β, ou `=ângulo` absoluto (padrão 90) |
| ROTULANO | RN | rótula no nó |
| TRAVAR | TL, TRAV | travamento lateral no nó |

**Entrada de coordenadas** `lerPonto` 🟢 `cad.js:146-171`:
- `x,y,z`: absoluto. `u,v` (2 valores): no plano atual, com a 3ª coordenada no nível do plano.
- `@dx,dy,dz` ou `@du,dv`: relativo ao último ponto.
- `d<ângulo` e `@d<ângulo`: polar no plano (ângulo em graus a partir do eixo u).
- Um número só: distância na direção do cursor.
- Valores digitados na unidade da interface e convertidos para m (`UN.iL`). Tudo arredondado a 1e-6.

**Plano de trabalho** 🟢 `cad.js:42-58`: o modo `auto` escolhe YZ, XZ ou XY pela componente dominante da direção de vista. O nível vem do último ponto do comando. Sem ponto, vem do valor comum dos nós (modelo plano). Senão, 0.

**Snaps** `calcularCursor` 🟢 `cad.js:68-112`. Ordem de prioridade com OSNAP ligado:
1. nó visível a até 11 px;
2. interseção de barras (segmentos a menos de 1 mm, `TOL_INT = 1e-3`);
3. meio de barra a até 11 px;
4. ponto sobre barra a até 7 px (ignorado com ORTO e ponto anterior);
5. ponto livre no plano, com PASSO (grade) e ORTO aplicados depois.
- O nó arrastado é ignorado no snap (`ignorarNo`).

**Topologia** 🟢 `cad.js:183-249`:
- `TOL = 1e-4` m (0,1 mm) para nó coincidente.
- `noEm` reaproveita o nó existente, ou cria um e chama `conectarNo`, que divide toda barra cujo trecho interno passa pelo ponto.
- `dividirBarraEm(b, nid)`: a barra original vira o 1º trecho e um novo id vira o 2º. A liberação final passa para o 2º trecho.
  - Carga distribuída sem trecho passa a citar as duas barras.
  - Carga em trecho `a..b` é repartida entre os trechos.
  - Carga concentrada além do ponto passa para o 2º trecho, com `a` recalculado.
  - Carga móvel recebe o novo id na sequência do caminho.
- `barraConectada(pa, pb)` cria a barra dividida em todos os nós existentes sobre ela.
- `novaBarra` não duplica barra entre os mesmos nós (em qualquer sentido) e põe a barra nova na camada atual.
- Perfil padrão: o do comando PERFIL. Sem ele, o da última barra. Sem barras, `Ue 200 x 75 x 25 x 2.65`.
- `limparOrfaos` remove nós sem barras, exceto os que têm apoio ou carga nodal.
- 🟡 A tolerância de nó coincidente difere entre a interface (0,1 mm, `cad.js:13`) e o MCP (1 mm, `TOL = 1e-3` em `mcp_calcmetal.py`).

**Mouse e teclado** 🟢 `cad.js:1108-1190`:
- Botão direito arrastado gira. Botão do meio arrastado move. Roda dá zoom. Duplo clique do meio enquadra. Shift + meio também gira.
- Clique direito sem arrasto = Enter, ou menu de contexto sobre nó ou barra (`vinculos.js`).
- Janela da esquerda para a direita seleciona o que está dentro. Da direita para a esquerda seleciona o que cruza.
- Clique seleciona. Shift remove. Ctrl alterna.
- Arrastar o quadrado azul (grip) de um nó selecionado move o nó.
- F3 OSNAP, F7 GRADE, F8 ORTO, F9 PASSO. Ctrl+Z / Ctrl+Y desfaz / refaz. Ctrl+A seleciona as barras editáveis. Delete apaga. Esc cancela o comando, ou limpa seleção e medidas.
- Em `app.js`: Ctrl+S salva, F5 calcula, Ctrl+F localiza, Ctrl+B / Ctrl+Shift+B mostra ou oculta o painel esquerdo / direito.
- `[` e `]` giram as barras selecionadas −90° / +90° (`vinculos.js`).

**Escolha de barras para cargas** 🟢 `cad.js:784-820`: o campo "barra(s)" de uma carga, ao receber foco, entra em modo de escolha no desenho. Clique alterna, janela soma, Shift remove. Enter ou botão direito confirma. Esc cancela.

### Vinculação (`vinculos.js`) 🟢
- Paleta: engaste, articulado, rolete, livre, rótula no nó, travamento lateral, girar ±90°. Com seleção do tipo certo, aplica na seleção. Sem seleção, vira ferramenta de clique (Esc ou botão direito sai).
- `rotularNo(nid)`: rotula todas as barras do nó **menos uma**, que fica contínua para evitar mecanismo. A contínua é a mais vertical (maior |Δz|/L). Empate: menor id. Nó com menos de 2 barras é ignorado.
- β normalizado em [0, 360). β = 0 remove o campo.
- Travamento: `no.travado = true`. No cálculo, Lz, Lt e Lb das barras contínuas passam a ser medidos entre nós travados.
- Desenho: círculo vazado na ponta rotulada, triângulo laranja no nó travado, seção 2D do perfil e β no meio da barra.

### Camadas (`camadas.js`) 🟢
- `M.camadas = [{nome, cor, visivel, bloqueada}]`, `M.camada_atual`, `barra.camada` (ausente = `Geral`).
- `Geral` sempre existe. Camada citada numa barra e sem cadastro é criada. O nome é comparado sem diferenciar maiúsculas.
- Camada **só afeta edição e visualização**: barras ocultas ou bloqueadas continuam no cálculo.
- Nó visível ou editável: sem barras, ou usado por alguma barra visível ou editável. Snap e seleção só valem no que é visível ou editável.
- 10 cores em rodízio.

### Painéis de carga (`paineis.js`) 🟢
- Criados a partir de 3 ou mais nós selecionados. Carga inicial: 1º caso que não é o PP (ou `G`), valor 0, direção `Z`, área `real`.
- Prévia: `POST /api/paineis` 300 ms depois de cada mudança. Respostas antigas são descartadas por número de sequência.
- Lista na aba Painéis com a área (da prévia) e os casos com valor diferente de zero. Editor no painel Seleção.

### Vento 🟢
- **Prévia** (`app.js:536-555`): com `M.vento`, `POST /api/cargas_vento` 400 ms depois de cada mudança. Os casos de vento entram no seletor "Caso exibido" e as setas são desenhadas. Servidor antigo (404) gera aviso para reabrir o `abrir_interface.bat`.
- **Memória** (`abrirMemoriaVento`): versões ilustrada (`memoria_vento.js`) e texto. Copiar, baixar `.txt` ou `.html`, abrir para imprimir. Sem `memoria` na resposta, usa a do último cálculo.
- **Assistente** (`vento.js`): perguntas → `POST /api/vento_assistente {modelo sem vento, cfg}` 350 ms depois de cada resposta. Dois modos:
  - `barras` (pórtico plano): parede e telhado esquerdo/direito, com detecção automática editável;
  - `paineis`: papel de cada painel (automático, parede, telhado ou não recebe).
  - "Aplicar ao modelo" grava `M.vento = cfg`.
- Tabela `AV_UF` 🟡: faixa aproximada de V0 por estado, lida das isopletas da NBR 6123:1988. O assistente adota o maior valor da faixa. O próprio código pede "CONFERIR com a norma".

### Cálculo e resultados 🟢 `app.js:1486-1577`
- `calcular()`: `POST /api/calcular {modelo}`.
  - Erro: mostra `erro` e `texto` na aba Resultados.
  - Sucesso: guarda `RES`, preenche o seletor de combinações, gera o relatório, mostra "n OK, n não passam · peso", passa o modo para `aproveitamento` e carrega o diagrama.
- Seletor de combinação: "Envoltória ELU" (`__ENV_ELU__`), grupos ELU, ELS e casos.
- Modo `deformada` com a envoltória escolhida troca para a 1ª combinação ELS (a envoltória não tem deslocamentos).
- `carregarDiag`: `POST /api/resultado {nome, n: 21}`.
- Modos de vista: Modelo, Sólido 3D (geometria real dos perfis, `/api/geometrias`), Aproveitamento, Diagramas (My, Mz, N, Vz, Vy, T), Deformada. Escala logarítmica de −2 a 2.
- **Otimizar perfis**: confirmação, `POST /api/otimizar {modelo, por_barra: false}`, copia só a `secao` de cada barra, `salvarEstado`, mostra trocas, rodadas e peso antes/depois, e recalcula.
- **Troca de perfil** (cartão da barra): `POST /api/trocar_perfil {barra, filtro, so_meus, h_max, b_max}`. Aplicar troca o perfil e recalcula. Guarda o uso antes e depois para comparar.
- **Combinações**: `POST /api/combinacoes {modelo}`. Três modos de `gerar_combinacoes`:
  - `true`: todas automáticas, com desativação por chave em `combinacoes_desativadas`;
  - `'ELS'`: ELU do usuário + ELS automáticas;
  - `false`: só as do usuário.
  - Fator vazio ou 0 remove o caso da combinação.

### Relatório (`relatorio.js`) 🟢
- Gerado no navegador a partir de `RES.relatorio`, `RES.dim` e da envoltória ELU (`/api/resultado __ENV_ELU__`).
- Seções: 1 Resumo, 2 Aproveitamento por barra, 3 O que governa, 4 Consumo de aço por perfil, 5 Propriedades dos perfis, 6 Ações, combinações e análise, 7 Envoltória ELU, 8 Deslocamentos (ELS), 9 Detalhamento por barra, 10 Lista de material, 11 Tirantes e cargas móveis.
- `LIM_ALERTA = 0.85`: taxa acima disso e até 1 é "alerta". Uso da barra = max(taxa ELU, taxa ELS).
- Saídas: aba, tela cheia, PDF (abre a impressão), `.html`, `.txt` (`RES.texto`).
- Dentro do pywebview não há pop-up. A página vai por `POST /api/relatorio_temp` e abre no navegador padrão.

### Calculadora de capacidade (`calculadora.js`) 🟢
- Perfil isolado: vão, vínculo (biapoiada, biengastada, apoio + engaste, balanço), tipo de carga (q, P, compressão, tração, N + q, q + N), travamentos, γ (padrão 1,4), peso próprio, limite de flecha L/250.
- Travamentos aceitam `1,5; 3`, `a cada 1,5` ou `@1,5`, e `2x` ou `2 trav` (igualmente espaçados).
- `POST /api/capacidade` 450 ms depois de cada mudança. Curva carga × vão de 0,5 a 12 m, passo 0,5. Comparação entre perfis.
- Unidade própria (kN ou kgf), separada de `UN`. Parâmetros salvos em `localStorage['cm_calc']`.

### Ferramentas (`ferramentas.js`) 🟢
- **Ligações**: parafusos, solda, placa de base. Pré-preenche os esforços da barra selecionada pela envoltória ELU (`N`, `Ntr`, `Ncomp`, `V`).
- **Ligações soldadas das treliças**: exige cálculo. Eletrodo, perna `w` (vazia = automática), escopo (todas ou selecionadas), padronizar, gussets por nó e espessura (gravados no modelo). Botão "sugerir nós".
- **Lista de material**.
- **Exportar DXF**: mm ou m; camadas por perfil ou por camada; vista automática, 3D ou XZ; textos; números dos nós; cor pela taxa.
- **Recarregar motor**: relê os `.py` e recarrega os perfis.

### Unidades (`unidades.js`) 🟢
- Força kN ou kgf (1 kgf = 9,80665 N). Comprimento m ou cm. Derivadas: q = F/L, M = F·L, p = F/L².
- As funções diretas (`F`, `L`, `Q`, `M`, `P`) convertem interno → exibido. As inversas (`iF`, `iL`, ...) convertem exibido → interno.
- Casas decimais: kgf e cm tiram 2 casas.
- `fmtS`: casas pela grandeza (≥1000 → 0; ≥100 → 1; ≥1 → 2; ≥0,01 → 3; senão 3 algarismos significativos).
- `vUN` tira o ruído de ponto flutuante (`toPrecision(10)`).

### Localizar 🟢 `app.js:835-869`
- Sintaxe: `150` ou `b150` (barra), `n29` (nó), `b10,12,15`, `b10-15`. Faixa limitada a 5 000 ids.
- Seleciona, centraliza a câmera (aproxima, nunca afasta) e destaca por 2,5 s. Avisa ids inexistentes e barras em camada oculta.

### Automação pela URL (hash) 🟢 `app.js:2151-2176`
`#arq=…`, `un=kgf,cm`, `aba_esq=…`, `vento[&uf=RS]`, `gerador=trelica&forma=…&tipo=…`, `vazio`, `vista=xz`, `cmds=B|0,0,0|@2<90|` (comandos CAD separados por `|`), `autoteste`, `calc` com `comp`, `comb`, `modo`, `sel`, `aba`, e `relatorio` (substitui a página pelo relatório).

### Diálogos 🟡
- `modal()` próprio para formulários. Mas `confirm()` e `alert()` nativos aparecem em otimizar perfis, apagar combinações e substituir combinações. No pywebview, eles bloqueiam a janela até a resposta.

### Persistência local (`localStorage`) 🟢
| Chave | Conteúdo |
|---|---|
| `calcmetal.unidades` | `{forca, comp}` |
| `calcmetal.largura.<lado>` | largura do painel lateral |
| `cm_aba_esq`, `cm_aba_dir` | aba aberta |
| `cm_oculto_esquerda`, `cm_oculto_direita` | painel oculto |
| `cm_recolher_ao_calcular` | `'1'` ou vazio |
| `cm_subaba` | sub-aba do painel Modelo (padrão `barras`) |
| `cm_calc` | parâmetros da calculadora |

### Observações
- 🟢 Sem dependências externas: canvas 2D para o desenho, SVG gerado em texto para o relatório e a memória do vento.
- 🟢 Comandos e mensagens em português. Os apelidos em inglês imitam o AutoCAD.
- 🟡 O escape de HTML (`esc`) é aplicado nos nomes vindos do modelo. O modelo é local, então o risco de injeção é baixo.
- 🟡 Corridas de rede são tratadas por número de sequência (`COMBOS_SEQ`, `PAIN.seq`, `VENTO_G.seq`, `AV.seq`, `CALC.seq`). `calcular()` não tem essa proteção. O botão fica desativado durante o cálculo, mas F5 e o modelo ao vivo (`calcular: true`) podem disparar outro cálculo, e as respostas podem chegar fora de ordem.

### Lacunas decididas pelo usuário (2026-11-29)
Decisões sobre os achados acima. O Reversa só documenta: o código não foi alterado.

1. 🔴 **Ctrl+Z após alteração do Claude**: corrigir. Separar dois casos em `carregarModelo` / `CAD.aoCarregar`:
   - abrir arquivo, modelo novo, importar ou aplicar JSON inteiro: zera as pilhas;
   - modelo vindo de fora por `/api/vivo` (Claude ou MCP): empilha o estado anterior, como uma edição comum, e não zera as pilhas.
   - Com isso, a mitigação "Ctrl+Z recupera" da corrida interface × MCP (correção 10) passa a valer.
2. 🔴 **Tabela quebra referências**: corrigir.
   - Campo `id` de nós e barras só leitura na tabela. Sem renumeração.
   - Excluir nó: confirmar ("o nó tem N barras ligadas, excluir também?") e remover as barras, cargas nodais, cargas das barras removidas e referências em painéis.
   - Validar referências a cada edição (barra → nó inexistente, carga → barra ou nó inexistente) e marcar a linha com erro na hora.
3. 🟡 **Edições fora do desfazer**: corrigir. Tabelas, editor de combinações e editor JSON chamam `salvarEstado()` antes de alterar, como os comandos CAD.
4. 🟡 **Tolerância de nó**: padronizar em 1 mm. Uma constante só para `TOL` (`cad.js:13`) e `TOL_INT`, igual ao MCP. Motivo: 0,1 mm gera nós quase coincidentes em coordenadas importadas ou arredondadas, que não se ligam e deixam o modelo hipostático.
5. 🟡 **Cálculos fora de ordem**: corrigir. `calcular()` ganha número sequencial, como as prévias. Resposta mais antiga que o último pedido é descartada.
6. 🟡 **V0 por estado**: manter o comportamento (maior valor da faixa, aviso para conferir no mapa).
   - 🔴 LACUNA: a tabela `AV_UF` cita as isopletas da NBR 6123:1988, mas o resto do projeto usa a NBR 6123:2023 (memória do vento, S3). Conferir se o mapa de isopletas mudou na edição 2023 e atualizar a referência e os valores.
   - Levar o aviso "V0 adotado pela faixa do estado, conferir no mapa" para a memória do vento e o relatório, não só para a tela do assistente.

---

## Módulo `importacao`

**Arquivos:** `ferramentas/importar_lsf.py` (167 linhas), `ferramentas/importar_catalogo_mcalc.py` (83 linhas), dependência externa `../lsf_reader.py` (142 linhas, fora da pasta do projeto, em `Desktop/CALC`).
**Propósito:** trazer dados do mCalcLSF (Stabile) para o CalcMetal: (a) projetos `.lsf` viram modelo JSON do CalcMetal; (b) a biblioteca de perfis laminados/soldados da instalação local vira `calcmetal/dados/catalogo.json`.

### 1. Leitor do formato TEXT4 (`../lsf_reader.py`) 🟢

Formato obtido por engenharia reversa (mCalcLSF 1.0.117.2235). Arquivo texto cp1252: linha 1 `TEXT4`, linha 2 assinatura, depois pares `<código>\n<valor>`.

| Código | Significado |
|---|---|
| 1, 2 | char/bool, int → `int` |
| 3 | double → `float` |
| 4 | string (cp1252) |
| 5 / 7 | abre / fecha BLOCO |
| 6 / 8 | abre / fecha ENTIDADE |
| 9 | blob `S=<bytes> L=<linhas>` seguido de N linhas base64 (conteúdo ofuscado, não decodificado) |
| 255 | EOF |

- `tokens(path)`: gerador de `(código, valor)`; levanta `ValueError` se a linha 1 não for `TEXT4`. 🟢
- `parse(path)`: monta árvore com pilha; devolve `{nome_bloco: nó}` só dos blocos de primeiro nível. Blocos com mesmo nome se sobrescrevem (fica o último). 🟢
- `_pairs(block, name)`: agrupa cada entidade `name` com a `Entidade` que a precede (metadados: `[ver, id, ?, layer?, ?, visivel, id_tempo]`). 🟢
- `modelo()` / `exportar()`: dump bruto em JSON + CSV de barras. Não usados pelo CalcMetal (só pelo uso direto em linha de comando). 🟢

### 2. Importador de projeto (`importar_lsf.importar(caminho) -> (modelo_dict, avisos)`) 🟢

Pontos de entrada:
- CLI: `python ferramentas/importar_lsf.py arq.lsf [saida.json]` (padrão `<arq>_calcmetal.json`). 🟢
- HTTP: `POST /api/importar_lsf {caminho}` (`servidor.py:779-783`) → `{ok, modelo, avisos}`. A interface (`web/app.js:1703` `acaoImportar`) lista os recentes do mCalcLSF via `GET /api/lsf_recentes` (lê `%APPDATA%/Stabile64/Lsf1/Lsf.mru`), carrega o modelo como `importados/<nome>.json (não salvo)` e mostra `avisos_importacao` na aba Seleção (`app.js:1263`). 🟢

Algoritmo, na ordem do código:

1. **Unidade:** se o valor `256` não está no bloco `Dados`, aviso "Unidade de força diferente de kgf?". O teste é heurístico (procura o inteiro 256 em qualquer posição). 🟡
2. **Hipóteses:** `LSF2Estados` (strings). O nome do peso próprio vem de `LSF2PesoProprio` (padrão `Peso-Próprio`). A lista é completada com o nome do PP até `nest = LSF2Combinacoes[3]`. Supõe que o PP é sempre o último estado. 🟡
3. **Aço:** `LSF2LSFDATA` → `CFG_aco` (padrão `ZAR-230`). Se não existe em `materiais.ACOS` (comparação sem caixa), aviso e usa `ZAR-230`. Atenção: a comparação ignora caixa, mas o nome gravado mantém a caixa original do `.lsf`. 🟢
4. **Perfis por barra:** `LSF2Dimensionamento.valores[3::14]` (nome + 13 doubles). Associação por **índice** com a lista de `Linha` (barra i ↔ perfil i). 🟡 Cada nome é validado com `secoes.por_nome`; falha vira aviso, a barra mantém o nome.
5. **Nós:** id = posição sequencial + 1 (não usa o id da `Entidade`). Coordenadas `v[1..3]` em m, arredondadas a 6 casas. Restrições `v[5:17]` = 6 pares (restrito, mola). `apoio = [0/1]*6` só se houver alguma restrição; `molas` = valor da mola nos GL não restritos. **Molas sem conversão de unidade** (aviso emitido). 🟢
6. **Barras:** `ni = v[1]+1`, `nf = v[2]+1` (índices 0-based na ordem dos pontos). 🟡 `secao = perfil` ou `'DEFINIR'`; `material = aco`. Se `v[4] == 3` → treliça: `lib_i = lib_f = 'rotula'`, `_tipo = 'trelica'`. E, G, nome e liberações parciais da `Linha` **não** são importados. 🟢
7. **Cargas distribuídas** (`Distribuida/CDistribuida`): `bar=v[1]`, `est=v[2]`, `q=v[5]`, `q2=v[6]`, `cod=v[7]`.
   - Estado do PP ou índice fora da lista → descartada (o CalcMetal gera o próprio PP no caso `PP`). 🟢
   - `cod ∉ {7, 8}` → aviso e descartada. 🟢
   - `q2 ≠ 0` → aviso "segundo valor ignorado": **carga trapezoidal vira uniforme com q1**. 🟢
   - Gravada como `q = [0, 0, q·KGF]` (global Z, kN/m), **sem troca de sinal**. 🟢 Sinal confirmado pelo usuário (2026-11-29): no mCalcLSF carga para baixo é negativa, igual ao CalcMetal (geradores usam `q = [0, 0, -valor]`), então não precisa inverter. 🔴 Continua aberto: o docstring diz "7 e 8 = vertical global — CONFERIR"; o sentido (para baixo = negativo no CalcMetal?) e a diferença entre 7 e 8 (projeção × comprimento real?) não estão confirmados.
8. **Cargas concentradas** (`Concentradas/CConcentrada`): `no=v[1]`, `est=v[2]`, `F = [v4, v5, v6, v8, v9, v10]` → `Fx, Fy, Fz, Mx, My, Mz` × KGF (kN e kN·m, só componentes ≠ 0). Supõe eixos globais e sinais iguais. Momento em kgf·m → kN·m pelo mesmo fator. 🟡
9. **Ações** (`classificar(nome)`), só para estados com carga:

| Prefixo do nome | natureza | categoria | Observação |
|---|---|---|---|
| `AP…` | permanente | `industrializados_adicoes` (γg 1,40) | `_obs` "CONFIRA" |
| `SC…` com `TELHADO` | variável | `cobertura` | |
| `SC…` | variável | `uso_residencial` (ψ 0,5/0,4/0,3) | `_obs` "CONFIRA psi" |
| `V<dígito>…` | variável | `vento`, `grupo: 'vento'` | |
| outros | variável | `uso_comercial` | `_obs` "classificação padrão" |

10. **Combinações** (`ler_combinacoes(vals, nest)`): layout `[?, ncomb, ?, nestados, (nome, (ativo, fator, ?, ?)×nestados, 5 campos)×ncomb]`. Fator de estado inativo = 0. 🟡 (layout inferido, campos `?` não documentados). Cada uma vira `combinacoes['mCalc <nome>'] = {caso: fator, _tipo: 'ELU'}`; o PP é renomeado para `PP`; fatores de estados sem carga são descartados em silêncio. 🟢
11. **Saída:** `descricao`, `avisos_importacao` (avisos + "Comprimentos de flambagem/travamentos NÃO importados"), `peso_proprio: 'PP'`, `material_padrao`, `nos`, `barras`, `cargas_barras`, `cargas_nodais`, `acoes`, `combinacoes?`. `gerar_combinacoes = 'ELS'` se vieram combinações (ELU do mCalc + ELS automáticas) ou `True` (todas automáticas). 🟢

Constante: `KGF = 9.80665e-3` (kgf → kN). 🟢

### 3. Gerador do catálogo (`importar_catalogo_mcalc.main()`) 🟢

Uso pessoal, roda à mão: `python ferramentas/importar_catalogo_mcalc.py ["C:/Program Files/Stabile/mCalcLSF"]`. **Sobrescreve** `calcmetal/dados/catalogo.json` inteiro (hoje 866 entradas) — o catálogo do módulo `secoes` é produto deste script.

- `ler_vis()`: `Perfis/Listas/Perfis.vis` (cp1252), grupos `;NOME`, uma linha por perfil (`nome;dims` ou só dims). 🟢
- `ler_geo_whp()`: `Perfis/Listas/Perfis.geo` binário. Assinatura `STABILE STPERFIS` (assert); n de grupos em `0x14`; diretório em `0x30`, 16 bytes por entrada (nome 8 bytes, tamanho, offset); grupo `WHP` = registros de 13 doubles (104 bytes) a partir de `offset+12`. 🟢
- Grupos lidos: `WHP, IPE, HELDP, CS, CVS, VS, ULAM (U lam), LLM (L lam), TW (WT)`. 🟢
- Nome normalizado por `chave()`: maiúsculas, vírgula → ponto, `X` → ` X `, espaços únicos. `setdefault`: o primeiro perfil com a mesma chave vence. IPE ganha também o apelido curto `IPE <altura>`. 🟢
- Cantoneira laminada: nome `LLM a x t`, dims = 2 valores. Demais: 4 dims. 🟢
- Só W/HP recebem `props` de tabela, casando pelas 4 dims arredondadas a 2 casas: `A cm²→m²`, `Ix→Iy`, `Iy→Iz` (troca de eixos para a convenção do CalcMetal: y forte), `Wx→Wy`, **`Wz = Iy/(bf/2)` calculado** (não vem da tabela), `J`, `Cw cm⁶→m⁶`, `massa`. Os demais tipos têm propriedades calculadas pelas dimensões em `secoes`. 🟢 `rx, ry` lidos e descartados.

### Achados do módulo

| # | Achado | Confiança | Impacto |
|---|---|---|---|
| I1 | Sinal OK (confirmado: negativo = para baixo nos dois programas). Diferença entre códigos 7 e 8 (comprimento real × projeção?) não confirmada | 🟡 | Em barra inclinada, carga em projeção lida como comprimento real fica maior que a real |
| I2 | Carga trapezoidal (`q2`) vira uniforme com `q1`, só com aviso | 🟢 | Erro de carga se q2 ≠ q1 |
| I3 | Molas importadas sem conversão kgf → kN | 🟢 | Rigidez de apoio ~100× maior (kgf/m lido como kN/m) |
| I4 | Associação perfil ↔ barra e nó ↔ índice por posição | 🟡 | Se a ordem do `.lsf` divergir, perfis trocados sem aviso |
| I5 | Flambagem/travamentos, liberações parciais, E/G da barra não importados | 🟢 | Aviso existe; o usuário revisa |
| I6 | Combinações do mCalc entram só como ELU; fatores de estados sem carga caem em silêncio | 🟢 | Pequeno |
| I7 | `CFG_aco` aceito sem caixa mas gravado com a caixa original | 🟡 | `materiais.material()` pode não achar o nome |
| I8 | `/api/importar_lsf` lê qualquer caminho local informado (sem `_dentro`); exceção vira erro HTTP genérico | 🟡 | Local; mesmo achado de segurança do `servidor-http` |
| I9 | `lsf_reader.py` fica fora do projeto (`../`); mover a pasta quebra a importação | 🟢 | Fragilidade de distribuição |
| I10 | O catálogo é regenerado por sobrescrita; perfis adicionados à mão em `catalogo.json` se perdem | 🟢 | Manutenção |
