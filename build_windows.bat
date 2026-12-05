@echo off
rem M-VAVE-FM1-EOS: builds the FM-1 firmware on Windows, with WSL (Ubuntu). Result: build\mvave-fm1-eos-fr.fwsc (French) and -en.fwsc (English)
rem M-VAVE-FM1-EOS : compile le firmware du FM-1 sous Windows, avec WSL (Ubuntu). Resultat : build\mvave-fm1-eos-fr.fwsc (francais) et -en.fwsc (anglais)
chcp 65001 >nul
cd /d "%~dp0"
title M-VAVE-FM1-EOS - firmware build
where wsl >nul 2>nul || goto nowsl
set "WSLOK="
for /f %%i in ('wsl -e sh -c "echo ok" 2^>nul') do set "WSLOK=%%i"
if not "%WSLOK%"=="ok" goto nowsl
wsl --cd "%~dp0." -e sh ./build_linux_wsl.sh %*
if errorlevel 1 goto failed
echo.
echo Ready / Pret : %~dp0build\mvave-fm1-eos-fr.fwsc  [francais]
echo                %~dp0build\mvave-fm1-eos-en.fwsc  [English]
goto fin

:failed
echo.
echo The build failed: read the messages above. / La compilation a echoue : lisez les messages ci-dessus.
goto fin

:nowsl
echo WSL (Ubuntu for Windows) is not installed or not ready. / WSL (Ubuntu pour Windows) n'est pas installe ou pas pret.
echo.
echo 1. Open PowerShell as administrator / Ouvrez PowerShell en administrateur
echo 2. Type / Tapez :   wsl --install -d Ubuntu
echo 3. Restart, open "Ubuntu" once and pick a user name and password.
echo    Redemarrez, ouvrez "Ubuntu" une fois et choisissez un nom et un mot de passe.
echo 4. Run this file again / Relancez ce fichier

:fin
echo.
pause
