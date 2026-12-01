# Vento (NBR 6123:2023)

> Unit `vento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/vento.py` (1021 l.); integração em `calcmetal/arquivo.py:85-92`, `servidor.py:174-263`, `calcmetal/analise.py:719-760`, `web/vento.js:6-30`; ver `code-analysis.md` (módulo `vento`), `domain.md` (RN-VEN-01 a 09, seção 6 item 4), `flowcharts/vento.md`, ADR-007, ADR-008, ADR-009.

## Visão Geral

Gera os casos de carga de vento da NBR 6123:2023 para edificações de planta retangular com telhado de uma ou duas águas. Há dois modos: **pórtico** (pórtico plano no plano XZ, cargas por barra) e **painéis** (modelo 3D, pressão nos painéis de carga, distribuída às barras receptoras). O modo painéis gera também os casos locais **VLOC** (cpe médio junto às arestas), que valem só para vedações e seus apoios. A unit produz ainda a memória de cálculo passo a passo, em texto e em dados. 🟢

## Responsabilidades

- Calcular Vk e q a partir de V0, S1, S2 e S3 (`pressao_dinamica`, `s2`, `s1_talude`). 🟢 `vento.py:73-170`
- Guardar as Tabelas 1, 2, 4, 6, 7 e 8 e as envoltórias de cpe médio. 🟢 `vento.py:30-66,295-314`
- Interpolar os Cpe de paredes e telhado (`cpe_paredes`, `cpe_telhado`, `cpe_uma_agua`, `cpe_medio_telhado`). 🟢 `vento.py:173-205,317-341`
- Gerar os casos do modo pórtico (`aplicar_portico`). 🟢 `vento.py:209-289`
- Gerar os casos do modo painéis e os VLOC (`aplicar_paineis`). 🟢 `vento.py:367-561`
- Detectar paredes e telhado de um pórtico plano para o assistente (`identificar_barras`). 🟢 `vento.py:94-149`
- Produzir a memória de cálculo em texto (`memoria`, alias `relatorio`) e em dados (`memoria_dados`). 🟢 `vento.py:564-1021`

## Regras de Negócio

### Pressão dinâmica (itens 4 e 5)
- RN-01: Vk = V0 · S1 · S2 · S3; q = 0,613 · Vk² / 1000 (kN/m²). 🟢 `vento.py:165-170`
- RN-02: S2 = b · Fr · (z/10)^p, com z limitado a [0; zg]. Na categoria V, z < 10 m vale 10 m (S2 constante até 10 m, item 5.3.3). 🟢 `vento.py:156-162` (RN-VEN-02)
- RN-03: S3 pela Tabela 4 da edição 2023: grupo 1 → 1,11; 2 → 1,06; 3 → 1,00 (padrão); 4 → 0,95; 5 → 0,83. 🟢 `vento.py:42-43` (RN-VEN-01)
- RN-04: classe automática (`classe = "auto"`, padrão) pela maior dimensão max(a, b, z): A ≤ 20 m, B ≤ 50 m, C > 50 m. Categoria padrão IV. 🟢 `vento.py:152-153,231-233,398-400` (RN-VEN-03)
- RN-05: S1 informado (padrão 1,0) ou pelo assistente: plano → 1,0; vale → 0,9; talude → `s1_talude(z, d, θ)`: θ ≤ 3° ou d ≤ 0 → 1,0; 6° ≤ θ ≤ 17° → 1 + (2,5 − z/d)·tg(θ − 3°); θ ≥ 45° → 1 + (2,5 − z/d)·0,31; interpolação linear entre 3–6° e 17–45°; (2,5 − z/d) nunca negativo; resultado nunca < 1,0. 🟢 `vento.py:73-91`, `servidor.py:205-212,236-244`
- RN-06: V0 é informado pelo usuário. O assistente sugere o **maior** V0 da faixa do estado (`AV_UF`). O mapa da NBR 6123:2023 é o mesmo de 1988 (prefácio da norma). 🟢 `web/vento.js:6-30` (RN-VEN-09; correção 18 decidida e pendente: ver `tasks.md` T-13)

