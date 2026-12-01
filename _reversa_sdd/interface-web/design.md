# Interface web do CalcMetal, Design Técnico

> Unit `interface-web` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Arquitetura

```
Navegador ou pywebview (janela.py)
   │
   ├─ index.html ── scripts clássicos, ordem fixa (contrato implícito):
   │    unidades → app → cad → camadas → vinculos → memoria_vento
   │    → relatorio → vento → paineis → calculadora → ferramentas
   │
   ├─ estado global (variáveis de app.js e cad.js)
   │
   └─ api(url, corpo) ── HTTP JSON ──► servidor.py (motor de cálculo)
                         POST {modelo: M} inteiro a cada pedido
```

- 🟢 JavaScript puro, sem módulos ES, sem bundler, sem dependências. Desenho em canvas 2D. Relatório e memória do vento em SVG gerado como texto.
- 🟢 Extensão por *monkey patch*: `vinculos.js:265` substitui `renderSelecao` (cartão "Vinculação"); `ferramentas.js:283` registra ações em `window.ACOES_EXTRA`.
- 🟢 `M` tem o formato do arquivo JSON, em kN e m. `UN` converte só na exibição.

## Estado global 🟢 `app.js:5-12`, `cad.js:5-12`

| Variável | Conteúdo |
|---|---|
| `M` | modelo atual |
| `ARQ` | arquivo atual, relativo a `exemplos/` |
| `RES` | resposta de `/api/calcular` |
| `DIAG` | resposta de `/api/resultado` da combinação exibida |
| `DESATUALIZADO` | modelo mudou depois do último cálculo |
| `SEL` | `{tipo: 'barra'\|'no'\|'painel', id}` |
| `ACOS` | aços de `/api/acos` |
| `cam` | câmera: `yaw`, `pitch`, escala `s`, `px/py`, centro `c` |
| `CAD` | ver tabela abaixo |
| `VIVO_V`, `VIVO_APLICANDO` | versão ao vivo e trava contra eco |
| `VENTO_G`, `PAIN`, `AV`, `CALC`, `REL`, `PERFIS`, `TROCA`, `COMBOS` | caches de prévias e painéis |

### Estado `CAD` 🟢 `cad.js:5`

| Campo | Padrão | Descrição |
|---|---|---|
| `selB`, `selN` | `Set` vazio | seleção de barras e nós |
| `orto`, `osnap`, `grade`, `passo` | false, true, true, false | F8, F3, F7, F9 |
| `esp` | 1,0 m | espaçamento da grade |
| `plano` | `{modo: 'auto', nivel: null}` | plano de trabalho |
| `cmd`, `ultimoCmd` | null | comando ativo e último |
| `pilhaDesf`, `pilhaRef` | `[]` | instantâneos JSON, máx. 150 |
| `perfilAtual` | null | perfil das próximas barras |
| `medidas` | `[]` | cotas temporárias do DIST |
| `ferramenta` | null | ferramenta da paleta de vinculação |
| `escolha` | null | escolha de barras para o campo de uma carga |

## Cliente HTTP 🟢 `app.js:25-31`

- `api(url)` → GET; `api(url, corpo)` → POST JSON.
- Lança `Error(j.erro)` só se `j.ok === false` **e** não há `texto`. Assim `/api/calcular` entrega erro + texto do motor juntos.
- Sem tempo limite, sem nova tentativa. O chamador trata a exceção, quase sempre com `status(msg, 'erro')`.

## Rotas consumidas 🟢

| Rota | Método | Chamador |
|---|---|---|
| `/api/vivo` | GET `?desde=` / POST | `consultarVivo`, `publicarVivo`, `iniciar` |
| `/api/arquivos`, `/api/modelo?arq=` | GET | `acaoAbrir`, `iniciar` |
| `/api/salvar` | POST | `acaoSalvar` |
| `/api/lsf_recentes`, `/api/importar_lsf` | GET / POST | `acaoImportar` |
| `/api/acos`, `/api/perfis`, `/api/familias` | GET | `iniciar`, `carregarPerfis` |
| `/api/perfil`, `/api/perfil_previa`, `/api/perfil_salvar`, `/api/perfil_excluir` | GET / POST | navegador e editor de perfis |
| `/api/geometrias` | POST | modo sólido, calculadora |
| `/api/calcular`, `/api/resultado` | POST | `calcular`, `carregarDiag`, relatório |
| `/api/combinacoes` | POST | `renderCombos` |
| `/api/otimizar`, `/api/trocar_perfil` | POST | `otimizarPerfis`, `buscarTroca` |
| `/api/cargas_vento`, `/api/vento_assistente` | POST | prévia, memória, assistente |
| `/api/paineis` | POST | `atualizarPaineis` |
| `/api/capacidade` | POST | calculadora |
| `/api/ligacao`, `/api/ligacoes_auto`, `/api/lista_material`, `/api/dxf`, `/api/recarregar` | POST | Ferramentas |
| `/api/gerar` | POST | geradores |
| `/api/relatorio_temp` + GET `/relatorio_temp` | POST / GET | relatório e memória no pywebview |

