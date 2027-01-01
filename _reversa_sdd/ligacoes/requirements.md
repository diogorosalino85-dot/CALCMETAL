# Calculadora de Ligações e Detalhamento Automático de Soldas

> Unit `ligacoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/ligacoes.py` (185 l.), `calcmetal/detalhamento.py` (647 l.); integração em `servidor.py:580-625`, `mcp_calcmetal.py:564-566,749-754`, `calcmetal/lista_material.py`; testes em `tests/test_detalhamento.py`. Ver também `code-analysis.md` (módulo `ligacoes`), `domain.md` (RN-LIG-01 a 09), `flowcharts/ligacoes.md`, ADR-016 e ADR-004.

## Visão Geral

A unit oferece dois serviços:
- **Calculadora de ligações** (`ligacoes.calcular`): verificação isolada de parafusos, solda de filete e placa de base. Usa a NBR 8800:2024 ou a NBR 14762:2010. A entrada é em kN, mm e MPa. 🟢
- **Detalhamento automático** (`detalhamento.ligacoes_soldadas`): para cada nó de uma treliça soldada, encontra o banzo contínuo e dimensiona os cordões de filete de cada barra que chega. Também estima a folga e a excentricidade entre barras vizinhas e soma o momento resultante à taxa do banzo. Padroniza os tipos de solda (S1, S2...) e, só nos nós que o usuário marca, estima uma chapa de ligação (gusset). Usa a envoltória ELU do último cálculo ou os esforços por combinação. 🟢

Treliças são soldadas, sem chapa por padrão, e o detalhamento não vai para CNC (RN-LIG-01, ADR-016). 🟢

## Responsabilidades

- Verificar parafusos por plano de corte: corte, tração, contato/rasgamento e interação. 🟢 `ligacoes.py:47-109`
- Verificar a solda de filete: metal da solda e metal-base; avisos de perna mínima e comprimento. 🟢 `ligacoes.py:112-147`
- Verificar a placa de base, só no caso C1 (compressão centrada): pressão no concreto, tp,min informativo e atrito. 🟢 `ligacoes.py:150-175`
- Despachar por `tipo` e calcular `razao_max` (`calcular`). 🟢 `ligacoes.py:178-185`
- Descrever a topologia dos nós: banzo contínuo, barras soldadas e direções (`topologia`). 🟢 `detalhamento.py:153-198`
- Fornecer recuos, ângulos de corte e papel das barras para a lista de material (`recuos`, `angulos_corte`, `papel_barras`). 🟢 `detalhamento.py:73-91,201-239`
- Dimensionar os cordões, verificar o detalhe e padronizar os tipos (`ligacoes_soldadas`). 🟢 `detalhamento.py:333-595`
- Estimar a chapa de ligação opcional pela seção de Whitmore (`chapa_gusset`). 🟢 `detalhamento.py:281-330`
- Gerar o relatório em texto (`texto`). 🟢 `detalhamento.py:598-647`

## Regras de Negócio

### Calculadora: geral
- RN-01: cada verificação tem a forma `{nome, Sd, Rd, razao, formula}`, com razao = Sd/Rd e razao = ∞ se Rd ≤ 0. A interação tração + corte tem `Sd = Rd = None` e só `razao`. 🟢 `ligacoes.py:43-44,83,105`
- RN-02: `calcular(tipo, p)` aceita `parafusos`, `solda` e `placa_base`. Qualquer outro tipo gera `ValueError` "tipo de ligacao: parafusos | solda | placa_base". O resultado ganha `tipo` e `razao_max` = maior razão (0 se não há verificações). 🟢 `ligacoes.py:178-185`
- RN-03: `norma` = `'14762'` usa a NBR 14762; qualquer outro valor usa a NBR 8800. 🟢 `ligacoes.py:52,67,115,123`
- RN-04: γa1 = 1,10; γa2 = 1,35; γw2 = 1,35; γc = 1,4; γn = 1,4. 🟢 `ligacoes.py:39-40`

