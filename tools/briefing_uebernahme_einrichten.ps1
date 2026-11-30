# Richtet die Windows-Aufgabe „TradingBot Briefing-Übernahme“ ein: täglich 22:00, tools\briefing_uebernehmen.py --protokoll
# (Festlegung Jakob 30.11.2026, docs/BETRIEB.md, Abschnitt „Briefing-Übernahme“).
# Einmal von Hand ausführen (normaler Benutzer, keine Administratorrechte nötig):
#   powershell -ExecutionPolicy Bypass -File tools\briefing_uebernahme_einrichten.ps1
# Entfernen: Unregister-ScheduledTask -TaskName "TradingBot Briefing-Übernahme" -Confirm:$false
# Der Export landet gegen 21:41 in Google Drive; 22:00 lässt Drive Zeit zum Synchronisieren.
# StartWhenAvailable: verpasster Start (Laptop aus oder im Ruhezustand) wird nachgeholt; auch im Akkubetrieb.
# Keine Laufsperre nötig: schreibt nur daten\briefings (atomar), nie Journal oder Betriebs-Cache.
# Ausgabe: daten\betrieb\briefing_uebernahme.log (pythonw hat kein Konsolenfenster). Kein Healthchecks-Ping.

$projekt = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$skript = Join-Path $projekt "tools\briefing_uebernehmen.py"
if (-not (Test-Path $python)) { throw "Python der .venv nicht gefunden: $python" }

$aktion = New-ScheduledTaskAction -Execute $python -Argument "`"$skript`" --protokoll" -WorkingDirectory $projekt
$ausloeser = New-ScheduledTaskTrigger -Daily -At 22:00
$einstellungen = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 30)
Register-ScheduledTask -TaskName "TradingBot Briefing-Übernahme" -Action $aktion -Trigger $ausloeser -Settings $einstellungen `
    -Description "Briefing-Archiv aus Google Drive nach daten\briefings uebernehmen (tools\briefing_uebernehmen.py, Pruefung, Luecken, Log)" -Force
Write-Output "Aufgabe 'TradingBot Briefing-Übernahme' eingerichtet: täglich 22:00, $skript --protokoll"
