"""Nachrichten zur Firma aus dem Briefing-Archiv (docs/OBERFLAECHE.md, Teil 4). Reine Anzeige, liest nur `daten/briefings`.

Die Texte stammen aus Newslettern, also von außen: Sie werden nur gekürzt und angezeigt, nie ausgewertet oder ausgeführt. Links bleiben
weg, die Quelle ist der Name des Newsletters. Ungültige Dateien (tools/pruefe_bot_anhang.py) zählen nicht, eine Meldung gilt erst ab
`erstellt_um`. Fehlt etwas, steht dort ein kurzer Satz; die Seite bleibt voll nutzbar.
Bei Format 1.2 fallen Kursbewegungen weg, und die Firma muss zusätzlich an der Börse US notiert sein (docs/NEWS.md, 2.11)."""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

from tradingbot.oberflaeche.daten import tag

SATZ = "Aus Newslettern, von Claude eingeordnet. Zählt nicht für die Auswahl."
NICHT_DA = "Das Nachrichten-Archiv ist nicht verfügbar."
OHNE_NAME = "Der Firmenname ist nicht bekannt, deshalb lassen sich keine Meldungen zuordnen."
STAERKE = {1: "gering", 2: "deutlich", 3: "hoch"}
RICHTUNG = {"positiv": "plus", "negativ": "minus", "neutral": "neutral"}


def _ortszeit(text: str) -> datetime:
    t = datetime.fromisoformat(text)
    return t.astimezone().replace(tzinfo=None) if t.tzinfo else t


def laden(ordner: Path, pruefe_datei=None) -> list[dict] | None:
    """Alle Meldungen der gültigen Dateien mit `datum` und `bekannt` (Zeitpunkt der Datei, Ortszeit); None ohne nutzbare Datei."""
    if pruefe_datei is None:
        from tradingbot.betrieb.briefingstand import _pruefer
        from tradingbot.konfiguration import PROJEKT_WURZEL

        pruefe_datei = _pruefer(PROJEKT_WURZEL).pruefe_datei
    aus, dateien = [], 0
    for pfad in sorted(Path(ordner).glob("*.json")) if Path(ordner).is_dir() else []:
        try:
            if pruefe_datei(pfad)[0] == "ungültig":
                continue
            d = json.loads(pfad.read_text(encoding="utf-8"))
            kopf = {"datum": date.fromisoformat(d["datum"]), "bekannt": _ortszeit(d["erstellt_um"]), "schema_version": d["schema_version"]}
            meldungen = [{**n, **kopf} for n in d["nachrichten"] if not (kopf["schema_version"] == "1.2" and n["art"] == "Kursbewegung")]
        except Exception:  # noqa: BLE001 – eine kaputte Datei darf die Seite nie stören
            continue
        dateien += 1
        aus += meldungen or [{**kopf, "titel": None}]
    return aus if dateien else None


# --- Zuordnung ----------------------------------------------------------------------------------------------------------------
def _worte(text: str) -> set[str]:
    t = unicodedata.normalize("NFKD", text.lower().replace("'", "").replace("’", ""))
    return set(re.findall(r"[a-z0-9]+", "".join(z for z in t if not unicodedata.combining(z))))


def passt_zur_firma(n: dict, ticker: str, name: str | None, mehrdeutig=()) -> bool:
    """Kürzel gleich und `anlage` „Aktie <Name>“, dessen Wörter alle im Firmennamen vorkommen (oder genau das Kürzel). Kürzel gibt
    es an mehreren Börsen doppelt; im Titel wird nicht gesucht („Williams“ ist meist der Fed-Präsident). Ab 1.2 zusätzlich `boerse` US: Alle Firmen
    des Bots sind dort notiert (EL = Estée Lauder in den USA, EssilorLuxottica in Paris)."""
    if n.get("schema_version") == "1.2" and n.get("boerse") != "US":
        return False
    if str(n.get("ticker") or "").replace(".", "-") != ticker or not str(n.get("anlage", "")).startswith("Aktie "):
        return False
    kurz = n["anlage"].removeprefix("Aktie ").strip()
    if kurz in mehrdeutig and n.get("region") != "USA":
        return False
    return kurz.replace(".", "-") == ticker or bool(_worte(kurz)) and _worte(kurz) <= _worte(name or "")


def _firmenname(ticker: str) -> str:
    """Name aus den lokalen Quellen des Bots, ohne Kürzel."""
    from tradingbot.betrieb.ansicht import anzeigename

    return re.sub(r"\s*\([^()]*\)$", "", anzeigename(ticker))


def _text(x, hoechstens: int) -> str:
    """Steuer- und Richtungszeichen raus, Leerraum zusammenfassen, kürzen."""
    t = " ".join("".join(z if unicodedata.category(z)[0] != "C" else " " for z in str(x)).split())
    return t if len(t) <= hoechstens else t[:hoechstens - 1].rstrip() + "…"


def titel(archiv: list[dict] | None, ticker: str, jetzt: datetime, regeln: dict, *, name: str | None = None) -> dict:
    """Block eines Titels: {satz, stand, zeilen: [{tag, text, richtung, farbe, staerke, quelle}], leer} oder {satz, fehlt}."""
    jetzt = jetzt.astimezone().replace(tzinfo=None) if jetzt.tzinfo else jetzt
    bekannt = [n for n in archiv or [] if n["bekannt"] <= jetzt]
    if not bekannt:
        return {"satz": SATZ, "fehlt": NICHT_DA}
    stand = max(n["datum"] for n in bekannt)
    ab = jetzt.date() - timedelta(days=int(regeln["tage"]))
    bekannt = [n for n in bekannt if n["titel"] is not None and n["datum"] >= ab]
    if ticker.endswith(".DE"):
        begriffe = set(regeln["etfs"].get(ticker, []))
        treffer = [n for n in bekannt if n["anlage"] in begriffe]
    else:
        name = _firmenname(ticker) if name is None else name
        if name == ticker:
            return {"satz": SATZ, "fehlt": OHNE_NAME}
        treffer = [n for n in bekannt if passt_zur_firma(n, ticker, name, regeln["mehrdeutige_namen"])]
    treffer = sorted(treffer, key=lambda n: (n["datum"], n["staerke"]), reverse=True)[:int(regeln["hoechstens"])]
    zeilen = [{"tag": tag(n["datum"]), "text": _text(n["titel"], int(regeln["text_max"])), "richtung": n["richtung"], "farbe": RICHTUNG.get(n["richtung"], "neutral"),
               "staerke": STAERKE.get(n["staerke"], "–"), "quelle": _text(", ".join(str(q) for q in n["quellen"]), int(regeln["text_max"]))} for n in treffer]
    return {"satz": SATZ, "stand": f"Archiv bis {tag(stand, jahr=True)}.", "zeitraum": f"In {regeln['tage']} Tagen", "zeilen": zeilen, "leer": "" if zeilen else f"Keine Meldung in den letzten {regeln['tage']} Tagen."}
