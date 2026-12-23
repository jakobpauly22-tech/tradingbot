"""Vorläufiger Anspruch aus einer Abspaltung ab dem Ex-Tag (G1, Plan 21.12.2026, freigegeben von Jakob am 21.12.2026).

Zwischen Ex-Tag und Flex-Buchung fällt der Schlusskurs der Mutter um den Wert der Tochter, die Tochter steht aber noch
nicht im Bestand. Ohne Ausgleich zeigt der Buchwert einen Scheinverlust (Monatsrendite, Abstand vom Hoch, TWR). Deshalb:

1. **Ex-Tag** wie bei der Einstandsaufteilung (S7): Yahoo-Ereignis der Mutter bis 3 Handelstage um den erwarteten Tag,
   sonst der Ex-Tag aus der Vorwarnung (erster NYSE-Handelstag nach dem Verteilungstag, `abspaltung_vorwarnung.ex_tag`).
2. **Voraussetzung:** Vorwarnung (S5) mit Verteilungstag, Verhältnis (8-K: „one share of … for every N shares“) und
   Tochtersymbol (Form 10: „under the symbol …“), beides eindeutig über alle Einreichungen zur Mutter (Erkennung in
   `abspaltung_text.py`; ein endgültiges Verhältnis ersetzt das erwartete), und ein Schlusskurs der Tochter in USD ab dem
   Ex-Tag. Verhältnis und Kurs müssen dieselbe Einheit haben (ADS oder Stammaktien; docs/ABSPALTUNGEN.md, Abschnitt 12,
   Jakob 22.12.2026). Fehlt etwas oder passt es nicht eindeutig: kein Anspruch, nur Meldung.
3. **Bewertung** je Buch: Bestand der Mutter vor dem Ex-Tag × Verhältnis × letzter Schlusskurs der Tochter (Yahoo, USD), in
   Euro zum Kurs des Laufs. Bruchteile zählen voll (werden später bar ausgeglichen).
4. **Ablage** in der Journal-Tabelle `abspaltung_ansprueche` (je Buch, Tag und Mutter). Der Anspruch zählt nur im Buchwert
   (Monatsrendite, Abstand vom Hoch im Risk-Manager, TWR); er ist weder Bestand noch Kasse und begründet keine Orders.
   Meldung und Kurzfassung kennzeichnen ihn als „vorläufig“.
5. **Ablösung:** Ist im Buch eine Abspaltung der Mutter laut Flex gebucht (Stichtag ±10 Tage um den Verteilungstag), endet
   der Anspruch; der Buchwert zählt dann die gebuchte Tochter bzw. den Barausgleich. Weicht das Verhältnis laut Flex ab,
   Meldung; die Buchung gilt. Ohne Beleg bleibt der Anspruch mit Meldung bestehen (Regel 5 stoppt das Buch wie bisher),
   bis Jakob die Abspaltung als abgesagt einträgt (`config/betrieb.yaml` `abspaltung_abgesagt`: mutter, datum, grund) oder
   die Vorwarnung nach 180 Tagen aus der Ablage fällt. Eine Quittung (`abspaltung_vorwarnung_quittiert`) heißt nur „gesehen,
   in Ordnung“ und beendet den Anspruch nicht (Jakob 21.12.2026).
Nichts wird rückwirkend gebucht.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

import pandas as pd

from tradingbot import meldung as mld
from tradingbot.betrieb.abspaltung_vorwarnung import AUFBEWAHREN_TAGE, FLEX_FENSTER_TAGE, abgesagt, ex_tag

ZAHLWORT = {"one": 1.0, "a": 1.0, "an": 1.0, "two": 2.0, "three": 3.0, "four": 4.0, "five": 5.0, "six": 6.0, "seven": 7.0,
            "eight": 8.0, "nine": 9.0, "ten": 10.0, "eleven": 11.0, "twelve": 12.0, "fifteen": 15.0, "twenty": 20.0,
            "one-half": 0.5, "one-third": 1 / 3, "one-quarter": 0.25, "one-fourth": 0.25}
_ZAHL = r"(\d+(?:\.\d+)?|" + "|".join(sorted((re.escape(w) for w in ZAHLWORT), key=len, reverse=True)) + r")"
VERHAELTNIS = re.compile(_ZAHL + r"\s+(?:\(\s*\d+(?:\.\d+)?\s*\)\s+)?(?:whole\s+)?shares?\s+of\s+(?:(?!\bshares?\b)[^.;]){0,150}?\s+for\s+"
                         r"(?:every|each)\s+(?:" + _ZAHL + r"\s+(?:\(\s*\d+(?:\.\d+)?\s*\)\s+)?)?(?:issued\s+and\s+)?"
                         r"(?:outstanding\s+)?(?:shares?|common)\b", re.I)
MEHRERE = re.compile(_ZAHL + r"\s+(?:whole\s+)?shares?\s+of\s+[^.;]{0,150}?\band\s+" + _ZAHL + r"\s+(?:whole\s+)?shares?\s+of\b", re.I)
SYMBOL = re.compile(r"under\s+the\s+(?:ticker\s+|trading\s+)?symbol\s+[\"“‘'”]?\s*([A-Z]{1,5}(?:\.[A-Z])?)\b")
TABELLE = "abspaltung_ansprueche"


def _zahl(x: str | None) -> float:
    if x is None:
        return 1.0
    x = x.lower()
    return ZAHLWORT[x] if x in ZAHLWORT else float(x)


def verhaeltnis_aus_text(text: str) -> float | None:
    """Tochteraktien je Mutteraktie aus dem Ankündigungstext; None, wenn keins oder mehrere verschiedene vorkommen
    (z. B. zwei Töchter wie bei UTC: dann nur Meldung)."""
    text = " ".join(str(text or "").split())
    if MEHRERE.search(text):
        return None
    werte = {round(_zahl(m.group(1)) / _zahl(m.group(2)), 9) for m in VERHAELTNIS.finditer(text)}
    werte.discard(0.0)
    return werte.pop() if len(werte) == 1 else None


def symbol_aus_text(text: str, mutter: str) -> str | None:
    """Börsenkürzel der Tochter („under the symbol “VSNT”“); das der Mutter zählt nicht; None bei keinem oder mehreren."""
    werte = {m.group(1) for m in SYMBOL.finditer(str(text or ""))} - {mutter, mutter.replace("-", ".")}
    return werte.pop() if len(werte) == 1 else None


def anlegen(journal) -> None:
    journal.db.execute(f"CREATE TABLE IF NOT EXISTS {TABELLE} (buch TEXT, tag TEXT, mutter TEXT, tochter TEXT, verhaeltnis REAL, "
                       "stueck REAL, kurs REAL, waehrung TEXT, wert_eur REAL, quelle TEXT, PRIMARY KEY (buch, tag, mutter))")


def gespeichert(journal, buch: str | None = None) -> pd.DataFrame:
    anlegen(journal)
    sql, p = f"SELECT * FROM {TABELLE}", ()
    if buch is not None:
        sql, p = sql + " WHERE buch=?", (buch,)
    return pd.DataFrame([dict(z) for z in journal.db.execute(sql + " ORDER BY tag, buch, mutter", p)])


def _ankuendigungen(stand: dict | None, heute: date, abgesagt_liste: list[dict] | None) -> dict[str, dict]:
    """Je Mutter die jüngste nicht abgesagte Vorwarnung mit Verteilungstag (bis 180 Tage zurück) und die Angaben aller
    Einreichungen zur selben Abspaltung (Verteilungstag ±10 Tage oder ohne Termin)."""
    from tradingbot.betrieb.abspaltung_text import zusammenfassen

    grenze = heute - timedelta(days=AUFBEWAHREN_TAGE)
    je: dict[str, list[dict]] = {}
    for e in (stand or {}).get("eintraege", []):
        je.setdefault(e["symbol"], []).append(e)
    aus = {}
    for symbol, liste in je.items():
        mit = [e for e in liste if e.get("termin") and date.fromisoformat(e["termin"]) >= grenze]
        if not mit:
            continue
        haupt = max(mit, key=lambda x: (x["filed"], x["termin"]))
        if abgesagt(haupt, abgesagt_liste):
            continue
        termin = date.fromisoformat(haupt["termin"])
        dazu = [e for e in liste if not e.get("termin") or abs((date.fromisoformat(e["termin"]) - termin).days) <= FLEX_FENSTER_TAGE]
        aus[symbol] = {"haupt": haupt, "termin": termin, **zusammenfassen(dazu)}
    return aus


def _flex_gebucht(journal, buch: str, mutter: str, termin: date):
    """Gebuchte Abspaltung der Mutter im Buch (Flex-Stichtag ±10 Tage um den Verteilungstag) oder None."""
    from tradingbot.betrieb import kapitalmassnahmen as km

    for k in journal.massnahmen("buch=? AND art='abspaltung' AND status='gebucht'", (buch,)):
        m = km.mutter_aus_beschreibung(k["beschreibung"])
        if not k["tag"] or not m or abs((pd.Timestamp(k["tag"]).date() - termin).days) > FLEX_FENSTER_TAGE:
            continue
        posten = list(journal.massnahme_posten(k["beleg_id"])) + list(journal.massnahme_posten(k["beleg_id"], buch))
        if any(p["symbol"] == m[0] and p["ticker"] == mutter for p in posten) or m[0] == mutter:
            return k
    return None


def ansprueche(journal, buecher: list[str], stand: dict | None, tag, bewertungstag, kurse_laden, eurusd: float,
               abgesagt_liste: list[dict] | None = None) -> tuple[dict[str, float], list[str]]:
    """Vorläufige Ansprüche des Laufs: ({Buch: Wert in EUR}, Meldungen). Schreibt die Ablage für `tag` neu.
    `kurse_laden(ticker, bis, art)` wie im Tageslauf (close, split; USD für "aktie_usd"); `bewertungstag` = NYSE-Schlusstag."""
    from tradingbot.betrieb import abspaltung_text as at, kapitalmassnahmen as km
    from tradingbot.daten.kapitalmassnahmen_historie import ereignistag_nahe

    anlegen(journal)
    tag_s = str(pd.Timestamp(tag).date())
    bewertungstag = pd.Timestamp(bewertungstag).date()
    journal.db.execute(f"DELETE FROM {TABELLE} WHERE tag=?", (tag_s,))
    werte: dict[str, float] = {}
    meldungen: list[str] = []
    for mutter, a in sorted(_ankuendigungen(stand, pd.Timestamp(tag).date(), abgesagt_liste).items()):
        ex_vorwarnung = ex_tag(a["termin"])
        if ex_vorwarnung > bewertungstag + timedelta(days=5):        # Ex-Tag noch nicht erreicht (Yahoo-Ereignis höchstens 3 Tage früher)
            continue
        ex, ex_quelle = ex_vorwarnung, f"Ex-Tag laut Vorwarnung {a['haupt']['schluessel']}"
        k_m = None
        try:
            k_m = kurse_laden(mutter, bewertungstag, "aktie_usd")
            nahe = ereignistag_nahe(k_m, k_m["split"], ex_vorwarnung) if "split" in k_m else None
            if nahe is not None:
                ex, ex_quelle = nahe.date(), "Ex-Tag laut Yahoo-Ereignis"
        except Exception:  # noqa: BLE001 – ohne Kursreihe der Mutter gilt der Ex-Tag der Vorwarnung
            pass
        if ex > bewertungstag:
            continue
        halter = {b: journal.bestand_vor(b, ex.isoformat()).get(mutter, 0.0) for b in buecher}
        halter = {b: s for b, s in halter.items() if s > 1e-9}
        if not halter:
            continue
        offen = []
        for b, s in halter.items():
            k = _flex_gebucht(journal, b, mutter, a["termin"])
            if k is None:
                offen.append((b, s))
                continue
            r_flex = km.abspaltung_verhaeltnis(k["beschreibung"])
            if r_flex is not None and a["verhaeltnis"] and abs(r_flex - a["verhaeltnis"]["wert"]) > 1e-6 * max(1.0, r_flex):
                meldungen.append(mld.hinweis(f"{b}: Abspaltung {mutter} laut Flex {k['beleg_id']} im Verhältnis {r_flex:.6g}, Vorwarnung "
                                             f"{a['verhaeltnis']['wert']:.6g} – die Flex-Buchung gilt, vorläufiger Anspruch beendet"))
        if not offen:
            continue
        kopf = f"Abspaltung {mutter} (Ex-Tag {ex:%d.%m.%Y}, {ex_quelle})"
        v = a["verhaeltnis"]
        if not v or len(a["symbole"]) != 1 or not at.einheit_passt(v, a["kurs_einheit"]):
            grund = []
            if not v:
                grund.append("Verhältnis " + ("nicht lesbar" if not a["genannt"] else f"uneinheitlich {a['genannt']}"))
            elif not at.einheit_passt(v, a["kurs_einheit"]):
                grund.append(at.einheit_text(v, a["kurs_einheit"]))
            if len(a["symbole"]) != 1:
                grund.append("Tochtersymbol " + ("nicht lesbar" if not a["symbole"] else f"uneinheitlich {sorted(a['symbole'])}"))
            meldungen.append(mld.hinweis(f"{kopf}: kein vorläufiger Anspruch ({', '.join(grund)}); Buchwert {', '.join(b for b, _ in offen)} "
                                         "zeigt bis zur Flex-Buchung einen Scheinverlust"))
            continue
        r, tochter = v["wert"], next(iter(a["symbole"]))
        waehrung = "USD"
        try:
            k_t = kurse_laden(tochter.replace(".", "-"), bewertungstag, "aktie_usd")      # Yahoo: BRK-B statt BRK.B
            waehrung = k_t.attrs.get("waehrung") or "USD"
            k_t = k_t[(k_t.index >= pd.Timestamp(ex)) & (k_t.index <= pd.Timestamp(bewertungstag))]["close"].dropna()
        except Exception:  # noqa: BLE001
            k_t = pd.Series(dtype=float)
        if waehrung != "USD":
            meldungen.append(mld.hinweis(f"{kopf}: kein vorläufiger Anspruch (Kurs von {tochter} in {waehrung} statt USD); Buchwert "
                                         f"{', '.join(b for b, _ in offen)} zeigt bis zur Flex-Buchung einen Scheinverlust"))
            continue
        if k_t.empty:
            meldungen.append(mld.hinweis(f"{kopf}: kein vorläufiger Anspruch (kein Schlusskurs von {tochter} ab dem Ex-Tag); Buchwert "
                                         f"{', '.join(b for b, _ in offen)} zeigt bis zur Flex-Buchung einen Scheinverlust"))
            continue
        kurs, kurstag = float(k_t.iloc[-1]), k_t.index[-1].date()
        for b, s in offen:
            stueck = s * r
            wert = stueck * kurs / eurusd
            werte[b] = werte.get(b, 0.0) + wert
            quelle = f"{ex_quelle}; Verhältnis {v['art']}, {v['einheit']} ({v['quelle']}); {tochter} {kurs:.2f} USD am {kurstag}"
            journal.db.execute(f"INSERT OR REPLACE INTO {TABELLE} VALUES (?,?,?,?,?,?,?,?,?,?)",
                               (b, tag_s, mutter, tochter, r, stueck, kurs, "USD", wert, quelle))
            nach_frist = " – noch kein Flex-Beleg" if (pd.Timestamp(tag).date() - ex).days > 7 else ""
            meldungen.append(mld.hinweis(f"{b}: vorläufiger Anspruch {kopf}: {s:g} × {r:.6g} = {stueck:.4f} {tochter} × {kurs:.2f} USD = "
                                         f"{wert:,.2f} € im Buchwert (vorläufig, bis zur Flex-Buchung){nach_frist}"))
    journal.db.commit()
    return werte, meldungen
