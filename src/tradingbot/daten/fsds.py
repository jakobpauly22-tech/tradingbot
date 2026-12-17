"""FSDS-Gegenprobe der ergänzten Einreichungen (SEC-Lücke A2, Umsetzungsplan Schritt 5; Festlegung Jakob 25.11.2026,
Plan 01.12.2026, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“, Unterabschnitt
„FSDS-Gegenprobe“).

Zweck: Die Werte, die der Leser `daten/xbrl_instanz.py` aus der Instanz einer Einreichung ergänzt, werden gegen die
Financial Statement Data Sets (FSDS) der SEC geprüft, sobald das Quartal erscheint. Beide stammen aus derselben
Instanz; die Gegenprobe prüft also den eigenen Leser, nicht die Firma. Nichts wird überschrieben: gleich → vermerken,
abweichend → Meldung (Telegram, Entscheidung durch Jakob, A5), „fehlt“ und „nicht eindeutig“ nur im Protokoll.

Regeln (festgelegt vor dem Code; Readme `readme.htm` im Zip 2026q3, am 17.12.2026 gelesen):
- **Datei:** `https://www.sec.gov/files/dera/data/financial-statement-data-sets/<JJJJqN>.zip`, Quartal des `filed`.
  Behalten werden nur der Auszug der betroffenen Zeilen aus `sub.txt` und `num.txt` sowie SHA-256 und Größe des Zips,
  das Zip selbst nicht (A6).
- **Einreichung:** `sub.txt` mit `adsh` = accn unter der Mutter-CIK (`cik`); die Mitanmelder stehen in `aciks`.
- **Fakt:** `num.txt` mit gleicher accn, `segments` und `coreg` leer (Readme: „NULL indicates the consolidated entity“),
  `tag` = Konzept, `version` mit passender Taxonomie (`us-gaap/2026` → `us-gaap`), `uom` über `UOM_ZUORDNUNG`,
  `ddate` = Periodenende der Instanz nach Rundung auf das nächste Monatsende (Readme: „rounded to the nearest month
  end“), `qtrs` = 0 bei Stichtagswerten, sonst die Dauer in Quartalen, gerundet auf die nächste ganze Zahl (Readme:
  „rounded to the nearest whole number“).
- **Toleranz:** gleich nach Rundung des Instanzwerts auf 4 Nachkommastellen (Readme: `value` „not scaled … limited to
  four digits to the right of the decimal point“, NUMERIC(28,4)), sonst keine.
- **Ergebnis je Fakt:** `gleich`, `abweichend`, `fehlt in FSDS`, `nicht eindeutig` (mehrere Zeilen auf einen Schlüssel).

**Zuordnungstabelle der Einheiten** (Schritt 5, an den Daten 2026q3 festgelegt): Für alle genutzten Begriffe
(`genutzte_begriffe`) führt `num.txt` 2026q3 nur Währungscodes nach ISO 4217 (us-gaap: 864.503 Zeilen USD, dazu CAD,
CNY, HKD, JPY, SGD u. a.) und `shares` (74.014 Zeilen), in derselben Schreibweise wie der Leser. `USD/shares` und
`pure` kommen bei den genutzten Begriffen nicht vor und stehen deshalb nicht in der Tabelle; eine Einheit ohne
Zuordnung ergibt „fehlt in FSDS“ mit Hinweis, nie einen geratenen Vergleich.

**dei-Begriffe (A7):** In `num.txt` 2026q3 stehen im ganzen Quartal nur 2 Zeilen mit Taxonomie `dei` bei genutzten
Begriffen, keine bei den Versorgern. Die Deckblatt-Aktienzahl (`dei:EntityCommonStockSharesOutstanding`) wird
deshalb nicht über FSDS geprüft; an die Stelle von C2 tritt dort die Handrechnung aus C1/C3 (A7).
"""
from __future__ import annotations

import gzip
import hashlib
import json
import zipfile
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

