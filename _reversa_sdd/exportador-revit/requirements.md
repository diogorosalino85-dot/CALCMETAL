# Exportador Revit → CalcMetal

> Unit `exportador-revit` · Reversa (Redator) · 2026-11-30 · unit enxuta (sem `tasks.md`) · correção 24
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

A unit leva a geometria estrutural de um modelo Revit para o JSON de modelo do CalcMetal, pela API do Revit (não por IFC: o IFC perde eixo, perfil e conectividade). 🟢

São duas partes:
- **Extração** (`ferramentas/revit_extrair.py`, 147 linhas): roda dentro do Revit (pyRevit, IronPython ou CPython). Lê as peças selecionadas, os pilares e as peças de quadro estrutural em volta, e chama o conversor. 🟢
- **Conversão** (`ferramentas/revit_calcmetal.py`, 300 linhas): Python puro, sem Revit, testado em `tests/test_revit_calcmetal.py`. Transforma peças em nós e barras do CalcMetal. 🟢

Entrada pelo botão pyRevit "Exportar CalcMetal" da extensão do usuário (fora do projeto) ou pelo agente pyRevit (`exportar(doc, ids, caminho)`). Saída: arquivo JSON, em geral em `exemplos/importados/`. 🟢

Motivo da spec: a geometria entra direto no cálculo, então um erro aqui vira um erro de cálculo (domain.md, decisão 7). 🟢

## Responsabilidades

- Ler peças de quadro estrutural e pilares selecionados: linha (pontas), tipo estrutural, perfil do tipo e extensão real da seção. 🟢
- Converter unidades internas do Revit (pés) para mm na extração e para m no JSON. 🟢
- Unir pontas próximas em nós e partir barras nos nós intermediários. 🟢
- Agrupar pares de cantoneiras na mesma linha em perfil composto 2LF ou 2L. 🟢
- Rotular contraventamentos e fixar flambagem entre os próprios nós. 🟢
- Detectar apoios (pilares não exportados) e travamentos laterais (peças de quadro não exportadas). 🟢
- Gerar avisos sobre tudo que o usuário precisa completar no CalcMetal. 🟢

## Regras de Negócio

### Unidades e eixos
- RN-REV-01: o Revit trabalha em pés; `FT = 304.8` converte pé → mm na extração (pontos, parâmetros de comprimento, caixas). O conversor trabalha em mm e grava nós em m com 5 casas. 🟢 `revit_extrair.py:23-32`, `revit_calcmetal.py:236`
- RN-REV-02: eixos locais iguais aos do CalcMetal (`elemento.eixos_locais`, sem beta): `x = p1→p2`; `y = Zg × x` normalizado; barra vertical (`|x_z| > 0.9999`) usa `y = Yg`; `z = x × y`. 🟢 `revit_calcmetal.py:45-56`

### Extração (`revit_extrair.coletar`)
- RN-REV-03: só entram `FamilyInstance` das categorias Quadro Estrutural e Pilares Estruturais com `LocationCurve` ou `LocationPoint`; o resto é contado como ignorado. 🟢 `revit_extrair.py:103-118`
- RN-REV-04: pilar com `LocationPoint` vira linha vertical do `Min.Z` ao `Max.Z` da caixa envolvente, no ponto de locação. 🟢 `revit_extrair.py:87-90`
- RN-REV-05: tipo da peça pelo `StructuralType`: `Brace` → `contraventamento`; `Column` → `pilar`; demais → `viga`. 🟢 `revit_extrair.py:94-100`
- RN-REV-06: apoios = **todos** os pilares estruturais do documento não selecionados, pela caixa envolvente (planta x, y e `ztopo`). 🟢 `revit_extrair.py:119-126`
- RN-REV-07: travas = **todas** as peças de quadro estrutural não selecionadas cuja família não contém `CONCRETO`. Não filtra por terça nem por material aço. 🟢 código · 🟡 intenção `revit_extrair.py:127-135` (ver Q-03)

