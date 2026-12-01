# Domínio — CalcMetal

> Gerado pelo Reversa (Detetive) em 2026-11-29. Nível: completo.
> Escala: 🟢 CONFIRMADO (lido no código) · 🟡 INFERIDO · 🔴 LACUNA (validação humana)
> Fontes: `code-analysis.md`, `data-dictionary.md`, código-fonte, comentários "CONFERIR" e memórias das sessões de desenvolvimento (2026-11-13 a 2026-11-29).
> O projeto **não tem Git**. O "porquê" foi reconstruído pelos comentários do código e pelos registros das sessões, não por commits.

---

## 1. Propósito do negócio

🟢 O CalcMetal é uma ferramenta de trabalho de um engenheiro estrutural brasileiro. Ela substitui ou complementa o mCalcLSF (Stabile) no cálculo de:
- coberturas e galpões em **perfis formados a frio** (treliças, terças, pórticos);
- estruturas mistas com laminados e soldados.

O ciclo atendido vai do modelo até a fabricação:
1. modelar (CAD próprio, geradores, importação `.lsf` ou Revit);
2. carregar (painéis, vento NBR 6123, cargas móveis);
3. analisar (1ª e 2ª ordem);
4. dimensionar (NBR 14762 / NBR 8800);
5. otimizar perfis;
6. detalhar ligações soldadas;
7. gerar lista de material e plano de corte, DXF e relatório.

🟢 Premissa de uso: **um único engenheiro, numa máquina local**. Não há multiusuário, nuvem nem banco de dados. Desde 2026-11 o Claude (via MCP) é um segundo "operador" que edita o mesmo modelo que está aberto na tela.

🟡 Responsabilidade técnica: o programa produz memória de cálculo que vai para ART. Por isso o usuário exige rastreabilidade normativa (edição da norma, item e tabela citados) e prefere critérios **a favor da segurança** quando a norma é omissa.

---

## 2. Glossário

### Estrutura e modelo
| Termo | Significado | Fonte |
|---|---|---|
| Modelo | Nós, barras, seções, materiais, cargas, ações e combinações. Formato JSON único para arquivo, interface e MCP | 🟢 `arquivo.py`, `modelo.py` |
| Nó | Ponto com 6 GDL (ux, uy, uz, rx, ry, rz); pode ter `apoio`, `molas` e `travado` | 🟢 `modelo.py` |
| Barra | Elemento de pórtico espacial de 12 GDL, de `ni` para `nf`, com `secao`, `material`, `beta`, `lib_i`/`lib_f`, `funcao`, `flambagem`, `camada`, `so_tracao` | 🟢 |
| Apoio | `livre`, `engaste`, `articulado`, `rolete_z`, ou vetor de 6 restrições | 🟢 `arquivo.py:7-9` |
| Rótula | Liberação de My e Mz numa ponta (`lib_i`/`lib_f = 'rotula'`) | 🟢 |
| Treliça automática | Barra com My e Mz liberados nas duas pontas: o programa libera também a torção numa ponta e trata a barra como axial | 🟢 `analise.py:239-240` |
| Modelo plano XZ | Todos os nós com o mesmo y e sem carga fora do plano. O programa trava uy, rx e rz e avisa | 🟢 `analise.py:_eh_plano_xz` |
| β (beta) | Giro da seção em torno do eixo da barra, em graus | 🟢 |
| α (alpha) | Giro dos eixos principais da seção em relação aos geométricos (cantoneiras, Z) | 🟢 `secoes.py` |
| Nó travado | Nó com contenção lateral. Lz, Lt e Lb passam a ser medidos entre nós travados, seguindo barras alinhadas (≤ 25°) | 🟢 `verificar.comprimentos_travados` |
| Camada | Agrupamento só visual e de edição. Barra oculta ou bloqueada continua no cálculo | 🟢 `camadas.js` |
| Função da barra | Papel estrutural que define o limite de flecha: `viga`, `viga_piso`, `terca`, `pilar`, `pilar_andar`, `balanco`, `diagonal`... | 🟢 `verificar.py` |
| Tirante (`so_tracao`) | Barra que sai da análise quando comprime | 🟢 `analise._combinacao_so_tracao` |

