# Servidor HTTP Local e Janela Própria, Design Técnico

> Unit `servidor-http` · Reversa (Redator) · 2026-11-30 · unit enxuta (sem `tasks.md`)
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Arquitetura

```
navegador / pywebview ──HTTP──┐
                              ├─► Manipulador (ThreadingHTTPServer, 127.0.0.1:8765..8784)
servidor MCP (urllib) ──HTTP──┘        │ _recusa → 403
                                       │ rota → api_* → calcmetal.*, calcular, perfil
                                       │ estado: ESTADO (último cálculo), VIVO (modelo ao vivo)
                                       ▼
                      web/ (estáticos)   exemplos/ (modelos)   .servidor_url
```

Uma thread por requisição. Estado global no módulo; sem banco, sem sessão por cliente. 🟢

## Constantes 🟢 `servidor.py:8-27,651-655`

| Nome | Valor |
|---|---|
| `RAIZ` | pasta de `servidor.py` |
| `WEB` | `<RAIZ>/web` |
| `PASTA_MODELOS` | `<RAIZ>/exemplos` |
| `PORTA` | 8765 (tenta 20 portas) |
| `ARQ_URL` | `<RAIZ>/.servidor_url` |
| `LSF_MRU` | `%APPDATA%\Stabile64\Lsf1\Lsf.mru` |
| `MAX_RELATORIO` | 30 × 1024 × 1024 caracteres |
| `CSP_RELATORIO` | `sandbox allow-scripts allow-modals allow-popups allow-downloads; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-src 'none'` |
| `TIPOS_MIME` | `.html`, `.js`, `.css` (utf-8), `.svg`, `.png`, `.ico` |
| `GRUPOS` | Formados a frio, Compostos (2 perfis), Tubos e caixas, Laminados W/HP, Laminados europeus, Soldados, U e cantoneiras laminados, Barras |

## Estado global 🟢 `servidor.py:21-26,55-59`

| Nome | Conteúdo | Protegido por |
|---|---|---|
| `ESTADO` | `{res, m}` + `relatorio_html` (criado no primeiro POST do relatório) | `TRAVA` só na leitura de `res` em algumas rotas |
| `VIVO` | `{versao: 0, modelo: None, origem: '', arq: None, calcular: False}` | `TRAVA` |
| `_LISTA` | lista de perfis em cache | — (zerada na recarga) |
| `_SEC_TROCA` | nome → `Secao` ou `None` | — (zerada na recarga e ao salvar/excluir perfil) |
| `_ARQS_MOTOR` | último mtime registrado | `TRAVA_MOTOR` |

## Pipeline da requisição 🟢 `servidor.py:686-900`

### GET
1. `_recusa(post=False)`: Host fora de `{127.0.0.1:P, localhost:P}` → 403.
2. Rota `/api/*` conhecida → `_json({ok: true, ...})`.
3. `/relatorio_temp` → HTML com CSP, `nosniff`, `no-store`.
4. Senão: estático de `web/` (`/` → `index.html`), prefixo com `os.sep`; fora ou inexistente → 404.
5. Exceção → `_erro` (HTTP 200, `ok: false`).

### POST
1. `_recusa(post=True)`: Host; Origin (ausente ou própria origem); `Sec-Fetch-Site ≠ cross-site`; `Content-Type` começa por `application/json`. Falha → 403.
2. Lê `Content-Length` bytes; `json.loads` (vazio → `{}`).
3. Rotas de cálculo chamam `recarregar_motor()` antes (RN-SRV-30).
4. Despacho por `if u.path == ...` encadeado; rota desconhecida → 404.
5. Exceção → `_erro` (HTTP 200).

## Rotas GET 🟢 `servidor.py:726-768`

| Rota | Parâmetros | Resposta (`ok: true` +) |
|---|---|---|
| `/api/vivo` | `desde` (int, padrão −1) | `{versao}` ou `{versao, modelo, origem, arq, calcular}` |
| `/api/arquivos` | — | `{arquivos: [caminhos relativos com /]}` |
| `/api/modelo` | `arq` | `{modelo}` (utf-8-sig, via `_dentro`) |
| `/api/perfil` | `nome` | `{nome, tipo, fonte, props, peso, svg}` (`api_perfil`) |
| `/api/perfis` | — | `{nomes, itens, grupos}` |
| `/api/familias` | — | `{familias: [{id, rotulo, campos, ri}], meus}` |
| `/api/lsf_recentes` | — | `{arquivos}` (só os que existem) |
| `/api/acos` | — | `{acos}` (tabela `ACOS`) |
| `/relatorio_temp` | — | HTML (não JSON) |
| outro | — | estático ou 404 |

