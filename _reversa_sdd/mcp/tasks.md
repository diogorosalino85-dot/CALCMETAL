# Servidor MCP do CalcMetal, Tarefas de Implementação

> Unit `mcp` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `modelo-e-arquivo` (`de_dict` e formato JSON do modelo).
- [ ] Unit `servidor-http` (`/api/vivo` com versão e 409, `.servidor_url`, `recarregar_motor`, `api_otimizar`, `lista_perfis`).
- [ ] Unit `saidas` (`calcular.executar`, `lista_material.lista`).
- [ ] Units `secoes`, `geradores`, `ligacoes`, `otimizacao`.

## Tarefas

- [ ] T-01, Implementar o canal stdio e o laço JSON-RPC
  - Origem no legado: `mcp_calcmetal.py:24-25,910-942`
  - Critério de pronto: RN-MCP-01 a 03 e 07; `print` do motor sai no stderr; notificação não responde; JSON inválido ignorado
  - Confiança: 🟢

- [ ] T-02, Implementar `tratar` (`initialize`, `ping`, `tools/list`, `tools/call`) e os códigos de erro
  - Origem no legado: `mcp_calcmetal.py:876-907`
  - Critério de pronto: RN-MCP-04 a 06; cenários "inicialização", "ferramenta desconhecida"; `tests/test_mcp.py::test_protocolo`
  - Confiança: 🟢

- [ ] T-03, Montar a tabela `FERRAMENTAS` e `_ferramentas_json` com os 26 esquemas
  - Origem no legado: `mcp_calcmetal.py:733-850`
  - Critério de pronto: `tools/list` devolve 26 ferramentas com `inputSchema` válido; `POR_NOME` cobre todas
  - Confiança: 🟢

- [ ] T-04, Implementar a recarga do motor antes de cada ferramenta
  - Origem no legado: `mcp_calcmetal.py:868-893`, `servidor.py:62-97`
  - Critério de pronto: RN-MCP-08 a 11; `test_recarrega_motor_antes_de_cada_ferramenta`, `test_motor_com_erro_vira_erro_da_ferramenta`, `test_recarga_real_troca_o_modulo`
  - Confiança: 🟢

- [ ] T-05, Implementar `_url`, `_http`, `obter`, `_vazio` e `_validar`
  - Origem no legado: `mcp_calcmetal.py:52-107,136-143`
  - Critério de pronto: RN-MCP-12 a 17 e 20; sem `.servidor_url` cai para `_claude_atual.json`; 409 devolve o corpo
  - Confiança: 🟢

- [ ] T-06, Implementar `publicar` com controle otimista e repetição em `Conflito`
  - Origem no legado: `mcp_calcmetal.py:80-82,110-133,894-900`
  - Critério de pronto: RN-MCP-18 e 19; cenários "edição concorrente" e "conflito persistente"
  - Confiança: 🟢

- [ ] T-07, Implementar as utilidades de geometria (`_no_em`, `_ref_no`, rótulas, `_resumo`, `_compactar`)
  - Origem no legado: `mcp_calcmetal.py:146-226`
  - Critério de pronto: RN-MCP-21 a 25; `_compactar([1,2,3,5]) == "1-3, 5"`
  - Confiança: 🟢

- [ ] T-08, Implementar as ferramentas de leitura e de modelo (`estado`, `ler_modelo`, `novo_modelo`, `definir_modelo`, `atualizar_campos`, `gerar_galpao`, `gerar_trelica`)
  - Origem no legado: `mcp_calcmetal.py:229-300`
  - Critério de pronto: RN-MCP-48; `atualizar_campos` recusa `nos`/`barras`
  - Confiança: 🟢

- [ ] T-09, Implementar `adicionar_nos`, `adicionar_barras`, `editar_nos`, `editar_barras` (com `remover`)
  - Origem no legado: `mcp_calcmetal.py:300-433`
  - Critério de pronto: RN-MCP-26 a 29; `test_editar_barras_remover_campos`; `null` não apaga
  - Confiança: 🟢

- [ ] T-10, Implementar `dividir_barra` com validação e redistribuição de cargas
  - Origem no legado: `mcp_calcmetal.py:436-530`
  - Critério de pronto: RN-MCP-30 a 32; `test_dividir_barra_valida_entrada`; cenário "rótulas e carga concentrada"; trapezoidal interpolada por trecho
  - Confiança: 🟢

- [ ] T-11, Implementar `remover`
  - Origem no legado: `mcp_calcmetal.py` (`t_remover`)
  - Critério de pronto: RN-MCP-33; carga móvel que passa por barra removida é apagada inteira
  - Confiança: 🟢

- [ ] T-12, Implementar `definir_acoes`, `adicionar_cargas`, `remover_cargas`
  - Origem no legado: `mcp_calcmetal.py` (`t_definir_acoes`, `t_adicionar_cargas`, `t_remover_cargas`)
  - Critério de pronto: RN-MCP-34 a 36; aviso de caso sem classificação
  - Confiança: 🟢

- [ ] T-13, Implementar `calcular` e `resultado_barra`
  - Origem no legado: `mcp_calcmetal.py:634-699`
  - Critério de pronto: RN-MCP-37 a 40; `test_fluxo_modelagem_e_calculo`; com Q-01 resolvida, barra com taxa 0,000 fica no fim da lista
  - Confiança: 🟢

- [ ] T-14, Implementar `otimizar_perfis`, `buscar_perfis`, `propriedades_perfil`, `ligacao`, `lista_material`
  - Origem no legado: `mcp_calcmetal.py:617-632,702-730`
  - Critério de pronto: RN-MCP-41 a 44; `buscar_perfis("Ue 150x60")` só devolve nomes com `ue`, `150` e `60`
  - Confiança: 🟢

- [ ] T-15, Implementar `listar_modelos`, `abrir_modelo`, `salvar_modelo` restritos a `exemplos/`
  - Origem no legado: `mcp_calcmetal.py` (`_dentro`, `t_listar_modelos`, `t_abrir_modelo`, `t_salvar_modelo`)
  - Critério de pronto: RN-MCP-45 a 47; `test_salvar_nao_sobrescreve`; `../fora` recusado
  - Confiança: 🟢

- [ ] T-16, Escrever o texto `INSTRUCOES` e o registro `.mcp.json`
  - Origem no legado: `mcp_calcmetal.py:29-49`, `.mcp.json`, `COMO USAR.txt:94-106`
  - Critério de pronto: `initialize` traz as convenções; o Claude Code lista o servidor `calcmetal`
  - Confiança: 🟢

- [ ] T-17, Cobrir com testes o que hoje não tem teste
  - Origem no legado: `tests/test_mcp.py` (8 testes)
  - Critério de pronto: testes para conflito 409 com repetição, `otimizar_perfis`, trapezoidal em `dividir_barra`, `remover_cargas`, ordenação de `calcular` com taxa 0
  - Confiança: 🟡