### Seções e perfis
| Termo | Significado | Fonte |
|---|---|---|
| Formado a frio (FF) | Perfil dobrado de chapa fina (U, Ue, Z, Ze, Cr, L, TR, CA, IE, 2L, 2U, CU, 2LF). Dimensionado pela NBR 14762 | 🟢 `comum.norma_da_secao` |
| Laminado / soldado | W, HP, IPE, HE, CS, CVS, VS, I, U lam, L lam, T, TC, RET, RED, 2RED. Dimensionado pela NBR 8800 | 🟢 |
| Perfil composto | Dois perfis trabalhando juntos: 2L (costa com costa), 2LF (de frente), 2U (I de 2 U), CU (caixa de 2 U), CA (caixa de 2 Ue), IE (I de 2 Ue), 2RED | 🟢 `secoes._composto` |
| Composto espaçado | 2LF e 2RED: sem ligações a cada `a`, trabalham como duas barras isoladas | 🟢 `sec.espacado` |
| `a` | Espaçamento das ligações (presilhas, solda) entre os perfis de um composto, em m | 🟢 `flambagem.a` |
| `e` (no nome) | Afastamento livre entre os dois perfis (`2L 60x40x2 e8`) | 🟢 |
| `E` (no editor) | Largura total do conjunto. Convenção diferente da do nome para a mesma grandeza | 🟢 `secoes._livre` |
| Nome suspeito | Nome que não está no catálogo nem nos perfis do usuário e tem texto sobrando. Gera aviso | 🟢 `secoes.nome_suspeito` |
| Perfil do usuário ("Meus perfis") | Perfil criado no editor, gravado em `perfis_usuario.json` com família e dimensões | 🟢 |
| Catálogo | `catalogo.json`, gerado a partir do mCalcLSF por `importar_catalogo_mcalc.py` (sobrescrita total) | 🟢 |
| FSM | Método das Faixas Finitas: tensões críticas de flambagem local e distorcional | 🟢 `fsm.py` |
| MRD | Método da Resistência Direta (NBR 14762 Anexo C) | 🟢 `nbr14762.py` |
| Fator Q | Redução por flambagem local de elementos esbeltos (NBR 8800 Anexo F) | 🟢 `nbr8800.py` |

### Ações e combinações
| Termo | Significado | Fonte |
|---|---|---|
| Caso de carga | Conjunto de cargas com nome (`PP`, `CP`, `SC`, `V90E cpi-0.3`...) | 🟢 |
| PP | Caso de peso próprio gerado pelo programa (A·γ em todas as barras) | 🟢 |
| Ação | Classificação de um caso: `natureza` (permanente/variável), `categoria`, `grupo`, `psi`, `gama` | 🟢 `acoes._info` |
| Grupo | Casos do mesmo grupo são **mutuamente exclusivos** (vento em direções diferentes, posições de carga móvel) | 🟢 `acoes.gerar` |
| Combinação | Soma de casos × fatores, do tipo `ELU`, `ELS_rara`, `ELS_freq`, `ELS_qp` | 🟢 |
| Chave da combinação | Expressão ordenada (`"1.25*CP + 1.5*SC"`). É a identidade estável usada para desativar combinações automáticas | 🟢 `acoes.chave` |
| Combinação desativada | Combinação automática removida pelo usuário, guardada pela chave em `combinacoes_desativadas` | 🟢 |
| Envoltória | Mín./máx. de cada esforço sobre um conjunto de combinações | 🟢 `analise.envoltoria` |

### Vento (NBR 6123:2023)
| Termo | Significado |
|---|---|
| V0, S1, S2, S3 | Velocidade básica e fatores topográfico, de rugosidade/altura e estatístico 🟢 |
| Vk, q | Velocidade característica e pressão dinâmica q = 0,613·Vk² 🟢 |
| Cpe, Cpi, Ce | Coeficientes de pressão externa e interna; Ce = Cpe − Cpi 🟢 |
| Modo pórtico | Vento num pórtico plano, com as barras de parede e telhado indicadas 🟢 |
| Modo painéis | Vento 3D nos painéis de carga, em 4 direções 🟢 |
| VLOC | Casos locais de cpe médio (sucção de borda), só para vedações e seus apoios 🟢 |
| Barra receptora | Barra que recebe a carga de um painel 🟢 |

### Análise
| Termo | Significado |
|---|---|
| 2ª ordem | P-Δ global por iteração em N, e P-δ interno na barra 🟢 |
| Força nocional | 0,3 % da carga gravitacional do nó (imperfeição geométrica, NBR 8800 4.9.7.1) 🟢 |
| B2 | Razão entre o deslocamento horizontal de 2ª e o de 1ª ordem 🟢 |
| Deslocabilidade | pequena (B2 ≤ 1,1), média (≤ 1,4), grande (> 1,4) 🟢 |
| Taxa (razão) | Solicitante / resistente. `razao_total` = máx(ELU, ELS) 🟢 |