- 🟢 `/api/relatorio_salvar` existe no servidor (`servidor.py:816`) e não é chamado pela interface.
- 🟢 `/api/ligacoes_auto` não envia o modelo: usa o último cálculo do servidor. A interface exige `RES.ok` antes (`ferramentas.js:148`).

## Ciclo de vida 🟢 `app.js:2137-2177`

1. `ligar()`: eventos; restaura abas, painéis e larguras do `localStorage`.
2. Perfis e aços em paralelo.
3. `GET /api/vivo?desde=-1`: com modelo, adota; sem modelo, abre `exemplos/portico_galpao.json`; erro, modelo vazio.
4. Automação pela hash da URL.
5. `setInterval(consultarVivo, 1200)`, ativo desde a carga do script (`app.js:109`).

## `carregarModelo(m, arq)` 🟢 `app.js:60-82`

1. `normalizar(m)` (`app.js:35`):

| Campo | Ausente vira |
|---|---|
| `nos`, `barras`, `cargas_barras`, `cargas_nodais` | `[]` |
| `acoes`, `analise` | `{}` |
| `peso_proprio` | `'PP'` |
| `gerar_combinacoes` | `true`, só se também não houver `combinacoes` |

2. Zera `RES`, `DIAG`, `SEL`. `CAD.aoCarregar` **zera `pilhaDesf` e `pilhaRef`** (`cad.js:1106`).
3. Reagenda prévias de painéis e vento; redesenha.
4. Câmera: todos os nós com o mesmo `y` → vista XZ (`yaw = pitch = 0`); senão perspectiva padrão.
5. Com `M.avisos_importacao`, mostra o aviso.
6. `publicarVivo()`.

## Modelo ao vivo 🟢 `app.js:84-117`

```
publicarVivo():  debounce 400 ms
   se VIVO_APLICANDO: não publica
   POST /api/vivo {modelo: M, origem: 'ui', arq: ARQ} → VIVO_V = resposta.versao

consultarVivo(): a cada 1,2 s
   r = GET /api/vivo?desde=VIVO_V
   se r.versao <= VIVO_V ou sem r.origem: nada
   se r.origem == 'ui': VIVO_V = r.versao
   senão, se JSON.stringify(r.modelo) != JSON.stringify(M):
       salvarEstado(); carregarModelo(r.modelo)   ← aoCarregar apaga o que salvarEstado empilhou
       mantém câmera se antigo e novo têm nós
       status "Modelo atualizado pelo Claude"
   se r.calcular: calcular()
   erros: engolidos em silêncio

alterado(redesenhar):
   DESATUALIZADO = !!RES; publicarVivo(); reagenda painéis e vento;
   atualiza contadores e casos
```

🔴 O Ctrl+Z não desfaz a alteração do Claude. Correção decidida: RF-IW-C1.

## Desfazer e refazer 🟢 `cad.js:173-180`

- Instantâneo `JSON.stringify(M)`, pilha máx. 150, nova operação limpa o refazer.
- `restaurar` limpa seleção, redesenha, chama `alterado()`.
- Usam `salvarEstado`: comandos CAD, vinculação, otimização, troca de perfil, criação de painel, apagar combinações.
- 🟡 Não usam: tabelas (`app.js:227`), editor de combinações, editor JSON. Correção decidida: RF-IW-C3.

## Tabelas 🟢 `app.js:227-300`

- `tabela(cols, linhas, onChange, onDel, onSel)`: `input` ou `select` por coluna; `change` grava e chama `alterado`.
- Nós: id, x, y, z (unidade da interface), apoio.
- Barras: id, ni, nf, perfil (`datalist`), camada, β, rótula i e f.
- Filtro `3, 10-20` ou texto, e "só seleção" (`filtrarTabelas`, `app.js:1669`).
- 🔴 Mudar `id` não atualiza referências; excluir nó não remove barras. Correção decidida: RF-IW-C2.

