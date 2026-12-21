r"""Abspaltungen S8a: Gegenprobe von der Ereignisseite. Nur lesend, korrigiert wird nichts (docs/ABSPALTUNGEN.md,
Abschnitt 6, Freigabe Jakob 21.12.2026).

Aufruf:  .venv\Scripts\python tools\abspaltungen_s8_gegenprobe.py
Ergebnis: docs/berichte/<Datum>_abspaltungen_s8a_gegenprobe.md und daten/abspaltungen/s8a_fallliste.csv

Ablauf:
1. Muttern: alle Firmen des eingefrorenen Universums mit Kursreihe und Mitgliedschaft im Zeitraum 01.10.2016–31.12.2024
   (plus USB, dessen Form-10-Suche in S2 am Backslash im SEC-Namen scheiterte).
2. Fälle: Form 10-12B (auch /A) eines anderen Einreichers; 10-12G (Registrierung nach 12(g), ohne Börsenzulassung) nicht,
   weil eine Tochter eines S&P-500-Werts an NYSE/Nasdaq kommt und dort 10-12B braucht (Lauf 21.12.2026: unter 10-12G fast nur
   Mantelgesellschaften); mit dem Namen der Mutter (EFTS, Abfragen und Cache wie S2);
   je Einreicher werden die Dokumente vom jüngsten an geladen, bis die Mutter dort als Verteilerin an ihre Aktionäre
   steht (`mutter_als_verteilerin`, wie S2). Vorfilter vor dem Laden (Lauf 21.12.2026: ohne ihn über 40 Dokumente schon für
   die erste Mutter): Der Einreicher ist neu (erste SEC-Einreichung höchstens ein Jahr vor seinem ersten Form 10) und
   berichtet danach selbst (10-K oder 10-Q bis 31.12.2024) – so wie eine abgespaltene Tochter. Dann höchstens zwei
   Dokumente vom jüngsten an. Ergänzend die bekannten Fälle der Bestandsaufnahme vom 21.12.2026.
3. Prüftag: Der Verteilungstag aus dem Text (`termin_aus_text`, wie S5) ist oft falsch (erster Lauf 21.12.2026: viele
   „2. Januar“). Deshalb wird im Fenster bis 150 Tage nach dem jüngsten bestätigten Form 10 das Ereignis der Reihe
   gesucht (das nächste am Text-Tag), sonst die größte Dividende ≥ 2 %, sonst der Text-Tag (`tag_im_fenster`).
   Bekannte Fälle haben ihren Ex-Tag fest. Fälle derselben Mutter bis 5 Handelstage auseinander werden zusammengefasst.
4. Einordnung je Fall an der Reihe der Mutter wie im Backtest (Yahoo oder Tiingo laut Kursstatus, Tresorgrenze):
   `einordnen` (Lücke = (Eröffnung + Dividende) am Ereignistag / Vortagesschluss − 1). Die Klassen „doppelt“ und
   „sprung_ohne_ereignis“ kamen nach dem ersten Lauf dazu (K/Tiingo und HWM passten in keine Klasse). Grenze des Maßes:
   Ein falscher Faktor mit passender Eröffnung (DD 03.06.2019) fällt nur in der Nachrechnung mit Tochterkursen auf
   (Abschnitt „Einordnung“ des Berichts, von Hand).
Netz nur zu *.sec.gov (erst beim Lauf gesperrt), Kurse nur aus dem lokalen Cache. Keine Rendite der Prognose
(Merkmale, Labels) wird gerechnet; deren Betroffenheit wird nur benannt.
"""
from __future__ import annotations

import importlib.util
import re
import socket
import sys
import warnings
from datetime import datetime
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