### Fabricação
| Termo | Significado |
|---|---|
| Banzo contínuo | Par colinear de barras num nó (desvio ≤ 3°), no qual as outras barras são soldadas 🟢 `detalhamento.topologia` |
| Peça física | Barras do mesmo banzo, perfil e aço unidas numa peça só 🟢 `lista_material.pecas_fisicas` |
| Marca | Identificador de peça igual: B (banzo), P (pilar), M (montante), D (diagonal) + número 🟢 |
| Conjunto | Treliça plana montada (T1, T2...), com peso de içamento 🟢 |
| Gusset | Chapa de ligação. Só nos nós marcados pelo usuário 🟢 |
| Tipo de solda (S1, S2...) | Grupo padronizado por (perfil da barra, perfil do banzo, perna) 🟢 |
| Encaixe | Comprimento de corte: `eixo`, `topo` ou `sobreposta` 🟢 |

### Integração
| Termo | Significado |
|---|---|
| Modelo vivo | Modelo trocado entre a interface e o MCP por `/api/vivo`, com versão e origem (`ui` ou `claude`) 🟢 |
| `.servidor_url` | Arquivo onde o servidor grava a própria URL para o MCP achar a interface 🟢 |
| Recarga do motor | O servidor reimporta os `.py` do motor quando o mtime muda, sem reiniciar 🟢 |
| `.lsf` | Projeto do mCalcLSF no formato texto TEXT4 🟢 |

---

## 3. Regras de negócio

Identificador `RN-<área>-<n>`. "Decidida" = correção decidida pelo usuário em 2026-11-29 e **ainda não implementada**.

### 3.1 Modelo e unidades
- **RN-MOD-01** 🟢 Unidades internas fixas: kN, m, rad. Conversão para kgf/cm só na exibição (`unidades.js`) e na memória da calculadora.
- **RN-MOD-02** 🟢 Todo caso com carga precisa de classificação em `acoes`, senão `ErroAcoes`. Exceção: o PP sem classificação vira permanente/metálica.
- **RN-MOD-03** 🟢 O modelo é rejeitado se houver: nó inexistente, `ni == nf`, seção ou material inexistente, torção ou axial liberados nas duas pontas, ou estrutura sem apoio nem mola.
- **RN-MOD-04** 🟢 Desativar todas as combinações ELU é erro.
- **RN-MOD-05** 🟢 Material ausente: `material_padrao`; se faltar, busca em `ACOS`; padrão interno E 200 GPa, G 77 GPa, fy 250, fu 400 MPa.
- **RN-MOD-06** 🟢 Peso linear = massa (kg/m) ou A × 7850 kg/m³, vezes g = 9,80665.
- **RN-MOD-07** 🟢 Ordem fixa da leitura: PP → materiais → seções → nós → barras → cargas → cargas móveis → painéis → ações → vento → combinações do usuário → combinações automáticas.
- **RN-MOD-08** 🟢 Combinação manual que cita caso inexistente: o caso é descartado com aviso; combinação vazia sai.
- **RN-MOD-09** 🟡 Tolerância de nó coincidente: 0,1 mm na interface e 1 mm no MCP. **Decidida (correção 16):** padronizar em 1 mm.

### 3.2 Análise
- **RN-ANA-01** 🟢 Barra com My e Mz liberados nas duas pontas vira barra de treliça (torção liberada numa ponta).
- **RN-ANA-02** 🟢 Modelo plano XZ sem carga fora do plano: GDL fora do plano travados automaticamente, com aviso.
- **RN-ANA-03** 🟢 Nó só com barras rotuladas recebe rigidez rotacional artificial (1e-6·escala), com aviso. Modo nulo com translação = estrutura hipostática (erro).
- **RN-ANA-04** 🟢 A rigidez geométrica **não** inclui o termo de torção N·(Iy+Iz)/A. Ver ADR-003.
- **RN-ANA-05** 🟢 Força nocional = 0,003 × carga gravitacional do nó, no sentido da resultante horizontal (ou nos dois sentidos).
- **RN-ANA-06** 🟢 Redução de rigidez automática: 1,0 se B2máx ≤ 1,1; 0,8 acima. Grande deslocabilidade (> 1,4) avisa "exige análise rigorosa", mas não bloqueia.
- **RN-ANA-07** 🟢 ELS em 2ª ordem sem imperfeições nem redução de rigidez.
- **RN-ANA-08** 🟢 Tirante comprimido: rigidez axial reduzida a 1e-6, iteração de conjunto ativo até 40 vezes. Casos isolados continuam lineares.
- **RN-ANA-09** 🟢 P-δ interno que não converge na compressão: usa 1ª ordem e avisa. A barra reprova no dimensionamento, mas o cálculo não aborta (decisão de 2026-11-14).
- **RN-ANA-10** 🟢 Combinações com caso VLOC só valem nas barras receptoras e ficam fora das reações e dos deslocamentos.
- **RN-ANA-11** 🟢 `plano_automatico` é lido com padrão True, mas nenhum código grava esse campo. Sobra de código: **decidida a remoção (correção 19)**.

