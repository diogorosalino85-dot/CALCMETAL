# Code/Spec Matrix — CalcMetal

> Gerado pelo Reversa (Redator) em 2026-11-30. Escala de cobertura:
> 🟢 regras extraídas com citação de arquivo:linha na unit · 🟡 citado como apoio/integração, sem regras próprias detalhadas · n/a sem unit (candidato a análise adicional)
> Coluna "Também citado em" = units que referenciam o arquivo como dependência (ver `spec-impact-matrix.md`).
> Fora do escopo: `.venv/`, `__pycache__/`, `.pytest_cache/`, `exemplos/` (21 modelos JSON de entrada, dados e não código), `.reversa/`, `.claude/`, `.agents/`, `_reversa_*`.

## 1. Núcleo `calcmetal/`

| Arquivo do legado | Linhas | Unit correspondente | Cobertura | Também citado em |
|---|---:|---|---|---|
| `calcmetal/__init__.py` | 5 | `modelo-e-arquivo/` | 🟢 | |
| `calcmetal/modelo.py` | 227 | `modelo-e-arquivo/` | 🟢 | acoes, cargas |
| `calcmetal/arquivo.py` | 120 | `modelo-e-arquivo/` | 🟢 | acoes, cargas, vento, importacao |
| `calcmetal/materiais.py` | 20 | `modelo-e-arquivo/` | 🟢 | importacao |
| `calcmetal/elemento.py` | 146 | `analise/` | 🟢 | dimensionamento |
| `calcmetal/analise.py` | 780 | `analise/` | 🟢 | cargas, vento |
| `calcmetal/secoes.py` | 765 | `secoes/` | 🟢 | |
| `calcmetal/dados/catalogo.json` | 9401 | `secoes/` | 🟢 | importacao (gerado por `importar_catalogo_mcalc.py`) |
| `calcmetal/dados/perfis_usuario.json` | 18 | `secoes/` | 🟢 | |
| `calcmetal/dados/fsm_cache.json` | 0 | `dimensionamento/` | 🟢 | cache em tempo de execução (vazio no repositório) |
| `calcmetal/dimensionamento/__init__.py` | 1 | `dimensionamento/` | 🟢 | pacote vazio |
| `calcmetal/dimensionamento/comum.py` | 224 | `dimensionamento/` | 🟢 | |
| `calcmetal/dimensionamento/fsm.py` | 213 | `dimensionamento/` | 🟢 | |
| `calcmetal/dimensionamento/nbr14762.py` | 248 | `dimensionamento/` | 🟢 | |
| `calcmetal/dimensionamento/nbr8800.py` | 235 | `dimensionamento/` | 🟢 | |
| `calcmetal/dimensionamento/verificar.py` | 355 | `dimensionamento/` | 🟢 | |
| `calcmetal/acoes.py` | 136 | `acoes/` | 🟢 | ligacoes |
| `calcmetal/vento.py` | 1023 | `vento/` | 🟢 | acoes, cargas, servidor-http |
| `calcmetal/paineis.py` | 383 | `cargas/` | 🟢 | |
| `calcmetal/moveis.py` | 203 | `cargas/` | 🟢 | acoes |
| `calcmetal/otimizar.py` | 179 | `otimizacao/` | 🟢 | dimensionamento |
| `calcmetal/capacidade.py` | 313 | `otimizacao/` | 🟢 | dimensionamento |
| `calcmetal/ligacoes.py` | 213 | `ligacoes/` | 🟢 | |
| `calcmetal/detalhamento.py` | 647 | `ligacoes/` | 🟢 | saidas, dimensionamento, vento |
| `calcmetal/lista_material.py` | 440 | `saidas/` | 🟢 | ligacoes |
| `calcmetal/dxf.py` | 83 | `saidas/` | 🟢 | |
| `calcmetal/geradores.py` | 220 | `geradores/` | 🟢 | |

## 2. Pontos de entrada e serviços (raiz)

| Arquivo do legado | Linhas | Unit correspondente | Cobertura | Também citado em |
|---|---:|---|---|---|
| `calcular.py` | 273 | `saidas/` | 🟢 | analise, dimensionamento, acoes, mcp, servidor-http |
| `perfil.py` | 123 | `secoes/` | 🟢 | mcp, servidor-http |
| `servidor.py` | 953 | `servidor-http/` | 🟢 | todas as units de cálculo, interface-web, mcp |
| `janela.py` | 48 | `servidor-http/` | 🟢 | interface-web |
| `mcp_calcmetal.py` | 942 | `mcp/` | 🟢 | geradores, ligacoes, otimizacao, saidas, servidor-http |
| `.mcp.json` | 8 | `mcp/` | 🟢 | |
| `perfis.html` | 15 | `secoes/` | 🟡 | página auxiliar do catálogo |
| `abrir_interface.bat` | 5 | `servidor-http/` | 🟡 | interface-web |
| `abrir_no_navegador.bat` | 6 | `servidor-http/` | 🟡 | |
| `calcular.bat` | 9 | n/a | n/a | atalho de arrastar `.json` para `calcular.py` (citado só em `inventory.md`) |
| `importar_e_calcular.bat` | 15 | n/a | n/a | atalho `.lsf` → `importar_lsf.py` → `calcular.py` (citado só em `inventory.md`) |
| `COMO USAR.txt` | — | `mcp/` | 🟡 | manual do usuário, citado como referência |
| `CLAUDE.md` | 38 | n/a | n/a | instrução do Reversa, não é código do produto |

## 3. Interface web `web/`

