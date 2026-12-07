r"""Abspaltungen S1 (Jakob 07.12.2026, docs/ABSPALTUNGEN.md, Lücke L3): Ereignisse der Kursreihen des Betriebs ab 2025
ohne geprüfte Einordnung auflisten, mit SEC-Verhältnis und Fundstellen in 8-Ks. Nur lesend.

Aufruf:  .venv\Scripts\python tools\abspaltungen_betrieb_einordnen.py [--ticker IP --erwartet 2026-12-07 ...]
Ergebnis: docs/berichte/<Datum>_abspaltungen_betrieb_einordnung.md (Liste an Jakob; eingeordnet wird erst nach seiner
Entscheidung, dann als Einträge mit `geprueft: true` in config/kapitalmassnahmen_historie.yaml).

- **Ereignisse:** Spalte `split` der Kursreihen im Kurs-Cache des Betriebs (`daten/betrieb/cache/kurse`) ab 01.01.2025 für
  die Mitglieder des Betriebsuniversums, verbunden mit der Liste. Gelistet wird jedes Ereignis, das nicht als geprüft
  (`geprueft: true`) in der Liste steht, also ungeprüfte Einträge und Ereignisse, die in der Liste fehlen.
- **Erwartete Ereignisse** (`--erwartet TICKER=DATUM`, z. B. IP=2026-12-07): stehen im Bericht als „noch nicht in der
  Reihe“, solange die Reihe dort kein Ereignis hat. Kurse werden nicht nachgeladen.
- **SEC-Verhältnis:** wie in der Bewertung (`kapitalmassnahmen_historie.einordnen_automatisch` mit gewichteter Aktienzahl
  samt Quartalen aus dem SEC-Cache des Betriebs).
- **8-K:** Einreichungsliste (submissions) höchstens einen Tag alt, alle 8-K/8-K12B im Fenster −60 … +10 Kalendertage um
  das Ereignis; Hauptdokument und Pressemitteilungen (EX-99.x) nach Suchwörtern für Abspaltung und Split, je Fundstelle
  ein Ausschnitt. Netz nur SEC (Drossel im SecClient).
- **Kursreihe am Ereignistag:** Faktor, Schluss davor und am Tag, bereinigte Tagesrendite (zur Plausibilität: eine
  passende Bereinigung ergibt eine gewöhnliche Tagesrendite).

Schreibt nichts in Betriebs- oder Entwicklungsdaten: alles läuft in der Probe-Schicht `daten/betrieb/probe/abspaltungen_s1`
(daten/schicht.py); auch die geladenen 8-Ks liegen nur dort.
"""
from __future__ import annotations

import argparse
import gzip
import importlib.util
import json
import re
import sys
import warnings
from contextlib import ExitStack
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from tradingbot.konfiguration import PROJEKT_WURZEL

warnings.simplefilter("ignore")
AB = pd.Timestamp("2025-01-01")
SCHICHT = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "abspaltungen_s1"
LISTE = PROJEKT_WURZEL / "config" / "kapitalmassnahmen_historie.yaml"
BERICHTE = PROJEKT_WURZEL / "docs" / "berichte"
FENSTER = (60, 10)
WORTE = re.compile(r"spin[- ]?off|separation and distribution|distribution of all|pro rata distribution|stock split|"
                   r"forward split|reverse split|split[- ]adjusted|stock dividend|\d+[- ]for[- ]\d+", re.I)


