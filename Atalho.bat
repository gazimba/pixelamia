@echo off
rem Cria nesta pasta o atalho "Pixelamia", com o icone da logo. Um .bat nao pode ter icone proprio. Usado pelo Abrir.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=(Get-Location).ProviderPath; $a=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $p 'Pixelamia.lnk')); $a.TargetPath=(Join-Path $p 'Abrir.bat'); $a.WorkingDirectory=$p; $a.IconLocation=(Join-Path $p 'gerador\web\pixelamia.ico'); $a.Save()" >nul 2>nul
exit /b 0
