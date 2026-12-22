@echo off
chcp 65001 >nul
title Gerador Pixel
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo.
  echo   O gerador ainda nao foi instalado. Abra primeiro o Instalar.bat.
  echo.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m gerador
if errorlevel 1 pause
