r"""SEC-Lücke A2, Abnahme C2 Teil 1: FSDS-Gegenprobe der ergänzten 10-Qs vom Juli 2026 gegen 2026q3 (Umsetzungsplan
Schritt 5, Jakob 01.12.2026; docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“, „FSDS-Gegenprobe“
und „Abnahme konkret“).

Aufruf:  .venv\Scripts\python tools\sec_ergaenzung_c2.py
Ergebnis: docs/berichte/<Datum>_sec_luecke_c2_teil1.md

Umfang (vor dem Lauf festgelegt): die 13 Versorger der Gruppe „bekannt“ wie in C1 (`sec_meldungen.bekannt` ohne REITs
und Exxon). Je Versorger die Einreichung, die die Kandidatenregel (`betrieb/secergaenzung.erkenne_kandidaten`, accn
aller CIKs der Firma, Lauftag heute) als Kandidaten führt, mit Formular 10-Q, Periode 30.06.2026 und `filed` in 2026q3
(die A2-Fälle „Juli“; einzelne wurden Anfang August eingereicht). Je Einreichung alle Fakten, die der Leser
`daten/xbrl_instanz.py` für die genutzten Begriffe ergänzen würde, gegen `num.txt` nach `daten/fsds.py`.
Kriterium C2 Teil 1: 100 % der in FSDS gefundenen Fakten gleich (keine Abweichung); „fehlt in FSDS“ und „nicht
eindeutig“ werden gezählt und einzeln aufgeführt. dei-Begriffe stehen nicht in FSDS (A7): für die Deckblatt-Aktienzahl
tritt die Handrechnung aus C1/C3 an die Stelle von C2. Handrechnung C2: Fixpunkt DTE, Jahresüberschuss 1. Halbjahr 2026
(529 Mio. USD, Befund 25.11.2026).

Nur lesend: companyfacts, submissions und Universum aus dem SEC-Cache des Betriebs (ohne Netz). Netz nur für das
SEC-Archiv (`index.json`, Instanzen) und die FSDS-Datei. Ablage nur in der Schicht `daten/betrieb/probe/sec_c2`
(Instanzen, Auszug aus sub.txt/num.txt, SHA-256 und Größe des Zips); das Zip selbst wird nach dem Auszug gelöscht (A6).
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

SCHICHT = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "sec_c2"
REITS_UND_EXXON = {910606, 920522, 879101, 912595, 34903, 34088}
ERLAUBT = ("https://www.sec.gov/Archives/", "https://www.sec.gov/files/dera/data/financial-statement-data-sets/")
QUARTAL = "2026q3"
PERIODE = "2026-06-30"
FIXPUNKT = (936340, "us-gaap", "NetIncomeLoss", "2026-01-01", "2026-06-30", 529_000_000.0)


class NurArchivUndFsds:
    """Sitzung, die nur Abrufe aus dem SEC-Archiv und der FSDS-Ablage durchlässt."""

    def __init__(self):
        import requests

        self._sitzung = requests.Session()

    def get(self, url, *a, **k):
        if not str(url).startswith(ERLAUBT):
            raise RuntimeError(f"Netz gesperrt (nur SEC-Archiv und FSDS): {url}")
        return self._sitzung.get(url, *a, **k)


def waehle_juli(kandidaten) -> list:
    """Kandidaten nach der Regel oben: 10-Q, Periode 30.06.2026, `filed` in 2026q3."""
    from tradingbot.daten.fsds import quartal_der_einreichung

    return [k for k in kandidaten
            if k.form == "10-Q" and k.berichtsdatum == PERIODE and quartal_der_einreichung(k.filed) == QUARTAL]


def zusammenfassen(ergebnis: pd.DataFrame) -> dict:
    """Zählung je Einreichung: dei-Fakten getrennt (A7), sonst je Ergebnis."""
    from tradingbot.daten import fsds

    dei = ergebnis["taxonomie"] == "dei"
    rest = ergebnis[~dei]
    z = {e: int((rest["ergebnis"] == e).sum()) for e in (fsds.GLEICH, fsds.ABWEICHEND, fsds.FEHLT, fsds.NICHT_EINDEUTIG)}
    z["dei"] = int(dei.sum())
    z["dei_in_fsds"] = int((ergebnis[dei]["ergebnis"] != fsds.FEHLT).sum())
    return z


def bestanden(zeilen: pd.DataFrame, n_soll: int) -> bool:
    """C2 Teil 1: alle Einreichungen gefunden und unter der Mutter-CIK, mindestens ein Fakt geprüft, keine Abweichung."""
    return (len(zeilen) == n_soll and n_soll > 0 and bool(zeilen["sub_ok"].all())
            and int(zeilen["abweichend"].sum()) == 0 and int(zeilen["gleich"].sum()) > 0)


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(PROJEKT_WURZEL / ".env")
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import secergaenzung as se
    from tradingbot.betrieb.seccache import betriebs_secwurzel
    from tradingbot.daten import fsds
    from tradingbot.daten.cache import ParquetCache
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import SecClient, cik10
    from tradingbot.daten.xbrl_instanz import fakten_aus_instanz, genutzte_begriffe
    from tradingbot.konfiguration import lade_konfiguration

    begriffe = genutzte_begriffe(lade_konfiguration("fundamental"))
    bekannt = {int(c): n for c, n in lade_konfiguration("betrieb")["sec_meldungen"]["bekannt"].items()}
    versorger = {c: n for c, n in bekannt.items() if c not in REITS_UND_EXXON}
    heute = pd.Timestamp.today().normalize()
    faelle, fehlt, ergebnisse = [], [], []
    with betriebsmodus("Probe: SEC-Lücke A2, Abnahme C2 Teil 1 (Schicht daten/betrieb/probe/sec_c2)"), \
            probe_schicht(SCHICHT) as schicht:
        wurzel = betriebs_secwurzel()
        client = SecClient(cache_wurzel=wurzel, sitzung=NurArchivUndFsds())
        universum, _ = ParquetCache(wurzel.parent).lesen("universum", "sp500")
        firmen = se.ciks_der_firmen(universum, heute)
        # 1. Kandidaten und Instanzen
        for cik, name in versorger.items():
            subs, _ = client._cache_lesen(wurzel / "submissions" / f"CIK{cik10(cik)}.json.gz")
            if subs is None:
                fehlt.append(f"{name} ({cik}): submissions nicht im Cache")
                continue
            erk = se.erkenne_kandidaten(cik, subs, se.accn_der_firma(firmen.get(cik, {cik}), client), heute)
            juli = waehle_juli(erk.kandidaten)
            if len(juli) != 1:
                fehlt.append(f"{name} ({cik}): {len(juli)} Kandidaten nach der Regel (erwartet 1)")
                continue
            k = juli[0]
            se.instanz_holen(client, k)
            daten, meta = se.instanz_lesen(k.accn)
            erg = fakten_aus_instanz(daten, cik, begriffe, filed=pd.Timestamp(k.filed), form=k.form, accn=k.accn)
            faelle.append((cik, name, k, erg, meta))
        # 2. FSDS-Datei: Auszug, SHA-256, Größe; Zip danach gelöscht (A6)
        url = fsds.fsds_url(QUARTAL)
        zip_pfad = schicht / "fsds" / f"{QUARTAL}.zip"
        zip_pfad.parent.mkdir(parents=True, exist_ok=True)
        abgerufen = datetime.now(timezone.utc).isoformat(timespec="seconds")
        zip_pfad.write_bytes(client.bytes_holen(url, timeout=900))
        kennung = fsds.zip_kennung(zip_pfad)
        sub, num = fsds.auszug(zip_pfad, [k.accn for _, _, k, _, _ in faelle])
        fsds.auszug_ablegen(schicht / "fsds", QUARTAL, sub, num, kennung, url=url, abgerufen=abgerufen)
        zip_pfad.unlink()
    # 3. Abgleich
    zeilen = []
    for cik, name, k, erg, meta in faelle:
        sub_ok, sub_text = fsds.einreichung_pruefen(sub, k.accn, cik)
        t = fsds.abgleich(erg.fakten, num, k.accn) if sub_ok else erg.fakten.assign(ergebnis=None)
        t = t.assign(name=name, cik=cik)
        ergebnisse.append(t)
        zeilen.append({"name": name, "cik": cik, "accn": k.accn, "filed": k.filed, "form": k.form,
                       "html": f"{ERLAUBT[0]}edgar/data/{cik}/{k.accn.replace('-', '')}/{k.primaerdokument}",
                       "vorpruefung": bool(erg.vorpruefung.get("bestanden")), "meldungen": erg.meldungen,
                       "sub_ok": sub_ok, "sub_text": sub_text, "instanz_sha": meta.get("sha256", ""),
                       **(zusammenfassen(t) if sub_ok else {"gleich": 0, "abweichend": 0, "fehlt in FSDS": 0,
                                                             "nicht eindeutig": 0, "dei": 0, "dei_in_fsds": 0})})
    t_alle = pd.concat(ergebnisse, ignore_index=True) if ergebnisse else pd.DataFrame()
    datei = PROJEKT_WURZEL / "docs" / "berichte" / f"{heute.date()}_sec_luecke_c2_teil1.md"
    datei.write_text(bericht(pd.DataFrame(zeilen), t_alle, fehlt, kennung, len(versorger)), encoding="utf-8")
    print(f"Bericht: {datei}")
    return 0


def _zahl(w) -> str:
    w = float(w)
    return f"{w:,.0f}".replace(",", ".") if abs(w) >= 1000 else f"{w:g}"


def fixpunkt(t_alle: pd.DataFrame) -> str:
    cik, tax, konzept, start, ende, soll = FIXPUNKT
    if t_alle.empty:
        return "nicht gefunden"
    f = t_alle[(t_alle["cik"] == cik) & (t_alle["taxonomie"] == tax) & (t_alle["konzept"] == konzept)
               & (t_alle["start"] == pd.Timestamp(start)) & (t_alle["ende"] == pd.Timestamp(ende))]
    if len(f) != 1:
        return f"nicht eindeutig gefunden ({len(f)} Zeilen)"
    f = f.iloc[0]
    ok = float(f["wert"]) == soll and f["ergebnis"] == "gleich"
    return (f"{'bestätigt' if ok else 'NICHT bestätigt'}: Leser {_zahl(f['wert'])} USD, FSDS {f['fsds_wert']} "
            f"(ddate {f['ddate']}, qtrs {f['qtrs']}), Ergebnis {f['ergebnis']}; erwartet {_zahl(soll)}")


def bericht(z: pd.DataFrame, t_alle: pd.DataFrame, fehlt: list, kennung: dict, n_soll: int) -> str:
    ok = bestanden(z, n_soll) if len(z) else False
    summe = lambda s: int(z[s].sum()) if len(z) else 0
    geprueft = summe("gleich") + summe("abweichend")
    zl = ["# SEC-Lücke A2: Abnahme C2 Teil 1, FSDS-Gegenprobe 2026q3",
          "",
          f"Erstellt {datetime.now():%d.%m.%Y %H:%M} mit `tools/sec_ergaenzung_c2.py` (Umsetzungsplan Schritt 5, docs/BETRIEB.md). "
          "Nur lesend aus dem SEC-Cache des Betriebs; Instanzen und FSDS-Auszug nur in der Schicht `daten/betrieb/probe/sec_c2`. "
          "Kriterium: 100 % der in FSDS gefundenen Fakten gleich (Instanzwert auf 4 Nachkommastellen gerundet).",
          "",
          f"## Ergebnis: {'bestanden' if ok else 'NICHT bestanden'}",
          "",
          f"- Einreichungen: {len(z)} von {n_soll} Versorgern geprüft, "
          f"{int(z['sub_ok'].sum()) if len(z) else 0} in sub.txt unter der Mutter-CIK.",
          f"- Fakten der genutzten us-gaap-Begriffe: {summe('gleich')} gleich von {geprueft} in FSDS gefundenen "
          f"({100 * summe('gleich') / geprueft if geprueft else 0:.1f} %); abweichend {summe('abweichend')}; "
          f"fehlt in FSDS {summe('fehlt in FSDS')}; nicht eindeutig {summe('nicht eindeutig')}.",
          f"- dei-Begriffe (Deckblatt-Aktienzahl, A7): {summe('dei')} Fakten, davon {summe('dei_in_fsds')} in FSDS; "
          "Prüfung über die Handrechnung aus C1/C3 statt C2.",
          f"- Fixpunkt DTE, Jahresüberschuss 1. Halbjahr 2026: {fixpunkt(t_alle)}.",
          f"- FSDS-Datei: {fsds_url_text()} , SHA-256 `{kennung.get('sha256', '')}`, {kennung.get('groesse', 0):,} Bytes "
          "(Zip nach dem Auszug gelöscht, A6).".replace(",", "."),
          ]
    for f in fehlt:
        zl.append(f"- Nicht geprüft: {f}")
    zl += ["", "## Je Einreichung", "",
           "| Firma | Form | accn | filed | sub.txt | gleich | abweichend | fehlt | nicht eindeutig | dei (A7) |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for _, r in z.iterrows():
        zl.append(f"| {r['name']} | {r['form']} | [{r['accn']}]({r['html']}) | {r['filed']} | {r['sub_text']} | "
                  f"{r['gleich']} | {r['abweichend']} | {r['fehlt in FSDS']} | {r['nicht eindeutig']} | {r['dei']} |")
    if not t_alle.empty:
        for titel, wahl in (("Abweichungen (einzeln)", "abweichend"), ("Nicht eindeutig (einzeln)", "nicht eindeutig"),
                            ("Fehlt in FSDS, ohne dei (einzeln)", "fehlt in FSDS")):
            t = t_alle[(t_alle["ergebnis"] == wahl) & (t_alle["taxonomie"] != "dei")]
            if len(t):
                zl += ["", f"## {titel}", "", "| Firma | Begriff | Start | Ende | Einheit | ddate | qtrs | Leser | FSDS | Hinweis |",
                       "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
                for _, f in t.iterrows():
                    s = f["start"].date() if pd.notna(f["start"]) else "–"
                    zl.append(f"| {f['name']} | {f['taxonomie']}:{f['konzept']} | {s} | {f['ende'].date()} | {f['einheit']} | "
                              f"{f['ddate']} | {f['qtrs']} | {_zahl(f['wert'])} | {f['fsds_wert'] or '–'} | {f['hinweis'] or ''} |")
    meld = [(r["name"], m) for _, r in z.iterrows() for m in r["meldungen"]] if len(z) else []
    if meld:
        zl += ["", "## Meldungen des Lesers", ""] + [f"- {n}: {m}" for n, m in meld]
    return "\n".join(zl) + "\n"


def fsds_url_text() -> str:
    from tradingbot.daten.fsds import fsds_url

    return fsds_url(QUARTAL)


if __name__ == "__main__":
    sys.exit(main())
