r"""Abspaltungen S2 (L4): Abspaltungen ohne Yahoo-Ereignis in den Yahoo-Reihen bis 2024 suchen. Nur lesend, korrigiert wird
nichts (docs/ABSPALTUNGEN.md, Festlegung 3, Jakob 07.12.2026; Lauf am 08.12.2026 vorgezogen).

Aufruf:  .venv\Scripts\python tools\abspaltungen_s2_yahoo.py
Ergebnis: docs/berichte/<Datum>_abspaltungen_s2_yahoo.md

Kriterien (Festlegung 3, vor dem Lauf festgehalten):
- Kandidat: Tagesrendite (Gesamtrendite mit Dividende, wie c1) ≤ −5 % in der Yahoo-Reihe, am Tag kein Ereignis in der
  Spalte `split`, und im Fenster ±10 Handelstage ein 8-K der Firma oder ein Form 10 (10-12B/10-12G, auch /A) mit
  „spin-off“, „spinoff“ oder „distribution“.
- Gezählt nur Tage mit Bestand in Backtest A (c3-Basis 20261202T105807_fundamental_schatten_c3, Bestand zum Vortag) oder
  mit Gewicht im Index-Nachbau (Mitgliedschaft), je im Zeitraum der Messung (Backtest A: Werte-Reihe; Index-Nachbau:
  Abnahmezeitraum), Daten bis 31.12.2024 (Tresorgrenze; auch SEC-Einreichungen nur bis 31.12.2024).
- Wirkungsschwelle wie c1: < 0,05 Pp. annualisiert für Backtest A und Index-Nachbau; jeder Treffertag gilt als
  vollständiger Scheinverlust (Rendite 0, `obergrenze_scheinverluste.neutralisiere`).
- Nur gezählt: Tage mit −3 % bis −5 % und Abspaltungs-8-K im Fenster.

Umsetzung der SEC-Prüfung (Methode, nicht Kriterium): Die Wörter werden mit der Volltextsuche der SEC (EFTS,
efts.sec.gov) je Firma gesucht (8-K und 8-K/A je eigene Abfrage, eine Formularliste mit Komma liefert dort keine Treffer:
„spin-off“ = „spin off“, „spinoff“, „distribution“, „distributions“). Form 10 (10-12B, 10-12G, je mit /A): Firmenname der
Mutter als Phrase (heutiger und frühere SEC-Namen ab 11/2015, z. B. „United Technologies“ für RTX), eingereicht von
einer anderen CIK; jedes Dokument im Fenster wird geladen und zählt nur, wenn die
Mutter dort als Verteilerin an ihre Aktionäre genannt ist (`mutter_als_verteilerin`: „<Mutter> stockholders“, „holders of
<Mutter> common stock“, „separation from <Mutter>“). Die Vollständigkeit des 8-K-Vorfilters wird an einer
Zufallsstichprobe von 8-K im Fenster gegen den Volltext (Regex wie c1, Cache daten/cache/sec/volltext_8k_text) gemessen
und im Bericht ausgewiesen. Netz nur zu *.sec.gov (alles andere gesperrt, erst beim Lauf), Kurse nur aus dem lokalen
Cache. Speicher: SEC-Prüfung je Firma der Reihe nach, Form-10-Dokumente einzeln geladen, nur bestätigte Belege behalten.

Ergebnis nach Festlegung 3 unverändert als Obergrenze. Zusätzlich Stufe 2 (Einordnung, Jakob 08.12.2026, keine
Kriterienänderung, nichts korrigiert): Liste nur der Tage mit Form 10 einer Tochter, in dem die Mutter als Verteilerin
genannt ist, je Tag mit Wirkung auf Backtest A und Index-Nachbau (`stufe2_abschnitt`).
"""
from __future__ import annotations

import gzip
import json
import random
import re
import socket
import sys
import warnings
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

_ORIG_GETADDRINFO = socket.getaddrinfo


def _nur_sec(host, *a, **k):
    if not str(host).lower().endswith("sec.gov"):
        raise RuntimeError(f"Netz gesperrt (nur sec.gov): {host}")
    return _ORIG_GETADDRINFO(host, *a, **k)


import pandas as pd  # noqa: E402

from tradingbot.konfiguration import PROJEKT_WURZEL  # noqa: E402

warnings.simplefilter("ignore")
BASIS = "20261202T105807_fundamental_schatten_c3"
SCHWELLE, ZAEHLEN, FENSTER_TAGE, SCHWELLE_PP = -0.05, -0.03, 10, 0.05
GRENZE = pd.Timestamp("2024-12-31")
SUCH_VON = "2015-11-01"
WORTE_8K = ['"spin-off"', "spinoff", "distribution", "distributions"]
FORMS_8K = ("8-K", "8-K/A")
FORMS_10 = ("10-12B", "10-12G")                       # EFTS liefert die /A-Fassungen mit
TEXT_10 = PROJEKT_WURZEL / "daten" / "cache" / "sec" / "form10_s2_text"
REGEX = re.compile(r"spin[- ]?off|distribution", re.I)
CACHE = PROJEKT_WURZEL / "daten" / "cache" / "sec" / "efts_s2"
STICHPROBE, STARTWERT = 150, 8122026
ABRUFFEHLER: list[str] = []
# Abspaltungen mit bekanntem 8-K (c1, Teil a): müssen im EFTS-Vorfilter gefunden werden
PROBE = [(1585689, "HLT", "2017-01-04"), (1666700, "DD (Dow)", "2019-04-02"), (1666700, "DD (Corteva)", "2019-06-03"),
         (891103, "MTCH", "2020-07-01")]


