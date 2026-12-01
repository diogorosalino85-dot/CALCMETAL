# Servidor MCP do CalcMetal, Design Técnico

> Unit `mcp` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Arquitetura

```
Claude (Code/Desktop)
   │ stdio, JSON-RPC 2.0 (1 mensagem por linha)
   ▼
mcp_calcmetal.py ── main → tratar → FERRAMENTAS[nome][4](arguments)
   │        │
   │        ├─ import local: calcmetal.* , calcular   (motor, recarregável)
   │        └─ import servidor as SV: recarregar_motor, api_otimizar, lista_perfis
   │
   ├─ HTTP 127.0.0.1 (URL lida de .servidor_url) ──► servidor.py /api/vivo ◄── interface web
   └─ disco: exemplos/ (abrir, salvar, _claude_atual.json)
```

🟢 Um processo por cliente MCP, de vida longa, sem threads. O estado fica em `ESTADO` (módulo). 🟢

## Constantes 🟢 `mcp_calcmetal.py:16-27`

| Nome | Valor | Uso |
|---|---|---|
| `RAIZ` | pasta do script | base dos caminhos |
| `PASTA` | `<raiz>/exemplos` | única pasta de leitura e escrita |
| `ARQ_URL` | `<raiz>/.servidor_url` | URL do servidor HTTP |
| `ARQ_LOCAL` | `exemplos/_claude_atual.json` | cópia a cada `publicar` |
| `TOL` | `1e-3` m | nó coincidente, por coordenada |
| `_OUT` | `sys.stdout` original | canal do protocolo |
| `_MANTER` | `object()` sentinela | `publicar` sem trocar `arq` |
| `ROT` | inicio, fim, ambas, nenhuma | rótulas |
| `REMOVIVEIS` | beta, funcao, limite_flecha, camada, so_tracao, flambagem, lib_i, lib_f | `editar_barras.remover` |

## Estado do processo 🟢

| Campo | Tipo | Descrição |
|---|---|---|
| `ESTADO.modelo` | dict \| None | último modelo lido ou publicado (formato do `.json`) |
| `ESTADO.arq` | str \| None | caminho relativo a `exemplos/`; `None` = sem nome |
| `ESTADO.versao` | int \| None | versão do `/api/vivo` lida ou publicada; `None` após conflito |

## Laço principal 🟢 `mcp_calcmetal.py:910-938`

1. `_motor_atual()` (marca o mtime de referência; erro → stderr).
2. `stdin` e `_OUT` reabertos como `TextIOWrapper` UTF-8 (`newline='\n'`).
3. Para cada linha: `strip`; vazia → pula; `json.loads` falha → pula.
4. `tratar(msg)`:
   - sem exceção: com `id` → `{jsonrpc, id, result}`; sem `id` → nada;
   - exceção: com `id` → `{jsonrpc, id, error: {code: -32601 se KeyError senão -32603, message}}`; sem `id` → nada.
5. Escreve `json.dumps(resp, ensure_ascii=False, default=_numpy_ok) + '\n'` e `flush`.

## `tratar(msg)` 🟢 `mcp_calcmetal.py:876-907`

| Método | Ação |
|---|---|
| `initialize` | `{protocolVersion: params.protocolVersion or '2024-11-05', capabilities: {tools: {}}, serverInfo: {name: 'calcmetal', version: '1.0'}, instructions: INSTRUCOES}` |
| `ping` | `{}` |
| `tools/list` | `{tools: _ferramentas_json()}` |
| `tools/call` | ver abaixo |
| outro sem `id` | `None` (notificação) |
| outro com `id` | `KeyError('metodo nao suportado: ...')` |

`tools/call`:
```
f = POR_NOME.get(name)  ; None → KeyError (vira -32601, fora do try interno)
try:
    if _motor_atual(): stderr "[calcmetal] motor recarregado ..."
    for tentativa in 0..2:
        try: out = f[4](arguments or {}); break
        except Conflito: if tentativa == 2: raise
    return {content:[{type:'text', text: json.dumps(out, indent=1, default=_numpy_ok)}], isError:false}
except Exception as e:
    stderr traceback
    return {content:[{type:'text', text:'Erro: '+str(e)}], isError:true}
```

## Tabela de ferramentas 🟢 `mcp_calcmetal.py:741-845`

`FERRAMENTAS` = lista de tuplas `(nome, descrição, properties, required, função)`. `_ferramentas_json` gera `{name, description, inputSchema: {type: object, properties, required?}}`. `POR_NOME = {nome: tupla}`.

Esquemas reutilizados: `S_ID` (array de inteiros), `PONTO` (inteiro ou `[x,y,z]`), `APOIO` (texto ou lista de 6 de 0/1), `FLAMB` (objeto livre com Ly, Lz, Lt, Lb, Ky, Kz, Kt, Cb, Ct_An, An0_Ag, a, ligacao).

