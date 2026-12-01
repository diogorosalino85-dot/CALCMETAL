# Servidor HTTP Local e Janela Própria

> Unit `servidor-http` · Reversa (Redator) · 2026-11-30 · unit enxuta (sem `tasks.md`)
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

A unit é a **fachada HTTP fina** entre a interface web (`web/`), o servidor MCP e o motor de cálculo (`calcmetal.*`, `calcular.py`, `perfil.py`). 🟢
- **`servidor.py`**: servidor `ThreadingHTTPServer` da biblioteca padrão, só em `127.0.0.1`. Serve os arquivos estáticos de `web/` e cerca de 30 rotas JSON em `/api/*`. Sem framework e sem login. 🟢 `servidor.py:686-900`
- **`janela.py`**: abre a mesma interface numa janela própria (pywebview) em vez do navegador. 🟢 `janela.py:12-31`
- Lançadores: `abrir_interface.bat` (`pythonw janela.py`) e `abrir_no_navegador.bat` (`python servidor.py`). 🟢

O servidor guarda o **último cálculo** (`ESTADO`) e o **modelo ao vivo** (`VIVO`), que a interface e o Claude (MCP) trocam entre si. 🟢 `servidor.py:21-26`

Usuários: a interface web (único cliente de quase todas as rotas) e o servidor MCP (`/api/vivo`, achado por `.servidor_url`). 🟢

## Responsabilidades

- Abrir o servidor na primeira porta livre de 8765 a 8784 e publicar a URL em `.servidor_url`. 🟢 `servidor.py:908-935`
- Recusar requisições de outros sites (Host, Origin, Sec-Fetch-Site, Content-Type). 🟢 `servidor.py:690-711` (correção 23)
- Servir os estáticos de `web/` e a página temporária do relatório. 🟢
- Expor o motor por rotas JSON, com o envelope `{ok, erro, detalhe}`. 🟢
- Guardar o último cálculo e servir dele resultados, troca de perfil, soldas, taxas do DXF e o texto do relatório. 🟢
- Guardar e versionar o modelo ao vivo, com controle otimista. 🟢 `servidor.py:792-807` (correção 10)
- Recarregar o motor quando um `.py` muda no disco, sem reiniciar. 🟢 `servidor.py:62-97`
- Ler e gravar modelos JSON só dentro de `exemplos/`. 🟢 `servidor.py:48-52`
- Montar a lista de perfis (mCalcLSF, catálogo, compostos, barras redondas). 🟢 `servidor.py:100-153`

## Regras de Negócio

### Inicialização e porta
- RN-SRV-01: escuta só em `127.0.0.1`. Tenta `PORTA` = 8765 até 8784; nenhuma livre → `SystemExit("Nenhuma porta livre entre 8765 e 8784.")`. 🟢 `servidor.py:908-926`
- RN-SRV-02: `allow_reuse_address = os.name != 'nt'`. No Windows a porta ocupada dá erro e o laço tenta a próxima; com `SO_REUSEADDR` duas instâncias dividiriam a mesma porta. 🟢 `servidor.py:902-905`
- RN-SRV-03: grava `http://127.0.0.1:<porta>/` em `.servidor_url` (raiz). Falha de escrita é ignorada. Ao sair, `liberar_url` apaga o arquivo **só se** o conteúdo ainda for desta instância. 🟢 `servidor.py:921-935`
- RN-SRV-04: `servidor.main` registra o mtime do motor, cria o servidor, abre o navegador em 0,8 s (exceto com `--sem-navegador`) e roda até Ctrl+C. 🟢 `servidor.py:938-949`
- RN-SRV-05: na máquina do usuário a 8765 costuma estar ocupada por outro programa; o CalcMetal sobe na 8766 ou seguinte. 🟡 (memória "Porta do servidor")

### Janela própria
- RN-SRV-06: `janela.main` roda o servidor numa thread daemon e abre a janela `CalcMetal` (1400×900, mínimo 900×600, maximizada, texto selecionável, sem confirmação ao fechar). 🟢 `janela.py:12-25`
- RN-SRV-07: `ALLOW_DOWNLOADS = True` (salvar abre "Salvar como"); `OPEN_EXTERNAL_LINKS_IN_BROWSER = True` (relatório para imprimir vai ao navegador padrão); `private_mode=False` (o `localStorage` persiste). 🟢 `janela.py:18-25`
- RN-SRV-08: falha ao criar a janela (ex.: sem WebView2) → traceback em `janela_erro.log` e caixa de mensagem indicando `abrir_no_navegador.bat`. **Não** abre o navegador sozinho, embora a docstring diga que sim. 🟢 `janela.py:26-30`
- RN-SRV-09: ao fechar a janela: `srv.shutdown()` e `liberar_url`. `janela.py` não chama `recarregar_motor()` no início. 🟢 `janela.py:31-32`

