# Richtet zwei Windows-Aufgaben ein (Jakob 22.12.2026, docs/BETRIEB.md, Abschnitt „Zweite Quelle für Xetra“):
#   „TradingBot Alpha Vantage täglich“: Mo–Fr 18:15 und 22:15, je Start ein Abruf (ein Titel) – liegt der Schluss vor?
#   „TradingBot Alpha Vantage Woche“:   samstags 12:00, zwölf Abrufe – Vergleich aller Titel mit den Yahoo-Kursen
# Einmal von Hand ausführen (normaler Benutzer):
#   powershell -ExecutionPolicy Bypass -File tools\alphavantage_einrichten.ps1
# Entfernen: Unregister-ScheduledTask -TaskName "TradingBot Alpha Vantage täglich" -Confirm:$false  (ebenso „… Woche“)
# Ausgabe: daten\betrieb\alphavantage.log. Trägt nie Kurse ein, unabhängig von Tageslauf und SEC-Lauf.

$projekt = Split-Path -Parent $PSScriptRoot
$python = Join-Path $projekt ".venv\Scripts\pythonw.exe"
$skript = Join-Path $projekt "tools\alphavantage_gegenprobe.py"
if (-not (Test-Path $python)) { throw "Python der .venv nicht gefunden: $python" }

$tage = "Monday", "Tuesday", "Wednesday", "Thursday", "Friday"
$einstellungen = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
$aufgaben = @(
    @{ Name = "TradingBot Alpha Vantage täglich"; Argument = "--taeglich"
       Ausloeser = @((New-ScheduledTaskTrigger -Weekly -DaysOfWeek $tage -At 18:15), (New-ScheduledTaskTrigger -Weekly -DaysOfWeek $tage -At 22:15)) },
    @{ Name = "TradingBot Alpha Vantage Woche"; Argument = "--woche"
       Ausloeser = @(New-ScheduledTaskTrigger -Weekly -DaysOfWeek Saturday -At 12:00) }
)
foreach ($a in $aufgaben) {
    $aktion = New-ScheduledTaskAction -Execute $python -Argument "`"$skript`" $($a.Argument) --protokoll" -WorkingDirectory $projekt
    Register-ScheduledTask -TaskName $a.Name -Action $aktion -Trigger $a.Ausloeser -Settings $einstellungen `
        -Description "Gegenprobe der Xetra-Schlusskurse (tools\alphavantage_gegenprobe.py)" -Force | Out-Null
    Write-Output "Aufgabe '$($a.Name)' eingerichtet: $skript $($a.Argument) --protokoll"
}
