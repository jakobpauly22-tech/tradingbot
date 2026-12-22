r"""Alte gegen erweiterte Texterkennung für Abspaltungen an allen bekannten Fällen (Jakob 22.12.2026, docs/ABSPALTUNGEN.md,
Abschnitt 11). Nur lesend; Grundlage für die Freigabe bei gehaltenen Titeln und dem vorläufigen Anspruch (G1).

  .venv\Scripts\python tools\abspaltungen_texterkennung_vergleich.py            aus dem Textspeicher (fehlt etwas: Abbruch)
  .venv\Scripts\python tools\abspaltungen_texterkennung_vergleich.py --laden    fehlende 8-K vorher von der SEC laden

Fälle: Bestandsaufnahme 21.12.2026 (tools/abspaltungen_s8_gegenprobe.py), S1-Liste ab 2025, dazu IP, FLEX und GPC. Je Fall alle 8-K
der Mutter von 100 Tage vor bis 12 Tage nach dem Tag, die S5 als Ankündigung erkennt (`ankuendigung`). Verglichen wird je Meldung
und je Fall; je Fall gilt „alt“ wie im Anspruch G1 (genau ein Wert über alle Meldungen) und „neu“ wie im Prognose-Universum.
Textspeicher: daten/abspaltungen/8k_texte (nicht in Git). Ergebnis: Tabellen auf der Konsole.
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from datetime import date, timedelta

from tradingbot.konfiguration import PROJEKT_WURZEL

ABLAGE = PROJEKT_WURZEL / "daten" / "abspaltungen" / "8k_texte"
VOR_TAGE, NACH_TAGE = 100, 12
FAELLE = [("JCI", 833444, "2016-10-31"), ("HWM", 4281, "2016-11-01"), ("DOC", 765880, "2016-11-01"), ("HON", 773840, "2016-10-03"),
          ("XRX", 108772, "2017-01-03"), ("BIIB", 875045, "2017-02-02"), ("HPE", 1645590, "2017-04-03"), ("HPE", 1645590, "2017-09-01"),
          ("DOV", 29905, "2018-05-09"), ("WYN", 1361658, "2018-06-01"), ("DXC", 1688568, "2018-06-01"), ("HON", 773840, "2018-10-01"),
          ("HON", 773840, "2018-10-29"), ("EQT", 33213, "2018-11-13"), ("DWDP", 1666700, "2019-04-02"), ("DWDP", 1666700, "2019-06-03"),
          ("TT", 1466258, "2020-03-02"), ("HWM", 4281, "2020-04-01"), ("RTX", 101829, "2020-04-03"), ("FTV", 1659166, "2020-10-09"),
          ("PFE", 78003, "2020-11-17"), ("MRK", 310158, "2021-06-03"), ("BBWI", 701985, "2021-08-03"), ("IP", 51434, "2021-10-01"),
          ("IBM", 51143, "2021-11-04"), ("EXC", 1109357, "2022-02-02"), ("ZBH", 1136869, "2022-03-01"), ("T", 732717, "2022-04-11"),
          ("FBHS", 1519751, "2022-12-15"), ("GE", 40545, "2023-01-04"), ("LH", 920148, "2023-07-03"), ("BWA", 908255, "2023-07-05"),
          ("DHR", 313616, "2023-10-02"), ("K", 55067, "2023-10-02"), ("MMM", 66740, "2024-04-01"), ("GE", 40545, "2024-04-02"),
          ("ILMN", 1110803, "2024-06-24"), ("J", 52988, "2024-09-30"), ("LEN", 920760, "2025-02-07"), ("WDC", 106040, "2025-02-24"),
          ("FTV", 1659166, "2025-06-30"), ("HON", 773840, "2025-10-30"), ("DD", 1666700, "2025-11-03"), ("CMCSA", 1166691, "2026-01-05"),
          ("BDX", 10795, "2026-02-10"), ("APTV", 1521332, "2026-04-01"), ("FDX", 1048911, "2026-06-01"), ("HON", 773840, "2026-06-29"),
          ("SPGI", 64040, "2026-07-01"), ("CTVA", 1755672, "2026-10-01"), ("IP", 51434, "2026-12-07"), ("FLEX", 866374, "2027-01-04"),
          ("GPC", 40987, "2027-02-01")]


def laden() -> None:
    """Fehlende 8-K der Fälle in den Textspeicher laden (nur Ankündigungen bleiben im Verzeichnis `meldungen.json`)."""
    from dotenv import load_dotenv

    from tradingbot.betrieb import abspaltung_vorwarnung as av
    from tradingbot.daten.sec import SecClient

    load_dotenv(PROJEKT_WURZEL / ".env")
    client = SecClient(cache_wurzel=ABLAGE / "sec")
    (ABLAGE / "dok").mkdir(parents=True, exist_ok=True)
    aus = []
    for symbol, cik, tag in FAELLE:
        ex = date.fromisoformat(tag)
        a, b = (ex - timedelta(days=VOR_TAGE)).isoformat(), (ex + timedelta(days=NACH_TAGE)).isoformat()
        sub = client.submissions(cik)[0]["filings"]
        listen = [sub["recent"]] + [client.submissions_seite(s["name"])[0] for s in sub.get("files", []) if s["filingFrom"] <= b and s["filingTo"] >= a]
        for r in listen:
            for form, filed, accn in zip(r["form"], r["filingDate"], r["accessionNumber"]):
                if not form.startswith("8-K") or not a <= filed <= b:
                    continue
                datei = ABLAGE / "dok" / f"{accn}.json.gz"
                if not datei.exists():
                    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/{accn}.txt"
                    with gzip.open(datei, "wt", encoding="utf-8") as f:
                        json.dump(av.dokumente(client.text_holen(url)), f)
                if any(av.ankuendigung(d["text"]) for d in lesen(accn)):
                    aus.append({"symbol": symbol, "ex": tag, "filed": filed, "accn": accn})
    (ABLAGE / "meldungen.json").write_text(json.dumps(aus, indent=1), encoding="utf-8")


def lesen(accn: str) -> list[dict]:
    with gzip.open(ABLAGE / "dok" / f"{accn}.json.gz", "rt", encoding="utf-8") as f:
        return json.load(f)


def vergleichen() -> tuple[list[dict], list[dict]]:
    """(je Meldung, je Fall): alte und neue Lesung."""
    from tradingbot.betrieb import abspaltung_anspruch as aa, abspaltung_text as at

    meldungen, faelle = [], []
    alle = json.loads((ABLAGE / "meldungen.json").read_text(encoding="utf-8"))
    for symbol, _, tag in FAELLE:
        eigene = sorted((m for m in alle if (m["symbol"], m["ex"]) == (symbol, tag)), key=lambda m: m["filed"])
        zeilen = []
        for m in eigene:
            text = " ".join(d["text"] for d in lesen(m["accn"]))
            neu = at.angaben(text, symbol)
            eintrag = {**neu, "schluessel": m["accn"], "filed": m["filed"]}
            zeilen.append({**m, "alt_r": aa.verhaeltnis_aus_text(text), "alt_s": aa.symbol_aus_text(text, symbol),
                           "neu": eintrag})
        meldungen += zeilen
        r_alt, s_alt = ({z[f] for z in zeilen if z[f]} for f in ("alt_r", "alt_s"))
        z_neu = at.zusammenfassen([z["neu"] for z in zeilen])
        gilt = z_neu["verhaeltnis"]
        faelle.append({"symbol": symbol, "tag": tag, "meldungen": len(zeilen), "alt_r": _einer(r_alt), "alt_s": _einer(s_alt),
                       "neu_r": gilt and gilt["wert"], "neu_art": gilt and f"{gilt['art']}, {gilt['einheit']}", "neu_s": _einer(z_neu["symbole"]),
                       "einheit": z_neu["kurs_einheit"], "passt": gilt is None or at.einheit_passt(gilt, z_neu["kurs_einheit"])})
    return meldungen, faelle


def _einer(werte: set):
    return next(iter(werte)) if len(werte) == 1 else None


def _gleich(a, b) -> bool:
    return a == b or (a is not None and b is not None and not isinstance(a, str) and abs(a - b) < 1e-6)


def _t(x) -> str:
    return "–" if x is None else x if isinstance(x, str) else f"{x:.6g}"


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--laden", action="store_true")
    if a.parse_args(argv).laden:
        laden()
    if not (ABLAGE / "meldungen.json").exists():
        print("Textspeicher fehlt, bitte mit --laden starten")
        return 1
    meldungen, faelle = vergleichen()
    anders = [f for f in faelle if not (_gleich(f["alt_r"], f["neu_r"]) and f["alt_s"] == f["neu_s"])]
    vollstaendig = {n: sum(f[f"{n}_r"] is not None and f[f"{n}_s"] is not None for f in faelle) for n in ("alt", "neu")}
    print(f"{len(faelle)} Fälle, {len(meldungen)} Meldungen; Verhältnis und Kürzel lesbar: alt {vollstaendig['alt']}, neu {vollstaendig['neu']}; "
          f"{len(anders)} Fälle anders\n\n| Fall | alt | neu | Art |\n| --- | --- | --- | --- |")
    for f in anders:
        print(f"| {f['symbol']} {f['tag']} | {_t(f['alt_r'])}, {_t(f['alt_s'])} | {_t(f['neu_r'])}, {_t(f['neu_s'])} | {f['neu_art'] or '–'} |")
    print("\nohne vollständige Angaben auch neu:", ", ".join(f"{f['symbol']} {f['tag']} ({_t(f['neu_r'])}, {_t(f['neu_s'])})"
                                                          for f in faelle if f["neu_r"] is None or f["neu_s"] is None))
    print("Einheit passt nicht (nur Meldung):", ", ".join(f"{f['symbol']} {f['tag']} ({f['neu_art']} gegen Kurs in {f['einheit']})"
                                                         for f in faelle if not f["passt"]) or "keine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