### Parafusos
- RN-05: valores padrão: `n` 1 e `planos` 1 (mínimo 1 nos dois), parafuso `ASTM A325 (d <= 24)`, `fu` 400 MPa, e = 1,5d, s = 3d, `rosca_no_plano` true. Um `fub` informado substitui o da tabela. Um nome de parafuso fora da tabela usa `fub` informado ou 415 MPa, sem alta resistência e com qualificação estrutural. 🟢 `ligacoes.py:52-62` (🟡 nome desconhecido aceito em silêncio, ver Q-05)
- RN-06: tabela `PARAFUSOS` (fub MPa, alta resistência, qualificação): A307 415 · ISO 4.6 400 · A325 (d ≤ 24) 825 · A325 (d > 24) 725 · ISO 8.8 800 · A490 1035 · ISO 10.9 1000 · sem qualificação 300 (sem qualificação). 🟢 `ligacoes.py:28-37`
- RN-07: esforços por parafuso: Fv,Sd = |Fv|/(n·planos) por plano; Ft,Sd = |Ft|/n. Contato, esmagamento e rasgamento usam |Fv|/n. 🟢 `ligacoes.py:61,66,79-80,101`
- RN-08: NBR 8800: Ft,Rd = 0,75·Ab·fub/1,35. Fv,Rd = 0,56·Ab·fub/1,35 se o parafuso é de alta resistência e a rosca está fora do plano; senão 0,45·Ab·fub/1,35. A verificação de tração só aparece com Ft ≠ 0. 🟢 `ligacoes.py:90-95` (🔴 edição fixa, correção 2; ver T-09)
- RN-09: NBR 8800, contato: furo = d + 1,5 + 2 mm; lf = mín(e − furo/2; s − furo), e só a borda se s = 0. Fc,Rd = mín(1,2·lf·t·fu; 2,4·d·t·fu)/1,35. 🟢 `ligacoes.py:96-102`
- RN-10: NBR 8800, interação (com Ft e Fv ≠ 0): (Ft,Sd/Ft,Rd)² + (Fv,Sd/Fv,Rd)². Aviso se s < 3d (com s ≠ 0). 🟢 `ligacoes.py:103-108`
- RN-11: NBR 8800 sem redução para ligação longa (> 950 mm). 🔴 `ligacoes.py:89-92` (correção 1 decidida; ver T-08)
- RN-12: NBR 14762: Ft,Rd = 0,75·Ab·fub/1,35; Fv,Rd = 0,4 (rosca no plano) ou 0,5 · Ab·fub/1,35. 🟢 `ligacoes.py:68-73`
- RN-13: NBR 14762, esmagamento: α = mín(3; 0,183·mín(t; 4,75) + 1,53); F = α·d·t·fu/1,55. Rasgamento: t·mín(e; s − d/2)·fu/1,45, e só e se s = 0. 🟢 `ligacoes.py:76-80`
- RN-14: NBR 14762, interação (com Ft e Fv ≠ 0): quadrática se o parafuso tem qualificação estrutural; linear (Ft/FtRd + Fv/FvRd) se não tem. 🟢 `ligacoes.py:81-84`
- RN-15: NBR 14762, avisos: t > 4,75 mm ("use a NBR 8800"), e < 1,5d, s < 3d (com s ≠ 0). 🟢 `ligacoes.py:74-75,85-88`
- RN-16: saída extra: `Ab_mm2` = π·d²/4 e `fub`. 🟢 `ligacoes.py:109`