### Apoios `APOIOS` 🟢 `app.js:23`

| Nome | [ux, uy, uz, rx, ry, rz] |
|---|---|
| `livre` | 0,0,0,0,0,0 |
| `engaste` | 1,1,1,1,1,1 |
| `articulado` | 1,1,1,0,0,0 |
| `rolete_z` | 0,0,1,0,0,0 |
| `personalizado` | qualquer outro vetor, só exibição |

### Categorias de ação 🟢 `app.js:19-20`

- Permanentes: `metalica`, `pre_moldada`, `industrializados`, `moldada_local`, `industrializados_adicoes`, `geral`, `agrupadas`, `indireta`.
- Variáveis: `uso_residencial`, `uso_comercial`, `deposito`, `cobertura`, `vento`, `temperatura`, `temperatura_equipamentos`, `truncada`, `passarela`, `viga_rolamento`, `ponte_rolante_pilares`.
- Caso novo: PP → permanente/`metalica`; demais → variável/`uso_comercial`.

## Editor CAD (`cad.js`) 🟢

### Linha de comando

`def(nomes, fábrica, descrição)` registra comando e apelidos. Enter ou espaço com linha vazia repete o último comando. Tecla fora de campo vai para a linha de comando.

| Comando | Apelidos | Função |
|---|---|---|
| BARRA | B, L, LINHA, LINE | barras em sequência; `F`/`C` fecha, `D`/`U` desfaz trecho; 1º botão direito recomeça, 2º termina |
| NO | N, NÓ, PONTO, PO | cria nó, divide a barra sob o ponto |
| APAGAR | E, DEL, ERASE | apaga a seleção |
| MOVER / COPIAR | M, MOVE / CO, CP, COPY | base → destino; COPIAR repete até Enter |
| ESPELHAR | MI, MIRROR | eixo no plano; pergunta se apaga originais |
| MATRIZ | MA, AR, ARRAY | N cópias, deslocamento constante |
| DIVIDIR | DIV, DIVIDE | partes iguais (padrão 2) |
| PERFIL | P | perfil da seleção e das próximas barras |
| APOIO | AP | E/A/R/L |
| ROTULA | RT, RÓTULA | I/F/A/N (padrão A) |
| CARGA | CA | caso (padrão SC), q global (padrão 0,0,−1) |
| ESTICAR / APARAR | EX, ES, EXTEND / TR, APA, TRIM | limites = barras |
| COTA | CT, COT, DIM | grava em `M.cotas` |
| CAMADA | CM, LAYER, LA | com seleção move; sem, define atual; `O`/`M` oculta/mostra |
| PLANO | PL, UCS | plano de trabalho |
| GRADE | GR, GRID | espaçamento |
| ZOOM, DESFAZER, REFAZER | Z / U, UNDO / RE, REDO | |
| DIST | DI, MEDIR, ME | mede, várias seguidas; Esc apaga |
| LISTA | LI, LIST | propriedades da seleção |
| TODOS | ALL | seleciona tudo |
| AJUDA | ?, HELP | lista de comandos |
| GIRAR | GI, BETA | soma ângulo a β ou `=ângulo` (padrão 90) |
| ROTULANO | RN | rótula no nó |
| TRAVAR | TL, TRAV | travamento lateral no nó |

### Entrada de coordenadas `lerPonto` 🟢 `cad.js:146-171`

| Forma | Significado |
|---|---|
| `x,y,z` | absoluto |
| `u,v` | no plano atual; 3ª coordenada = nível do plano |
| `@dx,dy,dz` / `@du,dv` | relativo ao último ponto |
| `d<ângulo` / `@d<ângulo` | polar no plano, graus a partir de u |
| número só | distância na direção do cursor |

Valores na unidade da interface → m por `UN.iL`, arredondados a 1e-6.

### Plano de trabalho 🟢 `cad.js:42-58`

`auto`: YZ, XZ ou XY pela componente dominante da direção de vista. Nível: último ponto do comando; senão o valor comum dos nós (modelo plano); senão 0.

### Snaps `calcularCursor` 🟢 `cad.js:68-112`

