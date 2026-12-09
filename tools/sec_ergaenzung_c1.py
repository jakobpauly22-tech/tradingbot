r"""SEC-Lücke A2, Abnahme C1 Reproduktion (Umsetzungsplan Schritt 4, Jakob 01.12.2026; docs/BETRIEB.md, Abschnitt
„SEC-Lücke bei gemeinsamen Einreichungen“, Abnahme konkret).

Aufruf:  .venv\Scripts\python tools\sec_ergaenzung_c1.py
Ergebnis: docs/berichte/<Datum>_sec_luecke_c1.md

Umfang (vor dem Lauf festgelegt im Plan):
- die 13 Versorger der Gruppe „bekannt“ (`config/betrieb.yaml`, `sec_meldungen.bekannt` ohne REITs und Exxon) mit dem 10-K
  zum Geschäftsjahr 2025 (Februar 2026) und dem 10-Q zum 1. Quartal 2026 = 26 Einreichungen; Mitgliedschaft im
  Betriebsuniversum wird geprüft und ausgewiesen;
- Kontrolle ohne gemeinsame Einreichung, getrennt ausgewiesen: Abbott (10-K GJ 2025, 10-Q Q1 2026) und Apple
  (52/53-Wochen-Jahr: letztes 10-K vor 2026, 10-Q mit Quartalsende im März 2026).
Je accn alle Begriffe aus `config/fundamental.yaml` (`genutzte_begriffe`) in beide Richtungen: jede companyfacts-Zeile der
accn im Leser `daten/xbrl_instanz.py` gefunden und umgekehrt, mit gleichem Wert, gleicher Einheit, gleichem Start und Ende.
Kriterium: mindestens 20 Einreichungen der betroffenen CIKs, 100 %, jede Abweichung einzeln.

Nur lesend: companyfacts und submissions aus dem SEC-Cache des Betriebs (ohne Netz); Instanzen über `index.json` und
`*_htm.xml` (Netz nur für Archiv-Abrufe www.sec.gov/Archives, alles andere verweigert), Ablage nur in der eigenen Schicht
`daten/betrieb/probe/sec_c1` (`daten/schicht.py`), nie im Betriebs- oder Entwicklungs-Cache.
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

SCHICHT = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "sec_c1"
REITS_UND_EXXON = {910606, 920522, 879101, 912595, 34903, 34088}
KONTROLLE = {1800: "Abbott Laboratories", 320193: "Apple"}
ARCHIV = "https://www.sec.gov/Archives/"
HANDRECHNUNG = {936340: "10-Q", 92122: "10-K"}             # DTE 10-Q Q1 2026, Southern 10-K 2026
HAND_BEGRIFFE = ("us-gaap:NetIncomeLoss", "us-gaap:Assets", "dei:EntityCommonStockSharesOutstanding")
SCHLUESSEL = ["taxonomie", "konzept", "einheit", "start", "ende"]


class NurArchiv:
    """Sitzung, die nur Abrufe aus dem SEC-Archiv durchlässt (index.json und Instanzen)."""

    def __init__(self):
        import requests

        self._sitzung = requests.Session()

    def get(self, url, *a, **k):
        if not str(url).startswith(ARCHIV):
            raise RuntimeError(f"Netz gesperrt (nur SEC-Archiv): {url}")
        return self._sitzung.get(url, *a, **k)


def einreichungen(subs: dict) -> pd.DataFrame:
    """Einreichungen aus `recent` der submissions (die gesuchten liegen alle darin)."""
    r = subs.get("filings", {}).get("recent", {})
    t = pd.DataFrame({s: r.get(s, []) for s in ("accessionNumber", "filingDate", "form", "reportDate", "primaryDocument", "isXBRL")})
    for s in ("filingDate", "reportDate"):
        t[s] = pd.to_datetime(t[s], errors="coerce")
    return t


def waehle(t: pd.DataFrame, cik: int) -> dict[str, pd.Series | None]:
    """10-K und 10-Q nach der Regel oben (Originalformulare, keine /A)."""
    k, q = t[t["form"] == "10-K"], t[t["form"] == "10-Q"]
    if cik == 320193:                                      # Apple: Geschäftsjahr endet Ende September
        k = k[k["reportDate"].dt.year == 2025]
        q = q[(q["reportDate"] >= "2026-03-01") & (q["reportDate"] <= "2026-04-30")]
    else:
        k = k[k["reportDate"] == pd.Timestamp("2025-12-31")]
        q = q[q["reportDate"] == pd.Timestamp("2026-03-31")]
    return {"10-K": k.sort_values("filingDate").iloc[0] if len(k) else None,
            "10-Q": q.sort_values("filingDate").iloc[0] if len(q) else None}


def vergleiche(cf: pd.DataFrame, inst: pd.DataFrame) -> dict:
    """Zeilen der companyfacts (`cf`) und des Lesers (`inst`) einer accn in beide Richtungen (Schlüssel: Taxonomie,
    Konzept, Einheit, Start, Ende). Ergebnis: Zahl je Richtung, gleich, Abweichungen als Textzeilen."""
    def je_schluessel(t):
        t = t.copy()
        t["start"] = t["start"].dt.strftime("%Y-%m-%d").fillna("")
        t["ende"] = t["ende"].dt.strftime("%Y-%m-%d")
        ergebnis: dict[tuple, list] = {}
        for _, z in t.iterrows():
            ergebnis.setdefault(tuple(z[s] for s in SCHLUESSEL), set()).add(float(z["wert"]))
        return {s: sorted(w) for s, w in ergebnis.items()}

    a, b = je_schluessel(cf), je_schluessel(inst)
    abweichungen, gleich = [], 0
    for s in sorted(set(a) | set(b)):
        text = f"{s[0]}:{s[1]} [{s[2]}] {s[3] or '–'}…{s[4]}"
        if s not in b:
            abweichungen.append(f"nur companyfacts: {text} = {a[s]}")
        elif s not in a:
            abweichungen.append(f"nur Leser: {text} = {b[s]}")
        elif a[s] != b[s]:
            abweichungen.append(f"Wert: {text} companyfacts {a[s]} ≠ Leser {b[s]}")
        else:
            gleich += 1
    return {"cf": len(a), "leser": len(b), "gleich": gleich, "abweichungen": abweichungen}


def _zahl(w: float) -> str:
    return f"{w:,.0f}".replace(",", ".") if abs(w) >= 1000 else f"{w:g}"


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(PROJEKT_WURZEL / ".env")
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import secergaenzung as se
    from tradingbot.betrieb.seccache import betriebs_secwurzel
    from tradingbot.daten.cache import ParquetCache
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import SecClient, cik10, fakten_tabelle
    from tradingbot.daten.universum import mitglieder_am
    from tradingbot.daten.xbrl_instanz import fakten_aus_instanz, genutzte_begriffe
    from tradingbot.konfiguration import lade_konfiguration

    begriffe = genutzte_begriffe(lade_konfiguration("fundamental"))
    bekannt = {int(c): n for c, n in lade_konfiguration("betrieb")["sec_meldungen"]["bekannt"].items()}
    versorger = {c: n for c, n in bekannt.items() if c not in REITS_UND_EXXON}
    heute = pd.Timestamp.today().normalize()
    zeilen, hand, fehlt = [], [], []
    with betriebsmodus("Probe: SEC-Lücke A2, Abnahme C1 (nur lesend, Schicht daten/betrieb/probe/sec_c1)"), probe_schicht(SCHICHT):
        wurzel = betriebs_secwurzel()
        client = SecClient(cache_wurzel=wurzel, sitzung=NurArchiv())
        universum, _ = ParquetCache(wurzel.parent).lesen("universum", "sp500")
        aktiv = mitglieder_am(universum, heute) if universum is not None else pd.DataFrame(columns=["cik"])
        im_universum = set(aktiv["cik"].dropna().astype(int))
        for gruppe, firmen in (("Versorger", versorger), ("Kontrolle", KONTROLLE)):
            for cik, name in firmen.items():
                subs, _ = client._cache_lesen(wurzel / "submissions" / f"CIK{cik10(cik)}.json.gz")
                roh, _ = client.companyfacts_aus_cache(cik)
                if subs is None or roh is None:
                    fehlt.append(f"{name} ({cik}): {'submissions' if subs is None else 'companyfacts'} nicht im Cache")
                    continue
                cf_alle = fakten_tabelle(roh)
                cf_alle = cf_alle[(cf_alle["taxonomie"] + ":" + cf_alle["konzept"]).isin(begriffe)]
                for form, e in waehle(einreichungen(subs), cik).items():
                    if e is None:
                        fehlt.append(f"{name} ({cik}): kein {form} nach der Regel")
                        continue
                    accn = e["accessionNumber"]
                    if accn not in se.accn_der_companyfacts(roh):
                        fehlt.append(f"{name} ({cik}) {form} {accn}: nicht in den companyfacts (gehört nicht in C1)")
                        continue
                    k = se.Kandidat(cik=cik, accn=accn, form=form, filed=e["filingDate"].strftime("%Y-%m-%d"),
                                    berichtsdatum=e["reportDate"].strftime("%Y-%m-%d"), primaerdokument=e["primaryDocument"])
                    instanz = se.instanz_holen(client, k)
                    daten, _ = se.instanz_lesen(accn)
                    erg = fakten_aus_instanz(daten, cik, begriffe, filed=e["filingDate"], form=form, accn=accn)
                    cf = cf_alle[cf_alle["accn"] == accn]
                    v = vergleiche(cf, erg.fakten)
                    html = f"{ARCHIV}edgar/data/{cik}/{accn.replace('-', '')}/{e['primaryDocument']}"
                    zeilen.append({"gruppe": gruppe, "name": name, "cik": cik, "form": form, "accn": accn,
                                   "filed": k.filed, "periode": k.berichtsdatum, "mitglied": cik in im_universum,
                                   "vorpruefung": erg.vorpruefung.get("bestanden"), "meldungen": erg.meldungen,
                                   "html": html, "neu": instanz.neu, **v})
                    if HANDRECHNUNG.get(cik) == form:
                        for b in HAND_BEGRIFFE:
                            t, c = b.split(":")
                            for _, z in erg.fakten[(erg.fakten["taxonomie"] == t) & (erg.fakten["konzept"] == c)].iterrows():
                                hand.append((name, form, html, b, z["start"], z["ende"], z["wert"], z["einheit"]))
    t = pd.DataFrame(zeilen)
    datei = PROJEKT_WURZEL / "docs" / "berichte" / f"{heute.date()}_sec_luecke_c1.md"
    datei.write_text(bericht(t, hand, fehlt), encoding="utf-8")
    print(f"Bericht: {datei}")
    return 0


def bericht(t: pd.DataFrame, hand: list, fehlt: list) -> str:
    v = t[t["gruppe"] == "Versorger"] if len(t) else t
    voll = lambda d: (d["abweichungen"].str.len() == 0) & d["vorpruefung"].astype(bool)
    n_ok, n = int(voll(v).sum()) if len(v) else 0, len(v)
    bestanden = n >= 20 and n_ok == n
    zl = [f"# SEC-Lücke A2: Abnahme C1 Reproduktion",
          "",
          f"Erstellt {datetime.now():%d.%m.%Y %H:%M} mit `tools/sec_ergaenzung_c1.py` (Umsetzungsplan Schritt 4, docs/BETRIEB.md). "
          "Nur lesend: companyfacts und submissions aus dem SEC-Cache des Betriebs, Instanzen nur in der Schicht "
          "`daten/betrieb/probe/sec_c1`. Kriterium: mindestens 20 Einreichungen der betroffenen CIKs, 100 % in beide Richtungen.",
          "",
          f"## Ergebnis: {'bestanden' if bestanden else 'NICHT bestanden'}",
          "",
          f"- Versorger: {n_ok} von {n} Einreichungen vollständig gleich; Zeilen gleich {int(v['gleich'].sum()) if n else 0} "
          f"von {int(v['cf'].sum()) if n else 0} (companyfacts) bzw. {int(v['leser'].sum()) if n else 0} (Leser).",
          ]
    k = t[t["gruppe"] == "Kontrolle"] if len(t) else t
    if len(k):
        zl.append(f"- Kontrolle (Abbott, Apple): {int(voll(k).sum())} von {len(k)} vollständig gleich; Zeilen gleich "
                  f"{int(k['gleich'].sum())} von {int(k['cf'].sum())} bzw. {int(k['leser'].sum())}.")
    if len(v):
        nicht = sorted(v.loc[~v["mitglied"], "name"].unique())
        zl.append(f"- Mitgliedschaft im Betriebsuniversum heute: {v['name'].nunique() - len(nicht)} von {v['name'].nunique()} Versorgern"
                  + (f"; nicht Mitglied: {', '.join(nicht)}" if nicht else ""))
    for f in fehlt:
        zl.append(f"- Nicht geprüft: {f}")
    zl += ["", "## Je Einreichung", "", "| Gruppe | Firma | Form | accn | filed | Periode | Mitglied | Zeilen cf / Leser / gleich | Abweichungen |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for _, z in t.iterrows():
        zl.append(f"| {z['gruppe']} | {z['name']} | {z['form']} | [{z['accn']}]({z['html']}) | {z['filed']} | {z['periode']} | "
                  f"{'ja' if z['mitglied'] else 'nein'} | {z['cf']} / {z['leser']} / {z['gleich']} | {len(z['abweichungen'])} |")
    abw = [(z["name"], z["form"], a) for _, z in t.iterrows() for a in z["abweichungen"]]
    meld = [(z["name"], z["form"], m) for _, z in t.iterrows() for m in z["meldungen"]]
    if abw:
        zl += ["", "## Abweichungen (einzeln)", ""] + [f"- {n} {f}: {a}" for n, f, a in abw]
    if meld:
        zl += ["", "## Meldungen des Lesers", ""] + [f"- {n} {f}: {m}" for n, f, m in meld]
    zl += ["", "## Für die Handrechnung (Werte des Lesers, Konzernkontext)", "",
           "| Firma | Form | Begriff | Start | Ende | Wert | Einheit |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for name, form, html, b, s, e, w, u in hand:
        zl.append(f"| [{name}]({html}) | {form} | {b} | {s.date() if pd.notna(s) else '–'} | {e.date()} | {_zahl(w)} | {u} |")
    return "\n".join(zl) + "\n"


if __name__ == "__main__":
    sys.exit(main())