def efts(client, params: dict) -> list[dict]:
    """Alle Treffer einer EFTS-Abfrage (je Dokument: Datum, accn, Form, Datei, CIKs), gecacht je Abfrage."""
    schluessel = re.sub(r"[^A-Za-z0-9]+", "_", json.dumps(params, sort_keys=True))[:180]
    datei = CACHE / f"{schluessel}.json.gz"
    if datei.exists():
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            return json.load(f)
    treffer, start = [], 0
    while True:
        q = "&".join(f"{k}={quote(str(v), safe=',')}" for k, v in params.items())
        d = json.loads(client.text_holen(f"https://efts.sec.gov/LATEST/search-index?{q}&from={start}"))
        hits = d["hits"]["hits"]
        for h in hits:
            s = h["_source"]
            treffer.append({"datum": s["file_date"], "accn": s["adsh"], "form": s.get("form") or (s.get("root_forms") or [""])[0],
                            "datei": h["_id"].split(":", 1)[-1], "ciks": [int(c) for c in s.get("ciks", [])],
                            "namen": s.get("display_names", [])})
        start += len(hits)
        if not hits or start >= int(d["hits"]["total"]["value"]) or start >= 10000:
            if start >= 10000:
                ABRUFFEHLER.append(f"EFTS {params}: mehr als 10.000 Treffer, abgeschnitten")
            break
    CACHE.mkdir(parents=True, exist_ok=True)
    with gzip.open(datei.with_suffix(".tmp"), "wt", encoding="utf-8") as f:
        json.dump(treffer, f)
    datei.with_suffix(".tmp").replace(datei)
    return treffer


def acht_k_treffer(client, ciks: list[int]) -> dict[str, dict]:
    """accn → {datum, worte} der 8-K der Firma mit einem der Wörter (EFTS)."""
    aus: dict[str, dict] = {}
    for c in ciks:
        for wort in WORTE_8K:
            for form in FORMS_8K:
                try:
                    for t in efts(client, {"q": wort, "forms": form, "ciks": f"{c:010d}", "startdt": SUCH_VON, "enddt": "2024-12-31"}):
                        e = aus.setdefault(t["accn"], {"datum": t["datum"], "worte": set(), "form": t["form"], "cik": c})
                        e["worte"].add(wort.strip('"').rstrip("s") if wort == "distributions" else wort.strip('"'))
                except Exception as f:  # noqa: BLE001 – gemeldet, nie still
                    ABRUFFEHLER.append(f"EFTS {form} CIK {c} {wort}: {type(f).__name__} {str(f)[:120]}")
    return aus


def form10_treffer(client, kerne: list[str], eigene: set[int]) -> list[dict]:
    """Form-10-Dokumente anderer Einreicher, die einen der Namen der Mutter (heutiger und frühere ab SUCH_VON) als Phrase
    enthalten; je Dokument die Namen, unter denen es gefunden wurde (`kerne`)."""
    aus: dict[tuple[str, str], dict] = {}
    for kern in kerne:
        if not kern or len(kern) < 3:
            continue
        for form in FORMS_10:
            try:
                for x in efts(client, {"q": f'"{kern}"', "forms": form, "startdt": SUCH_VON, "enddt": "2024-12-31"}):
                    if not set(x["ciks"]) & eigene:
                        aus.setdefault((x["accn"], x["datei"]), dict(x, kerne=[]))["kerne"].append(kern)
            except Exception as f:  # noqa: BLE001
                ABRUFFEHLER.append(f"EFTS {form} „{kern}“: {type(f).__name__} {str(f)[:120]}")
    return list(aus.values())


def namen_ab(sub: dict, ab: str) -> list[str]:
    """Kerne des heutigen und aller früheren SEC-Namen, die ab `ab` galten („UNITED TECHNOLOGIES“ für RTX bis 2020)."""
    from tradingbot.betrieb.abspaltung_vorwarnung import name_kern

    namen = [sub.get("name") or ""] + [f.get("name") or "" for f in sub.get("formerNames") or []
                                         if str(f.get("to") or "9999") >= ab]
    return list(dict.fromkeys(k for k in (name_kern(n) for n in namen) if k))


