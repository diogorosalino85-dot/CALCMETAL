# Inventário — CalcMetal

> Gerado pelo Reversa (Scout) em 2026-11-27. Nível de documentação: completo.
> Escala: 🟢 CONFIRMADO (lido no código) · 🟡 INFERIDO · 🔴 LACUNA

## Visão geral

🟢 CalcMetal é um programa local, em Python, para **análise estrutural 3D e dimensionamento de perfis de aço**:
- análise linear elástica de pórticos espaciais (método da rigidez direta, elemento de 12 GDL), com 2ª ordem;
- dimensionamento: NBR 14762:2010 (formados a frio: MRD + Método das Faixas Finitas) e NBR 8800:2024 (laminados/soldados);
- ações e combinações NBR 8681:2003, vento NBR 6123:2023;
- painéis de carga, cargas móveis, otimização de perfis, ligações, lista de material e exportação DXF.

Três formas de uso, todas sobre o mesmo pacote `calcmetal/`:
1. **Interface gráfica web local** (`servidor.py` + `web/`), aberta em janela própria (`janela.py`, pywebview) ou no navegador.
2. **CLI** (`calcular.py`, `perfil.py`) e atalhos `.bat` para arrastar arquivos.
3. **Servidor MCP** (`mcp_calcmetal.py`) para o Claude modelar e calcular, sincronizado com a interface aberta.

## Estrutura de pastas

```
CalcMetal/
├── calcmetal/                 pacote principal (núcleo de cálculo)
│   ├── modelo.py              modelo estrutural (nós, barras, seções, materiais) — unidades kN, m, rad
│   ├── arquivo.py             leitura do JSON próprio do CalcMetal
│   ├── elemento.py            elemento de pórtico espacial Euler-Bernoulli (12 GDL)
│   ├── analise.py             análise linear (rigidez direta), resultados, ErroAnalise
│   ├── secoes.py              propriedades geométricas e construtores por tipo de perfil
│   ├── materiais.py           aços usuais (fy, fu)
│   ├── acoes.py               classificação de casos e combinações ELU/ELS (NBR 8681)
│   ├── vento.py               NBR 6123:2023 (maior módulo, 1021 linhas)
│   ├── paineis.py             painéis/diafragmas de carga por área
│   ├── moveis.py              cargas móveis (trem-tipo)
│   ├── otimizar.py            troca automática pelo perfil mais leve da família
│   ├── capacidade.py          calculadora rápida de barra isolada
│   ├── ligacoes.py            parafusos, solda de filete, placa de base
│   ├── lista_material.py      lista de material e plano de corte
│   ├── dxf.py                 exportação DXF R12
│   ├── geradores.py           geradores paramétricos (galpão, treliça)
│   ├── dimensionamento/
│   │   ├── comum.py           flambagem global, Cb, módulo plástico, curvas chi
│   │   ├── fsm.py             Método das Faixas Finitas (local/distorcional)
│   │   ├── nbr14762.py        formados a frio (MRD, Anexo C)
│   │   ├── nbr8800.py         laminados/soldados
│   │   └── verificar.py       verificação ELU/ELS de todas as barras
│   └── dados/
│       ├── catalogo.json      catálogo de perfis (≈109 KB)
│       ├── fsm_cache.json     cache de tensões críticas FSM (≈110 KB)
│       └── perfis_usuario.json perfis criados pelo usuário
├── web/                       interface gráfica (HTML/CSS/JS puro, sem build)
│   ├── index.html, app.css
│   ├── app.js (2178 l.), cad.js (1321 l.)  editor/CAD do modelo
│   ├── vento.js, memoria_vento.js           assistente e memória de vento
│   ├── relatorio.js                          relatório
│   ├── vinculos.js, paineis.js, camadas.js, calculadora.js, ferramentas.js, unidades.js
├── ferramentas/               utilitários de importação e conferência
│   ├── importar_lsf.py        importa projeto .lsf do mCalcLSF
│   ├── importar_catalogo_mcalc.py gera catalogo.json a partir do mCalcLSF
│   ├── conferir_exercicios.py confere motores contra exercícios resolvidos
│   └── verificar_fsm.py       confere FSM contra teoria de placas/Euler
├── tests/                     12 arquivos pytest
├── exemplos/                  modelos JSON e saídas (CSV, TXT); exemplos/importados/ = vindos do .lsf
├── servidor.py                servidor HTTP local da interface (API /api/*)
├── janela.py                  janela própria via pywebview
├── mcp_calcmetal.py           servidor MCP stdio (JSON-RPC 2.0)
├── calcular.py                CLI: calcula um JSON e gera relatório
├── perfil.py                  CLI: consulta de perfis
├── perfis.html                página auxiliar de perfis
├── *.bat                      atalhos Windows
├── COMO USAR.txt              manual do usuário
└── .mcp.json, .servidor_url   configuração MCP e URL do servidor ativo
```

## Linguagens

| Linguagem | Arquivos | Linhas aprox. |
|-----------|----------|---------------|
| Python    | 36 (22 pacote, 5 raiz, 4 ferramentas, 12 testes — inclui `__init__`) | ≈ 8.300 (sem testes) |
| JavaScript | 11 | ≈ 5.800 |
| HTML / CSS | 2 + 1 | ≈ 570 |
| JSON (dados/exemplos) | 3 em `dados/` + ≈ 25 exemplos | — |
| Batch (.bat) | 4 | — |

Linguagem principal: **Python 3.13** (🟢 `.venv`, Python 3.13.3).

## Pontos de entrada

