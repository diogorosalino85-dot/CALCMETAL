# Servidor MCP do CalcMetal

> Unit `mcp` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

`mcp_calcmetal.py` é um servidor MCP (Model Context Protocol) próprio, **sem SDK e sem dependências externas**. Ele deixa o Claude modelar, calcular, dimensionar e otimizar estruturas no CalcMetal. 🟢 `mcp_calcmetal.py:1-25`
- Transporte stdio, JSON-RPC 2.0, uma mensagem por linha. 🟢 `mcp_calcmetal.py:910-942`
- Expõe **26 ferramentas** (a análise do Archaeologist contou 24; a lista atual tem 26). 🟢 `mcp_calcmetal.py:741-845`
- Reaproveita o motor (`calcmetal.*`, `calcular.py`) e funções de `servidor.py` (`api_otimizar`, `lista_perfis`, `recarregar_motor`). 🟢
- Registro: `.mcp.json` (Claude Code) e `COMO USAR.txt` (Claude Desktop). 🟢

O MCP é o **segundo operador** do mesmo modelo aberto na tela. Ele troca o modelo com a interface por `POST/GET /api/vivo` do servidor HTTP. Sem interface aberta, trabalha com uma cópia local. 🟢 `domain.md` §3.13

Usuários: o Claude (Claude Code ou Claude Desktop), em nome do engenheiro. 🟢

## Responsabilidades

- Falar JSON-RPC 2.0 por stdio sem corromper o canal com `print` do motor. 🟢
- Descrever as ferramentas (`tools/list`) e as convenções do programa (`INSTRUCOES`). 🟢
- Obter o modelo atual: o da interface, se aberta, ou o local. 🟢
- Editar o modelo numa cópia, validar e publicar na interface e no arquivo local. 🟢
- Resolver conflito de versão com a interface (relê e reaplica). 🟢 (correção 10)
- Recarregar o motor antes de cada ferramenta, se algum `.py` mudou. 🟢 (correção 9)
- Calcular, detalhar uma barra, otimizar perfis, calcular ligações e lista de material. 🟢
- Abrir, listar e salvar modelos só dentro de `exemplos/`. 🟢

## Regras de Negócio

### Protocolo e canal
- RN-MCP-01: `_OUT = sys.stdout` guarda o canal do protocolo; em seguida `sys.stdout = sys.stderr`. Todo `print` do motor vai para stderr. 🟢 `mcp_calcmetal.py:24-25`
- RN-MCP-02: stdin lido em UTF-8, linha a linha. Linha vazia ou JSON inválido é ignorada sem resposta. 🟢
- RN-MCP-03: mensagem sem `id` (notificação) nunca recebe resposta, nem em erro. 🟢
- RN-MCP-04: `initialize` ecoa o `protocolVersion` do cliente (padrão `2024-11-05`), com `capabilities {tools: {}}`, `serverInfo {name: calcmetal, version: 1.0}` e `instructions = INSTRUCOES`. `ping` → `{}`. 🟢 `mcp_calcmetal.py:876-882`
- RN-MCP-05: método desconhecido com `id`, ou ferramenta desconhecida em `tools/call` → erro JSON-RPC `-32601` (`KeyError`). Outra exceção fora da ferramenta → `-32603`. 🟢 `mcp_calcmetal.py:887-889,935`
- RN-MCP-06: exceção **dentro** da ferramenta → traceback em stderr e resultado `{content: [{type: text, text: "Erro: <msg>"}], isError: true}`. Sucesso → texto JSON indentado (`indent=1`) e `isError: false`. 🟢 `mcp_calcmetal.py:900-905`
- RN-MCP-07: serialização com `default=_numpy_ok`: escalar numpy → `item()`, array → `tolist()`, resto → `str`. 🟢

### Recarga do motor (correção 9)
- RN-MCP-08: antes de **toda** chamada de ferramenta, `_motor_atual()` importa `servidor` e chama `servidor.recarregar_motor()`. Se algum `.py` do motor (`calcmetal/**`, `calcular.py`, `perfil.py`) tiver mtime maior que o registrado, os módulos `calcmetal*` saem de `sys.modules` e são reimportados. 🟢 `mcp_calcmetal.py:868-893`, `servidor.py:62-97`
- RN-MCP-09: `main` chama `_motor_atual()` ao subir; essa primeira chamada só registra o mtime (não recarrega). Erro nela vai ao stderr e o processo segue. 🟢 `mcp_calcmetal.py:910-914`, `servidor.py:76-79`
- RN-MCP-10: os imports do motor no MCP são **locais às funções** (`from calcmetal import ...` dentro de cada ferramenta), por isso a recarga vale já na chamada seguinte. 🟢 `mcp_calcmetal.py:138,200,285,622-636,724`
- RN-MCP-11: recarga com sucesso escreve `[calcmetal] motor recarregado (arquivos .py alterados)` em stderr. Erro de import do motor vira resultado `isError` da ferramenta. 🟢 `mcp_calcmetal.py:892-893`, `tests/test_mcp.py:78`