def form10_bestaetigt(client, hit: dict) -> tuple[bool | None, str]:
    """Dokument des Treffers laden (gecacht) und prüfen, ob die Mutter (unter einem ihrer Namen) als Verteilerin an ihre
    Aktionäre genannt ist."""
    from tradingbot.betrieb.abspaltung_vorwarnung import ausschnitt, bereinigt

    datei = TEXT_10 / f"{hit['accn']}_{re.sub(r'[^A-Za-z0-9.]+', '_', hit['datei'])}.txt.gz"
    if datei.exists():
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            text = f.read()
    else:
        url = f"https://www.sec.gov/Archives/edgar/data/{hit['ciks'][0]}/{hit['accn'].replace('-', '')}/{hit['datei']}"
        try:
            text = bereinigt(client.text_holen(url))
        except Exception as f:  # noqa: BLE001
            ABRUFFEHLER.append(f"Form 10 {hit['accn']} {hit['datei']}: {type(f).__name__} {str(f)[:120]}")
            return None, ""
        TEXT_10.mkdir(parents=True, exist_ok=True)
        with gzip.open(datei.with_suffix(".tmp"), "wt", encoding="utf-8") as f:
            f.write(text)
        datei.with_suffix(".tmp").replace(datei)
    m = next((x for x in (mutter_als_verteilerin(text, k) for k in hit["kerne"]) if x), None)
    return (m is not None), (ausschnitt(text, m, 150) if m else "")


def form10_im_fenster_bestaetigt(client, treffer: list[dict], fenster: pd.DataFrame, stat: list[int]) -> list[dict]:
    """Form-10-Treffer einer Firma, deren Datum im Fenster (von–bis) eines ihrer Tage ≤ −5 % liegt, der Reihe nach prüfen;
    zurück nur die bestätigten (mit Ausschnitt). `stat` zählt geprüft, bestätigt, nicht ladbar mit."""
    aus = []
    for e in treffer:
        d = pd.Timestamp(e["datum"])
        if not ((fenster["von"] <= d) & (fenster["bis"] >= d)).any():
            continue
        ok, ausschnitt = form10_bestaetigt(client, e)
        stat[0] += 1
        if ok is None:
            stat[2] += 1
        elif ok:
            stat[1] += 1
            aus.append({k: e[k] for k in ("datum", "accn", "form", "datei", "namen")} | {"ausschnitt": ausschnitt})
    return aus


RECHTSFORM = r"(?:\s+(?:Inc|Corp|Corporation|Company|Co|Ltd|plc|N\.?V|Holdings?)\.?,?)*"


def mutter_als_verteilerin(text: str, kern: str) -> re.Match | None:
    """Form 10 gehört zur Mutter, wenn sie als Verteilerin an ihre Aktionäre genannt ist: „<Mutter> stockholders/
    shareholders/shareowners“, „holders of <Mutter> common stock“ oder „spin-off/separation/distribution … from <Mutter>“.
    Der bloße Name nahe „separation“ reicht nicht (Lebensläufe von Direktoren, Gattungswörter wie „target“; zweiter
    Lauf 08.12.2026). Ein im Dokument festgelegter Kurzname zählt wie der Name („United Technologies Corporation
    („UTC“)“ → „UTC shareowners“)."""
    if not kern:
        return None
    k = re.escape(kern).replace(r"\ ", r"\s+")
    namen = [k] + sorted({re.escape(a) for a in re.findall(
        rf"\b{k}{RECHTSFORM}\s*\(\s*(?:the\s+)?[\"“”]?\s*([A-Z][A-Za-z0-9&.\-]{{1,20}})\s*[\"“”]?\s*\)", text, re.I)
        if a.lower() not in {"company", "registrant", "spinco", "we", "us", "our"}})
    for n in namen:
        muster = [rf"\b{n}{RECHTSFORM}\s*(?:['’]s\s+|\s)(?:common\s+)?(?:stockholders?|shareholders?|shareowners?)\b",
                  rf"\bholders\s+of\s+(?:record\s+of\s+)?{n}{RECHTSFORM}\s+(?:common\s+(?:stock|shares)|ordinary\s+shares)",
                  rf"\b(?:spin-?off|separation|distribution)\s+(?:of\s+[\w\s,.]{{1,60}}?)?from\s+{n}\b"]
        for p in muster:
            m = re.search(p, text, re.I)
            if m:
                return m
    return None


