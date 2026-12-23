"""Fehlende Top 40 in der Zielliste der Vorwarnung ergänzen (daten/betrieb/abspaltung/ziele.json, Befund 23.12.2026).

Im Betrieb wurde nie eine Rangliste A gespeichert. Der Vorschlag rechnet sie deshalb mit der normalen Bewertung nach, mit den Regeln, die ab
04.01.2027 gelten, und den schon gespeicherten Daten (kein Netz, kein Gateway, eigene Probe-Schicht).

Aufruf:  .venv\\Scripts\\python tools/vorwarnung_ziele_ergaenzen.py --tag 2026-12-21               Vorschlag rechnen und zeigen, ändert nichts
         ... --schreiben                              abgelegten Vorschlag in die echte Datei übernehmen (nur nach Freigabe durch Jakob)
         --varianten A,B                              welche Listen (Standard: A)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
from datetime import datetime
from unittest import mock

import pandas as pd

from tradingbot.backtest.tresor import betriebsmodus
from tradingbot.betrieb import abspaltung_vorwarnung as av
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

PROBE = PROJEKT_WURZEL / "daten" / "betrieb" / "probe" / "vorwarnung_ziele"
VORSCHLAG = PROBE / "vorschlag.json"


def rechnen(tag: str) -> dict:
    """{Variante: {Symbol: {cik, name}}} in Rangfolge."""
    from tradingbot.daten import schicht
    from tradingbot.daten.universum import lade_universum
    from tradingbot.engines.fundamental import aktuell

    s = importlib.util.spec_from_file_location("probe_bewertung_korrektur", PROJEKT_WURZEL / "tools" / "probe_bewertung_korrektur.py")
    pb = importlib.util.module_from_spec(s)
    s.loader.exec_module(pb)
    regeln = pb.konfig_fuer(tag, True)                                      # alle Datenkorrekturen, die ab 04.01.2027 gelten
    with schicht.probe_schicht(PROBE / "schicht", leeren=True), betriebsmodus("Zielliste der Vorwarnung, Vorschlag (nur Schicht)"), \
            mock.patch.object(aktuell, "lade_konfiguration", lambda n: regeln if n == "fundamental" else lade_konfiguration(n)):
        b, _, _ = aktuell.bewertung_am(pd.Timestamp(tag), aktualisieren=False)
        u, _ = lade_universum(stand="betrieb")
    b = b[b["symbol"].notna()].set_index("symbol")
    name = {int(c): str(n) for c, n in zip(u["cik"], u["name"]) if pd.notna(c)}
    return {v: {str(t): {"cik": int(b.loc[t, "firma"]), "name": name.get(int(b.loc[t, "firma"]))}
                for t in aktuell.rangliste(b.reset_index(), v)["ticker"].head(av.TOP)} for v in av.VARIANTEN}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--tag", help="NYSE-Handelstag der Bewertung")
    p.add_argument("--varianten", default="A")
    p.add_argument("--schreiben", action="store_true")
    a = p.parse_args()
    if a.schreiben:
        vorschlag = json.loads(VORSCHLAG.read_text(encoding="utf-8"))
    elif a.tag:
        vorschlag = {"tag": a.tag, "listen": rechnen(a.tag)}
        VORSCHLAG.parent.mkdir(parents=True, exist_ok=True)
        VORSCHLAG.write_text(json.dumps(vorschlag, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        p.error("--tag oder --schreiben angeben")
    with betriebsmodus("Zielliste der Vorwarnung" + ("" if a.schreiben else " (nur lesend)")):
        neu = alt = av.lies(av.ZIELE)
        for v in a.varianten.split(","):
            neu = av.top_ergaenzen(neu, v.strip().upper(), vorschlag["listen"][v.strip().upper()], vorschlag["tag"])
        print(f"bisher: {len(alt['titel'])} Titel, {av.top_stand_text(alt)}\nneu:    {len(neu['titel'])} Titel, {av.top_stand_text(neu)}")
        print("kommt dazu:", ", ".join(sorted(set(neu["titel"]) - set(alt["titel"]))) or "–")
        print("fällt weg: ", ", ".join(sorted(set(alt["titel"]) - set(neu["titel"]))) or "–")
        if not a.schreiben:
            print("Nichts geändert.")
            return
        from tradingbot.betrieb.speicher import betriebspfad

        datei = betriebspfad(av.ZIELE)
        shutil.copy2(datei, datei.with_name(f"ziele_vor_{datetime.now():%Y-%m-%d_%H%M%S}.json"))
        av.schreibe(av.ZIELE, neu)
        print("Geschrieben, die alte Datei liegt als Kopie daneben.")


if __name__ == "__main__":
    main()