| Grupo | Ferramenta | Função | Publica? | Observação |
|---|---|---|---|---|
| Leitura | `estado` | `t_estado` | não | `_resumo` + `interface_aberta` |
| | `ler_modelo` | `t_ler_modelo` | não | `completo` ou filtro por ids |
| Modelo | `novo_modelo` | `t_novo_modelo` | `arq=None`, sem validar | |
| | `definir_modelo` | `t_definir_modelo` | valida | substitui tudo |
| | `atualizar_campos` | `t_atualizar_campos` | valida | recusa `nos`/`barras`; `null` remove |
| | `gerar_galpao` | `geradores.galpao` | `arq=None` | unit `geradores` |
| | `gerar_trelica` | `geradores.trelica` | `arq=None` | unit `geradores` |
| Arquivo | `listar_modelos` | `t_listar_modelos` | não | ignora `_*.json` |
| | `abrir_modelo` | `t_abrir_modelo` | `arq=<nome>`, sem validar | `_dentro` |
| | `salvar_modelo` | `t_salvar_modelo` | grava em disco | `sobrescrever` |
| Geometria | `adicionar_nos` | `t_adicionar_nos` | valida | `y` padrão 0 |
| | `adicionar_barras` | `t_adicionar_barras` | valida | `padrao` mesclado; exige `secao` e pontas distintas |
| | `editar_nos` | `t_editar_nos` | valida | |
| | `editar_barras` | `t_editar_barras` | valida | `remover` explícito |
| | `dividir_barra` | `t_dividir_barra` | valida | |
| | `remover` | `t_remover` | valida | `nos_soltos` |
| Cargas | `definir_acoes` | `t_definir_acoes` | valida | `update` |
| | `adicionar_cargas` | `t_adicionar_cargas` | valida | detecção de tipo |
| | `remover_cargas` | `t_remover_cargas` | valida | |
| Cálculo | `calcular` | `t_calcular` | só pede recálculo | |
| | `resultado_barra` | `t_resultado_barra` | não | |
| | `otimizar_perfis` | `t_otimizar_perfis` | `calcular=True`, sem validar | |
| Perfis | `buscar_perfis` | `t_buscar_perfis` | não | |
| | `propriedades_perfil` | `t_propriedades_perfil` | não | |
| Outros | `ligacao` | `ligacoes.calcular` | não | unit `ligacoes` |
| | `lista_material` | `lista_material.lista` | não | unit `saidas` |

## Modelo de trabalho 🟢 `mcp_calcmetal.py:52-143`

### `_http(caminho, corpo=None, timeout=1.5)`
- `u = _url()`; sem URL → `None`.
- `Request(u + caminho, data=json(corpo) ou None, headers={'Content-Type': 'application/json'})`. Sem `Origin`: o servidor aceita POST sem `Origin` (cliente local, RN-SRV-11).
- `HTTPError 409` → corpo JSON da resposta (ou `{ok: false, conflito: true}`).
- Qualquer outra exceção → `None`.

### `obter()`
```
v = _http('/api/vivo?desde=-1')
if v e 'versao' in v: ESTADO.versao = v.versao
if v e v.modelo != None: ESTADO.modelo, ESTADO.arq = v.modelo, v.arq
if ESTADO.modelo is None e existe ARQ_LOCAL: ESTADO.modelo = json(ARQ_LOCAL, utf-8-sig)
if ESTADO.modelo is None: ESTADO.modelo = _vazio()
return ESTADO.modelo
```
🟡 Com a interface aberta mas sem modelo (`modelo: null`), o MCP usa o que tiver em memória ou o arquivo local, e o próximo `publicar` empurra esse modelo para a tela.

### `publicar(m, arq=_MANTER, calcular=False, validar=True)`
```
if validar: _validar(m)
ESTADO.modelo = m
corpo = {modelo: m, origem: 'claude', calcular}
if arq is not _MANTER: ESTADO.arq = arq; corpo.arq = arq        # substitui: sem versao_base
elif ESTADO.versao is not None: corpo.versao_base = ESTADO.versao  # edição: controle otimista
r = _http('/api/vivo', corpo)
if r and r.conflito: ESTADO.versao = None; raise Conflito
if r and 'versao' in r: ESTADO.versao = r.versao
grava ARQ_LOCAL (indent=1, ensure_ascii=False); OSError ignorado
return r is not None
```
🟢 `ESTADO.modelo` é atualizado **antes** do POST. Em `Conflito`, a nova tentativa chama `obter()`, que troca `ESTADO.modelo` pelo da tela, então a alteração rejeitada não fica em memória. 🟡 Mas `ARQ_LOCAL` não é gravado no caminho do conflito (a exceção sai antes).

