# Richtet die Windows-Aufgabe „TradingBot Datensicherung“ ein: sonntags 11:00, tools\datensicherung.py --monatlich --protokoll
# (Jakob 22.12.2026, docs/BETRIEB.md, Abschnitt „Datensicherung“). Das Werkzeug sichert je Kalendermonat nur einmal und nur,
# wenn die Schalter `gross` und `kurse` in config\datensicherung.yaml eingeschaltet sind.
# Einmal von Hand ausführen (normaler Benutzer, keine Administratorrechte nötig):
#   powershell -ExecutionPolicy Bypass -File tools\datensicherung_einrichten.ps1
# Entfernen: Unregister-ScheduledTask -TaskName "TradingBot Datensicherung" -Confirm:$false
# Ausgabe: daten\betrieb\datensicherung.log. Kein Gateway, keine Laufsperre nötig: liest daten\, schreibt nur in den Sicherungsordner.

$projekt = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$skript = Join-Path $projekt "tools\datensicherung.py"
if (-not (Test-Path $python)) { throw "Python der .venv nicht gefunden: $python" }

$aktion = New-ScheduledTaskAction -Execute $python -Argument "`"$skript`" --monatlich --protokoll" -WorkingDirectory $projekt
$ausloeser = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At 11:00
$einstellungen = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "TradingBot Datensicherung" -Action $aktion -Trigger $ausloeser -Settings $einstellungen `
    -Description "Grosse Bestaende und Yahoo-Kurse einmal je Monat sichern (tools\datensicherung.py --monatlich, Log)" -Force
Write-Output "Aufgabe 'TradingBot Datensicherung' eingerichtet: sonntags 11:00, $skript --monatlich --protokoll"
