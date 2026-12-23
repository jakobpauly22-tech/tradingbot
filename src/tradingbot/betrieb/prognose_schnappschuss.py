"""Eingangs-Schnappschuss der Prognose-Engine (Schritt S, docs/PROGNOSE.md Abschnitt 2.9; Plan Jakob 15.12.2026).

An jedem Monatsstichtag ab `prognose_schnappschuss.ab` (config/betrieb.yaml, erster: 04.01.2027) legt der Tageslauf alle
Eingänge der sechs Merkmale ab, so wie sie an diesem Abend vorlagen. Die Prognosen werden später aus genau diesem
Schnappschuss gerechnet (Phase 1b), ohne neuen Abruf.

- **Stichtag (Nachtrag Jakob 15.12.2026: monatlich):** erster NYSE-Handelstag jedes Monats, `nyse` = letzte
  abgeschlossene NYSE-Sitzung. Grund: Die Prognose stellt später mit der News-Engine auf monatliche Stichtage um; die
  Eingänge sollen von Anfang an lückenlos sein. Modell-Version 1 bleibt quartalsweise und nutzt nur die Schnappschüsse
  mit `quartalsstichtag: true` (gleiche Regel wie das Rebalancing von Buch A, `buecher.quartalsstichtag`).
  Fenster: vom NYSE-Schluss am Stichtag bis zum nächsten NYSE-Schluss (so lange ist `nyse` der Stichtag).
- **Inhalt**, hart auf den Stichtag abgeschnitten (Bedingung Jakob 15.12.2026, auch bei einem nachgeholten Lauf):
  `universum.parquet` (Zusammensetzung zum Stichtag; ein Austritt nach dem Stichtag ist dort noch unbekannt),
  `bewertung.parquet` (Rohtabelle von `bewertung_am`; am Quartalsstichtag die der Fundamental-Bücher, sonst rechnet der
  Schritt `bewertung_am(stichtag)` selbst; nur Zeilen mit `bekannt_ab` ≤ Stichtag und Kursdatum ≤ Stichtag),
  `kurse.parquet` (Rohkurse in USD, 24 Monate bis einschließlich Stichtag, nur Zeilen mit Datum ≤ Stichtag).
- **Ablage:** `daten/betrieb/prognose/eingaenge/<stichtag>/` mit `manifest.json` (Zeitstempel, Git-Commit, SEC- und
  Universumsstand als Vermerk, Abschneidepunkt, SHA-256 je Datei). Unveränderlich: Aufbau in einem Hilfsordner, dann
  Umbenennen; liegt der Ordner schon vor, wird nichts geschrieben. Im echten Betrieb danach schreibgeschützt. In der Probe
  über die Schicht (`daten/schicht.py`), also nur unter `daten/betrieb/probe/`.
- **Ausfall:** erster Lauf im Fenster „regulär“, jeder spätere erfolgreiche „nachgeholt“; nach dem Fenster entfällt der
  Stichtag (Sofortmeldung, Ereignis), nichts wird nachgebaut. Fehlt ein ganzer Block (Universum, Bewertung), wird kein
  Teil-Schnappschuss geschrieben; einzelne Titel ohne Kurs stehen in der Fehlliste.
- **Meldung:** Erfolg eine Zeile in der Kurzfassung, Fehler und Entfall als Sofortmeldung. Der Schritt wirft nie.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot import meldung as mld

ABLAGE = "prognose/eingaenge"
MANIFEST = "manifest.json"
DATEIEN = ("universum.parquet", "bewertung.parquet", "kurse.parquet")
KURSSPALTEN = ("open", "high", "low", "close", "volume", "dividende", "split")
EREIGNIS = "prognose_schnappschuss"
EREIGNIS_ENTFALLEN = "prognose_schnappschuss_entfallen"
VERSION = 1


class SchnappschussVorhanden(RuntimeError):
    """Der Ordner des Stichtags existiert schon; ein Schnappschuss wird nie überschrieben."""


# --- Stichtag ---------------------------------------------------------------------------------------------------
def einstellungen(betrieb: dict) -> dict:
    k = dict(betrieb.get("prognose_schnappschuss") or {})
    return {"ab": pd.Timestamp(k.get("ab", "2027-01-04")).date(), "kursfenster_monate": int(k.get("kursfenster_monate", 24))}


def monatsbeginn_stichtag(nyse) -> date:
    """Erster NYSE-Handelstag des Monats, in dem `nyse` liegt (= Stichtag dieses Monats)."""
    from tradingbot.betrieb.kalender import ist_handelstag

    t = pd.Timestamp(nyse).date()
    d = date(t.year, t.month, 1)
    while not ist_handelstag("nyse", d):
        d += timedelta(days=1)
    return d


def faelliger_stichtag(nyse, ab: date) -> date | None:
    """Stichtag des Schnappschusses, wenn `nyse` der erste NYSE-Handelstag eines Monats ab `ab` ist, sonst None."""
    t = pd.Timestamp(nyse).date()
    return t if t >= ab and monatsbeginn_stichtag(t) == t else None


def ist_quartalsstichtag(stichtag) -> bool:
    """Quartalsstichtag wie beim Rebalancing von Buch A (Modell-Version 1 nutzt nur diese Schnappschüsse)."""
    from tradingbot.betrieb.buecher import quartalsstichtag

    return bool(quartalsstichtag(pd.Timestamp(stichtag).date()))


# --- Abschneiden auf den Stichtag -----------------------------------------------------------------------------------
def universum_abschneiden(universum: pd.DataFrame, stichtag) -> tuple[pd.DataFrame, dict]:
    """Zusammensetzung zum Stichtag (`mitglieder_am`). Ein Austritt nach dem Stichtag war am Stichtag unbekannt: `bis`
    und `grund_abgang` werden geleert (gezählt)."""
    from tradingbot.daten.universum import mitglieder_am

    tag = pd.Timestamp(stichtag)
    u = mitglieder_am(universum, tag).copy()
    spaeter = u["bis"].notna() & (u["bis"] > tag) if "bis" in u.columns else pd.Series(False, index=u.index)
    if spaeter.any():
        u.loc[spaeter, "bis"] = pd.NaT
        if "grund_abgang" in u.columns:
            u.loc[spaeter, "grund_abgang"] = None
    return u.reset_index(drop=True), {"mitglieder": int(len(u)), "austritt_nach_stichtag_geleert": int(spaeter.sum())}


def bewertung_abschneiden(bewertung: pd.DataFrame, stichtag) -> tuple[pd.DataFrame, dict]:
    """Nur Zeilen mit `bekannt_ab` ≤ Stichtag (wie `bewertung_am`) und Kursdatum ≤ Stichtag. Zeilen ohne `bekannt_ab`
    (kein bekanntes Geschäftsjahr) bleiben, gezählt."""
    tag = pd.Timestamp(stichtag)
    b = bewertung.copy()
    bekannt = pd.to_datetime(b["bekannt_ab"], errors="coerce") if "bekannt_ab" in b.columns else pd.Series(pd.NaT, index=b.index)
    kursdatum = pd.to_datetime(b["kursdatum"], errors="coerce") if "kursdatum" in b.columns else pd.Series(pd.NaT, index=b.index)
    zu_spaet = (bekannt > tag) | (kursdatum > tag)
    return b[~zu_spaet].reset_index(drop=True), {
        "zeilen": int((~zu_spaet).sum()), "entfernt_bekannt_ab_nach_stichtag": int((bekannt > tag).sum()),
        "entfernt_kursdatum_nach_stichtag": int((kursdatum > tag).sum()), "ohne_bekannt_ab": int(bekannt.isna().sum())}


def kurse_abschneiden(kurse: dict[str, pd.DataFrame | None], stichtag, start) -> tuple[pd.DataFrame, list[str], dict]:
    """Lange Tabelle (ticker, datum, Kursspalten) mit start ≤ Datum ≤ Stichtag. Fehlliste: kein Kurs im Fenster oder
    letzter Kurs vor dem Stichtag."""
    tag, start = pd.Timestamp(stichtag), pd.Timestamp(start)
    teile, fehl, entfernt = [], [], 0
    for t in sorted(kurse):
        k = kurse[t]
        if k is None or len(k) == 0:
            fehl.append(f"{t}: keine Kurse")
            continue
        idx = pd.DatetimeIndex(k.index).tz_localize(None) if getattr(k.index, "tz", None) else pd.DatetimeIndex(k.index)
        k = k.set_axis(idx.normalize())
        entfernt += int((k.index > tag).sum())
        k = k[(k.index >= start) & (k.index <= tag)]
        if k.empty:
            fehl.append(f"{t}: kein Kurs bis zum Stichtag")
            continue
        if k.index.max() < tag:
            fehl.append(f"{t}: letzter Kurs {k.index.max().date()}")
        z = pd.DataFrame({s: (k[s] if s in k.columns else np.nan) for s in KURSSPALTEN}, index=k.index)
        z.insert(0, "datum", z.index)
        z.insert(0, "ticker", t)
        teile.append(z.reset_index(drop=True))
    lang = pd.concat(teile, ignore_index=True) if teile else pd.DataFrame(columns=["ticker", "datum", *KURSSPALTEN])
    return lang, fehl, {"reihen": len(teile), "zeilen": int(len(lang)), "entfernt_nach_stichtag": entfernt,
                        "von": str(start.date()), "bis": str(tag.date())}


# --- Schreiben, Prüfen ------------------------------------------------------------------------------------------
def _als_text(v):
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return None
    if isinstance(v, (set, frozenset)):
        v = sorted(v)
    if isinstance(v, np.generic):
        v = v.item()
    return json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)


def parquet_tauglich(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Objektspalten mit anderen Werten als Text (Listen, Dicts, gemischte Typen) werden je Wert als JSON-Text abgelegt;
    die Liste dieser Spalten steht im Manifest. Reine Textspalten bleiben."""
    d = df.copy()
    d.attrs = {}
    json_spalten = []
    for s in d.columns:
        if d[s].dtype == object or str(d[s].dtype) in ("str", "string"):
            werte = [v for v in d[s].tolist() if v is not None and not (isinstance(v, float) and np.isnan(v))]
            if all(isinstance(v, str) for v in werte):
                continue
            d[s] = [_als_text(v) for v in d[s].tolist()]
            json_spalten.append(str(s))
    return d, json_spalten