warnings.simplefilter("ignore")
VON, BIS = pd.Timestamp("2016-10-01"), pd.Timestamp("2024-12-31")
TOLERANZ, DIV_SCHWELLE, FENSTER = 0.03, 0.02, 3
MAX_DOKUMENTE = 2                                      # je Einreicher höchstens so viele Dokumente laden
BASIS = "20261202T105807_fundamental_schatten_c3"
KLASSEN = ("passt", "faktor_fraglich", "doppelt", "als_dividende", "fehlt", "sprung_ohne_ereignis", "kein_sprung", "nicht_pruefbar")
FENSTER_FORM10_TAGE = 150                             # Kalendertage nach dem jüngsten bestätigten Form 10 (Suche nach Ereignis)
# Bestandsaufnahme 21.12.2026 (Ex-Tage aus dem Gedächtnis, hier nur als Ergänzung; Einordnung wie alle anderen)
BEKANNT = [("JCI", "2016-10-31", "Adient"), ("HWM", "2016-11-01", "Alcoa Corp"), ("XRX", "2017-01-03", "Conduent"),
           ("HPE", "2017-04-03", "DXC"), ("HPE", "2017-09-01", "Micro Focus"), ("DOV", "2018-05-09", "Apergy"),
           ("WYN", "2018-06-01", "Wyndham Hotels"), ("DXC", "2018-06-01", "Perspecta"), ("HON", "2018-10-01", "Garrett"),
           ("HON", "2018-10-29", "Resideo"), ("EQT", "2018-11-13", "Equitrans"), ("DWDP", "2019-04-02", "Dow"),
           ("DWDP", "2019-06-03", "Corteva"), ("TT", "2020-03-02", "Ingersoll Rand Industrial (Gardner Denver)"), ("ARNC", "2020-04-01", "Arconic Corp"),
           ("RTX", "2020-04-03", "Carrier/Otis"), ("FTV", "2020-10-09", "Vontier"), ("PFE", "2020-11-17", "Viatris"),
           ("MRK", "2021-06-03", "Organon"), ("BBWI", "2021-08-03", "Victoria's Secret"), ("IBM", "2021-11-04", "Kyndryl"),
           ("ZBH", "2022-03-01", "ZimVie"), ("T", "2022-04-11", "Warner Bros. Discovery"), ("GE", "2023-01-04", "GE HealthCare"),
           ("LH", "2023-07-03", "Fortrea"), ("BWA", "2023-07-05", "PHINIA"), ("DHR", "2023-10-02", "Veralto"),
           ("K", "2023-10-02", "WK Kellogg"), ("MMM", "2024-04-01", "Solventum"), ("GE", "2024-04-02", "GE Vernova"),
           ("ILMN", "2024-06-24", "GRAIL"), ("J", "2024-09-30", "Amentum"),
           # nach dem ersten Lauf ergänzt (21.12.2026), weil die Form-10-Suche sie nicht fand
           ("HON", "2016-10-03", "AdvanSix"), ("DOC", "2016-11-01", "Quality Care Properties"), ("IP", "2021-10-01", "Sylvamo"),
           ("EXC", "2022-02-02", "Constellation Energy"), ("FBHS", "2022-12-15", "MasterBrand")]


def _ereignis(split: pd.Series) -> pd.Series:
    """True an Tagen mit Kapitalmaßnahme: Yahoo führt 0 für „keins“, Tiingo 1."""
    s = split.fillna(0.0).astype(float)
    return (s != 0.0) & (s != 1.0)