| Arquivo | Tipo | Como é chamado |
|---------|------|----------------|
| `janela.py` | app desktop (pywebview) | `abrir_interface.bat` → `pythonw janela.py` |
| `servidor.py` | servidor HTTP local | `abrir_no_navegador.bat`; também usado por `janela.py` |
| `mcp_calcmetal.py` | servidor MCP stdio | `.mcp.json` (servidor `calcmetal`) |
| `calcular.py` | CLI | `calcular.bat` (arrastar .json); `python calcular.py modelo.json [--detalhado]` |
| `ferramentas/importar_lsf.py` | CLI de importação | `importar_e_calcular.bat` (arrastar .lsf) |
| `perfil.py` | CLI | consulta de perfis |

### Servidor HTTP (`servidor.py`)
- 🟢 Porta `PORTA = 8765`, somente conexões locais, grava apenas dentro da pasta do projeto.
- 🟡 `.servidor_url` contém `http://127.0.0.1:8766/`: provavelmente porta alternativa quando 8765 está ocupada, gravada para o MCP achar a interface.
- 🟢 Rotas GET: `/api/vivo`, `/api/arquivos`, `/api/modelo`, `/api/perfil`, `/api/perfis`, `/api/familias`, `/api/lsf_recentes`, `/api/acos`.
- 🟢 Rotas POST: `/api/recarregar`, `/api/calcular`, `/api/vivo`, `/api/resultado`, `/api/paineis`, `/api/cargas_vento`, `/api/ligacao`, `/api/lista_material`, `/api/dxf`, `/api/capacidade`, `/api/otimizar`, `/api/trocar_perfil`, `/api/salvar`, `/api/importar_lsf`, `/api/combinacoes`, `/api/vento_assistente`, `/api/geometrias`, `/api/perfil_previa`, `/api/perfil_salvar`, `/api/perfil_excluir`, `/api/gerar`, `/api/relatorio_temp`, `/api/relatorio_salvar`.

### Servidor MCP (`mcp_calcmetal.py`)
- 🟢 Transporte stdio, JSON-RPC 2.0, sem dependências externas de MCP.
- 🟢 Sincroniza com a interface via `/api/vivo` (modelo "vivo" compartilhado).
- 🟢 Ferramentas (`t_*`): estado, ler_modelo, novo_modelo, definir_modelo, atualizar_campos, gerar_galpao, gerar_trelica, listar_modelos, abrir_modelo, salvar_modelo, adicionar_nos, adicionar_barras, editar_nos, editar_barras, dividir_barra, remover, definir_acoes, adicionar_cargas, remover_cargas, ligacao, lista_material, calcular, resultado_barra, otimizar_perfis, buscar_perfis, propriedades_perfil.

## Configuração

- `.mcp.json`: registra o servidor MCP com caminhos absolutos para `.venv` e `mcp_calcmetal.py`.
- `.servidor_url`: URL do servidor de interface em execução.
- Sem `.env`, sem arquivo de configuração de aplicação.

## CI/CD e Docker

- 🟢 Nenhum: sem `.github/`, sem Dockerfile, sem docker-compose.
- 🟢 Sem repositório Git (sem histórico para arqueologia).

## Dados / persistência (superficial)

Não há banco de dados. Persistência em arquivos:
- Modelos: JSON próprio (`arquivo.py`), em `exemplos/` e `exemplos/importados/`.
- Saídas do cálculo: `*_resultado.txt`, `*_dimensionamento.csv`, `*_envoltoria.csv`, `*_materiais.csv`.
- Catálogo de perfis: `calcmetal/dados/catalogo.json`; perfis do usuário: `perfis_usuario.json`; cache FSM: `fsm_cache.json`.
- Entrada externa: arquivos `.lsf` (formato TEXT4 do mCalcLSF).

## Testes

- 🟢 Framework: **pytest 9.2.0**.
- 🟢 12 arquivos em `tests/`: ações/vento, análise, cargas móveis, dimensionamento, exercícios do livro, geradores, MCP, painéis, regressão, seções, segunda ordem, tirantes.
- 🟢 `ferramentas/conferir_exercicios.py` e `verificar_fsm.py` conferem os motores contra resultados de referência.
- 🟡 Cobertura: boa no núcleo de cálculo; sem testes para a interface web (JS) nem para `servidor.py`.

## Dependências externas ao projeto

- 🔴 `lsf_reader` (leitor do formato TEXT4) fica **fora** da pasta do projeto, em `Desktop/CALC/lsf_reader.py`. `importar_lsf.py` o encontra acrescentando `..\..` ao `sys.path`. Quem copiar só a pasta CalcMetal perde a importação de `.lsf`.
- 🟡 `importar_catalogo_mcalc.py` depende da instalação local do mCalcLSF.

## Módulos identificados

1. `modelo-e-arquivo` — modelo, materiais, leitura JSON
2. `analise` — elemento, análise linear e 2ª ordem
3. `secoes` — propriedades de seções e catálogo
4. `dimensionamento` — NBR 14762, NBR 8800, FSM, verificação
5. `acoes` — combinações NBR 8681
6. `vento` — NBR 6123
7. `cargas` — painéis e cargas móveis
8. `otimizacao` — otimizar perfis e capacidade de barra isolada
9. `ligacoes` — parafusos, solda, placa de base
10. `saidas` — lista de material, DXF, relatório (calcular.py)
11. `geradores` — galpão e treliça paramétricos
12. `servidor-http` — API local da interface
13. `mcp` — servidor MCP
14. `interface-web` — front-end em `web/`
15. `importacao` — `.lsf` e catálogo mCalcLSF
