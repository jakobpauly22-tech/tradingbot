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

from tradingbot import meldung as mld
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
                meldungen.append(mld.info(f"Prognose-Vorwärtsprotokoll {pd.Timestamp(name):%d.%m.%Y}: Prognose für {z['titel']} Titel abgelegt"))
            e, e2 = vw.label_termine(name, int(kv["horizont_monate"]))
            l_ordner = ablage / name / "label"
            if nyse >= e2 and not lesepfad(l_ordner).exists():
                m = label_ablegen(name, lesepfad(p_ordner), schreibpfad(l_ordner), horizont=int(kv["horizont_monate"]),
                                  kurse_quelle=kurse_quelle or ps._standard_kurse, abgang=abgang or _standard_abgang(k["fundamental"]),
                                  git=git, jetzt=jetzt, schreibschutz=schreibschutz, abspaltungen=abspaltungen_fuer_labels(kv.get("abspaltungen") or []))
                z = m["zaehlung"]
                ohne = {a: n for a, n in z["ende_art"].items() if a in vw.KEIN_LABEL}
                meldungen.append(mld.info(f"Prognose-Vorwärtsprotokoll {pd.Timestamp(name):%d.%m.%Y}: Labels für {z['mit_label']} von {z['titel']} "
                                          f"Titeln" + (f", kein Label: {', '.join(f'{a} {n}' for a, n in ohne.items())}" if ohne else "")
                                          + (f", Abspaltung im Horizont markiert {z['abspaltung_markiert']} (ergänzt {z['abspaltung_ergaenzt']})"
                                             if z.get("abspaltung_markiert") else "")))
        except Exception as f:  # noqa: BLE001 – ein Stichtag darf die anderen nicht blockieren
            fehler.append(f"Prognose-Vorwärtsprotokoll {name}: {type(f).__name__}: {str(f)[:200]}")
            log.exception("Prognose-Vorwärtsprotokoll %s", name)
    return meldungen, fehler


KONFIG_DATEI = "config/prognose_vorwaerts.yaml"
UNGEPRUEFT_DATEI = "prognose/abspaltungen_ungeprueft.jsonl"     # im Betriebsbereich, nicht in Git
GLEICHER_EX_TAG_TAGE = 3


class UngeprueftKontrolle(ValueError):
    """Die Datendatei der ungeprüften Abspaltungen passt nicht zu ihrer Prüfsummenkette (verändert statt angehängt)."""


def ungeprueft_datei() -> Path:
    from tradingbot.betrieb.speicher import betriebspfad

    return betriebspfad(UNGEPRUEFT_DATEI)


def _sha(daten: bytes) -> str:
    import hashlib

    return hashlib.sha256(daten).hexdigest()


def ungeprueft_lesen(datei: Path) -> list[dict]:
    """Alle Zeilen der Datendatei; jede trägt `vorher_sha256` = SHA-256 aller Bytes davor. Passt eine nicht:
    `UngeprueftKontrolle` (die Datei darf nur wachsen)."""
    if not datei.exists():
        return []
    roh = datei.read_bytes()
    zeilen, pos = [], 0
    for zeile in roh.splitlines(keepends=True):
        satz = json.loads(zeile)
        if satz.get("vorher_sha256") != _sha(roh[:pos]):
            raise UngeprueftKontrolle(f"{datei.name}: Zeile {len(zeilen) + 1} passt nicht zur Prüfsummenkette")
        zeilen.append(satz)
        pos += len(zeile)
    return zeilen


