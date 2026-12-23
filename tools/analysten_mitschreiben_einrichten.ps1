# Richtet die Windows-Aufgabe „TradingBot Analysten-Mitschrift“ ein: täglich 14:30, tools\analysten_mitschreiben.py --protokoll
# (Freigabe Jakob 23.12.2026, docs/BETRIEB.md, „Analysten-Schätzungen mitschreiben“).
# Einmal von Hand ausführen (normaler Benutzer, keine Administratorrechte nötig):
#   powershell -ExecutionPolicy Bypass -File tools\analysten_mitschreiben_einrichten.ps1
# Entfernen: Unregister-ScheduledTask -TaskName "TradingBot Analysten-Mitschrift" -Confirm:$false
# 14:30: Abstand zu SEC-Lauf (10:00), Datensicherung (So 11:00), Gegenprobe (Sa 12:00, Mo-Fr 18:15 und 22:15), Übernahme (22:00),
# Mitschrift (22:10) und Tageslauf. StartWhenAvailable: verpasster Start wird nachgeholt; auch im Akkubetrieb. Der Laptop wird nicht
# aufgeweckt. Ausgabe: daten\betrieb\analysten_mitschrift.log.

$projekt = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$skript = Join-Path $projekt "tools\analysten_mitschreiben.py"
if (-not (Test-Path $python)) { throw "Python der .venv nicht gefunden: $python" }

$aktion = New-ScheduledTaskAction -Execute $python -Argument "`"$skript`" --protokoll" -WorkingDirectory $projekt
$ausloeser = New-ScheduledTaskTrigger -Daily -At 14:30
$einstellungen = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
Register-ScheduledTask -TaskName "TradingBot Analysten-Mitschrift" -Action $aktion -Trigger $ausloeser -Settings $einstellungen `
    -Description "Analysten-Schaetzungen von Alpha Vantage unveraenderlich mitschreiben (tools\analysten_mitschreiben.py)" -Force -ErrorAction Stop | Out-Null
Write-Output "Aufgabe 'TradingBot Analysten-Mitschrift' eingerichtet: taeglich 14:30, $skript --protokoll"
