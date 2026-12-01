@echo off
rem Abre o CalcMetal numa janela propria. Fechar a janela encerra o programa.
rem Para usar no navegador, use abrir_no_navegador.bat.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" janela.py
