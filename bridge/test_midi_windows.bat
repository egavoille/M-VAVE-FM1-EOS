@echo off
rem M-VAVE-FM1-EOS: shows all the MIDI the FM-1 sends (close the app first)
rem M-VAVE-FM1-EOS : affiche tout le MIDI envoye par le FM-1 (fermez l'appli avant)
chcp 65001 >nul
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto run
echo Run start_windows.bat once first. / Lancez d'abord start_windows.bat une fois.
goto fin
:run
".venv\Scripts\python.exe" test_midi.py
:fin
echo.
pause