### Solda de filete
- RN-17: tef = 0,7·w. Eletrodo E60XX 415 ou E70XX 485 MPa (padrão E70XX); um `fw` informado substitui. Padrões: `fu` 400, `fy` 250 MPa. 🟢 `ligacoes.py:116-122`
- RN-18: NBR 8800: solda Fw,Rd = 0,6·(tef·L)·fw/1,35; metal-base: escoamento 0,6·fy·t·L/1,10 e ruptura 0,6·fu·t·L/1,35. Filete paralelo com L > 100w por cordão: L·β, β = 1,2 − 0,002·L/w, entre 0,6 e 1; com L > 300w, comprimento efetivo de 180w (NBR 8800:2024 6.2.2.2-d). Avisos: perna abaixo da Tabela 11 (3/5/6/8 mm para t ≤ 6,3 / ≤ 12,5 / ≤ 19 / > 19 mm), filete longo e L por cordão < máx(4w; 40 mm). `cordoes` (padrão 1) divide L. 🟢 `ligacoes.py:136-146`
- RN-19: NBR 14762: metal-base com força normal = t·L·fu/1,55; com força paralela = (1 − 0,01·L/t)·t·L·fu/1,65 se L/t < 25, senão 0,75·t·L·fu/2,00. Metal da solda, só com t > 2,5 mm: 0,75·tef·L·fw/1,65. Direção padrão: `paralela`. 🟢 `ligacoes.py:123-135`
- RN-20: saída extra: `tef_mm`. 🟢 `ligacoes.py:147`

### Placa de base
- RN-21: só compressão centrada (C1). O resultado sempre traz o aviso para conferir os casos C2, C3 e T1 a T3 da NBR 8800:2024 6.7 (RN-LIG-09). 🟢 `ligacoes.py:169-170`
- RN-22: A2/A1 limitado a [1; 4]. σc,Rd = mín(0,85·fck/(1,4·1,4)·√(A2/A1); 1,7·fck/1,96). σSd = N/(B·Lp). Padrões: `fy` 250, `fck` 25 MPa, `mu` 0,4. 🟢 `ligacoes.py:156-161` (🟡 fórmula marcada "confira" no próprio código, ver Q-04)
- RN-23: m = (Lp − 0,95d)/2; n = (B − 0,8bf)/2; n' = √(d·bf)/4; l_max = máx(m; n; n'). tp,min = l_max·√(2·σSd·1,10/fy). tp,min é informativo e não entra em `razao_max`. 🟢 `ligacoes.py:162-171`
- RN-24: com V ≠ 0: atrito Vrd = μ·N/1,4 ≤ τc,Rd·B·Lp, τc,Rd = 0,2·fck/1,4 ≤ 4 MPa, sem chumbadores ao corte. 🟢 `ligacoes.py:172-174` (🟡 ver Q-04)

### Detalhamento: topologia e papel das barras
- RN-25: para cada nó, as barras que chegam e a direção de cada uma saindo do nó. 🟢 `detalhamento.py:157-170`
- RN-26: banzo contínuo = par de barras colineares (desvio ≤ `TOL_COLINEAR` = 3°). Entre vários pares, vence a maior chave (oblíquas 10–80° no nó; oblíquas nos nós da outra ponta das duas barras; menor área do par). Assim uma terça que atravessa o nó não corta o banzo. 🟢 `detalhamento.py:171-191`
- RN-27: sem par: banzo = barra de maior área; as outras são soldadas nela (nó com 1 barra: nenhuma soldada). 🟢 `detalhamento.py:194-196`
- RN-28: `recuos`: em cada ponta soldada, r = (h0/2)/sen θ em mm, com h0 = extensão do banzo na direção da barra perpendicular a ele. Pontas não soldadas: 0. 🟢 `detalhamento.py:73-91`
- RN-29: `angulos_corte`: 90° nas pontas não soldadas; θ (ângulo agudo barra × banzo) nas pontas soldadas. 🟢 `detalhamento.py:201-210`
- RN-30: `papel_barras`: `P` pilar = vertical (±5°) que toca um apoio, propagado pelos pares colineares verticais; `B` = barra de algum banzo contínuo; `M` = outra vertical; `D` = o resto. 🟢 `detalhamento.py:213-239`
- RN-31: extensão da seção (`_ext_secao`) = (Δy + t; Δz + t; t) em mm, pela linha média da `Secao.geometria`. Sem geometria ou sem t → None. 🟢 `detalhamento.py:94-104`