### Proteção contra outros sites (correção 23)
- RN-SRV-10: todo GET e POST exige cabeçalho `Host` igual a `127.0.0.1:<porta>` ou `localhost:<porta>` (proteção contra DNS rebinding). 🟢 `servidor.py:699-700`
- RN-SRV-11: todo POST exige, além disso: `Origin` ausente (cliente MCP) ou igual a `http://` + um dos hosts acima; `Sec-Fetch-Site` diferente de `cross-site`; `Content-Type` começando por `application/json` (evita POST "simples" sem preflight de CORS). 🟢 `servidor.py:703-710`
- RN-SRV-12: recusa → **HTTP 403** `{ok: false, erro: <motivo>}`, com motivo `Host nao permitido`, `Origem nao permitida`, `Requisicao de outro site` ou `Content-Type deve ser application/json`. 🟢 `servidor.py:723-725,777-779`
- RN-SRV-13: estáticos só de dentro de `web/`: `realpath` com prefixo `realpath(web) + os.sep`; fora ou inexistente → 404. `/` → `index.html`. `Cache-Control: no-store`. MIME por extensão (html, js, css em utf-8; svg, png, ico; resto `application/octet-stream`). 🟢 `servidor.py:758-768`

### Arquivos do usuário
- RN-SRV-14: `_dentro(caminho)` resolve `realpath(exemplos/caminho)` e exige o prefixo `realpath(exemplos) + os.sep`; senão `ValueError("Caminho fora da pasta de modelos")`. Usado por `/api/modelo`, `/api/salvar` e `/api/relatorio_salvar`. 🟢 `servidor.py:48-52`
- RN-SRV-15: `/api/salvar` acrescenta `.json` se faltar, cria subpastas e grava com `indent=1`, utf-8, sem ASCII forçado. Sobrescreve sem perguntar (a confirmação é da interface). 🟢 `servidor.py:842-849`
- RN-SRV-16: `/api/importar_lsf` só aceita arquivo `.lsf` existente que esteja na lista de recentes do mCalcLSF (`%APPDATA%\Stabile64\Lsf1\Lsf.mru`, cp1252) ou dentro da pasta do usuário, da pasta do projeto ou de uma pasta de `CALCMETAL_PASTAS_LSF` (separador `os.pathsep`). Aspas em volta do caminho são removidas. Senão `ValueError` com instrução. 🟢 `servidor.py:664-683`
- RN-SRV-17: `/api/modelo` lê o JSON em `utf-8-sig` (aceita BOM). `/api/arquivos` lista os `.json` de `exemplos/` recursivamente, com `/`, em ordem. 🟢 `servidor.py:735-746`

### Envelope e serialização
- RN-SRV-18: resposta JSON utf-8 com `Content-Length`. Sucesso `{ok: true, ...}`. Exceção dentro da rota → **HTTP 200** `{ok: false, erro: str(ex), detalhe: últimos 1500 caracteres do traceback}`. A interface decide pelo campo `ok`. 🟢 `servidor.py:712-721`
- RN-SRV-19: exceções ao status 200: 403 (RN-SRV-12), 409 (RN-SRV-23) e 404 (rota POST ou estático inexistente, via `send_error`). 🟢
- RN-SRV-20: `_num` converte recursivamente `np.bool_`, `np.floating`/`float`, `np.integer` e `ndarray` para tipos JSON. NaN e ±inf viram `null`. Chaves de dicionário viram `str`. Tuplas viram listas. 🟢 `servidor.py:31-45`
- RN-SRV-21: o corpo do POST é lido por `Content-Length`; corpo vazio → `{}`. 🟢 `servidor.py:781-782`

### Modelo ao vivo (`VIVO`)
- RN-SRV-22: `GET /api/vivo?desde=N`: versão ≤ N → só `{ok, versao}`; senão `{ok, versao, modelo, origem, arq, calcular}`. Sem `desde` → −1 (devolve tudo). 🟢 `servidor.py:727-733`
- RN-SRV-23: `POST /api/vivo` com `modelo` e `versao_base` diferente da versão atual → **HTTP 409** `{ok: false, erro: 'conflito', conflito: true, versao}` e nada muda (controle otimista, correção 10). Sem `versao_base` publica direto. 🟢 `servidor.py:794-799`
- RN-SRV-24: publicação aceita: troca `modelo` (se veio), `arq` (se a chave veio, mesmo `null`), `origem` (padrão `ui`), `calcular` (bool) e incrementa `versao`. Tudo sob `TRAVA`. Devolve `{ok, versao}`. 🟢 `servidor.py:800-807`