### 3.3 Escolha da norma e dimensionamento
- **RN-DIM-01** 🟢 Norma pelo tipo de seção: FF → NBR 14762:2010; demais → NBR 8800:2024. Tubo circular e barras maciças vão para a 8800 mesmo se forem formados a frio.
- **RN-DIM-02** 🟢 Coeficientes NBR 14762: compressão 1,20; flexão, tração no escoamento e cortante 1,10; ruptura 1,35 fora da ligação, 1,65 na ligação.
- **RN-DIM-03** 🟢 NBR 8800: γa1 = 1,10; γa2 = 1,35.
- **RN-DIM-04** 🟢 Compressão FF = mín(global, local MRD, distorcional MRD)/1,20; local e distorcional pelo FSM (1º mínimo = local; 2º = distorcional).
- **RN-DIM-05** 🟢 Composto espaçado (2LF, 2RED) sem `a`: resistência de duas barras isoladas. Com `a`: nunca abaixo disso; λi = a/ri ≤ ½·λmáx.
- **RN-DIM-06** 🟢 Ct da NBR 14762: cantoneira e U parafusado 1 − 1,2x/Lc ∈ [0,4; 0,9]; U soldado 1 − 0,36x/Lc ∈ [0,5; 0,9]; tipo ausente = parafusada. Outros perfis exigem `Ct_An`.
- **RN-DIM-07** 🟢 FLT só no eixo de maior inércia, exceto cantoneira (Anexo E com parâmetro j). Perfis Z: Me × 0,5.
- **RN-DIM-08** 🟢 U/Ue fletido no eixo fraco usa o Anexo E desde 2026-11-30 (correção 20, Cs por sentido, Cm = 1,0). Histórico: Pendência de 2026-11-17: mudaria muito os resultados de terças. **Decidida (correção 20): aplicar o Anexo E**, depois de validar 2 ou 3 terças e registrar no histórico do motor.
- **RN-DIM-09** 🟢 Cb = 12,5·Mmáx/(2,5Mmáx + 3MA + 4MB + 3MC) ≤ 3,0. Cb = 1,0 em balanço, carga na mesa superior ou trecho travado maior que a barra.
- **RN-DIM-10** 🟢 Carga desestabilizante (`aplicacao = 'superior'`, padrão em terças): Cb = 1,0 e Lb, Lt × 1,2. **Decidida (correções 3 e 4):** trocar pelo ajuste de Cb de Helwig/AISC (Cb/1,4 com carga na mesa superior). Balanço com 1,4 está contra a segurança (AS 4100 pede 2,0). A memória deve citar a fonte como critério complementar fora da NBR.
- **RN-DIM-11** 🟢 Esbeltez: KL/r ≤ 200 na compressão **reprova**; L/r ≤ 300 na tração só informa. Axial < 0,1 % de A·fy = nulo.
- **RN-DIM-12** 🟢 Interação NBR 14762: soma linear N + My + Mz; M + V na alma pela raiz quadrada. NBR 8800: 5.5.1.2 (0,2 / 8/9).
- **RN-DIM-13** 🟢 NBR 8800 com alma esbelta (h/tw > 5,70√(E/fy)): erro "Anexo H não implementado". A barra não é verificada.
- **RN-DIM-14** 🟡 L laminada e T na flexão: simplificado, marcado "CONFERIR" no código.
- **RN-DIM-15** 🟢 Barra com erro de resistência fica sem verificação (`r['erro']`) e aparece no topo da lista do MCP (taxa 99).
- **RN-DIM-16** 🟡 Tração NBR 8800 ignora `ligacao` e `An0_Ag` (só usa `Ct_An`); a NBR 14762 calcula Ct pela ligação. O mesmo JSON tem comportamentos diferentes.

### 3.4 Estados-limite de serviço
- **RN-ELS-01** 🟢 Limites (NBR 8800:2024 Tab. B.1): viga, viga de cobertura, terça e travessa L/250; viga de piso L/350; viga que apoia pilar L/500; balanço 2L/250; pilar H/300; pilar de andar h/500 + H/400 global; pilar de fechamento H/250; diagonal não verifica.
- **RN-ELS-02** 🟢 Função automática: barra de treliça → diagonal; vertical → `pilar_andar` se houver vigas em 2 ou mais níveis, senão `pilar`; ponta livre → balanço; resto → viga.
- **RN-ELS-03** 🟢 Prévia de troca de perfil: flechas escaladas pela razão das inércias (aproximação marcada `aprox`).
- **RN-ELS-04** 🟡 Sem combinações ELS, o relatório mostra "DESLOCAMENTOS - ELS" com as ELU, e o dimensionamento não verifica ELS. **Decidida (correção 6):** corrigir o título ou avisar.