### Modelo de trabalho
- RN-MCP-12: estado do processo `ESTADO = {modelo, arq, versao}`. 🟢
- RN-MCP-13: `_url()` lê `.servidor_url` (gravado pelo `servidor.py`). Sem o arquivo não há interface. 🟢 `mcp_calcmetal.py:52-57`
- RN-MCP-14: `_http(caminho, corpo, timeout=1.5)`: GET sem corpo, POST JSON com corpo. HTTP 409 devolve o corpo da resposta (ou `{ok: false, conflito: true}`). **Qualquer outra falha devolve `None`**. 🟢 `mcp_calcmetal.py:60-77`
- RN-MCP-15: `obter()` segue esta prioridade: (1) `GET /api/vivo?desde=-1` com `modelo` não nulo (adota modelo, `arq` e `versao`); (2) `ESTADO['modelo']` em memória; (3) `exemplos/_claude_atual.json` (`utf-8-sig`); (4) `_vazio()`. 🟢 `mcp_calcmetal.py:88-99`
- RN-MCP-16: `_interface_ligada()` = `GET /api/vivo?desde=999999999` responde (só a versão). 🟢
- RN-MCP-17: toda ferramenta que altera faz `copy.deepcopy(obter())`, muda a cópia e chama `publicar`. Falha de validação não muda nada. 🟢 (RN-INT-02)

### Publicação e versão (correção 10)
- RN-MCP-18: `publicar(m, arq=_MANTER, calcular=False, validar=True)`:
  1. com `validar`, roda `_validar` (`de_dict` numa cópia); `KeyError` → `ValueError('modelo invalido: referencia inexistente ...')`; 🟢
  2. atualiza `ESTADO['modelo']`; 🟢
  3. envia `POST /api/vivo {modelo, origem: 'claude', calcular}`; 🟢
  4. com `arq` informado (inclusive `None` = modelo novo sem nome), envia `arq` e **não** envia `versao_base`: substitui o modelo da tela; 🟢
  5. com `_MANTER` e versão conhecida, envia `versao_base = ESTADO['versao']`; 🟢
  6. resposta com `conflito` → zera `ESTADO['versao']` e levanta `Conflito`; resposta com `versao` → guarda; 🟢
  7. sempre grava `exemplos/_claude_atual.json` (`indent=1`); erro de disco é ignorado; 🟢
  8. devolve `True` se a interface respondeu. 🟢 `mcp_calcmetal.py:110-133`
- RN-MCP-19: `tools/call` repete a ferramenta até **3 vezes** em `Conflito`. Cada tentativa chama `obter()` de novo e reaplica a alteração sobre o modelo novo da tela. Na terceira falha, o erro vira `isError`. 🟢 `mcp_calcmetal.py:894-900`
- RN-MCP-20: `_validar` devolve também a lista de `mm.validar()`, mas `publicar` a descarta. Só referência inexistente bloqueia. 🟢 `mcp_calcmetal.py:136-143`

### Geometria
- RN-MCP-21: `TOL = 1e-3` m. Dois pontos a menos de 1 mm **em cada coordenada** são o mesmo nó (padrão único de 1 mm, correção 16). 🟢 `mcp_calcmetal.py:22,156`
- RN-MCP-22: `_no_em(m, p, apoio)` reaproveita ou cria o nó (`id = max + 1`). Nó existente recebe o apoio, se informado. 🟢
- RN-MCP-23: `_ref_no(m, v)`: lista `[x, y, z]` → `_no_em`; inteiro → o nó precisa existir (`ValueError('no <v> nao existe')`). 🟢 `mcp_calcmetal.py:172`
- RN-MCP-24: `rotula`: `inicio`/`fim`/`ambas`/`nenhuma` → `lib_i`/`lib_f` = `'rotula'` ou ausente. Outro valor → `ValueError`. 🟢 `mcp_calcmetal.py:184`
- RN-MCP-25: barra nova **não** é dividida nos nós que cruza (dito em `INSTRUCOES`). 🟢

