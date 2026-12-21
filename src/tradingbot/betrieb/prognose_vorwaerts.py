"""Vorwärtsprotokoll der Prognose-Engine im Tageslauf (docs/BETRIEB.md, Abschnitt „Prognose-Vorwärtsprotokoll im
Tageslauf“; docs/PROGNOSE.md, Nachtrag 21.12.2026 (2)).

Direkt nach dem Prognose-Schnappschuss (Schritt S): Für jeden Schnappschuss ohne Prognose wird sie aus genau diesem
Schnappschuss gerechnet und abgelegt; für jeden Stichtag, dessen Label-Ende e' erreicht ist, das Label. Reine Diagnose.

Ablage `daten/betrieb/prognose/vorwaerts/<stichtag>/prognose/` und `…/label/` (Manifest mit SHA-256 je Datei, unveränderlich;
in der Probe nur über die Schicht). Der Schritt wirft nie: Fehler je Stichtag gehen als Sofortmeldung (Telegram) und ins
Log; Schnappschuss und Handel laufen weiter (Änderung 2 Jakob 21.12.2026). Vor dem Januar 2030 nur Zählungen (V2).
"""
from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime
from pathlib import Path
from typing import Callable

import pandas as pd

from tradingbot.betrieb import prognose_schnappschuss as ps
from tradingbot.prognose import vorwaerts as vw

log = logging.getLogger(__name__)
EREIGNIS = "prognose_vorwaerts"
TAG_MUSTER = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def konfiguration() -> dict:
    from tradingbot.konfiguration import lade_konfiguration

    return {"vorwaerts": lade_konfiguration("prognose_vorwaerts"), "prognose": lade_konfiguration("prognose"),
            "fundamental": lade_konfiguration("fundamental"), "technik": lade_konfiguration("technik")}


def basisordner(unterordner: str) -> Path:
    """Ordner im Betriebsbereich (nur im Betriebsmodus), z. B. „prognose/eingaenge“."""
    betriebsbereich = ps.ablageordner("2000-01-01").parent.parent.parent      # <bereich>/prognose/eingaenge/<tag>
    return betriebsbereich / unterordner


def stichtage_vorhanden(basis: Path) -> list[str]:
    """Namen (JJJJ-MM-TT) der Unterordner im Original und, bei aktiver Schicht, in der Schicht."""
    from tradingbot.daten.schicht import aktive_schicht, schreibpfad

    orte = [basis] + ([schreibpfad(basis)] if aktive_schicht() is not None else [])
    namen = set()
    for o in orte:
        if o.exists():
            namen |= {p.name for p in o.iterdir() if p.is_dir() and TAG_MUSTER.match(p.name)}
    return sorted(namen)


def _versionen(k: dict, git: str) -> dict[str, str]:
    from tradingbot.prognose.schnittstelle import engine_version

    kp = k["prognose"]
    return {"fundamental": engine_version("fundamental", kp["version"], {"prognose": kp, "fundamental": k["fundamental"]}, git),
            **{e: engine_version(e, kp["version"], {"prognose": kp, "technik": k["technik"]["strategien"]}, git)
               for e in ("technik", "markt")}}


def prognose_ablegen(stichtag: str, schnappschuss: Path, ziel: Path, *, k: dict, modell: dict, git: dict, jetzt: datetime,
                     schreibschutz: bool) -> dict:
    """Prognose eines Stichtags aus seinem Schnappschuss rechnen und ablegen."""
    vw.pruefe_nicht_reserviert(stichtag)
    s_manifest, teile = ps.lesen(schnappschuss)                    # Prüfsummen des Schnappschusses vorher geprüft
    merkmale = list(k["prognose"]["merkmale"])
    breit, zaehl = vw.merkmale_aus_schnappschuss(stichtag, teile["bewertung.parquet"], teile["kurse.parquet"],
                                                 konfig_prognose=k["prognose"], konfig_fundamental=k["fundamental"],
                                                 konfig_technik=k["technik"], versionen=_versionen(k, (git.get("commit") or "?")[:7]))
    tabelle = vw.prognose_rechnen(breit, modell, merkmale)
    manifest = {"art": "Prognose-Vorwärtsprotokoll (Phase 1b), nur Diagnose", "stichtag": stichtag,
                "quartalsstichtag": bool(s_manifest.get("quartalsstichtag")), "erstellt": jetzt.isoformat(timespec="seconds"),
                "git": git, "schnappschuss": {"ordner": schnappschuss.name, "manifest_sha256": ps.sha256(schnappschuss / ps.MANIFEST),
                                              "vermerk": s_manifest.get("vermerk")},
                "vorwaertsmodell": {"lauf": modell["lauf"], "sha256": modell["sha256"]}, "zaehlung": zaehl}
    return ps.schreiben(ziel, {"prognose.parquet": tabelle}, manifest, schreibschutz=schreibschutz)


