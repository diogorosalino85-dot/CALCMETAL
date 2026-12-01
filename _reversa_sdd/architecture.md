# Arquitetura — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Nível: completo.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Diagramas: `c4-context.md`, `c4-containers.md`, `c4-components.md`, `erd-complete.md`. Impacto: `traceability/spec-impact-matrix.md`. Decisões: `adrs/`.

## 1. Visão geral

🟢 Programa **monolítico local** em Python, com um núcleo de cálculo (`calcmetal/`) e três fachadas que o reaproveitam:

| Fachada | Ponto de entrada | Público |
|---|---|---|
| Interface gráfica | `janela.py` → `servidor.py` → `web/` | engenheiro |
| Linha de comando | `calcular.py`, `perfil.py`, `ferramentas/*.py`, `.bat` | engenheiro |
| MCP | `mcp_calcmetal.py` | Claude |

Estilo: **núcleo funcional + fachadas finas**. O motor não sabe quem o chama. O estado de sessão fica nas fachadas (`ESTADO`/`VIVO` no servidor, `ESTADO` no MCP, `M`/`RES` na interface).

## 2. Fluxo principal de dados 🟢

```mermaid
flowchart LR
    json["JSON do modelo"] --> dedict["arquivo.de_dict<br/>(moveis → paineis → vento → combinações)"]
    dedict --> modelo["Modelo<br/>(kN, m, rad)"]
    modelo --> an["Analise<br/>K, LU, 2ª ordem"]
    an --> env["envoltória ELU / ELS"]
    env --> dim["verificar.dimensionar<br/>NBR 14762 / 8800"]
    dim --> out["relatório texto + CSV<br/>dados do relatório HTML"]
    dim --> otm["otimizar"]
    env --> det["detalhamento (soldas)"]
    det --> lm["lista de material / plano de corte"]
    modelo --> dxf["DXF"]
```

Princípios observados:
- 🟢 **JSON guarda a intenção**: painéis, vento e cargas móveis são expandidos a cada leitura. Mudança de norma no código muda todos os modelos.
- 🟢 **Unidades internas únicas** (kN, m, rad); conversão só na borda.
- 🟢 **Superposição** por caso, com exceções explícitas: tirantes (conjunto ativo) e 2ª ordem (variantes por combinação).
- 🟢 **Avisos em vez de bloqueio** quando há aproximação (grande deslocabilidade, P-δ que não converge, nome suspeito), e **erro** quando o resultado seria inválido (hipostática, alma esbelta 8800, h/b > 6).

## 3. Integrações

| Integração | Direção | Protocolo / formato | Arquivo | Conf. |
|---|---|---|---|---|
| Interface ↔ servidor | bidirecional | HTTP JSON local, `/api/*`; erro como HTTP 200 `{ok:false}`; recusa de segurança HTTP 403 | `servidor.py`, `web/app.js` | 🟢 |
| MCP ↔ Claude | bidirecional | JSON-RPC 2.0 por stdio, protocolo `2024-11-05` (ecoa o do cliente) | `mcp_calcmetal.py` | 🟢 |
| MCP → servidor | saída | HTTP `/api/vivo` com URL de `.servidor_url`, timeout 1,5 s, falha silenciosa | `mcp_calcmetal.py:60` | 🟢 |
| mCalcLSF → CalcMetal | entrada | `.lsf` TEXT4 (cp1252); `Perfis.vis` (texto), `Perfis.geo` (binário `STABILE STPERFIS`); `Lsf.mru` | `ferramentas/importar_*.py`, `../lsf_reader.py`, `servidor.lista_perfis` | 🟢 |
| Revit → CalcMetal | entrada | JSON CalcMetal gerado no pyRevit (API do Revit, não IFC) | `ferramentas/revit_calcmetal.py`, `revit_extrair.py` | 🟢 (🔴 sem spec ainda: correção 24) |
| CalcMetal → CAD | saída | DXF R12 ASCII (`AC1009`), mm | `dxf.py` | 🟢 |
| CalcMetal → planilha | saída | CSV `;`, UTF-8 com BOM, vírgula decimal | `calcular.py`, `lista_material.py`, `detalhamento.py` | 🟢 |
| CalcMetal → navegador | saída | HTML autossuficiente (relatório, memória do vento); `/relatorio_temp` em sandbox CSP | `relatorio.js`, `memoria_vento.js`, `servidor.py` | 🟢 |

Sem webhooks, filas, eventos de rede, nuvem ou banco de dados. 🟢

## 4. Concorrência e estado

- 🟢 `ThreadingHTTPServer`: uma thread por requisição. `TRAVA` protege `ESTADO` e `VIVO`; `TRAVA_MOTOR` protege a recarga.
- 🟡 Recarga do motor apaga `calcmetal*` de `sys.modules` sem esperar requisições em andamento.
- 🟡 `ESTADO` global único: o último cálculo de qualquer cliente vira a base dos endpoints derivados.
- 🔴 Modelo vivo sem controle de versão: último a gravar vence (correção 10).
- 🔴 Dois motores (servidor e MCP), só um recarrega (correção 9).

