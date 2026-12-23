"""Datensicherung der nicht wiederholbaren Bestände unter daten/ (Freigabe Jakob 22.12.2026, docs/BETRIEB.md,
Abschnitt „Datensicherung“; Schalter und Bestände in config/datensicherung.yaml).

Ablage am Ziel (`<JOURNAL_BACKUP_DIR>/datensicherung`), dort wird nie etwas gelöscht oder überschrieben:
- `objekte/<ab>/<sha256>.xz`: Inhalt, benannt nach seiner Prüfsumme. Gleicher Inhalt liegt also nur einmal dort.
- `verzeichnis/<art>_<zeit>.json.xz`: alle Dateien der Art mit Prüfsumme, Größe und der Liste ihrer Teilstücke. Ein
  neues Verzeichnis entsteht nur, wenn sich etwas geändert hat.
Beginnt eine Datei genau mit ihrer zuletzt gesicherten Fassung (angehängtes Protokoll), wird nur das neue Ende als
Teilstück abgelegt, nach `max_teile` Teilstücken wieder die ganze Datei. Jede ältere Fassung bleibt wiederherstellbar.

Jede Kopie wird zurückgelesen und gegen die Prüfsumme geprüft, bevor sie ihren Namen bekommt. Verschwindet eine Datei
an der Quelle, bleibt sie im Verzeichnis (`fehlt_seit`). Schlüssel: gesichert wird nur, was in der Konfiguration steht; .env-Dateien nie,
Dateien mit einem Wert aus .env werden übersprungen und gemeldet (Text, .gz und .xz; Parquet und Zip nur im Rohinhalt).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import lzma
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from tradingbot import meldung as mld

ORDNER = "datensicherung"
ARTEN = ("taeglich", "gross", "kurse")
OHNE_GEHEIMNIS = {"IB_HOST", "IB_PORT", "IB_CLIENT_ID", "TRADING_MODE", "JOURNAL_BACKUP_DIR"}   # Einstellungen, keine Schlüssel
VERBOTEN = (".env", ".pem", ".key")
GB = 1e9


class SicherungsFehler(RuntimeError):
    """Sicherung oder Rücksicherung nicht möglich."""


@dataclass
class Ergebnis:
    art: str
    dateien: int = 0                                       # im Verzeichnis
    geaendert: int = 0                                     # neu oder geändert gesichert
    bytes_neu: int = 0                                     # am Ziel neu belegt (komprimiert)
    offen: int = 0                                         # wegen Zeitgrenze nicht geprüft
    hinweise: list[str] = field(default_factory=list)      # gehören in die Kurzfassung
    dauer_s: float = 0.0

    def zeile(self) -> str:
        return (f"Datensicherung ({self.art}): {self.geaendert} neue oder geänderte von {self.dateien} Dateien, "
                f"{self.bytes_neu / 1e6:.1f} MB, {self.dauer_s:.1f} s").replace(".", ",")


def sha(inhalt: bytes) -> str:
    return hashlib.sha256(inhalt).hexdigest()


def quelldateien(daten: Path, bestaende: list[str]) -> list[Path]:
    """Dateien der Bestände in ihrer Reihenfolge, jede einmal; .env- und Schlüsseldateien nie."""
    gefunden: dict[Path, None] = {}
    for b in bestaende:
        for p in (sorted(daten.glob(b)) if "*" in b else [daten / b]):
            for f in (sorted(p.rglob("*")) if p.is_dir() else [p]):
                if f.is_file() and not f.is_symlink() and not (f.name.lower().startswith(".env") or f.suffix.lower() in VERBOTEN):
                    gefunden.setdefault(f)
    return list(gefunden)


def unbekannte(daten: Path, konfig: dict) -> list[str]:
    """Was unter daten/ weder gesichert noch bewusst ausgelassen ist (neue Ordner fallen so auf)."""
    bekannt = [b for a in ARTEN for b in konfig[a]["bestaende"]] + list(konfig["nicht_gesichert"])
    aus = []

    def pruefe(ordner: Path) -> None:
        for p in sorted(ordner.iterdir()):
            r = p.relative_to(daten)
            if any(r.match(b) and len(r.parts) == len(Path(b).parts) for b in bekannt):
                continue
            if p.is_dir() and any(Path(b).parts[:len(r.parts)] == r.parts for b in bekannt):
                pruefe(p)
            elif p.is_file() or any(p.iterdir()):
                aus.append(r.as_posix())
    pruefe(daten)
    return aus


def geheimnisse(env_datei: Path) -> list[re.Pattern[bytes]]:
    """Suchmuster der Schlüsselwerte. Reine Ziffernwerte zählen nur als eigenständige Zahl, nicht als Teil einer längeren oder
    als Nachkommastellen (Fehlalarm 22.12.2026: siebenstellige Kennung in Volumen- und Kurszahlen von Tiingo)."""
    from dotenv import dotenv_values

    def muster(w: str) -> re.Pattern[bytes]:
        m = re.escape(w.encode())
        return re.compile(rb"(?<![\d.])" + m + rb"(?!\d)" if w.isdigit() else m)
    return [muster(w.strip()) for k, w in dotenv_values(env_datei).items()
            if k not in OHNE_GEHEIMNIS and w and len(w.strip()) >= 6] if env_datei.exists() else []


def _enthaelt_geheimnis(name: str, inhalt: bytes, geheim: list[re.Pattern[bytes]]) -> bool:
    if any(g.search(inhalt) for g in geheim):
        return True
    try:
        offen = gzip.decompress(inhalt) if name.endswith(".gz") else lzma.decompress(inhalt) if name.endswith(".xz") else b""
    except (OSError, EOFError, lzma.LZMAError):
        return False
    return any(g.search(offen) for g in geheim)


def _lesen(pfad: Path) -> bytes:
    """Inhalt in einem Zug; ändert sich die Datei währenddessen, einmal neu, danach Fehler (nie eine halbe Datei sichern)."""
    for _ in range(2):
        vor = pfad.stat()
        inhalt = pfad.read_bytes()
        nach = pfad.stat()
        if (vor.st_mtime_ns, vor.st_size) == (nach.st_mtime_ns, nach.st_size) and len(inhalt) == nach.st_size:
            return inhalt
    raise OSError("wird gerade geschrieben")


class Ablage:
    """Objekte und Verzeichnisse an einem Ziel."""

    def __init__(self, ziel: Path):
        self.ziel = Path(ziel)

    def objekt(self, s: str) -> Path:
        return self.ziel / "objekte" / s[:2] / f"{s}.xz"

    def _schreiben(self, pfad: Path, gepackt: bytes) -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        halb = pfad.with_name(f"{pfad.name}.{os.getpid()}.halb")
        try:
            halb.write_bytes(gepackt)
            if halb.read_bytes() != gepackt:
                raise SicherungsFehler("Kopie stimmt nicht mit dem Original überein")
            os.replace(halb, pfad)
        finally:
            halb.unlink(missing_ok=True)                   # nur die eigene unfertige Datei

    def ablegen(self, inhalt: bytes) -> tuple[str, int]:
        """Inhalt sichern und geprüft zurücklesen; vorhandener gleicher Inhalt kostet nichts. (Prüfsumme, neue Bytes)"""
        s = sha(inhalt)
        pfad = self.objekt(s)
        if pfad.exists() and pfad.stat().st_size > 0:
            return s, 0
        gepackt = lzma.compress(inhalt, preset=3)
        if sha(lzma.decompress(gepackt)) != s:
            raise SicherungsFehler("Kompression nicht umkehrbar")
        self._schreiben(pfad, gepackt)
        return s, len(gepackt)

    def lesen(self, eintrag: dict) -> bytes:
        teile = []
        for t in eintrag["teile"]:
            inhalt = lzma.decompress(self.objekt(t).read_bytes())
            if sha(inhalt) != t:
                raise SicherungsFehler(f"Teilstück {t[:12]} beschädigt")
            teile.append(inhalt)
        ganz = b"".join(teile)
        if sha(ganz) != eintrag["sha256"]:
            raise SicherungsFehler("Prüfsumme der Datei stimmt nicht")
        return ganz

    def verzeichnisse(self, art: str) -> list[Path]:
        return sorted((self.ziel / "verzeichnis").glob(f"{art}_*.json.xz"))

    def neuestes(self, art: str) -> dict:
        v = self.verzeichnisse(art)
        return json.loads(lzma.decompress(v[-1].read_bytes()).decode("utf-8")) if v else {"dateien": {}}

    def verzeichnis_schreiben(self, art: str, jetzt: datetime, dateien: dict) -> int:
        name = f"{art}_{jetzt:%Y-%m-%d_%H%M%S}"
        pfad, n = self.ziel / "verzeichnis" / f"{name}.json.xz", 1
        while pfad.exists():
            n += 1
            pfad = pfad.with_name(f"{name}_{n}.json.xz")
        gepackt = lzma.compress(json.dumps({"art": art, "zeit": jetzt.isoformat(timespec="seconds"), "dateien": dateien},
                                           ensure_ascii=False).encode("utf-8"))
        self._schreiben(pfad, gepackt)
        return len(gepackt)

    def groesse(self) -> int:
        return sum(f.stat().st_size for f in self.ziel.rglob("*") if f.is_file()) if self.ziel.exists() else 0


def _ziel_pruefen(ziel: Path) -> None:
    from tradingbot.daten.schicht import aktive_schicht

    schicht = aktive_schicht()
    if schicht is not None and schicht not in Path(ziel).resolve().parents:
        raise SicherungsFehler("in der Probe nur mit Ziel in der Probe-Schicht")


def platz_fehlt(ziel: Path, bedarf: int, belegt: int, konfig: dict, *, frei: int | None = None) -> str | None:
    """Grund, warum nicht kopiert werden darf, sonst None. `bedarf` ist die unkomprimierte Obergrenze der neuen Daten."""
    if frei is None:
        p = Path(ziel)
        while not p.exists():
            p = p.parent
        frei = shutil.disk_usage(p).free
    if frei - bedarf < float(konfig["platzreserve_gb"]) * GB:
        return f"zu wenig freier Speicherplatz am Ziel ({frei / GB:.1f} GB frei, bis zu {bedarf / GB:.2f} GB nötig)"
    if belegt + bedarf > float(konfig["hoechstgroesse_gb"]) * GB:
        return f"Obergrenze von {float(konfig['hoechstgroesse_gb']):.0f} GB für die Datensicherung erreicht"
    return None


def sichern(art: str, daten: Path, ziel: Path, konfig: dict, jetzt: datetime, *, geheim: list[re.Pattern[bytes]] = (), zeitgrenze_s: float | None = None,
            abbruch: threading.Event | None = None, frei: int | None = None) -> Ergebnis:
    """Neue und geänderte Dateien einer Art sichern. Fehler einzelner Dateien stehen in `hinweise`, die übrigen gehen weiter."""
    _ziel_pruefen(ziel)
    start, erg, ablage = time.monotonic(), Ergebnis(art), Ablage(ziel)
    alt = ablage.neuestes(art)["dateien"]
    neu = {k: dict(v) for k, v in alt.items()}
    quellen = quelldateien(daten, konfig[art]["bestaende"])
    bedarf = sum(f.stat().st_size for f in quellen
                 if (alt.get(f.relative_to(daten).as_posix()) or {}).get("stand") != [f.stat().st_mtime_ns, f.stat().st_size])
    grund = platz_fehlt(ziel, bedarf, ablage.groesse(), konfig, frei=frei)
    if grund:
        erg.hinweise.append(f"Datensicherung ({art}) nicht ausgeführt: {grund}")
        return erg
    fehler, geheime = [], []
    for i, f in enumerate(quellen):
        if (abbruch is not None and abbruch.is_set()) or (zeitgrenze_s is not None and time.monotonic() - start > zeitgrenze_s):
            erg.offen = len(quellen) - i
            break
        name = f.relative_to(daten).as_posix()
        try:
            st = f.stat()
            inhalt = _lesen(f)
            s, vorher = sha(inhalt), alt.get(name)
            if vorher and vorher["sha256"] == s:
                neu[name].pop("fehlt_seit", None)
                neu[name]["stand"] = [st.st_mtime_ns, st.st_size]
                continue
            if _enthaelt_geheimnis(f.name, inhalt, list(geheim)):
                geheime.append(name)
                continue
            n = vorher["groesse"] if vorher else 0
            if vorher and 0 < n < len(inhalt) and len(vorher["teile"]) < int(konfig["max_teile"]) and sha(inhalt[:n]) == vorher["sha256"]:
                t, b = ablage.ablegen(inhalt[n:])
                teile = [*vorher["teile"], t]
            else:
                t, b = ablage.ablegen(inhalt)
                teile = [t]
            neu[name] = {"sha256": s, "groesse": len(inhalt), "stand": [st.st_mtime_ns, st.st_size],
                         "gesichert": jetzt.isoformat(timespec="seconds"), "teile": teile}
            erg.geaendert += 1
            erg.bytes_neu += b
        except Exception as e:  # noqa: BLE001 – eine Datei hält die übrigen nie auf
            fehler.append(f"{name} ({type(e).__name__})")
    vorhanden = {f.relative_to(daten).as_posix() for f in quellen}
    weg = [k for k, v in neu.items() if k not in vorhanden and "fehlt_seit" not in v]
    for k in weg:
        neu[k]["fehlt_seit"] = f"{jetzt:%Y-%m-%d}"

    def inhaltlich(d):
        return {k: (v["sha256"], v.get("fehlt_seit")) for k, v in d.items()}
    if inhaltlich(neu) != inhaltlich(alt):
        erg.bytes_neu += ablage.verzeichnis_schreiben(art, jetzt, neu)
    erg.dateien = len(neu)

    def liste(n):
        return ", ".join(n[:3]) + (f" und {len(n) - 3} weitere" if len(n) > 3 else "")
    if fehler:
        erg.hinweise.append(f"Datensicherung ({art}): {len(fehler)} nicht gesichert: {liste(fehler)}")
    if geheime:
        erg.hinweise.append(f"Datensicherung ({art}): {len(geheime)} übersprungen, enthält einen Wert aus .env: {liste(geheime)}")
    if weg:
        erg.hinweise.append(f"Datensicherung ({art}): {len(weg)} an der Quelle verschwunden (Kopie bleibt): {liste(weg)}")
    if erg.offen:
        erg.hinweise.append(f"Datensicherung ({art}): Zeitgrenze erreicht, {erg.offen} Dateien folgen beim nächsten Lauf")
    erg.dauer_s = time.monotonic() - start
    return erg


def ruecksichern(ziel: Path, ordner: Path, arten=ARTEN) -> dict[str, int]:
    """Neuesten Stand in einen leeren Ordner zurückholen; jede Prüfsumme wird vor und nach dem Schreiben geprüft."""
    ordner = Path(ordner)
    if ordner.exists() and any(ordner.iterdir()):
        raise SicherungsFehler("Zielordner der Rücksicherung ist nicht leer")
    ablage, zahl = Ablage(ziel), {}
    for art in arten:
        for name, e in ablage.neuestes(art)["dateien"].items():
            p = (ordner / name).resolve()
            if ordner.resolve() not in p.parents:
                raise SicherungsFehler(f"ungültiger Pfad im Verzeichnis: {name}")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(ablage.lesen(e))
            if sha(p.read_bytes()) != e["sha256"]:
                raise SicherungsFehler(f"{name}: Prüfsumme nach dem Schreiben falsch")
            zahl[art] = zahl.get(art, 0) + 1
    return zahl


# --- OneDrive ------------------------------------------------------------------------------------------------------------
# System.StorageProviderState: 2 = synchronisiert, 3 = immer lokal; nur die eindeutig schlechten Werte ergeben einen Hinweis.
NICHT_SYNCHRON = {4: "wartet auf Hochladen", 7: "Fehler", 8: "Warnung"}
_ABFRAGE = """$ProgressPreference='SilentlyContinue'; $s=New-Object -ComObject Shell.Application
$l=[bool](Get-Process OneDrive -ErrorAction SilentlyContinue); "laeuft=$l"
foreach($f in ($env:SICHERUNG_DATEIEN -split '\\|')){ $i=$s.Namespace((Split-Path $f)).ParseName((Split-Path $f -Leaf)); "status=" + $i.ExtendedProperty('System.StorageProviderState') }"""


def _onedrive_abfragen(dateien: list[Path]) -> tuple[bool | None, list[int | None]]:
    """(läuft OneDrive, Synchronisationsstatus je Datei); None = nicht feststellbar."""
    aus = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", _ABFRAGE], capture_output=True, text=True, timeout=10,
                         env={**os.environ, "SICHERUNG_DATEIEN": "|".join(map(str, dateien))},
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    z = [x.strip().partition("=") for x in aus.splitlines() if "=" in x]
    laeuft = next((w == "True" for k, _, w in z if k == "laeuft"), None)
    return laeuft, [int(w) if w.isdigit() else None for k, _, w in z if k == "status"]


def onedrive_hinweis(ordner: Path, jetzt: datetime, konfig: dict, *, abfragen=_onedrive_abfragen) -> str | None:
    """Hinweis nur bei eindeutigem Befund: OneDrive läuft nicht, oder ältere Sicherungen sind nicht hochgeladen."""
    wurzeln = [Path(os.environ[v]).resolve() for v in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial") if os.environ.get(v)]
    if not any(w in Path(ordner).resolve().parents for w in wurzeln):
        return None
    grenze = (jetzt - timedelta(hours=float(konfig["onedrive_wartezeit_h"]))).timestamp()
    alt = sorted((f for f in [*Path(ordner).glob("*.sqlite"), *(Path(ordner) / ORDNER / "verzeichnis").glob("*.xz")]
                  if f.stat().st_mtime < grenze), key=lambda f: f.stat().st_mtime)[-5:]
    try:
        laeuft, status = abfragen([f.resolve() for f in alt])
    except Exception:  # noqa: BLE001 – nicht feststellbar, dann kein Hinweis
        return None
    if laeuft is False:
        return "OneDrive läuft nicht: Sicherungen liegen nur auf diesem Laptop"
    schlecht = [NICHT_SYNCHRON[s] for s in status if s in NICHT_SYNCHRON]
    return f"OneDrive: {len(schlecht)} der letzten {len(alt)} Sicherungen nicht synchronisiert ({schlecht[0]})" if schlecht else None


# --- Aufruf aus Tageslauf und Werkzeug --------------------------------------------------------------------------------------
def orte() -> tuple[Path, Path, list[re.Pattern[bytes]]]:
    """(daten/, Sicherungsordner, Suchmuster der Schlüsselwerte); nur im Betriebsmodus."""
    from tradingbot.backtest.tresor import im_betriebsmodus
    from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
    from tradingbot.konfiguration import PROJEKT_WURZEL, _env_laden

    if not im_betriebsmodus():
        raise BetriebsbereichGesperrt("Datensicherung nur im Betriebsmodus")
    _env_laden()
    ordner = os.environ.get("JOURNAL_BACKUP_DIR", "").strip()
    if not ordner:
        raise SicherungsFehler("JOURNAL_BACKUP_DIR fehlt in .env")
    return PROJEKT_WURZEL / "daten", Path(ordner), geheimnisse(PROJEKT_WURZEL / ".env")


def ueberfaellig(ziel: Path, konfig: dict, jetzt: datetime) -> list[str]:
    """Hinweis, wenn die Monatsaufgabe eingeschaltet ist, aber seit `monatlich_ueberfaellig_tage` nicht lief."""
    if not konfig["kurse"]["eingeschaltet"]:
        return []
    v = Ablage(ziel).verzeichnisse("kurse")
    tage = int(konfig["monatlich_ueberfaellig_tage"])
    if v and jetzt.timestamp() - v[-1].stat().st_mtime <= tage * 86400:
        return []
    return [mld.hinweis(f"Datensicherung: monatliche Sicherung der Kurse {'überfällig (über ' + str(tage) + ' Tage)' if v else 'noch nie gelaufen'}")]


def im_tageslauf(erg, jetzt: datetime, konfig: dict, *, orte_=None, abfragen=_onedrive_abfragen) -> None:
    """Letzter Schritt des Tageslaufs, in einem eigenen Thread: Hängt das Ziel, geht der Lauf nach der Zeitgrenze weiter."""
    daten, ordner, geheim = orte_ or orte()
    ziel, grenze, abbruch, aus = ordner / ORDNER, float(konfig["taeglich"]["zeitgrenze_s"]), threading.Event(), {}

    def lauf():
        try:
            aus["erg"] = sichern("taeglich", daten, ziel, konfig, jetzt, geheim=geheim, zeitgrenze_s=grenze, abbruch=abbruch)
        except Exception as f:  # noqa: BLE001
            aus["fehler"] = f"Datensicherung fehlgeschlagen ({type(f).__name__})"
    t = threading.Thread(target=lauf, daemon=True)
    t.start()
    t.join(grenze + 2)
    if t.is_alive():
        abbruch.set()
        aus["fehler"] = f"Datensicherung nach {grenze:.0f} s abgebrochen (Ziel antwortet nicht), nächster Lauf versucht erneut"
    hinweise = [mld.fehler(aus["fehler"])] if "fehler" in aus else []
    if "fehler" not in aus:
        erg.meldungen.append(mld.info(aus["erg"].zeile()))
        hinweise += [mld.hinweis(x) for x in aus["erg"].hinweise] + ueberfaellig(ziel, konfig, jetzt)
        neu = unbekannte(daten, konfig)
        if neu:
            erg.meldungen.append(mld.hinweis("Datensicherung: nicht eingeordnet (config/datensicherung.yaml): " + ", ".join(neu[:5]), betrifft=neu))
    h = onedrive_hinweis(ordner, jetzt, konfig, abfragen=abfragen)
    hinweise += [mld.hinweis(h)] if h else []
    erg.datensicherung += hinweise
    erg.meldungen += hinweise