def einordnen(k: pd.DataFrame, ex_tag, *, toleranz: float = TOLERANZ, div_schwelle: float = DIV_SCHWELLE,
              fenster: int = FENSTER) -> dict:
    """Einordnung einer Abspaltung an der Kursreihe der Mutter (Spalten open, close, split, dividende; wie im Backtest).

    Ereignistag: Tag mit Eintrag in `split` bis `fenster` Handelstage um den Ex-Tag (der nächste), sonst der Ex-Tag.
    Lücke = (Eröffnung + Dividende) am Ereignistag / Vortagesschluss − 1: Bei richtig bereinigter Reihe nur die
    Übernacht-Bewegung, ohne Bereinigung etwa −Anteil der Tochter.
    - passt: Ereignis, |Lücke| ≤ Toleranz.  faktor_fraglich: Ereignis, |Lücke| > Toleranz.  doppelt: Ereignis und am selben
      Tag Dividende ≥ div_schwelle, Lücke > Toleranz (Tochter als Faktor und als Ausschüttung gezählt: Scheingewinn).
    - als_dividende: kein Ereignis, Dividende am Ex-Tag ≥ div_schwelle des Vortagesschlusses (Gesamtrendite richtig,
      Schlusskurs mit Scheinverlust).  fehlt: kein Ereignis, Lücke < −Toleranz.  sprung_ohne_ereignis: kein Ereignis,
      Lücke > Toleranz (Reihe davor anders bereinigt; Scheingewinn).  kein_sprung: kein Ereignis, kein Sprung
      (Ex-Tag falsch, Tochter klein, Abspaltung nicht vollzogen oder Reihe anders bereinigt; von Hand ansehen).
    - nicht_pruefbar: keine Reihe oder Ex-Tag außerhalb der Reihe."""
    aus = {"klasse": "nicht_pruefbar", "ereignis_tag": pd.NaT, "faktor": None, "luecke": None, "dividende_anteil": None,
           "schluss_rendite": None, "grund": ""}
    if k is None or len(k) == 0:
        return aus | {"grund": "keine Kursreihe"}
    k = k.sort_index()
    for spalte, wert in (("split", 0.0), ("dividende", 0.0)):
        if spalte not in k.columns:
            k = k.assign(**{spalte: wert})
    d = pd.Timestamp(ex_tag)
    i = int(k.index.searchsorted(d))
    if i <= 0 or i >= len(k.index):
        return aus | {"grund": "Ex-Tag außerhalb der Reihe"}
    ev = _ereignis(k["split"])
    lo, hi = max(1, i - fenster), min(len(k.index) - 1, i + fenster)
    kandidaten = [j for j in range(lo, hi + 1) if bool(ev.iloc[j])]
    j = min(kandidaten, key=lambda x: abs(x - i)) if kandidaten else i
    vor = float(k["close"].iloc[j - 1])
    offen, div = float(k["open"].iloc[j]), float(k["dividende"].fillna(0.0).iloc[j])
    if not (vor > 0 and offen > 0):
        return aus | {"grund": "Kurs fehlt am Ereignistag"}
    luecke = (offen + div) / vor - 1
    aus |= {"ereignis_tag": k.index[j], "luecke": luecke, "dividende_anteil": div / vor,
            "schluss_rendite": float(k["close"].iloc[j]) / vor - 1}
    if kandidaten:
        aus["faktor"] = float(k["split"].iloc[j])
        aus["klasse"] = ("passt" if abs(luecke) <= toleranz else
                         "doppelt" if luecke > toleranz and div / vor >= div_schwelle else "faktor_fraglich")
    elif div / vor >= div_schwelle:
        aus["klasse"] = "als_dividende"
    elif luecke < -toleranz:
        aus["klasse"] = "fehlt"
    elif luecke > toleranz:
        aus["klasse"] = "sprung_ohne_ereignis"
    else:
        aus["klasse"] = "kein_sprung"
    return aus


def tag_im_fenster(k: pd.DataFrame | None, von, bis, ex=None, *, div_schwelle: float = DIV_SCHWELLE) -> tuple[pd.Timestamp | None, str]:
    """Prüftag eines Form-10-Falls, dessen Verteilungstag aus dem Text unsicher ist: im Fenster (von, bis] das Ereignis der
    Reihe (das nächste am Ex-Tag aus dem Text, sonst das erste); ohne Ereignis die größte Dividende ≥ div_schwelle; sonst
    der Ex-Tag aus dem Text, falls er im Fenster liegt. (Tag, Begründung) oder (None, Grund)."""
    if k is None or len(k) == 0:
        return None, "keine Kursreihe"
    von, bis = pd.Timestamp(von), pd.Timestamp(bis)
    w = k.loc[(k.index > von) & (k.index <= bis)]
    if w.empty:
        return None, "Fenster außerhalb der Reihe"
    ev = w.index[_ereignis(w["split"]).to_numpy()] if "split" in w.columns else pd.DatetimeIndex([])
    if len(ev):
        tag = ev[0] if ex is None else min(ev, key=lambda d: abs(d - pd.Timestamp(ex)))
        return tag, "Ereignis im Fenster"
    if "dividende" in w.columns:
        anteil = (w["dividende"].fillna(0.0) / k["close"].shift(1).reindex(w.index)).fillna(0.0)
        if anteil.max() >= div_schwelle:
            return anteil.idxmax(), "größte Dividende im Fenster"
    if ex is not None and von < pd.Timestamp(ex) <= bis:
        return pd.Timestamp(ex), "Ex-Tag aus dem Text"
    return None, "kein Ereignis, keine Dividende und kein Ex-Tag im Fenster"