def sha256(pfad: Path) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def schreiben(ziel: Path, teile: dict[str, pd.DataFrame], manifest: dict, *, schreibschutz: bool) -> dict:
    """Schreibt die Teile und das Manifest in einen Hilfsordner und benennt ihn in `ziel` um. Existiert `ziel`, wird nichts
    geschrieben (SchnappschussVorhanden). Gibt das vollständige Manifest zurück."""
    ziel = Path(ziel)
    if ziel.exists():
        raise SchnappschussVorhanden(f"{ziel.name} liegt bereits vor")
    hilf = ziel.with_name(f"{ziel.name}.unfertig-{os.getpid()}")
    if hilf.exists():
        shutil.rmtree(hilf)
    hilf.mkdir(parents=True)
    try:
        dateien = {}
        for name, df in teile.items():
            d, json_spalten = parquet_tauglich(df)
            p = hilf / name
            d.to_parquet(p, index=False)
            dateien[name] = {"sha256": sha256(p), "bytes": p.stat().st_size, "zeilen": int(len(d)), "json_spalten": json_spalten}
        voll = {**manifest, "dateien": dateien}
        (hilf / MANIFEST).write_text(json.dumps(voll, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        if ziel.exists():                       # zweiter Lauf zur selben Zeit
            raise SchnappschussVorhanden(f"{ziel.name} liegt bereits vor")
        os.rename(hilf, ziel)
    except BaseException:
        shutil.rmtree(hilf, ignore_errors=True)
        raise
    if schreibschutz:
        for p in ziel.iterdir():
            os.chmod(p, stat.S_IREAD)
    return voll


def pruefen(ordner: Path) -> list[str]:
    """Befunde eines abgelegten Schnappschusses (leer = in Ordnung): Manifest fehlt, Datei fehlt oder zusätzlich, Prüfsumme."""
    ordner = Path(ordner)
    m = ordner / MANIFEST
    if not m.exists():
        return [f"{MANIFEST} fehlt"]
    try:
        manifest = json.loads(m.read_text(encoding="utf-8"))
    except Exception as f:  # noqa: BLE001
        return [f"{MANIFEST} nicht lesbar ({type(f).__name__})"]
    befunde = []
    erwartet = manifest.get("dateien") or {}
    for name, info in erwartet.items():
        p = ordner / name
        if not p.exists():
            befunde.append(f"{name} fehlt")
        elif sha256(p) != info.get("sha256"):
            befunde.append(f"{name}: Prüfsumme weicht ab")
    zusaetzlich = sorted(p.name for p in ordner.iterdir() if p.name != MANIFEST and p.name not in erwartet)
    befunde += [f"{n}: nicht im Manifest" for n in zusaetzlich]
    return befunde


def lesen(ordner: Path) -> tuple[dict, dict[str, pd.DataFrame]]:
    """Schnappschuss lesen (für Phase 1b); verweigert bei Befunden aus `pruefen`."""
    befunde = pruefen(ordner)
    if befunde:
        raise ValueError(f"Schnappschuss {Path(ordner).name} beschädigt: {'; '.join(befunde)}")
    manifest = json.loads((Path(ordner) / MANIFEST).read_text(encoding="utf-8"))
    return manifest, {n: pd.read_parquet(Path(ordner) / n) for n in manifest["dateien"]}


def git_stand(wurzel: Path) -> dict:
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=wurzel, capture_output=True, text=True, timeout=20).stdout.strip()
        aenderungen = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=wurzel, capture_output=True,
                                     text=True, timeout=20).stdout.strip()
        return {"commit": commit or None, "ungespeicherte_aenderungen": bool(aenderungen)}
    except Exception as f:  # noqa: BLE001
        return {"commit": None, "fehler": type(f).__name__}


