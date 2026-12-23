# Richtet die Windows-Aufgabe „TradingBot Newsletter-Mitschrift“ ein: täglich 22:10, tools\nachrichten_mitschreiben.py --protokoll
# (Freigabe Jakob 23.12.2026, docs/NEWS.md, Abschnitt 2.9).
# Einmal von Hand ausführen (normaler Benutzer, keine Administratorrechte nötig):
#   powershell -ExecutionPolicy Bypass -File tools\nachrichten_mitschreiben_einrichten.ps1
# Entfernen: Unregister-ScheduledTask -TaskName "TradingBot Newsletter-Mitschrift" -Confirm:$false
# Zehn Minuten nach der Briefing-Übernahme (22:00). StartWhenAvailable: verpasster Start (Laptop aus oder im Ruhezustand) wird
# nachgeholt; auch im Akkubetrieb. Der Laptop wird nicht aufgeweckt. Ausgabe: daten\betrieb\nachrichten_mitschrift.log.
# Healthchecks: HEALTHCHECKS_MITSCHRIFT_PING_URL in .env (Erfolg = Ping, Fehlschlag = /fail).

$projekt = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$skript = Join-Path $projekt "tools\nachrichten_mitschreiben.py"
if (-not (Test-Path $python)) { throw "Python der .venv nicht gefunden: $python" }

$aktion = New-ScheduledTaskAction -Execute $python -Argument "`"$skript`" --protokoll" -WorkingDirectory $projekt
$ausloeser = New-ScheduledTaskTrigger -Daily -At 22:10
$einstellungen = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "TradingBot Newsletter-Mitschrift" -Action $aktion -Trigger $ausloeser -Settings $einstellungen `
    -Description "Newsletter-Meldungen unveraenderlich mitschreiben (tools\nachrichten_mitschreiben.py, Pruefsummenkette, Healthchecks)" -Force -ErrorAction Stop | Out-Null
Write-Output "Aufgabe 'TradingBot Newsletter-Mitschrift' eingerichtet: taeglich 22:10, $skript --protokoll"
