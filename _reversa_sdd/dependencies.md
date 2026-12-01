# Dependências — CalcMetal

> Gerado pelo Reversa (Scout) em 2026-11-27.

## Ambiente

- 🟢 Python **3.13.3** em `.venv/` (Windows).
- 🟢 Gerenciador: **pip**. 🔴 Não há `requirements.txt` nem `pyproject.toml`: as versões abaixo foram lidas de `pip list` no `.venv` e não estão fixadas em nenhum arquivo do projeto.
- 🟢 Front-end sem gerenciador de pacotes (JS puro, sem `package.json`, sem build).

## Dependências usadas pelo código (importadas)

| Pacote | Versão instalada | Uso | Crítica |
|--------|------------------|-----|---------|
| numpy | 2.5.4 | matrizes de rigidez, álgebra linear | sim |
| scipy | 1.18.1 | álgebra linear / autovalores (FSM, análise) | sim |
| pywebview (`webview`) | 6.2.1 | janela própria em `janela.py` | só para a janela |
| pythonnet / clr_loader | 3.2.1 / 0.3.1 | backend do pywebview no Windows | só para a janela |
| pytest | 9.2.0 | testes | desenvolvimento |

Biblioteca padrão usada: `http` (servidor), `json`, `math`, `ctypes`, `dataclasses`, `itertools`, `importlib`, `contextlib`, `copy`, `re`, `time`, `warnings`.

## Instaladas no `.venv` mas não importadas pelo projeto

🟡 Provavelmente sobras de outros usos ou dependências transitivas: `bottle`, `networkx`, `onnxruntime`, `pymupdf`, `pymupdf_layout`, `pymupdf4llm`, `PyYAML`, `tabulate`, `psutil`, `protobuf`, `flatbuffers`, `Pygments`, `colorama`, `cffi`, `pycparser`, `proxy_tools`, `typing_extensions`, `packaging`, `pluggy`, `iniconfig`.

## Dependências locais fora do projeto

| Item | Onde | Usado por |
|------|------|-----------|
| 🔴 `lsf_reader.py` | `Desktop/CALC/` (pasta pai) | `ferramentas/importar_lsf.py`, `/api/importar_lsf` |
| 🟡 instalação do mCalcLSF | máquina local | `ferramentas/importar_catalogo_mcalc.py` |

## Front-end

Sem bibliotecas de terceiros detectadas no `index.html` (scripts próprios: `unidades.js`, `app.js`, `cad.js`, `camadas.js`, `vinculos.js`, `memoria_vento.js`, `relatorio.js`, `vento.js`, `paineis.js`, `calculadora.js`, `ferramentas.js`).
