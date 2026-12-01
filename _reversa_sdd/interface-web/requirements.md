# Interface web do CalcMetal, Requisitos

> Unit `interface-web` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `web/index.html`, `web/app.css`, `web/*.js` (11 scripts), `_reversa_sdd/code-analysis.md` (módulo `interface-web`), `_reversa_sdd/data-dictionary.md` (seção Interface web)

## Visão geral

Interface de página única, em JavaScript puro, para montar, calcular e revisar estruturas metálicas de perfis formados a frio. É servida pelo `servidor.py` e aberta no navegador ou na janela do `janela.py` (pywebview). O motor de cálculo roda só no servidor. A interface edita o modelo no mesmo formato JSON do arquivo, envia o modelo inteiro a cada pedido e mostra os resultados. 🟢

## Responsabilidades

- Editar o modelo: tabelas de nós e barras, editor CAD com linha de comando, vinculação, camadas, painéis de carga, ações e combinações. 🟢
- Sincronizar o modelo ao vivo com o Claude (MCP) por `/api/vivo`. 🟢
- Pedir cálculo, mostrar aproveitamento, diagramas, deformada e o relatório. 🟢
- Ferramentas: otimização e troca de perfil, calculadora de capacidade, ligações, ligações soldadas automáticas, lista de material, DXF, geradores de galpão e treliça, importação `.lsf`. 🟢
- Vento: prévia das cargas, memória de cálculo e assistente. 🟢
- Converter unidades só na exibição (kN/kgf, m/cm). O modelo fica sempre em kN e m. 🟢

## Requisitos Funcionais

| ID | Requisito | Prioridade | Confiança |
|---|---|---|---|
| RF-IW-01 | Ao abrir, adotar o modelo de `GET /api/vivo?desde=-1`. Sem modelo, abrir `exemplos/portico_galpao.json`. Em erro, modelo vazio. | Must | 🟢 |
| RF-IW-02 | `normalizar` o modelo ao carregar: listas e objetos ausentes viram vazios, `peso_proprio = 'PP'`, `gerar_combinacoes = true` se não houver `combinacoes`. | Must | 🟢 |
| RF-IW-03 | Publicar o modelo em `POST /api/vivo` 400 ms após cada mudança (debounce), com `origem: 'ui'`. | Must | 🟢 |
| RF-IW-04 | Consultar `/api/vivo?desde=<versão>` a cada 1,2 s e adotar o modelo vindo de outra origem quando diferente. Com `calcular: true`, recalcular. | Must | 🟢 |
| RF-IW-05 | Tabelas editáveis de nós (id, x, y, z, apoio) e barras (id, ni, nf, perfil, camada, β, rótulas), com filtro por id/texto e "só seleção". | Must | 🟢 |
| RF-IW-06 | Editor CAD com linha de comando, apelidos estilo AutoCAD e entrada de coordenadas absoluta, relativa (`@`) e polar (`<`). | Must | 🟢 |
| RF-IW-07 | Snaps com prioridade: nó, interseção, meio, sobre barra, ponto livre (grade e ORTO depois). | Should | 🟢 |
| RF-IW-08 | Topologia automática: nó em barra divide a barra e reparte as cargas; barra nova não duplica nem atravessa nós sem dividir. | Must | 🟢 |
| RF-IW-09 | Desfazer e refazer por instantâneo JSON, até 150 estados. | Must | 🟢 |
| RF-IW-10 | Vinculação: apoios, rótula no nó (uma barra contínua, a mais vertical), travamento lateral, giro de β. | Must | 🟢 |
| RF-IW-11 | Camadas só de edição e visualização. Barras ocultas ou bloqueadas continuam no cálculo. | Should | 🟢 |
| RF-IW-12 | Painéis de carga a partir de 3+ nós selecionados, com prévia em `/api/paineis`. | Should | 🟢 |
| RF-IW-13 | Vento: prévia (`/api/cargas_vento`), memória ilustrada e texto, assistente (`/api/vento_assistente`) que grava `M.vento`. | Should | 🟢 |
| RF-IW-14 | Calcular (`/api/calcular`), seletor de combinação (envoltória ELU, ELU, ELS, casos) e modos de vista (modelo, sólido 3D, aproveitamento, diagramas, deformada). | Must | 🟢 |
| RF-IW-15 | Relatório gerado no navegador com 11 seções; saída em aba, tela cheia, PDF, `.html` e `.txt`. No pywebview, via `/api/relatorio_temp`. | Must | 🟢 |
| RF-IW-16 | Otimizar perfis e trocar perfil de uma barra, com `salvarEstado` antes e recálculo depois. | Should | 🟢 |
| RF-IW-17 | Calculadora de capacidade de perfil isolado, com curva carga × vão de 0,5 a 12 m. | Could | 🟢 |
| RF-IW-18 | Menu Ferramentas: ligações, ligações soldadas automáticas (exige cálculo), lista de material, DXF, recarregar motor. | Should | 🟢 |
| RF-IW-19 | Localizar barra ou nó por id, lista ou faixa (até 5 000 ids), com centralização e destaque de 2,5 s. | Could | 🟢 |
| RF-IW-20 | Automação pela hash da URL (`arq`, `un`, `cmds`, `calc`, `relatorio`, `autoteste` e outros). | Could | 🟢 |
| RF-IW-21 | Persistir preferências de tela em `localStorage` (unidades, larguras, abas, painéis ocultos, calculadora). | Could | 🟢 |
| RF-IW-22 | Importar projeto `.lsf` (lista de recentes do mCalcLSF) e mostrar `avisos_importacao`. | Could | 🟢 |