### Perfil (família → nome do CalcMetal)
- RN-REV-08: família do tipo (maiúsculas) decide o perfil: `ENRIJECIDO-UE` → `Ue [Altura, Largura, Comprimento da aba, t]`; `SIMPLES-U` → `U [Altura, Largura, t]`; `CANTONEIRA` com `b` e `t` → `L [b, t]`; `TUBULARRETANGULAR` → `TR [Altura, Largura, t]`. `t` = `Espessura nominal da parede`, senão `Espessura da parede do projeto`. 🟢 `revit_extrair.py:35-48`
- RN-REV-09: nome = família + dimensões em mm com até 2 casas sem zeros à direita (`U 75x40x2`, `Ue 75x40x12x2`, `L 30x2`, `TR 100x50x3`). Outras famílias: nome do tipo; `W200X26.6` / `HP...` → `W 200 X 26.6`; sem nome → `DEFINIR`. 🟢 `revit_calcmetal.py:60-82`
- RN-REV-10: o nome **não** é validado contra `secoes.por_nome` e não gera aviso; um nome desconhecido só falha no CalcMetal. 🟢 (ver Q-01)
- RN-REV-11: U/Ue recebem `beta = 90` quando a extensão real da seção na direção `y` local é mais próxima da altura `h` que a extensão em `z` (alma na horizontal). Demais perfis simples: `beta = 0`. 🟢 `revit_calcmetal.py:178-185`

### Nós e barras
- RN-REV-12: pontas a até `tol` (padrão 20 mm) viram o mesmo nó (o primeiro ponto registrado fica). Peça com as duas pontas no mesmo nó: aviso "comprimento nulo - ignorada". 🟢 `revit_calcmetal.py:86-96,196-198`
- RN-REV-13: barra partida em cada nó que fica no seu interior: distância à linha ≤ `tol` e a mais de `tol` das pontas. 🟢 `revit_calcmetal.py:99-110,203-210`
- RN-REV-14: ids sequenciais (nós e barras a partir de 1). Cada barra guarda `revit` = lista dos ids das peças de origem. 🟢 `revit_calcmetal.py:236,255,264`

### Cantoneiras compostas
- RN-REV-15: duas cantoneiras (família `L`) com as mesmas pontas (em qualquer sentido, tolerância `tol`) viram uma barra. Só o primeiro par encontrado; uma terceira fica isolada. As dimensões vêm da primeira peça. 🟢 `revit_calcmetal.py:131-150`
- RN-REV-16: lado a lado no eixo local (`y` ou `z`) de maior largura total. `2LF` (de frente) quando o centroide de cada peça está mais longe do meio do par que o centro da sua caixa; senão `2L`. `e = largura total - 2b`; o sufixo ` e<e>` só sai se `e > 0.5` mm. `beta = 0` se o eixo for `y`, `90` se `z`. 🟢 `revit_calcmetal.py:153-177`

### Contraventamentos
- RN-REV-17: `contraventamento` → `lib_i = lib_f = 'rotula'` e `flambagem = {Kz: 1, Kt: 1}`. Motivo: `verificar.comprimentos_travados` segue barras alinhadas até 25° e uma diagonal rasa de ponta herdaria o banzo inteiro como Lz. `viga` e `pilar` saem contínuos. 🟢 `revit_calcmetal.py:258-263`

### Apoios
- RN-REV-18: para cada pilar, candidato = nó dentro da planta do pilar (± `tol`) e a até `tol_apoio` (padrão 60 mm) do topo; fica o mais próximo do eixo do pilar. Um nó por pilar. 🟢 `revit_calcmetal.py:212-221`
- RN-REV-19: o primeiro nó apoiado é `articulado`. Os demais são deslizantes, `[1,1,1,0,0,0]` com a translação livre em X ou Y global, conforme a componente horizontal dominante da **primeira** barra que chega ao nó. Com `apoio='articulado'` todos são articulados. 🟢 código · 🟡 critério (ver Q-02) `revit_calcmetal.py:237-249`
- RN-REV-20: sem nenhum apoio: aviso "Nenhum apoio encontrado". 🟢 `revit_calcmetal.py:222-223`

