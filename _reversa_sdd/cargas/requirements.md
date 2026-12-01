# Cargas de Área e Cargas Móveis

> Unit `cargas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/paineis.py` (383 l.), `calcmetal/moveis.py` (112 l.); integração em `calcmetal/arquivo.py:68-83`, `servidor.py:331,490-505`, `calcmetal/analise.py:210`, `calcmetal/vento.py:355-359,537-561`; ver `code-analysis.md` (módulo `cargas`), `domain.md` (RN-CAR-01 a 08), `flowcharts/cargas.md`, ADR-009.

## Visão Geral

Converte duas cargas "de alto nível" do JSON em cargas de barra do `Modelo`:
- **Painéis de carga**: carga por área (kN/m²) num polígono plano de nós, distribuída às barras receptoras por faixa de influência (1 direção, telha sobre terças) ou pela barra mais próxima (2 direções, laje). A mesma rotina distribui as pressões de vento do modo painéis.
- **Cargas móveis**: trem-tipo de forças concentradas que percorre um caminho de barras; cada posição vira um caso de carga, todos no mesmo grupo (mutuamente exclusivos). 🟢

## Responsabilidades

- Calcular o plano, o contorno (casco convexo) e a área de um painel (`geometria`). 🟢 `paineis.py:39-116`
- Escolher as barras receptoras (`receptoras`). 🟢 `paineis.py:119-162`
- Distribuir em 1 direção por faixa de influência, com trapézio equivalente por barra (`distribuir`). 🟢 `paineis.py:165-308`
- Distribuir em 2 direções pela barra mais próxima, com 8 trapézios por barra (`_distribuir_2d`). 🟢 `paineis.py:186-234,311-368`
- Aplicar os painéis do JSON ao modelo e juntar avisos (`aplicar`). 🟢 `paineis.py:371-383`
- Orientar o caminho de uma carga móvel (`caminho`), gerar as posições (`posicoes`) e os casos (`aplicar`). 🟢 `moveis.py:27-112`

## Regras de Negócio

### Geometria do painel
- RN-01: painel com nó inexistente → `ValueError` "painel X: nó(s) [...] não existem"; menos de 3 nós distintos → "painel X: precisa de 3 ou mais nós". 🟢 `paineis.py:98-103`
- RN-02: plano médio por SVD: centro = média dos nós; normal = 3º vetor singular, orientada com nz ≥ 0 (desempate: ny ≥ 0, depois nx ≥ 0); e1 = 1º vetor singular; e2 = n × e1. 🟢 `paineis.py:39-49`
- RN-03: coplanaridade: maior afastamento ≤ máx(0,02 m; 0,5 % da maior extensão dos nós). Senão `ValueError` "os nós não estão num mesmo plano (afastamento de X cm). Num telhado de duas águas, crie um painel por água.". 🟢 `paineis.py:105-109` (RN-CAR-01)
- RN-04: contorno = casco convexo 2D (Andrew, anti-horário) dos nós projetados; a ordem dos nós no JSON não importa. Casco com menos de 3 pontos → "os nós estão alinhados (área nula)". 🟢 `paineis.py:52-69,110-113`
- RN-05: área = fórmula do laço no plano do painel (área real inclinada); área projetada = área · |nz|; inclinação = acos(|nz|). 🟢 `paineis.py:114-115,304-305`
- RN-06: painel côncavo é tratado como o seu casco convexo. 🟡 `paineis.py:111` (ADR-009; ver Q-02)

### Barras receptoras
- RN-07: candidatas: as duas pontas a ≤ máx(0,02 m; 1 mm) do plano e o ponto médio dentro do contorno (tolerância 10⁻⁴). 🟢 `paineis.py:123-133`
- RN-08: `receptoras.barras` → só as candidatas com esses ids; `receptoras.camada` → só as candidatas com essa camada (`barras[].camada` no JSON). Barras pedidas fora do plano ou do contorno somem sem aviso. 🟢 `paineis.py:134-140` (🟡 ver Q-01)
- RN-09: 2 direções → todas as candidatas. 🟢 `paineis.py:141-142`
- RN-10: automático (1 direção): para cada candidata, peso = soma dos comprimentos das candidatas com ângulo ≤ 10°; a de maior peso define a direção; ficam as paralelas (± 10°); as demais voltam em `ignoradas` (ex.: banzos perpendiculares às terças). 🟢 `paineis.py:143-162` (RN-CAR-02)
- RN-11: nenhuma receptora → `ValueError` "painel X: nenhuma barra receptora dentro do painel (confira a camada / as barras escolhidas)". 🟢 `paineis.py:243-245`