# --- Erstellen ---------------------------------------------------------------------------------------------------
def erstellen(stichtag, jetzt: datetime, ziel: Path, *, bewertung: pd.DataFrame, universum: pd.DataFrame, kurse_quelle,
              kursfenster_monate: int, vermerk: str, quellen: dict, schreibschutz: bool, git: dict | None = None) -> dict:
    """Ein Schnappschuss: abschneiden, schreiben, Manifest. `kurse_quelle(symbol, start, ende) -> DataFrame | None`."""
    tag = pd.Timestamp(stichtag)
    if bewertung is None or len(bewertung) == 0:
        raise ValueError("Fundamentalbewertung fehlt – kein Teil-Schnappschuss")
    if universum is None or len(universum) == 0:
        raise ValueError("Betriebsuniversum fehlt – kein Teil-Schnappschuss")
    start = tag - pd.DateOffset(months=kursfenster_monate)
    u, u_info = universum_abschneiden(universum, tag)
    b, b_info = bewertung_abschneiden(bewertung, tag)
    symbole = sorted({str(s) for s in b["symbol"] if isinstance(s, str) and s}) if "symbol" in b.columns else []
    roh = {}
    for s in symbole:
        try:
            roh[s] = kurse_quelle(s, start.date(), tag.date())
        except Exception as f:  # noqa: BLE001 – einzelner Titel: Fehlliste, kein Abbruch
            roh[s] = None
            quellen.setdefault("kursfehler", {})[s] = type(f).__name__
    k, fehl, k_info = kurse_abschneiden(roh, tag, start)
    manifest = {
        "version": VERSION,
        "stichtag": str(tag.date()),
        "quartalsstichtag": ist_quartalsstichtag(tag),
        "abschneidepunkt": {"stichtag": str(tag.date()),
                            "kurse": "Datum ≤ Stichtag (Schluss der NYSE-Sitzung am Stichtag)",
                            "bewertung": "bekannt_ab ≤ Stichtag und Kursdatum ≤ Stichtag",
                            "universum": "Zusammensetzung zum Stichtag (mitglieder_am); Austritt nach dem Stichtag geleert"},
        "erstellt": jetzt.isoformat(timespec="seconds"),
        "erstellt_utc": jetzt.astimezone(timezone.utc).isoformat(timespec="seconds"),
        "vermerk": vermerk,
        "git": git if git is not None else {},
        "kursfenster": {"monate": kursfenster_monate, "von": str(start.date()), "bis": str(tag.date())},
        "zaehlung": {"universum": u_info, "bewertung": b_info, "kurse": k_info},
        "kurse_fehlliste": fehl,
        "quellen": quellen,
    }
    return schreiben(ziel, {"universum.parquet": u, "bewertung.parquet": b, "kurse.parquet": k}, manifest, schreibschutz=schreibschutz)


