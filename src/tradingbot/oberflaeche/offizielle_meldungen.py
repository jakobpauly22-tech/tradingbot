"""Offizielle Meldungen: 8-K-Einreichungen bei der SEC (docs/OBERFLAECHE.md, Teil 4). Reine Anzeige, keine Bewertung.

`abrufen` läuft nur in tools/firmenmeldungen_anzeige.py und legt die Ablage an; die Seite liest nur diese Datei. Bezeichnungen der Punkte
nach dem amtlichen Formular 8-K (https://www.sec.gov/about/forms/form8-k.pdf, gelesen 23.12.2026), in `config/nachrichten_anzeige.yaml`.
Ein unbekannter Punkt erscheint nur mit seiner Nummer."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from tradingbot.oberflaeche.daten import tag

DATEI = "anzeige/meldungen_8k.json"        # unter daten/betrieb
VERSION = 1
SATZ = "Pflichtmeldungen der Firma an die US-Börsenaufsicht SEC (8-K), ohne Bewertung."
NICHT_DA = "Die offiziellen Meldungen sind noch nicht abgerufen."
KEINE_FIRMA = "Für diese Firma sind keine Meldungen abgerufen."


# --- Abruf (nur Werkzeug) -----------------------------------------------------------------------------------------------------
def acht_k(submissions: dict, ab) -> list[dict]:
    """8-K und 8-K/A ab dem Tag `ab`, neueste zuerst: {tag, form, punkte}."""
    from tradingbot.daten.delisting import einreichungen

    t = einreichungen(submissions)
    t = t[t["form"].isin(["8-K", "8-K/A"]) & (t["datum"] >= pd.Timestamp(ab))].sort_values("datum", ascending=False, kind="stable")
    return [{"tag": f"{z.datum:%Y-%m-%d}", "form": z.form, "punkte": re.findall(r"\d+\.\d+", z.items)} for z in t.itertuples()]


def abrufen(ziele: dict[str, dict], client, jetzt: datetime, regeln: dict, alt: dict | None = None) -> tuple[dict, list[str]]:
    """Ablage für alle Ziele {Ticker: {cik}} und die Fehler. Eine Firma, die nicht abrufbar ist, behält ihren alten Stand. Eine
    Sperre der SEC (403) bricht den ganzen Lauf ab, die alte Datei bleibt dann stehen."""
    from tradingbot.daten.sec import SecGesperrt

    ab, firmen, fehler = jetzt.date() - timedelta(days=int(regeln["aufbewahren_tage"])), {}, []
    for ticker, z in ziele.items():
        try:
            subs, geholt = client.submissions(int(z["cik"]))
            firmen[ticker] = {"stand": geholt.astimezone().replace(tzinfo=None).isoformat(timespec="minutes"), "meldungen": acht_k(subs, ab)}
        except SecGesperrt:
            raise
        except Exception as f:  # noqa: BLE001 – eine Firma darf die anderen nicht aufhalten
            fehler.append(f"{ticker}: {type(f).__name__}")
            if (alter := ((alt or {}).get("firmen") or {}).get(ticker)) is not None:
                firmen[ticker] = alter
    return {"version": VERSION, "erstellt": jetzt.isoformat(timespec="minutes"), "firmen": firmen}, fehler


def ablegen(inhalt: dict, pfad: Path) -> None:
    pfad = Path(pfad)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_suffix(".tmp")
    neu.write_text(json.dumps(inhalt, ensure_ascii=False), encoding="utf-8")
    os.replace(neu, pfad)


# --- Anzeige --------------------------------------------------------------------------------------------------------------------
def laden(pfad: Path) -> dict | None:
    """Ablage oder None. Eine fehlende, kaputte oder fremde Datei darf die Seite nie stören."""
    try:
        x = json.loads(Path(pfad).read_text(encoding="utf-8"))
        return x if isinstance(x, dict) and x.get("version") == VERSION and isinstance(x.get("firmen"), dict) else None
    except (OSError, ValueError):
        return None


def firma(ablage: dict | None, ticker: str, jetzt: datetime, regeln: dict) -> dict:
    """Block einer Firma: {satz, stand, zeilen: [{tag, zusatz, punkte: [[Nummer, Bezeichnung]]}], leer} oder {satz, fehlt}."""
    if ablage is None:
        return {"satz": SATZ, "fehlt": NICHT_DA}
    f = ablage["firmen"].get(ticker)
    if f is None:
        return {"satz": SATZ, "fehlt": KEINE_FIRMA}
    heute, n = jetzt.date(), int(regeln["tage"])
    von, bis = (heute - timedelta(days=n)).isoformat(), heute.isoformat()
    namen = regeln["punkte"]
    zeilen = [{"tag": tag(m["tag"]), "zusatz": "Berichtigung" if m["form"].endswith("/A") else "",
               "punkte": [[p, namen.get(p, "")] for p in m["punkte"]]} for m in f["meldungen"] if von <= m["tag"] <= bis]
    stand = datetime.fromisoformat(f["stand"])
    return {"satz": SATZ, "stand": f"Stand {tag(stand, jahr=True)}, {stand:%H:%M} Uhr.", "zeitraum": f"In {n} Tagen", "zeilen": zeilen,
            "leer": "" if zeilen else f"Keine Meldung in den letzten {n} Tagen."}