### Distribuição em 1 direção (padrão)
- RN-12: em 21 pontos de cada receptora, a faixa para cada lado da perpendicular no plano é: metade da distância à receptora vizinha, se ela vem antes da borda do contorno (ou sobre ela); senão, a distância até a borda (beiral, balanço da telha). Ponto fora do contorno → faixa 0. 🟢 `paineis.py:165-178,251-259`
- RN-13: área distribuída = Σ ∫ largura ds (regra dos trapézios). Diferença > 2 % da área do painel → aviso "painel X: área distribuída (A m²) difere da área do painel (B m²) — confira se as barras receptoras cobrem o painel". 🟢 `paineis.py:260-263` (RN-CAR-04)
- RN-14: cargas com `valor` 0/ausente ou sem `caso` são ignoradas. 🟢 `paineis.py:266-269`
- RN-15: vetor da carga: `direcao "Z"` (padrão) → (0, 0, −1), valor > 0 para baixo; `"normal"` → −n, valor > 0 = pressão contra a estrutura, < 0 = sucção; `"dentro"` → ±n apontando para `centro` (padrão: centro do painel), uso do vento. 🟢 `paineis.py:270-281`
- RN-16: `area "projetada"` multiplica o valor por |nz| (kN/m² de projeção → kN/m² de superfície); `"real"` (padrão) não. 🟢 `paineis.py:282-283` (RN-CAR-05)
- RN-17: q(s) = valor · fator · largura(s). Com `funcao` (vento: f(ponto 3D) → kN/m²), q(s) = fator · ∫ f na faixa, com 24 subdivisões. 🟢 `paineis.py:285-291,223-234`
- RN-18: cada receptora recebe **um** trapézio equivalente: F = ∫q dx, Mo = ∫q·x dx; qf = 6(Mo − F·L/3)/L²; qi = 2F/L − qf (mesma resultante e mesmo ponto de aplicação). Barras com |F| < 10⁻¹² ficam sem carga. 🟢 `paineis.py:292-299` (RN-CAR-03)
- RN-19: saída por carga e barra: `{caso, barra, qi[3], qf[3], painel}` em kN/m globais (escalar × vetor). Resumo por carga: `total_esperado` = valor · fator · área (com `funcao`: o distribuído) e `total_distribuido` = Σ F. 🟢 `paineis.py:298-303`

### Distribuição em 2 direções (`distribuicao` ∈ {2, "duas", "bidirecional", "2d"})
- RN-20: grade 80 × 80 no retângulo envolvente do contorno; cada ponto dentro do contorno vai para a receptora mais próxima (equivale às charneiras: triângulos e trapézios); peso de cada ponto = área exata / nº de pontos. 🟢 `paineis.py:191-220`
- RN-21: cada barra é dividida em 8 trechos; cada trecho recebe um trapézio com a mesma resultante e o mesmo centro, com `a` e `b` (m a partir de ni). 🟢 `paineis.py:337-357` (RN-CAR-03)
- RN-22: em 2 direções não há conferência de área nem aviso; `ignoradas` volta vazia; `info.distribuicao = 2`. 🟡 `paineis.py:325-368` (ver Q-03)

### Aplicação ao modelo
- RN-23: `paineis.aplicar` roda sempre na leitura do arquivo, depois das cargas móveis e antes do vento. Zera `m.info_paineis` e `m.avisos_paineis`; para cada painel grava as cargas com `m.carga_barra(caso, barra, qi, qf, 'global', a, b)`. 🟢 `paineis.py:371-383`, `arquivo.py:78-80`
- RN-24: erro em um painel interrompe a leitura do modelo inteiro. Na prévia (`api_paineis`) o erro é capturado por painel (`ok: false, erro`). 🟢 `paineis.py:379`, `servidor.py:499-504`
- RN-25: `avisos_paineis` entram nos avisos da análise e na resposta do assistente de vento. 🟢 `analise.py:210`, `servidor.py:260,535`