def label_ablegen(stichtag: str, prognose_ordner: Path, ziel: Path, *, horizont: int, kurse_quelle: Callable, abgang: Callable,
                  git: dict, jetzt: datetime, schreibschutz: bool, abspaltungen: list[dict] | None = None) -> dict:
    """Label eines Stichtags rechnen und ablegen (erst wenn e' erreicht ist; das prüft der Aufrufer)."""
    vw.pruefe_nicht_reserviert(stichtag)
    p_manifest, teile = ps.lesen(prognose_ordner)
    e, e2 = vw.label_termine(stichtag, horizont)
    labels = vw.labels_rechnen(teile["prognose.parquet"][["datum", "firma", "ticker"]], e, e2, kurse_quelle=kurse_quelle, abgang=abgang,
                               abspaltungen=vw.abspaltungen_je_firma(abspaltungen))
    zaehl = {"titel": int(len(labels)), "mit_label": int(labels["y"].notna().sum()),
             "abspaltung_markiert": int(labels["abspaltung"].notna().sum()),
             "abspaltung_ergaenzt": int(((labels["faktor"] - labels["faktor_roh"]).abs() > 0).sum()),
             "ende_art": {str(a): int(n) for a, n in labels["ende_art"].value_counts().sort_index().items()}}
    manifest = {"art": "Label des Vorwärtsprotokolls (Phase 1b), nur Diagnose", "stichtag": stichtag,
                "quartalsstichtag": bool(p_manifest.get("quartalsstichtag")), "ausfuehrung": str(e), "ausfuehrung_naechste": str(e2),
                "erstellt": jetzt.isoformat(timespec="seconds"), "git": git,
                "prognose_manifest_sha256": ps.sha256(prognose_ordner / ps.MANIFEST), "zaehlung": zaehl}
    return ps.schreiben(ziel, {"label.parquet": labels}, manifest, schreibschutz=schreibschutz)


def _standard_abgang(kf: dict) -> Callable:
    from tradingbot.daten.universum import lade_universum
    from tradingbot.konfiguration import lade_konfiguration

    universum, _ = lade_universum(stand="betrieb")
    client = None

    def submissions(cik: int):
        nonlocal client
        if client is None:
            from tradingbot.daten.sec import SecClient
            client = SecClient()
        return client.submissions(cik)[0]

    return vw.abgang_betrieb(universum, kf, submissions=submissions,
                             korrekturen=lade_konfiguration("universum_korrekturen").get("delisting", []))


