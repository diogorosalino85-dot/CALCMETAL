# C4 — Nível 2: Containers — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Todos os containers rodam na mesma máquina Windows, no mesmo `.venv` (Python 3.13).

```mermaid
flowchart LR
    eng["👤 Engenheiro"]
    claude["🤖 Claude"]

    subgraph maquina["Máquina local (Windows)"]
        direction LR
        janela["Janela desktop<br/><b>janela.py</b><br/>pywebview + WebView2"]
        ui["Interface web (SPA)<br/><b>web/</b><br/>JS puro, canvas 2D, 11 scripts"]
        http["Servidor HTTP local<br/><b>servidor.py</b><br/>http.server, 127.0.0.1:8765-8784<br/>ESTADO + VIVO em memória"]
        mcp["Servidor MCP<br/><b>mcp_calcmetal.py</b><br/>stdio JSON-RPC 2.0"]
        cli["CLI<br/><b>calcular.py, perfil.py</b><br/>importar_lsf.py, .bat"]
        motor["Motor de cálculo<br/><b>pacote calcmetal/</b><br/>numpy + scipy"]
        rev["Exportador Revit<br/><b>ferramentas/revit_*.py</b><br/>pyRevit (CPython/IronPython)"]

        subgraph arquivos["Arquivos"]
            ex[("exemplos/*.json<br/>modelos + saídas")]
            dados[("calcmetal/dados/<br/>catalogo.json · perfis_usuario.json · fsm_cache.json")]
            url[(".servidor_url")]
            res[("exemplos/_claude_atual.json")]
        end
        lsfr["lsf_reader.py<br/>(fora do projeto, ../)"]
    end

    eng --> janela
    janela -- "carrega URL" --> ui
    eng -. "ou navegador" .-> ui
    ui -- "fetch JSON /api/*<br/>publica e consulta /api/vivo (400 ms / 1,2 s)" --> http
    http -- "import + recarga por mtime" --> motor
    claude -- "stdio" --> mcp
    mcp -- "import (sem recarga 🔴)" --> motor
    mcp -- "HTTP /api/vivo (lê URL em .servidor_url)" --> http
    mcp -- "import api_otimizar, lista_perfis" --> http
    eng --> cli
    cli --> motor
    http -- "grava url" --> url
    mcp -- "lê" --> url
    mcp -- "reserva" --> res
    http -- "lê/grava (_dentro)" --> ex
    mcp -- "lê/grava (_dentro)" --> ex
    motor -- "lê/grava" --> dados
    http -- "importar_lsf" --> lsfr
    rev -- "gera JSON" --> ex
```

## Containers

| Container | Tecnologia | Responsabilidade | Comunicação | Conf. |
|---|---|---|---|---|
| Janela desktop | pywebview 6.2, WebView2 | hospeda a SPA; "Salvar como" do Windows; links no navegador padrão | sobe o servidor numa thread | 🟢 |
| Interface web | HTML/CSS/JS puro | CAD, tabelas, assistentes (vento, painéis), relatório, calculadora, ferramentas | HTTP JSON para o servidor | 🟢 |
| Servidor HTTP | `http.server` (stdlib) | fachada do motor, estado do último cálculo, modelo vivo, arquivos estáticos | HTTP local, Host/Origin checados | 🟢 |
| Servidor MCP | Python, sem SDK | ferramentas do Claude para modelar e calcular | stdio; HTTP para o servidor; import do motor | 🟢 |
| CLI | Python | cálculo em lote e consulta de perfis | import do motor | 🟢 |
| Motor | Python, numpy, scipy | análise, dimensionamento, cargas, vento, ligações, saídas | biblioteca | 🟢 |
| Exportador Revit | pyRevit | extrai geometria e perfis do Revit e gera o JSON | arquivo | 🟢 (não mapeado pelo Arqueólogo) |
| Arquivos | JSON | modelos, catálogo, perfis do usuário, cache FSM | disco | 🟢 |

## Notas
- 🟡 Há **dois motores carregados** quando interface e MCP estão abertos: um no processo do servidor (recarrega) e outro no MCP (não recarrega). Ver correção 9.
- 🟡 O MCP importa `servidor.py` para usar `api_otimizar`. Isso carrega o módulo do servidor dentro do processo MCP, sem subir o HTTP.
- 🟢 `ESTADO` é único e global: o último `/api/calcular`, de qualquer cliente, vira a base de resultado, troca de perfil, ligações automáticas, DXF e lista de material.