### Coeficientes de forma (item 6)
- RN-07: dimensões da norma: a = maior dimensão em planta, b = menor, h = altura do beiral. Se a < b, os dois são trocados. 🟢 `vento.py:218-220,389-392`
- RN-08: h/b define a linha das Tabelas 6 e 7: ≤ 1/2; ≤ 3/2; ≤ 6. h/b > 6 → `ErroVento` "h/b = X > 6: fora das Tabelas 6/7". 🟢 `vento.py:173-177` (RN-VEN-05)
- RN-09: Tabela 6 (paredes): a/b ≤ 3/2 usa a linha 3/2; a/b ≥ 2 usa a linha 2; entre os dois, interpolação linear. Colunas: A1B1, A2B2, C, D (α = 0); A, B, C1D1, C2D2 (α = 90); médio. 🟢 `vento.py:180-192`
- RN-10: Tabela 7 (duas águas): interpolação linear em θ, com θ limitado à faixa da tabela (0–60°). Colunas: EF, GH (α = 90); EG, FH (α = 0). 🟢 `vento.py:195-205`
- RN-11: Tabela 8 (uma água): interpolação linear em θ, limitada a 5–30°. Colunas 90H, 90L, 45H, 45L, 0a, 0b, −45H, −45L, −90H, −90L. 🟢 `vento.py:299-327` (🟡 a validade h/b < 2 da tabela não é conferida; ver Q-02)
- RN-12: `cpe_paredes` e `cpe_telhado` no JSON substituem valores da tabela, chave a chave. A memória marca o valor substituído com `*`. 🟢 `vento.py:237,248,403-404,419,688-692`
- RN-13: `zona = "extremidade"` (qualquer texto que começa com `ext`) usa A1B1, C1D1 e EG; senão (padrão `intermediaria`) usa A2B2, C2D2 e FH. 🟢 `vento.py:249-251,405,453,467`
- RN-14: Cpi padrão [0; −0,3]. Cada valor gera um caso por situação. Ce = Cpe − Cpi; p = Ce · q; p > 0 é pressão para dentro. 🟢 `vento.py:261,265,474,547` (RN-VEN-04)

### Modo pórtico (JSON `vento` sem `modo`)
- RN-15: exige `V0`, `a`, `b`, `h`, `largura_influencia` e ao menos uma barra em `barras` (`parede_esq`, `parede_dir`, `telhado_esq`, `telhado_dir`). Sem barras → `ErroVento` "Nenhuma barra de parede ou telhado indicada para o vento."; barra inexistente → `ErroVento` com a lista. 🟢 `vento.py:218-228`
- RN-16: z para S2 = `z` informado, ou a maior cota absoluta das barras com vento. 🟢 `vento.py:230` (🟡 a cota da base não é descontada; ver Q-01)
- RN-17: θ = média das inclinações das barras de telhado; sem telhado, θ = 0. 🟢 `vento.py:239-247`
- RN-18: três situações: **V90E** (vento da esquerda: paredes A / B, águas EF / GH), **V90D** (espelho: B / A, GH / EF), **V0** (longitudinal: paredes A1B1 ou A2B2, águas EG ou FH, conforme a zona). 🟢 `vento.py:253-257`
- RN-19: carga em cada barra = Ce · q · L_influência, distribuída uniforme no sistema global, na normal **para dentro**: paredes em ±X conforme o lado do centro do vão; telhado com a normal no plano XZ apontando para baixo. 🟢 `vento.py:264-270,279-289`
- RN-20: casos `"<sit> cpi<±0.0>"` (ex.: `"V90E cpi-0.3"`), todos `{"natureza": "variavel", "categoria": "vento", "grupo": "vento"}`. 🟢 `vento.py:263,271`
- RN-21: o modo pórtico não gera VLOC. 🟡 `vento.py:209-276` (RN-VEN-07)

