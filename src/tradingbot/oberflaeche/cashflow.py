"""Anzeige von Free Cash Flow, Gross Profitability und ROIC (docs/OBERFLAECHE.md, Teil 3). Liest nur die vorab gerechnete Ablage.

Fehlt die Datei, die Firma oder ein Wert, steht dort ein kurzer Satz; die Seite bleibt voll nutzbar."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from tradingbot.oberflaeche.daten import geld, prozent, tag, zahl

DATEI = "anzeige/cashflow.json"            # unter daten/betrieb
SATZ = "Schätzung, zählt nicht für die Auswahl."
NICHT_DA = "Die Angaben sind noch nicht berechnet."
KEINE_FIRMA = "Für diese Firma liegen keine Angaben vor."
GRUENDE = {"Investitionen nicht gemeldet": "Die Firma meldet ihre Investitionen nicht in lesbarer Form. Deshalb gibt es keinen Free Cash Flow.",
           "Investitionen negativ gemeldet": "Die gemeldeten Investitionen sind negativ und damit unklar. Deshalb gibt es keinen Free Cash Flow.",
           "operativer Cashflow nicht gemeldet": "Der Cashflow aus dem Tagesgeschäft fehlt. Deshalb gibt es keinen Free Cash Flow."}

ERKLAERUNGEN = {
    "Free Cash Flow": "Geld aus dem Tagesgeschäft minus Investitionen, nach Zinsen und Steuern.\nHöher ist besser.\nSelbst entwickelte oder gekaufte Software zählt als Investition.",
    "FCF Yield": "Free Cash Flow geteilt durch den Börsenwert.\nHöher ist besser, die Aktie ist dann günstiger.",
    "FCF Margin": "Wie viel vom Umsatz als Free Cash Flow übrig bleibt.\nHöher ist besser.",
    "Gross Profitability": "Umsatz minus direkte Kosten, geteilt durch die Bilanzsumme.\nHöher ist besser.\nViele Firmen melden diese Kosten nicht, dann fehlt der Wert.",
    "ROIC": "Return on Invested Capital: Gewinn vor Zinsen nach 21 % Steuern, geteilt durch das eingesetzte Kapital.\nHöher ist besser.\nÜber 100 % sagt er wenig: Dann steckt kaum Kapital in der Firma, oft wegen großer Aktienrückkäufe.",
}


def laden(pfad: Path) -> dict | None:
    """Ablage oder None. Eine fehlende, kaputte oder fremde Datei darf die Seite nie stören."""
    from tradingbot.oberflaeche.cashflow_rechnen import VERSION

    try:
        x = json.loads(Path(pfad).read_text(encoding="utf-8"))
        return x if isinstance(x, dict) and x.get("version") == VERSION and isinstance(x.get("firmen"), dict) else None
    except (OSError, ValueError):
        return None


def milliarden(x) -> str:
    """Betrag in Mrd. $, unter 1 Mrd. in Mio. $."""
    if x is None or pd.isna(x):
        return "–"
    return f"{zahl(x / 1e9, 1)} Mrd. $" if abs(x) >= 1e9 else f"{zahl(x / 1e6)} Mio. $"


def _proz(x) -> str:
    return prozent(x) if x is not None and x < 0 else prozent(x, vorzeichen=False)


def _roic(x) -> str:
    """Bei fast keinem investierten Kapital ist die genaue Zahl sinnlos (MCK: 1.295 %)."""
    return "über 100 %" if x is not None and x > 1 else "unter −100 %" if x is not None and x < -1 else _proz(x)


def firma(ablage: dict | None, ticker: str) -> dict:
    """Block einer Firma: {satz, stand, zeilen: [[Name, Wert, Industry Median, Notiz]], hinweise} oder {satz, fehlt}."""
    if ablage is None:
        return {"satz": SATZ, "fehlt": NICHT_DA}
    f = ablage["firmen"].get(ticker)
    if f is None:
        return {"satz": SATZ, "fehlt": KEINE_FIRMA}
    from tradingbot.konfiguration import lade_konfiguration

    konfig = lade_konfiguration("cashflow_anzeige")
    med = ablage["mediane"].get(f["gruppe"], {})
    m = lambda s: _proz((med.get(s) or {}).get("median"))  # noqa: E731
    frueher = [milliarden(x) for x in f["fcf"][1:]]
    zeilen = [["Free Cash Flow", milliarden(f["fcf"][0]), "", f"Jahr davor {frueher[0]}, zwei Jahre davor {frueher[1]}" if any(x != "–" for x in frueher) else ""],
              *([n, _roic(f[s]) if s == "roic" else _proz(f[s]), m(s), ""] for n, s in (("FCF Margin", "fcf_margin"), ("FCF Yield", "fcf_yield"), ("ROIC", "roic"), ("Gross Profitability", "gross_profitability")))]
    hinweise = [GRUENDE.get(f["fcf_grund"], f"{f['fcf_grund']}.")] if f["fcf_grund"] else []
    a = f["aktienverguetung_anteil"]
    if a is not None and a >= konfig["anzeige"]["hinweis_aktienverguetung_ab"]:
        hinweise.append(f"Aktien für Mitarbeiter machen {prozent(a, 0, False)} des Free Cash Flow aus. Sie kosten kein Geld, verwässern aber die Aktionäre.")
    if ticker in konfig["hinweise"]:
        hinweise.insert(0, konfig["hinweise"][ticker])
    return {"satz": SATZ, "stand": f"Abschluss bis {tag(f['abschluss'], jahr=True)}. Kurs vom {tag(f['kursdatum'], jahr=True)}: {geld(f['kurs'], 'USD')}.",
            "zeilen": zeilen, "hinweise": hinweise}