Com OSNAP, em ordem:
1. nó visível a ≤ 11 px;
2. interseção de barras (segmentos a < 1 mm, `TOL_INT = 1e-3`);
3. meio de barra a ≤ 11 px;
4. ponto sobre barra a ≤ 7 px (ignorado com ORTO e ponto anterior);
5. ponto livre no plano; PASSO e ORTO aplicados depois.

O nó arrastado é ignorado (`ignorarNo`).

### Topologia 🟢 `cad.js:183-249`

- `TOL = 1e-4` m para nó coincidente. 🟡 MCP usa 1e-3; correção RF-IW-C4.
- `noEm(p)`: reusa nó a ≤ TOL ou cria e chama `conectarNo`, que divide toda barra cujo trecho interno passa pelo ponto.
- `dividirBarraEm(b, nid)`: original vira 1º trecho; id novo vira 2º; liberação final vai para o 2º.
  - distribuída sem trecho → cita as duas barras;
  - distribuída em trecho `a..b` → repartida;
  - concentrada além do ponto → 2º trecho com `a` recalculado;
  - carga móvel → novo id inserido na sequência do caminho.
- `barraConectada(pa, pb)`: cria a barra dividida em todos os nós existentes sobre ela.
- `novaBarra`: não duplica entre os mesmos nós (qualquer sentido); camada atual; perfil = `perfilAtual` → perfil da última barra → `Ue 200 x 75 x 25 x 2.65`.
- `limparOrfaos`: remove nós sem barras, exceto com apoio ou carga nodal.

### Mouse e teclado 🟢 `cad.js:1108-1190`, `app.js`, `vinculos.js`

| Entrada | Ação |
|---|---|
| direito arrastado, Shift + meio | girar |
| meio arrastado | mover vista |
| roda | zoom |
| duplo clique do meio | enquadrar |
| direito sem arrasto | Enter, ou menu de contexto em nó/barra |
| janela esq→dir / dir→esq | dentro / cruzando |
| clique / Shift / Ctrl | seleciona / remove / alterna |
| arrastar grip azul | move nó |
| F3, F7, F8, F9 | OSNAP, GRADE, ORTO, PASSO |
| Ctrl+Z / Ctrl+Y | desfaz / refaz |
| Ctrl+A | barras editáveis |
| Delete | apaga |
| Esc | cancela comando, ou limpa seleção e medidas |
| Ctrl+S, F5, Ctrl+F | salvar, calcular, localizar |
| Ctrl+B / Ctrl+Shift+B | painel esquerdo / direito |
| `[` / `]` | β das barras selecionadas −90° / +90° |

### Escolha de barras para cargas 🟢 `cad.js:784-820`

Foco no campo "barra(s)" entra em escolha no desenho: clique alterna, janela soma, Shift remove, Enter ou direito confirma, Esc cancela.

## Vinculação (`vinculos.js`) 🟢

- Paleta: engaste, articulado, rolete, livre, rótula no nó, travamento lateral, girar ±90°. Com seleção do tipo certo aplica nela; sem seleção vira ferramenta de clique.
- `rotularNo(nid)`: rotula todas as barras do nó menos uma, a mais vertical (maior |Δz|/L), empate pelo menor id. Nó com < 2 barras é ignorado.
- β normalizado em [0, 360); β = 0 remove o campo.
- Travamento: `no.travado = true`. No motor, Lz, Lt e Lb das barras contínuas passam a ser medidos entre nós travados.
- Desenho: círculo vazado na ponta rotulada, triângulo laranja no nó travado, seção 2D e β no meio da barra.

## Camadas (`camadas.js`) 🟢

- `M.camadas = [{nome, cor, visivel, bloqueada}]`, `M.camada_atual`, `barra.camada` (ausente = `Geral`).
- `Geral` sempre existe. Camada citada e não cadastrada é criada. Nome comparado sem caixa. 10 cores em rodízio.
- Não afeta o cálculo. Nó visível/editável: sem barras, ou usado por barra visível/editável. Snap e seleção só no visível/editável.

## Painéis de carga (`paineis.js`) 🟢

- Criação com ≥ 3 nós: `{id: max+1, nome: '', nos: ordenados, receptoras: null, cargas: [{caso: 1º não PP ou 'G', valor: 0, direcao: 'Z', area: 'real'}]}`.
- `receptoras`: `null` | `{camada}` | `{barras: [...]}`.
- Prévia `POST /api/paineis` 300 ms após mudança, com descarte por `PAIN.seq`.

## Vento 🟢