### 3.5 Ações e combinações (NBR 8681 / NBR 8800:2024 Tab. 1 e 2)
- **RN-ACO-01** 🟢 γg (desfavorável / favorável): metálica 1,25/1,0; pré-moldada e industrializados 1,30/1,0; moldada no local e agrupadas 1,35/1,0; industrializados com adições 1,40/1,0; geral 1,50/1,0; indireta 1,20/0. Conferido com a imagem da Tabela 1 em 2026-11-17.
- **RN-ACO-02** 🟢 γq: vento 1,4; temperatura 1,2; temperatura de equipamentos 1,5; truncada 1,2; demais 1,5.
- **RN-ACO-03** 🟢 ψ por categoria (tabela em `code-analysis.md`). 🟡 `truncada` (0,8/0,7/0,6) com pedido de conferência no código.
- **RN-ACO-04** 🟢 Casos do mesmo grupo nunca entram juntos. Grupo padrão = nome do caso; todo vento está no grupo `vento`.
- **RN-ACO-05** 🟢 ELU: para cada variável principal, uma combinação só com ela e uma para cada escolha de um caso de cada outro grupo.
- **RN-ACO-06** 🟢 Vento como principal gera também a combinação com todas as permanentes favoráveis (sucção).
- **RN-ACO-07** 🟡 Não há permanentes parcialmente favoráveis, nem subconjuntos de grupos secundários. Limitação aceita implicitamente.
- **RN-ACO-08** 🟢 A identidade da combinação automática é a chave (expressão), não o nome `ELU01`, porque os nomes mudam quando um caso entra ou sai.

### 3.6 Vento (NBR 6123:2023)
- **RN-VEN-01** 🟢 S3 da edição 2023: grupos 1 → 1,11; 2 → 1,06; 3 → 1,00 (padrão); 4 → 0,95; 5 → 0,83. Modelos antigos com grupo 2 passam a 1,06 (a favor da segurança).
- **RN-VEN-02** 🟢 Categoria V: S2 constante até 10 m.
- **RN-VEN-03** 🟢 Classe pela maior dimensão: A ≤ 20 m, B ≤ 50 m, C > 50 m. VLOC usa sempre classe A.
- **RN-VEN-04** 🟢 Cpi padrão [0; −0,3]. Cada valor gera um caso.
- **RN-VEN-05** 🟢 h/b > 6: erro (fora das Tabelas 6/7).
- **RN-VEN-06** 🟢 Modelo sem pilares no assistente exige h e z informados. Usar as cotas da treliça subestimaria S2 e q (proteção de segurança).
- **RN-VEN-07** 🟡 VLOC só no modo painéis; o modo pórtico não tem sucção local de borda.
- **RN-VEN-08** 🟡 Larguras das faixas de VLOC vêm das figuras da edição de 1988; o código pede para conferir.
- **RN-VEN-09** 🟡 V0 por estado (`AV_UF`) cita as isopletas de 1988 e adota o maior valor da faixa. **Decidida (correção 18):** manter, conferir as isopletas de 2023 e levar o aviso para a memória e o relatório. 🟢 O mapa da NBR 6123:2023 é o mesmo de 1988 (prefácio da norma); o mapa revisado virá por Emenda.

### 3.7 Cargas de área e móveis
- **RN-CAR-01** 🟢 Painel = polígono plano de nós (desvio ≤ máx(20 mm; 0,5 % da maior dimensão)), contorno = casco convexo.
- **RN-CAR-02** 🟢 Receptoras automáticas (1 direção): família de barras paralelas (± 10°) com maior comprimento total.
- **RN-CAR-03** 🟢 Cada barra recebe um trapézio com a mesma resultante e o mesmo centro da carga real (1 direção) ou 8 trapézios (2 direções).
- **RN-CAR-04** 🟢 Diferença > 2 % entre a área distribuída e a área do painel gera aviso de cobertura.
- **RN-CAR-05** 🟢 `area = projetada` multiplica por |nz|. Painéis já tratam a sobrecarga em projeção.
- **RN-CAR-06** 🟢 Carga móvel: posições de −dmax até S (o trem entra e sai inteiro), no máximo 80 por sentido; trem assimétrico percorre os dois sentidos.
- **RN-CAR-07** 🟢 Posições da mesma carga móvel são mutuamente exclusivas (mesmo grupo).
- **RN-CAR-08** 🔴 Ponte rolante sem impacto, transversal e longitudinal. **Decidida (correção 5):** bloco `ponte` com variantes por posição; aviso para `viga_rolamento` sem `ponte`.
- **RN-CAR-09** 🟢 Geradores aplicam telha e sobrecarga por metro de barra inclinada. **Decidida (correção 8):** sobrecarga em projeção horizontal (padrão "projeção").