### Detalhamento: classificação do nó
- RN-32: nós com menos de 2 barras são ignorados. 🟢 `detalhamento.py:372-373`
- RN-33: tipo do nó: par com perfis iguais → `banzo continuo`; par com perfis diferentes → `emenda` (aviso para verificar a emenda à parte); sem par → `sem banzo` (aviso; sugere marcar gusset). Nó com gusset válido → `gusset`. Nó com apoio → `apoio` (se era `banzo continuo`) ou `<tipo> + apoio`, com aviso para verificar a placa de base. 🟢 `detalhamento.py:378-406`
- RN-34: gusset **nunca** é automático: só nos ids de `gussets` (RN-LIG-02). Plano do nó = plano com mais barras (±5°); se todas são colineares, o gusset é ignorado com aviso. Barras fora do plano: aviso, ligação não calculada. 🟢 `detalhamento.py:387-397`
- RN-35: com `barras` (seleção), só as barras escolhidas são soldadas; o banzo continua sendo o do modelo inteiro. Nó sem barra selecionada é omitido. 🟢 `detalhamento.py:398-401` (`test_selecao_mantem_o_banzo_do_modelo`)
- RN-36: nó sem barras soldadas só aparece na saída se for `emenda`. 🟢 `detalhamento.py:407-410` (🟡 `emenda + apoio` some, ver Q-02)

### Detalhamento: esforço e cordão
- RN-37: sem esforços na envoltória ou sem geometria (da barra ou do banzo/gusset) → status `sem dados`, com aviso. 🟢 `detalhamento.py:443-448`
- RN-38: t = menor espessura (barra; banzo ou gusset). fy e fu = os menores. Norma 14762 se uma das duas seções é formada a frio (RN-LIG-04); o gusset conta como NBR 8800. 🟢 `detalhamento.py:449-451,413-414`
- RN-39: perna: `w` informado, ou automática = t arredondado para cima a 0,5 mm (mínimo da Tabela 11 na 8800:2024). 🟢 `detalhamento.py:136-140,452`
- RN-40: esforço sem análise: envoltória ELU da barra, F = √(N² + Vy² + Vz²) com os máximos absolutos (conservador). M fora do plano = máx(|My|; |Mz|). 🟢 `detalhamento.py:143-150,453`
- RN-41: esforço com análise (`an`, `combos`, hb e plano definidos): por combinação, na ponta que toca o nó, cada cordão recebe hypot(|N|/2 + M_plano/hb; √(Vy² + Vz²)/2). F = 2 × o maior valor; `comb` = combinação que governa. M_fora = maior momento fora do plano. Combinações locais (VLOC) só valem nas barras locais. 🟢 `detalhamento.py:350-366,454-465`
- RN-42: `N_CORDOES` = 2. Cada cordão é verificado com F/2, direção paralela, pela `ligacoes.solda_filete`. 🟢 `detalhamento.py:116-119`
- RN-43: l necessário = menor múltiplo de `PASSO_MM` = 5 mm, a partir de máx(4w; `L_MIN_MM` = 40 mm) arredondado para cima, até 3000 mm, com razão ≤ 1. Não atende → status `nao atende` com aviso. 🟢 `detalhamento.py:126-133,471-477` (RN-LIG-03)
- RN-44: Nt e Nc da barra: com análise, o maior N de tração e o maior de compressão entre as combinações na ponta; sem análise, da envoltória. 🟢 `detalhamento.py:466-470`
- RN-45: avisos por ligação: gusset mais fino que a barra; θ < `ANG_MIN` = 30° ("solda dificil", exceto com gusset); M_plano > `M_AVISO` = 0,05 kN·m (informa que entrou na solda); barra não rotulada (lib 4 e 5) com M_fora > 0,05 kN·m → status `verificar` (flexão fora do plano não considerada). 🟢 `detalhamento.py:478-487`