| Arquivo do legado | Linhas | Unit correspondente | Cobertura | Também citado em |
|---|---:|---|---|---|
| `web/index.html` | 226 | `interface-web/` | 🟢 | servidor-http |
| `web/app.css` | 350 | `interface-web/` | 🟢 | |
| `web/app.js` | 2225 | `interface-web/` | 🟢 | acoes, geradores, importacao, servidor-http |
| `web/cad.js` | 1345 | `interface-web/` | 🟢 | |
| `web/camadas.js` | 149 | `interface-web/` | 🟢 | |
| `web/vinculos.js` | 360 | `interface-web/` | 🟢 | |
| `web/vento.js` | 344 | `interface-web/` | 🟢 | vento |
| `web/memoria_vento.js` | 386 | `interface-web/` | 🟢 | vento |
| `web/paineis.js` | 200 | `interface-web/` | 🟢 | |
| `web/calculadora.js` | 286 | `interface-web/` | 🟢 | |
| `web/ferramentas.js` | 288 | `interface-web/` | 🟢 | |
| `web/relatorio.js` | 442 | `interface-web/` | 🟢 | |
| `web/unidades.js` | 52 | `interface-web/` | 🟢 | |

## 4. Ferramentas `ferramentas/`

| Arquivo do legado | Linhas | Unit correspondente | Cobertura | Também citado em |
|---|---:|---|---|---|
| `ferramentas/importar_lsf.py` | 184 | `importacao/` | 🟢 | servidor-http |
| `ferramentas/importar_catalogo_mcalc.py` | 83 | `importacao/` | 🟢 | secoes |
| `ferramentas/revit_calcmetal.py` | 300 | `exportador-revit/` | 🟢 | |
| `ferramentas/revit_extrair.py` | 147 | `exportador-revit/` | 🟢 | |
| `ferramentas/verificar_fsm.py` | 21 | `dimensionamento/` | 🟡 | ferramenta manual de conferência |
| `ferramentas/conferir_exercicios.py` | 179 | n/a | n/a | confere `nbr8800`/`analise` contra exercícios resolvidos (citado só em `architecture.md` e `inventory.md`) |

## 5. Testes `tests/`

Testes não têm unit própria. A coluna indica a unit cujas regras o teste exercita.

| Arquivo de teste | Linhas | Unit(s) exercitada(s) | Citado na spec |
|---|---:|---|---|
| `tests/test_analise.py` | 185 | analise | 🟢 |
| `tests/test_segunda_ordem.py` | 124 | analise | 🟢 |
| `tests/test_tirantes.py` | 40 | analise | 🟢 |
| `tests/test_secoes.py` | 179 | secoes | 🟢 |
| `tests/test_dimensionamento.py` | 222 | dimensionamento | 🟢 |
| `tests/test_exercicios_livro.py` | 78 | analise, dimensionamento | 🟢 |
| `tests/test_regressao.py` | 237 | analise, dimensionamento, otimizacao | 🟢 |
| `tests/test_acoes_vento.py` | 141 | acoes, vento, modelo-e-arquivo | 🟢 |
| `tests/test_paineis.py` | 161 | cargas, vento, modelo-e-arquivo | 🟢 |
| `tests/test_cargas_moveis.py` | 95 | cargas, modelo-e-arquivo | 🟢 |
| `tests/test_ligacoes.py` | 101 | ligacoes (correção 1, RN-LIG-08) | 🟡 (não citado pelo nome) |
| `tests/test_detalhamento.py` | 177 | ligacoes, saidas | 🟢 |
| `tests/test_geradores.py` | 73 | geradores, modelo-e-arquivo | 🟢 |
| `tests/test_mcp.py` | 129 | mcp, otimizacao, saidas | 🟢 |
| `tests/test_servidor_seguranca.py` | 138 | servidor-http, importacao | 🟢 |
| `tests/test_vivo_versao.py` | 76 | servidor-http, mcp (correção 10, versão otimista em `/api/vivo`) | 🟡 (não citado pelo nome) |
| `tests/test_importar_lsf.py` | 74 | importacao | 🟢 |
| `tests/test_revit_calcmetal.py` | 83 | exportador-revit | 🟢 |

Units sem teste dedicado: `interface-web` (Q-06, sem testes de JavaScript), `saidas` parcial (Q-05, `executar` e `dxf`), `otimizacao` parcial (Q-04, calculadora).

## 6. Resumo de cobertura

| Grupo | Arquivos | 🟢 | 🟡 | n/a |
|---|---:|---:|---:|---:|
| Núcleo `calcmetal/` | 27 | 27 | 0 | 0 |
| Raiz | 13 | 6 | 4 | 3 |
| `web/` | 13 | 13 | 0 | 0 |
| `ferramentas/` | 6 | 4 | 1 | 1 |
| **Código do produto (sem testes)** | **59** | **50** | **5** | **4** |
| `tests/` | 18 | 16 | 2 | 0 |

- Arquivos do produto mapeados a alguma unit: 55 de 59 (**93 %**). Por linhas de código, acima de 99 %.
- Os 4 `n/a` são periféricos: 2 atalhos `.bat`, `CLAUDE.md` (do Reversa) e `conferir_exercicios.py`.
- Candidato a análise adicional: `ferramentas/conferir_exercicios.py`, por ser a única conferência numérica contra literatura fora da suíte `pytest`. Avaliar se migra para `tests/test_exercicios_livro.py`.
- Unit `exportador-revit` cobre também a extensão pyRevit do usuário, que fica fora do projeto e não entra nesta contagem.