### 3.8 Otimização e calculadora
- **RN-OTI-01** 🟢 Troca só dentro da mesma família (tipo de seção), do mais leve ao mais pesado. CA aceita também os Ue da mesma série.
- **RN-OTI-02** 🟢 Agrupamento padrão por perfil original (prático para fabricação).
- **RN-OTI-03** 🟢 Estratégia monotônica: depois da 1ª rodada, só troca grupos que não passam, e só por perfil mais pesado; no máximo 5 rodadas.
- **RN-OTI-04** 🟢 Nunca piora: se o original passava e o resultado é mais pesado ou não passa, restaura o original.
- **RN-OTI-05** 🟢 Grupo sem solução recebe o perfil mais pesado da família e vai para `sem_solucao`.
- **RN-OTI-06** 🟢 Pré-filtro barato: soma linear N/(A·fyd) + M/(k·W·fyd) > 1 descarta (k = 1,0 FF; 1,7 laminado).
- **RN-CAL-01** 🟢 Calculadora: resultado em carga **característica** máxima = mín(ELU/γ, ELS). γ padrão 1,4; γg = 1,25 fixo para o peso próprio.
- **RN-CAL-02** 🟢 Amplificação B1 = 1/(1 − Nsd/Ne) com Cm = 1 (a favor da segurança), sem B2.
- **RN-CAL-03** 🟢 K de vínculo (Tab. E.1): biapoiada 1,0; biengastada 0,65; apoio + engaste 0,80; balanço 2,10.
- **RN-CAL-04** 🟢 Vão entre 0 e 100 m.

### 3.9 Ligações e detalhamento
- **RN-LIG-01** 🟢 Treliças são **soldadas**, sem chapa por padrão. O detalhamento não vai para CNC (decisão do usuário em 2026-11-27).
- **RN-LIG-02** 🟢 Gusset **nunca** automático: só nos nós marcados pelo usuário. O programa apenas sugere nós "sem banzo".
- **RN-LIG-03** 🟢 Dois cordões por ligação, cada um com F/2; perna automática = t arredondado para cima a 0,5 mm (mínimo da Tab. 10 na 8800); comprimento múltiplo de 5 mm, mínimo máx(4w; 40 mm).
- **RN-LIG-04** 🟢 Norma da solda: NBR 14762 se uma das duas seções é formada a frio.
- **RN-LIG-05** 🟢 Status do nó soldado: cordão maior que h0/sen θ → `nao cabe`; θ < 30° → "solda difícil".
- **RN-LIG-06** 🟢 Folga mínima entre barras vizinhas g ≥ t1 + t2 (CIDECT). Menor → excentricidade e momento no banzo M = e·ΔN0, acrescido à taxa do banzo.
- **RN-LIG-07** 🟢 Parafusos NBR 8800: Fv,Rd 0,45 / 0,56·Ab·fub/1,35. **Decidida (correção 2):** escolher a edição (2008: 0,4/0,5; 2024: 0,45/0,56).
- **RN-LIG-08** 🔴 Ligação longa (> 950 mm) sem redução de 83,3 % em Fv. **Decidida (correção 1):** implementar.
- **RN-LIG-09** 🟢 Placa de base: só compressão centrada (C1); sempre avisa para conferir C2/C3 e T1–T3.

### 3.10 Fabricação
- **RN-FAB-01** 🟢 Barras do mesmo banzo contínuo, perfil e aço viram uma peça física.
- **RN-FAB-02** 🟢 Peças espelhadas recebem a mesma marca (ângulos de corte ordenados).
- **RN-FAB-03** 🟢 Plano de corte: barra comercial 6 m, serra 3 mm, sobra aproveitável ≥ 300 mm; fica o melhor entre first-fit e best-fit decrescente; "ótimo" quando atinge o limite inferior.
- **RN-FAB-04** 🟢 Conjuntos iguais (mesmas marcas, quantidades e chapas) recebem o mesmo nome.

### 3.11 Geradores
- **RN-GER-01** 🟢 Galpão: pórtico rígido em duas águas; vento opcional com h = pé-direito.
- **RN-GER-02** 🟢 Treliça: banzos contínuos, diagonais e montantes rotulados; nº de painéis sempre par (nó no meio do vão).
- **RN-GER-03** 🟢 Pratt: diagonais tracionadas sob gravidade; Howe: comprimidas; Warren: alternadas.
- **RN-GER-04** 🟢 Banzo inferior gerado como travado em todo nó. **Decidida (correção 7):** travado só nos apoios e nos nós marcados (ou aviso quando comprimir sem travamento informado).
- **RN-GER-05** 🟡 O galpão não valida as entradas (vão negativo gera modelo); a treliça valida.