### Detalhamento: folga, excentricidade e banzo
- RN-46: para cada par de barras soldadas do mesmo lado do banzo (u1·u2 ≥ 0,99), com h0, hb e tb conhecidos: folga do nó concêntrico (CIDECT) g = (h0/2)·sen(θ1+θ2)/(sen θ1·sen θ2) − h1/(2 sen θ1) − h2/(2 sen θ2). 🟢 `detalhamento.py:490-504`
- RN-47: g ≥ `G_MIN_FATOR`·(t1 + t2) (fator 1,0) → nada a fazer. Menor → excentricidade necessária e = (h1/(2 sen θ1) + h2/(2 sen θ2) + g_min)·sen θ1·sen θ2/sen(θ1+θ2) − h0/2 (RN-LIG-06). 🟢 `detalhamento.py:505-508`
- RN-48: momento no banzo M = e·ΔN0. Com análise, ΔN0 = maior |N1·cos1 + N2·cos2| entre as combinações; sem análise, |N1·cos1| + |N2·cos2| da envoltória (conservador). M é dividido entre os dois lados do banzo (1 lado se não há par). Cada banzo guarda o maior M recebido. 🟢 `detalhamento.py:509-522`
- RN-49: g < 0 → `sobreposicao_mm` = −g nas duas barras. 🟢 `detalhamento.py:527-528`
- RN-50: acréscimo no banzo (com `dim` sem erro): eixo do plano da treliça = y se |npl·R1| ≥ |npl·R2|, senão z. MRd = menor MyRd dos trechos (y) ou MzRd (z). `razao_e` = η + M/MRd, com η = razão ELU do dimensionamento. 🟢 `detalhamento.py:534-548`

### Detalhamento: chapa de ligação (gusset)
- RN-51: base do plano: e1 = 1ª barra projetada; e2 = n × e1. Cada barra começa a d_i do nó, com d_i ≥ (hb_i/2 + hb_j/2 + `FOLGA_GUSSET`)/sen φ para cada vizinha com φ < 90° (folga 10 mm). 🟢 `detalhamento.py:291-307`
- RN-52: contorno = casco convexo do nó e das pontas soldadas (d_i e d_i + l + folga, com margem lateral hb/2 + folga). Saída: área, dimensões envolventes, kg = área·t·7,85e-6. 🟢 `detalhamento.py:308-313,321-329`
- RN-53: Whitmore: b_w = hb + 2·l·tan 30°; Rd = b_w·t·fy/1,10 para Nt e Nc; razão = máx(Nt; Nc)/Rd. Avisos: compressão (conferir a flambagem da chapa) e razão > 1. 🟢 `detalhamento.py:314-327`
- RN-54: padrões: t = 3 mm; aço = aço do banzo, salvo `fy_gusset`/`fu_gusset`. 🟢 `detalhamento.py:345,412-414` (🟡 o servidor não repassa `fy_gusset`/`fu_gusset`, ver Q-03)

### Detalhamento: padronização e resumo
- RN-55: grupos por (perfil da barra, rótulo do banzo, perna), só com ligações que têm `l_nec`. Ordem por (banzo, perfil, perna); nomes `S1`, `S2`... l do tipo = maior `l_nec` do grupo. Com `padronizar` (padrão true) cada ligação usa o l do tipo; senão, o próprio `l_nec`. O tipo é verificado com o maior F do grupo. 🟢 `detalhamento.py:550-568` (`test_padronizacao_usa_o_maior_comprimento_do_grupo`)
- RN-56: por ligação com l: `L_total` = 2·l; razão final com o l adotado. l > disponível (h0/sen θ) → aviso e status `ok` vira `nao cabe` (RN-LIG-05). 🟢 `detalhamento.py:570-578`
- RN-57: resumo: nº de nós, ligações e tipos; detalhes diferentes sem padronizar; solda total (m) e por perna; metal depositado ≈ Σ 0,5·w²·L_total·7,85e-6 kg; problemas (status ≠ `ok` ou com aviso); nº de chapas e kg. 🟢 `detalhamento.py:581-594`
- RN-58: `avisos` globais sempre vazio. 🟢 `detalhamento.py:368,595` (lista criada e devolvida, nunca preenchida) [Revisor 2026-11-30: 🟡→🟢] (ver Q-01)
- RN-59: `texto(r)`: tipos, resumo de solda, ligações por nó com avisos, excentricidades, banzos com acréscimo (M ≥ 0,0005 kN·m, ordenados pelo maior `razao_e`, "NAO ATENDE" se > 1), chapas e avisos dos nós. 🟢 `detalhamento.py:598-647`

