r"""SEC-Lücke A2, Abnahme C3–C5 (Umsetzungsplan Schritt 6, Jakob 01.12.2026, mit Nachtrag 17.12.2026; docs/BETRIEB.md,
Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“, „Abnahme konkret“).

Aufruf:  .venv\Scripts\python tools\sec_ergaenzung_c3_c5.py
Ergebnis: docs/berichte/<Datum>_sec_luecke_c3_c5.md

Ablauf (Kriterien vor dem Lauf festgelegt, nach dem Lauf nicht geändert):
1. **C4 vorher:** SHA-256 aller Dateien in `sec`, `sec_erstmeldungen`, `sec_aktienfakten*` und
   `universum/sic_historie.parquet`, im Entwicklungs-Cache `daten/cache` und im Betriebs-Cache `daten/betrieb/cache`.
   Dazu Größe und Änderungszeit aller Dateien unter `daten/` außerhalb von `daten/betrieb/probe` (Zusatz).
2. **C5 Erkennung** über alle CIKs des Samstagslaufs (`ciks_betrieb`, Betriebsuniversum heute), Kandidatenregel
   `erkenne_kandidaten` mit den accn aller CIKs der Firma, Lauftag heute, nur aus dem Cache (Zusatzseiten der
   submissions nur aus dem Cache, fehlende werden gemeldet). Kriterien:
   - (a) die 25 A2-Fälle sind enthalten: die 10-Qs der 13 Versorger mit Periode 30.06.2026 und 30.09.2026, ohne das
     PG&E-10-Q Juli (von der SEC nachgeliefert, Nachtrag Jakob 17.12.2026);
   - (b) keine Kandidaten-accn steht in den companyfacts einer CIK der Firma (automatisch);
   - (c) weitere Funde getrennt und einzeln erklärt (A8): Berichtigung, gemeinsame Einreichung (Mitanmelder laut Instanz),
     Einzellücke ohne Mitanmelder; Finanzwert (SIC 6000–6999) und Nicht-Mitglied gesondert vermerkt.
3. **Ergänzung in der Probe-Schicht** `daten/betrieb/probe/sec_c3_c5` für alle Kandidaten (`ergaenze_cik`, P1/P2, dann
   `tabellen_neu_bauen`). Vorbedingung für C3: Für jede ergänzte CIK ist die Erstmeldungstabelle des Betriebs gleich der
   Tabelle, die der heutige Code ohne Ergänzung aus denselben companyfacts baut (`vorbedingung_gleich`; `verfuegbar_ab`
   auf Sekunden normalisiert, Entscheidung Jakob 17.12.2026).
4. **C3 Bewertung:** `tools/bewertung_vergleich.py --sec-betrieb` (ohne Ergänzung) und `--sec-betrieb --ergaenzung-aus
   <Schicht>` (mit), versiegelt, am Stichtag der Referenz. Kriterium: Alle Firmen ohne ergänzte Einreichung sind identisch
   (Zeilen der Bewertung exakt gleich, Ranglisten A und B aus der jeweiligen Bewertung nachgerechnet, Symbole und Meldungen
   gleich). Firmen mit Ergänzung stehen einzeln mit accn und geänderten Kennzahlen im Bericht. Handrechnung DTE:
   Aktienzahl × Kurs → Marktwert → ein Multiple.
5. **C4 nachher:** dieselben SHA-Listen; Kriterium 0 geänderte, neue oder fehlende Dateien.
7. **Präzisierung P2 (Jakob 17.12.2026, immer):** `ergaenze_cik` bekommt die Schlüssel aller CIKs der Firma
   (`schluessel_der_firma`) und schreibt nur Fakten, deren Schlüssel dort fehlt.
8. **Vollständigkeit (Jakob 17.12.2026, vor dem Lauf festgelegt):** Jede Nicht-Finanzfirma des Universums (Firmen der
   Bewertung laut `symbole`, SIC aus den submissions außerhalb 6000–6999) steht in der Bewertung und hat Werte für `ep`,
   `ebit_ev`, `marktwert_usd` und `piotroski_filter`; ohne und mit Ergänzung ausgewiesen, Clorox (21076) gesondert.
6. **Zusatz (Jakob 17.12.2026):** Kommt das PG&E-10-Q Juli (`0001004980-26-000048`) vollständig über den normalen
   companyfacts-Weg an? Vergleich wie C1 in beide Richtungen (companyfacts gegen Leser der Instanz, genutzte Begriffe) und
   Prüfung, dass die Erstmeldungstabelle des Betriebs die accn führt. Falls nicht: laute Meldung im Bericht.

Netz nur für das SEC-Archiv (`index.json`, Instanzen); alles andere aus dem Cache. Geschrieben wird nur in die Schicht
(Instanzen, Ergänzung, neu gebaute Tabellen) und von `bewertung_vergleich.py` in dessen Probe-Ordner.
"""
from __future__ import annotations

