"""Meldungen zur SEC-Aktualität im Tageslauf (SEC-Aktualisierung Schritt 3; Festlegung Jakob 23.11.2026, docs/BETRIEB.md,
Abschnitt „SEC-Aktualisierung im Betrieb“, Regel „Meldungen im Tageslauf“). Nur Meldung, nie Stopp.

- **SEC-Stand:** Das Protokoll nennt immer „SEC-Stand vom …“ (`letzter_erfolg` aus `STAND.json`), bei einem nicht
  erfolgreichen letzten Lauf auch diesen Lauf mit der Zahl der Fehler.
- **Sofortmeldung** (Telegram), wenn `letzter_erfolg` mehr als `stand_max_tage` (9) Tage zurückliegt oder `STAND.json`
  fehlt bzw. unlesbar ist. Die Bewertung läuft mit dem vorhandenen Betriebs-Cache weiter.
- **Je Firma** (am Bewertungstag der Fundamental-Bewertung): neueste Erstmeldung (`filed`) aus 10-K, 10-Q, 10-KT oder
  deren Berichtigungen (Jakob 01.12.2026, `MELDUNG_FORMULARE`) mehr als
  `meldung_max_alter_tage` (120) Tage alt → Symbol und Alter in Tagen. Die 19 Firmen mit bekannt unvollständigen
  SEC-Daten (Befund A2 vom 23.11.2026, `config/betrieb.yaml` `sec_meldungen.bekannt`) stehen als eigene Gruppe
  „bekannt“ (Jakob 24.11.2026).
- **Immer:** die Zahl der Firmen, die wegen `veraltet` aus der Bewertung fallen (bisher still).
- **SEC-Ergänzung (Lücke A2, Schritt 8, Jakob 17.12.2026):** eine Zeile aus dem Block `ergaenzung` des letzten SEC-Laufs
  (Schatten oder scharf, ergänzte Firmen, Meldungen) in Protokoll und Kurzfassung, nie Sofortmeldung (Telegram schickt
  der SEC-Lauf selbst). Die Gruppe „bekannt“ kommt aus den ergänzten Firmen (V5); `sec_meldungen.bekannt` ist nur noch
  Rückfall, solange es keine Ergänzung gibt.

Alle Zeilen außer den Sofortmeldungen gehen nur ins Protokoll, nicht nach Telegram (Jakob 24.11.2026).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from tradingbot import meldung as mld

STAND_DATEI = "STAND.json"


def stand_lesen(wurzel: Path) -> dict:
    """`STAND.json` aus der Wurzel der SEC-Rohdaten des Betriebs (über die Probe-Schicht). Wirft OSError/ValueError."""
    from tradingbot.daten.schicht import lesepfad

    return json.loads(lesepfad(Path(wurzel) / STAND_DATEI).read_text(encoding="utf-8"))


def _zeit(text) -> datetime | None:
    return datetime.fromisoformat(str(text)) if text else None


def _alter_tage(jetzt: datetime, t: datetime) -> float:
    if (jetzt.tzinfo is None) != (t.tzinfo is None):        # naive Zeit = Ortszeit des Laufs
        t = t.replace(tzinfo=jetzt.tzinfo) if t.tzinfo is None else t.astimezone(jetzt.tzinfo).replace(tzinfo=None)
    return (jetzt - t).total_seconds() / 86400


def stand_meldungen(lesen, jetzt: datetime, konfig: dict) -> tuple[list[str], list[str]]:
    """(Protokollzeilen, Sofortmeldungen) zum SEC-Stand. `lesen()` liefert den Inhalt von `STAND.json`."""
    grenze = float(konfig.get("stand_max_tage", 9))
    weiter = "Bewertung läuft mit dem vorhandenen Betriebs-Cache weiter"
    try:
        stand = lesen()
        if not isinstance(stand, dict):
            raise ValueError("kein JSON-Objekt")
    except FileNotFoundError:
        text = f"SEC-Stand unbekannt: {STAND_DATEI} fehlt (noch kein Lauf von tools/sec_aktualisieren.py) – {weiter}"
        return [mld.fehler(text)], [text]
    except (OSError, ValueError) as f:
        text = f"SEC-Stand unbekannt: {STAND_DATEI} unlesbar ({type(f).__name__}) – {weiter}"
        return [mld.fehler(text)], [text]
    zeilen, sofort = [], []
    erfolg = _zeit(stand.get("letzter_erfolg"))
    zeile = (f"SEC-Stand vom {erfolg:%d.%m.%Y %H:%M} (letzter erfolgreicher Lauf)" if erfolg
             else "SEC-Stand: noch kein erfolgreicher Lauf von tools/sec_aktualisieren.py")
    if not stand.get("erfolgreich"):
        ende = _zeit(stand.get("lauf_ende"))
        fehler = (stand.get("zusammenfassung") or {}).get("Fehler", 0)
        zeile += (f"; letzter Lauf {ende:%d.%m.%Y %H:%M} nicht erfolgreich" if ende else "; letzter Lauf nicht erfolgreich")
        zeile += f", {fehler} Fehler" + (f" ({stand['abbruch']})" if stand.get("abbruch") else "")
    alt = erfolg is None or _alter_tage(jetzt, erfolg) > grenze
    zeilen.append((mld.hinweis if alt or not stand.get("erfolgreich") else mld.info)(zeile))
    if erfolg is None:
        sofort.append(f"SEC-Stand: kein erfolgreicher Lauf in {STAND_DATEI} – {weiter}")
    else:
        alter = _alter_tage(jetzt, erfolg)
        if alter > grenze:
            sofort.append(f"SEC-Stand vom {erfolg:%d.%m.%Y} ist {alter:.0f} Tage alt (Grenze {grenze:g} Tage) – {weiter}")
    return zeilen, sofort


def ergaenzung_zeilen(stand: dict | None) -> list[str]:
    """Zeilen zur SEC-Ergänzung aus `STAND.json` (Kurzfassung und Protokoll); leer ohne Block."""
    block = (stand or {}).get("ergaenzung")
    if not isinstance(block, dict):
        return []
    zeilen = [mld.info(str(block["zeile"])) if block.get("zeile") else mld.hinweis("SEC-Ergänzung: ohne Zusammenfassung")]
    offen = block.get("sofort") or []
    if offen:
        ende = _zeit(stand.get("lauf_ende"))
        zeilen.append(mld.hinweis(f"SEC-Ergänzung: {len(offen)} Meldung(en) im SEC-Lauf" + (f" vom {ende:%d.%m.%Y}" if ende else "")
                                  + f" – {str(offen[0])[:160]}"))
    return zeilen


def bekannt_aus_stand(stand: dict | None, konfig: dict) -> dict:
    """Konfiguration der Meldungen mit der Gruppe „bekannt“ aus den ergänzten Firmen (V5); ohne Ergänzung unverändert."""
    block = (stand or {}).get("ergaenzung") or {}
    ergaenzt = block.get("ergaenzte_ciks") if isinstance(block, dict) else None
    if not ergaenzt:
        return konfig
    return {**konfig, "bekannt": {int(c): n for c, n in ergaenzt.items()},
            "bekannt_text": f"SEC ergänzt (Lücke A2, {block.get('modus') or 'Schatten'})"}


# Formulare, die als Meldung zählen (Jakob 01.12.2026, Diagnose docs/berichte/2026-12-01_sec_luecke_kandidaten_diagnose.md):
# nur Abschlüsse und ihre Berichtigungen. Prospekte und Registrierungen (424B2, S-3, S-8 …) tragen in den companyfacts nur
# Gebührenangaben (Taxonomie ffd) und haben fehlende 10-Qs verdeckt (Duke: 424B2 vom 18.11.2026, letztes 10-Q 05.05.2026).
MELDUNG_FORMULARE = frozenset({"10-K", "10-Q", "10-KT", "10-K/A", "10-Q/A", "10-KT/A"})


def neueste_meldung(erst: pd.DataFrame | None) -> pd.Timestamp | None:
    """Neueste `filed` der Erstmeldungen einer Firma (alle CIKs zusammengelegt) aus den Formularen `MELDUNG_FORMULARE`
    oder None (auch, wenn es nur Zeilen anderer Formulare gibt)."""
    if erst is None or len(erst) == 0 or "filed" not in erst or "form" not in erst:
        return None
    erst = erst[erst["form"].isin(MELDUNG_FORMULARE)]
    if len(erst) == 0:
        return None
    m = pd.to_datetime(erst["filed"]).max()
    return None if pd.isna(m) else pd.Timestamp(m)


def firmen_meldungen(sec: dict | None, tag, konfig: dict) -> list[str]:
    """Protokollzeilen aus der Bewertung: `sec` = {"firmen": [{"symbol", "ciks", "neueste" (Datum als Text)}], "veraltet": [Symbol]}
    (engines/fundamental/aktuell.bewertung_am, `attrs["sec"]`). Alter = Bewertungstag − neueste `filed` in Kalendertagen."""
    if not sec:
        return []
    tag = pd.Timestamp(tag).normalize()
    grenze = int(konfig.get("meldung_max_alter_tage", 120))
    bekannt = {int(c) for c in (konfig.get("bekannt") or {})}
    alt, alt_bekannt = [], []
    for f in sec.get("firmen", []):
        neu = f.get("neueste")
        tage = None if neu is None else (tag - pd.Timestamp(neu).normalize()).days
        if tage is not None and tage <= grenze:
            continue
        eintrag = (-(tage if tage is not None else 10**6), str(f.get("symbol") or f.get("firma")),
                   "ohne Meldung" if tage is None else f"{tage} Tage")
        (alt_bekannt if bekannt & {int(c) for c in f.get("ciks", [])} else alt).append(eintrag)
    zeilen = []
    if alt:
        zeilen.append(mld.hinweis(f"SEC: {len(alt)} Firma(en) mit neuester Meldung älter als {grenze} Tage (Bewertungstag {tag:%d.%m.%Y}): "
                                  + ", ".join(f"{s} {a}" for _, s, a in sorted(alt))))
    if alt_bekannt:
        zeilen.append(mld.info(f"{konfig.get('bekannt_text') or 'SEC bekannt (unvollständige SEC-Daten, Befund A2 vom 23.11.2026)'}: "
                               f"{len(alt_bekannt)} Firma(en) älter als "
                               f"{grenze} Tage: " + ", ".join(f"{s} {a}" for _, s, a in sorted(alt_bekannt))))
    veraltet = sorted(str(s) for s in sec.get("veraltet", []))
    zeilen.append((mld.hinweis if veraltet else mld.info)(f"SEC: {len(veraltet)} Firma(en) wegen veraltetem Abschluss nicht bewertet"
                                                          + (f" ({', '.join(veraltet)})" if veraltet else "")))
    return zeilen