### 3.12 Importação
- **RN-IMP-01** 🟢 `.lsf`: carga em kgf × 9,80665e-3 → kN; sinal igual nos dois programas (para baixo = negativo), confirmado pelo usuário.
- **RN-IMP-02** 🟢 Carga trapezoidal do `.lsf`: q1 → `q`, q2 → `qf` (corrigido em 2026-11-30; antes virava uniforme com q1).
- **RN-IMP-03** 🟢 Molas convertidas kgf/m → kN/m e kgf·m/rad → kN·m/rad, com aviso (corrigido em 2026-11-30).
- **RN-IMP-04** 🟢 Classificação automática dos estados por prefixo: `AP` → industrializados com adições; `SC…TELHADO` → cobertura; `SC` → uso residencial; `V<n>` → vento; resto → uso comercial. Sempre com observação "CONFIRA".
- **RN-IMP-05** 🟢 Flambagem e travamentos não são importados (aviso fixo).
- **RN-IMP-06** 🔴 Diferença entre os códigos de carga 7 e 8 do `.lsf` (comprimento real × projeção?) não confirmada. Decisão 2026-11-30: importar os dois e avisar só em barra inclinada.
- **RN-IMP-07** 🟢 Revit → CalcMetal (`ferramentas/revit_calcmetal.py`): une nós a 20 mm, par de cantoneiras → 2LF/2L, contraventamento rotulado com Kz = Kt = 1, terça de aço não exportada a até 150 mm → nó travado. 🟡 Este módulo não foi mapeado pelo Scout nem pelo Arqueólogo (criado em 2026-11-27).

### 3.13 Integração interface × MCP
- **RN-INT-01** 🟢 A interface publica o modelo 400 ms depois de cada edição e consulta a cada 1,2 s. O último a gravar vence. **Decidida (correção 10):** versão otimista com 409.
- **RN-INT-02** 🟢 Toda ferramenta MCP que altera edita uma cópia, valida e só então publica. Falha de validação não muda nada.
- **RN-INT-03** 🟢 O MCP sempre grava `exemplos/_claude_atual.json` como reserva quando a interface está fechada.
- **RN-INT-04** 🟢 Abrir e salvar ficam restritos a `exemplos/`; o MCP não sobrescreve outro arquivo sem `sobrescrever = true`.
- **RN-INT-05** 🔴 O processo MCP não recarrega o motor. **Decidida (correção 9, a mais grave):** checar o mtime antes de cada ferramenta que calcula.
- **RN-INT-06** 🟢 O modelo vindo do Claude deveria entrar no Ctrl+Z, mas a pilha é zerada (`cad.js:1106`). **Decidida (correção 13).**

---

## 4. Constantes com significado de negócio

| Constante | Valor | Significado | Local |
|---|---|---|---|
| Força nocional | 0,003 | 0,3 % da carga gravitacional | `analise.py:565` |
| B2 limites | 1,1 / 1,4 | classes de deslocabilidade | `analise.py` |
| Redução de rigidez | 0,8 | média e grande deslocabilidade | `analise.py` |
| λ limite | 200 / 300 | compressão (reprova) / tração (informa) | `verificar.py` |
| `LIM_ALERTA` | 0,85 | taxa "em alerta" no relatório | `relatorio.js` |
| Fator desestabilizante | 1,2 (1,4 balanço) | multiplica Lb e Lt | `verificar.py`, `capacidade.py` |
| `TOL_COLINEAR` | 3° | banzo contínuo | `detalhamento.py` |
| Desvio de alinhamento | 25° | segue a linha até nó travado | `verificar.py` |
| `ANG_MIN` | 30° | solda difícil | `detalhamento.py` |
| `TOL_PLANO` | 0,02 m | coplanaridade do painel | `paineis.py` |
| `ANG_PARALELO` | 10° | receptoras paralelas | `paineis.py` |
| `MAX_POSICOES` | 80 | posições de carga móvel por sentido | `moveis.py` |
| `max_iter` | 5 | rodadas de otimização | `otimizar.py` |
| Porta | 8765–8784 | servidor local | `servidor.py` |
| Pilha de desfazer | 150 | estados guardados | `cad.js` |

---

## 5. Intenções não implementadas (comentários "CONFERIR" e pendências)

