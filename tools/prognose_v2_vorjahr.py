"""Wie oft weicht das gemeldete Vorjahr vom zuerst gemeldeten Wert ab? (docs/PROGNOSE.md, E3 „Vergleichbares Vorjahr“). Ohne Netz, nur Anzahlen,
keine Beträge, keine Richtung, keine Signale. Voraussetzung: tools/prognose_v2_rohdaten.py --fakten ist durchgelaufen.

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_vorjahr.py
"""
from __future__ import annotations

import gzip
import json

import pandas as pd

from tradingbot.daten.sec import cik10
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import v2_vorjahr as vj
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren

ORDNER = PROJEKT_WURZEL / "daten" / "prognose"


def main() -> None:
    fehlerausgabe_sperren()
    v2, fk = lade_konfiguration("prognose_v2"), lade_konfiguration("fundamental")
    grenzen, haupt = tuple(v2["vorjahr_zaehlung"]["grenzen"]), v2["vorjahr_zaehlung"]["hauptgrenze"]
    begriffe = {p: list(fk["kennzahlen"][p]["konzepte"]) for p in {*vj.POSTEN, *vj.FUER_JAHR}}
    begriffe["langfristige_finanzschulden"] += fk["bewertung_korrektur"]["zusaetzliche_konzepte"]["langfristige_finanzschulden"]
    alt = {int(z["neu"]): int(z["alt"]) for z in v2["nachfolger"]}
    m = pd.read_csv(ORDNER / "v2_universum" / "mitglieder.csv", parse_dates=["stichtag"])
    meldungen = pd.read_csv(ORDNER / "v2_rohdaten" / "meldungen.csv.gz", dtype=str)
    kauf = meldungen[meldungen["form"].str.startswith("8-K") & meldungen["items"].fillna("").str.contains(r"\b2\.01\b")]
    kauf = pd.to_datetime(kauf["meldedatum"]).groupby(kauf["cik"].astype(int)).apply(list).to_dict()
    teile, ohne_datei, stichtage = [], 0, 0
    for cik, g in m.groupby("cik"):
        nummern = [cik] + ([alt[cik]] if cik in alt else [])
        pfade = [p for n in nummern if (p := ORDNER / "v2_rohdaten" / "fakten" / f"CIK{cik10(n)}.json.gz").exists()]
        if not pfade:
            ohne_datei += 1
            continue
        e = vj.vergleiche(vj.zeilen([json.loads(gzip.decompress(p.read_bytes())) for p in pfade], begriffe, v2["rohdaten"]["bis"]), grenzen)
        jahre = e[["ende", "bericht"]].drop_duplicates()
        genutzt = pd.Series([vj.geltendes_jahr(jahre, d) for d in g["stichtag"]]).dropna().value_counts()
        stichtage += len(g)
        e = e[e["ende"].isin(genutzt.index)]
        tage = [x for n in nummern for x in kauf.get(n, [])]
        teile.append(e.assign(cik=cik, stichtage=e["ende"].map(genutzt),
                              acht_k=[any(b - pd.DateOffset(months=15) <= x <= b for x in tage) for b in e["bericht"]]))
    e = pd.concat(teile, ignore_index=True)
    jahr = ["cik", "ende"]
    alle = e.drop_duplicates(jahr)
    print(f"Firmen {m['cik'].nunique()}, ohne Abschlussdatei {ohne_datei}; Firma-Stichtage {stichtage}, davon mit vergleichbarem Jahrespaar "
          f"{int(alle['stichtage'].sum())}; Firmenjahre {len(alle)}")
    p = e[e["posten"] != "bilanzsumme_t2"]
    tabelle = p.groupby("posten")["status"].value_counts().unstack(fill_value=0)
    for g in grenzen:
        tabelle[f"über {g:.0%}"] = p[p[f"ueber_{g:g}"]].groupby("posten").size()
    h = f"ueber_{haupt:g}"
    tabelle["davon anderer Begriff"] = p[p[h] & p["anderer_begriff"]].groupby("posten").size()
    print(tabelle.fillna(0).astype(int).to_string())
    for g in grenzen:
        x = p[p[f"ueber_{g:g}"]].drop_duplicates(jahr)
        print(f"mindestens ein Posten über {g:.0%}: {len(x)} Firmenjahre ({len(x) / len(alle):.1%}), {x['cik'].nunique()} Firmen, "
              f"{int(x['stichtage'].sum())} Firma-Stichtage ({x['stichtage'].sum() / stichtage:.1%}); davon mit 8-K zu Kauf oder Verkauf (Punkt 2.01) "
              f"{int(x['acht_k'].sum())}")
    t2 = e[e["posten"] == "bilanzsumme_t2"]
    print("Bilanzsumme von vor zwei Jahren im selben Bericht:", int((t2["status"] == "im Bericht").sum()), "von", len(t2))


if __name__ == "__main__":
    main()
