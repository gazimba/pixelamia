@echo off
chcp 65001 >nul
title Instalar Pixelamia
cd /d "%~dp0"
call :achar
if not defined PY call :instalar_python
if not defined PY (
  echo.
  echo   Falta o Python 3.13. Instale por https://www.python.org/downloads/ e abra este arquivo de novo.
  echo.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
call Componentes.bat
if errorlevel 1 goto fim
%PY% instalar.py %*
:fim
pause
exit /b

:achar
set "PY="
for %%V in (3.13 3.12 3.14) do if not defined PY (py -%%V -c "" >nul 2>nul && set "PY=py -%%V")
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
exit /b

:instalar_python
where winget >nul 2>nul || exit /b
echo.
echo   A Pixelamia precisa do Python 3.13, que nao esta neste computador.
choice /c SN /m "  Posso instalar agora, do site oficial"
if errorlevel 2 exit /b
winget install --exact --id Python.Python.3.13 --source winget --scope user
call :achar
exit /b
