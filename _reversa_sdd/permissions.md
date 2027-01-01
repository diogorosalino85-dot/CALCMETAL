# Permissões e Acesso — CalcMetal

> Gerado pelo Reversa (Detetive) em 2026-11-29. Nível: completo.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## 1. Resumo

🟢 O CalcMetal **não tem RBAC**: não há login, papéis, sessões nem tokens. É um programa de usuário único, numa máquina local.

O controle de acesso existe em três camadas implícitas:
1. **Rede:** o servidor só escuta em `127.0.0.1` (`servidor.py:833-850`).
2. **Sistema de arquivos:** escrita restrita a `exemplos/` por `_dentro` (`realpath` + prefixo com `os.sep`).
3. **Canal:** cada ponto de entrada (interface, MCP, CLI) expõe um conjunto diferente de operações.

Por isso a matriz abaixo é por **ator / canal**, não por papel.

## 2. Atores

| Ator | Canal | Confiança |
|---|---|---|
| Engenheiro (usuário) | interface web (janela pywebview ou navegador) | total |
| Engenheiro | CLI (`calcular.py`, `perfil.py`, `importar_lsf.py`, `.bat`) | total, com acesso direto ao disco |
| Claude | MCP stdio (`mcp_calcmetal.py`) | operador delegado; mesmas regras de pasta da interface |
| Página web de terceiros aberta no navegador do usuário | POST para `127.0.0.1:<porta>` | **não confiável** 🟡 (ver seção 5) |
| Outro processo local | HTTP local ou edição de `.servidor_url` | não tratado |

## 3. Matriz de operações

Legenda: ✅ permitido · ⛔ não exposto · ⚠️ permitido sem restrição que deveria existir

| Operação | Interface (HTTP) | MCP | CLI | Página externa 🟡 |
|---|---|---|---|---|
| Ler modelo de `exemplos/` | ✅ `/api/modelo` (restrito) | ✅ `abrir_modelo` (restrito) | ✅ qualquer caminho | ⛔ (sem CORS para ler) |
| Gravar modelo | ✅ `/api/salvar` só em `exemplos/`, sobrescreve | ✅ `salvar_modelo` só em `exemplos/`; não sobrescreve sem `sobrescrever` | ✅ grava ao lado do arquivo | ⚠️ dispara `/api/salvar` |
| Gravar relatório | ✅ `/api/relatorio_salvar` (`exemplos/`, qualquer extensão) | ⛔ | ✅ | ⚠️ |
| Ler `.lsf` | ⚠️ `/api/importar_lsf` aceita qualquer caminho | ⛔ | ✅ | ⚠️ dispara leitura |
| Listar `.lsf` recentes | ✅ `%APPDATA%\Stabile64\Lsf1\Lsf.mru` | ⛔ | ⛔ | ⛔ |
| Trocar o modelo vivo | ✅ `POST /api/vivo` | ✅ `publicar` | ⛔ | ⚠️ |
| Calcular / otimizar / ligações / DXF / lista | ✅ | ✅ (menos DXF e ligações automáticas) | ✅ `calcular.py` | ⚠️ (custo de CPU) |
| Recarregar o motor | ✅ `/api/recarregar` | ⛔ (correção 9 pede checagem automática) | ⛔ | ⚠️ |
| Criar / excluir perfil do usuário | ✅ `/api/perfil_salvar`, `/api/perfil_excluir` | ⛔ | ⛔ | ⚠️ |
| Gravar HTML servido na origem local | ✅ `/api/relatorio_temp` | ⛔ | ⛔ | ⚠️ XSS armazenado |
| Regenerar `catalogo.json` | ⛔ | ⛔ | ✅ `importar_catalogo_mcalc.py` (sobrescreve) | ⛔ |
| Ler arquivos estáticos | ✅ só `web/` (🟡 prefixo sem `os.sep`) | ⛔ | — | ⛔ |
| Editar `.reversa/reversa-config.json` | ⛔ | ⛔ | só o usuário, à mão | ⛔ |

## 4. Restrições de dados 🟢