def einreicher_merkmale(sub: dict, erstes_form10: str) -> dict:
    """Vorfilter für einen Form-10-Einreicher aus seiner SEC-Einreichungsliste, nur Einreichungen bis 31.12.2024 (Tresor):
    `neu` = erste Einreichung höchstens 365 Tage vor dem ersten Form 10; `berichtet` = ein 10-K oder 10-Q danach."""
    r = sub.get("filings", {}).get("recent", {}) or {}
    daten = [d for d in r.get("filingDate", []) if d <= "2024-12-31"]
    formen = [f for f, d in zip(r.get("form", []), r.get("filingDate", [])) if d <= "2024-12-31"]
    erste = min(daten + [x.get("filingFrom") for x in sub.get("filings", {}).get("files", []) or [] if x.get("filingFrom")],
                default=None)
    berichte = sorted(d for f, d in zip(formen, daten) if f in ("10-K", "10-Q") and d >= erstes_form10)
    neu = erste is not None and pd.Timestamp(erste) >= pd.Timestamp(erstes_form10) - pd.Timedelta(days=365)
    return {"neu": bool(neu), "berichtet": bool(berichte), "erste": erste, "erster_bericht": berichte[0] if berichte else None}


def form10b_treffer(s2, client, kerne: list[str], eigene: set[int]) -> list[dict]:
    """Wie `form10_treffer` aus S2 (gleiche EFTS-Abfrage und derselbe Cache), nur Form 10-12B."""
    aus: dict[tuple[str, str], dict] = {}
    for kern in kerne:
        if not kern or len(kern) < 3:
            continue
        try:
            for x in s2.efts(client, {"q": f'"{kern}"', "forms": "10-12B", "startdt": s2.SUCH_VON, "enddt": "2024-12-31"}):
                if not set(x["ciks"]) & eigene:
                    aus.setdefault((x["accn"], x["datei"]), dict(x, kerne=[]))["kerne"].append(kern)
        except Exception as f:  # noqa: BLE001
            s2.ABRUFFEHLER.append(f"EFTS 10-12B „{kern}“: {type(f).__name__} {str(f)[:120]}")
    return list(aus.values())


def name_kern_s8(name: str) -> str:
    """Wie `name_kern`, zusätzlich SEC-Zusätze mit Backslash („US BANCORP \\DE\\“ → „US BANCORP“; S2 scheiterte daran)."""
    from tradingbot.betrieb.abspaltung_vorwarnung import name_kern

    return name_kern(re.sub(r"\\[A-Z]{2}\\?", " ", str(name or "")))