### `_validar(m)`
`de_dict(deepcopy(m))`; `KeyError` → `ValueError('modelo invalido: referencia inexistente <chave>')`. Devolve `(mm, mm.validar() ou [])`; `publicar` ignora a lista. Outras exceções do `de_dict` saem como estão.

## Recarga do motor 🟢 `mcp_calcmetal.py:868-873`, `servidor.py:62-97`

`_motor_atual()` → `import servidor as SV; return SV.recarregar_motor()`.
- `servidor` é importado como módulo no processo MCP (o `main` do servidor não roda). 🟢
- `recarregar_motor` compara o maior mtime dos `.py` de `calcmetal/`, `calcular.py` e `perfil.py` com `_ARQS_MOTOR`. Maior → apaga `calcmetal*` de `sys.modules`, reimporta e faz `importlib.reload` de `calcular` e `perfil`. Também zera o `ESTADO` **do módulo `servidor`** no processo MCP, que o MCP não usa. 🟢
- Os `t_*` importam o motor dentro da função, então pegam os módulos novos. 🟢
- 🟡 `servidor.py` em si não é recarregado: mudanças em `api_otimizar` ou `lista_perfis` exigem reiniciar o MCP (`/mcp` no Claude Code).

## Algoritmos das ferramentas

### Geometria 🟢 `mcp_calcmetal.py:146-226`
- `_no_em(m, p, apoio=None)`: procura nó com `|Δx|, |Δy|, |Δz| < TOL`; achou → aplica `apoio` se dado; senão cria `{id: max+1, x, y, z[, apoio]}`.
- `_ref_no(m, v)`: lista → `_no_em`; inteiro → precisa existir.
- `_aplicar_rotula(b, r)`: `None` → nada; `inicio`/`fim`/`ambas`/`nenhuma` → seta ou remove `lib_i`/`lib_f = 'rotula'`.
- `_prox(lista)`: `max(id) + 1` (1 se vazia).
- `_resumo(m)`: arquivo, descrição, contagens, faixa de coordenadas, apoios ≠ livre, perfis com ids compactados, casos usados, ações, vento, nº de painéis, material.
- `_compactar([1,2,3,5])` → `"1-3, 5"`.

### `t_editar_barras` 🟢 `mcp_calcmetal.py:387-433`
1. Valida `remover` contra `REMOVIVEIS` ou `flambagem.<chave>` **antes** de alterar.
2. Para cada barra de `ids`: copia `secao, material, beta, funcao, limite_flecha, camada` não nulos; `so_tracao` true/false; mescla `flambagem` chave a chave (`null` remove a chave); aplica `rotula`; depois aplica `remover`.
3. Nenhuma barra → `ValueError('nenhuma barra encontrada')`.

### `t_dividir_barra` 🟢 `mcp_calcmetal.py:436-530`
1. Barra inexistente → `ValueError`. `Lb` = distância entre as pontas.
2. Frações: `posicoes` (validadas, RN-MCP-30) ou `i/partes`.
3. `pts = [ni] + [_no_em(ponto em f)] + [nf]`; tira `lib_i`/`lib_f`; remove a barra; cria trechos (`k=0` mantém o id; demais `_prox`), devolvendo `lib_i` ao primeiro e `lib_f` ao último.
4. Redistribui as cargas (RN-MCP-32), com `fs = [0] + fr + [1]` e `x = f·Lb`:
   - concentrada em `a`: trecho `k` com `fs[k]·Lb ≤ a ≤ fs[k+1]·Lb`; `a ← a − fs[k]·Lb`;
   - móvel: no `caminho`, o id vira a lista de trechos em ordem;
   - distribuída com `a`/`b`: para cada trecho, recorte `[max(a, f0·Lb), min(b, f1·Lb)]` não vazio, com `a`/`b` relativos ao trecho; trapezoidal interpolada linearmente nas pontas do recorte;
   - uniforme sem trecho: acrescenta os ids novos à lista `barra`;
   - trapezoidal sem trecho: uma carga por trecho com `q = q(f0)`, `qf = q(f1)`.

### `t_remover` 🟢
`nos` → também as barras ligadas. Depois limpa cargas (RN-MCP-33). `nos_soltos=true` → remove nós sem barra e sem apoio, com as cargas nodais.

### `t_adicionar_cargas` 🟢
Detecção na ordem da RN-MCP-34. Retorna as contagens e `avisos` com casos sem `acoes` (exceto `peso_proprio` e móveis).

