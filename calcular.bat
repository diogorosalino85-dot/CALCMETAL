@echo off
rem Arraste um arquivo .json de modelo sobre este atalho para calcular.
cd /d "%~dp0"
if "%~1"=="" (
  ".venv\Scripts\python.exe" calcular.py exemplos\portico_galpao.json
) else (
  ".venv\Scripts\python.exe" calcular.py "%~1"
)
pause