def _gezielt():
    """Hilfsfunktionen aus tools/pruefe_abspaltungen_gezielt.py (Dokumente einer Einreichung zerlegen)."""
    pfad = Path(__file__).with_name("pruefe_abspaltungen_gezielt.py")
    spec = importlib.util.spec_from_file_location("pruefe_abspaltungen_gezielt", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def lies_liste(pfad: Path = LISTE) -> list[dict]:
    from ruamel.yaml import YAML

    with pfad.open(encoding="utf-8") as f:
        return list((YAML(typ="safe").load(f) or {}).get("ereignisse") or [])


def offene_ereignisse(ereignisse_je_ticker: dict[str, pd.Series], liste: list[dict], cik_je_ticker: dict[str, int],
                      ab: pd.Timestamp = AB) -> pd.DataFrame:
    """Ereignisse (Faktor > 0) ab `ab` je Ticker ohne geprüften Eintrag. Ein Eintrag gilt für (CIK, Datum); geprüft ist er
    nur mit `geprueft: true` und einer Art außer „unklar“. Spalten: ticker, cik, datum, faktor, liste_art, liste_status."""
    eintraege: dict[tuple[int, pd.Timestamp], list[dict]] = {}
    for e in liste:
        eintraege.setdefault((int(e["cik"]), pd.Timestamp(str(e["datum"]))), []).append(e)
    zeilen = []
    for ticker, split in sorted(ereignisse_je_ticker.items()):
        cik = cik_je_ticker.get(ticker)
        if cik is None:
            continue
        s = split.fillna(0)
        for tag, f in s[(s > 0) & (s.index >= ab)].items():
            passend = eintraege.get((int(cik), pd.Timestamp(tag)), [])
            if any(bool(e.get("geprueft")) and e.get("art") != "unklar" for e in passend):
                continue
            e = passend[0] if passend else None
            zeilen.append({"ticker": ticker, "cik": int(cik), "datum": pd.Timestamp(tag), "faktor": float(f),
                           "liste_art": e.get("art") if e else None,
                           "liste_status": ("ungeprüft" if e else "nicht in der Liste")})
    return pd.DataFrame(zeilen, columns=["ticker", "cik", "datum", "faktor", "liste_art", "liste_status"])


def kurs_am_ereignis(kurse: pd.DataFrame, tag: pd.Timestamp) -> dict:
    """Schluss vor und am Ereignistag (Yahoo-bereinigt) und Tagesrendite."""
    pos = int(kurse.index.searchsorted(tag))
    if pos == 0 or pos >= len(kurse):
        return {"schluss_vor": None, "schluss_tag": None, "rendite": None}
    vor, am = float(kurse["close"].iloc[pos - 1]), float(kurse["close"].iloc[pos])
    return {"schluss_vor": vor, "schluss_tag": am, "rendite": am / vor - 1}


def fundstellen(dokumente: list[dict], max_je_dokument: int = 3, breite: int = 250) -> list[dict]:
    aus = []
    for d in dokumente:
        for i, m in enumerate(WORTE.finditer(d["text"])):
            if i >= max_je_dokument:
                break
            aus.append({"typ": d["typ"], "wort": m.group(0), "ausschnitt": d["text"][max(0, m.start() - breite):m.end() + breite]})
    return aus


def acht_k_im_fenster(einreichungen: pd.DataFrame, cik: int, tag: pd.Timestamp, fenster=FENSTER) -> pd.DataFrame:
    e = einreichungen[(einreichungen["cik"] == int(cik)) & einreichungen["form"].str.startswith("8-K")]
    return e[(e["datum"] >= tag - pd.Timedelta(days=fenster[0])) & (e["datum"] <= tag + pd.Timedelta(days=fenster[1]))]


def _dokumente(client, cik: int, accn: str, ablage: Path, zerlegen) -> list[dict] | None:
    datei = ablage / f"{accn}.json.gz"
    if datei.exists():
        with gzip.open(datei, "rt", encoding="utf-8") as f:
            return json.load(f)
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accn.replace('-', '')}/{accn}.txt"
    try:
        doks = zerlegen(client.text_holen(url))
    except Exception:  # noqa: BLE001 – Abruffehler stehen im Bericht
        return None
    ablage.mkdir(parents=True, exist_ok=True)
    with gzip.open(datei, "wt", encoding="utf-8") as f:
        json.dump(doks, f)
    return doks


def _zahl(x, fmt="{:.4g}") -> str:
    return "–" if x is None or (isinstance(x, float) and pd.isna(x)) else fmt.format(x)