- Prévia (`app.js:536-555`): com `M.vento`, `POST /api/cargas_vento` 400 ms após mudança. Casos de vento entram no seletor; setas desenhadas. 404 → aviso para reabrir `abrir_interface.bat`.
- Memória (`abrirMemoriaVento`): ilustrada (`memoria_vento.js`) e texto; copiar, `.txt`, `.html`, imprimir. Sem `memoria` na resposta, usa a do último cálculo.
- Assistente (`vento.js`): `POST /api/vento_assistente {modelo sem vento, cfg}` 350 ms após cada resposta.
  - modo `barras`: parede e telhado esq./dir., detecção automática editável;
  - modo `paineis`: papel de cada painel (automático, parede, telhado, nenhum).
  - "Aplicar ao modelo" grava `M.vento = cfg`.
- Campos gravados: `vento.assistente {uf, topografia, theta_talude, d_talude, z_talude, aberturas, b, h, z, barras_manuais}`, `vento.modo` (`paineis` se houver painéis, senão `barras`), `vento.papeis`.
- 🟡 `AV_UF`: faixa de V0 por estado das isopletas da NBR 6123:1988; adota o maior valor; o código pede conferência. 🔴 Ver Q-01.

## Cálculo e resultados 🟢 `app.js:1486-1577`

- `calcular()`: `POST /api/calcular {modelo}`.
  - erro: `erro` + `texto` na aba Resultados;
  - sucesso: `RES`; seletor de combinações; relatório; "n OK, n não passam · peso"; modo `aproveitamento`; `carregarDiag`.
  - 🟡 Sem número sequencial; F5 e `calcular: true` ao vivo podem sobrepor. Correção RF-IW-C5.
- Seletor: `__ENV_ELU__`, grupos ELU, ELS, casos.
- `deformada` + envoltória → 1ª combinação ELS.
- `carregarDiag`: `POST /api/resultado {nome, n: 21}`.
- Modos: Modelo, Sólido 3D (`/api/geometrias`), Aproveitamento, Diagramas (My, Mz, N, Vz, Vy, T), Deformada. Escala log de −2 a 2.
- Otimizar: `confirm()`, `POST /api/otimizar {modelo, por_barra: false}`, copia só `secao`, `salvarEstado`, mostra trocas, rodadas, peso antes/depois, recalcula.
- Troca de perfil: `POST /api/trocar_perfil {barra, filtro, so_meus, h_max, b_max}`; aplicar troca e recalcula; guarda uso antes/depois.
- Combinações: `POST /api/combinacoes {modelo}`.

| `gerar_combinacoes` | Efeito |
|---|---|
| `true` | todas automáticas; desmarcadas vão para `combinacoes_desativadas` |
| `'ELS'` | ELU do usuário + ELS automáticas |
| `false` | só as do usuário |

Fator vazio ou 0 remove o caso. `_tipo` de combinação do usuário: `ELU`, `ELS_rara`, `ELS_freq`, `ELS_qp` (padrão `ELU`).

## Relatório (`relatorio.js`) 🟢

- Fontes: `RES.relatorio`, `RES.dim`, envoltória (`/api/resultado __ENV_ELU__`).
- Seções: 1 Resumo; 2 Aproveitamento por barra; 3 O que governa; 4 Consumo de aço por perfil; 5 Propriedades dos perfis; 6 Ações, combinações e análise; 7 Envoltória ELU; 8 Deslocamentos (ELS); 9 Detalhamento por barra; 10 Lista de material; 11 Tirantes e cargas móveis.
- `LIM_ALERTA = 0.85`: 0,85 < uso ≤ 1 é alerta. Uso = max(taxa ELU, taxa ELS).
- Saídas: aba, tela cheia, PDF (impressão), `.html`, `.txt` (`RES.texto`). No pywebview: `POST /api/relatorio_temp` e abre no navegador padrão.

## Calculadora (`calculadora.js`) 🟢

- Entradas: vão; vínculo (biapoiada, biengastada, apoio + engaste, balanço); carga (q, P, compressão, tração, N + q, q + N); travamentos; γ (padrão 1,4); peso próprio; flecha L/250.
- Travamentos: `1,5; 3`, `a cada 1,5` ou `@1,5`, `2x` ou `2 trav`.
- `POST /api/capacidade` 450 ms após mudança, descarte por `CALC.seq`. Curva de 0,5 a 12 m, passo 0,5. Comparação entre perfis.
- Unidade própria (kN/kgf), separada de `UN`. `localStorage['cm_calc']`.