### Modo painéis (JSON `vento.modo = "paineis"`)
- RN-22: papel de cada painel: `papeis[id]` (`parede`, `telhado` ou `nenhum`) ou automático: |nz| < 0,5 → parede, senão telhado. Nenhum painel com papel → `ErroVento` "Nenhum painel marcado como parede ou telhado para receber vento.". 🟢 `vento.py:362-380`
- RN-23: z0 = menor cota dos nós do modelo. Automáticos: a e b = maior e menor extensão em X e Y dos contornos; h = menor cota do telhado − z0 (sem telhado: maior cota − z0); z = maior cota dos painéis − z0. Valores informados prevalecem. b ≤ 0 ou h ≤ 0 → `ErroVento` "Dimensoes da edificacao invalidas...". 🟢 `vento.py:381-396`
- RN-24: quatro direções V+X, V−X, V+Y, V−Y (sentido do escoamento). α = 0 quando o vento é paralelo ao eixo da maior dimensão. 🟢 `vento.py:397,426-427,438`
- RN-25: paredes, com a normal horizontal virada para fora: n·w < −0,7 → barlavento (C se α = 0, senão A); n·w > 0,7 → sotavento (D ou B); demais → lateral (A1B1/A2B2 se α = 0, senão C1D1/C2D2, conforme a zona). 🟢 `vento.py:441-453`
- RN-26: uma água quando todas as descidas horizontais das águas apontam no mesmo sentido (produto escalar > 0,95). θ = média das inclinações das águas. 🟢 `vento.py:408-417`
- RN-27: uma água, Tabela 8: descida·w > 0,5 → α = 90 (H na metade alta, L na baixa, divididas pela cota média do telhado); < −0,5 → α = −90; senão α = 0 (0a até b/2 do oitão de barlavento, 0b no resto). `cpe_uma_agua` informado força um Cpe uniforme em todas as direções. 🟢 `vento.py:420-434,456-465`
- RN-28: duas águas: água sem descida ou com |descida·w| < 0,5 → paralela à cumeeira (EG ou FH, conforme a zona); descida·w < 0 → EF (barlavento); > 0 → GH (sotavento). 🟢 `vento.py:466-471`
- RN-29: a pressão de cada painel vai às barras pela distribuição dos painéis de carga (unit `cargas`), sentido `dentro`, com Cpe constante ou função do ponto. 🟢 `vento.py:537-561`
- RN-30: casos `"V+X cpi+0.0"` etc., classificados como em RN-20. 🟢 `vento.py:475-477`

### Casos locais VLOC (só modo painéis, `cpe_medio` padrão true)
- RN-31: q com **classe A** (vedações), mesmos V0, S1, categoria, z e S3. 🟢 `vento.py:482-483` (RN-VEN-03)
- RN-32: paredes: cpe médio da Tabela 6 numa faixa d = mín(0,2b; h) junto às arestas verticais do painel. Telhado: cpe médio (Tabela 7 interpolada, ou −2,0 em uma água) numa faixa y = mín(h; 0,15b) ao longo de todo o contorno de cada água. Na faixa vale o menor entre o cpe médio e a envoltória. 🟢 `vento.py:484-501,526-534` (🟡 larguras a conferir: RN-VEN-08, Q-03)
- RN-33: fora das faixas: envoltória (menor Ce, ponto a ponto) das 4 direções. Quando a Tabela 7 não dá cpe médio para a inclinação (`None`), o telhado usa só a envoltória. 🟢 `vento.py:489,496-497,521-523`
- RN-34: em `cpe_medio_telhado`, entre um valor tabelado e um `None`, vale o vizinho mais próximo; senão interpolação linear. 🟢 `vento.py:330-341`
- RN-35: casos `"VLOC cpi<±0.0>"` com `local: true`. As barras receptoras dos painéis vão para `info.barras_locais`. A análise usa as combinações com caso local só nessas barras e sem reações nem deslocamentos. 🟢 `vento.py:503-506`, `analise.py:719-760` (ADR-008)
- RN-36: VLOC usa S3 cheio. A Nota da Tabela 4 permitiria 0,92·S3 só nas vedações; usar S3 cheio é a favor da segurança. 🟡 `vento.py:482-483` (domain.md seção 6 item 4)

### Grupo e combinação
- RN-37: todos os casos de vento (pórtico, painéis e VLOC) ficam no grupo `vento` e nunca entram juntos numa combinação. 🟢 `vento.py:271,477,505` (ADR-006)

### Assistente (servidor)
- RN-38: modo pórtico: barras, b e h vêm de `identificar_barras` quando não informados. Modelo **sem pilares** e sem h e z informados → resposta `pendente` (não calcula): as cotas da treliça não são as da edificação e subestimariam S2 e q. h ≤ 0 → `pendente`. 🟢 `servidor.py:183-204` (RN-VEN-06)
- RN-39: `identificar_barras`: paredes = barras quase verticais (|dx| ≤ 2 % de dz) nas extremidades em x, que nascem na base e sobem ≥ máx(2 m; ½ da altura do modelo); telhado = barras não verticais sem outra barra acima no mesmo x; lados pelo centro do vão; h = topo das paredes, ou menor cota do telhado. Avisos: modelo fora do plano XZ, sem telhado, sem pilares. 🟢 `vento.py:94-149`
- RN-40: modo painéis sem painéis → `pendente` pedindo a criação dos painéis. 🟢 `servidor.py:226-233`

