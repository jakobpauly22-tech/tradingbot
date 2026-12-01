r"""Probe-Instanzen der SEC-Lücke A2 abrufen und verkleinerte Testdateien erzeugen (Umsetzungsplan Schritt 1, Jakob
01.12.2026, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“).

Nur lesend gegenüber allen Caches: Abrufe gehen in eine eigene Ablage `daten/sec_ergaenzung_probe/<accn>/` (index.json und
Instanz `*_htm.xml`), nie in den Entwicklungs- oder Betriebs-Cache. Drossel und User-Agent wie beim SEC-Lauf (SecClient,
höchstens 8 Anfragen je Sekunde, SEC_USER_AGENT aus .env).

  .venv\Scripts\python tools\sec_instanz_probe.py abrufen            Probe-Einreichungen laden (vorhandene bleiben)
  .venv\Scripts\python tools\sec_instanz_probe.py vorpruefung        Identifier und EntityCentralIndexKey je Instanz
  .venv\Scripts\python tools\sec_instanz_probe.py testdateien        verkleinerte Testdateien nach tests/daten/xbrl/ (gzip)

Verkleinert heißt: alle Kontexte und Einheiten, aber nur die Fakten der genutzten Begriffe (config/fundamental.yaml),
dazu die dei-Angaben des Deckblatts. Mit Dimension bleiben sie erhalten (Gegenfälle des Konzernfilters).
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from tradingbot.konfiguration import PROJEKT_WURZEL

ABLAGE = PROJEKT_WURZEL / "daten" / "sec_ergaenzung_probe"
TESTDATEN = PROJEKT_WURZEL / "tests" / "daten" / "xbrl"

# (Mutter-CIK, accn, Beschreibung): A2-Fälle der Probe vom 25.11.2026 und je ein 10-K vom Februar 2026 (in den companyfacts)
PROBE = [
    (936340, "0000936340-26-000146", "DTE 10-Q Juli 2026 (A2, unter DTE Electric)"),
    (936340, "0000936340-26-000054", "DTE 10-K Februar 2026 (in den companyfacts)"),
    (92122, "0000092122-26-000054", "Southern 10-Q Juli 2026 (A2, unter Southern Company Gas)"),
    (92122, "0000092122-26-000069", "Southern 10-Q Oktober 2026 (A2, unter Mississippi Power)"),
    (92122, "0000092122-26-000006", "Southern 10-K Februar 2026 (in den companyfacts)"),
]


def instanzdatei(accn: str) -> Path | None:
    treffer = sorted((ABLAGE / accn).glob("*_htm.xml"))
    return treffer[0] if len(treffer) == 1 else None


def abrufen() -> int:
    from tradingbot.daten.sec import SEC_WWW, SecClient

    client = SecClient(cache_wurzel=ABLAGE / "_unbenutzt")       # nur text_holen/_holen, kein Cache-Zugriff
    for cik, accn, text in PROBE:
        ordner = ABLAGE / accn
        if instanzdatei(accn) is not None:
            print(f"vorhanden: {accn} {text}")
            continue
        ordner.mkdir(parents=True, exist_ok=True)
        basis = f"{SEC_WWW}/Archives/edgar/data/{cik}/{accn.replace('-', '')}"
        index = client._holen(f"{basis}/index.json")
        (ordner / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
        namen = [e["name"] for e in index["directory"]["item"] if e["name"].endswith("_htm.xml")]
        if len(namen) != 1:
            print(f"FEHLER {accn}: {len(namen)} Dateien *_htm.xml ({namen})")
            continue
        with (ordner / namen[0]).open("w", encoding="utf-8", newline="") as f:   # Zeilenenden unverändert
            f.write(client.text_holen(f"{basis}/{namen[0]}"))
        print(f"geladen: {accn} {namen[0]} – {text}")
    return 0


def vorpruefung() -> int:
    from tradingbot.daten.xbrl_instanz import vorpruefung as pruefe

    ok = True
    for cik, accn, text in PROBE:
        datei = instanzdatei(accn)
        if datei is None:
            print(f"{accn}: keine Instanz abgelegt")
            ok = False
            continue
        e = pruefe(datei.read_bytes(), cik)
        print(f"{text}\n  {accn} {datei.name}: {e}")
        ok &= e["bestanden"]
    return 0 if ok else 1


def testdateien() -> int:
    from tradingbot.daten.xbrl_instanz import genutzte_begriffe, verkleinern
    from tradingbot.konfiguration import lade_konfiguration

    begriffe = genutzte_begriffe(lade_konfiguration("fundamental"))
    TESTDATEN.mkdir(parents=True, exist_ok=True)
    for cik, accn, text in PROBE:
        datei = instanzdatei(accn)
        if datei is None:
            continue
        klein = verkleinern(datei.read_bytes(), begriffe)
        ziel = TESTDATEN / f"{accn}.xml.gz"
        ziel.write_bytes(gzip.compress(klein, mtime=0))        # mtime=0: gleiche Bytes bei gleichem Inhalt
        print(f"{ziel.relative_to(PROJEKT_WURZEL)}: {ziel.stat().st_size / 1e3:,.0f} kB gepackt, {len(klein) / 1e3:,.0f} kB entpackt (aus {datei.stat().st_size / 1e6:,.1f} MB)")
    return 0


def main(argv=None) -> int:
    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser()
    a.add_argument("befehl", choices=["abrufen", "vorpruefung", "testdateien"])
    arg = a.parse_args(argv)
    return {"abrufen": abrufen, "vorpruefung": vorpruefung, "testdateien": testdateien}[arg.befehl]()


if __name__ == "__main__":
    sys.exit(main())