# --- Einbindung in den Tageslauf ------------------------------------------------------------------------------
def ablageordner(stichtag) -> Path:
    """Ordner im Betriebsbereich (ohne ihn anzulegen; `betriebspfad` würde den Elternordner auch in der Probe anlegen)."""
    from tradingbot.backtest.tresor import im_betriebsmodus
    from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
    from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

    if not im_betriebsmodus():
        raise BetriebsbereichGesperrt("Betriebsdaten sind nur im Tageslauf (Betriebsmodus) zugänglich")
    basis = PROJEKT_WURZEL / lade_konfiguration("betrieb")["daten"]["betriebsbereich"]
    return basis / ABLAGE / str(pd.Timestamp(stichtag).date())


def _frueher_im_fenster(journal, stichtag: date, vor: datetime) -> bool:
    """Lief im Fenster schon ein Tageslauf (Ereignis „tageslauf“ mit dieser NYSE-Sitzung) oder ein Versuch des Schnappschusses?"""
    bis = vor.replace(tzinfo=None).isoformat(timespec="seconds")
    z = journal.db.execute("SELECT 1 FROM ereignisse WHERE zeit < ? AND ((art='tageslauf' AND text LIKE ?) OR (art=? AND text LIKE ?)) LIMIT 1",
                           (bis, f"%NYSE {stichtag:%d.%m.%Y}%", EREIGNIS, f"{stichtag.isoformat()}:%")).fetchone()
    return z is not None