### Cargas móveis (`cargas_moveis`)
- RN-26: caminho: barras inexistentes → `ValueError` "carga movel: barra(s) [...] nao existem"; lista vazia → "carga movel: informe as barras do caminho". 🟢 `moveis.py:29-34`
- RN-27: orientação: a 1ª barra é invertida quando só o seu nó inicial toca a 2ª barra; as seguintes são invertidas quando entram pelo nó final. Barra que não toca o nó atual → `ValueError` "carga movel: a barra X nao continua o caminho (no N)". 🟢 `moveis.py:36-57`
- RN-28: posições da 1ª roda de −dmax até S (o trem entra e sai inteiro), com passo = `passo` ou máx(0,25 m; S/20). Mais de 80 posições → passo = (S + dmax)/79 e 80 posições. Sem rodas → `ValueError` "carga movel X: sem cargas (rodas)". 🟢 `moveis.py:60-70` (RN-CAR-06)
- RN-29: sentidos: trem simétrico (conjunto (F, d) igual ao espelhado (F, dmax − d)) percorre só a ida; assimétrico percorre também a volta. `dois_sentidos` true/false força. 🟢 `moveis.py:82-87`
- RN-30: caso `"<nome>@<s0:+.2f>"`, com `" inv"` na volta. Nome padrão `MOV<k>` (k a partir de 1). Roda em s = s0 + d (ida) ou S − (s0 + d) (volta); roda fora de [0; S] é ignorada; a barra é achada pela abscissa acumulada e a distância a ni é t (ou L − t em barra invertida). `m.carga_pontual(caso, barra, a, F, sistema)`, sistema padrão `global`. 🟢 `moveis.py:92-107`
- RN-31: só posições com ao menos 1 roda viram caso. Ação de cada caso = `acao` do JSON ou `{natureza: variavel, categoria: viga_rolamento}`, com `grupo` = `acao.grupo` ou o nome da carga móvel (posições exclusivas entre si). 🟢 `moveis.py:145-146,163` [Revisor: linhas atualizadas] (RN-CAR-07)
- RN-32: `m.info_moveis` = `[{nome, comprimento, passo, n_casos, sentidos, barras}]`, exposto pelo servidor. 🟢 `moveis.py:111-112`, `servidor.py:331`
- RN-33: as cargas móveis rodam antes dos painéis; `m.acoes` recebe `m.acoes_moveis` depois das ações do JSON (os casos gerados prevalecem). 🟢 `arquivo.py:69-71,81-83`
- RN-34: ponte rolante sem impacto vertical, força transversal nem longitudinal (NBR 8800 Anexo B). **Decidida (correção 5):** bloco `ponte` com variantes por posição; aviso para `viga_rolamento` sem `ponte`. 🔴 `moveis.py` (RN-CAR-08; ver `tasks.md` T-11)

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Validar e calcular a geometria do painel | Must | `test_nos_fora_do_plano`: "mesmo plano" |
| RF-02 | Receptoras automáticas paralelas predominantes | Must | `test_faixas_de_influencia_e_total`: terças 1, 2, 3; vigas perpendiculares fora |
| RF-03 | Faixa de influência até a vizinha ou a borda | Must | faixas 0,5; 1,5; 1,0 m → q = −2·w; total 24 kN |
| RF-04 | Receptoras por camada e por ids | Must | `test_receptoras_por_camada`: barra 2 com faixa 2,5 m; total 12 kN |
| RF-05 | Área projetada e direção normal | Must | `test_area_projetada_e_normal`: total projetado 12; normal −1 → −área; sucção com qz > 0 |
| RF-06 | Trapézio equivalente com mesma resultante e centro | Must | Σ F por barra = total distribuído |
| RF-07 | Distribuição em 2 direções | Must | `test_laje_duas_direcoes`: 6 × 4 m → 8 kN nas vigas longas, 4 kN nas curtas; M viga curta ≈ 2,67 kN·m |
| RF-08 | Aviso de cobertura > 2 % | Should | receptoras que não cobrem o painel → aviso |
| RF-09 | Cpe função do ponto (vento) | Must | `test_memoria_de_calculo_vento_paineis_total_confere` |
| RF-10 | Carga móvel com posições, sentidos e grupo | Must | `test_trem_tipo`: ≥ 15 casos `PR@...` com grupo PR; Mmax entre 58 e 61,25 kN·m; reações somam 40 kN em `PR@+2.00` |
| RF-11 | Caminho com barras invertidas | Must | barra 2 de 3 → 2 aceita no `test_trem_tipo` |
| RF-12 | Prévia dos painéis sem interromper por erro | Should | `api_paineis` devolve `ok: false` no painel inválido e segue |
| RF-13 | Ponte rolante (impacto, transversal, longitudinal) | Should | correção 5 (pendente) |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | 1 direção: 21 pontos × receptoras × arestas e vizinhas; com `funcao`, × 24 avaliações por ponto | `paineis.py:251-259,291` | 🟢 |
| Desempenho | 2 direções: até 6400 pontos × receptoras na busca da mais próxima | `paineis.py:211-216` | 🟢 |
| Escala | Trem assimétrico: até 160 casos por carga móvel, que multiplicam as combinações | `moveis.py:24,86-87` | 🟢 |
| Exatidão | Resultante de cada painel conservada (área exata na grade 2D; conferência de 2 % em 1D) | `paineis.py:219,260-263` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado um painel de 4 × 3 m sobre três terças em y = 0, 1 e 3 m e duas vigas em x = 0 e 4 m
E a carga {"caso": "G", "valor": 2.0}
Quando o arquivo é lido
Então as receptoras são as três terças
E as cargas são qz = −1,0, −3,0 e −2,0 kN/m, uniformes
E o total distribuído é 24 kN

