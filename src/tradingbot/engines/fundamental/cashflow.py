"""Free Cash Flow nach Zinsen, FCF Yield, FCF Margin, Gross Profitability und ROIC (docs/PROGNOSE.md, Abschnitt E3).

Eine Definition für Anzeige und Prognose Version 2 (Jakob 23.12.2026). Begriffslisten in config/cashflow.yaml. Eingabe ist die Tabelle
aus kennzahlen.abschluesse_am (Zeile 0 = letztes Geschäftsjahr), gebaut mit `definitionen()`. Fehlt etwas, ist der Wert None, nie 0."""
from __future__ import annotations

import pandas as pd

from tradingbot.engines.fundamental.kennzahlen import abschluesse_am, jahreswerte_firma
from tradingbot.engines.fundamental.scores import _w

SACHANLAGEN, PRODUKTIV, TEILE = "sachanlagen", "produktivvermoegen", "teile"


def definitionen(kennzahlen: dict, begriffe: dict) -> dict:
    """Kennzahl-Definitionen des Bots plus je Begriff eine eigene Dauer-Kennzahl (Name = Begriff)."""
    i = begriffe["investitionen"]
    namen = [i["sachanlagen"], i["produktivvermoegen"], *i["teile"], *i["oel_gas"], *i["software"], begriffe["aktienverguetung"]]
    return {**kennzahlen, **{n: {"art": "dauer", "einheit": "USD", "konzepte": [f"us-gaap:{n}"]} for n in namen}}


def abschluesse(erst: pd.DataFrame, stichtag, konfig_fundamental: dict, begriffe: dict, *, jahre: int = 3) -> tuple[pd.DataFrame, dict]:
    """Geschäftsjahre mit dem Wissensstand des Stichtags, immer mit der Datenkorrektur Bewertung (E3)."""
    k = konfig_fundamental["bewertung_korrektur"]
    werte = jahreswerte_firma(erst, definitionen(konfig_fundamental["kennzahlen"], begriffe), korrektur=k)
    return abschluesse_am(werte, stichtag, jahre=jahre, korrektur=True,
                          aktualitaet_monate=konfig_fundamental["kennzahlen_regeln"]["aktualitaet_monate"])


def _erster(t, namen, jahr):
    return next((x for n in namen if (x := _w(t, n, jahr)) is not None), None)


def investitionen(t: pd.DataFrame, jahr: int, begriffe: dict) -> dict:
    """Investitionen nach der Rangfolge in E3: Sachanlagen, sonst Produktivvermögen, sonst Summe der gemeldeten Teile. Getrennt
    gemeldete Software kommt zu Sachanlagen und Teilen dazu, nicht zu Produktivvermögen (sonst droht Doppelzählung).
    Ist ein verwendeter Betrag negativ gemeldet, gelten die Investitionen als fehlend. Rückgabe: wert, stufe, software, grund."""
    b = begriffe["investitionen"]
    software = _erster(t, b["software"], jahr)
    if (x := _w(t, b["sachanlagen"], jahr)) is not None:
        stufe, betraege = SACHANLAGEN, [x]
    elif (x := _w(t, b["produktivvermoegen"], jahr)) is not None:
        stufe, betraege, software = PRODUKTIV, [x], None
    else:
        stufe = TEILE
        betraege = [x for x in (*(_w(t, n, jahr) for n in b["teile"]), _erster(t, b["oel_gas"], jahr)) if x is not None]
        if not betraege:
            return {"wert": None, "stufe": None, "software": None, "grund": "Investitionen nicht gemeldet"}
    if software is not None:
        betraege.append(software)
    if min(betraege) < 0:
        return {"wert": None, "stufe": stufe, "software": software, "grund": "Investitionen negativ gemeldet"}
    return {"wert": sum(betraege), "stufe": stufe, "software": software, "grund": None}