### Último cálculo (`ESTADO`)
- RN-SRV-25: `/api/calcular` substitui `ESTADO.res` e `ESTADO.m`. É a base única de `/api/resultado`, `/api/trocar_perfil`, `/api/ligacoes_auto`, da solda da lista de material, das taxas do DXF e de `/api/relatorio_salvar`, qualquer que seja o cliente. 🟢 `servidor.py:286-338`
- RN-SRV-26: rotas que dependem de cálculo e não o encontram devolvem erro "Calcule o modelo primeiro" (ou equivalente); `/api/relatorio_salvar` sem cálculo dá `TypeError`. 🟢 / 🔴 Q-02
- RN-SRV-27: `/api/relatorio_temp` guarda o HTML (texto, até 30 MB, senão `ValueError("Relatorio invalido")`). `GET /relatorio_temp` serve esse HTML com `Content-Security-Policy: sandbox allow-scripts allow-modals allow-popups allow-downloads; connect-src 'none'; form-action 'none'; base-uri 'none'; frame-src 'none'`, `nosniff` e `no-store`. Sem relatório → `<p>Nenhum relatório gerado.</p>`. Sem `allow-same-origin`, um script injetado não lê as APIs; o botão Imprimir continua funcionando. 🟢 `servidor.py:651-655,748-757,887-892`

### Recarga do motor
- RN-SRV-28: `_mtime_motor` = maior mtime entre `calcular.py`, `perfil.py` e todos os `.py` de `calcmetal/`. 🟢 `servidor.py:62-67`
- RN-SRV-29: `recarregar_motor(forcar)`: primeira chamada só registra o mtime (devolve `False`). Depois, se o mtime aumentou ou `forcar`: apaga `calcmetal*` de `sys.modules`, reimporta `secoes`, `geradores`, `arquivo.de_dict` e `verificar`, recarrega `calcular` e `perfil`, zera `_LISTA`, `_SEC_TROCA` e `ESTADO`. Devolve `True`. Sob `TRAVA_MOTOR`. O próprio `servidor.py` não recarrega (mudar o servidor exige reiniciar). 🟢 `servidor.py:70-97`
- RN-SRV-30: recarga automática antes de `/api/calcular`, `/api/otimizar`, `/api/capacidade`, `/api/paineis`, `/api/vento_assistente`, `/api/ligacao`, `/api/lista_material`, `/api/dxf` e `/api/cargas_vento`. Forçada em `/api/recarregar`. 🟢 `servidor.py:785-787`

### Lista de perfis
- RN-SRV-31: se existir `C:\Program Files\Stabile\mCalcLSF\Perfis\Listas\Perfis.vis` (cp1252), lê os grupos U, UENR, CART, ZS, L, BOX, TUBO e CA e monta os nomes `U`, `Ue`, `Cr`, `Ze`, `L`, `BOX`, `TUBO`, `CA`. Acrescenta `2L…`, `2U…` e `CU…` derivados, todo o `S.catalogo()` (`' X '` → `' x '`) e barras `RED`/`2RED` (CA-50/CA-60 de 5 a 32 mm; polegadas de 6,35 a 50,8 mm). Ordena por família e dimensões. Cache em `_LISTA` até a recarga. 🟢 `servidor.py:100-130`
- RN-SRV-32: sem o mCalcLSF instalado, ficam só catálogo, compostos derivados e barras redondas. 🟢
- RN-SRV-33: `GET /api/perfis` devolve `nomes` (perfis do usuário primeiro, ordem alfabética sem caixa, depois a lista), `itens` agrupados ("Meus perfis" ★ primeiro, prefixo desconhecido em `Outros`) e `grupos` (`GRUPOS`). 🟢 `servidor.py:132-153,749-751`

### Rotas de cálculo (resumo; detalhe no `design.md`)
- RN-SRV-34: `/api/otimizar` não altera `ESTADO`; devolve cópia do modelo com as `secao` trocadas e pesos em kg (kN × 1000/9,80665). 🟢 `servidor.py:271-283`
- RN-SRV-35: `/api/trocar_perfil` é uma **prévia** com os esforços atuais da barra, sem refazer a análise; `confiavel` só quando a barra é rotulada em My e Mz nas duas pontas. Pré-filtro N/(A·fyd) + My/(k·Wy·fyd) + Mz/(k·Wz·fyd) ≤ 1, fyd = fy/1,1, k = 1,0 (NBR 14762) ou 1,7 (laminados). Para com 8 aprovados ou 20 s. 🟢 `servidor.py:422-487`
- RN-SRV-36: `/api/capacidade` exige 0 < L ≤ 100 m; aço padrão ASTM A36; γ padrão 1,4; até 5 perfis de comparação (erro num deles não derruba o resto); curva com no máximo 200 pontos. 🟢 `servidor.py:539-577`
- RN-SRV-37: `/api/vento_assistente` com modelo sem pilares exige h e z informados (devolve `pendente`): as cotas do modelo não são as da edificação e subestimariam S2 e q. 🟢 `servidor.py:174-225`
- RN-SRV-38: `/api/geometrias` processa no máximo 500 nomes; perfil inválido vira `{erro}` sem derrubar os outros. 🟢 `servidor.py:861-868`
- RN-SRV-39: `/api/perfil_salvar` e `/api/perfil_excluir` limpam o cache FSM do perfil e `_SEC_TROCA`. 🟢 `servidor.py:872-881`