Dado o mesmo painel com um nó 0,5 m acima do plano
Quando o arquivo é lido
Então ValueError contendo "mesmo plano"

Dado um painel com receptoras {"camada": "x"} e nenhuma barra dessa camada
Quando o arquivo é lido
Então ValueError "painel 1: nenhuma barra receptora dentro do painel (confira a camada / as barras escolhidas)"

Dado uma laje 6 × 4 m com distribuicao = 2 e 1 kN/m²
Quando o arquivo é lido
Então as vigas de 6 m recebem 8 kN e as de 4 m recebem 4 kN, total 24 kN

Dado uma viga de 8 m em duas barras e um trem de 2 rodas de 20 kN a 2 m, passo 0,5 m
Quando o arquivo é lido
Então existem pelo menos 15 casos "PR@..." com grupo "PR"
E o maior momento entre as posições fica entre 58 e 61,25 kN·m

Dado um caminho de barras em que a 3ª barra não toca a 2ª
Quando o arquivo é lido
Então ValueError "carga movel: a barra X nao continua o caminho (no N)"
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Geometria, receptoras, 1 direção (RF-01 a RF-06) | Must | Cargas de telha e sobrecarga em coberturas 3D |
| Cpe função do ponto (RF-09) | Must | Vento do modo painéis depende dela |
| 2 direções (RF-07) | Must | Lajes e pisos |
| Cargas móveis (RF-10, RF-11) | Must | Vigas de rolamento e talhas |
| Aviso de cobertura, prévia (RF-08, RF-12) | Should | Conferência; há alternativa visual |
| Ponte rolante completa (RF-13) | Should | Decidida, ainda não implementada; contorno manual existe |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/paineis.py` | `TOL_PLANO`, `ANG_PARALELO`, `NSUB_FAIXA`, `NGRADE_2D`, `TRECHOS_2D`, `_plano`, `_casco`, `_dentro`, `_cruza`, `geometria`, `receptoras` | 🟢 |
| `calcmetal/paineis.py` | `_largura2`, `_largura`, `_integra_faixa`, `distribuir`, `_vetor_e_fator`, `duas_direcoes`, `_seg_dist`, `_grade_2d`, `_distribuir_2d`, `aplicar` | 🟢 |
| `calcmetal/moveis.py` | `MAX_POSICOES`, `caminho`, `posicoes`, `aplicar` | 🟢 |
| `calcmetal/arquivo.py` | ordem: cargas móveis → painéis → `acoes` | 🟢 (integração) |
| `servidor.py` | `api_paineis`, `info_moveis` no resultado | 🟢 (integração; spec principal em `servidor-http`) |
| `calcmetal/vento.py` | uso de `geometria` e `distribuir` com `funcao` | 🟢 (integração; spec principal em `vento`) |