### Fachadas
- RN-60: `api_ligacao` e a ferramenta MCP `ligacao` chamam `ligacoes.calcular(tipo, params)`. 🟢 `servidor.py:580-582`, `mcp_calcmetal.py:564-566`
- RN-61: `api_ligacoes_auto` exige um cálculo prévio; sem ele: `ValueError` "Calcule o modelo primeiro (as soldas usam a envoltoria ELU)". Usa a envoltória, `an`, `elu` e `dim` do último cálculo. Acrescenta `texto` e `csv` (separador `;`, vírgula decimal). 🟢 `servidor.py:585-604`
- RN-62: `api_lista_material` com `solda` inclui as soldas na lista de material (sem cálculo prévio, a solda fica de fora). 🟢 `servidor.py:607-625`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Verificar parafusos pela NBR 8800 e pela NBR 14762 | Must | Valores de RN-08 a RN-15 reproduzidos para um caso manual de cada norma |
| RF-02 | Verificar solda de filete pelas duas normas | Must | Valores de RN-18 e RN-19; avisos de perna mínima e L < 4w |
| RF-03 | Verificar placa de base (C1) | Should | σc,Rd e tp,min de RN-22 e RN-23; aviso C2/C3/T1–T3 sempre presente |
| RF-04 | Rejeitar tipo de ligação inválido | Must | `calcular('xyz', {})` → `ValueError` |
| RF-05 | Encontrar o banzo contínuo de cada nó | Must | `test_banzo_continuo_e_comprimento_da_solda`: nó 2 com banzo contínuo e barras 3 e 4 soldadas |
| RF-06 | Dimensionar o menor cordão que atende | Must | `l_nec` = máx(40; ⌈l_req/5⌉·5); razão ≤ 1 |
| RF-07 | Incluir o momento no plano na solda | Must | `test_momento_no_plano_entra_na_solda` |
| RF-08 | Calcular folga e excentricidade (CIDECT) | Must | `test_excentricidade_no_k_cidect`; `test_sem_excentricidade_com_folga_suficiente` |
| RF-09 | Somar o momento de excentricidade à taxa do banzo | Must | `razao_e` = η + M/MRd |
| RF-10 | Padronizar tipos de solda | Must | `test_padronizacao_usa_o_maior_comprimento_do_grupo` |
| RF-11 | Chapa de ligação só quando pedida, com Whitmore | Should | `test_gusset_so_quando_pedido_e_whitmore` |
| RF-12 | Recuos, ângulos de corte e papel das barras para a lista de material | Must | `test_lista_material_marcas_banzo_unido_e_cortes`; `test_encaixe_de_topo_desconta_meia_altura_do_banzo` |
| RF-13 | Relatório em texto e CSV | Should | `api_ligacoes_auto` devolve `texto` e `csv` |
| RF-14 | Reduzir Fv em ligação longa (> 950 mm) | Must | 🔴 a implementar (correção 1) |
| RF-15 | Escolher a edição da NBR 8800 para parafusos | Must | 🔴 a implementar (correção 2) |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | Esforços por (barra, nó) calculados uma vez e guardados em cache | `detalhamento.py:352-366` | 🟢 |
| Desempenho | Busca linear do cordão: no máximo ~600 verificações por ligação (40 a 3000 mm, passo 5) | `detalhamento.py:126-133` | 🟢 |
| Rastreabilidade | Cada verificação traz a fórmula com os números | `ligacoes.py:71-106,126-141` | 🟢 |
| Concorrência | `api_ligacoes_auto` lê o estado sob `TRAVA` | `servidor.py:588-589` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado parafusos A325 d = 16 mm, n = 2, 1 plano, rosca no plano, t = 8 mm, fu = 400 MPa, Fv = 60 kN, norma 8800
Quando calcular("parafusos", p) é chamada
Então Fv,Rd = 0,45·201,1·825/1,35/1000 kN por parafuso
E a pressão de contato usa furo = 19,5 mm e lf = mín(24 − 9,75; 48 − 19,5)