### Travamentos laterais
- RN-REV-21: uma trava a até `tol_trava` (padrão 150 mm) de uma barra marca como `travado` a **ponta da barra** mais próxima do ponto de menor distância, não o ponto de cruzamento. 🟢 código · 🟡 efeito (ver Q-03) `revit_calcmetal.py:225-232`

### Avisos e saída
- RN-REV-22: grupos de barras conectadas sem nenhum nó apoiado: aviso com a quantidade e até 6 ids Revit do primeiro grupo. 🟢 `revit_calcmetal.py:266-280`
- RN-REV-23: perfis compostos `2L*`: aviso pedindo `a` em `flambagem` (sem `a`, contam como 2 barras isoladas na compressão). 🟢 `revit_calcmetal.py:281-284`
- RN-REV-24: aviso fixo "Cargas e acoes NAO exportadas". O modelo sai com cargas e ações vazias, `peso_proprio = 'PP'`, `gerar_combinacoes = True` e `material_padrao` só se `aco` for passado. 🟢 `revit_calcmetal.py:285-291`

## Requisitos Não Funcionais

| Tipo | Requisito | Evidência | Confiança |
|------|-----------|-----------|-----------|
| Portabilidade | Conversor compatível com IronPython 2 e CPython 3 (`from __future__ import division`, `io.open`, sem f-strings) | `revit_calcmetal.py:26,294-300` | 🟢 |
| Testabilidade | Conversor sem dependência do Revit | `tests/test_revit_calcmetal.py` | 🟢 |
| Desempenho | União de nós e partição O(n²) sobre os pontos; adequado para treliças de dezenas de peças | `revit_calcmetal.py:91-96,206` | 🟡 |
| Recarga | O botão pyRevit recarrega os módulos a cada clique | memória `revit-exportador` | 🟡 |

## Critérios de Aceitação

```gherkin
Dado uma treliça plana com banzos U 75x40x2 contínuos e 5 diagonais/montantes em pares de L 30x2 de frente
Quando converter(pecas, apoios) for chamado
Então saem 6 nós e 9 barras
E os 5 pares viram "2LF 30x30x2 e11" rotulados com flambagem {Kz: 1, Kt: 1}
E os banzos saem com beta 90
E o 1º apoio é "articulado" e o 2º é [0, 1, 1, 0, 0, 0]
```
🟢 `test_trelica_nos_partir_e_pares`

```gherkin
Dado o modelo exportado da treliça acima
Quando for carregado e analisado no CalcMetal
Então a análise roda e as reações verticais são positivas
```
🟢 `test_modelo_exportado_calcula`

```gherkin
Dado uma terça não exportada que cruza o banzo superior a até 150 mm
Quando converter for chamado
Então exatamente um nó fica travado, no x do cruzamento
```
🟢 `test_travamento_por_terca`

```gherkin
Dado peças sem nenhum pilar por baixo
Quando converter for chamado
Então avisos_importacao contém "sem apoio"
```
🟢 `test_grupo_sem_apoio_avisa`

```gherkin
Dado um tipo de família U cujo parâmetro "Altura" não existe
Quando exportar for chamado
Então a exportação falha com TypeError, sem aviso legível
```
🔴 sem teste (ver Q-01)

## Prioridade (MoSCoW)

| Requisito | Prioridade |
|-----------|------------|
| RN-REV-01 a 05, 08, 09, 12 a 17 (geometria, perfis, nós, contraventamentos) | Must |
| RN-REV-18 a 21 (apoios e travamentos) | Should: o usuário pode corrigir no CalcMetal |
| RN-REV-22 a 24 (avisos) | Should |
| Validação de perfil (Q-01) | Could |
