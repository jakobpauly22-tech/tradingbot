"""Anzeige der Fundamental-Vorschläge in der neuen Oberfläche (Jakob 23.12.2026): englische Kennzahlnamen und Erklärungen.

Nur Anzeige, keine Rechnung. Werte, Ampelfarben und Urteile kommen aus `betrieb.buecher.kennzahlen_fundamental`.
Quellen der Zielwerte:
- Ausschluss und Branchen: config/fundamental.yaml `filter`, angewendet in engines/fundamental/filter.py (`anwenden`)
- Zonen von Altman: engines/fundamental/scores.py (`ALTMAN_1968`, `ALTMAN_Z2`)
- „gut ab 7“: Ampel in betrieb/buecher.py (`kennzahlen_fundamental`: grün ab 7, gelb 4 bis 6, rot bis 3)
- Beneish im Risk-Manager nur Hinweis: risiko/manager.py, Fundamental-Veto
"""
from __future__ import annotations

from tradingbot.engines.fundamental.scores import ALTMAN_1968, ALTMAN_Z2
from tradingbot.konfiguration import lade_konfiguration

PIOTROSKI_GUT_AB = 7        # steht in betrieb/buecher.py fest im Code; der Test vergleicht die Grenze mit der Ampel dort

# Bezeichnung aus kennzahlen_fundamental -> (englischer Name, kleine Notiz). Unbekannte Bezeichnungen bleiben stehen.
KENNZAHLEN = {
    "Rang (gefiltertes S&P 500)": ("Rank", ""),
    "Gesamtscore": ("Overall Score", ""),
    "Qualität": ("Quality", ""),
    "Bewertung": ("Valuation", ""),
    "Bewertung (zählt in B nicht)": ("Valuation", "zählt in B nicht"),
    "Accruals (niedriger besser)": ("Accruals Ratio", ""),
    "KGV (niedriger besser)": ("P/E Ratio", ""),
    "EBIT/EV (höher besser)": ("EBIT / Enterprise Value", ""),
    "Marktkapitalisierung": ("Market Cap", ""),
}

_KENNZAHL_TEXTE = {
    "Rank": "Platz unter den Firmen, die alle Filter bestehen. Ohne Banken, Versicherer und Immobilienfirmen.\nNiedriger ist besser. 1 ist der beste Platz.",
    "Overall Score": "Gesamtnote aus Quality und Valuation. In Buch B zählt nur Quality.\nHöher ist besser.",
    "Quality": "Note aus Piotroski F-Score und Accruals Ratio.\nHöher ist besser.",
    "Valuation": "Note dafür, wie günstig die Aktie ist. Sie nutzt P/E Ratio und EBIT / Enterprise Value.\nHöher ist besser, also günstiger.",
    "Accruals Ratio": "Teil des Gewinns, hinter dem noch kein Geld steht, gemessen an der Bilanzsumme.\nNiedriger ist besser.",
    "P/E Ratio": "Aktienkurs geteilt durch den Gewinn je Aktie.\nNiedriger ist besser, die Aktie ist dann günstiger.",
    "EBIT / Enterprise Value": "Gewinn vor Zinsen und Steuern, geteilt durch den Wert der ganzen Firma samt Schulden.\nHöher ist besser.",
    "Market Cap": "Börsenwert aller Aktien.\nEr zeigt nur die Größe. Hoch ist hier weder besser noch schlechter.",
    "Industry Median": "Der mittlere Wert der Firmen aus derselben Branche.",
}


def _de(x: float) -> str:
    return f"{x:.2f}".replace(".", ",").replace("-", "−")


