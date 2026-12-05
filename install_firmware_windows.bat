@echo off
rem M-VAVE-FM1-EOS: installs a firmware build\mvave-fm1-eos*.fwsc on the FM-1 connected over USB.
rem   French: mvave-fm1-eos-X.Y-fr.fwsc   English: mvave-fm1-eos-X.Y-en.fwsc   (several files: you choose)
rem M-VAVE-FM1-EOS : installe un firmware build\mvave-fm1-eos*.fwsc sur le FM-1 branche en USB.
rem   Francais : mvave-fm1-eos-X.Y-fr.fwsc   Anglais : mvave-fm1-eos-X.Y-en.fwsc   (plusieurs fichiers : vous choisissez)
rem Close the app first: on Windows, a MIDI port can only be used by one program at a time.
rem Fermez d'abord l'appli : sous Windows, un port MIDI ne sert qu'a un programme a la fois.
chcp 65001 >nul
cd /d "%~dp0"
title M-VAVE-FM1-EOS - firmware install

set "PY=bridge\.venv\Scripts\python.exe"
set "FW="

if not exist "tools\fm1_install.py" goto notools
if not exist "%PY%" goto setup

:check
rem the firmware files: build\ first, then next to this file / d'abord build\, puis a cote de ce fichier
set "N=0"
for %%f in (build\mvave-fm1-eos*.fwsc) do call :add "%%f"
if "%N%"=="0" for %%f in (mvave-fm1-eos*.fwsc) do call :add "%%f"
if "%N%"=="0" goto nofw
if "%N%"=="1" set "FW=%F1%"
if "%N%"=="1" goto go
echo Which firmware? / Quel firmware ?
for /l %%i in (1,1,%N%) do call echo   %%i. %%F%%i%%
echo.
:ask
set "C="
set /p "C=Number / Numero [1-%N%] : "
if not defined C goto ask
call set "FW=%%F%C%%%"
if not defined FW goto ask
if not exist "%FW%" goto ask

:go
echo.
echo File / Fichier : %FW%
echo.
echo Current FM-1 version / Version actuelle du FM-1 :
"%PY%" tools\fm1_install.py --info
echo.
"%PY%" tools\fm1_install.py "%FW%"
echo.
echo If something went wrong: switch the FM-1 off, switch it on holding OCT- [recovery mode], then run this file again.
echo En cas de souci : eteignez le FM-1, rallumez-le en maintenant OCT- [mode recuperation], puis relancez ce fichier.
goto fin

:setup
echo First run: installing Python and MIDI for the app, once...
echo Premier lancement : installation de Python et du MIDI pour l'appli, une seule fois...
echo.
py -3 -m venv bridge\.venv 2>nul
if not exist "%PY%" python -m venv bridge\.venv
if not exist "%PY%" goto nopython
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install -r bridge\requirements.txt
if errorlevel 1 goto nopip
echo.
goto check

:nopython
echo Python 3 not found: install Python 3.12 or 3.13 from python.org, ticking "Add python.exe to PATH".
echo Python 3 introuvable : installez Python 3.12 ou 3.13 depuis python.org, en cochant "Add python.exe to PATH".
goto fin

:nopip
echo Installing mido / python-rtmidi failed: see the messages above. With Python 3.14, use Python 3.13 instead.
echo L'installation de mido / python-rtmidi a echoue : voir ci-dessus. Avec Python 3.14, prenez plutot Python 3.13.
goto fin

:notools
echo tools\fm1_install.py not found: this file must be in the M-VAVE-FM1-EOS folder, next to README.md, tools and bridge.
echo tools\fm1_install.py introuvable : ce fichier doit etre dans le dossier M-VAVE-FM1-EOS, a cote de README.md, tools et bridge.
goto fin

:nofw
echo Firmware not found / Firmware introuvable : %CD%\build\mvave-fm1-eos*.fwsc
echo Put mvave-fm1-eos-X.Y-en.fwsc [English] or -fr.fwsc [French], from the GitHub Releases or build_windows.bat, in the build folder.
echo Mettez mvave-fm1-eos-X.Y-fr.fwsc [francais] ou -en.fwsc [anglais], des Releases GitHub ou de build_windows.bat, dans le dossier build.
goto fin

:add
set /a N+=1
set "F%N%=%~1"
goto :eof

:fin
echo.
pause