Dado tipo = "rebite"
Quando calcular é chamada
Então ValueError "tipo de ligacao: parafusos | solda | placa_base"

Dado uma solda NBR 8800 com w = 2 mm e t = 8 mm
Quando solda_filete é chamada
Então avisos contém "abaixo do minimo 3 mm"

Dado uma solda NBR 14762 com t = 2,0 mm
Quando solda_filete é chamada
Então não há verificação do metal da solda (só metal-base)

Dado a treliça de teste com banzo contínuo no nó 2 e envoltória ELU
Quando ligacoes_soldadas é chamada
Então o nó 2 é "banzo continuo" com as barras 3 e 4 soldadas
E l_nec da barra 4 = máx(40; ⌈l_req/5⌉·5) e razão ≤ 1

Dado um nó K com folga concêntrica menor que t1 + t2
Quando ligacoes_soldadas é chamada com an e combos
Então excentricidades tem e > 0 e M = e·ΔN0
E o banzo recebe razao_e = η + M/MRd

Dado um nó não marcado em gussets
Quando ligacoes_soldadas é chamada
Então nenhuma chapa é criada para esse nó

Dado nenhum cálculo feito no servidor
Quando /api/ligacoes_auto é chamada
Então ValueError "Calcule o modelo primeiro (as soldas usam a envoltoria ELU)"

Dado uma barra cujo cordão não atende nem com 3000 mm
Quando ligacoes_soldadas é chamada
Então status = "nao atende" e o aviso pede para rever perfil ou chapa
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Parafusos e solda (RF-01, RF-02, RF-04) | Must | Base da calculadora e do detalhamento |
| Topologia, cordão, momento, excentricidade, banzo (RF-05 a RF-09) | Must | Detalhamento usado em toda treliça soldada |
| Padronização e insumos da lista de material (RF-10, RF-12) | Must | Fabricação e orçamento |
| Correções 1 e 2 (RF-14, RF-15) | Must | Segurança e coerência com a ART |
| Placa de base, gusset, texto/CSV (RF-03, RF-11, RF-13) | Should | Pré-dimensionamento e conveniência |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/ligacoes.py` | `PARAFUSOS`, `ELETRODOS`, `GA1`, `GA2`, `GW2`, `GAMA_C`, `GAMA_N`, `_v`, `parafusos`, `solda_filete`, `placa_base`, `calcular` | 🟢 |
| `calcmetal/detalhamento.py` | constantes, `_info_barras`, `_ext_dir`, `recuos`, `_ext_secao`, `_rotulada`, `_ceil`, `_solda_cordao`, `_razao`, `_l_necessario`, `_perna_auto`, `_esforco`, `topologia`, `angulos_corte`, `papel_barras`, `_normal_no`, `_casco`, `chapa_gusset`, `ligacoes_soldadas`, `texto` | 🟢 |
| `servidor.py` | `api_ligacao`, `api_ligacoes_auto`, `api_lista_material` (parte da solda) | 🟢 (integração; spec principal em `servidor-http`) |
| `mcp_calcmetal.py` | `t_ligacao` | 🟢 (integração; spec principal em `mcp`) |
| `calcmetal/lista_material.py` | consumidor de `topologia`, `recuos`, `angulos_corte`, `papel_barras` | 🟢 (spec principal em `saidas`) |