FSDS_URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{quartal}.zip"
SUB_SPALTEN = ["adsh", "cik", "name", "form", "period", "fy", "fp", "filed", "nciks", "aciks"]
NUM_SPALTEN = ["adsh", "tag", "version", "ddate", "qtrs", "uom", "segments", "coreg", "value"]

# Einheit des Lesers → `uom` in num.txt (an den Daten 2026q3 festgelegt, Moduldoku)
WAEHRUNGEN = ("USD", "EUR", "CAD", "GBP", "CHF", "JPY", "CNY", "HKD", "SGD", "AUD", "INR", "MYR", "SEK", "MXN", "BRL")
UOM_ZUORDNUNG = {**{w: w for w in WAEHRUNGEN}, "shares": "shares"}

GLEICH, ABWEICHEND, FEHLT, NICHT_EINDEUTIG = "gleich", "abweichend", "fehlt in FSDS", "nicht eindeutig"
TAGE_JE_QUARTAL = 365.25 / 4


def quartal_der_einreichung(filed) -> str:
    """FSDS-Quartal eines Einreichungstags: 2026-07-30 → „2026q3“."""
    t = pd.Timestamp(filed)
    return f"{t.year}q{t.quarter}"


def fsds_url(quartal: str) -> str:
    return FSDS_URL.format(quartal=quartal)


def monatsende_runden(datum) -> pd.Timestamp:
    """Nächstes Monatsende (Readme: ddate „rounded to the nearest month end“). Bei gleichem Abstand gilt das spätere
    Monatsende. 2026-03-28 → 2026-03-31; 2026-04-02 → 2026-03-31; 2026-06-30 → 2026-06-30."""
    t = pd.Timestamp(datum).normalize()
    davor = t - pd.offsets.MonthEnd(1) if not t.is_month_end else t
    danach = t + pd.offsets.MonthEnd(0)
    return davor if (t - davor) < (danach - t) else danach


