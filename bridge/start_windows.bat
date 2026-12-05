@echo off
rem M-VAVE-FM1-EOS: starts the FM-1 -> Eos bridge (installs what it needs on first run)
rem M-VAVE-FM1-EOS : lance le pont FM-1 -> Eos (installe ce qu'il faut au premier lancement)
chcp 65001 >nul
cd /d "%~dp0"
title M-VAVE-FM1-EOS bridge
if exist ".venv\Scripts\python.exe" goto run
echo First run: installing Python packages...
echo Premier lancement : installation des paquets Python...
py -3 -m venv .venv 2>nul
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto nopython
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto nopip
:run
".venv\Scripts\python.exe" mvave_fm1_eos.py %*
goto fin
:nopython
echo Python 3 not found: install Python 3.12 or 3.13 from python.org, ticking "Add python.exe to PATH".
echo Python 3 introuvable : installez Python 3.12 ou 3.13 depuis python.org, en cochant "Add python.exe to PATH".
goto fin
:nopip
echo Installing mido / python-rtmidi failed: see the messages above. With Python 3.14, use Python 3.13 instead.
echo L'installation de mido / python-rtmidi a echoue : voir ci-dessus. Avec Python 3.14, prenez plutot Python 3.13.
:fin
echo.
pause