def free_cash_flow_nach_zinsen(t: pd.DataFrame, jahr: int, begriffe: dict) -> dict:
    """FCF = operativer Cashflow − Investitionen, beide aus Geschäftsjahr t−jahr (docs/PROGNOSE.md, E3).

    Der operative Cashflow nach US-GAAP ist nach Zinsen und Steuern. Der Wert gehört deshalb den Eigentümern und passt zum Marktwert des
    Eigenkapitals. Er ist nicht die Lehrbuchformel vor Zinsen (wissen/01, Abschnitt 9; `free_cash_flow` in referenz.py).
    Rückgabe: wert, cfo, investitionen, stufe, software, grund."""
    cfo, i = _w(t, "operativer_cashflow", jahr), investitionen(t, jahr, begriffe)
    grund = "Geschäftsjahr fehlt" if jahr >= len(t) else "operativer Cashflow nicht gemeldet" if cfo is None else i["grund"]
    return {"wert": None if grund else cfo - i["wert"], "cfo": cfo, "investitionen": i["wert"], "stufe": i["stufe"], "software": i["software"], "grund": grund}


def fcf_yield(fcf: float | None, marktwert: float | None) -> float | None:
    """FCF Yield = FCF / Marktwert des Eigenkapitals am Stichtag (E3). Negativer FCF ist gültig."""
    return None if fcf is None or marktwert is None or not marktwert > 0 else fcf / marktwert


def fcf_margin(fcf: float | None, umsatz: float | None) -> float | None:
    """FCF Margin = FCF / Umsatz desselben Geschäftsjahrs (Standarddefinition, nicht in wissen/)."""
    return None if fcf is None or umsatz is None or not umsatz > 0 else fcf / umsatz


def gross_profitability(t: pd.DataFrame, jahr: int = 0) -> float | None:
    """Gross Profitability = Bruttoergebnis / Bilanzsumme desselben Geschäftsjahrs (Novy-Marx 2013; E3)."""
    brutto, bilanz = _w(t, "bruttoergebnis", jahr), _w(t, "bilanzsumme", jahr)
    return None if brutto is None or bilanz is None or not bilanz > 0 else brutto / bilanz


def roic(t: pd.DataFrame, steuersatz: float, jahr: int = 0) -> float | None:
    """ROIC = EBIT · (1 − s) / (Eigenkapital + lang- und kurzfristige Finanzschulden − Zahlungsmittel) (E3).

    EBIT, Schulden und Zahlungsmittel wie bei EBIT/EV (engines/fundamental/multiples.py): ohne langfristige Finanzschulden fehlt der
    Wert, fehlende kurzfristige Schulden und Zahlungsmittel zählen 0. Investiertes Kapital nicht größer als 0: Wert fehlt."""
    ebit, ek, lang = (_w(t, n, jahr) for n in ("operatives_ergebnis", "eigenkapital", "langfristige_finanzschulden"))
    if ebit is None or ek is None or lang is None:
        return None
    kapital = ek + lang + (_w(t, "kurzfristige_finanzschulden", jahr) or 0.0) - (_w(t, "zahlungsmittel", jahr) or 0.0)
    return ebit * (1 - steuersatz) / kapital if kapital > 0 else None


def kennzahlen_firma(t: pd.DataFrame, marktwert: float | None, begriffe: dict) -> dict:
    """Alle Werte einer Firma am Stichtag für Anzeige und Branchenvergleich."""
    fcf = [free_cash_flow_nach_zinsen(t, j, begriffe) for j in range(3)]
    f0 = fcf[0]["wert"]
    verguetung = _w(t, begriffe["aktienverguetung"], 0)
    return {"fcf": [x["wert"] for x in fcf], "fcf_grund": fcf[0]["grund"], "stufe": fcf[0]["stufe"], "cfo": fcf[0]["cfo"],
            "investitionen": fcf[0]["investitionen"], "software": fcf[0]["software"], "umsatz": _w(t, "umsatz", 0),
            "fcf_yield": fcf_yield(f0, marktwert), "fcf_margin": fcf_margin(f0, _w(t, "umsatz", 0)),
            "gross_profitability": gross_profitability(t), "roic": roic(t, begriffe["roic_steuersatz"]),
            "aktienverguetung_anteil": verguetung / f0 if verguetung is not None and f0 is not None and f0 > 0 else None}
