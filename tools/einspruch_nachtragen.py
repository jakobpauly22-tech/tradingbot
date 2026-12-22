r"""Einspruch (nur Protokoll) außerhalb der Oberfläche vermerken (docs/BETRIEB.md, Nachtrag Einspruch-Protokoll, E1–E4).
Liest das echte Journal nur lesend, schreibt nur daten/betrieb/einsprueche.jsonl (anhängend). Kein Gateway, keine Wirkung.

  .venv\Scripts\python tools\einspruch_nachtragen.py --liste
  .venv\Scripts\python tools\einspruch_nachtragen.py --vorschlag momentum-20261215-IUSA.DE-V --grund "Kosten" --text "…"
  .venv\Scripts\python tools\einspruch_nachtragen.py --zuruecknehmen momentum-20261215-IUSA.DE-V
  .venv\Scripts\python tools\einspruch_nachtragen.py --altfaelle      einmalig die vier Altfälle vom 15.12.2026 (Jakob 22.12.2026)
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ALTFAELLE = ("crossover-20261215-EUNN.DE-V", "crossover-20261215-IUSA.DE-V", "momentum-20261215-EUNM.DE-V", "momentum-20261215-IUSA.DE-V")
VERMERK_ALT = "nachträglich, Ergebnis teils bekannt"
TEXT_ALT = "Altfall, ohne Grundangabe nachgetragen"


def _zeilen(journal, ids) -> dict[str, dict]:
    db = sqlite3.connect(journal.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        return {i: dict(z) for i in ids if (z := db.execute("SELECT * FROM vorschlaege WHERE id=?", (i,)).fetchone()) is not None}
    finally:
        db.close()


def altfaelle(protokoll, journal, jetzt: datetime) -> list[str]:
    """Die vier Altfälle, jeder höchstens einmal; fehlt einer im Journal, wird keiner geschrieben."""
    v = _zeilen(journal, ALTFAELLE)
    if len(v) != len(ALTFAELLE):
        raise ValueError(f"nicht im Journal: {sorted(set(ALTFAELLE) - set(v))}")
    schon = protokoll.stand()
    from tradingbot.betrieb.einspruch import SONSTIGES

    return [f"schon vermerkt: {i}" if i in schon else protokoll.eintragen(v[i], SONSTIGES, TEXT_ALT, jetzt, vermerk=VERMERK_ALT)
            for i in ALTFAELLE]


def main(argv=None) -> int:
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb.einspruch import DATEI, GRUENDE, Protokoll
    from tradingbot.betrieb.speicher import betriebspfad

    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    was = a.add_mutually_exclusive_group(required=True)
    was.add_argument("--liste", action="store_true")
    was.add_argument("--altfaelle", action="store_true")
    was.add_argument("--vorschlag")
    was.add_argument("--zuruecknehmen", metavar="VORSCHLAG")
    a.add_argument("--grund", choices=GRUENDE)
    a.add_argument("--text", default="")
    a.add_argument("--vermerk", default="", help="ersetzt den bisherigen Vermerk; der alte Satz bleibt in der Datei")
    arg = a.parse_args(argv)
    jetzt = datetime.now(ZoneInfo("Europe/Berlin"))
    with betriebsmodus("Einspruch-Protokoll (Werkzeug)"):
        p, journal = Protokoll(betriebspfad(DATEI)), betriebspfad("journal.sqlite")
        try:
            if arg.altfaelle:
                print("\n".join(altfaelle(p, journal, jetzt)))
            elif arg.zuruecknehmen:
                print(p.zuruecknehmen(arg.zuruecknehmen, jetzt))
            elif arg.vorschlag:
                v = _zeilen(journal, [arg.vorschlag])
                if not v:
                    raise ValueError(f"nicht im Journal: {arg.vorschlag}")
                print(p.eintragen(v[arg.vorschlag], arg.grund, arg.text, jetzt, vermerk=arg.vermerk))
            else:
                for i, e in p.stand().items():
                    print(f"{i}: {e['grund']}{' – ' + e['text'] if e['text'] else ''}{' [' + e['vermerk'] + ']' if e['vermerk'] else ''}; {e['zeit'][:16]}"
                          f"{', nachträglich' if e['nachtraeglich'] else ''}{', zurückgenommen (zählt weiter)' if e['zurueckgenommen'] else ''}")
        except ValueError as f:
            print(f"ABGEBROCHEN: {f}")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
