@echo off
rem Arraste um projeto .lsf do mCalcLSF sobre este atalho: importa para o CalcMetal e calcula.
cd /d "%~dp0"
if "%~1"=="" (
  echo Arraste um arquivo .lsf sobre este atalho.
  pause
  exit /b 1
)
set "SAIDA=exemplos\importados\%~n1.json"
".venv\Scripts\python.exe" ferramentas\importar_lsf.py "%~1" "%SAIDA%"
if errorlevel 1 ( pause & exit /b 1 )
".venv\Scripts\python.exe" calcular.py "%SAIDA%"
echo.
echo Modelo importado: %SAIDA%  (edite travamentos "flambagem" e rode calcular.bat arrastando este .json)
pause