## Correções decididas pelo usuário (2026-11-29), ainda não implementadas

| ID | Requisito | Prioridade | Confiança |
|---|---|---|---|
| RF-IW-C1 | Modelo vindo de `/api/vivo` (Claude/MCP) empilha o estado anterior e **não** zera as pilhas de desfazer. Abrir arquivo, modelo novo, importar ou aplicar JSON inteiro continuam zerando. | Must | 🟢 decisão |
| RF-IW-C2 | Campo `id` de nós e barras só leitura na tabela. Excluir nó pede confirmação e remove barras ligadas, cargas nodais, cargas dessas barras e referências em painéis. Validar referências a cada edição e marcar a linha com erro. | Must | 🟢 decisão |
| RF-IW-C3 | Tabelas, editor de combinações e editor JSON chamam `salvarEstado()` antes de alterar. | Should | 🟢 decisão |
| RF-IW-C4 | Tolerância de nó coincidente única de 1 mm (`TOL` e `TOL_INT`), igual ao MCP. | Should | 🟢 decisão |
| RF-IW-C5 | `calcular()` ganha número sequencial; resposta mais antiga que o último pedido é descartada. | Should | 🟢 decisão |
| RF-IW-C6 | Aviso "V0 adotado pela faixa do estado, conferir no mapa" também na memória do vento e no relatório. | Should | 🟢 decisão |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência | Confiança |
|---|---|---|---|
| Portabilidade | Sem dependências externas, sem bundler, sem framework. Canvas 2D e SVG em texto. | `index.html:215-225` | 🟢 |
| Compatibilidade | Funciona no navegador e no pywebview. No pywebview não há pop-up: relatório vai por `/api/relatorio_temp`. | `relatorio.js` | 🟢 |
| Responsividade | Prévias com debounce (300 a 450 ms) e descarte de respostas antigas por número de sequência. | `COMBOS_SEQ`, `PAIN.seq`, `VENTO_G.seq`, `AV.seq`, `CALC.seq` | 🟢 |
| Rede | Sem tempo limite nem nova tentativa em `api()`. | `app.js:25-31` | 🟢 |
| Idioma | Comandos e mensagens em português; apelidos em inglês imitam o AutoCAD. | `cad.js` | 🟢 |
| Segurança | Escape de HTML (`esc`) nos nomes vindos do modelo. Modelo local: risco baixo. | `app.js` | 🟡 |
| Testabilidade | Sem testes automatizados de JavaScript; só autoteste embutido (`#autoteste`). | `CAD.autoteste` | 🟢 |

## Critérios de Aceitação