## Rotas POST 🟢 `servidor.py:783-898`

| Rota | Corpo | Função | Recarrega motor | Usa `ESTADO` |
|---|---|---|---|---|
| `/api/recarregar` | — | `recarregar_motor(forcar=True)` → `{recarregou}` | forçado | zera |
| `/api/calcular` | `{modelo}` | `api_calcular` | sim | grava |
| `/api/vivo` | `{modelo?, versao_base?, arq?, origem?, calcular?}` | RN-SRV-23/24 | — | — |
| `/api/resultado` | `{nome, n=21}` | `api_resultado` | **não** | lê |
| `/api/paineis` | `{modelo}` | `api_paineis` | sim | — |
| `/api/cargas_vento` | `{modelo}` | `api_cargas_vento` | sim | — |
| `/api/ligacao` | `{tipo, params}` | `api_ligacao` → `ligacoes.calcular` | sim | — |
| `/api/ligacoes_auto` | `{opcoes}` | `api_ligacoes_auto` | **não** | lê |
| `/api/lista_material` | `{modelo, opcoes}` | `api_lista_material` | sim | lê (solda) |
| `/api/dxf` | `{modelo, opcoes}` | `api_dxf` | sim | lê (taxas) |
| `/api/capacidade` | parâmetros da calculadora | `api_capacidade` | sim | — |
| `/api/otimizar` | `{modelo, por_barra, barras, limite=1.0}` | `api_otimizar` | sim | — |
| `/api/trocar_perfil` | `{barra, filtro='mesmo_tipo', so_meus, h_max, b_max}` | `api_trocar` | **não** | lê |
| `/api/salvar` | `{arq, modelo}` | grava em `exemplos/` → `{arq}` | — | — |
| `/api/importar_lsf` | `{caminho}` | `_caminho_lsf` + `ferramentas/importar_lsf.importar` → `{modelo, avisos}` | — | — |
| `/api/combinacoes` | `{modelo}` | `api_combinacoes` | — | — |
| `/api/vento_assistente` | `{modelo, cfg}` | `api_vento_assistente` | sim | — |
| `/api/geometrias` | `{nomes}` (≤ 500) | `S.por_nome` → `{geometrias: {nome: {geo, yc, zc} ou {erro}}}` | — | — |
| `/api/perfil_previa` | `{nome?, familia, dims, ri?}` | `S.construir` sem gravar | — | — |
| `/api/perfil_salvar` | idem | `S.salvar_perfil_usuario` → `{nome}`; limpa caches | — | — |
| `/api/perfil_excluir` | `{nome}` | `S.excluir_perfil_usuario`; limpa caches | — | — |
| `/api/gerar` | `{tipo: galpao/trelica, params}` | `geradores.*` → `{modelo}` | — | — |
| `/api/relatorio_temp` | `{html}` (str ≤ 30 MB) | guarda em `ESTADO.relatorio_html` | — | grava |
| `/api/relatorio_salvar` | `{arq}` | grava `res.texto` em `exemplos/` | — | lê |

## Funções de API 🟢

### `api_calcular(modelo)` `servidor.py:286-338`
1. `de_dict(modelo)` → `calcular.executar(m, descricao[:60])`. Erro → `{ok: false, erro, texto}`.
2. Sob `TRAVA`: `ESTADO.res, ESTADO.m = r, m`.
3. Por barra (`dim`): `razao`, `verif`, `comb`, `x`, `norma`, `perfil`, `por_verif`, `por_verif_comb`, `sd_verif`, `els {razao, tipo, L_lim, desloc, comb, limite}`, `det` (NcRd, modo_c, chi, lam0, Ne, NtRd, VzRd, VyRd, MzRd, menor MyRd entre os Cb e seu modo, Nl, Ndist, comp, L, Ly, Lz, Lt, Lb, modo_Mz, `MyRd_cb [[Cb, MRd, modo]]`). Barra com erro → `{erro, perfil, norma}`.
4. Resposta: `lista_material` (parcial), `moveis`, `tirantes_inativos`, `texto`, `avisos`, `info2`, `peso_total`, `n_ok`, `n_falha`, `dim`, `eixos` (R 3×3 por barra), `combinacoes [{nome, tipo: ELU/ELS/caso}]`, `reacoes_env`, `vento {q, Vk, S2, S3, classe, theta}` ou `null`, `relatorio` (`dados_relatorio`).

