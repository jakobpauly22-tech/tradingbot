"""SEC-Rohdaten für Prognose Version 2 (docs/PROGNOSE.md, E12): Zuschnitt auf Zeitraum und Tresorgrenze, Meldungen mit Uhrzeit, Zeilen der
Form-4-Datensätze. Keine Merkmale, keine Ergebnisse."""
from __future__ import annotations

import io
import zipfile
from datetime import date

import numpy as np
import pandas as pd

from tradingbot.backtest.tresor import pruefe_zeitraum

BERICHTE = ("10-Q", "10-K", "10-QT", "10-KT")
FORMULARE = (*BERICHTE, "20-F", "40-F", "8-K")
MELDUNG_SPALTEN = ["cik", "accn", "form", "items", "annahme_ny", "meldedatum", "berichtstag"]
KAUF_SPALTEN = ["ACCESSION_NUMBER", "NONDERIV_TRANS_SK", "SECURITY_TITLE", "TRANS_DATE", "TRANS_CODE", "EQUITY_SWAP_INVOLVED", "TRANS_SHARES",
                "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD", "SHRS_OWND_FOLWNG_TRANS", "DIRECT_INDIRECT_OWNERSHIP"]
MELDER_SPALTEN = ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"]


def fakten_zuschneiden(facts: dict, ab: date, bis: date) -> tuple[dict, int]:
    """companyfacts nur mit Werten, die spätestens `bis` gemeldet wurden und deren Zeitraum ab `ab` endet; Aufbau unverändert.
    Rückgabe: (Fakten, Anzahl Werte). Liegt `bis` im Tresor, bricht der Zugriff ab."""
    pruefe_zeitraum(bis)
    von, ende, n, neu = ab.isoformat(), bis.isoformat(), 0, {}
    for raum, begriffe in facts.get("facts", {}).items():
        for name, inhalt in begriffe.items():
            einheiten = {e: w for e, werte in inhalt["units"].items() if (w := [x for x in werte if x["filed"] <= ende and x["end"] >= von])}
            if einheiten:
                neu.setdefault(raum, {})[name] = {**inhalt, "units": einheiten}
                n += sum(map(len, einheiten.values()))
    return {"cik": facts.get("cik"), "entityName": facts.get("entityName"), "facts": neu}, n


def meldungen(cik: int, seiten: list[dict], ab: date, bis: date) -> pd.DataFrame:
    """Berichte sowie 8-K mit Punkt 2.02 oder 2.01 (auch „/A“) mit Annahmezeit in New Yorker Zeit.

    `acceptanceDateTime` der Einreichungsliste ist Weltzeit (UTC), anders als ACCEPTANCE-DATETIME im Kopf der Einreichung (New Yorker Zeit);
    geprüft am 23.12.2026 gegen gespeicherte Köpfe."""
    pruefe_zeitraum(bis)
    teile = [pd.DataFrame({s: t[s] for s in ("accessionNumber", "form", "items", "acceptanceDateTime", "filingDate", "reportDate")}) for t in seiten]
    t = pd.concat(teile, ignore_index=True).drop_duplicates("accessionNumber")
    t = t[t["filingDate"].between(ab.isoformat(), bis.isoformat()) & t["form"].str.removesuffix("/A").isin(FORMULARE)]
    t = t[~t["form"].str.startswith("8-K") | t["items"].str.contains(r"\b2\.0[12]\b")]
    zeit = pd.to_datetime(t["acceptanceDateTime"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d %H:%M:%S")
    aus = pd.DataFrame({"cik": int(cik), "accn": t["accessionNumber"], "form": t["form"], "items": t["items"], "annahme_ny": zeit,
                        "meldedatum": t["filingDate"], "berichtstag": t["reportDate"]})
    return aus.sort_values(["annahme_ny", "accn"]).reset_index(drop=True)[MELDUNG_SPALTEN]


def form4_auszug(inhalt, firmen: set[int], ab: date, bis: date) -> dict[str, pd.DataFrame]:
    """Zeilen eines Quartalsdatensatzes (Form 3, 4, 5) für die Firmen: einreichungen, geschaefte (ohne Derivate), melder.
    Beträge bleiben Text wie geliefert. Gelesen wird in Stücken, um Arbeitsspeicher zu sparen."""
    pruefe_zeitraum(bis)
    with zipfile.ZipFile(inhalt if hasattr(inhalt, "read") else io.BytesIO(inhalt)) as z:
        def lies(name, spalten, behalten):
            with z.open(name) as f:
                stuecke = pd.read_csv(f, sep="\t", dtype=str, usecols=spalten, chunksize=50_000, keep_default_na=False, quoting=3,
                                      encoding="utf-8", encoding_errors="replace")
                return pd.concat([s[behalten(s)] for s in stuecke], ignore_index=True)[spalten]
        e = lies("SUBMISSION.tsv", ["ACCESSION_NUMBER", "FILING_DATE", "PERIOD_OF_REPORT", "DOCUMENT_TYPE", "ISSUERCIK"],
                 lambda s: pd.to_numeric(s["ISSUERCIK"], errors="coerce").isin(firmen))
        tag = pd.to_datetime(e["FILING_DATE"], format="%d-%b-%Y")
        e = e[tag.between(pd.Timestamp(ab), pd.Timestamp(bis))].assign(FILING_DATE=tag.dt.strftime("%Y-%m-%d"), ISSUERCIK=pd.to_numeric(e["ISSUERCIK"]))
        nummern = set(e["ACCESSION_NUMBER"])
        dabei = lambda s: s["ACCESSION_NUMBER"].isin(nummern)  # noqa: E731
        return {"einreichungen": e.reset_index(drop=True), "geschaefte": lies("NONDERIV_TRANS.tsv", KAUF_SPALTEN, dabei),
                "melder": lies("REPORTINGOWNER.tsv", MELDER_SPALTEN, dabei)}


def verzoegerung(m: pd.DataFrame, handelstage: np.ndarray) -> pd.DataFrame:
    """Je 10-Q und 10-K (ohne „/A“) die Handelstage zwischen der ersten 8-K mit Punkt 2.02 nach dem Quartalsende und dem Bericht.
    Spalten: cik, form, quartal, bericht, meldung (NaT ohne 8-K bis zum Bericht), tage. Nur Daten, keine Beträge."""
    m = m.assign(tag=pd.to_datetime(m["annahme_ny"]).dt.normalize(), q=pd.to_datetime(m["berichtstag"], errors="coerce"), f=pd.to_datetime(m["meldedatum"]))
    zeilen = []
    for cik, g in m.groupby("cik"):
        acht = g.loc[(g["form"] == "8-K") & g["items"].str.contains(r"\b2\.02\b"), "tag"].sort_values().to_numpy()
        berichte = g[g["form"].isin(BERICHTE) & g["q"].notna()].sort_values("f").drop_duplicates("q")
        for form, q, f in zip(berichte["form"], berichte["q"], berichte["f"]):
            i = np.searchsorted(acht, q.to_datetime64(), side="right")
            erste = acht[i] if i < len(acht) and acht[i] <= f.to_datetime64() else np.datetime64("NaT", "ns")
            tage = np.nan if np.isnat(erste) else np.searchsorted(handelstage, f.to_datetime64()) - np.searchsorted(handelstage, erste)
            zeilen.append((cik, form, q, f, erste, tage))
    return pd.DataFrame(zeilen, columns=["cik", "form", "quartal", "bericht", "meldung", "tage"])