def verarbeiten(nyse, jetzt: datetime, *, k: dict | None = None, eingaenge: Path | None = None, ablage: Path | None = None,
                kurse_quelle: Callable | None = None, abgang: Callable | None = None, git: dict | None = None) -> tuple[list[str], list[str]]:
    """Alle fälligen Prognosen und Labels. Gibt (Meldungen, Fehler) zurück; ein Fehler betrifft nur seinen Stichtag."""
    from tradingbot.daten.schicht import aktive_schicht, lesepfad, schreibpfad
    from tradingbot.konfiguration import PROJEKT_WURZEL

    k = k or konfiguration()
    kv = k["vorwaerts"]
    eingaenge = eingaenge or basisordner(ps.ABLAGE)
    ablage = ablage or basisordner(kv["ablage"])
    git = git if git is not None else ps.git_stand(PROJEKT_WURZEL)
    schreibschutz = aktive_schicht() is None
    nyse = pd.Timestamp(nyse).date()
    modell = None
    meldungen, fehler = [], []
    for name in stichtage_vorhanden(eingaenge):
        try:
            if pd.Timestamp(name).date() > nyse:
                continue
            p_ordner = ablage / name / "prognose"
            if not lesepfad(p_ordner).exists():
                if modell is None:
                    modell = vw.lade_vorwaertsmodell(PROJEKT_WURZEL / kv["modell_lauf"], list(k["prognose"]["merkmale"]))
                    if modell["sha256"] != kv["modell_sha256"]:
                        raise ValueError("Vorwärtsmodell weicht von config/prognose_vorwaerts.yaml ab")
                m = prognose_ablegen(name, lesepfad(eingaenge / name), schreibpfad(p_ordner), k=k, modell=modell, git=git,
                                     jetzt=jetzt, schreibschutz=schreibschutz)
                z = m["zaehlung"]
                meldungen.append(f"Prognose-Vorwärtsprotokoll {pd.Timestamp(name):%d.%m.%Y}: Prognose für {z['titel']} Titel abgelegt")
            e, e2 = vw.label_termine(name, int(kv["horizont_monate"]))
            l_ordner = ablage / name / "label"
            if nyse >= e2 and not lesepfad(l_ordner).exists():
                m = label_ablegen(name, lesepfad(p_ordner), schreibpfad(l_ordner), horizont=int(kv["horizont_monate"]),
                                  kurse_quelle=kurse_quelle or ps._standard_kurse, abgang=abgang or _standard_abgang(k["fundamental"]),
                                  git=git, jetzt=jetzt, schreibschutz=schreibschutz, abspaltungen=kv.get("abspaltungen") or [])
                z = m["zaehlung"]
                ohne = {a: n for a, n in z["ende_art"].items() if a in vw.KEIN_LABEL}
                meldungen.append(f"Prognose-Vorwärtsprotokoll {pd.Timestamp(name):%d.%m.%Y}: Labels für {z['mit_label']} von {z['titel']} "
                                 f"Titeln" + (f", kein Label: {', '.join(f'{a} {n}' for a, n in ohne.items())}" if ohne else "")
                                 + (f", Abspaltung im Horizont markiert {z['abspaltung_markiert']} (ergänzt {z['abspaltung_ergaenzt']})"
                                    if z.get("abspaltung_markiert") else ""))
        except Exception as f:  # noqa: BLE001 – ein Stichtag darf die anderen nicht blockieren
            fehler.append(f"Prognose-Vorwärtsprotokoll {name}: {type(f).__name__}: {str(f)[:200]}")
            log.exception("Prognose-Vorwärtsprotokoll %s", name)
    return meldungen, fehler


def im_tageslauf(journal, erg, nyse, jetzt: datetime, **kw) -> None:
    """Schritt im Tageslauf direkt nach Schritt S. Wirft nie; Fehler als Sofortmeldung und Meldung."""
    try:
        meldungen, fehler = verarbeiten(nyse, jetzt, **kw)
    except Exception as f:  # noqa: BLE001
        meldungen, fehler = [], [f"Prognose-Vorwärtsprotokoll: {type(f).__name__}: {str(f)[:200]}"]
        log.exception("Prognose-Vorwärtsprotokoll")
    for text in meldungen:
        erg.meldungen.append(text)
        erg.prognose.append(text)
    for text in fehler:
        text = f"{text} – Lauf geht weiter, neuer Versuch im nächsten Tageslauf"
        erg.sofort.append(text)
        erg.meldungen.append(text)
        erg.prognose.append(text)
    try:
        if meldungen or fehler:
            journal.ereignis(EREIGNIS, f"{len(meldungen)} abgelegt, {len(fehler)} Fehler")
    except Exception:  # noqa: BLE001
        pass