### Edição de barras e nós
- RN-MCP-26: `editar_nos` altera `x, y, z, apoio, molas` quando o valor não é `null`; `travado` true/false liga ou remove. Nenhum nó achado → `ValueError('nenhum no encontrado')`. 🟢 `mcp_calcmetal.py:368-384`
- RN-MCP-27: `editar_barras` altera `secao, material, beta, funcao, limite_flecha, camada` quando o valor não é `null`. **`null` não apaga** (clientes MCP mandam `null` em campo vazio). 🟢 (correção 12)
- RN-MCP-28: `editar_barras.remover` = lista explícita de campos a apagar: `REMOVIVEIS = {beta, funcao, limite_flecha, camada, so_tracao, flambagem, lib_i, lib_f}` ou `flambagem.<chave>`. Outro nome → `ValueError` listando os aceitos (`secao` e `material` são obrigatórios). 🟢 `mcp_calcmetal.py:387-433`
- RN-MCP-29: no bloco `flambagem` de `editar_barras`, `null` numa chave **ainda** remove a chave. 🟢 (ver `questions.md` Q-02)

### Divisão e remoção
- RN-MCP-30: `dividir_barra` valida a entrada (correção 11): 🟢 `mcp_calcmetal.py:436-466`
  - `posicoes`: números com 0 < f < 1 (fração do comprimento, não metros); trecho resultante ≥ 1 mm; repetidas recusadas;
  - sem `posicoes`: `partes` inteiro ≥ 2 (padrão 2; `bool` recusado), trecho ≥ 1 mm.
- RN-MCP-31: o primeiro trecho mantém o id original; os demais recebem ids novos. `lib_i` só no primeiro trecho, `lib_f` só no último. 🟢
- RN-MCP-32: cargas da barra dividida: concentrada vai ao trecho que contém `a` (com `a` relativo ao trecho); móvel troca o id pela sequência de trechos; distribuída com `a`/`b` é recortada por trecho; uniforme sem trecho só acrescenta os trechos; trapezoidal sem trecho vira uma carga por trecho com `q`/`qf` interpolados. 🟢
- RN-MCP-33: `remover` nó → remove as barras ligadas. Barras removidas saem das listas `barra` das distribuídas; distribuída sem barra é apagada; concentradas da barra apagadas; móvel que passa por barra removida é apagada **inteira**. `nos_soltos` (padrão `true`): nós sem barra **e** sem apoio também saem, com as cargas nodais. 🟢

### Cargas e ações
- RN-MCP-34: `adicionar_cargas` detecta o tipo nesta ordem: `tipo movel` ou `rodas` → `cargas_moveis` (nome padrão `caso` ou `MOV<n>`); `tipo pontual` ou `F` + `barra` → `cargas_pontuais`; `tipo nodal` ou `no` → `cargas_nodais` (só componentes não nulas); demais → `cargas_barras`. 🟢
- RN-MCP-35: ao final, avisa os casos sem classificação em `acoes` (exceto peso próprio e cargas móveis). 🟢
- RN-MCP-36: `definir_acoes` faz `update` do dicionário `acoes`. `remover_cargas` remove por caso, ou todas sem caso. 🟢

### Cálculo
- RN-MCP-37: `calcular` roda `calcular.executar(de_dict(cópia), descricao[:60])` com stdout capturado. Erro → `{ok: false, erro, trecho_relatorio}` (últimos 3000 caracteres). 🟢 `mcp_calcmetal.py:634-...`
- RN-MCP-38: depois do cálculo, `POST /api/vivo {modelo: null, calcular: true}` pede à tela que recalcule e pinte as taxas. 🟢
- RN-MCP-39: ordena as barras pela maior entre taxa ELU e ELS. Barra com erro de dimensionamento conta como 99 e vai ao topo (RN-DIM-15). 🔴 Barra com taxa ELU arredondada a 0,000 também conta como 99 (defeito, `questions.md` Q-01). Devolve as `max_barras` (padrão 15) piores, peso total (1 casa), B2max e classe, até 15 avisos e nº de combinações ELU. 🟢
- RN-MCP-40: `resultado_barra` refaz **a análise inteira** a cada chamada; envoltória ELU em 21 pontos. 🟢
- RN-MCP-41: `otimizar_perfis` chama `servidor.api_otimizar` (padrões `por_barra false`, `limite 1,0`), publica com `calcular=True` e **sem validar**, e lista só as trocas em que o perfil mudou. 🟢
- RN-MCP-42: `ligacao` → `ligacoes.calcular` (parafusos, solda, placa_base). `lista_material` → `lista_material.lista` (padrões 6 m, corte 3 mm, perda 0 %). 🟢