def bericht(faelle: list[dict], erwartet: list[dict], stand: str) -> str:
    z = [f"# Abspaltungen S1: Betriebs-Ereignisse ab 2025 ohne geprüfte Einordnung\n",
         f"Erstellt {stand} mit `tools/abspaltungen_betrieb_einordnen.py` (nur lesend, Probe-Schicht). Festlegungen:",
         "`docs/ABSPALTUNGEN.md`, Lücke L3. Eingeordnet wird erst nach Jakobs Entscheidung je Fall.\n",
         "## Übersicht\n",
         "| Ticker (CIK) | Ereignis | Faktor Kursreihe | Liste | SEC-Einordnung | Rendite am Tag | 8-K im Fenster | mit Suchwort |",
         "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for f in faelle:
        z.append(f"| {f['ticker']} ({f['cik']}) | {f['datum'].date()} | {f['faktor']:.4g} | {f['liste_status']}"
                 f"{' (' + f['liste_art'] + ')' if isinstance(f['liste_art'], str) else ''} | {f['sec_art']}: {f['sec_bemerkung']} | "
                 f"{_zahl(f['kurs']['rendite'], '{:+.2%}')} | {len(f['acht_k'])} | {sum(1 for a in f['acht_k'] if a['fundstellen'])} |")
    for e in erwartet:
        z.append(f"| {e['ticker']} ({e.get('cik', '–')}) | erwartet {e['datum'].date()} | – | noch nicht in der Reihe "
                 f"(letzter Kurs {e['letzter_kurs']}) | – | – | – | – |")
    z.append("\n## Fundstellen je Fall\n")
    for f in faelle:
        z.append(f"### {f['ticker']} {f['datum'].date()} (Faktor {f['faktor']:.4g})\n")
        k = f["kurs"]
        z.append(f"- Kursreihe: Schluss davor {_zahl(k['schluss_vor'])}, am Tag {_zahl(k['schluss_tag'])}, "
                 f"Rendite {_zahl(k['rendite'], '{:+.2%}')}")
        z.append(f"- SEC-Verhältnis: {f['sec_art']}, Split-Faktor {_zahl(f['sec_faktor'])}; {f['sec_bemerkung']}")
        if not f["acht_k"]:
            z.append("- 8-K im Fenster −60 … +10 Tage: keine")
        for a in f["acht_k"]:
            kopf = f"- 8-K {a['datum'].date()} ({a['accn']}, Items {a['items'] or '–'})"
            if a["fundstellen"] is None:
                z.append(kopf + ": Abruf fehlgeschlagen")
            elif not a["fundstellen"]:
                z.append(kopf + ": kein Suchwort")
            else:
                z.append(kopf + ":")
                for s in a["fundstellen"][:4]:
                    z.append(f"  - {s['typ']}, „{s['wort']}“: „…{s['ausschnitt']}…“")
        z.append("")
    return "\n".join(z) + "\n"


def main(argv=None) -> int:
    from dotenv import load_dotenv

    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.daten import schicht as sch
    from tradingbot.daten.kurse import kurscache
    from tradingbot.daten.kapitalmassnahmen_historie import einordnen_automatisch
    from tradingbot.daten.sec import SecClient, sec_cache
    from tradingbot.daten.universum import lade_universum
    from tradingbot.engines.fundamental.aktienzahl import lade_aktienfakten

    a = argparse.ArgumentParser()
    a.add_argument("--erwartet", nargs="*", default=[], help="TICKER=DATUM, z. B. IP=2026-12-07")
    arg = a.parse_args(argv)
    load_dotenv(PROJEKT_WURZEL / ".env")
    gezielt = _gezielt()
    with ExitStack() as st:
        st.enter_context(sch.probe_schicht(SCHICHT))
        st.enter_context(betriebsmodus("Probe: Abspaltungen S1, Einordnung Betriebs-Ereignisse (nur lesend, Schicht)"))
        universum, _ = lade_universum(stand="betrieb")
        u = universum.dropna(subset=["cik"])
        cik_je_ticker = {str(t): int(c) for t, c in zip(u["ticker"], u["cik"])}
        kc = kurscache()
        kurse, splits = {}, {}
        for t in sorted(cik_je_ticker):
            k, _ = kc.lesen("kurse", t) if hasattr(kc, "lesen") else (None, None)
            if k is None or not len(k) or "split" not in k.columns:
                continue
            kurse[t], splits[t] = k, k["split"]
        offen = offene_ereignisse(splits, lies_liste(), cik_je_ticker)
        client = SecClient(max_alter=timedelta(days=1))
        cache = sec_cache()
        faelle = []
        ablage = SCHICHT / "acht_k"
        for z in offen.itertuples():
            fakten = lade_aktienfakten([z.cik], cache=cache, mit_quartalen=True)
            art, faktor, bem = einordnen_automatisch(fakten, splits[z.ticker], z.datum)
            subs = gezielt.einreichungen(client, [z.cik])
            acht = []
            for e in acht_k_im_fenster(subs, z.cik, z.datum).sort_values("datum").itertuples():
                doks = _dokumente(client, z.cik, e.accn, ablage, gezielt.haupt_und_pressemitteilungen)
                acht.append({"datum": e.datum, "accn": e.accn, "items": e.items,
                             "fundstellen": None if doks is None else fundstellen(doks)})
            faelle.append({**z._asdict(), "sec_art": art, "sec_faktor": faktor, "sec_bemerkung": bem,
                           "kurs": kurs_am_ereignis(kurse[z.ticker], z.datum), "acht_k": acht})
            print(f"{z.ticker} {z.datum.date()} {z.faktor:g}: {art} ({bem}); 8-K {len(acht)}", flush=True)
        erwartet = []
        for e in arg.erwartet:
            t, _, d = e.partition("=")
            tag = pd.Timestamp(d)
            k = kurse.get(t)
            hat = k is not None and bool(((k["split"].fillna(0) > 0) & (k.index >= tag)).any())
            if not hat:
                erwartet.append({"ticker": t, "cik": cik_je_ticker.get(t), "datum": tag,
                                 "letzter_kurs": str(k.index.max().date()) if k is not None and len(k) else "keiner"})
    text = bericht(faelle, erwartet, pd.Timestamp.now().strftime("%d.%m.%Y %H:%M"))
    ziel = BERICHTE / f"{date.today().isoformat()}_abspaltungen_betrieb_einordnung.md"
    ziel.write_text(text, encoding="utf-8")
    print(f"Bericht: {ziel}; Fälle {len(faelle)}, erwartet ohne Ereignis {len(erwartet)}; Abruffehler {gezielt.ABRUFFEHLER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
