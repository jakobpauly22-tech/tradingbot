@echo off
rem Neue Oberfläche des Tageslaufs (10.11.2026). Einzige Oberfläche seit 30.11.2026 (alte entfernt).
rem Das IB Gateway muss für Abgleich und Senden laufen (Paper-Konto, Port 4002).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" "tools\tageslauf.py" --neu