def quartale(start, ende) -> int:
    """Dauer in Quartalen, gerundet auf die nächste ganze Zahl (Readme: qtrs); Stichtagswert (ohne Start) → 0.
    Gezählt werden Kalendertage einschließlich beider Enden (01.01.–30.06. = 181 Tage → 2)."""
    if start is None or pd.isna(start):
        return 0
    tage = (pd.Timestamp(ende) - pd.Timestamp(start)).days + 1
    return int(Decimal(tage / TAGE_JE_QUARTAL).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def runden_4(wert) -> Decimal:
    """Instanzwert auf 4 Nachkommastellen (kaufmännisch), wie `value` in num.txt."""
    return Decimal(str(wert)).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


# --- Datei ---------------------------------------------------------------------------------------------------------
def zip_kennung(pfad: Path) -> dict:
    """SHA-256 und Größe des Zips (A6: nur diese werden vom Zip behalten)."""
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return {"sha256": h.hexdigest(), "groesse": Path(pfad).stat().st_size}


def auszug(zip_pfad: Path, accns) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Zeilen der `accns` aus `sub.txt` und `num.txt` (alle Felder als Text, leere Felder als „“). num.txt wird in
    Blöcken gelesen (2026q3: 875 MB ungepackt)."""
    accns = set(accns)
    with zipfile.ZipFile(zip_pfad) as z:
        with z.open("sub.txt") as f:
            sub = pd.read_csv(f, sep="\t", dtype=str, keep_default_na=False, usecols=SUB_SPALTEN, quoting=3)
        sub = sub[sub["adsh"].isin(accns)].reset_index(drop=True)
        teile = []
        with z.open("num.txt") as f:
            for block in pd.read_csv(f, sep="\t", dtype=str, keep_default_na=False, usecols=NUM_SPALTEN,
                                     chunksize=2_000_000, quoting=3):
                teile.append(block[block["adsh"].isin(accns)])
    num = pd.concat(teile, ignore_index=True) if teile else pd.DataFrame(columns=NUM_SPALTEN)
    return sub, num[NUM_SPALTEN]


def auszug_ablegen(ordner: Path, quartal: str, sub: pd.DataFrame, num: pd.DataFrame, kennung: dict, *, url: str,
                   abgerufen: str) -> Path:
    """Auszug ablegen: `<ordner>/<quartal>/sub.tsv.gz`, `num.tsv.gz` und zuletzt `zip.json` (SHA-256, Größe, URL,
    Abrufzeit); die JSON-Datei macht die Ablage vollständig."""
    ziel = Path(ordner) / quartal
    ziel.mkdir(parents=True, exist_ok=True)
    for name, t in (("sub", sub), ("num", num)):
        with gzip.GzipFile(ziel / f"{name}.tsv.gz", "wb", mtime=0) as f:
            f.write(t.to_csv(sep="\t", index=False).encode("utf-8"))
    (ziel / "zip.json").write_text(json.dumps({"quartal": quartal, "url": url, "abgerufen": abgerufen, **kennung},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    return ziel


# --- Abgleich ------------------------------------------------------------------------------------------------------
def einreichung_pruefen(sub: pd.DataFrame, accn: str, mutter_cik) -> tuple[bool, str]:
    """Steht die accn in sub.txt unter der Mutter-CIK? (Mitanmelder in `aciks`, nur ausgewiesen)."""
    z = sub[sub["adsh"] == accn]
    if z.empty:
        return False, "nicht in sub.txt"
    if len(z) > 1:
        return False, f"{len(z)} Zeilen in sub.txt"
    z = z.iloc[0]
    if int(z["cik"]) != int(mutter_cik):
        return False, f"in sub.txt unter CIK {z['cik']}, nicht unter der Mutter-CIK {int(mutter_cik)}"
    return True, f"unter Mutter-CIK {int(mutter_cik)}; Mitanmelder (aciks): {z['aciks'] or '–'}"


def abgleich(fakten: pd.DataFrame, num: pd.DataFrame, accn: str) -> pd.DataFrame:
    """Je Fakt der Ergänzung (Format `fakten_tabelle`, eine accn) das Ergebnis gegen num.txt (Regeln Moduldoku).
    Rückgabe: die Fakten mit `ddate`, `qtrs`, `uom`, `fsds_wert` (Text) und `ergebnis`, `hinweis`."""
    n = num[(num["adsh"] == accn) & (num["segments"] == "") & (num["coreg"] == "")].copy()
    n["taxonomie"] = n["version"].str.split("/").str[0]
    gruppen = {k: g for k, g in n.groupby(["taxonomie", "tag", "uom", "ddate", "qtrs"])}
    zeilen = []
    for _, f in fakten.iterrows():
        start = f["start"] if pd.notna(f["start"]) else None
        ddate = monatsende_runden(f["ende"]).strftime("%Y%m%d")
        qtrs = str(quartale(start, f["ende"]))
        uom = UOM_ZUORDNUNG.get(f["einheit"])
        ergebnis, hinweis, fsds_wert = None, "", ""
        if uom is None:
            ergebnis, hinweis = FEHLT, f"Einheit {f['einheit']} ohne Zuordnung"
        else:
            g = gruppen.get((f["taxonomie"], f["konzept"], uom, ddate, qtrs))
            if g is None:
                ergebnis = FEHLT
            elif len(g) > 1:
                ergebnis, fsds_wert = NICHT_EINDEUTIG, " | ".join(g["value"])
                hinweis = f"{len(g)} Zeilen auf den Schlüssel"
            else:
                fsds_wert = g["value"].iloc[0]
                try:
                    gleich = Decimal(fsds_wert) == runden_4(f["wert"])
                except InvalidOperation:
                    gleich, hinweis = False, "FSDS-Wert keine Zahl"
                ergebnis = GLEICH if gleich else ABWEICHEND
        zeilen.append({**f.to_dict(), "ddate": ddate, "qtrs": qtrs, "uom": uom or "", "fsds_wert": fsds_wert,
                       "ergebnis": ergebnis, "hinweis": hinweis})
    spalten = list(fakten.columns) + ["ddate", "qtrs", "uom", "fsds_wert", "ergebnis", "hinweis"]
    return pd.DataFrame(zeilen, columns=spalten)