import hashlib
import importlib.util
import pickle
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

DATEN = PROJEKT_WURZEL / "daten"
SCHICHT = DATEN / "betrieb" / "probe" / "sec_c3_c5"
REITS_UND_EXXON = {910606, 920522, 879101, 912595, 34903, 34088}
PERIODEN = ("2026-06-30", "2026-09-30")
NACHGELIEFERT = {(1004980, "2026-06-30")}          # Nachtrag Jakob 17.12.2026: PG&E Juli unter eigener CIK
PGE, PGE_ACCN = 1004980, "0001004980-26-000048"
DTE = 936340
CLOROX = 21076
C4_BEREICHE = ("sec", "sec_erstmeldungen", "sec_aktienfakten", "sec_aktienfakten_quartale", "universum/sic_historie.parquet")
BV_ORDNER = DATEN / "betrieb" / "probe" / "bewertung_referenz"


def _werkzeug(name: str):
    spec = importlib.util.spec_from_file_location(f"werkzeug_{name}", PROJEKT_WURZEL / "tools" / f"{name}.py")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


# --- C4 -------------------------------------------------------------------------------------------------------------
def sha_liste(wurzeln, bereiche=C4_BEREICHE) -> dict[str, str]:
    """SHA-256 je Datei (Pfad relativ zu `daten/`) in den `bereiche` unter jeder Wurzel."""
    aus = {}
    for wurzel in wurzeln:
        for b in bereiche:
            p = Path(wurzel) / b
            dateien = [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file()) if p.exists() else []
            for d in dateien:
                aus[d.relative_to(DATEN).as_posix()] = hashlib.sha256(d.read_bytes()).hexdigest()
    return aus


def stand_ausserhalb(daten: Path = DATEN, ausnahme: Path = DATEN / "betrieb" / "probe") -> dict[str, tuple]:
    """(Größe, Änderungszeit) aller Dateien unter `daten` außerhalb von `ausnahme` (Zusatz zu C4)."""
    aus = {}
    for d in daten.rglob("*"):
        if d.is_file() and ausnahme not in d.parents:
            st = d.stat()
            aus[d.relative_to(daten).as_posix()] = (st.st_size, st.st_mtime_ns)
    return aus


def unterschied(vorher: dict, nachher: dict) -> list[str]:
    aus = [f"geändert: {k}" for k in sorted(set(vorher) & set(nachher)) if vorher[k] != nachher[k]]
    aus += [f"neu: {k}" for k in sorted(set(nachher) - set(vorher))]
    aus += [f"fehlt: {k}" for k in sorted(set(vorher) - set(nachher))]
    return aus


# --- C5 -------------------------------------------------------------------------------------------------------------
def a2_faelle(subs_je_cik: dict[int, dict], versorger) -> tuple[list[tuple], list[str]]:
    """Die A2-Fälle: je Versorger die 10-Qs (Originalformular) mit Periode 30.06. und 30.09.2026, ohne NACHGELIEFERT.
    Gibt ([(cik, periode, accn)], Hinweise) zurück; fehlt ein 10-Q in den submissions, steht das in den Hinweisen."""
    faelle, hinweise = [], []
    for cik in sorted(versorger):
        r = (subs_je_cik.get(cik) or {}).get("filings", {}).get("recent", {})
        t = pd.DataFrame({s: r.get(s, []) for s in ("accessionNumber", "form", "reportDate", "filingDate")})
        for periode in PERIODEN:
            if (cik, periode) in NACHGELIEFERT:
                continue
            z = t[(t["form"] == "10-Q") & (t["reportDate"] == periode)].sort_values("filingDate")
            if z.empty:
                hinweise.append(f"CIK {cik}: kein 10-Q mit Periode {periode} in den submissions")
            else:
                faelle.append((cik, periode, z["accessionNumber"].iloc[0]))
    return faelle, hinweise