### Memória de cálculo
- RN-41: `memoria(info)` devolve linhas de texto com decimal em vírgula: dados de entrada, S1, S2, classe, S3, Vk, q, Tabelas 6/7/8 com a interpolação, Cpe por situação, Cpi, cargas por região (pórtico) ou por painel (painéis), VLOC e conferência dos totais. Os números finais são os mesmos usados no cálculo. 🟢 `vento.py:564-899`
- RN-42: `info` sem `entrada` (modelo antigo) → memória resumida de 2 linhas com q. 🟢 `vento.py:763-764`
- RN-43: `memoria_dados(info)` devolve os mesmos passos em dict serializável em JSON, com a curva S2(z) de 40 pontos entre 0,5 m e máx(2z; 15 m). `info` vazio → `{}`. 🟢 `vento.py:937-1021`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Calcular S2, S3, Vk e q | Must | `s2(10,'II','A') = 1,0`; `pressao_dinamica(35,10,'II','A',1,3)` → Vk 35, q = 0,613·35²/1000 |
| RF-02 | S2 constante até 10 m na categoria V | Must | `s2(6,'V','B') == s2(10,'V','B') == 0,73·0,98` |
| RF-03 | Interpolar Cpe de paredes (a/b) e telhado (θ) | Must | `cpe_paredes(4,17.5,10)` = média de a/b 1,5 e 2; `cpe_telhado(4,10,7.5).EF = −1,05` |
| RF-04 | Recusar h/b > 6 | Must | `ErroVento` |
| RF-05 | Gerar V90E, V90D e V0 × Cpi no pórtico | Must | `test_vento_direcoes_e_equilibrio`: parede esq. V90E = 0,7·q·L; ΣFx das reações = −resultante |
| RF-06 | Gerar 4 direções × Cpi nos painéis | Must | `test_vento_pelos_paineis`: oitão x = 0 barlavento com Cpe C |
| RF-07 | Telhado de uma água pela Tabela 8 | Must | `cpe_uma_agua(10)`: 90H −1,0; 90L −0,5; −90H −0,4; −90L −1,0 |
| RF-08 | Casos VLOC com classe A e cpe médio nas faixas | Must | `test_vento_cpe_medio_local`: Cpe médio do painel de telhado VLOC < pior Ce das 4 direções; `cpe_medio: false` não gera VLOC |
| RF-09 | VLOC só nas barras receptoras | Must | combinação com VLOC fora das reações e das barras não receptoras |
| RF-10 | Todos os ventos no grupo `vento` | Must | nenhuma combinação com dois casos de vento |
| RF-11 | Substituir Cpe da tabela pelo JSON | Should | `cpe_paredes: {"A": 0.8}` → A = 0,8 e `*` na memória |
| RF-12 | S1 de talude | Should | θ = 10°, z/d = 0,5 → S1 = 1 + 2·tg 7° |
| RF-13 | Detectar paredes e telhado do pórtico | Should | pórtico com pilares nas extremidades → `parede_esq`/`parede_dir` preenchidos |
| RF-14 | Exigir alturas reais em modelo sem pilares | Must | assistente devolve `pendente` sem h e z |
| RF-15 | Memória de cálculo em texto e dados | Must | `test_memoria_de_calculo_vento_portico`, `..._paineis_total_confere`, `test_memoria_dados_ilustrada_serializavel` |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Conferência | Toda grandeza da memória mostra fórmula, números substituídos e item/tabela da norma | `vento.py:564-899` | 🟢 |
| Localização | Números da memória com vírgula decimal | `vento.py:587-592,902-904` | 🟢 |
| Desempenho | VLOC com Cpe função do ponto: `_dist_contorno` percorre o contorno a cada ponto avaliado pela distribuição | `vento.py:344-352,533-534` | 🟢 |
| Segurança de cálculo | Na dúvida, o valor a favor da segurança: maior V0 do estado, S3 cheio no VLOC, `pendente` sem alturas reais | `web/vento.js:6-8`, `vento.py:482`, `servidor.py:196-201` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado V0 = 35 m/s, z = 10 m, categoria II, classe A, S1 = 1,0 e grupo 3
Quando pressao_dinamica é chamada
Então S2 = 1,0, S3 = 1,00, Vk = 35,0 m/s e q = 0,751 kN/m²

