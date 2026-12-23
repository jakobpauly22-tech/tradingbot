"""Zinsgutschrift: Flex-Beleg für vorgemerkte Gutschriften (Jakob 04.12.2026).

IBKR schreibt am Monatsanfang den aufgelaufenen Zinsstand zum Zeitpunkt der Gutschrift gut (inklusive der ersten
Monatstage), Flex-Typ „Broker Interest Received“, Beschreibung „EUR CREDIT INT FOR NOV-2026“ (erste Gutschrift
03.12.2026: 1.554,52 €). Der Kassenabgleich (`tageslauf.kassenabgleich`) erkennt die Gutschrift an der Abnahme der
aufgelaufenen Zinsen und merkt sie vor (`_konto.zins_vormerkungen`). Hier wird die Vormerkung mit Flex bestätigt; fehlt
der Beleg nach `dividenden.vormerkung_frist_handelstage` (3) Xetra-Handelstagen, stoppt der Tageslauf wie bei Dividenden.
"""
from __future__ import annotations

from datetime import date

from tradingbot import meldung as mld

ART = "Broker Interest Received"
KAT_ABWEICHUNG = "Zinsgutschrift weicht von der Vormerkung ab"
KAT_FRIST = "Zinsgutschrift ohne Flex-Beleg nach Frist"


def _tag(text: str | None) -> str | None:
    ziffern = "".join(c for c in (text or "") if c.isdigit())[:8]
    return f"{ziffern[:4]}-{ziffern[4:6]}-{ziffern[6:8]}" if len(ziffern) == 8 else None


def zinsen_aus_flex(zeilen: list[dict]) -> list[dict]:
    """Zinsgutschriften der Flex-Bargeldtransaktionen: Währung, Betrag, Tag (dateTime, sonst settleDate/reportDate)."""
    out = []
    for z in zeilen:
        if (z.get("type") or "").strip() != ART or (z.get("levelOfDetail") or "DETAIL").upper() not in ("DETAIL", ""):
            continue
        out.append({"waehrung": (z.get("currency") or "").strip(), "betrag": float(z.get("amount") or 0.0),
                    "tag": _tag(z.get("dateTime")) or _tag(z.get("settleDate")) or _tag(z.get("reportDate")),
                    "text": (z.get("description") or "").strip()})
    return out


def zinsen_klaeren(journal, b: dict, flex, heute: date, meldungen: list[str]) -> str | None:
    """Vorgemerkte Zinsgutschriften bestätigen, bei Abweichung oder nach Frist stoppen. Gibt den Stopptext zurück oder None.
    Flex nicht eingerichtet oder nicht erreichbar: nichts bestätigt, die Frist läuft weiter."""
    from tradingbot.betrieb.dividenden import einstellungen, handelstage_nach
    from tradingbot.betrieb.nachtrag import flex_fehlertext

    konto = journal.zustand("_konto")
    vorm = (konto or {}).get("zins_vormerkungen") or []
    if not vorm:
        return None
    tol = float(b.get("sicherheit", {}).get("abgleich_kasse_toleranz", 0.05))
    frist = einstellungen(b)["frist"]
    belege: list[dict] = []
    bargeld = getattr(flex, "bargeld", None) if flex is not None else None
    if bargeld is None:
        meldungen.append(mld.hinweis("Zinsen: Flex-Abfrage nicht eingerichtet – Vormerkungen bleiben offen"))
    else:
        try:
            belege = zinsen_aus_flex(bargeld()[0])
        except Exception as f:  # noqa: BLE001 – Flex nicht erreichbar: Frist läuft weiter
            meldungen.append(mld.fehler(f"Zinsen: Flex-Abfrage fehlgeschlagen ({flex_fehlertext(f)}) – Vormerkungen bleiben offen, Frist läuft"))
    offen, stopp = [], {}
    for v in vorm:
        im_fenster = [x for x in belege if x["waehrung"] == v["waehrung"] and x["tag"] and v["von"] < x["tag"] <= v["bis"]]
        if im_fenster:
            summe = round(sum(x["betrag"] for x in im_fenster), 2)
            if abs(summe - float(v["betrag"])) <= tol + 1e-9:
                meldungen.append(mld.info(f"Zinsgutschrift {v['waehrung']} {float(v['betrag']):,.2f} vom {v['bis']} durch Flex bestätigt "
                                          f"({im_fenster[0]['text']}, {im_fenster[0]['tag']})"))
                journal.ereignis("zinsen", meldungen[-1])
                continue
            stopp.setdefault(KAT_ABWEICHUNG, []).append(
                f"Kasse {v['waehrung']}: vorgemerkt {float(v['betrag']):,.2f} am {v['bis']}, Flex {summe:,.2f} – bitte im Client Portal klären")
        elif handelstage_nach(v["bis"], heute) > frist:
            stopp.setdefault(KAT_FRIST, []).append(
                f"Kasse {v['waehrung']}: vorgemerkt {float(v['betrag']):,.2f} am {v['bis']}, nach {frist} Handelstagen kein Flex-Beleg – "
                "Flex-Abfrage und Client Portal prüfen")
        offen.append(v)
    konto["zins_vormerkungen"] = offen
    journal.zustand_speichern("_konto", konto)
    for kat in (KAT_ABWEICHUNG, KAT_FRIST):
        if kat in stopp:
            return f"{kat} – Tageslauf gestoppt: " + "; ".join(e for liste in stopp.values() for e in liste)
    return None
