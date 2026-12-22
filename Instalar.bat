@echo off
chcp 65001 >nul
title Instalar Gerador Pixel
cd /d "%~dp0"
set "PY="
for %%V in (3.13 3.12 3.14) do if not defined PY (py -%%V -c "" >nul 2>nul && set "PY=py -%%V")
if not defined PY (
  echo.
  echo   Falta o Python 3.13. Instale por https://www.python.org/downloads/ e abra este arquivo de novo.
  echo.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if errorlevel 1 goto fim
%PY% instalar.py %*
:fim
pause