| Origem | Intenção |
|---|---|
| `nbr8800.py:7` | Conferir a flexão simplificada de L laminada e T |
| `ligacoes.py:23` | Placa de base: casos C2, C3 e T1 a T3 da NBR 8800:2024 6.7 |
| `vento.py:22, 815, 898` | Conferir larguras das faixas e coeficientes das Tabelas 6 a 8 |
| `importar_lsf.py:12, 91, 118` | Códigos 7/8, molas, carga trapezoidal |
| `web/vento.js:8` | V0 por estado: conferir com a norma |
| Sessão 2026-11-13 | FSM usa só um perfil do par; CU/CA supõem caixa fechada; Cw do 2U aproximado |
| Sessão 2026-11-17 | Anexo E para U/Ue no eixo fraco (pendente de decisão) |
| Sessão 2026-11-27 | DXF do detalhamento (elevação com marcas, detalhes típicos de solda), chapas e placa de base na lista, IFC |
| Sessão 2026-11-29 | 18 correções decididas (lista na memória `handoff-reversa-2026-11-29`) |

---

## 6. Lacunas do Detetive e decisões do usuário (2026-11-29)

Numeração das correções continua a lista da memória `handoff-reversa-2026-11-29` (1 a 18).

1. **`plano_automatico` (RN-ANA-11): sobra de código.** ✅ Decidido: remover o `getattr` de `analise.py:302` e deixar a detecção de pórtico plano sempre ligada. Se um dia for preciso desligar, criar o campo no dataclass e no JSON. → **correção 19**.
2. **Anexo E para U/Ue no eixo fraco (RN-DIM-08): aplicar.** ✅ Decidido.
   - 🟢 Conferido no texto da NBR 14762:2010 (acervo de normas do usuário, item 9.8.2.2 e Anexo E). Em seção monossimétrica fletida em torno do eixo perpendicular ao eixo de simetria, "Me **pode** ser calculado com base no Anexo E". No U/Ue esse é o eixo fraco. Hoje o programa não verifica FLT nesse caso, o que está contra a segurança.
   - Condições do usuário: comparar 2 ou 3 terças com cálculo manual ou outro programa antes de liberar, e registrar a mudança no histórico do motor para explicar os resultados que mudarem. → **correção 20**.
3. **Códigos 7 e 8 do `.lsf` (RN-IMP-06): continua 🔴.** Só um arquivo de teste gerado no mCalcLSF resolve. O usuário pediu que o importador recuse os códigos 7 e 8 até lá.
   - ⚠️ Efeito colateral: hoje 7 e 8 são os **únicos** códigos aceitos. Recusar os dois faz o importador não trazer nenhuma carga distribuída. 🔴 Aguardando confirmação do usuário (ver correção 21 na memória).
4. **Isopletas (RN-VEN-09): o mapa da edição de 1988 continua valendo.** ✅ Mas a premissa do usuário foi corrigida com o texto da norma:
   - 🟢 A NBR 6123:2023 **foi publicada** (2ª edição, 20/12/2023, texto na acervo de normas do usuário).
   - 🟢 O prefácio diz que a comissão não chegou a consenso sobre o mapa novo (reunião de 18/11/2021). O mapa da edição de 2023 é **o mesmo da versão anterior**, e o mapa revisado virá depois, por Emenda.
   - Consequência: a tabela `AV_UF` está certa nos valores. A referência deve dizer "Figura 1 da NBR 6123:2023 (mesmo mapa de 1988)". Conferir no catálogo da ABNT se saiu a Emenda antes de cada projeto. → ajusta a **correção 18**.
   - 🟡 Observação nova: a Nota da Tabela 4 permite 0,92·S3 **só** no projeto das vedações. O código usa S3 cheio também nos casos VLOC (vedações). É a favor da segurança e não precisa de correção.
5. **Origem do fator 1,2 (RN-DIM-10): provavelmente BS 5950, Tabela 13.** 🟡 Segundo o usuário, 1,2L é o comprimento efetivo com carga desestabilizante e mesas livres para girar no plano; o par 1,2/1,4 aparece com restrição parcial à torção. Não é da AS 4100. Só para registro: o fator será substituído pelo ajuste de Cb do AISC (correções 3 e 4).
6. **Segurança do servidor: corrigir já, com prioridade sobre os itens de cálculo.** ✅ Decidido e **implementado em 2026-11-29** (fora do Reversa, a pedido do usuário). → **correção 23** (ver `permissions.md`, seção 5).
7. **Exportador Revit: incluir nas specs.** ✅ Decidido. Spec curta pelo Redator: o que é extraído, unidades (o Revit trabalha internamente em pés) e a correspondência família → perfil. Motivo: a geometria entra no modelo, então um erro ali vira um erro de cálculo. → **correção 24** (documentação).