def erklaerung(kandidat, vorpruefung: dict | None, *, sic, mitglied: bool) -> str:
    """Erklärung eines weiteren Fundes (A8) aus Formular, Instanz und Stammdaten."""
    if kandidat.form.endswith("/A"):
        art = "Berichtigung"
    elif vorpruefung is None:
        art = "Instanz nicht gelesen"
    elif vorpruefung.get("mitanmelder"):
        mit = sorted({str(int(c)) for c, _ in vorpruefung["mitanmelder"] if str(c).strip().isdigit()})
        art = f"gemeinsame Einreichung (A2-Mechanismus), Mitanmelder laut Instanz: {', '.join(mit) or '?'}"
    else:
        art = "Einzellücke ohne Mitanmelder, Ursache unbekannt"
    zusatz = []
    if sic is not None and 6000 <= int(sic) <= 6999:
        zusatz.append(f"Finanzwert (SIC {int(sic)}), nicht in der Bewertung")
    if not mitglied:
        zusatz.append("CIK nicht Mitglied heute (Vorgänger oder Mitanmelder)")
    return art + ("; " + "; ".join(zusatz) if zusatz else "")


# --- C3 -------------------------------------------------------------------------------------------------------------
def vorbedingung_gleich(alt: pd.DataFrame | None, neu: pd.DataFrame | None) -> bool:
    """Vorbedingung C3: Erstmeldungstabelle des Betriebs (`alt`, aus Parquet) gleich dem Neubau ohne Ergänzung (`neu`).
    Exakt in Form, Spalten, Datentypen und Werten; einzig `verfuegbar_ab` wird vorher auf Sekunden normalisiert
    (Entscheidung Jakob 17.12.2026: Parquet liefert `datetime64[ms]`, der Neubau `datetime64[s]`, die Werte sind Tage)."""
    if alt is None or neu is None:
        return False
    a, n = alt.reset_index(drop=True), neu.reset_index(drop=True)
    if list(a.columns) != list(n.columns):
        return False
    if "verfuegbar_ab" in a.columns:
        a = a.assign(verfuegbar_ab=a["verfuegbar_ab"].astype("datetime64[s]"))
        n = n.assign(verfuegbar_ab=n["verfuegbar_ab"].astype("datetime64[s]"))
    return bool((a.dtypes == n.dtypes).all() and a.equals(n))


def c3_vergleich(ohne: dict, mit: dict, firmen_mit_ergaenzung: set, rangliste=None) -> dict:
    """Vergleich der Bewertung ohne und mit Ergänzung (Kriterium C3, Moduldoku). Rückgabe: abweichungen (Liste, leer =
    bestanden), geaendert (DataFrame je Firma mit Ergänzung: art, spalten)."""
    bv = _werkzeug("bewertung_vergleich")
    if rangliste is None:
        from tradingbot.engines.fundamental.aktuell import rangliste
    ob, mb = ohne["bewertung"], mit["bewertung"]
    firmen = bv.firmen_abweichend(ob, mb)
    abw = [f"Firma ohne Ergänzung abweichend: {z.symbol or z.firma} {z.art}" + (f" ({', '.join(z.spalten)})" if z.spalten else "")
           for z in firmen.itertuples() if z.firma not in firmen_mit_ergaenzung]
    rest_o = ob[~ob["firma"].isin(firmen_mit_ergaenzung)].reset_index(drop=True)
    rest_m = mb[~mb["firma"].isin(firmen_mit_ergaenzung)].reset_index(drop=True)
    abw += bv.unterschiede(rest_o, rest_m, "bewertung ohne Firmen mit Ergänzung")
    for v in ("A", "B"):
        abw += bv.unterschiede(rangliste(ob, v), ohne[f"rangliste_{v}"], f"rangliste_{v} ohne Ergänzung nachgerechnet")
        abw += bv.unterschiede(rangliste(mb, v), mit[f"rangliste_{v}"], f"rangliste_{v} mit Ergänzung nachgerechnet")
    sym_o = {k: v for k, v in ohne["symbole"].items() if k not in firmen_mit_ergaenzung}
    sym_m = {k: v for k, v in mit["symbole"].items() if k not in firmen_mit_ergaenzung}
    if sym_o != sym_m:
        abw.append("Symbol je Firma (ohne Firmen mit Ergänzung) verschieden")
    if list(ohne["meldungen"]) != list(mit["meldungen"]):
        abw.append(f"Meldungen verschieden: {ohne['meldungen']} gegen {mit['meldungen']}")
    geaendert = firmen[firmen["firma"].isin(firmen_mit_ergaenzung)].reset_index(drop=True)
    return {"abweichungen": abw, "geaendert": geaendert}


