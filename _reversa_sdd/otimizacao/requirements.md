# Otimização de Perfis e Calculadora de Capacidade

> Unit `otimizacao` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/otimizar.py` (179 l.), `calcmetal/capacidade.py` (303 l.); integração em `servidor.py:271-283,539-577`, `mcp_calcmetal.py` (`t_otimizar_perfis`); ver `code-analysis.md` (módulo `otimizacao`), `domain.md` (RN-OTI-01 a 06, RN-DIM-10), `flowcharts/otimizacao.md`, ADR-017, ADR-015.

## Visão Geral

Dois serviços sobre o dimensionamento:
- **Otimização** (`otimizar`): troca o perfil de cada grupo de barras pelo mais leve da mesma família que atende ELU e ELS, refazendo a análise até convergir, sem nunca devolver um modelo pior que um original aprovado.
- **Calculadora de capacidade** (`capacidade`): barra reta isolada com vínculo típico, travamentos e um tipo de carga; devolve a carga **característica** máxima pelo ELU e pelo ELS, o critério que governa e a memória. Usa as mesmas rotinas de resistência do dimensionamento. 🟢

## Responsabilidades

- Analisar o modelo com as opções do relatório (`analisar`). 🟢 `otimizar.py:17-26`
- Listar os candidatos da família (`candidatos_da_familia`) e descartar os inviáveis com um pré-filtro barato (`_prefiltro`). 🟢 `otimizar.py:37-86`
- Conduzir o laço monotônico e o resumo (`otimizar`). 🟢 `otimizar.py:89-179`
- Resolver esforços de viga 1D por elementos finitos (`_viga`). 🟢 `capacidade.py:35-69`
- Calcular comprimentos de flambagem, Lb e Cb por trecho, B1 e a carga máxima por bisseção (`capacidade`). 🟢 `capacidade.py:72-229`
- Produzir a memória da calculadora (`_memoria`) e a curva carga × vão (`curva`). 🟢 `capacidade.py:232-303`

## Regras de Negócio

### Otimização
- RN-01: `analisar`: ELU = combinações do tipo `ELU` (sem combinações: todos os casos); ELS = combinações cujo tipo começa com `ELS`. Com `segunda_ordem` (padrão true), prepara a 2ª ordem com as ELS que não são ELU como extras, `imperfeicoes` (padrão true) e `reducao_rigidez` (padrão `auto`). 🟢 `otimizar.py:17-26`
- RN-02: taxa de uma barra = máx(razão ELU, razão ELS); resultado com `erro` → ∞. Taxa do grupo = maior taxa das suas barras. 🟢 `otimizar.py:29-34,113-114`
- RN-03: grupos: por perfil original (padrão) ou por barra (`por_barra`); `barras` limita a seleção; as barras fora da seleção não mudam. 🟢 `otimizar.py:96-100` (RN-OTI-02)
- RN-04: candidatos: perfis da lista com o mesmo `tipo` de seção do perfil atual, do mais leve ao mais pesado (`peso`, kN/m). Seção `CA` acrescenta `CA <dims>` para cada `Ue`/`UENR` da lista. O perfil atual sempre concorre. Nomes que o construtor não reconhece são ignorados. 🟢 `otimizar.py:50-68` (RN-OTI-01)
- RN-05: pré-filtro (condição necessária): se |N|/(A·fyd) + |My|/(k·Wy·fyd) + |Mz|/(k·Wz·fyd) > 1 em algum dos 21 pontos de alguma combinação ELU, o candidato é descartado sem verificação. fyd = fy/1,1; k = 1,0 (NBR 14762) ou 1,7 (laminado). Seção sem Wy ou Wz passa. 🟢 `otimizar.py:71-86` (RN-OTI-06)
- RN-06: rodada 1, com os esforços da análise original: cada grupo recebe o candidato mais leve que passa (taxa prévia ≤ `limite`, padrão 1,0). 🟢 `otimizar.py:123-145` (RN-OTI-03)
- RN-07: rodadas seguintes (análise refeita): só os grupos com taxa > `limite` trocam, e só por perfil **mais pesado** que o atual. 🟢 `otimizar.py:126-140` (RN-OTI-03)
- RN-08: verificação de candidato = `verificar_barra(..., sec=s, grau=...)` com os esforços atuais (prévia; flechas corrigidas pela inércia). 🟢 `otimizar.py:142`
- RN-09: nenhum candidato passa → grupo em `sem_solucao` e recebe o mais pesado da família. 🟢 `otimizar.py:146-148` (RN-OTI-05)
- RN-10: o laço para quando nenhuma troca acontece ou em `max_iter` = 5 rodadas; `convergiu` = última rodada sem troca. 🟢 `otimizar.py:122-125,173`
- RN-11: verificação final com análise refeita. Se **todos** os grupos originais passavam e o resultado é mais pesado (ou igual) ou tem algum grupo reprovado, os perfis originais são restaurados (`mantido_original = true`). 🟢 `otimizar.py:156-166` (RN-OTI-04)
- RN-12: peso = Σ peso·L de **todas** as barras do modelo (kN). Resumo: `{trocas[{grupo, barras, de, para, razao}], sem_solucao[{grupo, barras}], iteracoes, convergiu, mantido_original, peso_antes, peso_depois, dim}`; `trocas` lista todos os grupos (inclusive os que não mudaram). Grupo com taxa final > `limite` entra em `sem_solucao`. 🟢 `otimizar.py:167-174`
- RN-13: grupo que ficou sem solução numa rodada e passou depois (com o perfil mais pesado, após a análise refeita) continua em `sem_solucao`. 🟡 `otimizar.py:133-134,147,150` (ver Q-01)
- RN-14: cache de seções por nome (`_SEC`) vale pela vida do processo. 🟡 `otimizar.py:41-47` (ver Q-02)
- RN-15: `api_otimizar` roda numa cópia: devolve o modelo com os perfis trocados, sem alterar o cálculo atual. Candidatos = `lista_perfis()` (catálogo + perfis do usuário). Pesos convertidos para kgf (× 1000/9,80665). 🟢 `servidor.py:271-283`

### Calculadora de capacidade
- RN-16: entradas: perfil, aço, L > 0 (servidor: 0 < L ≤ 100 m), `vinculo` ∈ {`biapoiada`, `biengastada`, `apoio_engaste`, `balanco`}, `tipo`, `beta` ou `eixo`, `a`, `N_fixo`, `q_fixo`, `trav_lateral`, `trav_plano`, `lateral_torcao` (padrão true), `aplicacao` (`centro`/`inferior`/`superior`), `gama` (padrão 1,4), `peso_proprio` (padrão true), `lim_flecha` (padrão 250; 0 desliga). L ≤ 0 → `ValueError` "Comprimento deve ser maior que zero"; vínculo inválido → "vinculo invalido: X". 🟢 `capacidade.py:91-100`, `servidor.py:545-547`
- RN-17: esforços por viga de Euler-Bernoulli em elementos finitos 1D (60 elementos; 30 na curva), EI = 1, com nó extra na posição de P; superposição linear. Balanço = engaste em x = 0, livre em L. 🟢 `capacidade.py:35-69`
- RN-18: giro β: a carga vertical se decompõe em z' (cos β → My, Vz, flecha com Iy) e y' (sen β → Mz, Vy, flecha com Iz). `eixo = 'fraco'` sem β → β = 90°. 🟢 `capacidade.py:104-111`
- RN-19: comprimentos de flambagem: sem travamento, K·L com K (Tabela E.1 da NBR 8800): biapoiada 1,0; biengastada 0,65; apoio+engaste 0,80; balanço 2,10. Com travamentos: maior trecho com K = 1; no balanço, o trecho da ponta livre usa K = 2,1. Ly ← `trav_plano`; Lz ← `trav_lateral`; Lt = Lz se `lateral_torcao`, senão K·L. 🟢 `capacidade.py:26,72-88,116-118`
- RN-20: FLT por trecho entre travamentos laterais: Lb = comprimento do trecho × fator de altura (centro e inferior 1,0; superior 1,2; balanço com carga superior 1,4); Lt do trecho = comprimento do trecho se `lateral_torcao`. Cb pelo diagrama de momento do tipo de carga no trecho (21 pontos); balanço → Cb = 1,0. 🟢 `capacidade.py:122-148` (🔴 fator de altura: correções 3 e 4 decididas, ver T-09)
- RN-21: tipos de carga (λ = fator procurado): `compressao` (N), `tracao` (N), `q` (kN/m vertical), `P` (kN em x = a; padrão L/2, balanço L), `N+q` (q, com `N_fixo` de compressão), `q+N` (N de compressão, com `q_fixo`). 🟢 `capacidade.py:94-96,113-114,153-160`
- RN-22: esforços de cálculo: N = γ·λ (ou γ·N_fixo); qd = 1,25·peso próprio + γ·q; Pd = γ·λ. γg = 1,25 fixo. 🟢 `capacidade.py:32,153-162`
- RN-23: amplificação por plano B1 = 1/(1 − Nsd/Ne), Cm = 1, com Ne,y = π²EIy/Ly² e Ne,z = π²EIz/Lz²; B1 só no plano com componente de carga; sem compressão B1 = 1; Nsd ≥ Ne → razão ∞ ("instabilidade (N >= Ne)"). 🟢 `capacidade.py:149-175`
- RN-24: razão = maior valor de `verificar_ponto(R, N, Vy, Vz, My, Mz, MyRd do trecho)` em todos os pontos da malha. 🟢 `capacidade.py:172-181`
- RN-25: λ_ELU por bisseção: se razão(0) ≥ 1 (peso próprio sozinho já falha) → 0; senão dobra `hi` até falhar (limite 10⁷), depois até 48 iterações ou tolerância relativa 10⁻⁶; λ_ELU = limite inferior. 🟢 `capacidade.py:183-201`
- RN-26: ELS só com `lim_flecha` > 0 e carga transversal (ou peso próprio): flecha limite = L/lim (balanço: 2L/lim); flecha resultante dos 2 planos k = hypot(cos β/(E·Iy), sen β/(E·Iz)); λ_ELS = (limite − flecha fixa)/flecha unitária, ≥ 0. Em `q+N` só vale 0 quando a flecha fixa já passa do limite; senão não há ELS. 🟢 `capacidade.py:203-216`
- RN-27: resultado = mín(λ_ELU, λ_ELS); `governa` = ELU se não há ELS ou λ_ELU ≤ λ_ELS, senão ELS. Unidade do resultado: kN/m para `q` e `N+q`, kN para os demais. `elu_calculo` = λ_ELU · γ. 🟢 `capacidade.py:217-225`
- RN-28: memória em português com vírgula decimal; `unidade = 'kgf'` converte só a memória (1 kN = 1/0,00980665 kgf). Seções: dados, comprimentos de flambagem, resistências, ELU (esforços no nível máximo, B1, Ne, verificação determinante), ELS, resultado. 🟢 `capacidade.py:232-287`
- RN-29: `curva`: carga máxima × vão de Lmin a Lmax (padrão 0,5–12 m, passo 0,5), travamentos nas mesmas frações do vão, P na mesma fração; vãos com erro são omitidos. No servidor, no máximo 200 pontos. 🟢 `capacidade.py:290-303`, `servidor.py:560-563`
- RN-30: `api_capacidade`: perfil principal com memória e até 5 perfis de comparação; erro numa comparação vira `{perfil, erro}` sem derrubar o resto; erro no principal propaga. Cargas fixas chegam sempre em kN. 🟢 `servidor.py:539-577`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Escolher o perfil mais leve da família que passa | Must | `test_otimizar_terca`: converge, tipo Ue, razão ≤ 1, todos os Ue mais leves reprovam |
| RF-02 | Não trocar de família | Must | `U 150x50x2` na lista nunca é escolhido para uma terça Ue |
| RF-03 | Laço monotônico com no máximo 5 rodadas | Must | após a 1ª rodada nenhum grupo fica mais leve |
| RF-04 | Nunca piorar um modelo aprovado | Must | modelo aprovado que não fica mais leve → `mantido_original = true` e perfis originais |
| RF-05 | Grupo sem solução recebe o mais pesado | Must | grupo impossível em `sem_solucao` com o último candidato |
| RF-06 | Otimizar sem alterar o cálculo atual | Must | `api_otimizar` devolve `modelo` novo; `ESTADO` intocado |
| RF-07 | Capacidade ELU por bisseção | Must | biapoiada, `tipo='q'`, sem peso próprio e sem flambagem: λ·γ·L²/8 ≈ MRd |
| RF-08 | Capacidade ELS por flecha | Must | biapoiada, `q`: λ_ELS = (L/250)·384EI/(5L⁴) |
| RF-09 | Comprimentos de flambagem por vínculo e travamentos | Must | biengastada sem travamento → 0,65L; travamentos a L/3 → L/3 |
| RF-10 | Flexão oblíqua por β | Should | β = 90° equivale a `eixo='fraco'` |
| RF-11 | Amplificação B1 e instabilidade | Must | N ≥ Ne → λ menor e "instabilidade (N >= Ne)" |
| RF-12 | Memória em kN ou kgf | Should | `unidade='kgf'` multiplica forças da memória por 101,97 |
| RF-13 | Curva carga × vão e comparação de até 5 perfis | Should | comparação com perfil inválido devolve `erro` só nele |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Convergência | Laço termina em ≤ 5 rodadas; perfis só sobem após a 1ª | `otimizar.py:122-140` | 🟢 |
| Desempenho | Pré-filtro evita `verificar_barra` em candidatos inviáveis; cache de seções por nome | `otimizar.py:41-47,71-86` | 🟢 |
| Desempenho | Até 6 análises completas por otimização (original + 4 refeitas + final) | `otimizar.py:117,127,157` | 🟢 |
| Desempenho | Calculadora: bisseção de até ~70 avaliações × 61 pontos; curva com 30 elementos | `capacidade.py:189-199,297` | 🟢 |
| Isolamento | Otimização no servidor numa cópia do modelo | `servidor.py:275-279` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado a terça de teste de 3 m e a lista com 5 perfis Ue e um U
Quando otimizar é chamada
Então convergiu é verdadeiro
E o perfil escolhido é Ue com razão ≤ 1,0
E todo Ue mais leve que o escolhido tem razão ELU ou ELS > 1,0

Dado um modelo em que todos os grupos já passam e nenhum candidato mais leve passa
Quando otimizar é chamada
Então mantido_original é verdadeiro e os perfis são os originais

Dado um grupo em que nem o perfil mais pesado da família passa
Quando otimizar é chamada
Então o grupo aparece em sem_solucao e recebe o perfil mais pesado

Dado uma barra biapoiada de 6 m, tipo "q", sem peso próprio, lim_flecha 250
Quando capacidade é chamada
Então max = mín(ELU, ELS) e governa indica o menor
E a memória termina com "RESULTADO: carga característica máxima = ... (governa ELU|ELS)"

Dado L = 0
Quando capacidade é chamada
Então ValueError "Comprimento deve ser maior que zero"

Dado vinculo = "articulada"
Quando capacidade é chamada
Então ValueError "vinculo invalido: articulada"

Dado um perfil cujo peso próprio sozinho já reprova a barra
Quando capacidade é chamada
Então elu = 0
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Laço, família, nunca piora (RF-01 a RF-05) | Must | Ferramenta usada no fim de cada projeto; erro aqui troca perfil por um que não passa |
| Isolamento no servidor (RF-06) | Must | Evita perder o cálculo atual |
| Capacidade ELU/ELS, flambagem, B1 (RF-07 a RF-09, RF-11) | Must | Aba Calculadora, consulta rápida |
| β, kgf, curva e comparação (RF-10, RF-12, RF-13) | Should | Conveniência |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/otimizar.py` | `analisar`, `razao_total`, `familia`, `_SEC`, `_sec`, `candidatos_da_familia`, `_prefiltro`, `otimizar`, `_comprimento` | 🟢 |
| `calcmetal/capacidade.py` | `K_VINC`, `NOMES_VINC`, `K_ALTURA`, `GAMA_G`, `KGF`, `_viga`, `_segmentos`, `_comp_flamb`, `capacidade`, `_f`, `_memoria`, `curva` | 🟢 |
| `servidor.py` | `api_otimizar`, `api_capacidade` | 🟢 (integração; spec principal em `servidor-http`) |
| `mcp_calcmetal.py` | `t_otimizar_perfis` | 🟢 (integração; spec principal em `mcp`) |