## Requisitos Não Funcionais

| Tipo | Requisito | Evidência | Confiança |
|---|---|---|---|
| Segurança | Só `127.0.0.1`; Host/Origin/Content-Type conferidos; relatório em sandbox | `servidor.py:690-711,651-655` | 🟢 |
| Segurança | Escrita só em `exemplos/`; importação `.lsf` só de pastas permitidas | `servidor.py:48-52,664-683` | 🟢 |
| Concorrência | Uma thread por requisição; `TRAVA` protege `VIVO` e a leitura de `ESTADO.res` | `servidor.py:26,729,793,889` | 🟢 |
| Concorrência | Recarga do motor não espera requisições em andamento | `servidor.py:70-97` | 🟡 |
| Dependências | Só biblioteca padrão + numpy; pywebview só para a janela | imports | 🟢 |
| Portabilidade | Windows (caminhos do mCalcLSF, `MessageBoxW`, `%APPDATA%`) | `servidor.py:100,657`; `janela.py:37` | 🟢 |
| Testes | Só segurança: `tests/test_servidor_seguranca.py` (12 funções, 17 casos). Rotas funcionais sem teste | tests | 🟢 |
| Cache | Estáticos com `no-store` (edição de `web/` vale no próximo F5) | `servidor.py:765` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado que a porta 8765 está ocupada por outro programa
Quando o servidor inicia
Então ele abre na 8766
E grava "http://127.0.0.1:8766/" em .servidor_url

Dado o servidor rodando na porta P
Quando chega um POST com Origin "https://outro.site"
Então a resposta é HTTP 403 com {ok: false, erro: "Origem nao permitida"}
E nenhum efeito é aplicado

Dado o servidor rodando na porta P
Quando chega um POST sem Origin, Host "127.0.0.1:P" e Content-Type "text/plain"
Então a resposta é HTTP 403 com erro "Content-Type deve ser application/json"

Dado o modelo ao vivo na versão 5
Quando o MCP publica um modelo com versao_base 4
Então a resposta é HTTP 409 com conflito true e versao 5
E VIVO não muda

Dado um modelo calculado
Quando a interface pede POST /api/salvar com arq "../fora"
Então a resposta é {ok: false, erro: "Caminho fora da pasta de modelos"}

Dado um HTML com <script> enviado a /api/relatorio_temp
Quando o navegador abre /relatorio_temp
Então a página vem com CSP sandbox sem allow-same-origin
E o script não consegue chamar /api/*

Dado que calcmetal/vento.py foi editado após o último cálculo
Quando a interface chama /api/calcular
Então o motor é recarregado antes do cálculo
E ESTADO anterior é descartado
```

## Prioridade (MoSCoW)

| Requisito | Prioridade |
|---|---|
| Porta livre, `.servidor_url`, proteção Host/Origin, `_dentro` | Must |
| Envelope `{ok, erro, detalhe}` e `_num` | Must |
| `/api/calcular`, `/api/vivo` com controle otimista | Must |
| Recarga do motor sem reiniciar | Should |
| Janela pywebview | Should |
| Lista de perfis do mCalcLSF | Could |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---|---|---|
| `servidor.py` | `criar_servidor`, `liberar_url`, `main`, `Servidor` | 🟢 |
| `servidor.py` | `Manipulador._recusa`, `_json`, `_erro`, `do_GET`, `do_POST` | 🟢 |
| `servidor.py` | `_num`, `_dentro`, `_caminho_lsf`, `_lsf_recentes` | 🟢 |
| `servidor.py` | `recarregar_motor`, `_mtime_motor`, `lista_perfis`, `perfis_agrupados` | 🟢 |
| `servidor.py` | `api_*`, `dados_relatorio` | 🟢 (detalhe em `design.md`) |
| `janela.py` | `main`, `avisar` | 🟢 |
| `tests/test_servidor_seguranca.py` | proteção da correção 23 | 🟢 |