```gherkin
Cenário: abrir com modelo ao vivo
  Dado que /api/vivo tem um modelo publicado pelo Claude
  Quando a interface carrega
  Então adota esse modelo e não abre portico_galpao.json

Cenário: abrir sem servidor de modelo
  Dado que GET /api/vivo falha
  Quando a interface carrega
  Então começa com modelo vazio, sem travar

Cenário: modelo atualizado pelo Claude
  Dado VIVO_V = 5
  Quando /api/vivo devolve versão 6 com origem 'mcp' e modelo diferente
  Então a interface carrega o modelo, mantém a câmera e mostra "Modelo atualizado pelo Claude"

Cenário: eco da própria interface
  Quando /api/vivo devolve versão nova com origem 'ui'
  Então só VIVO_V é atualizado e o modelo não é recarregado

Cenário: nó sobre barra divide a barra
  Dada a barra 1 de (0,0,0) a (4,0,0) com carga distribuída sem trecho
  Quando o comando NO cria o nó em (2,0,0)
  Então a barra 1 vai até (2,0,0), uma barra nova vai de (2,0,0) a (4,0,0)
  E a carga passa a citar as duas barras

Cenário: barra duplicada
  Dada a barra entre os nós 1 e 2
  Quando o comando BARRA liga o nó 2 ao nó 1
  Então nenhuma barra nova é criada

Cenário: entrada polar relativa
  Dado o último ponto (0,0,0) no plano XZ
  Quando o usuário digita "@2<90"
  Então o ponto é (0,0,2)

Cenário: desfazer comando CAD
  Quando o usuário apaga uma barra e tecla Ctrl+Z
  Então a barra volta

Cenário: desfazer após alteração do Claude (comportamento atual, defeito)
  Dado que o Claude alterou o modelo por /api/vivo
  Quando o usuário tecla Ctrl+Z
  Então nada é desfeito, porque CAD.aoCarregar zerou a pilha
  # Corrigir conforme RF-IW-C1

Cenário: calcular com erro do motor
  Quando /api/calcular devolve ok=false com texto
  Então a aba Resultados mostra o erro e o texto do motor

Cenário: deformada com envoltória
  Dado o seletor em "Envoltória ELU"
  Quando o modo muda para Deformada
  Então o seletor passa para a 1ª combinação ELS

Cenário: ligações soldadas sem cálculo
  Dado RES ausente ou RES.ok falso
  Quando o usuário pede ligações soldadas automáticas
  Então a interface pede para calcular antes e não chama /api/ligacoes_auto

Cenário: localizar faixa grande
  Quando o usuário busca "b1-10000"
  Então só os primeiros 5 000 ids (b1 a b5000) entram na busca, sem aviso
  # 🟢 app.js:883, o laço para em ids.length < 5000
```

## Prioridade (MoSCoW)

| Funcionalidade | MoSCoW | Justificativa |
|---|---|---|
| Carregar, normalizar, editar tabelas, calcular, resultados | Must | caminho crítico de todo uso |
| Modelo ao vivo | Must | integração com o Claude/MCP, usada a cada edição |
| Editor CAD, topologia, desfazer | Must | principal forma de modelar |
| Relatório | Must | entrega da memória de cálculo |
| Vinculação, painéis, vento, otimização, ferramentas | Should | importantes, com alternativa manual (JSON, MCP) |
| Calculadora, localizar, automação por hash, localStorage | Could | conveniência |

## Rastreabilidade de Código

| Arquivo | Função / trecho | Cobertura |
|---|---|---|
| `web/index.html:215-225` | ordem de carga dos scripts | 🟢 |
| `web/app.js:5-12, 25-31, 35, 60-117` | estado, `api`, `normalizar`, `carregarModelo`, modelo ao vivo, `alterado` | 🟢 |
| `web/app.js:227-300, 1669` | tabelas e filtro | 🟢 |
| `web/app.js:1486-1577` | cálculo e resultados | 🟢 |
| `web/app.js:835-869, 2137-2177` | localizar, ciclo de vida, hash | 🟢 |
| `web/cad.js` | editor CAD, snaps, topologia, desfazer, mouse/teclado | 🟢 |
| `web/vinculos.js`, `web/camadas.js`, `web/paineis.js` | vinculação, camadas, painéis | 🟢 |
| `web/vento.js`, `web/memoria_vento.js` | assistente e memória do vento | 🟢 |
| `web/relatorio.js`, `web/calculadora.js`, `web/ferramentas.js`, `web/unidades.js` | relatório, calculadora, ferramentas, unidades | 🟢 |
