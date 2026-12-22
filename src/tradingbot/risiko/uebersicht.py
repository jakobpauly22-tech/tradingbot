"""Risiko-Übersicht als Ganzes (docs/RISIKO_UEBERSICHT.md, Abschnitte 1–10; Schritt 4, Plan freigegeben von Jakob
30.11.2026 mit B1–B5). Gemeinsamer Kern für den Tageslauf und `tools/risiko_uebersicht.py`.

Reine Auswertung: liest das Journal nur, schreibt nur in die eigene Ablage `daten/betrieb/risiko/` (in der Probe über
`schreibpfad` in die Schicht). Keine Wirkung auf Vorschläge, Urteile, Freigaben, Orders oder Journal.

- Bewertungsbasis je Buch aus dem Journal mit den Kursen und Devisenkursen des Laufs (`erg.kurse_eur`, `erg.fx`), damit
  die Summe gleich dem gespeicherten Buchwert ist. Abweichung über `buchwert_meldung_ab_eur` (0,05 €, B5) → Meldung,
  nie angleichen, kein Stopp.
- Klumpen (Abschnitt 5), VaR/ES (Abschnitt 6) und Stress (Abschnitt 7) je Buch und je Gesamtblock.
- Ablage `uebersicht.parquet` (B1): eine Zeile je Tag × Buch/Block × Kennzahl, Anteile je Dimension als
  `anteil:<dimension>:<ausprägung>`; `stress.parquet` wie in Schritt 3. Ein zweiter Lauf am selben Tag ersetzt die Zeilen.
- Laufende VaR-Kontrolle (Abschnitt 6, B2): Wertänderung des Buchs vom Vortag (vorheriger Xetra-Handelstag) zum Tag gegen
  den VaR(1 Tag, 99 %) des Vortags. Ausgeschlossen, mit Grund je Tag: kein Buchwert am Vortag, kein VaR vom Vortag,
  Ausführung oder Devisentausch am Vortag oder Tag (konservativ: Orders vom Abend des Vortags werden am Tag ausgeführt),
  Kassenbuchung (Dividende, Ersatzzahlung, Ein- oder Auszahlung) oder Dividende mit Gutschrift am Vortag oder Tag,
  gebuchte Kapitalmaßnahme im selben Zeitraum. Nur Ablage, Anzeige erst in Schritt 5.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from tradingbot.betrieb.kalender import ist_handelstag
from tradingbot.risiko import klumpen, stress as rs, var as rv

SPALTEN = ["tag", "buch", "art", "kennzahl", "wert", "text"]


@dataclass
class Uebersicht:
    stichtag: pd.Timestamp
    basen: dict = field(default_factory=dict)                 # Buch → Basis
    bloecke: dict = field(default_factory=dict)               # real | skalierung → Basis
    var: dict = field(default_factory=dict)                   # Name → VarErgebnis
    stress: dict = field(default_factory=dict)                # Name → [StressErgebnis je Szenario]
    kontrolle: dict = field(default_factory=dict)             # Buch → VaR-Kontrolle
    abgleich: dict = field(default_factory=dict)              # Buch → (gespeichert, Unterschied)
    meldungen: list[str] = field(default_factory=list)        # für den Bericht
    hinweise: list[str] = field(default_factory=list)
    dauer: float = 0.0


def vortag(tag) -> pd.Timestamp:
    """Vorheriger Xetra-Handelstag."""
    d = pd.Timestamp(tag).date() - timedelta(days=1)
    while not ist_handelstag("xetra", d):
        d -= timedelta(days=1)
    return pd.Timestamp(d)


def ausschlussgruende(journal, buch: str, tag) -> list[str]:
    """Gründe, den Tag aus der VaR-Kontrolle auszuschließen (B2), ohne die Prüfung von Buchwert und VaR des Vortags."""
    v, t = f"{vortag(tag):%Y-%m-%d}", f"{pd.Timestamp(tag):%Y-%m-%d}"
    db, gruende = journal.db, []
    n = db.execute("SELECT COUNT(*) FROM ausfuehrungen WHERE buch=? AND substr(zeit,1,10) BETWEEN ? AND ?", (buch, v, t)).fetchone()[0]
    if n:
        gruende.append(f"Ausführung ({n})")
    n = db.execute("SELECT COUNT(*) FROM tausche WHERE buch=? AND substr(zeit,1,10) BETWEEN ? AND ?", (buch, v, t)).fetchone()[0]
    if n:
        gruende.append(f"Devisentausch ({n})")
    arten = sorted({z[0] for z in db.execute(
        "SELECT art FROM kassenbuchungen WHERE buch=? AND (substr(COALESCE(zahltag,''),1,10) BETWEEN ? AND ? "
        "OR substr(gebucht,1,10) BETWEEN ? AND ?)", (buch, v, t, v, t))})
    if arten:
        gruende.append(f"Kassenbuchung ({', '.join(arten)})")
    if db.execute("SELECT 1 FROM dividenden WHERE buch=? AND ex_tag BETWEEN ? AND ? LIMIT 1", (buch, v, t)).fetchone():
        gruende.append("Dividende")
    if db.execute("SELECT 1 FROM kapitalmassnahmen WHERE buch=? AND status='gebucht' AND (substr(COALESCE(tag,''),1,10) BETWEEN ? AND ? "
                  "OR substr(COALESCE(aktualisiert,''),1,10) BETWEEN ? AND ?) LIMIT 1", (buch, v, t, v, t)).fetchone():
        gruende.append("Kapitalmaßnahme")
    return gruende


def var_kontrolle(journal, buch: str, tag, wert_heute: float, var_vortag: float | None) -> dict:
    """Überschreitung des VaR(1 Tag, 99 %) vom Vortag (B2). `ueberschreitung` nan, wenn ausgeschlossen."""
    v = vortag(tag)
    z = journal.db.execute("SELECT wert FROM buchwerte WHERE buch=? AND tag=?", (buch, f"{v:%Y-%m-%d}")).fetchone()
    gruende = []
    if z is None:
        gruende.append(f"kein Tageslauf (Buchwert) am Vortag {v:%d.%m.%Y}")
    if var_vortag is None or not np.isfinite(var_vortag):
        gruende.append("kein VaR vom Vortag")
    gruende += ausschlussgruende(journal, buch, tag)
    aenderung = wert_heute - z["wert"] if z is not None else float("nan")
    erg = {"vortag": v, "wertaenderung": aenderung, "var_vortag": var_vortag if var_vortag is not None else float("nan"),
           "ausschluss": "; ".join(gruende) or None}
    erg["ueberschreitung"] = float("nan") if gruende else float(-aenderung > var_vortag)
    return erg


def _var_vortag(vorige: pd.DataFrame | None, buch: str, tag) -> float | None:
    if vorige is None or vorige.empty:
        return None
    z = vorige[(vorige["tag"] == f"{vortag(tag):%Y-%m-%d}") & (vorige["buch"] == buch) & (vorige["kennzahl"] == "var_1_99")]
    return None if z.empty else float(z["wert"].iloc[-1])


def berechnen(journal, kurse_eur: dict, fx: dict, stichtag, *, betrieb: dict, konfig: dict, zuordnen, kurse,
              vorige: pd.DataFrame | None = None) -> Uebersicht:
    """Gesamte Übersicht für einen Stichtag. `zuordnen(ticker) -> Zuordnung`, `kurse(ticker) -> DataFrame | None`
    (Kurs-Cache des Betriebs), `vorige`: bisherige Ablage (für den VaR des Vortags)."""
    start = time.perf_counter()
    tag = pd.Timestamp(stichtag)
    u = Uebersicht(tag)
    rollen = klumpen.rollen(betrieb)
    vorhanden = {z[0] for z in journal.db.execute("SELECT buch FROM buecher")}
    for buch in betrieb["buecher"]:
        if buch not in vorhanden:
            continue
        b = klumpen.buchbasis(journal, buch, {t: kurse_eur.get(t) for t in journal.bestand(buch)}, fx, rollen.get(buch), zuordnen)
        u.basen[buch] = b
        z = journal.db.execute("SELECT wert FROM buchwerte WHERE buch=? AND tag=?", (buch, f"{tag:%Y-%m-%d}")).fetchone()
        gespeichert = z["wert"] if z else None
        diff = b.wert_eur - gespeichert if gespeichert is not None and b.vollstaendig else float("nan")
        u.abgleich[buch] = (gespeichert, diff)
        meldung = klumpen.buchwert_abgleich(b, gespeichert, konfig["buchwert_meldung_ab_eur"])
        if meldung:
            u.meldungen.append(meldung)
    u.bloecke = klumpen.bloecke(u.basen, betrieb)
    vorg = rv.vorgaenger_aus_journal(journal)
    etfs, sk = konfig["etfs"], konfig["stress"]
    szenarien = rs.szenarien_aus_konfig(konfig)
    for name, b in [*u.basen.items(), *((b.name, b) for b in u.bloecke.values())]:
        v = rv.var_es(b, kurse, tag, etfs=etfs, vorgaenger=vorg)
        u.var[name] = v
        u.stress[name] = [rs.stress(b, sz, kurse, etfs=etfs, vorgaenger=vorg, var_erg=v, luecke_schwelle=sk["luecke_schwelle"],
                                    luecke_schwelle_positionen=sk["luecke_schwelle_positionen"],
                                    sprung_schwelle=sk["sprung_schwelle"], titel_hinweise=sk.get("titel_hinweise"))
                          for sz in szenarien]
        for h in v.hinweise + [h for e in u.stress[name] for h in e.hinweise]:
            if h not in u.hinweise:
                u.hinweise.append(h)
    for buch, b in u.basen.items():
        u.kontrolle[buch] = var_kontrolle(journal, buch, tag, b.wert_eur, _var_vortag(vorige, buch, tag))
    u.dauer = time.perf_counter() - start
    return u


# --- Ablage -----------------------------------------------------------------------------------------------------------
def zeilen(u: Uebersicht) -> pd.DataFrame:
    """Lang-Format für `uebersicht.parquet` (B1)."""
    tag = f"{u.stichtag:%Y-%m-%d}"
    out: list[dict] = []

    def add(buch, art, kennzahl, wert, text=None):
        out.append({"tag": tag, "buch": buch, "art": art, "kennzahl": kennzahl,
                    "wert": float(wert) if wert is not None else float("nan"), "text": text})
    for art, gruppe in (("buch", u.basen), ("block", {b.name: b for b in u.bloecke.values()})):
        for name, b in gruppe.items():
            k = klumpen.kennzahlen(b) if b.vollstaendig else None
            add(name, art, "buchwert_eur", b.wert_eur if b.vollstaendig else None)
            if k:
                add(name, art, "kasse_eur", k["kasse_eur"])
                add(name, art, "kasse_anteil", k["kasse_anteil"])
                add(name, art, "groesste_position_anteil", k["groesste"][1] if k["groesste"] else None,
                    k["groesste"][0] if k["groesste"] else None)
                add(name, art, "top5_anteil", k["top5_anteil"])
                add(name, art, "hhi", k["hhi"])
                add(name, art, "effektive_titel", k["effektive_titel"])
                add(name, art, "kasse_fremd_unterschied_eur", k["kasse_fremd_unterschied_eur"])
                for dim, reihe in k["anteile"].items():
                    for auspraegung, anteil in reihe.items():
                        add(name, art, f"anteil:{dim}:{auspraegung}", anteil)
            if art == "buch":
                gespeichert, diff = u.abgleich.get(name, (None, float("nan")))
                add(name, art, "buchwert_gespeichert_eur", gespeichert)
                add(name, art, "buchwert_unterschied_eur", diff)
            v = u.var.get(name)
            if v is not None:
                add(name, art, "var_status", None, v.status)
                add(name, art, "var_ersatz_anteil", v.ersatz_anteil)
                for (h, a), kz in v.kennzahlen.items():
                    add(name, art, f"var_{h}_{round(a * 100)}", kz["var"], "unsicher" if kz["unsicher"] else None)
                    add(name, art, f"es_{h}_{round(a * 100)}", kz["es"], "unsicher" if kz["unsicher"] else None)
                for a, w in v.wurzel10_var.items():
                    add(name, art, f"wurzel10_var_1_{round(a * 100)}", w)
                add(name, art, "sigma_guv_1", v.sigma_guv_1)
            if art == "buch" and name in u.kontrolle:
                kt = u.kontrolle[name]
                add(name, art, "kontrolle_wertaenderung_eur", kt["wertaenderung"], f"Vortag {kt['vortag']:%Y-%m-%d}")
                add(name, art, "kontrolle_var_vortag_eur", kt["var_vortag"])
                add(name, art, "kontrolle_ueberschreitung", kt["ueberschreitung"], kt["ausschluss"])
    return pd.DataFrame(out, columns=SPALTEN)


def stress_zeilen(u: Uebersicht) -> pd.DataFrame:
    return rs.zeilen(u.stichtag, [e for liste in u.stress.values() for e in liste])


def lesen(pfad: Path) -> pd.DataFrame | None:
    from tradingbot.daten.schicht import lesepfad

    quelle = lesepfad(Path(pfad))
    return pd.read_parquet(quelle) if quelle.exists() else None


def ablegen(u: Uebersicht, ordner: Path, zusatz: pd.DataFrame | None = None) -> tuple[Path, Path]:
    """Schreibt `uebersicht.parquet` und `stress.parquet` in `ordner` (Betrieb: daten/betrieb/risiko); Probe: Schicht.
    `zusatz`: weitere Zeilen desselben Tags (Schwellen, Schritt 5)."""
    df = zeilen(u) if zusatz is None or zusatz.empty else pd.concat([zeilen(u), zusatz], ignore_index=True)
    return rs.speichern(df, Path(ordner) / "uebersicht.parquet"), rs.speichern(stress_zeilen(u), Path(ordner) / "stress.parquet")


# --- Bericht ----------------------------------------------------------------------------------------------------------
def _eur(x) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{x:,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")


def _proz(x) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{x * 100:.1f} %".replace(".", ",")


def berichtszeilen(u: Uebersicht) -> list[str]:
    """Abschnitt „Risiko-Übersicht“ im Bericht des Tageslaufs (nur Bericht, nie Kurzfassung oder Telegram)."""
    zeilen = [f"Risiko-Übersicht (Stichtag {u.stichtag:%d.%m.%Y}, {u.dauer:.1f} s; nur Anzeige, ohne Wirkung):"]
    for name, b in [*u.basen.items(), *((b.name, b) for b in u.bloecke.values())]:
        v = u.var.get(name)
        k1 = v.kennzahlen.get((1, 0.95)) if v else None
        k10 = v.kennzahlen.get((10, 0.99)) if v else None
        stress_txt = []
        for e in u.stress.get(name, []):
            if e.status in (rs.NICHT_AUSSAGEKRAEFTIG, rs.NICHT_BERECHENBAR):
                stress_txt.append(f"{e.szenario} {e.status}")
            else:
                stress_txt.append(f"{e.szenario} {_proz(e.mdd_prozent)}" + (f" ({e.status})" if e.status != rs.OK else ""))
        zeilen.append(f"  {name}: Wert {_eur(b.wert_eur)}; VaR 1 T 95 % {_eur(k1['var']) if k1 else '–'}, "
                      f"ES 10 T 99 % {_eur(k10['es']) if k10 else '–'} (unsicher) [{v.status if v else '–'}]; "
                      f"Stress max. DD: {', '.join(stress_txt)}")
    zeilen.append(f"  {rs.ZEILE_2008}")
    zeilen += [f"  {m}" for m in u.meldungen]
    return zeilen