Dado uma edificação com h = 70 m e b = 10 m
Quando cpe_paredes é chamada
Então ErroVento "h/b = 7.00 > 6: fora das Tabelas 6/7"

Dado o pórtico de teste (a 30, b 10, h 5, L 5 m) com Cpi = 0
Quando o arquivo é lido
Então a parede esquerda em V90E recebe qx = 0,7·q·5 e a direita qx = 0,5·q·5 (os dois em +X)
E as duas águas em V90E recebem qz > 0 (sucção levanta)
E V90D espelha V90E

Dado um modelo de pórtico sem barras indicadas em vento.barras
Quando o arquivo é lido
Então ErroVento "Nenhuma barra de parede ou telhado indicada para o vento."

Dado a caixa de teste 20 × 10 × 5 m com painéis e vento.modo = "paineis", Cpi = [0]
Quando o arquivo é lido
Então a = 20, b = 10, h = 5, existem V+X, V−X, V+Y, V−Y e VLOC cpi+0.0
E VLOC cpi+0.0 tem local: true e barras_locais não vazio

Dado o mesmo modelo com cpe_medio = false
Quando o arquivo é lido
Então não existe caso VLOC

Dado um modelo sem painel de parede nem de telhado
Quando aplicar_paineis é chamada
Então ErroVento "Nenhum painel marcado como parede ou telhado para receber vento."

Dado um modelo de treliça sem pilares no assistente de vento, sem h e z informados
Quando o assistente é chamado
Então a resposta traz "pendente" pedindo a altura do beiral e do topo, e nenhum caso é gerado
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Pressão dinâmica e tabelas (RF-01 a RF-04) | Must | Base de todos os casos de vento |
| Modo pórtico (RF-05) | Must | Caso mais comum (galpões) |
| Modo painéis e uma água (RF-06, RF-07) | Must | Coberturas 3D com terças |
| VLOC (RF-08, RF-09) | Must | Sucção de borda nas terças e travessas |
| Grupo único (RF-10) | Must | Sem ele, ventos de direções diferentes se somariam |
| Proteção sem pilares (RF-14) | Must | Evita q subestimado |
| Memória (RF-15) | Must | Conferência e relatório |
| Cpe pelo JSON, S1 de talude, detecção (RF-11 a RF-13) | Should | Têm alternativa manual |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/vento.py` | `TAB1`, `FR`, `S3_GRUPOS`, `TAB4`, `TAB5`, `TAB8`, `CPE_MEDIO_*`, `ErroVento`, `s1_talude`, `s2`, `pressao_dinamica`, `classe_por_dimensao`, `cpe_paredes`, `cpe_telhado`, `cpe_uma_agua`, `cpe_medio_telhado` | 🟢 |
| `calcmetal/vento.py` | `aplicar_portico`, `_normal_interna`, `identificar_barras` | 🟢 |
| `calcmetal/vento.py` | `aplicar_paineis`, `papel_auto`, `_geo_painel`, `_envoltoria`, `_f_parede`, `_f_telhado`, `_dist_contorno`, `_aplicar_coefs` | 🟢 |
| `calcmetal/vento.py` | `memoria`/`relatorio`, `_memoria_portico`, `_memoria_paineis`, `memoria_dados` e auxiliares `_mem_*` | 🟢 |
| `calcmetal/arquivo.py` | seleção do modo e `m.info_vento` | 🟢 (integração) |
| `servidor.py` | `api_vento_assistente`, `_vento_paineis` | 🟢 (integração; spec principal em `servidor-http`) |
| `calcmetal/analise.py` | `barras_locais`, `combos_locais`, `envoltoria` | 🟢 (integração; spec principal em `analise`) |
| `web/vento.js`, `web/memoria_vento.js` | assistente, `AV_UF`, memória ilustrada | 🟢 (integração; spec principal em `interface-web`) |