- `exemplos/` é a única pasta gravável pela interface e pelo MCP.
- Arquivos que começam com `_` (ex.: `_claude_atual.json`) ficam fora de `listar_modelos` do MCP.
- `perfis_usuario.json` e `fsm_cache_local.json` são gravados pelo motor fora de `exemplos/` (pasta `calcmetal/dados/`). O `fsm_cache.json` versionado é só lido.
- `.servidor_url` (raiz) é gravado pelo servidor e lido pelo MCP sem verificação: o MCP envia o modelo para qualquer URL escrita ali.

## 5. Achados de segurança local 🟡 (ainda sem decisão do usuário)

Registrados pelo Arqueólogo no módulo `servidor-http`:
1. **Sem checagem de `Origin` nem de `Host`.** O corpo é lido como JSON qualquer que seja o `Content-Type`, então uma página externa envia POST "simples" sem preflight. Ela não lê a resposta, mas dispara os efeitos (gravar, importar, trocar o modelo vivo, recarregar o motor).
2. **XSS armazenado:** `/api/relatorio_temp` guarda HTML arbitrário servido na mesma origem da interface. Somado ao item 1, uma página externa pode injetar script que lê as APIs.
3. **DNS rebinding:** sem checagem de `Host`, um site remoto poderia passar a ler as respostas.
4. `/api/importar_lsf` lê qualquer caminho (só parse).
5. Filtro de estáticos sem `os.sep` no prefixo (pasta irmã `web…` passaria; hoje não existe).
6. Traceback na resposta de erro (aceitável em uso local).

✅ **Decidido pelo usuário (2026-11-29): corrigir já, com prioridade sobre os itens de cálculo (correção 23).**
1. Recusar requisições que alteram dados quando `Origin`/`Host` não forem `localhost`/`127.0.0.1` na porta do servidor.
2. `/relatorio_temp`: o usuário pediu "escapar o HTML". ⚠️ O conteúdo **é** o relatório em HTML, e escapá-lo mostraria o código-fonte em vez do relatório. Alternativa equivalente: aceitar o POST só da própria origem (item 1) e servir a página com `Content-Security-Policy` restritiva. A confirmar na implementação.
3. `/api/importar_lsf`: restringir a upload do arquivo ou a uma pasta permitida.

✅ **Implementado em 2026-11-29** (`servidor.py`; teste `tests/test_servidor_seguranca.py`, 17 casos; suíte completa 159 passando; conferido no Chrome headless):
- `Manipulador._recusa`: todo GET e POST exige `Host` = `127.0.0.1:<porta>` ou `localhost:<porta>`. POST também exige `Origin` ausente (MCP) ou igual à própria origem, recusa `Sec-Fetch-Site: cross-site` e exige `Content-Type: application/json`. Recusa → HTTP 403 `{ok: false, erro}`.
- `/relatorio_temp`: servido com `Content-Security-Policy: sandbox allow-scripts allow-modals allow-popups allow-downloads; connect-src 'none'; ...` (sem `allow-same-origin`). O HTML continua sendo exibido e o botão Imprimir funciona; um script injetado não lê as APIs. POST aceita só texto até 30 MB.
- `/api/importar_lsf`: `_caminho_lsf` aceita só arquivo `.lsf` existente dentro da pasta do usuário, da pasta do projeto, das pastas de `CALCMETAL_PASTAS_LSF` (separadas por `;`) ou da lista de recentes do mCalcLSF.
- Filtro de estáticos com `os.sep` no prefixo.
- O `servidor.py` não recarrega sozinho: é preciso reiniciar a interface aberta.

Texto original da sugestão: recusar requisições cujo `Host` não seja `127.0.0.1:<porta>`/`localhost:<porta>` e cujo `Origin`, quando presente, não seja a própria origem; exigir `Content-Type: application/json`; servir `/relatorio_temp` só para a própria interface.

## 6. Política do Reversa (fora do produto)

`.reversa/reversa-config.json`: `allowLegacyEdits: true`, `allowedPaths: []`. O projeto foi liberado inteiro pelo usuário em 2026-11-27. Vale para agentes do Reversa, não para o CalcMetal.