### `dados_relatorio(m, r)` `servidor.py:341-370`
`secoes {nome: tipo, fonte, A, Iy, Iz, J, Cw, Wy, Wz, ry, rz, kg_m}` (kg/m = massa da seção ou A·7850), `barras [{id, ni, nf, perfil, material, L, kg}]`, `casos [{nome, natureza, categoria}]` (peso próprio sem ação = permanente/metálica), `combinacoes [{nome, tipo, fatores}]`, `envoltoria`, `reacoes`, `flechas {barra: {f, comb}}`, `desloc_max {no, d, comb}`, `segunda_ordem` (padrão ligada), `n_elu`, `n_els`, `vento_dados`, `vento_texto`.

### `api_resultado(nome, n=21)` `servidor.py:373-397`
Sem cálculo → `ValueError('Calcule o modelo primeiro')`. `nome = '__ENV_ELU__'` → mín/máx ponto a ponto sobre as combinações ELU. Senão um caso ou combinação: esforços em n pontos por barra, deslocamentos e reações.

### `api_trocar(barra, filtro, so_meus, h_max, b_max, max_ok=8, tempo=20.0)` `servidor.py:422-487`
1. Sem cálculo → `ValueError('Calcule o modelo primeiro')`; barra ausente → `ValueError('Barra N nao existe no ultimo calculo')`.
2. Candidatos: grupo do perfil atual (ou "Meus perfis" se `so_meus`). `mesmo_tipo` exige também o mesmo `tipo` de seção; `todos` libera o grupo. Filtros `h_max`/`b_max` em mm (`_dims_mm`).
3. Ordena do mais leve ao mais pesado (kg/m). `_secao_cand` usa `_SEC_TROCA` (perfil que não constrói → `None`, pulado).
4. Pré-filtro (RN-SRV-35); > 1 → pula sem verificar.
5. `verificar_barra(..., sec=s)` sobre os pontos ELU/ELS atuais; `ok` = ELU ≤ 1 e ELS ≤ 1.
6. Para em 8 aprovados ou 20 s. Resposta: `barra`, `atual {nome, kg_m, razao, verif, els}`, `confiavel`, `candidatos [{nome, kg_m, h, b, razao, verif, comb, els, ok, norma}]`, `total`, `nao_avaliados`, `tempo_esgotado`.

### `api_otimizar(modelo, por_barra, barras, limite)` `servidor.py:271-283`
`otimizar.otimizar(m, lista_perfis(), limite, por_barra, barras)`; copia o modelo, troca `secao` das barras; `peso_antes`/`peso_depois` kN → kg (× 1000/9,80665). Não toca `ESTADO`.

### `api_capacidade(c)` `servidor.py:539-577`
Parâmetros e padrões: ver `data-dictionary.md`, "Parâmetros de `/api/capacidade`". L fora de (0, 100] → `ValueError('Comprimento L deve estar entre 0 e 100 m')`. Cargas fixas sempre em kN (`unidade` só muda a memória). Perfil principal com memória + até 5 de comparação. Curva: `Lmin` 0,5, `Lmax` 12, `passo` 0,5; se passar de 200 pontos o passo aumenta. Travamentos enviados como fração de L.

### `api_vento_assistente(modelo, cfg)` `servidor.py:174-225`
1. `cfg.modo == 'paineis'` → `_vento_paineis` (sem painéis → `pendente`; papel automático pela normal).
2. Sem barras → `ValueError('O modelo nao tem barras.')`.
3. `vento.identificar_barras` → barras de parede e telhado, b e h; valores do usuário têm prioridade.
4. Sem pilares no modelo e sem h/z informados → `pendente` (pergunta 5). h ≤ 0 → `pendente`.
5. S1: `vale` 0,9; `talude` = `s1_talude(z, d, θ)` arredondado a 3 casas; `plano` 1,0.
6. Sem parede nem telhado → `ValueError('Nenhuma barra de parede ou telhado identificada para receber vento.')`.
7. Devolve cfg completada, `info` (q, Vk, S1, S2, S3, classe, z, θ, a, b, h, Linf, Cpe), casos com cargas por barra, detecção, avisos e memória.

