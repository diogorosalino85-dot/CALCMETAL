# Interface web do CalcMetal, Tarefas de Reimplementação

> Unit `interface-web` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Ordem sugerida: base → modelo ao vivo → edição → cálculo → recursos de apoio → correções decididas.

## Base

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-01 | `index.html` + `app.css` com painéis laterais redimensionáveis, abas e canvas; scripts na ordem `unidades → app → cad → camadas → vinculos → memoria_vento → relatorio → vento → paineis → calculadora → ferramentas` | `index.html:215-225` | página abre sem erro no console no navegador e no pywebview | 🟢 |
| T-02 | `unidades.js`: kN/kgf, m/cm, funções diretas e inversas, `fmtS`, `vUN` | `unidades.js` | 1 kN exibe 101,97 kgf; `iF(F(x)) == x` | 🟢 |
| T-03 | `api(url, corpo)` com a regra de erro (`ok === false` sem `texto`) | `app.js:25-31` | erro do motor chega com `texto` ao chamador | 🟢 |
| T-04 | `normalizar` e `carregarModelo` | `app.js:35, 60-82` | modelo `{}` carrega sem exceção; câmera XZ em modelo plano | 🟢 |
| T-05 | Ciclo de vida `iniciar` e `localStorage` | `app.js:2137-2177` | sem `/api/vivo`, abre `portico_galpao.json`; abas e larguras restauradas | 🟢 |

## Modelo ao vivo

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-06 | `publicarVivo` com debounce 400 ms e trava `VIVO_APLICANDO` | `app.js:84-95` | 10 edições em 1 s geram 1 POST | 🟢 |
| T-07 | `consultarVivo` a cada 1,2 s: ignora eco `ui`, adota outra origem se diferente, `calcular: true` recalcula, erros silenciosos | `app.js:96-109` | edição pelo MCP aparece na tela em ≤ 1,2 s com a mensagem | 🟢 |
| T-08 | `alterado()`: `DESATUALIZADO`, publicar, reagendar prévias | `app.js:110-117` | após editar com resultado, a tela marca "desatualizado" | 🟢 |

## Edição

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-09 | Tabelas editáveis de nós e barras, `APOIOS`, filtro e "só seleção" | `app.js:23, 227-300, 1669` | filtro `3, 10-20` mostra só esses ids | 🟢 |
| T-10 | Linha de comando `def`, repetição com Enter/espaço, tabela de comandos e apelidos | `cad.js` | `L` inicia BARRA; Enter vazio repete | 🟢 |
| T-11 | `lerPonto` (absoluto, `u,v`, `@`, polar, distância) e plano de trabalho `auto` | `cad.js:42-58, 146-171` | `@2<90` no plano XZ a partir da origem dá (0,0,2) | 🟢 |
| T-12 | Snaps na ordem nó → interseção → meio → sobre barra → livre | `cad.js:68-112` | cursor a 5 px de um nó e de um meio pega o nó | 🟢 |
| T-13 | Topologia: `noEm`, `conectarNo`, `dividirBarraEm` com repartição de cargas, `barraConectada`, `novaBarra`, `limparOrfaos` | `cad.js:183-249` | cenários "nó divide barra" e "barra duplicada" de `requirements.md` passam | 🟢 |
| T-14 | Desfazer/refazer por instantâneo, máx. 150 | `cad.js:173-180` | 151 operações: a 1ª sai da pilha | 🟢 |
| T-15 | Mouse, teclado e atalhos | `cad.js:1108-1190`, `app.js` | tabela de atalhos do `design.md` funciona | 🟢 |
| T-16 | Escolha de barras para o campo de carga | `cad.js:784-820` | Enter grava os ids no campo; Esc não altera | 🟢 |
| T-17 | Vinculação: paleta, `rotularNo`, β, travamento, desenho; patch de `renderSelecao` | `vinculos.js` | nó com pilar e 2 vigas: vigas rotuladas, pilar contínuo | 🟢 |
| T-18 | Camadas: cadastro, `Geral`, visibilidade, bloqueio, cores | `camadas.js` | barra oculta some da tela e continua no cálculo | 🟢 |
| T-19 | Painéis de carga: criação, editor, prévia com `seq` | `paineis.js` | 3 nós → painel com área na lista | 🟢 |
| T-20 | Ações e combinações: categorias, 3 modos de `gerar_combinacoes`, `_tipo`, desativação | `app.js:19-20`, `renderCombos` | modo `'ELS'` mostra ELU do usuário + ELS automáticas | 🟢 |