def erklaerungen() -> dict[str, str]:
    """Texte der Erklärfenster; die Zahlen kommen aus Konfiguration und Rechenkern."""
    f = lade_konfiguration("fundamental")["filter"]
    raus = int(f["piotroski_min"]) - 1
    grenze = _de(float(f["beneish_max"]))
    versorger = "Versorger werden nicht geprüft."
    return {
        **_KENNZAHL_TEXTE,
        "Piotroski F-Score": "Neun Prüfpunkte zu Gewinn, Verschuldung und Effizienz.\n"
                             f"{PIOTROSKI_GUT_AB} bis 9 ist gut. {raus + 1} bis {PIOTROSKI_GUT_AB - 1} ist mittel.\n"
                             f"Bis {raus} schließt der Bot die Firma aus.\nFehlen ein oder zwei Punkte, rechnet er auf neun hoch.",
        "Altman": f"Schätzt das Risiko einer Pleite.\n{versorger}",
        "Altman Z": "Schätzt das Risiko einer Pleite. Variante Z für das verarbeitende Gewerbe.\n"
                    f"Über {_de(ALTMAN_1968['sicher'])} ist sicher. Unter {_de(ALTMAN_1968['gefahr'])} ist Gefahr.\n"
                    f"Bei Gefahr schließt der Bot die Firma aus.\n{versorger}",
        "Altman Z''": "Schätzt das Risiko einer Pleite. Variante Z'' für übrige Firmen.\n"
                      f"Über {_de(ALTMAN_Z2['sicher'])} ist sicher. Unter {_de(ALTMAN_Z2['gefahr'])} ist Gefahr.\n"
                      "Gefahr allein ist nur eine Warnung. Ausgeschlossen wird erst mit einem zweiten Warnsignal: "
                      f"Piotroski höchstens {raus} oder das Tagesgeschäft verliert Geld.\n{versorger}",
        "Beneish M-Score": "Sucht Hinweise auf geschönte Bilanzen.\n"
                           f"Bis {grenze} unauffällig, darüber auffällig.\n"
                           "Auffällige Firmen schließen die Fundamental-Bücher aus. Der Risk-Manager verbietet deswegen keine Order, "
                           "er warnt nur.",
        "nicht berechenbar": "Für diesen Wert fehlen Daten. Der Bot überspringt den Filter dann. "
                             "Deswegen schließt er die Firma nicht aus.",
    }


def kennzahlzeile(name: str, wert: str, median: str, urteil: str) -> list[str]:
    neu, notiz = KENNZAHLEN.get(name, (name, ""))
    return [neu, wert, median, urteil, notiz]


def filterzeile(name: str, text: str, farbe: str | None, sic=None) -> list[str]:
    """[Name, Wert, Farbe, Schlüssel der Erklärung, Zielbereich]. Unbekannte Filter bleiben unverändert stehen."""
    f = lade_konfiguration("fundamental")["filter"]
    farbe = farbe or "grau"
    fehlt = text == "–" or "nicht berechenbar" in text
    if name == "Piotroski":
        return ["Piotroski F-Score", "nicht berechenbar" if fehlt else text, farbe, "Piotroski F-Score", f"gut ab {PIOTROSKI_GUT_AB}"]
    if name == "Altman":
        von, bis = (int(x) for x in f["altman"]["ohne_altman_sic"])
        if sic is not None and von <= int(sic) <= bis:       # filter.anwenden: Versorger werden nicht geprüft
            return ["Altman Z-Score", "Versorger, wird nicht geprüft", "grau", "Altman", ""]
        variante = "Z''" if text.startswith("Z''") else "Z" if text.startswith("Z ") else ""
        grenzen = {"Z": ALTMAN_1968, "Z''": ALTMAN_Z2}.get(variante)
        return ["Altman Z-Score", "nicht berechenbar" if fehlt else text, farbe, f"Altman {variante}".strip(),
                f"sicher über {_de(grenzen['sicher'])}" if grenzen else ""]
    if name == "Beneish":
        grenze = _de(float(f["beneish_max"]))
        return ["Beneish M-Score", "nicht berechenbar" if fehlt else text.split(" (")[0].replace("-", "−"), farbe, "Beneish M-Score",
                f"unauffällig bis {grenze}"]
    return [name, text, farbe, name, ""]