### `t_calcular` 🟢 `mcp_calcmetal.py:634-...`
1. `_executar(m)`: `import calcular`, `de_dict(deepcopy(m))`, `calcular.executar(modelo, descricao[:60])` com `contextlib.redirect_stdout(StringIO)`. Erro → `{ok: false, erro, trecho_relatorio: texto[-3000:]}`.
2. `_http('/api/vivo', {modelo: None, origem: 'claude', calcular: True})`.
3. Monta por barra: `barra, perfil, taxa_ELU (3 casas), verificacao, comb, taxa_ELS, flecha_mm, limite_mm` ou `erro`.
4. Ordena por `-max(taxa_ELU or 99, taxa_ELS or 0)`. 🔴 O `or 99` também transforma taxa ELU **0,0** (barra sem esforço, ex.: barra de força nula em treliça, taxa < 0,0005 arredondada) em 99: ela sobe ao topo como se fosse a pior. Ver `questions.md` Q-01.
5. Retorna `barras_ok, barras_que_falham, total_barras, peso_total_kg, segunda_ordem {B2max, classe} | null, avisos[:15], combinacoes_ELU, piores_barras[:max_barras]`.

### `t_resultado_barra` 🟢
Refaz `_executar` (análise inteira). Envoltória ELU de N, Vy, Vz, T, My, Mz em 21 pontos por combinação. Devolve L, comprimentos de flambagem, taxa por verificação (com Cb), resistências (NcRd e modo, NtRd, MyRd por trecho, MzRd, VzRd, VyRd) e ELS.

### `t_otimizar_perfis` 🟢 `mcp_calcmetal.py:702-711`
`SV.api_otimizar(obter(), por_barra, barras, limite=1.0)` → `publicar(r.modelo, calcular=True, validar=False)` → `{ok, peso_antes_kg, peso_depois_kg, rodadas, convergiu, trocas: [{de, para, barras (compactado), taxa}] só com de ≠ para, sem_solucao}`.

### `t_buscar_perfis` / `t_propriedades_perfil` 🟢 `mcp_calcmetal.py:714-730`
Busca: `texto.replace('x', ' x ').split()`, descarta os `x`, minúsculas; todos os termos contidos no nome (minúsculo) de `SV.lista_perfis()`; devolve `{total, perfis[:limite], obs}` (limite 40). A `obs` lembra que perfis formados a frio podem ser criados pelo nome. Propriedades: `S.por_nome(nome)` em cm, cm², cm⁴, cm⁶ (`Cw·1e12`) e kg/m (`peso·1000/9,80665`), com `fonte`.

## `INSTRUCOES` 🟢 `mcp_calcmetal.py:29-49`

Texto do `initialize`: normas (NBR 14762, NBR 8800, NBR 8681, NBR 6123), "responda em português do Brasil", unidades (kN, m), Z para cima, N > 0 tração, plano XZ para pórticos 2D, apoios, rótulas, nomes de perfil, classificação das ações, funções ELS da NBR 8800:2024 Tab. B.1, fluxo típico (`estado` → modelar → cargas/ações → `calcular` → `resultado_barra`/`otimizar_perfis`) e a regra "barra nova não é dividida nos nós que cruza".

## Decisões de Design

| Decisão | Motivo | Confiança |
|---|---|---|
| Servidor MCP próprio, sem SDK | Sem dependências novas no `.venv`; protocolo pequeno (4 métodos) | 🟢 |
| Redirecionar `sys.stdout` para stderr | O motor usa `print`; um texto no stdout quebra o JSON-RPC | 🟢 |
| Modelo da interface tem prioridade | Claude e engenheiro editam o mesmo modelo visível na tela | 🟢 |
| Cópia + validar + publicar | Falha nunca deixa modelo meio editado | 🟢 |
| Controle otimista com 3 tentativas (correção 10) | Perda silenciosa de edição da tela era possível | 🟢 |
| Recarga do motor por mtime antes de toda ferramenta (correção 9) | Números do Claude e da tela devem vir do mesmo código | 🟢 |
| `remover` explícito em vez de `null` (correção 12) | Clientes MCP mandam `null` em todo campo opcional vazio | 🟢 |
| Cálculo roda no processo MCP (não no servidor) | Funciona sem a interface aberta | 🟢 |
| Ferramenta desconhecida = erro JSON-RPC, não `isError` | Simplicidade; foge da recomendação do MCP | 🟡 |

## Dependências

- Unit `modelo-e-arquivo`: `de_dict`, formato JSON.
- Unit `servidor-http`: `/api/vivo` (versão, 409), `.servidor_url`, `recarregar_motor`, `api_otimizar`, `lista_perfis`.
- Unit `saidas`: `calcular.executar`, `lista_material.lista`.
- Units `secoes`, `geradores`, `ligacoes`, `otimizacao`.
- Biblioteca padrão: `json`, `urllib.request`, `io`, `contextlib`, `copy`, `math`.