def yahoo_tage(zeilen: pd.DataFrame, status: pd.DataFrame, tage: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Tage, deren Kurs aus einer Yahoo-Reihe stammt: Zeile der Mitgliedschaft am Tag (sonst die letzte davor) mit Quelle yfinance."""
    z = zeilen.sort_values("von", na_position="first")
    quelle = pd.Series(index=tage, dtype=object)
    for nr, zeile in z.iterrows():
        von = pd.Timestamp(zeile["von"]) if pd.notna(zeile["von"]) else pd.Timestamp("1900-01-01")
        q = status.loc[nr, "quelle"] if nr in status.index else None
        quelle[tage >= von] = q
    return tage[(quelle == "yfinance").to_numpy()]


def stufe2_abschnitt(treffer: pd.DataFrame, firmen: dict) -> list[str]:
    """Stufe 2 (Einordnung, Jakob 08.12.2026, keine Kriterienänderung, nichts korrigiert): nur die Treffertage mit einem
    Form 10 einer Tochter im Fenster, in dem die Mutter als Verteilerin an ihre Aktionäre genannt ist; je Tag die Wirkung
    auf Backtest A und Index-Nachbau (Näherung wie oben: Gewicht zum Vortag × Tagesverlust). Erwartet die Spalten b10,
    tag, rendite, in_a, in_index, gewicht_a, gewicht_i, wirkung_a, wirkung_i."""
    s2 = treffer[treffer["b10"].str.len() > 0].sort_values(["wirkung_a", "wirkung_i", "tag"], ascending=[False, False, True])
    summe_a = float(s2.loc[s2["in_a"], "wirkung_a"].sum())
    summe_i = float(s2.loc[s2["in_index"], "wirkung_i"].sum())
    text = ["", f"## Stufe 2: Tage mit Form 10, Mutter als Verteilerin genannt ({len(s2)} Tage, {s2['cik'].nunique()} Firmen)", "",
            "Einordnung (Jakob 08.12.2026), keine Änderung der Kriterien und keine Korrektur: Das Ergebnis oben bleibt die "
            "Obergrenze nach Festlegung 3. Hier nur die Tage, an denen im Fenster ±10 Handelstage ein Form 10 (10-12B/10-12G) "
            "einer Tochter liegt, in dem die Mutter als Verteilerin an ihre Aktionäre genannt ist. Wirkung je Tag als "
            "Näherung (Gewicht zum Vortag × Tagesverlust, Pp. der Gesamtrendite des Tages); Summe der Tageswerte zur "
            f"Orientierung: Backtest A {summe_a:+.3f} Pp., Index-Nachbau {summe_i:+.4f} Pp. (nicht annualisiert).", "",
            "| Firma (CIK) | Tag | Rendite | Form 10 (Tochter) | Wirkung Backtest A (Gewicht) | Wirkung Nachbau (Gewicht) |",
            "| --- | --- | --- | --- | --- | --- |"]
    for z in s2.itertuples():
        f = firmen.get(z.cik, {})
        text.append(f"| {f.get('ticker', '?')} ({z.cik}) | {z.tag.date()} | {z.rendite:+.1%} | {'; '.join(z.b10)} | "
                    + (f"{z.wirkung_a:+.3f} Pp. ({z.gewicht_a:.1%})" if z.in_a else "–") + " | "
                    + (f"{z.wirkung_i:+.4f} Pp. ({z.gewicht_i:.2%})" if z.in_index else "–") + " |")
    if s2.empty:
        text.append("| – | – | – | keine | – | – |")
    return text


def main() -> int:
    from dotenv import load_dotenv

    from tradingbot.backtest.obergrenze_scheinverluste import bestand_zum_vortag, gesamtrendite, korrigierte_werte, neutralisiere
    from tradingbot.betrieb.abspaltung_vorwarnung import name_kern
    from tradingbot.daten.index_nachbau import ABNAHME_ZEITRAUM
    from tradingbot.daten.kursstatus import lade_kursstatus
    from tradingbot.daten.rohkurse_marktwert import c3_sperre_melden
    from tradingbot.daten.sec import SecClient
    from tradingbot.daten.sp500_nachbau import baue_nachbau, ciks_der_zeile, lade_firmendaten
    from tradingbot.daten.tiingo import TiingoClient
    from tradingbot.daten.universum import lade_sic_historien, lade_universum
    from tradingbot.kennzahlen.performance import cagr
    import dataclasses
    import importlib.util

    socket.getaddrinfo = _nur_sec                        # Netz nur sec.gov, erst beim Lauf (nicht beim Import in Tests)
    load_dotenv(PROJEKT_WURZEL / ".env")
    sperre = c3_sperre_melden(True, False)
    if sperre:
        print(sperre)
        return 1
    spec = importlib.util.spec_from_file_location("c1", PROJEKT_WURZEL / "tools" / "pruefe_abspaltungen_tiingo.py")
    c1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(c1)                          # volltext(), einreichungen(): Cache und Textaufbereitung wie c1

    class OhneNetz:
        def get(self, *a, **k):
            raise RuntimeError("Tiingo-Abruf in diesem Werkzeug verboten (nur Cache)")

    universum, _ = lade_universum()
    status = lade_kursstatus(universum)
    daten = lade_firmendaten(universum, status, lade_sic_historien(universum), tiingo=TiingoClient(sitzung=OhneNetz()), rohkurse=True)
    alt = baue_nachbau(daten, marktwert_korrektur=True)
    mitglied, gewichte = alt["mitglied"], alt["gewichte"]
    i_von, i_bis = (pd.Timestamp(z) for z in ABNAHME_ZEITRAUM)
    ordner = PROJEKT_WURZEL / "daten" / "backtests" / BASIS / BASIS.split("_", 1)[1]
    werte = pd.read_csv(ordner / "werte.csv", index_col="datum", parse_dates=True)
    if (werte["einzahlung"].fillna(0) != 0).iloc[1:].any():
        raise RuntimeError("Einzahlungen im Lauf: Rechnung setzt einen Lauf ohne Einzahlungen voraus")
    bestand = bestand_zum_vortag(pd.read_csv(ordner / "trades.csv"), werte.index)
    wert_vortag = werte["wert"].shift(1)
    client = SecClient()
    from tradingbot.daten.kurse import in_euro, lade_kurse
    from tradingbot.daten.sp500_nachbau import ENDE, VORLAUF
    from tradingbot.konfiguration import lade_konfiguration
    fx = lade_kurse(lade_konfiguration("daten")["kurse"]["wechselkurse"].get("USD", "EURUSD=X"), VORLAUF, ENDE)["close"]

    # 1. Kandidatentage je Firma (nur lesend, ohne Netz)
    kandidaten, firmen = [], {}
    for cik, k in daten.kurse.items():
        if k is None or k.empty:
            continue
        zeilen = universum[universum["cik"] == cik]
        if zeilen.empty:
            continue
        k = k.sort_index()
        r = gesamtrendite(k)
        split = k["split"].fillna(0) if "split" in k.columns else pd.Series(0.0, index=k.index)
        titel = f"CIK{cik}"
        tage_a = bestand.index[(bestand[titel] > 0).to_numpy()] if titel in bestand.columns else pd.DatetimeIndex([])
        tage_i = (mitglied.index[mitglied[cik].to_numpy()] if cik in mitglied.columns else pd.DatetimeIndex([]))
        tage_i = tage_i[(tage_i >= i_von) & (tage_i <= i_bis)]
        relevant = yahoo_tage(zeilen, status, tage_a.union(tage_i).intersection(r.index))
        relevant = relevant[relevant <= GRENZE]
        rr, sp = r.reindex(relevant), split.reindex(relevant).fillna(0)
        auswahl = rr[(rr <= ZAEHLEN) & (sp == 0)]
        if auswahl.empty:
            continue
        letzte = zeilen.sort_values("von", na_position="first").iloc[-1]
        ciks = sorted({int(c) for _, z in zeilen.iterrows() for c in ciks_der_zeile(z)})
        firmen[cik] = {"ticker": letzte["ticker"], "name": letzte["name"], "ciks": ciks}
        idx = {d: i for i, d in enumerate(r.index)}
        preis_eur = in_euro(k, "USD", fx)["close"].reindex(werte.index).ffill() if len(tage_a) else None
        for d, w in auswahl.items():
            i = idx[d]
            von, bis = r.index[max(0, i - FENSTER_TAGE)], r.index[min(len(r.index) - 1, i + FENSTER_TAGE)]
            gewicht_a = (bestand.at[d, titel] * preis_eur.at[werte.index[werte.index.get_loc(d) - 1]] / wert_vortag.at[d]
                         if d in tage_a and titel in bestand.columns else 0.0)
            gewicht_i = float(gewichte.at[d, cik]) if d in tage_i and cik in gewichte.columns and d in gewichte.index else 0.0
            kandidaten.append({"cik": cik, "tag": d, "rendite": float(w), "von": von, "bis": min(bis, GRENZE),
                               "in_a": d in tage_a, "in_index": d in tage_i, "gewicht_a": gewicht_a, "gewicht_i": gewicht_i})
    kand = pd.DataFrame(kandidaten)
    print(f"Kandidaten: {len(kand)} Tage, {kand['cik'].nunique()} Firmen ({(kand['rendite'] <= SCHWELLE).sum()} Tage ≤ −5 %)", flush=True)

    # 2. SEC je Firma der Reihe nach: 8-K (EFTS); Form 10 (EFTS) nur im Fenster eines Tages ≤ −5 %, jedes Dokument einzeln
    #    laden und prüfen (mutter_als_verteilerin), behalten wird nur der Beleg bestätigter Dokumente (Speicher schonen)
    belege_8k, belege_10 = {}, {}
    fenster5 = kand[kand["rendite"] <= SCHWELLE]
    form10_stat = [0, 0, 0]                              # geprüft, bestätigt, nicht ladbar
    for n, (cik, f) in enumerate(sorted(firmen.items())):
        belege_8k[cik] = acht_k_treffer(client, f["ciks"])
        try:
            namen = namen_ab(client.submissions(cik)[0], SUCH_VON) or [name_kern(f["name"])]
        except Exception as fe:  # noqa: BLE001
            ABRUFFEHLER.append(f"Einreichungsliste CIK {cik}: {type(fe).__name__}")
            namen = [name_kern(f["name"])]
        belege_10[cik] = form10_im_fenster_bestaetigt(client, form10_treffer(client, namen, set(f["ciks"])),
                                                      fenster5[fenster5["cik"] == cik], form10_stat)
        if n % 50 == 0:
            print(f"SEC {n}/{len(firmen)}, Form 10 geprüft {form10_stat[0]}, bestätigt {form10_stat[1]}", flush=True)

    def belege(z) -> tuple[list[str], list[str]]:
        von, bis = z["von"].strftime("%Y-%m-%d"), z["bis"].strftime("%Y-%m-%d")
        b8 = [f"8-K {e['datum']} ({a}): {', '.join(sorted(e['worte']))}" for a, e in belege_8k[z["cik"]].items() if von <= e["datum"] <= bis]
        b10 = [f"{e['form']} {e['datum']} ({e['accn']}, {'; '.join(e['namen'][:1])})" for e in belege_10[z["cik"]] if von <= e["datum"] <= bis]
        return sorted(b8), sorted(set(b10))

    b = kand.apply(belege, axis=1, result_type="expand")
    kand["b8"], kand["b10"] = b[0], b[1]
    kand["spin"] = kand["b8"].apply(lambda xs: any("spin" in x for x in xs))
    treffer = kand[(kand["rendite"] <= SCHWELLE) & ((kand["b8"].str.len() > 0) | (kand["b10"].str.len() > 0))].copy()
    gezaehlt = kand[(kand["rendite"] > SCHWELLE) & (kand["b8"].str.len() > 0)]

    # 3. Vollständigkeit des EFTS-Vorfilters: Stichprobe von 8-K im Fenster, Volltext gegen Regex
    rnd = random.Random(STARTWERT)
    proben = []
    stich_firmen = rnd.sample(sorted(firmen), min(60, len(firmen)))
    for cik in stich_firmen:
        try:
            liste = c1.einreichungen(client, firmen[cik]["ciks"])
        except Exception as fe:  # noqa: BLE001
            ABRUFFEHLER.append(f"Stichprobe Einreichungen CIK {cik}: {type(fe).__name__}")
            continue
        acht = liste[liste["form"].str.startswith("8-K") & (liste["datum"] >= SUCH_VON) & (liste["datum"] <= GRENZE)]
        k_firma = kand[(kand["cik"] == cik) & (kand["rendite"] <= SCHWELLE)]
        im_fenster = acht[[bool(((k_firma["von"] <= d) & (k_firma["bis"] >= d)).any()) for d in acht["datum"]]]
        for _, z in im_fenster.iterrows():
            proben.append((cik, int(z["cik"]), z["accn"], z["datum"]))
    proben = rnd.sample(proben, min(STICHPROBE, len(proben)))
    vergleich = []
    for cik, cik_einr, accn, datum in proben:
        text = c1.volltext(client, cik_einr, accn)
        if text is None:
            continue
        vergleich.append({"accn": accn, "regex": bool(REGEX.search(text)), "efts": accn in belege_8k[cik]})
    vg = pd.DataFrame(vergleich, columns=["accn", "regex", "efts"])
    fn = vg[vg["regex"] & ~vg["efts"]]
    probe_text = []
    for cik, name, tag in PROBE:
        e = acht_k_treffer(client, [cik])
        nah = [f"{x['datum']} ({a}, {', '.join(sorted(x['worte']))})" for a, x in e.items()
               if abs((pd.Timestamp(x["datum"]) - pd.Timestamp(tag)).days) <= 15 and x["worte"] & {"spin-off", "spinoff"}]
        probe_text.append(f"{name} {tag}: " + ("gefunden – " + "; ".join(sorted(nah)[:3]) if nah else "NICHT gefunden"))

    # 4. Wirkung: Treffertage als vollständiger Scheinverlust (wie c1)
    korrektur = pd.Series(0.0, index=werte.index)
    for z in treffer[treffer["in_a"]].itertuples():
        korrektur.at[z.tag] += -z.gewicht_a * z.rendite
    cagr_a_alt, cagr_a_neu = cagr(werte["wert"]), cagr(korrigierte_werte(werte["wert"], korrektur))
    d_a = (cagr_a_neu - cagr_a_alt) * 100
    kurse_neu = dict(daten.kurse)
    for cik, g in treffer[treffer["in_index"]].groupby("cik"):
        kurse_neu[cik] = neutralisiere(daten.kurse[cik], list(g["tag"]))
    neu = baue_nachbau(dataclasses.replace(daten, kurse=kurse_neu), marktwert_korrektur=True)
    c_i_alt, c_i_neu = cagr(alt["nachbau"]["index"].loc[i_von:i_bis]), cagr(neu["nachbau"]["index"].loc[i_von:i_bis])
    d_i = (c_i_neu - c_i_alt) * 100
    del neu, kurse_neu
    # Teilmenge zur Information: nur Treffer mit „spin-off“/„spinoff“ im 8-K oder Form 10 (Wörter wie festgelegt, nur Aufschlüsselung)
    eng = treffer[treffer["spin"] | (treffer["b10"].str.len() > 0)]
    korr_eng = pd.Series(0.0, index=werte.index)
    for z in eng[eng["in_a"]].itertuples():
        korr_eng.at[z.tag] += -z.gewicht_a * z.rendite
    d_a_eng = (cagr(korrigierte_werte(werte["wert"], korr_eng)) - cagr_a_alt) * 100
    kurse_eng = dict(daten.kurse)
    for cik, g in eng[eng["in_index"]].groupby("cik"):
        kurse_eng[cik] = neutralisiere(daten.kurse[cik], list(g["tag"]))
    neu_eng = baue_nachbau(dataclasses.replace(daten, kurse=kurse_eng), marktwert_korrektur=True)
    d_i_eng = (cagr(neu_eng["nachbau"]["index"].loc[i_von:i_bis]) - c_i_alt) * 100
    del neu_eng, kurse_eng
    ok = abs(d_a) < SCHWELLE_PP and abs(d_i) < SCHWELLE_PP

    # 5. Bericht
    heute = datetime.now()
    bericht = PROJEKT_WURZEL / "docs" / "berichte" / f"{heute:%Y-%m-%d}_abspaltungen_s2_yahoo.md"
    treffer["wirkung_a"] = -treffer["gewicht_a"] * treffer["rendite"] * 100
    treffer["wirkung_i"] = -treffer["gewicht_i"] * treffer["rendite"] * 100
    text = [
        "# Abspaltungen S2: Yahoo-Reihen bis 2024 ohne Abspaltungs-Ereignis (L4)", "",
        f"Erstellt {heute:%d.%m.%Y %H:%M} mit `tools/abspaltungen_s2_yahoo.py`. Kriterien vor dem Lauf festgelegt (docs/ABSPALTUNGEN.md, "
        "Festlegung 3, Jakob 07.12.2026); nur lesend, **nichts korrigiert**. Basis Backtest A: "
        f"`{BASIS}`; Index-Nachbau mit Marktwert-Korrektur und Rohkursen (c3), Abnahmezeitraum {i_von.date()}–{i_bis.date()}. "
        "Daten und SEC-Einreichungen bis 31.12.2024 (Tresor zu); Netz nur sec.gov.", "",
        f"## Ergebnis: {'Wirkung unter der Schwelle (beide < 0,05 Pp.)' if ok else 'Schwelle verfehlt'}", "",
        "| Messgröße | ohne | Treffertage neutralisiert | Differenz | Schwelle | eingehalten |", "| --- | --- | --- | --- | --- | --- |",
        f"| Backtest A, CAGR nach Kosten vor Steuern {werte.index[0].date()}–{werte.index[-1].date()} | {cagr_a_alt:.4%} | {cagr_a_neu:.4%} | "
        f"{d_a:+.4f} Pp. | < 0,05 Pp. | {'ja' if abs(d_a) < SCHWELLE_PP else 'NEIN'} |",
        f"| Index-Nachbau, annualisiert {i_von.date()}–{i_bis.date()} | {c_i_alt:.4%} | {c_i_neu:.4%} | {d_i:+.4f} Pp. | < 0,05 Pp. | "
        f"{'ja' if abs(d_i) < SCHWELLE_PP else 'NEIN'} |", "",
        f"Zur Information (keine Änderung der Kriterien): nur Treffer mit „spin-off“/„spinoff“ im 8-K oder einem Form 10 "
        f"({len(eng)} Tage): Backtest A {d_a_eng:+.4f} Pp., Index-Nachbau {d_i_eng:+.4f} Pp.", "",
        "Näherung wie c1: Backtest A ohne Neusimulation (Gewicht zum Vortag × Tagesverlust, ohne Kosten-, Steuer- und "
        "Rebalancing-Wirkung); Index-Nachbau neu gebaut mit unveränderten Gewichten, nur die Rendite der Treffertage auf 0.", "",
        "## Zahlen", "",
        f"- Firmen mit Yahoo-Tagen im Bestand A oder im Nachbau und mindestens einem Tag ≤ −3 %: {len(firmen)}",
        f"- Kandidatentage ≤ −5 % ohne Split-Ereignis: {(kand['rendite'] <= SCHWELLE).sum()} (davon Bestand A {(kand['in_a'] & (kand['rendite'] <= SCHWELLE)).sum()}, "
        f"Nachbau {(kand['in_index'] & (kand['rendite'] <= SCHWELLE)).sum()})",
        f"- **Treffer** (≤ −5 % mit 8-K oder Form 10 im Fenster ±{FENSTER_TAGE} Handelstage): {len(treffer)} Tage, {treffer['cik'].nunique()} Firmen; "
        f"davon mit „spin-off“/„spinoff“: {int(treffer['spin'].sum())}, mit Form 10: {int((treffer['b10'].str.len() > 0).sum())}, "
        f"nur „distribution“: {int((~treffer['spin'] & (treffer['b10'].str.len() == 0)).sum())}",
        f"- **Nur gezählt** (−3 % bis −5 % mit Abspaltungs-8-K im Fenster): {len(gezaehlt)} Tage, {gezaehlt['cik'].nunique()} Firmen "
        f"(davon mit „spin-off“/„spinoff“: {int(gezaehlt['spin'].sum())})", "",
        f"- Form 10 im Fenster eines Tages ≤ −5 % (ein Name der Mutter als Phrase): {form10_stat[0]} Dokumente geprüft, davon "
        f"bestätigt (Mutter als Verteilerin an ihre Aktionäre genannt): {form10_stat[1]}, nicht ladbar: {form10_stat[2]}", "",
        "## Vollständigkeit des EFTS-Vorfilters", "",
        f"Stichprobe: {len(vg)} 8-K aus Fenstern von Kandidatentagen ≤ −5 % (60 zufällige Firmen, Startwert {STARTWERT}), Volltext "
        f"wie c1 gegen Regex `{REGEX.pattern}`: Regex-Treffer {int(vg['regex'].sum())}, davon von EFTS gefunden "
        f"{int((vg['regex'] & vg['efts']).sum())}; **verfehlt {len(fn)}**" + (f" ({', '.join(fn['accn'])})" if len(fn) else "")
        + f"; EFTS ohne Regex-Treffer {int((vg['efts'] & ~vg['regex']).sum())}.", "",
        "Bekannte Abspaltungen (8-K, c1 Teil a):", ""] + [f"- {p}" for p in probe_text] + [
        "", "Erster Lauf am 08.12.2026 um 10:14 verworfen (Werkzeugfehler, nicht Kriterium): Die Formularliste „8-K,8-K/A“ lieferte "
        "bei EFTS 0 Treffer (Stichprobe 1 von 65 gefunden, keine bekannte Abspaltung), und Form 10 zählte schon bei bloßer "
        "Nennung des Namens. Zweiter Lauf um 11:57 verworfen (Werkzeugfehler): Form 10 zählte, wenn der Name der Mutter "
        "irgendwo nahe „separation“ stand, auch im Lebenslauf eines Direktors (COP bei Carrier/Otis, MU bei Veoneer) oder als "
        "Gattungswort („target“ bei TGT); jetzt nur, wenn die Mutter als Verteilerin an ihre Aktionäre genannt ist. "
        "Dritter Lauf um 12:18 verworfen (Werkzeugfehler): Die früheren SEC-Namen fielen wegen eines Importfehlers aus "
        "(548 Abruffehler), Form 10 nur unter dem heutigen Namen gesucht. Vierter Lauf um 12:29 abgebrochen (Speicher des "
        "Rechners knapp, kein Werkzeugfehler); danach Form-10-Dokumente je Firma der Reihe nach geprüft. "
        "Kriterien, Schwelle und Kandidatentage unverändert."]
    text += stufe2_abschnitt(treffer, firmen)
    spin = treffer[treffer["spin"] | (treffer["b10"].str.len() > 0)].sort_values(["wirkung_a", "wirkung_i"], ascending=False)
    text += ["", f"## Treffer mit „spin-off“/„spinoff“ oder Form 10 ({len(spin)})", "",
             "| Firma (CIK) | Tag | Rendite | Beleg | Wirkung Backtest A (Gewicht) | Wirkung Nachbau (Gewicht) |", "| --- | --- | --- | --- | --- | --- |"]

    def zeile(z):
        f = firmen[z.cik]
        beleg = "; ".join((z.b8[:2] + z.b10[:2])) + (f" (+{len(z.b8) + len(z.b10) - 4})" if len(z.b8) + len(z.b10) > 4 else "")
        return (f"| {f['ticker']} ({z.cik}) | {z.tag.date()} | {z.rendite:+.1%} | {beleg} | "
                + (f"{z.wirkung_a:+.3f} Pp. ({z.gewicht_a:.1%})" if z.in_a else "–") + " | "
                + (f"{z.wirkung_i:+.4f} Pp. ({z.gewicht_i:.2%})" if z.in_index else "–") + " |")

    text += [zeile(z) for z in spin.itertuples()]
    rest = treffer[~(treffer["spin"] | (treffer["b10"].str.len() > 0))].sort_values(["wirkung_a", "wirkung_i"], ascending=False)
    text += ["", f"## Treffer nur mit „distribution“ ({len(rest)})", "",
             "| Firma (CIK) | Tag | Rendite | Beleg | Wirkung Backtest A (Gewicht) | Wirkung Nachbau (Gewicht) |", "| --- | --- | --- | --- | --- | --- |"]
    text += [zeile(z) for z in rest.itertuples()]
    text += ["", f"## Abruffehler ({len(ABRUFFEHLER)})", ""] + [f"- {x}" for x in ABRUFFEHLER]
    bericht.write_text("\n".join(text) + "\n", encoding="utf-8")
    kand.to_pickle(PROJEKT_WURZEL / "daten" / "cache" / "sec" / "efts_s2_kandidaten.pkl")
    print("\n".join(text[:40]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