## Ferramentas (`ferramentas.js`) 🟢

- Ligações (parafusos, solda, placa de base): pré-preenche `N`, `Ntr`, `Ncomp`, `V` da barra selecionada pela envoltória ELU.
- Ligações soldadas das treliças: exige `RES.ok`; eletrodo, perna `w` (vazia = automática), escopo, padronizar, gussets por nó e espessura (gravados no modelo), "sugerir nós".
- Lista de material; DXF (mm/m, camadas por perfil ou camada, vista auto/3D/XZ, textos, números de nós, cor pela taxa); recarregar motor.

## Unidades (`unidades.js`) 🟢

- Força kN ou kgf (1 kgf = 9,80665 N); comprimento m ou cm. q = F/L, M = F·L, p = F/L².
- Diretas `F, L, Q, M, P`: interno → exibido. Inversas `iF, iL, ...`: exibido → interno.
- kgf e cm tiram 2 casas. `fmtS`: ≥1000 → 0 casas; ≥100 → 1; ≥1 → 2; ≥0,01 → 3; senão 3 significativos. `vUN`: `toPrecision(10)`.

## Localizar 🟢 `app.js:835-883`

- `150`/`b150` barra, `n29` nó, `b10,12,15`, `b10-15`.
- Faixa truncada em 5 000 ids, sem aviso (`app.js:883`).
- Seleciona, centraliza (só aproxima), destaca 2,5 s. Avisa ids inexistentes e barras em camada oculta.

## Automação pela hash 🟢 `app.js:2151-2176`

`#arq=…`, `un=kgf,cm`, `aba_esq=…`, `vento[&uf=RS]`, `gerador=trelica&forma=…&tipo=…`, `vazio`, `vista=xz`, `cmds=B|0,0,0|@2<90|`, `autoteste`, `calc` (com `comp`, `comb`, `modo`, `sel`, `aba`), `relatorio` (substitui a página pelo relatório).

## Diálogos 🟡

`modal()` próprio para formulários. `confirm()` e `alert()` nativos em otimizar perfis, apagar e substituir combinações: no pywebview bloqueiam a janela até a resposta.

## Persistência local 🟢

| Chave | Conteúdo |
|---|---|
| `calcmetal.unidades` | `{forca, comp}` |
| `calcmetal.largura.<lado>` | largura do painel |
| `cm_aba_esq`, `cm_aba_dir` | aba aberta |
| `cm_oculto_esquerda`, `cm_oculto_direita` | painel oculto |
| `cm_recolher_ao_calcular` | `'1'` ou vazio |
| `cm_subaba` | sub-aba do painel Modelo (padrão `barras`) |
| `cm_calc` | parâmetros da calculadora |

## Campos do modelo mantidos pela interface 🟢

| Campo | Tipo | Padrão | Uso |
|---|---|---|---|
| `camadas` | `[{nome, cor, visivel, bloqueada}]` | `[{Geral, #475467, true, false}]` | só edição e vista |
| `camada_atual` | str | `Geral` | camada das barras novas |
| `barra.camada` | str | ausente = `Geral` | |
| `cotas` | `[{a, b, d}]` | — | `a`/`b` = `{no}` ou `{p: [x,y,z]}` |
| `combinacoes_desativadas` | lista de chaves | ausente | automáticas desmarcadas |
| `no.travado` | bool | ausente | travamento lateral |
| `barra.beta` | graus [0, 360) | ausente = 0 | giro da seção |
| `paineis[]` | ver Painéis | — | |
| `vento.*` | ver Vento | — | |
| `avisos_importacao` | lista | — | aviso após importar `.lsf` |

## Decisões de design

| Decisão | Motivo | Confiança |
|---|---|---|
| Motor só no servidor; modelo inteiro a cada pedido | uma única implementação do cálculo (Python) para interface, CLI e MCP | 🟢 |
| `M` no formato do arquivo, kN e m | salvar e publicar ao vivo sem conversão | 🟢 |
| Scripts globais em ordem fixa, sem bundler | abrir sem build, servir arquivos estáticos | 🟡 |
| Desfazer por instantâneo JSON completo | simples e sempre consistente; custo aceitável até 150 estados | 🟡 |
| Comandos estilo AutoCAD | usuário vem do CAD | 🟡 |
