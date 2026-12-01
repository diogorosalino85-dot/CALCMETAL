# Servidor HTTP Local e Janela Própria, Questões em Aberto

> Unit `servidor-http` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

Os seis achados de segurança do Archaeologist (Origin/Host, XSS em `/relatorio_temp`, DNS rebinding, `/api/importar_lsf` em qualquer caminho, prefixo dos estáticos sem `os.sep`) foram resolvidos pela correção 23 (2026-11-29) e não se repetem aqui. O traceback na resposta de erro continua, aceito para uso local.

## Q-01 🟡 Recarga do motor apaga o resultado em uso pela tela

**Fato (🟢):** `recarregar_motor` zera `ESTADO`. `/api/dxf` e `/api/lista_material` recarregam antes de rodar; `/api/resultado`, `/api/trocar_perfil` e `/api/ligacoes_auto` não recarregam, mas dependem de `ESTADO`. Depois de editar um `.py` do motor, um DXF ou lista de material apaga o cálculo, e a próxima troca de perfil ou consulta de resultado dá "Calcule o modelo primeiro" com a tela ainda mostrando resultados.

**Risco:** baixo (só durante desenvolvimento do motor), mas confuso. Também o DXF gerado nesse momento sai sem taxas.

**Pergunta:** a recarga deve preservar `ESTADO` (e marcar "resultado de versão anterior do motor") ou a interface deve recalcular sozinha ao receber `recarregou`?

**Sugestão do Redator:** a recarga não zera `ESTADO`; só o próximo `/api/calcular` o substitui.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 `/api/relatorio_salvar` sem cálculo

**Fato (🟢):** sem cálculo anterior, `r = None` e `r['texto']` levanta `TypeError: 'NoneType' object is not subscriptable`, devolvido como erro genérico. O nome do arquivo aceita qualquer extensão (dentro de `exemplos/`). Também grava o texto do último cálculo de **qualquer** cliente, que pode não ser o modelo aberto.

**Pergunta:** trocar por `ValueError('Calcule o modelo primeiro')` e forçar `.txt`?

**Sugestão do Redator:** sim às duas.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 `/api/gerar` com tipo desconhecido

**Fato (🟢):** o despacho é `{'galpao': ..., 'trelica': ...}[corpo['tipo']]`. Tipo `xyz` → erro `'xyz'` (texto de `KeyError`), sem dizer o que é válido.

**Pergunta:** devolver `ValueError("Tipo de gerador desconhecido: xyz (use galpao ou trelica)")`?

**Sugestão do Redator:** sim. Ligado a `geradores/Q-02`.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Recarga concorrente com cálculos em andamento

**Fato (🟢):** `ThreadingHTTPServer` atende em paralelo. `recarregar_motor` apaga `calcmetal*` de `sys.modules` sob `TRAVA_MOTOR`, mas os cálculos não pegam essa trava. Um cálculo em curso pode misturar módulos antigos e novos.

**Risco:** baixo (só ao editar o motor com a interface aberta e um cálculo rodando).

**Pergunta:** vale um bloqueio leitor/escritor (cálculos leem, recarga escreve)?

**Sugestão do Redator:** não por ora; registrar como limitação conhecida.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-05 🟡 `ESTADO` único para todos os clientes

**Fato (🟢):** o último `/api/calcular` de qualquer cliente (duas abas, janela + navegador) vira a base de resultados, troca de perfil, soldas, taxas do DXF e relatório salvo. `ESTADO['relatorio_html']` é gravado sem `TRAVA`.

**Pergunta:** aceitar como limitação (um usuário, uma janela) ou guardar o resultado por modelo/sessão?

**Sugestão do Redator:** aceitar e documentar; o MCP já usa `VIVO`, não `ESTADO`.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-06 🟡 Docstring da janela e falta de testes funcionais

**Fato (🟢):** a docstring de `janela.py` diz "cai para o navegador padrão", mas o código só mostra a mensagem indicando `abrir_no_navegador.bat`. As rotas funcionais do servidor não têm teste (só `test_servidor_seguranca.py`).

**Pergunta:** (a) abrir o navegador automaticamente na falha ou corrigir a docstring? (b) criar testes de fumaça das rotas principais (`calcular`, `vivo`, `salvar`, `resultado`)?

**Sugestão do Redator:** (a) abrir o navegador, como a docstring promete; (b) sim, com o servidor numa porta livre em thread.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