def _entfallen_gemeldet(journal, stichtag: date) -> bool:
    return journal.db.execute("SELECT 1 FROM ereignisse WHERE art=? AND text LIKE ? LIMIT 1",
                              (EREIGNIS_ENTFALLEN, f"{stichtag.isoformat()}:%")).fetchone() is not None


def _standard_kurse(symbol: str, start: date, ende: date):
    from tradingbot.daten.kurse import lade_kurse

    return lade_kurse(symbol, start, ende, heute=ende + timedelta(days=1))


def _standard_universum():
    from tradingbot.daten.universum import lade_universum

    return lade_universum(stand="betrieb")


def _sec_vermerk(bewertung) -> dict:
    v = {"bewertung": (getattr(bewertung, "attrs", {}) or {}).get("sec")}
    try:
        from tradingbot.betrieb import secmeldungen
        from tradingbot.daten.sec import sec_rohwurzel

        v["stand"] = secmeldungen.stand_lesen(sec_rohwurzel())
    except Exception as f:  # noqa: BLE001 – nur Vermerk
        v["stand"] = f"nicht lesbar ({type(f).__name__})"
    return v


def im_tageslauf(journal, erg, nyse, jetzt: datetime, *, betrieb: dict, bewertung_roh=None, bewertung_fn=None,
                 simulieren: bool = False, kurse_quelle=None, universum_quelle=None, git: dict | None = None) -> None:
    """Schritt im Tageslauf. Schreibt Meldungen in `erg` (meldungen, prognose, sofort) und Ereignisse ins Journal; wirft nie.
    `simulieren` (nur Probe mit aktiver Schicht): die aktuelle NYSE-Sitzung gilt nur für diesen Schritt als Stichtag."""
    from tradingbot.daten.schicht import aktive_schicht, lesepfad, schreibpfad

    stichtag = None
    try:
        e = einstellungen(betrieb)
        if simulieren:
            if aktive_schicht() is None:
                raise RuntimeError("Simulierter Stichtag nur in der Probe (Schicht aktiv)")
            stichtag = pd.Timestamp(nyse).date()
        else:
            stichtag = faelliger_stichtag(nyse, e["ab"])
        if stichtag is None:
            letzter = monatsbeginn_stichtag(nyse)
            if letzter >= e["ab"] and not lesepfad(ablageordner(letzter)).exists() and not _entfallen_gemeldet(journal, letzter):
                text = (f"Prognose-Schnappschuss {letzter:%d.%m.%Y} entfallen: kein Schnappschuss im Fenster bis zum NYSE-Schluss "
                        f"am Folgetag; wird nicht nachgebaut")
                erg.sofort.append(text)
                erg.meldungen.append(mld.hinweis(text))
                erg.prognose.append(text)
                journal.ereignis(EREIGNIS_ENTFALLEN, f"{letzter.isoformat()}: {text}")
            return
        ordner = ablageordner(stichtag)
        vorhanden = lesepfad(ordner)
        if vorhanden.exists():
            befunde = pruefen(vorhanden)
            if befunde:
                text = f"Prognose-Schnappschuss {stichtag:%d.%m.%Y}: liegt vor, aber beschädigt ({'; '.join(befunde)}) – nichts überschrieben"
                erg.sofort.append(text)
            else:
                m = json.loads((vorhanden / MANIFEST).read_text(encoding="utf-8"))
                text = (f"Prognose-Schnappschuss {stichtag:%d.%m.%Y}: liegt bereits vor (erstellt {m.get('erstellt', '?')[:16]}, "
                        f"Prüfsummen ok) – nichts geschrieben")
            erg.meldungen.append(mld.fehler(text) if befunde else mld.info(text))
            erg.prognose.append(text)
            return
        vermerk = "nachgeholt" if _frueher_im_fenster(journal, stichtag, jetzt) else "regulär"
        if simulieren:
            vermerk = f"simuliert (Probe), {vermerk}"
        bewertung = bewertung_roh
        if bewertung is None:
            if bewertung_fn is None:
                raise ValueError("Fundamentalbewertung fehlt und ist nicht berechenbar – kein Teil-Schnappschuss")
            bewertung = bewertung_fn(pd.Timestamp(stichtag))[0]
        universum, universum_meta = (universum_quelle or _standard_universum)()
        from tradingbot.konfiguration import PROJEKT_WURZEL

        quellen = {"kurse": "Kurs-Cache des Betriebs (Yahoo, Tiingo), Rohwerte in USD, splitbereinigt wie geliefert",
                   "bewertung": "engines/fundamental/aktuell.bewertung_am (Rohtabelle vor nicht_handelbare_entfernen)",
                   "universum": "lade_universum(stand='betrieb')", "universum_stand": universum_meta,
                   "sec": _sec_vermerk(bewertung)}
        ziel = schreibpfad(ordner)
        manifest = erstellen(stichtag, jetzt, ziel, bewertung=bewertung, universum=universum,
                             kurse_quelle=kurse_quelle or _standard_kurse, kursfenster_monate=e["kursfenster_monate"],
                             vermerk=vermerk, quellen=quellen, schreibschutz=aktive_schicht() is None,
                             git=git if git is not None else git_stand(PROJEKT_WURZEL))
        z = manifest["zaehlung"]
        mb = sum(d["bytes"] for d in manifest["dateien"].values()) / 1e6
        text = (f"Prognose-Schnappschuss {stichtag:%d.%m.%Y} ({vermerk}): {z['bewertung']['zeilen']} Titel bewertet, "
                f"{z['kurse']['reihen']} Kursreihen ({len(manifest['kurse_fehlliste'])} in der Fehlliste), "
                f"{mb:.1f} MB, Prüfsummen abgelegt")
        erg.meldungen.append(mld.info(text))
        erg.prognose.append(text)
        journal.ereignis(EREIGNIS, f"{stichtag.isoformat()}: abgelegt ({vermerk})")
    except Exception as f:  # noqa: BLE001 – der Schritt darf den Tageslauf nie stoppen
        wann = f"{stichtag:%d.%m.%Y}" if stichtag else "(Stichtag unbekannt)"
        text = (f"Prognose-Schnappschuss {wann} fehlgeschlagen ({type(f).__name__}: {str(f)[:200]}) – neuer Versuch mit einem "
                f"weiteren Tageslauf bis zum nächsten NYSE-Schluss möglich")
        erg.sofort.append(text)
        erg.meldungen.append(mld.fehler(text))
        erg.prognose.append(text)
        try:
            if stichtag:
                journal.ereignis(EREIGNIS, f"{stichtag.isoformat()}: fehlgeschlagen ({type(f).__name__})")
        except Exception:  # noqa: BLE001
            pass
