@echo off
chcp 65001 >nul
title Pixelamia
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  call Instalar.bat
  if not exist .venv\Scripts\python.exe exit /b 1
)
call Componentes.bat
if not exist Pixelamia.lnk call Atalho.bat
.venv\Scripts\python.exe -m gerador
if errorlevel 1 pause
