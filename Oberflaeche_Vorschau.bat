@echo off
rem Vorschau der neuen Oberflaeche: Daten der letzten Probe und erfundene Vorschlaege. Sendet nie.
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "tools\oberflaeche_vorschau.py"
