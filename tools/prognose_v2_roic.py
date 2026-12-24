"""Bei wie vielen Firma-Stichtagen ist die ROIC berechenbar, wo ist das investierte Kapital nicht größer als 0? (docs/PROGNOSE.md, E3, zweite
Regel). Ohne Netz, nur Anzahlen, keine Beträge. Voraussetzung: tools/prognose_v2_rohdaten.py --fakten ist durchgelaufen.

Aufruf:  .venv\\Scripts\\python tools/prognose_v2_roic.py
"""
from __future__ import annotations

import gzip
import json
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from tradingbot.daten.sec import cik10, erstmeldungen, fakten_tabelle
from tradingbot.engines.fundamental import cashflow
from tradingbot.engines.fundamental.kennzahlen import zusammenlegen
from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration
from tradingbot.prognose import v2_roic
from tradingbot.prognose.nur_zaehlen import fehlerausgabe_sperren

ORDNER = PROJEKT_WURZEL / "daten" / "prognose"


def firma(auftrag: tuple[int, list[int], list[pd.Timestamp]]) -> list[tuple]:
    """(cik, Stichtag, Lage) je Stichtag, Wissensstand des Stichtags."""
    fehlerausgabe_sperren()
    cik, nummern, stichtage = auftrag
    fk, cf = lade_konfiguration("fundamental"), lade_konfiguration("cashflow")
    teile = [erstmeldungen(fakten_tabelle(json.loads(gzip.decompress(p.read_bytes())))) for n in nummern
             if (p := ORDNER / "v2_rohdaten" / "fakten" / f"CIK{cik10(n)}.json.gz").exists()]
    teile = [t for t in teile if len(t)]
    if not teile:
        return [(cik, d, v2_roic.KEIN_ABSCHLUSS) for d in stichtage]
    erst = zusammenlegen(teile) if len(teile) > 1 else teile[0]
    k = fk["bewertung_korrektur"]
    werte = cashflow.jahreswerte_firma(erst, cashflow.definitionen(fk["kennzahlen"], cf), korrektur=k)
    aus = []
    for d in stichtage:
        t, info = cashflow.abschluesse_am(werte, d, jahre=1, korrektur=True, aktualitaet_monate=fk["kennzahlen_regeln"]["aktualitaet_monate"])
        aus.append((cik, d, v2_roic.lage(t, info, cf["roic_steuersatz"])))
    return aus


def main() -> None:
    fehlerausgabe_sperren()
    alt = {int(z["neu"]): int(z["alt"]) for z in lade_konfiguration("prognose_v2")["nachfolger"]}
    m = pd.read_csv(ORDNER / "v2_universum" / "mitglieder.csv", parse_dates=["stichtag"])
    auftraege = [(int(c), [int(c)] + ([alt[c]] if c in alt else []), sorted(g["stichtag"])) for c, g in m.groupby("cik")]
    with ProcessPoolExecutor(4) as p:
        e = pd.DataFrame([z for r in p.map(firma, auftraege, chunksize=8) for z in r], columns=["cik", "stichtag", "lage"])
    print(f"Firma-Stichtage {len(e)}, Firmen {e['cik'].nunique()}, Stichtage {e['stichtag'].nunique()}")
    print(e.groupby("lage").agg(firma_stichtage=("cik", "size"), firmen=("cik", "nunique")).to_string())
    q = v2_roic.quoten(e)
    print(f"ROIC-Quote je Stichtag: Durchschnitt {q.mean():.1%}, niedrigste {q.min():.1%} am {q.idxmin():%d.%m.%Y}, höchste {q.max():.1%} am "
          f"{q.idxmax():%d.%m.%Y}, Stichtage unter 80 %: {(q < 0.8).sum()}")
    k = e["lage"].eq(v2_roic.KAPITAL).groupby(e["stichtag"]).mean()
    print(f"Kapital nicht größer 0 je Stichtag: Durchschnitt {k.mean():.1%}, höchste {k.max():.1%}")
    print("je Kalenderjahr:", {j: f"{x:.1%}" for j, x in q.groupby(q.index.year).mean().items()})
    print("Regel E3:", "ROIC bleibt" if q.mean() >= 0.8 else "Qualität nur Piotroski und Accruals")


if __name__ == "__main__":
    main()