### Demais 🟢
| Função | Comportamento |
|---|---|
| `api_combinacoes` | recria o modelo com `gerar_combinacoes = True` e sem desativações; marca `ativa` por `acoes.chave` |
| `api_paineis` | modelo sem vento nem combinações; erro em um painel não derruba os outros |
| `api_cargas_vento` | refaz com vento; devolve só cargas dos casos gerados (exclui casos do usuário, de painéis e o PP) |
| `api_ligacoes_auto` | sem cálculo → `ValueError('Calcule o modelo primeiro (as soldas usam a envoltoria ELU)')`; E70XX, `t_gusset` 3 mm, padronizar; + texto + CSV (`;`, decimal vírgula) |
| `api_lista_material` | padrões: barra 6 m, serra 3 mm, perda 0 %, sobra mínima 300 mm, unir banzos, encaixe `eixo`, folga 0; solda só com cálculo (senão `aviso_solda`); + texto, CSV e CSV do plano |
| `api_dxf` | escala 1000, textos sim, nós não, `por` perfil, vista auto; `taxas` = máx(ELU, ELS) do último cálculo |
| `api_perfil` | por nome ou `Secao` pronta: tipo, fonte, propriedades, peso e SVG |

## Recarga do motor 🟢 `servidor.py:62-97`

```
recarregar_motor(forcar):
  com TRAVA_MOTOR:
    t = _mtime_motor()
    se _ARQS_MOTOR is None: _ARQS_MOTOR = t; devolve False
    se não forcar e t <= _ARQS_MOTOR: devolve False
    apaga sys.modules['calcmetal*']
    reimporta secoes (S), geradores, arquivo.de_dict, verificar; importlib.reload(calcular, perfil)
    _LISTA = None; _SEC_TROCA.clear(); ESTADO.res = ESTADO.m = None
    _ARQS_MOTOR = t; devolve True
```

## Proteção (correção 23) 🟢 `servidor.py:690-711`

```
_recusa(post):
  Host ∉ {127.0.0.1:P, localhost:P}            → 'Host nao permitido'
  se GET: ok
  Origin presente e ∉ {http://127.0.0.1:P, http://localhost:P}  → 'Origem nao permitida'
  Sec-Fetch-Site == 'cross-site'               → 'Requisicao de outro site'
  Content-Type não começa por application/json → 'Content-Type deve ser application/json'
```
Comparações em minúsculas, sem espaços; Origin sem `/` final. O cliente MCP (sem Origin) precisa enviar `Content-Type: application/json` em todo POST. 🟢 Testes: `tests/test_servidor_seguranca.py`.

## Decisões de Design

| Decisão | Motivo | Evidência |
|---|---|---|
| `http.server` da biblioteca padrão, sem framework | instalação mínima, uso local | imports | 🟢 |
| Erro como HTTP 200 + `ok: false` | a interface trata um único formato | `servidor.py:719-721` | 🟢 |
| Estado global único (`ESTADO`) | um usuário, uma janela | `servidor.py:21` | 🟡 |
| `.servidor_url` como descoberta | porta variável (8765 ocupada na máquina do usuário) | `servidor.py:921-925` | 🟢 |
| Sem `SO_REUSEADDR` no Windows | evitar duas instâncias na mesma porta | `servidor.py:902-905` | 🟢 |
| Relatório em sandbox em vez de escapar o HTML | escapar mostraria o código em vez do relatório | `permissions.md` §5 | 🟢 |
| Recarga do motor por mtime | editar cálculo sem fechar a interface | `servidor.py:62-97` | 🟢 |

## Dependências

| Depende de | Para |
|---|---|
| `calcmetal.arquivo`, `secoes`, `geradores`, `verificar`, `otimizar`, `capacidade`, `vento`, `paineis`, `ligacoes`, `detalhamento`, `lista_material`, `dxf`, `acoes`, `materiais` | motor |
| `calcular.py`, `perfil.py` | cálculo completo e ficha do perfil |
| `ferramentas/importar_lsf.py` | importação do mCalcLSF |
| `numpy` | `_num` |
| `pywebview` (só `janela.py`) | janela própria |

| Usado por | Como |
|---|---|
| `web/app.js` | todas as rotas |
| `mcp_calcmetal.py` | lê `.servidor_url`; `GET`/`POST /api/vivo` |
| `abrir_interface.bat`, `abrir_no_navegador.bat` | lançadores |
