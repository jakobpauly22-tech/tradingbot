"""Einheitliche Score-Schnittstelle je Engine und Merkmal (docs/PROGNOSE.md, Abschnitt 2.3).

Eine Tabelle je Merkmal und Lauf, eine Zeile je Titel und Stichtag. Schlüssel ist (firma, datum, merkmal), nicht der
Ticker: Ticker ändern sich (Lehre aus Befund 19). Gegenüber 2.3 kommen nur `merkmal` und `fehlt` dazu (Plan 21.12.2026).

| Spalte | Inhalt |
| --- | --- |
| datum | Stichtag |
| ticker | Ticker am Stichtag (nur Anzeige) |
| firma | Schlüssel des Titels (US-Aktien: CIK; andere Anlageklassen: Kennung der Anlageklasse) |
| anlageklasse | aktie_us, später etf, etc … |
| merkmal | Name des Merkmals (config/prognose.yaml `merkmale`) |
| score | Rohwert der Engine |
| rang | Rang 0–1 im Modell-Universum des Stichtags, fehlend = 0,5 (prognose.rang) |
| fehlt | True, wenn kein Rohwert vorliegt (dann rang = 0,5) |
| verfuegbar_ab | frühester Zeitpunkt, ab dem der Wert bekannt war (obere Schranke) |
| engine_version | Engine, Version, Git-Commit des Codes, Prüfsumme der Konfiguration |

Regel (2.3): Ein Merkmal darf am Stichtag nur genutzt werden, wenn `verfuegbar_ab` ≤ Signaltag; `pruefe_tabelle`
erzwingt das, sobald die Signaltage übergeben werden.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from tradingbot.daten.schicht import schreibpfad

SPALTEN = ["datum", "ticker", "firma", "anlageklasse", "merkmal", "score", "rang", "fehlt", "verfuegbar_ab", "engine_version"]
SCHLUESSEL = ["firma", "datum", "merkmal"]


class SchnittstellenFehler(ValueError):
    """Score-Tabelle verletzt die Schnittstelle (2.3)."""


def pruefsumme_konfiguration(konfig: dict) -> str:
    """SHA-256 (erste 12 Zeichen) der Konfiguration in kanonischer JSON-Form (sortierte Schlüssel)."""
    text = json.dumps(konfig, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def git_stand(pfade: list[str] | None = None, wurzel: Path | None = None) -> str:
    """Kurzer Git-Commit von HEAD, mit „-dirty“, wenn eine der Dateien unter `pfade` ungespeicherte Änderungen hat;
    „unbekannt“ ohne Git."""
    from tradingbot.konfiguration import PROJEKT_WURZEL

    wurzel = wurzel or PROJEKT_WURZEL
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=wurzel, capture_output=True, text=True,
                                timeout=20, check=True).stdout.strip()
        status = subprocess.run(["git", "status", "--porcelain", "--", *(pfade or ["."])], cwd=wurzel, capture_output=True,
                                text=True, timeout=20, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unbekannt"
    return commit + ("-dirty" if status else "")


def engine_version(engine: str, version, konfig: dict, git: str) -> str:
    """„<engine> v<version> git <commit> cfg <prüfsumme>“, z. B. „fundamental v1 git 3a1a9eb cfg 0f3c…“."""
    return f"{engine} v{version} git {git} cfg {pruefsumme_konfiguration(konfig)}"


def pruefe_tabelle(tabelle: pd.DataFrame, signaltage: dict | None = None) -> None:
    """Prüft die Schnittstelle; wirft `SchnittstellenFehler` bei
    - fehlenden Spalten,
    - doppeltem Schlüssel (firma, datum, merkmal),
    - fehlendem `datum`, `firma`, `merkmal`, `anlageklasse`, `verfuegbar_ab` oder `engine_version`,
    - Rang außerhalb von [0, 1] oder fehlendem Rang,
    - `fehlt` ohne Rang 0,5 bzw. Rohwert trotz `fehlt`,
    - `verfuegbar_ab` nach dem Signaltag des Stichtags (`signaltage`: Stichtag → Signaltag; fehlt ein Stichtag dort,
      ist das ebenfalls ein Fehler).
    """
    fehlend = [s for s in SPALTEN if s not in tabelle.columns]
    if fehlend:
        raise SchnittstellenFehler(f"Spalten fehlen: {fehlend}")
    if tabelle.duplicated(SCHLUESSEL).any():
        beispiel = tabelle[tabelle.duplicated(SCHLUESSEL, keep=False)][SCHLUESSEL].head(3).to_dict("records")
        raise SchnittstellenFehler(f"Schlüssel (firma, datum, merkmal) doppelt, z. B. {beispiel}")
    for spalte in ("datum", "firma", "merkmal", "anlageklasse", "verfuegbar_ab", "engine_version", "rang"):
        if tabelle[spalte].isna().any():
            raise SchnittstellenFehler(f"Spalte {spalte} hat fehlende Werte ({int(tabelle[spalte].isna().sum())})")
    if ((tabelle["rang"] < 0) | (tabelle["rang"] > 1)).any():
        raise SchnittstellenFehler("Rang außerhalb von [0, 1]")
    fehlt = tabelle["fehlt"].astype(bool)
    if (tabelle.loc[fehlt, "rang"] != 0.5).any():
        raise SchnittstellenFehler("fehlender Wert ohne neutralen Rang 0,5")
    if tabelle.loc[fehlt, "score"].notna().any() or tabelle.loc[~fehlt, "score"].isna().any():
        raise SchnittstellenFehler("Spalte fehlt passt nicht zum Rohwert")
    if signaltage is not None:
        sig = {pd.Timestamp(k): pd.Timestamp(v) for k, v in signaltage.items()}
        ohne = sorted({pd.Timestamp(d) for d in tabelle["datum"]} - set(sig))
        if ohne:
            raise SchnittstellenFehler(f"kein Signaltag für Stichtag(e) {[f'{d:%Y-%m-%d}' for d in ohne[:3]]}")
        grenze = pd.to_datetime(tabelle["datum"]).map(sig)
        zu_spaet = pd.to_datetime(tabelle["verfuegbar_ab"]) > grenze
        if zu_spaet.any():
            z = tabelle[zu_spaet].iloc[0]
            raise SchnittstellenFehler(
                f"Look-ahead: {int(zu_spaet.sum())} Zeilen mit verfuegbar_ab nach dem Signaltag, z. B. {z['merkmal']} "
                f"{z['firma']} am {pd.Timestamp(z['datum']):%Y-%m-%d}: verfuegbar_ab {pd.Timestamp(z['verfuegbar_ab']):%Y-%m-%d}")


def _sha256(pfad: Path) -> str:
    h = hashlib.sha256()
    with pfad.open("rb") as datei:
        for block in iter(lambda: datei.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ablegen(tabellen: dict[str, pd.DataFrame], ordner: Path, manifest: dict, *, signaltage: dict | None = None,
            zusatz: dict[str, pd.DataFrame] | None = None) -> Path:
    """Legt je Merkmal `<ordner>/merkmale/<merkmal>.parquet` ab und schreibt `manifest.json` mit SHA-256 je Datei.
    `zusatz`: weitere Tabellen (z. B. `ziel`) als `<ordner>/<name>.parquet`, ebenfalls mit Prüfsumme.

    Jede Tabelle wird vorher mit `pruefe_tabelle` geprüft. Ein bestehender Lauf-Ordner wird nie überschrieben (Fehler).
    In einer Probe (Befund 20) geht alles in die Schicht (`schreibpfad`). Gibt den tatsächlichen Ordner zurück.
    """
    for name, t in tabellen.items():
        pruefe_tabelle(t, signaltage)
        if set(t["merkmal"]) != {name}:
            raise SchnittstellenFehler(f"Tabelle {name} enthält andere Merkmale: {sorted(set(t['merkmal']))}")
    ziel = schreibpfad(Path(ordner))
    if ziel.exists():
        raise FileExistsError(f"Lauf-Ordner besteht schon, nichts überschrieben: {ziel}")
    (ziel / "merkmale").mkdir(parents=True)
    dateien = {}
    for name, t in tabellen.items():
        pfad = ziel / "merkmale" / f"{name}.parquet"
        t[SPALTEN].reset_index(drop=True).to_parquet(pfad, index=False)
        dateien[f"merkmale/{name}.parquet"] = _sha256(pfad)
    for name, t in (zusatz or {}).items():
        pfad = ziel / f"{name}.parquet"
        t.reset_index(drop=True).to_parquet(pfad, index=False)
        dateien[f"{name}.parquet"] = _sha256(pfad)
    jetzt = datetime.now(timezone.utc)
    inhalt = {**manifest, "erstellt_utc": jetzt.isoformat(timespec="seconds"), "dateien": dateien}
    temporaer = ziel / "manifest.json.tmp"
    temporaer.write_text(json.dumps(inhalt, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    os.replace(temporaer, ziel / "manifest.json")
    return ziel


def lesen(ordner: Path, merkmal: str, *, zusatz: bool = False) -> pd.DataFrame:
    """Liest ein abgelegtes Merkmal (oder mit `zusatz=True` eine Zusatztabelle wie `ziel`); prüft die SHA-256 gegen
    `manifest.json` (beschädigt → Fehler)."""
    ordner = Path(ordner)
    manifest = json.loads((ordner / "manifest.json").read_text(encoding="utf-8"))
    rel = f"{merkmal}.parquet" if zusatz else f"merkmale/{merkmal}.parquet"
    if rel not in manifest["dateien"]:
        raise KeyError(f"Merkmal {merkmal} nicht im Lauf {ordner}")
    if _sha256(ordner / rel) != manifest["dateien"][rel]:
        raise SchnittstellenFehler(f"Prüfsumme stimmt nicht: {ordner / rel}")
    return pd.read_parquet(ordner / rel)
