@echo off
rem Abre a interface grafica do CalcMetal no navegador (modo antigo). Feche esta janela para encerrar.
cd /d "%~dp0"
title CalcMetal - servidor local
".venv\Scripts\python.exe" servidor.py
pause