VOLL_SPALTEN = ("ep", "ebit_ev", "marktwert_usd", "piotroski_filter")


def vollstaendigkeit(ergebnis: dict, sic_je: dict) -> list[tuple]:
    """Nicht-Finanzfirmen ohne vollständige Bewertung (Definition Moduldoku, Punkt 8): [(Firma, Symbol, Grund)].
    SIC unbekannt zählt als Nicht-Finanzfirma (vorsichtig)."""
    b = ergebnis["bewertung"].set_index("firma")
    aus = []
    for firma, symbol in sorted(ergebnis["symbole"].items(), key=lambda x: str(x[1])):
        sic = sic_je.get(firma)
        if sic is not None and 6000 <= int(sic) <= 6999:
            continue
        if firma not in b.index:
            aus.append((firma, symbol, "nicht in der Bewertung"))
            continue
        leer = [s for s in VOLL_SPALTEN if pd.isna(b.at[firma, s])]
        if leer:
            aus.append((firma, symbol, "ohne Wert: " + ", ".join(leer)))
    return aus


def _bv_lauf(*argumente) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(PROJEKT_WURZEL / "tools" / "bewertung_vergleich.py"), "--sec-betrieb", *argumente],
                       cwd=PROJEKT_WURZEL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout + r.stderr).strip()


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(PROJEKT_WURZEL / ".env")
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import secergaenzung as se
    from tradingbot.betrieb.secaktualisierung import ciks_betrieb, einreichungen_aus_submissions
    from tradingbot.betrieb.seccache import betriebs_secwurzel
    from tradingbot.daten.abruf import DatenFehler
    from tradingbot.daten.cache import ParquetCache
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import SecClient, cik10, erstmeldungen, fakten_tabelle
    from tradingbot.daten.xbrl_instanz import fakten_aus_instanz, genutzte_begriffe, vorpruefung
    from tradingbot.konfiguration import lade_konfiguration

    c1 = _werkzeug("sec_ergaenzung_c1")
    heute = pd.Timestamp.today().normalize()
    begriffe = genutzte_begriffe(lade_konfiguration("fundamental"))
    bekannt = {int(c): n for c, n in lade_konfiguration("betrieb")["sec_meldungen"]["bekannt"].items()}
    versorger = {c: n for c, n in bekannt.items() if c not in REITS_UND_EXXON}
    wurzeln = (DATEN / "cache", DATEN / "betrieb" / "cache")
    print("C4 vorher …", flush=True)
    sha_vorher, stand_vorher = sha_liste(wurzeln), stand_ausserhalb()
    b: dict = {"heute": heute, "meldungen": []}

    with betriebsmodus("Probe: SEC-Lücke A2, Abnahme C3–C5 (Schicht daten/betrieb/probe/sec_c3_c5)"), \
            probe_schicht(SCHICHT, leeren=True):
        wurzel = betriebs_secwurzel()
        if (wurzel / "ergaenzung").exists():
            print("ABBRUCH – im echten Betriebs-Cache liegt schon eine Ergänzung")
            return 2
        # Schritt 9 (17.12.2026): die gemischte Sicht braucht die Freischaltung – hier nur in der Schicht, wie zur Abnahme
        se.sicht_schreiben({"scharf": True, "grund": "Abnahmewerkzeug C3–C5, nur Probe-Schicht"})
        client = SecClient(cache_wurzel=wurzel, sitzung=c1.NurArchiv())
        universum, _ = ParquetCache(wurzel.parent).lesen("universum", "sp500")
        firmen = se.ciks_der_firmen(universum, heute)
        ciks = ciks_betrieb(universum, heute)
        mitglieder = {int(c) for c in __import__("tradingbot.daten.universum", fromlist=["x"]).mitglieder_am(universum, heute)["cik"].dropna()}

        def seite(name):
            daten, _ = client._cache_lesen(wurzel / "submissions" / f"{name}.gz")
            if daten is None:
                raise DatenFehler("nicht im Cache")
            return daten

        # 2. C5 Erkennung
        print(f"C5 Erkennung über {len(ciks)} CIKs …", flush=True)
        subs_je, kandidaten, ohne_subs, seiten_fehlen, vor_grenze, wartefrist, eigene = {}, {}, [], [], 0, 0, {}
        for cik in ciks:
            subs, _ = client._cache_lesen(wurzel / "submissions" / f"CIK{cik10(cik)}.json.gz")
            if subs is None:
                ohne_subs.append(cik)
                continue
            subs_je[cik] = subs
            eigene[cik] = se.accn_der_firma(firmen.get(cik, {cik}), client)
            erk = se.erkenne_kandidaten(cik, subs, eigene[cik], heute, seite_laden=seite)
            seiten_fehlen += [f"{cik}: {s}" for s in erk.seiten_fehlen]
            vor_grenze += len(erk.vor_untergrenze)
            wartefrist += len(erk.in_wartefrist)
            if erk.kandidaten:
                kandidaten[cik] = erk.kandidaten
        alle = {(k.cik, k.accn): k for ks in kandidaten.values() for k in ks}
        faelle, hinweise_a2 = a2_faelle(subs_je, versorger)
        a2_fehlen = [f for f in faelle if (f[0], f[2]) not in alle]
        in_eigenen = [f"{k.cik} {k.accn}" for k in alle.values() if k.accn in eigene[k.cik]]

        # 3. Ergänzung in der Schicht
        print(f"Ergänzung: {len(alle)} Kandidaten bei {len(kandidaten)} CIKs …", flush=True)
        ergebnis_je_cik, vorpruef = {}, {}
        for cik, ks in kandidaten.items():
            roh, abgerufen = client.companyfacts_aus_cache(cik)
            einreichung = einreichungen_aus_submissions(subs_je[cik], seite)
            try:
                e = se.ergaenze_cik(cik, ks, client=client, roh=roh, abgerufen=abgerufen, einreichung=einreichung,
                                    begriffe=begriffe, vorhanden=se.schluessel_der_firma(firmen.get(cik, {cik}), client))
            except DatenFehler as f:
                e = {"ergaenzung": "Fehler", "ergaenzt": [], "meldungen": [str(f)], "text": str(f)}
            ergebnis_je_cik[cik] = e
            for k in ks:
                gelesen = se.instanz_lesen(k.accn)
                vorpruef[(cik, k.accn)] = vorpruefung(gelesen[0], cik) if gelesen else None
            if e["ergaenzung"] == se.UEBERNOMMEN:
                tabelle_alt, _ = ParquetCache(wurzel.parent).lesen("sec_erstmeldungen", cik10(cik))
                neu_ohne = erstmeldungen(fakten_tabelle(roh)) if roh is not None else None
                if not vorbedingung_gleich(tabelle_alt, neu_ohne):
                    b["meldungen"].append(f"Vorbedingung C3: CIK {cik} – Erstmeldungstabelle des Betriebs ≠ Neubau ohne Ergänzung")
                se.tabellen_neu_bauen(cik, client)
        ergaenzt = {(cik, a) for cik, e in ergebnis_je_cik.items() for a in e["ergaenzt"]}

        # 6. Zusatz PG&E
        roh_pge, ab_pge = client.companyfacts_aus_cache(PGE)
        cf = fakten_tabelle(roh_pge)
        cf = cf[(cf["taxonomie"] + ":" + cf["konzept"]).isin(begriffe) & (cf["accn"] == PGE_ACCN)]
        r = subs_je[PGE]["filings"]["recent"]
        i = r["accessionNumber"].index(PGE_ACCN)
        k = se.Kandidat(cik=PGE, accn=PGE_ACCN, form=r["form"][i], filed=r["filingDate"][i], berichtsdatum=r["reportDate"][i],
                        primaerdokument=r["primaryDocument"][i])
        se.instanz_holen(client, k)
        inst = fakten_aus_instanz(se.instanz_lesen(PGE_ACCN)[0], PGE, begriffe, filed=pd.Timestamp(k.filed), form=k.form, accn=PGE_ACCN)
        erst_pge, _ = ParquetCache(wurzel.parent).lesen("sec_erstmeldungen", cik10(PGE))
        b["pge"] = {"vergleich": c1.vergleiche(cf, inst.fakten), "abgerufen": ab_pge, "filed": k.filed,
                    "in_erstmeldungen": int((erst_pge["accn"] == PGE_ACCN).sum()) if erst_pge is not None else 0,
                    "vorpruefung": inst.vorpruefung.get("bestanden")}
        sic_je = {cik: (subs_je.get(cik) or {}).get("sic") for cik in set(subs_je)}
        sic_je = {c: int(s) if str(s or "").isdigit() else None for c, s in sic_je.items()}

    # 4. C3
    print("C3: Bewertung ohne Ergänzung …", flush=True)
    rc_ohne, text_ohne = _bv_lauf()
    print("C3: Bewertung mit Ergänzung …", flush=True)
    rc_mit, text_mit = _bv_lauf("--ergaenzung-aus", str(SCHICHT))
    c3 = None
    if rc_ohne == 0 and rc_mit == 0:
        ohne = pickle.loads((BV_ORDNER / "vergleich_sec_betrieb.pkl").read_bytes())["ergebnis"]
        mit = pickle.loads((BV_ORDNER / "vergleich_sec_betrieb_ergaenzung.pkl").read_bytes())["ergebnis"]
        erg_ciks = {c for c, _ in ergaenzt}
        firmen_mit = {f for f in mit["bewertung"]["firma"] if ({f} | set(firmen.get(f, {f}))) & erg_ciks}
        firmen_mit |= {f for f in ohne["bewertung"]["firma"] if ({f} | set(firmen.get(f, {f}))) & erg_ciks}
        c3 = c3_vergleich(ohne, mit, firmen_mit)
        c3["ohne"], c3["mit"], c3["firmen_mit"] = ohne["bewertung"], mit["bewertung"], firmen_mit
        c3["voll_ohne"], c3["voll_mit"] = vollstaendigkeit(ohne, sic_je), vollstaendigkeit(mit, sic_je)
    else:
        b["meldungen"].append("C3: bewertung_vergleich nicht durchgelaufen")

    # 5. C4 nachher
    print("C4 nachher …", flush=True)
    c4 = unterschied(sha_vorher, sha_liste(wurzeln))
    ausserhalb = unterschied(stand_vorher, stand_ausserhalb())
    b.update(c3=c3, c4=c4, c4_dateien=len(sha_vorher), ausserhalb=ausserhalb, rc=(rc_ohne, rc_mit), bv_text=(text_ohne, text_mit),
             c5={"ciks": len(ciks), "ohne_subs": ohne_subs, "seiten_fehlen": seiten_fehlen, "vor_grenze": vor_grenze,
                 "wartefrist": wartefrist, "alle": alle, "faelle": faelle, "hinweise_a2": hinweise_a2, "a2_fehlen": a2_fehlen,
                 "in_eigenen": in_eigenen, "vorpruef": vorpruef, "sic": sic_je, "mitglieder": mitglieder},
             ergebnis_je_cik=ergebnis_je_cik, ergaenzt=ergaenzt, versorger=versorger, bekannt=bekannt)
    datei = PROJEKT_WURZEL / "docs" / "berichte" / f"{heute.date()}_sec_luecke_c3_c5.md"
    datei.write_text(bericht(b), encoding="utf-8")
    print(f"Bericht: {datei}")
    return 0