## 5. Segurança (resumo)
Ver `permissions.md`. Desde 2026-11-29 (correção 23): Host/Origin/Content-Type checados, `/relatorio_temp` em sandbox, `.lsf` restrito a pastas permitidas, filtro de estáticos com `os.sep`. 🟢

## 6. Testes

| Área | Testes | Cobertura |
|---|---|---|
| Análise, 2ª ordem, tirantes | `test_analise`, `test_segunda_ordem`, `test_tirantes` | 🟢 boa |
| Seções, dimensionamento, exercícios de livro, regressão | `test_secoes`, `test_dimensionamento`, `test_exercicios_livro`, `test_regressao` | 🟢 boa |
| Ações, vento, painéis, cargas móveis | `test_acoes_vento`, `test_paineis`, `test_cargas_moveis` | 🟢 |
| Geradores, detalhamento, Revit | `test_geradores`, `test_detalhamento`, `test_revit_calcmetal` | 🟢 |
| MCP | `test_mcp` (3) | 🟡 sem ligação com a interface, otimizar, `remover_cargas` |
| Servidor | `test_servidor_seguranca` (17) | 🟡 só segurança; endpoints de cálculo sem teste |
| Interface web | autoteste `#autoteste` | 🔴 sem testes automatizados de JS |
| Ferramentas de conferência | `conferir_exercicios.py`, `verificar_fsm.py` | 🟢 manuais |

Suíte em 2026-11-29: **159 testes passando**.

## 7. Dívidas técnicas

### Críticas (afetam resultado ou segurança)
| # | Dívida | Onde | Ref. |
|---|---|---|---|
| DT-01 | Motor do MCP não recarrega: números diferentes da tela | `mcp_calcmetal.py` | correção 9 |
| DT-02 | Carga desestabilizante em balanço 1,4 (contra a segurança) | `capacidade.py:124-125` | correções 3, 4 |
| DT-03 | Sem FLT de U/Ue no eixo fraco (Anexo E) | `dimensionamento/` | correção 20 |
| DT-04 | Ligação parafusada longa sem redução | `ligacoes.py:89-92` | correção 1 |
| DT-05 | Banzo inferior de treliça gerada travado em todo nó | `geradores.py` | correção 7 |
| DT-06 | Ponte rolante sem impacto/transversal/longitudinal | `moveis.py` | correção 5 |
| DT-07 | Molas e carga trapezoidal do `.lsf` sem conversão | `importar_lsf.py` | I2, I3, correção 21 |
| DT-08 | `perfis_usuario.json` sem escrita atômica (perda silenciosa) | `secoes.py` | 🔴 sem decisão |

### Estruturais
| # | Dívida | Onde |
|---|---|---|
| DT-10 | Sem `requirements.txt`/`pyproject.toml`; versões só no `.venv` | raiz |
| DT-11 | `lsf_reader.py` fora da pasta do projeto | `../` |
| DT-12 | `.mcp.json` e caminho do mCalcLSF absolutos | raiz, `servidor.py` |
| DT-13 | Estado global e ordem de scripts como contrato na interface; monkey patch em `vinculos.js` | `web/` |
| DT-14 | Rotas em cadeia `if` no servidor (sem tabela de rotas) | `servidor.py` |
| DT-15 | Atributos dinâmicos fora do dataclass `Modelo` | `modelo.py`, `arquivo.py` |
| DT-16 | Caches de processo sem invalidação por conteúdo (`_SEC` em otimizar, FSM em memória por nome) | `otimizar.py`, `fsm.py` |
| DT-17 | Pacotes sobrando no `.venv` (onnxruntime, pymupdf, networkx...) | `.venv` |

### Duplicação e inconsistência
| # | Dívida | Onde |
|---|---|---|
| DT-20 | Pré-filtro de perfis duplicado | `otimizar._prefiltro` e `servidor.api_trocar` |
| DT-21 | Vetor/fator duplicado | `paineis.distribuir` e `_vetor_e_fator` |
| DT-22 | Tolerância de nó 0,1 mm × 1 mm | `cad.js` × `mcp_calcmetal.py` (correção 16) |
| DT-23 | Convenção `e` (nome) × `E` (editor) para compostos | `secoes.py` |
| DT-24 | Tração: 8800 ignora `ligacao`/`An0_Ag`, 14762 usa | `nbr8800.py`, `nbr14762.py` |
| DT-25 | Geometria da treliça reimplementada no esquema visual | `app.js:1756` × `geradores.trelica` |
| DT-26 | Nomes `TAB4`/`TAB5` (1988) com conteúdo de 2023 | `vento.py` |
| DT-27 | Código morto: `verificar.py:257-258`, `capacidade.py:129-130`, import sem uso em `_resumo` | vários |
