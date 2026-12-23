"""Eigenes Edge-Fenster der Oberfläche (Jakob 23.12.2026): jedes Mal ein neues, leeres Profil, ohne Erweiterungen, Übersetzung und
Anmeldung. Das Profil wird nach dem Schließen gelöscht. Beendet wird nur der selbst gestartete Prozess."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

VORSATZ = "tradingbot_fenster_"
SCHALTER = ("--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-component-extensions-with-background-pages",
            "--disable-sync", "--disable-background-mode", "--disable-background-networking", "--disable-component-update",
            "--disable-features=Translate,msEdgeTranslate,msImplicitSignin,msEdgeSidebarV2,msHubApps,AutofillServerCommunication",
            "--disable-translate", "--inprivate", "--lang=de")


class KeinEdge(RuntimeError):
    """Edge ist nicht installiert."""


def programm() -> Path:
    for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        p = Path(os.environ.get(name) or "?") / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if p.exists():
            return p
    raise KeinEdge("Microsoft Edge nicht gefunden")


def reste_loeschen(ordner: Path | None = None, aelter_als_s: float = 2 * 86400) -> None:
    """Profile früherer Abstürze entfernen (nur eigene, nur alte)."""
    for p in Path(ordner or tempfile.gettempdir()).glob(f"{VORSATZ}*"):
        try:
            if time.time() - p.stat().st_mtime > aelter_als_s:
                shutil.rmtree(p, ignore_errors=True)
        except OSError:
            pass


class Fenster:
    """Ein sichtbares App-Fenster. `lebt()` hängt am Prozess, nicht an Zeitgebern der Seite: Ruhezustand oder ein minimiertes Fenster
    gelten nie als geschlossen."""

    def __init__(self, adresse: str, *, groesse=(1320, 900), start=subprocess.Popen):
        exe = programm()
        reste_loeschen()
        self.profil = Path(tempfile.mkdtemp(prefix=VORSATZ))
        self.beginn = time.monotonic()
        try:
            self.prozess = start([str(exe), f"--app={adresse}", f"--user-data-dir={self.profil}", f"--window-size={groesse[0]},{groesse[1]}", *SCHALTER])
        except OSError as f:
            shutil.rmtree(self.profil, ignore_errors=True)
            raise KeinEdge(f"Microsoft Edge startet nicht ({type(f).__name__})") from None

    def lebt(self) -> bool:
        return self.prozess.poll() is None

    def schliessen(self, sekunden: float = 5.0) -> None:
        if self.lebt():
            self.prozess.terminate()
            try:
                self.prozess.wait(sekunden)
            except subprocess.TimeoutExpired:
                pass
        for _ in range(10):                                # Hilfsprozesse geben die Dateien erst kurz danach frei
            shutil.rmtree(self.profil, ignore_errors=True)
            if not self.profil.exists():
                return
            time.sleep(0.2)
