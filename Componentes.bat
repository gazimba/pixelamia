@echo off
rem Instala ou atualiza os componentes do programa, so quando a lista mudou. Usado pelo Instalar e pelo Abrir.
fc /b requirements.txt .venv\requisitos.txt >nul 2>nul && exit /b 0
echo   Atualizando os componentes do programa...
.venv\Scripts\python.exe -m pip install -q -r requirements.txt || exit /b 1
copy /y requirements.txt .venv\requisitos.txt >nul
exit /b 0