def _s2():
    spec = importlib.util.spec_from_file_location("s2_werkzeug", PROJEKT_WURZEL / "tools" / "abspaltungen_s2_yahoo.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _bericht_tabelle(df: pd.DataFrame) -> list[str]:
    zeilen = ["| Mutter | Tochter | Prüftag | Quelle / Wahl des Prüftags | Reihe | Klasse | Ereignis | Faktor | Lücke | Dividende | Schluss | "
              "Tochter danach | Nachbau | A | Wirkung (nur benannt) |",
              "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for _, z in df.iterrows():
        f = lambda x: "–" if x is None or pd.isna(x) else f"{x:+.1%}"  # noqa: E731
        zeilen.append(
            f"| {z['mutter']} ({z['cik']}) | {z['tochter']} | {z['ex_tag']} | {z['ex_quelle']}; {z['wahl']}"
            f"{'' if z.get('ex_text') is None or pd.isna(z.get('ex_text')) else f' (Text: {z["ex_text"]})'} | {z['reihe']} | **{z['klasse']}** | "
            f"{'' if pd.isna(z['ereignis_tag']) else pd.Timestamp(z['ereignis_tag']).date()} | "
            f"{'' if z['faktor'] is None or pd.isna(z['faktor']) else f'{z['faktor']:.4f}'} | {f(z['luecke'])} | "
            f"{f(z['dividende_anteil'])} | {f(z['schluss_rendite'])} | {z['tochter_status']} | {'ja' if z['in_nachbau'] else 'nein'} | "
            f"{'ja' if z['in_a'] else 'nein'} | {z['wirkung']} |")
    return zeilen


def wirkung(klasse: str, in_nachbau: bool, in_a: bool, im_universum: bool) -> str:
    """Welche Messungen der Fall berührt (nur benannt, nichts neu gerechnet)."""
    if klasse in ("passt", "nicht_pruefbar", "kein_sprung"):
        return "–" if klasse == "passt" else "von Hand ansehen"
    teile = []
    if klasse == "als_dividende":
        teile.append("nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag" if im_universum else "Schlusskurs")
        if in_a:
            teile.append("A: Technik-/Kurssignale, Gesamtrendite richtig")
    else:
        if in_nachbau:
            teile.append("Index-Nachbau")
        if in_a:
            teile.append("Backtest A")
        if im_universum:
            teile.append("Prognose V1 Labels und Kursmerkmale")
    return "; ".join(teile) or "kein Bestand/keine Mitgliedschaft"


def main() -> int:
    from dotenv import load_dotenv

    from tradingbot.backtest.obergrenze_scheinverluste import bestand_zum_vortag
    from tradingbot.backtest.tresor import begrenze
    from tradingbot.betrieb.abspaltung_vorwarnung import ex_tag, termin_aus_text
    from tradingbot.daten.kurse import kurscache
    from tradingbot.daten.kursstatus import lade_kursstatus
    from tradingbot.daten.sec import SecClient
    from tradingbot.daten.sp500_nachbau import ciks_der_zeile
    from tradingbot.daten.tiingo import TiingoClient
    from tradingbot.daten.universum import lade_universum
    import gzip

    s2 = _s2()
    socket.getaddrinfo = s2._nur_sec                   # Netz nur sec.gov, erst beim Lauf
    load_dotenv(PROJEKT_WURZEL / ".env")
    client = SecClient()

    class OhneNetz:
        def get(self, *a, **k):
            raise RuntimeError("Tiingo-Abruf in diesem Werkzeug verboten (nur Cache)")

    tiingo, cache = TiingoClient(sitzung=OhneNetz()), kurscache()
    universum, _ = lade_universum()
    status = lade_kursstatus(universum)
    von_s = pd.to_datetime(universum["von"]).fillna(pd.Timestamp("1900-01-01"))
    bis_s = pd.to_datetime(universum["bis"]).fillna(pd.Timestamp("2100-01-01"))
    im_zeitraum = universum[(von_s <= BIS) & (bis_s >= VON) & universum["cik"].notna()]

    def reihe_am(cik: int, tag: pd.Timestamp):
        """(Kursreihe, Bezeichnung) der Zeile der Firma, die am Tag gilt (sonst die nächstliegende)."""
        zeilen = universum[universum["cik"] == cik]
        if zeilen.empty:
            return None, "nicht im Universum"
        v, b = von_s.loc[zeilen.index], bis_s.loc[zeilen.index]
        gilt = zeilen[(v <= tag) & (b > tag)]
        z = gilt if len(gilt) else zeilen.loc[[(b - tag).abs().idxmin()]]
        nr = z.index[0]
        if nr not in status.index or not bool(status.loc[nr, "gueltig"]):
            return None, f"{z.iloc[0]['ticker']}: kein gültiger Kursstatus"
        st = status.loc[nr]
        try:
            k = cache.lesen("kurse", st["symbol"])[0] if st["quelle"] == "yfinance" else tiingo.historie(st["symbol"])
        except Exception as f:  # noqa: BLE001
            return None, f"{st['symbol']}: {type(f).__name__}"
        k = begrenze(k)
        if k is None or k.empty:
            return None, f"{st['symbol']}: leer"
        idx = pd.DatetimeIndex(pd.to_datetime(k.index))
        k.index = (idx.tz_convert(None) if idx.tz is not None else idx).normalize()
        return k.sort_index(), f"{st['quelle']} {st['symbol']}"

    def mitglied(cik: int, tag: pd.Timestamp) -> bool:
        zeilen = universum[universum["cik"] == cik]
        return bool(((von_s.loc[zeilen.index] <= tag) & (bis_s.loc[zeilen.index] > tag)).any())

    # 1.–2. Form 10 je Mutter
    firmen = {}
    for _, z in im_zeitraum.iterrows():
        cik = int(z["cik"])
        f = firmen.setdefault(cik, {"ticker": z["ticker"], "name": z["name"], "ciks": set()})
        f["ciks"] |= {int(c) for c in ciks_der_zeile(z)}
        f["ticker"] = z["ticker"]
    print(f"Muttern im Zeitraum: {len(firmen)}", flush=True)
    faelle, stat = [], {"treffer": 0, "einreicher": 0, "vorgefiltert": 0, "geladen": 0, "bestaetigt": 0}
    for n, (cik, f) in enumerate(sorted(firmen.items())):
        try:
            sub = client.submissions(cik)[0]
            namen = list(dict.fromkeys(k for k in (name_kern_s8(x) for x in [sub.get("name") or ""] + [
                y.get("name") or "" for y in sub.get("formerNames") or [] if str(y.get("to") or "9999") >= s2.SUCH_VON]) if k))
        except Exception as fe:  # noqa: BLE001
            s2.ABRUFFEHLER.append(f"Einreichungsliste CIK {cik}: {type(fe).__name__}")
            namen = []
        namen = namen or [name_kern_s8(f["name"])]
        treffer = form10b_treffer(s2, client, namen, f["ciks"])
        stat["treffer"] += len(treffer)
        je_einreicher: dict[int, list] = {}
        for t in treffer:
            fremd = [c for c in t["ciks"] if c not in f["ciks"]]
            if fremd:
                je_einreicher.setdefault(fremd[0], []).append(t)
        stat["einreicher"] += len(je_einreicher)
        for tochter_cik, docs in je_einreicher.items():
            try:
                tochter = einreicher_merkmale(client.submissions(tochter_cik)[0], min(d["datum"] for d in docs))
            except Exception as fe:  # noqa: BLE001
                s2.ABRUFFEHLER.append(f"Einreichungsliste Einreicher {tochter_cik}: {type(fe).__name__}")
                continue
            if not (tochter["neu"] and tochter["berichtet"]):
                stat["vorgefiltert"] += 1
                continue
            docs = sorted(docs, key=lambda t: (t["datum"], t["accn"], t["datei"]), reverse=True)[:MAX_DOKUMENTE]
            bestaetigt = []
            for d in docs:
                ok, _ = s2.form10_bestaetigt(client, d)
                stat["geladen"] += 1
                if ok:
                    bestaetigt.append(d)
            if not bestaetigt:
                continue
            stat["bestaetigt"] += 1
            termin, quelle = None, ""
            for d in bestaetigt:                              # vom jüngsten an
                datei = s2.TEXT_10 / f"{d['accn']}_{re.sub(r'[^A-Za-z0-9.]+', '_', d['datei'])}.txt.gz"
                with gzip.open(datei, "rt", encoding="utf-8") as fh:
                    termin = termin_aus_text(fh.read(), ab=pd.Timestamp(d["datum"]).date())
                if termin is not None:
                    quelle = f"{d['form']} {d['datum']} ({d['accn']})"
                    break
            faelle.append({"cik": cik, "mutter": f["ticker"], "tochter": (bestaetigt[0]["namen"] or [str(tochter_cik)])[0][:40],
                           "tochter_cik": tochter_cik, "form10": f"{bestaetigt[0]['form']} {bestaetigt[0]['datum']}",
                           "form10_datum": bestaetigt[0]["datum"],
                           "termin": termin, "ex_quelle": quelle or "nicht bestimmbar",
                           "tochter_status": f"erste Einreichung {tochter['erste']}, erster 10-K/10-Q {tochter['erster_bericht']}"})
        if n % 50 == 0:
            print(f"SEC {n}/{len(firmen)}: Treffer {stat['treffer']}, Einreicher {stat['einreicher']} (vorgefiltert "
                  f"{stat['vorgefiltert']}), geladen {stat['geladen']}, "
                  f"bestätigt {stat['bestaetigt']}", flush=True)

    # Ergänzung: bekannte Fälle (Ticker → CIK über das Universum)
    for ticker, tag, tochter in BEKANNT:
        z = universum[universum["ticker"] == ticker]
        if z.empty or z["cik"].isna().all():
            faelle.append({"cik": None, "mutter": ticker, "tochter": tochter, "tochter_cik": None, "form10": "", "termin": None,
                           "ex_tag_fest": tag, "ex_quelle": "Bestandsaufnahme 21.12.2026 (nicht im Universum)", "tochter_status": ""})
            continue
        faelle.append({"cik": int(z["cik"].dropna().iloc[0]), "mutter": ticker, "tochter": tochter, "tochter_cik": None, "form10": "",
                       "termin": None, "ex_tag_fest": tag, "ex_quelle": "Bestandsaufnahme 21.12.2026", "tochter_status": ""})

    # 3.–4. Einordnung
    ordner = PROJEKT_WURZEL / "daten" / "backtests" / BASIS / BASIS.split("_", 1)[1]
    werte = pd.read_csv(ordner / "werte.csv", index_col="datum", parse_dates=True)
    bestand = bestand_zum_vortag(pd.read_csv(ordner / "trades.csv"), werte.index)
    zeilen = []
    for fa in faelle:
        ex_text = pd.Timestamp(ex_tag(fa["termin"])) if fa.get("termin") is not None else None
        if fa.get("ex_tag_fest"):
            ex, wahl = pd.Timestamp(fa["ex_tag_fest"]), "Ex-Tag fest"
            k, reihe = reihe_am(fa["cik"], ex) if fa["cik"] is not None else (None, "")
        elif fa["cik"] is not None:
            von = pd.Timestamp(fa["form10_datum"])
            k, reihe = reihe_am(fa["cik"], von)
            ex, wahl = tag_im_fenster(k, von, min(von + pd.Timedelta(days=FENSTER_FORM10_TAGE), BIS), ex_text)
        else:
            ex, wahl, k, reihe = None, "", None, ""
        if ex is not None and not (VON <= ex <= BIS):
            continue                                          # außerhalb des Prüfzeitraums (vor 10/2016 oder Tresor)
        if fa["cik"] is None or ex is None:
            e = einordnen(None, None) | {"grund": wahl or "nicht im Universum"}
        else:
            e = einordnen(k, ex)
        fa = fa | {"ex_text": None if ex_text is None else ex_text.date(), "wahl": wahl}
        titel = f"CIK{fa['cik']}"
        in_a = bool(ex is not None and titel in bestand.columns and ex in bestand.index and bestand.at[ex, titel] > 0)
        in_n = bool(fa["cik"] is not None and ex is not None and mitglied(fa["cik"], ex))
        zeilen.append(fa | e | {"ex_tag": None if ex is None else ex.date(), "reihe": reihe, "in_a": in_a, "in_nachbau": in_n,
                                "wirkung": wirkung(e["klasse"], in_n, in_a, in_n)})
    df = pd.DataFrame(zeilen)
    # doppelte Fälle (Form 10 und Bestandsaufnahme, mehrere Einreicher je Abspaltung) zusammenfassen: je Mutter und Ex-Tag
    df["quelle_art"] = df["ex_quelle"].str.startswith("Bestandsaufnahme").map({True: "bekannt", False: "form10"})
    df["pruef_tag"] = pd.to_datetime(df["ereignis_tag"]).fillna(pd.to_datetime(df["ex_tag"]))
    df = df.sort_values(["cik", "pruef_tag", "quelle_art"], na_position="last").reset_index(drop=True)
    behalten, zuletzt, bekannt_gefunden = [], {}, 0
    for i, z in df.iterrows():
        if pd.isna(z["pruef_tag"]):
            behalten.append(i)
            continue
        j = zuletzt.get(z["cik"])
        if j is not None and abs(len(pd.bdate_range(df.at[j, "pruef_tag"], z["pruef_tag"])) - 1) <= 5:
            if z["quelle_art"] != df.at[j, "quelle_art"]:                              # bekannter Fall auch per Form 10 gefunden
                df.at[j, "tochter"] = f"{df.at[j, 'tochter']} / {z['tochter']}"
                df.at[j, "form10"] = df.at[j, "form10"] or z["form10"]
                bekannt_gefunden += 1
            continue
        behalten.append(i)
        zuletzt[z["cik"]] = i
    df = df.loc[behalten]
    ohne_tag = df[df["ex_tag"].isna()]
    mit_tag = df[df["ex_tag"].notna()]
    df = pd.concat([mit_tag, ohne_tag]).sort_values(["ex_tag", "mutter"], na_position="last")
    df["cik"] = df["cik"].astype("Int64")

    ablage = PROJEKT_WURZEL / "daten" / "abspaltungen"
    ablage.mkdir(parents=True, exist_ok=True)
    df.to_csv(ablage / "s8a_fallliste.csv", index=False)
    heute = datetime.now().strftime("%Y-%m-%d")
    zaehl = df[df["ex_tag"].notna()]["klasse"].value_counts().reindex(list(KLASSEN), fill_value=0)
    nur_bekannt = mit_tag[mit_tag["quelle_art"] == "bekannt"]
    text = [f"# Abspaltungen S8a: Gegenprobe von der Ereignisseite ({heute})", "",
            "Nur lesend; keine Datenkorrektur, kein Vergleichslauf, kein Eintrag in `varianten.csv`. Festlegungen in "
            "`docs/ABSPALTUNGEN.md`, Abschnitt 6; Werkzeug `tools/abspaltungen_s8_gegenprobe.py`. Daten bis 31.12.2024.", "",
            "## Umfang", "",
            f"- Muttern im Zeitraum 01.10.2016–31.12.2024: {len(firmen)}.",
            f"- Form-10-Treffer (EFTS) {stat['treffer']}, fremde Einreicher {stat['einreicher']}, davon vorgefiltert (nicht neu "
            f"oder ohne eigene 10-K/10-Q bis 2024) {stat['vorgefiltert']}, Dokumente geladen "
            f"{stat['geladen']}, Einreicher mit der Mutter als Verteilerin {stat['bestaetigt']}.",
            f"- Fälle mit Ex-Tag im Zeitraum: {int(df['ex_tag'].notna().sum())} (davon Fälle der Bestandsaufnahme "
            f"{len(nur_bekannt)}, die übrigen nur per Form 10); ohne bestimmbaren Prüftag: {len(ohne_tag)}. Von den {len(BEKANNT)} "
            f"Fällen der Bestandsaufnahme fand die Form-10-Suche {bekannt_gefunden} (Vollständigkeit der Suche).",
            f"- Abruffehler: {len(s2.ABRUFFEHLER)}" + (": " + "; ".join(s2.ABRUFFEHLER[:10]) if s2.ABRUFFEHLER else "."), "",
            "## Ergebnis je Klasse", "", "| Klasse | Fälle |", "| --- | --- |"]
    text += [f"| {k} | {int(v)} |" for k, v in zaehl.items()]
    text += ["", "Lücke = (Eröffnung + Dividende) am Ereignistag / Vortagesschluss − 1 in der Reihe wie im Backtest; "
             "Schluss = Schlusskursrendite am Ereignistag (ohne Dividende). Toleranz 3 %, Dividende ab 2 % des Vortagesschlusses.", "",
             "## Auffällige Fälle (nicht „passt“)", ""]
    text += _bericht_tabelle(df[(df["ex_tag"].notna()) & (df["klasse"] != "passt")])
    text += ["", "## Alle Fälle mit Ex-Tag", ""] + _bericht_tabelle(df[df["ex_tag"].notna()])
    text += ["", "## Ohne bestimmbaren Prüftag", "", "| Mutter | Tochter | Form 10 | Grund | Tochter danach |",
             "| --- | --- | --- | --- | --- |"]
    text += [f"| {z['mutter']} ({z['cik']}) | {z['tochter']} | {z['form10']} | {z['grund']} | {z['tochter_status']} |"
             for _, z in ohne_tag.iterrows()]
    text += ["", "## Nicht geprüft", "",
             "- Index-Nachbau 01.01.–30.09.2016 (z. B. Fortive 05.07.2016): ungeprüft, nur benannt.",
             "- Abspaltungen 2012–2016: vorgemerkt vor dem Test der Prognose Version 2, nur Einordnung (PROGNOSE.md, Nachtrag (3)).",
             "- Abspaltungen ohne Form 10 (z. B. über Form S-1/S-4 oder Umtauschangebote) findet nur die Bestandsaufnahme.", "",
             "Entscheidung über S8b (Korrekturen) bei Jakob."]
    pfad = PROJEKT_WURZEL / "docs" / "berichte" / f"{heute}_abspaltungen_s8a_gegenprobe.md"
    pfad.write_text("\n".join(text) + "\n", encoding="utf-8")
    print(f"Bericht: {pfad}\n{zaehl.to_string()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