### Perfis
- RN-MCP-43: `buscar_perfis`: o texto é quebrado em termos (o `x` é separador: `"Ue 150x60"` → `ue`, `150`, `60`); todos precisam estar no nome. Limite padrão 40. 🟢
- RN-MCP-44: `propriedades_perfil` em cm, cm², cm⁴, cm⁶ e kg/m. 🟢

### Arquivos
- RN-MCP-45: `abrir_modelo` e `salvar_modelo` só dentro de `exemplos/` (`realpath` + prefixo com `os.sep`); extensão `.json` forçada; `../fora` dá erro. 🟢
- RN-MCP-46: `salvar_modelo` não sobrescreve **outro** arquivo sem `sobrescrever=true`; regravar o próprio `arq` é permitido. Nome padrão: `arq` atual ou `modelo_claude`. 🟢 `tests/test_mcp.py:55`
- RN-MCP-47: `listar_modelos` lista os `.json` de `exemplos/`, exceto os que começam com `_`. `abrir_modelo` não valida. 🟢
- RN-MCP-48: `novo_modelo`, `gerar_galpao` e `gerar_trelica` publicam com `arq=None` (modelo sem nome). `definir_modelo` substitui tudo e valida. `atualizar_campos` recusa `nos`/`barras`; `null` remove o campo. 🟢

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Dependências | Só biblioteca padrão (+ numpy do motor); sem SDK MCP | `mcp_calcmetal.py:15` | 🟢 |
| Disponibilidade | Funciona sem interface: cai para `exemplos/_claude_atual.json` | `obter`, `publicar` | 🟢 |
| Performance | Timeout de 1,5 s por chamada HTTP à interface | `_http` | 🟢 |
| Performance | `resultado_barra` refaz a análise inteira por chamada (lento em modelos grandes) | `t_resultado_barra` | 🟡 |
| Consistência | Controle otimista com até 3 tentativas contra edição concorrente da tela | `tratar`, `publicar` | 🟢 |
| Correção numérica | Motor recarregado antes de cada ferramenta: mesmos números da tela | `_motor_atual` | 🟢 |
| Segurança | Leitura e escrita de modelos só em `exemplos/` | `_dentro` | 🟢 |
| Portabilidade | `.mcp.json` com caminhos absolutos da máquina do usuário | `.mcp.json` | 🟢 |

## Critérios de Aceitação