def _z(w) -> str:
    if w is None or (isinstance(w, float) and pd.isna(w)):
        return "–"
    if isinstance(w, pd.Timestamp):
        return str(w.date())
    if not isinstance(w, (int, float)):
        return str(w)
    w = float(w)
    return f"{w:,.0f}".replace(",", ".") if abs(w) >= 1000 else f"{w:.6g}"


def bericht(b: dict) -> str:
    c5, c3, pge = b["c5"], b["c3"], b["pge"]
    a2_accn = {(c, a) for c, _, a in c5["faelle"]}
    c5_ok = len(c5["faelle"]) == 25 and not c5["a2_fehlen"] and not c5["in_eigenen"] and not c5["hinweise_a2"]
    c4_ok = not b["c4"]
    c3_ok = c3 is not None and not c3["abweichungen"] and not b["meldungen"]
    v = pge["vergleich"]
    pge_ok = v["cf"] > 0 and not v["abweichungen"] and pge["in_erstmeldungen"] > 0 and pge["vorpruefung"]
    zl = ["# SEC-Lücke A2: Abnahme C3–C5", "",
          f"Erstellt {datetime.now():%d.%m.%Y %H:%M} mit `tools/sec_ergaenzung_c3_c5.py` (Umsetzungsplan Schritt 6, docs/BETRIEB.md, "
          "mit Nachtrag 17.12.2026). Ergänzung nur in der Schicht `daten/betrieb/probe/sec_c3_c5`; Netz nur SEC-Archiv.", "",
          "## Ergebnis je Kriterium", "",
          f"- **C3 Bewertung:** {'bestanden' if c3_ok else 'NICHT bestanden'}"
          + (f" – {len(c3['firmen_mit'])} Firmen mit Ergänzung, davon {len(c3['geaendert'])} mit geänderter Bewertung; "
             f"alle übrigen identisch" if c3_ok else ""),
          f"- **C4 Trennung:** {'bestanden' if c4_ok else 'NICHT bestanden'} – {b['c4_dateien']} Dateien (SHA-256) in "
          f"{', '.join(C4_BEREICHE)} unter `daten/cache` und `daten/betrieb/cache`, {len(b['c4'])} geändert/neu/fehlend",
          f"- **C5 Erkennung:** {'bestanden' if c5_ok else 'NICHT bestanden'} – {len(c5['faelle'])} A2-Fälle festgelegt, "
          f"{len(c5['faelle']) - len(c5['a2_fehlen'])} davon erkannt; {len(c5['in_eigenen'])} Kandidaten in eigenen companyfacts; "
          f"{len(c5['alle']) - len(a2_accn & set(c5['alle']))} weitere Funde einzeln erklärt",
          f"- **Zusatz PG&E-10-Q Juli über companyfacts:** {'vollständig' if pge_ok else 'NICHT VOLLSTÄNDIG – laut gemeldet'} – "
          f"companyfacts {v['cf']} Zeilen, Leser {v['leser']}, gleich {v['gleich']}, Abweichungen {len(v['abweichungen'])}; "
          f"Erstmeldungstabelle des Betriebs: {pge['in_erstmeldungen']} Zeilen der accn (companyfacts abgerufen {pge['abgerufen']:%d.%m.%Y})",
          ]
    for m in b["meldungen"]:
        zl.append(f"- **Meldung:** {m}")
    # C5
    zl += ["", "## C5 Erkennung", "",
           f"{c5['ciks']} CIKs des Samstagslaufs, {len(c5['alle'])} Kandidaten; {c5['vor_grenze']} vor der Untergrenze nur gezählt, "
           f"{c5['wartefrist']} in der Wartefrist; ohne submissions im Cache: {c5['ohne_subs'] or 'keine'}; fehlende Zusatzseiten: "
           f"{c5['seiten_fehlen'] or 'keine'}.", "",
           "### A2-Fälle (13 Versorger × Juli/Oktober, ohne PG&E Juli)", "",
           "| Firma | Periode | accn | erkannt | ergänzt |", "| --- | --- | --- | --- | --- |"]
    for cik, periode, accn in c5["faelle"]:
        zl.append(f"| {b['versorger'].get(cik, cik)} | {periode} | {accn} | {'ja' if (cik, accn) in c5['alle'] else 'NEIN'} | "
                  f"{'ja' if (cik, accn) in b['ergaenzt'] else 'nein'} |")
    for h in c5["hinweise_a2"]:
        zl.append(f"- Hinweis: {h}")
    zl += ["", "### Weitere Funde (A8, einzeln)", "", "| CIK | Name laut Gruppe | Form | filed | accn | Erklärung | ergänzt |",
           "| --- | --- | --- | --- | --- | --- | --- |"]
    for (cik, accn), k in sorted(c5["alle"].items(), key=lambda x: (x[1].filed, x[0])):
        if (cik, accn) in a2_accn:
            continue
        e = erklaerung(k, c5["vorpruef"].get((cik, accn)), sic=c5["sic"].get(cik), mitglied=cik in c5["mitglieder"])
        zl.append(f"| {cik} | {b['bekannt'].get(cik, '')} | {k.form} | {k.filed} | {accn} | {e} | "
                  f"{'ja' if (cik, accn) in b['ergaenzt'] else 'nein'} |")
    if c5["in_eigenen"]:
        zl += ["", "Kandidaten, deren accn in eigenen companyfacts steht (Fehler): " + ", ".join(c5["in_eigenen"])]
    # Ergänzung
    zl += ["", "## Ergänzung je CIK (Probe-Schicht)", "", "| CIK | Ergebnis | ergänzt | Text |", "| --- | --- | --- | --- |"]
    for cik, e in sorted(b["ergebnis_je_cik"].items()):
        zl.append(f"| {cik} | {e['ergaenzung']} | {len(e['ergaenzt'])} | {e['text'][:160]} |")
    meld = [(cik, m) for cik, e in b["ergebnis_je_cik"].items() for m in e.get("meldungen", [])]
    if meld:
        zl += ["", "Meldungen der Ergänzung:", ""] + [f"- {c}: {m}" for c, m in meld]
    # C3
    zl += ["", "## C3 Bewertung (Stichtag der Referenz, versiegelt)", ""]
    if c3 is None:
        zl += ["Nicht gelaufen. Ausgabe ohne/mit:", "", "```", b["bv_text"][0][-3000:], "---", b["bv_text"][1][-3000:], "```"]
    else:
        for a in c3["abweichungen"]:
            zl.append(f"- **Abweichung:** {a}")
        zl += ["| Firma | Symbol | ergänzte accn | Art | geänderte Spalten |", "| --- | --- | --- | --- | --- |"]
        geaendert = {z.firma: z for z in c3["geaendert"].itertuples()}
        sym = dict(zip(c3["mit"]["firma"], c3["mit"]["symbol"]))
        for f in sorted(c3["firmen_mit"], key=str):
            accn = sorted(a for c, a in b["ergaenzt"] if c == f)
            z = geaendert.get(f)
            zl.append(f"| {f} | {sym.get(f, '')} | {', '.join(accn) or '(über andere CIK der Firma)'} | "
                      f"{z.art if z is not None else 'unverändert'} | {', '.join(z.spalten) if z is not None else '–'} |")
        zl += ["", "### Handrechnung DTE (ohne → mit Ergänzung)", "",
               "| Größe | ohne | mit |", "| --- | --- | --- |"]
        o, m = (t[t["firma"] == DTE] for t in (c3["ohne"], c3["mit"]))
        if len(o) and len(m):
            o, m = o.iloc[0], m.iloc[0]
            for s in ("schluss_usd", "marktwert_usd", "ep", "ebit_ev", "marktwert_quelle", "geschaeftsjahr_ende"):
                zl.append(f"| {s} | {o[s] if isinstance(o[s], str) else _z(o[s])} | {m[s] if isinstance(m[s], str) else _z(m[s])} |")
            zl.append(f"| Aktienzahl = Marktwert / Kurs | {_z(o['marktwert_usd'] / o['schluss_usd'])} | {_z(m['marktwert_usd'] / m['schluss_usd'])} |")
            zl.append(f"| Gewinn = E/P × Marktwert | {_z(o['ep'] * o['marktwert_usd'])} | {_z(m['ep'] * m['marktwert_usd'])} |")
    # Vollständigkeit
    if c3 is not None:
        zl += ["", "## Vollständigkeit der Bewertung (Nicht-Finanzfirmen)", "",
               f"- Ohne Ergänzung: {len(c3['voll_ohne'])} Firmen unvollständig"
               + "".join(f"\n  - {s} ({f}): {g}" for f, s, g in c3["voll_ohne"]),
               f"- Mit Ergänzung: {len(c3['voll_mit'])} Firmen unvollständig"
               + "".join(f"\n  - {s} ({f}): {g}" for f, s, g in c3["voll_mit"])]
        clx = c3["mit"][c3["mit"]["firma"] == CLOROX]
        if len(clx):
            z = clx.iloc[0]
            zl.append(f"- **Clorox (21076) mit Ergänzung:** in der Bewertung; Geschäftsjahresende {_z(z['geschaeftsjahr_ende'])}, "
                      f"E/P {_z(z['ep'])}, Gewinn = E/P × Marktwert {_z(z['ep'] * z['marktwert_usd'])} USD, EBIT/EV {_z(z['ebit_ev'])}, "
                      f"Piotroski {_z(z['piotroski_filter'])} ({_z(z['piotroski_n'])} Signale), ausgeschlossen: {bool(z['ausgeschlossen'])} "
                      f"{list(z['gruende'])}; vollständig: {'ja' if all(pd.notna(z[s]) for s in VOLL_SPALTEN) else 'nein'}")
        else:
            zl.append("- **Clorox (21076) mit Ergänzung:** NICHT in der Bewertung")
    # C4
    zl += ["", "## C4 Trennung", ""]
    zl += [f"- {x}" for x in b["c4"]] or ["- keine Änderung"]
    zl += ["", f"Zusatz: Dateien unter `daten/` außerhalb von `daten/betrieb/probe` mit anderer Größe oder Änderungszeit: "
           f"{len(b['ausserhalb'])}"] + [f"- {x}" for x in b["ausserhalb"][:30]]
    # PG&E
    zl += ["", "## Zusatz: PG&E-10-Q Juli über companyfacts", "",
           f"accn {PGE_ACCN}, filed {pge['filed']}; Vorprüfung der Instanz: {'bestanden' if pge['vorpruefung'] else 'NICHT bestanden'}."]
    zl += [f"- {a}" for a in v["abweichungen"]]
    return "\n".join(zl) + "\n"


if __name__ == "__main__":
    sys.exit(main())