## Cálculo e resultados

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-21 | `calcular()`, mensagens de erro e sucesso | `app.js:1486-1577` | erro do motor mostra `erro` e `texto` | 🟢 |
| T-22 | Seletor de combinação, `carregarDiag`, modos de vista, escala log | `app.js` | deformada + envoltória troca para 1ª ELS | 🟢 |
| T-23 | Otimizar perfis e troca de perfil | `app.js` | após otimizar, Ctrl+Z volta os perfis anteriores | 🟢 |
| T-24 | Relatório com 11 seções, `LIM_ALERTA`, saídas e rota `relatorio_temp` no pywebview | `relatorio.js` | no pywebview o relatório abre no navegador padrão | 🟢 |

## Recursos de apoio

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-25 | Vento: prévia, memória (ilustrada/texto), assistente nos modos `barras` e `paineis` | `app.js:536-555`, `vento.js`, `memoria_vento.js` | "Aplicar ao modelo" grava `M.vento` e a prévia mostra os casos | 🟢 |
| T-26 | Calculadora de capacidade | `calculadora.js` | `@1,5` em vão 6 m gera 3 travamentos internos | 🟢 |
| T-27 | Ferramentas: ligações, soldadas automáticas (exige `RES.ok`), lista, DXF, recarregar | `ferramentas.js` | soldadas sem cálculo pede para calcular | 🟢 |
| T-28 | Localizar com truncamento em 5 000 | `app.js:835-883` | `n29` seleciona e destaca o nó por 2,5 s | 🟢 |
| T-29 | Automação pela hash e `CAD.autoteste` | `app.js:2151-2176` | `#cmds=B|0,0,0|@2<90|` cria a barra | 🟢 |
| T-30 | Importar `.lsf` (recentes) e aviso de importação | `app.js:1263, 1703` | modelo importado fica como `importados/<nome>.json (não salvo)` | 🟢 |
| T-31 | Navegador e editor de perfis | `app.js` (`carregarPerfis`) | perfil salvo aparece na `datalist` | 🟡 |

## Correções decididas (2026-11-29)

| # | Tarefa | Origem | Critério de pronto | Confiança |
|---|---|---|---|---|
| T-C1 | Separar carga de modelo externo (`/api/vivo`) de abertura de arquivo: o externo empilha e não zera as pilhas | `app.js:60-109`, `cad.js:1106` | alteração do Claude seguida de Ctrl+Z volta ao modelo anterior | 🟢 decisão |
| T-C2 | `id` só leitura; excluir nó com confirmação e limpeza em cascata; validação de referências por linha | `app.js:227-300` | excluir nó com 2 barras remove as barras e suas cargas; não sobra referência quebrada | 🟢 decisão |
| T-C3 | `salvarEstado()` nas tabelas, editor de combinações e editor JSON | `app.js` | edição na tabela desfeita por Ctrl+Z | 🟢 decisão |
| T-C4 | Constante única de 1 mm para `TOL` e `TOL_INT` | `cad.js:13` | nós a 0,5 mm viram um só | 🟢 decisão |
| T-C5 | Número sequencial em `calcular()` | `app.js:1486` | F5 duplo: só a última resposta é aplicada | 🟢 decisão |
| T-C6 | Aviso de V0 pela faixa do estado na memória do vento e no relatório | `vento.js`, `memoria_vento.js`, `relatorio.js` | relatório de modelo com `vento.assistente.uf` traz o aviso | 🟢 decisão |