def _ungeprueft_anhaengen(lese: Path, schreibe: Path, saetze: list[dict]) -> None:
    """Sätze anhängen (nie umschreiben); danach Kontrolle der ganzen Kette."""
    vorher = lese.read_bytes() if lese.exists() else b""
    ungeprueft_lesen(lese)
    if schreibe != lese and vorher and not schreibe.exists():           # Probe-Schicht: Kopie als Ausgangsstand
        schreibe.parent.mkdir(parents=True, exist_ok=True)
        schreibe.write_bytes(vorher)
    inhalt = vorher
    schreibe.parent.mkdir(parents=True, exist_ok=True)
    with open(schreibe, "ab") as f:
        for s in saetze:
            zeile = (json.dumps({**s, "vorher_sha256": _sha(inhalt)}, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
            f.write(zeile)
            inhalt += zeile
    if schreibe.read_bytes() != inhalt:
        raise UngeprueftKontrolle(f"{schreibe.name}: Kontrolle nach dem Anhängen fehlgeschlagen")
    ungeprueft_lesen(schreibe)


def _gleich(a: dict, b: dict) -> bool:
    return str(a.get("ticker")) == str(b.get("ticker")) and \
        abs((pd.Timestamp(str(a.get("datum"))) - pd.Timestamp(str(b.get("datum")))).days) <= GLEICHER_EX_TAG_TAGE


def offene_ungepruefte(saetze: list[dict]) -> list[dict]:
    """Einträge der Datendatei ohne späteren Vermerk „übernommen“. Ein Vermerk „ersetzt“ (Flex-Beleg oder endgültiges Verhältnis
    aus einer späteren SEC-Meldung, Jakob 22.12.2026) blendet nur SEC-Einträge aus, die davor stehen, nie den Flex-Eintrag."""
    eintraege = [(i, s) for i, s in enumerate(saetze) if s.get("art") == "eintrag"]
    uebernommen = [s for s in saetze if s.get("art") == "übernommen"]
    ersetzt = [(i, s) for i, s in enumerate(saetze) if s.get("art") == "ersetzt"]
    return [e for i, e in eintraege if not any(_gleich(e, u) for u in uebernommen)
            and not (_ist_sec(e) and any(j > i and _gleich(e, x) for j, x in ersetzt))]


def _ist_sec(e: dict) -> bool:
    """Quelle SEC-Meldung (betrieb/abspaltung_universum.py); Einträge ohne `quelle_art` stammen aus Flex."""
    return e.get("quelle_art", "flex") == "sec"


def _cik_standard(ticker: str) -> int | None:
    """CIK der Mutter: Ziele der Vorwarnung (Bestand), sonst Betriebsuniversum."""
    from tradingbot.betrieb import abspaltung_vorwarnung as av

    z = ((av.lies(av.ZIELE) or {}).get("titel") or {}).get(ticker) or {}
    if z.get("cik"):
        return int(z["cik"])
    from tradingbot.daten.universum import lade_universum

    u, _ = lade_universum(stand="betrieb")
    treffer = u[(u["ticker"].astype(str).str.replace(".", "-", regex=False) == ticker.replace(".", "-")) & u["cik"].notna()]
    return int(treffer["cik"].iloc[-1]) if len(treffer) else None


def abspaltungen_aus_flex(journal, *, datei: Path | None = None, schreibdatei: Path | None = None, bestaetigt: list[dict] | None = None,
                          cik: Callable[[str], int | None] | None = None, jetzt: datetime | None = None) -> list[str]:
    """Nachtrag 21.12.2026 (5), Zusatz (2): gebuchte Abspaltungen laut Flex (Einstandsaufteilung A4/S7 im Journal-Zustand)
    als ungeprüfte Einträge an die Datendatei im Betriebsbereich anhängen (nicht in Git). Kursfaktor
    f = (C_M + r · C_T) / C_M aus den unbereinigten Schlusskursen der Buchung, datum = Kurstag (Ex-Tag). Steht die
    Abspaltung schon in der Konfiguration (bestätigt; gleiche Mutter, Ex-Tag ±3 Tage) oder in der Datei: kein neuer Eintrag.
    Offene Einträge, die Jakob in die Konfiguration übernommen hat, bekommen den Vermerk „übernommen“. Gibt Meldungen."""
    from tradingbot.betrieb import kapitalmassnahmen as km
    from tradingbot.daten.schicht import lesepfad, schreibpfad
    from tradingbot.konfiguration import lade_konfiguration

    if datei is None:
        roh = ungeprueft_datei()
        datei, schreibdatei = lesepfad(roh), schreibpfad(roh)
    schreibdatei = schreibdatei or datei
    bestaetigt = list(bestaetigt if bestaetigt is not None else lade_konfiguration("prognose_vorwaerts").get("abspaltungen") or [])
    saetze = ungeprueft_lesen(datei)
    jetzt_text = (jetzt or datetime.now()).isoformat(timespec="seconds")
    cik = cik or _cik_standard
    neu, meldungen = [], []
    for e in offene_ungepruefte(saetze):
        if any(_gleich(e, b) for b in bestaetigt):
            neu.append({"art": "übernommen", "ticker": e["ticker"], "datum": e["datum"], "erfasst": jetzt_text})
            meldungen.append(mld.info(f"Prognose-Abspaltungen: {e['ticker']} Ex-Tag {e['datum']} in {KONFIG_DATEI} übernommen – in der "
                                      "Datendatei als „übernommen“ vermerkt"))
    alle = [s for s in saetze if s.get("art") == "eintrag" and not _ist_sec(s)]
    aus_sec = [e for e in offene_ungepruefte(saetze) if _ist_sec(e)]
    for beleg, e in sorted((journal.zustand(km.ABSPALTUNGEN) or {}).items()):
        if not isinstance(e, dict) or "anteil_tochter" not in e or not e.get("mutter") or not e.get("kurstag"):
            continue
        kandidat = {"ticker": e["mutter"], "datum": str(pd.Timestamp(e["kurstag"]).date())}
        if any(_gleich(kandidat, x) for x in bestaetigt + alle + [n for n in neu if n["art"] == "eintrag"]):
            continue
        c_m, c_t, r = float(e["c_mutter"]), float(e["c_tochter"]), float(e["r"])
        f = (c_m + r * c_t) / c_m
        firma = cik(e["mutter"])
        if firma is None or not f > 1:
            meldungen.append(mld.hinweis(f"Prognose-Abspaltungen: {e['mutter']} ({beleg}) nicht erfasst – "
                                         + ("CIK unbekannt" if firma is None else f"Kursfaktor {f:.6f} nicht > 1") + "; bitte von Hand"))
            continue
        neu.append({"art": "eintrag", "quelle_art": "flex", "firma": int(firma), **kandidat, "kursfaktor": round(f, 6), "erfasst": jetzt_text,
                    "quelle": f"Flex {beleg}, gebucht {str(e.get('gebucht', ''))[:10]}, {e['mutter']} {c_m:.2f} + {r:g} × "
                              f"{e.get('tochter')} {c_t:.2f}"})
        meldungen.append(mld.info(f"Prognose-Abspaltungen: {e['mutter']} Ex-Tag {kandidat['datum']}, Kursfaktor {f:.6f} als ungeprüft "
                                  "erfasst (Labels nutzen ihn; Bestätigung im Quartals-Review)"))
        for s in (s for s in aus_sec if _gleich(s, kandidat)):
            neu.append({"art": "ersetzt", "ticker": s["ticker"], "datum": s["datum"], "erfasst": jetzt_text, "durch": f"Flex {beleg}"})
            meldungen.append(mld.info(f"Prognose-Abspaltungen: SEC-Eintrag {s['ticker']} Ex-Tag {s['datum']} (Kursfaktor {s['kursfaktor']:.6f}) "
                                      "durch den Flex-Beleg ersetzt, bleibt in der Datei stehen"))
    if neu:
        _ungeprueft_anhaengen(datei, schreibdatei, neu)
    return meldungen


def abspaltungen_fuer_labels(bestaetigt: list[dict], datei: Path | None = None) -> list[dict]:
    """Konfiguration (bestätigt) plus offene ungeprüfte Einträge der Datendatei, die nicht schon bestätigt sind. Außerhalb
    des Betriebsmodus (Tests, Werkzeuge) gibt es keine Datendatei: nur die Konfiguration."""
    if datei is None:
        from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
        from tradingbot.daten.schicht import lesepfad

        try:
            datei = lesepfad(ungeprueft_datei())
        except BetriebsbereichGesperrt:
            return list(bestaetigt)
    offen = [{k: v for k, v in e.items() if k in ("firma", "ticker", "datum", "kursfaktor", "quelle")} | {"status": "ungeprüft"}
             for e in offene_ungepruefte(ungeprueft_lesen(datei)) if not any(_gleich(e, b) for b in bestaetigt)]
    return list(bestaetigt) + offen


def ungepruefte_abspaltungen(datei: Path | None = None) -> list[dict]:
    """Offene ungeprüfte Einträge (Quartals-Review). Ohne Betriebsmodus (Tests, Werkzeuge außerhalb): leer."""
    if datei is None:
        from tradingbot.betrieb.speicher import BetriebsbereichGesperrt
        from tradingbot.daten.schicht import lesepfad

        try:
            datei = lesepfad(ungeprueft_datei())
        except BetriebsbereichGesperrt:
            return []
    return offene_ungepruefte(ungeprueft_lesen(datei))


def im_tageslauf(journal, erg, nyse, jetzt: datetime, **kw) -> None:
    """Schritt im Tageslauf direkt nach Schritt S. Wirft nie; Fehler als Sofortmeldung und Meldung. Davor: gebuchte
    Abspaltungen aus Flex als ungeprüft in die Datendatei (Nachtrag 21.12.2026 (5) mit Zusatz; Probe: über die Schicht)."""
    vorab, vorab_fehler = [], []
    try:
        vorab = abspaltungen_aus_flex(journal)
    except Exception as f:  # noqa: BLE001
        vorab_fehler = [f"Prognose-Abspaltungen aus Flex nicht eingetragen ({type(f).__name__}: {str(f)[:200]})"]
    try:
        meldungen, fehler = verarbeiten(nyse, jetzt, **kw)
    except Exception as f:  # noqa: BLE001
        meldungen, fehler = [], [f"Prognose-Vorwärtsprotokoll: {type(f).__name__}: {str(f)[:200]}"]
        log.exception("Prognose-Vorwärtsprotokoll")
    meldungen, fehler = vorab + meldungen, fehler + vorab_fehler
    for text in meldungen:
        erg.meldungen.append(text)
        erg.prognose.append(text)
    for text in fehler:
        text = f"{text} – Lauf geht weiter, neuer Versuch im nächsten Tageslauf"
        erg.sofort.append(text)
        erg.meldungen.append(mld.fehler(text))
        erg.prognose.append(text)
    try:
        if meldungen or fehler:
            journal.ereignis(EREIGNIS, f"{len(meldungen)} abgelegt, {len(fehler)} Fehler")
    except Exception:  # noqa: BLE001
        pass