```gherkin
Cenário: inicialização do protocolo
  Dado o processo mcp_calcmetal.py rodando por stdio
  Quando o cliente envia initialize com protocolVersion "2025-03-26"
  Então a resposta ecoa "2025-03-26", serverInfo.name = "calcmetal" e traz as INSTRUCOES

Cenário: notificação não responde
  Dado uma mensagem sem id (notifications/initialized)
  Quando o servidor a processa
  Então nada é escrito no stdout

Cenário: ferramenta desconhecida
  Dado tools/call com name "nao_existe"
  Quando o servidor processa
  Então responde erro JSON-RPC com código -32601

Cenário: print do motor não corrompe o canal
  Dado uma ferramenta que chama o motor e o motor imprime texto
  Quando a ferramenta termina
  Então o stdout contém só a linha JSON-RPC e o texto do motor sai no stderr

Cenário: motor alterado no disco
  Dado que um .py de calcmetal/ foi salvo depois da última chamada
  Quando o Claude chama qualquer ferramenta
  Então o motor é recarregado antes da execução e o stderr registra a recarga

Cenário: motor com erro de sintaxe
  Dado um .py do motor com erro
  Quando o Claude chama uma ferramenta
  Então o resultado é isError true com a mensagem do erro, e o processo MCP continua vivo

Cenário: edição concorrente com a tela
  Dado que o Claude leu o modelo na versão 7
  E a tela publicou a versão 8 antes de o Claude publicar
  Quando o Claude publica com versao_base 7
  Então o servidor responde 409, o MCP relê a versão 8, reaplica a alteração e publica

Cenário: conflito persistente
  Dado que a tela publica uma versão nova a cada tentativa
  Quando a ferramenta falha por conflito 3 vezes
  Então o resultado é isError true e o modelo da tela não é sobrescrito

Cenário: sem interface aberta
  Dado que .servidor_url não existe
  Quando o Claude adiciona nós
  Então o modelo é gravado em exemplos/_claude_atual.json e publicar devolve False

Cenário: validação impede publicação
  Dado uma barra nova que referencia o nó 999 inexistente
  Quando o Claude chama adicionar_barras
  Então o resultado é isError com "referencia inexistente" e o modelo não muda

Cenário: dividir barra em posições inválidas
  Dado uma barra de 6 m
  Quando o Claude chama dividir_barra com posicoes [0.5, 0.5] ou [1.2] ou partes 1
  Então o resultado é isError com mensagem clara e a barra não muda

Cenário: dividir barra com rótulas e carga concentrada
  Dado a barra 3 com lib_i e lib_f rotuladas e uma carga concentrada em a = 4 m
  Quando o Claude divide em 2 partes
  Então o trecho 1 mantém o id 3 com lib_i, o trecho 2 tem lib_f, e a carga está no trecho 2 com a = 1 m

Cenário: null não apaga campo da barra
  Dado a barra 5 com limite_flecha 250
  Quando o Claude chama editar_barras com limite_flecha null
  Então limite_flecha continua 250

Cenário: remover campo explicitamente
  Dado a barra 5 com limite_flecha 250
  Quando o Claude chama editar_barras com remover ["limite_flecha"]
  Então a barra fica sem limite_flecha

Cenário: remover campo obrigatório
  Quando o Claude chama editar_barras com remover ["secao"]
  Então o resultado é isError listando os campos removíveis

Cenário: salvar sem sobrescrever
  Dado que exemplos/a.json existe e o modelo atual não é a.json
  Quando o Claude chama salvar_modelo com arquivo "a" sem sobrescrever
  Então o resultado é isError e a.json não muda

Cenário: caminho fora de exemplos
  Quando o Claude chama abrir_modelo com "../fora"
  Então o resultado é isError "Caminho fora da pasta de modelos"

Cenário: calcular com a tela aberta
  Dado a interface aberta
  Quando o Claude chama calcular
  Então recebe as 15 piores barras, com as barras com erro no topo, e a tela recalcula e pinta as taxas
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Protocolo stdio e canal limpo (RN-MCP-01 a 07) | Must | Sem isso o cliente MCP não funciona |
| Recarga do motor (RN-MCP-08 a 11) | Must | Números diferentes entre Claude e tela são perigosos (correção 9) |
| obter/publicar com validação (RN-MCP-12 a 20) | Must | Toda ferramenta de edição passa por aqui |
| Controle otimista (RN-MCP-18, 19) | Must | Evita perda silenciosa de edição da tela (correção 10) |
| Geometria, edição, divisão, remoção (RN-MCP-21 a 33) | Must | Núcleo da modelagem pelo Claude |
| Cargas e ações (RN-MCP-34 a 36) | Must | Sem cargas não há cálculo |
| calcular e resultado_barra (RN-MCP-37 a 40) | Must | Objetivo do programa |
| otimizar_perfis, ligacao, lista_material (RN-MCP-41, 42) | Should | Há equivalentes na interface |
| Busca e propriedades de perfil (RN-MCP-43, 44) | Should | Apoio à modelagem |
| Arquivos (RN-MCP-45 a 48) | Should | A interface também abre e salva |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `mcp_calcmetal.py` | `INSTRUCOES`, canal stdio, `main` | 🟢 |
| `mcp_calcmetal.py` | `_url`, `_http`, `Conflito`, `obter`, `_vazio`, `publicar`, `_validar` | 🟢 |
| `mcp_calcmetal.py` | `_no_em`, `_ref_no`, `_aplicar_rotula`, `_resumo`, `_compactar` | 🟢 |
| `mcp_calcmetal.py` | `t_*` (26 ferramentas), `FERRAMENTAS`, `POR_NOME` | 🟢 |
| `mcp_calcmetal.py` | `_motor_atual`, `tratar`, `_numpy_ok` | 🟢 |
| `servidor.py` | `recarregar_motor`, `_mtime_motor`, `api_otimizar`, `lista_perfis` (reusados) | 🟢 |
| `.mcp.json` | registro no Claude Code | 🟢 |
| `tests/test_mcp.py` | 8 testes | 🟢 |
