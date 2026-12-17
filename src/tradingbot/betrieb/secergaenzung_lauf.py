"""Ergänzung gemeinsamer Einreichungen im wöchentlichen SEC-Lauf (SEC-Lücke A2, Schritte 7–9; Plan Jakob 17.12.2026 mit
E1–E5, docs/BETRIEB.md, Abschnitt „SEC-Lücke bei gemeinsamen Einreichungen“).

**Schritt 7, Einbau (E1):** eigene Phase in `tools/sec_aktualisieren.py` *nach* dem companyfacts-Update aller CIKs und
nach `STAND.json`, vor der Vorwarnung Abspaltung. Je CIK des Laufs, deren Firma (alle CIKs, `ciks_der_firmen`) in
diesem Lauf frische companyfacts hat: Kandidatenregel (`erkenne_kandidaten` mit den accn aller CIKs der Firma), dann
`ergaenze_cik` mit den Schlüsseln aller CIKs der Firma (Präzisierung P2) und P1/P2 je Lauf. Eine Firma ohne frische
companyfacts (alter Stand, Fehler) wird in diesem Lauf ausgelassen und gezählt.
- **Fehler** einer CIK: eigener Eintrag, Sofortmeldung; nie Wirkung auf `erfolgreich`, Ausgang oder Lebenszeichen.
- **HTTP 403 (E2):** stoppt nur die Ergänzung (keine weiteren Abrufe), Sofortmeldung; der SEC-Lauf bleibt erfolgreich.
- **Bestätigung bei Nachlieferung (E3):** steht eine ergänzte accn inzwischen in den companyfacts einer CIK der Firma,
  werden die ergänzten Werte mit denen der SEC verglichen (Schlüssel Taxonomie, Konzept, Einheit, Start, Ende).
  Ergebnis einmal je accn in `ergaenzung/BESTAETIGUNG.json`; die CIK-Datei bleibt unverändert (P1). Gleich → vermerkt,
  abweichend → Sofortmeldung. Nichts wird überschrieben.

**Schritt 8, Meldungen:** Block `ergaenzung` in `STAND.json` (Kurzfassung des Tageslaufs, `secmeldungen`), Protokoll
(jede neue Ergänzung, Prüfregel-Verletzung, Fehler, Nachlieferung), Telegram (`sofort`: Verletzungen, Fehler, 403,
abweichende Nachlieferung, unvollständige Umschaltung; eine Sammelzeile je Lauf: neue Ergänzungen, gleiche
Nachlieferungen, Schatten).

**Schritt 9, Datumsschalter (E4):** `config/betrieb.yaml` `sec_ergaenzung.scharf_ab`. Die Ergänzung wird immer gerechnet
und in der echten Ablage abgelegt. Die gemischte Sicht öffnet nur die Freischaltung `ergaenzung/SCHARF.json`
(`secergaenzung.sicht_offen`), die allein dieser Lauf schreibt: Der erste SEC-Lauf am oder nach `scharf_ab` schreibt
„scharf“, baut die Tabellen aller CIKs des Index neu (`tabellen_neu_bauen`) und vermerkt das. Liegt `scharf_ab` wieder in
der Zukunft, schaltet er zurück und baut die Tabellen ohne Ergänzung neu. Bis dahin (Schatten) meldet jeder Lauf, was
sich bei Scharfschaltung an den Eingängen der Bewertung ändern würde (`schatten_unterschiede`: je Kennzahl aus
config/fundamental.yaml der jüngste am Lauftag bekannte Wert ohne und mit Ergänzung, K1 wie in der Bewertung).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from tradingbot.betrieb import secergaenzung as se
from tradingbot.betrieb.secaktualisierung import OHNE_DATEN, UEBERNOMMEN, einreichungen_aus_submissions

BESTAETIGUNG_DATEI = "BESTAETIGUNG.json"
SCHATTEN, SCHARF = "Schatten", "scharf"
FEHLER = "Fehler"


# --- Datumsschalter ------------------------------------------------------------------------------------------------
def scharf_ab(konfig_betrieb: dict) -> pd.Timestamp | None:
    """`sec_ergaenzung.scharf_ab` aus config/betrieb.yaml; fehlt er, bleibt es beim Schatten (vorsichtig)."""
    wert = (konfig_betrieb.get("sec_ergaenzung") or {}).get("scharf_ab")
    return None if wert in (None, "") else pd.Timestamp(str(wert)).normalize()


def soll_scharf(tag, konfig_betrieb: dict) -> bool:
    ab = scharf_ab(konfig_betrieb)
    return ab is not None and pd.Timestamp(tag).normalize() >= ab


def umschaltung_faellig(tag, konfig_betrieb: dict, zustand: dict | None = None) -> tuple[bool, str]:
    """(fällig, Text): Soll laut Datum ≠ Freischaltung, oder die letzte Umschaltung ist unvollständig."""
    zustand = se.sichtzustand() if zustand is None else zustand
    soll, ist = soll_scharf(tag, konfig_betrieb), zustand.get("scharf") is True
    ab = scharf_ab(konfig_betrieb)
    if soll != ist:
        return True, f"Umschaltung der SEC-Ergänzung fällig: {SCHARF if soll else SCHATTEN} (scharf_ab {ab.date() if ab is not None else '–'})"
    if zustand and zustand.get("tabellen_vollstaendig") is False:
        return True, "letzte Umschaltung der SEC-Ergänzung unvollständig, wird wiederholt"
    return False, "keine Umschaltung fällig"


# --- Bestätigung bei Nachlieferung (E3) ----------------------------------------------------------------------------
def bestaetigung_lesen(wurzel: Path | None = None) -> dict:
    from tradingbot.daten.schicht import lesepfad

    pfad = lesepfad(Path(wurzel or se.ergaenzung_wurzel()) / BESTAETIGUNG_DATEI)
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def bestaetigung_schreiben(inhalt: dict, wurzel: Path | None = None) -> None:
    from tradingbot.daten.schicht import schreibpfad

    se._atomar(schreibpfad(Path(wurzel or se.ergaenzung_wurzel()) / BESTAETIGUNG_DATEI),
               json.dumps(inhalt, ensure_ascii=False, indent=1, sort_keys=True).encode("utf-8"))


def _werte_je_schluessel(facts: dict, accn: str) -> dict:
    aus: dict = {}
    for t, ks in (facts or {}).items():
        for k, i in ks.items():
            for e, ws in i.get("units", {}).items():
                for w in ws:
                    if w.get("accn") == accn:
                        aus.setdefault(se._schluessel(t, k, e, w.get("start"), w.get("end")), set()).add(float(w["val"]))
    return aus


def nachlieferung_vergleichen(ergaenzung: dict, roh_der_firma: list, accn: str) -> dict:
    """Ergänzte Werte einer accn gegen die companyfacts der Firma (dieselbe accn): je Schlüssel gleich, abweichend oder
    fehlt (Schlüssel nicht unter dieser accn geliefert). „abweichend“, sobald ein Wert nicht unter den SEC-Werten ist."""
    eigen = _werte_je_schluessel(ergaenzung.get("facts"), accn)
    sec: dict = {}
    for roh in roh_der_firma:
        for s, ws in _werte_je_schluessel((roh or {}).get("facts"), accn).items():
            sec.setdefault(s, set()).update(ws)
    gleich, abweichend, fehlt = 0, [], 0
    for s, ws in sorted(eigen.items()):
        if s not in sec:
            fehlt += 1
        elif ws <= sec[s]:
            gleich += 1
        else:
            abweichend.append(f"{s[0]}:{s[1]} {s[2]} {s[3] or ''}–{s[4]}: Ergänzung {sorted(ws)}, SEC {sorted(sec[s])}")
    return {"ergebnis": "abweichend" if abweichend else "gleich", "gleich": gleich, "fehlt": fehlt,
            "abweichend": len(abweichend), "beispiele": abweichend[:5]}


# --- Schatten: was sich bei Scharfschaltung änderte ----------------------------------------------------------------
def _kurz(wert: float) -> str:
    text = f"{wert / 1e6:,.0f} Mio." if abs(wert) >= 1e6 else f"{wert:,.4g}"
    return text.replace(",", ".")


def schatten_unterschiede(roh: dict | None, ergaenzung: dict | None, tag, kennzahlen: dict) -> list[dict]:
    """Je Kennzahl (config/fundamental.yaml) der jüngste am `tag` bekannte Wert ohne und mit Ergänzung; nur Unterschiede.
    Vollmachtsformulare raus wie in der Bewertung (K1)."""
    from tradingbot.daten.sec import erstmeldungen, fakten_tabelle, kennzahl_jahreswerte
    from tradingbot.engines.fundamental.kennzahlen import ist_vollmachtsformular

    def sicht(r):
        if not r:
            return None
        e = erstmeldungen(fakten_tabelle(r))
        return e[~ist_vollmachtsformular(e["form"])] if len(e) else e

    ohne, mit = sicht(roh), sicht(se.gemischt(roh, ergaenzung) if ergaenzung else roh)
    tag = pd.Timestamp(tag).normalize()
    aus = []
    for name, d in kennzahlen.items():
        def letzter(e):
            if e is None or len(e) == 0:
                return None
            w = kennzahl_jahreswerte(e, d, tag)
            if len(w) == 0:
                return None
            z = w.sort_index().iloc[-1]
            return str(pd.Timestamp(w.sort_index().index[-1]).date()), float(z["wert"])

        a, b = letzter(ohne), letzter(mit)
        if a != b:
            aus.append({"kennzahl": name, "alt": a, "neu": b})
    return aus


def schatten_text(u: dict) -> str:
    def teil(x):
        return "–" if x is None else f"{x[0]} {_kurz(x[1])}"
    return f"{u['kennzahl']} {teil(u['alt'])} → {teil(u['neu'])}"


# --- Lauf ----------------------------------------------------------------------------------------------------------
def _name(cik, stand_je_cik: dict) -> str:
    return str((stand_je_cik.get(str(int(cik))) or {}).get("firma") or f"CIK {int(cik)}")


def ergaenzung_im_lauf(*, ciks, universum, client, stand_je_cik: dict, heute, konfig_betrieb: dict, client_offline=None,
                       jetzt=None, tabellen_bauen=None, fortschritt=None) -> dict:
    """Schritte 7–9 für einen SEC-Lauf (Moduldoku). `client`: SecClient des Laufs (gemeinsame Drossel; Instanzen),
    `client_offline`: derselbe Cache ohne Nachladen (Neubau der Tabellen; Standard `client`), `stand_je_cik`: `je_cik`
    aus STAND.json dieses Laufs. Gibt den Block `ergaenzung` für STAND.json zurück; wirft nie wegen einer einzelnen CIK."""
    from tradingbot.daten.sec import SecGesperrt
    from tradingbot.daten.xbrl_instanz import genutzte_begriffe
    from tradingbot.konfiguration import lade_konfiguration

    jetzt = jetzt or (lambda: datetime.now(timezone.utc))
    client_offline = client_offline or client
    tabellen_bauen = tabellen_bauen or se.tabellen_neu_bauen
    heute = pd.Timestamp(heute).normalize()
    fundamental = lade_konfiguration("fundamental")
    begriffe = genutzte_begriffe(fundamental)
    ab = scharf_ab(konfig_betrieb)
    block = {"beginn": jetzt().isoformat(timespec="seconds"), "scharf_ab": str(ab.date()) if ab is not None else None,
             "je_cik": {}, "neu": [], "verletzungen": [], "fehler": [], "nachlieferungen": [], "schatten": [],
             "ausgelassen": [], "protokoll": [], "sofort": [], "abbruch": None, "umschaltung": None}
    firmen = se.ciks_der_firmen(universum, heute)

    def seite(name):
        return client.submissions_seite(name)[0]

    # 1. Erkennung und Ergänzung je CIK (Schritt 7)
    for nr, cik in enumerate(ciks, 1):
        gruppe = sorted(firmen.get(int(cik), {int(cik)}))
        nicht_frisch = [c for c in gruppe if str(c) in stand_je_cik and stand_je_cik[str(c)].get("fakten") not in (UEBERNOMMEN, OHNE_DATEN)]
        if nicht_frisch:
            block["ausgelassen"].append(int(cik))
            continue
        try:
            subs, _ = client.submissions(cik)
            erk = se.erkenne_kandidaten(cik, subs, se.accn_der_firma(gruppe, client), heute, seite_laden=seite)
            if not erk.kandidaten:
                continue
            roh, abgerufen = client.companyfacts_aus_cache(cik)
            e = se.ergaenze_cik(cik, erk.kandidaten, client=client, roh=roh, abgerufen=abgerufen,
                                einreichung=einreichungen_aus_submissions(subs, seite), begriffe=begriffe,
                                vorhanden=se.schluessel_der_firma(gruppe, client), jetzt=jetzt)
        except SecGesperrt as f:                      # E2: nur die Ergänzung stoppt
            block["abbruch"] = f"HTTP 403 – Ergänzung gestoppt: {f}"[:300]
            block["sofort"].append(f"SEC-Ergänzung gestoppt (HTTP 403), SEC-Lauf selbst gültig: {f}"[:300])
            break
        except Exception as f:  # noqa: BLE001 – ein Fehler der Ergänzung berührt den SEC-Lauf nie
            text = f"{type(f).__name__}: {f}"[:300]
            block["je_cik"][str(cik)] = {"ergaenzung": FEHLER, "text": text}
            block["fehler"].append(int(cik))
            block["sofort"].append(f"SEC-Ergänzung Fehler bei {_name(cik, stand_je_cik)} (CIK {cik}): {text}")
            continue
        block["je_cik"][str(cik)] = {"ergaenzung": e["ergaenzung"], "ergaenzt": e["ergaenzt"], "text": e["text"],
                                     "kandidaten": [k.accn for k in erk.kandidaten], "meldungen": e["meldungen"][:10]}
        block["protokoll"] += [f"Ergänzung CIK {cik}: {m}" for m in e["meldungen"]]
        if e["ergaenzung"] == se.UEBERNOMMEN:
            block["neu"] += [{"cik": int(cik), "firma": _name(cik, stand_je_cik), "accn": a} for a in e["ergaenzt"]]
            block["protokoll"].append(f"Ergänzung übernommen: {_name(cik, stand_je_cik)} (CIK {cik}) – {e['text']}")
            if se.sicht_offen():
                try:
                    tabellen_bauen(int(cik), client_offline)
                except Exception as f:  # noqa: BLE001
                    block["sofort"].append(f"SEC-Ergänzung: Tabellen CIK {cik} nicht neu gebaut ({type(f).__name__}: {f})"[:300])
        elif e["ergaenzung"] == se.ALTER_STAND:
            block["verletzungen"].append(int(cik))
            block["sofort"].append(f"SEC-Ergänzung, Prüfregel verletzt, {_name(cik, stand_je_cik)} (CIK {cik}) behält den "
                                   f"alten Stand: {e['text']}"[:400])
        if fortschritt:
            fortschritt(nr, len(ciks), cik, block["je_cik"][str(cik)])

    index = se.index_lesen()

    # 2. Bestätigung bei Nachlieferung (E3)
    try:
        bestaetigt = bestaetigung_lesen()
        geaendert = False
        for c10 in sorted(index):
            cik = int(c10)
            erg = se.ergaenzung_lesen(cik)
            gruppe = sorted(firmen.get(cik, {cik}))
            roh_liste = [client.companyfacts_aus_cache(c)[0] for c in gruppe]
            da = se.accn_der_firma(gruppe, client)
            for accn in sorted((erg or {}).get("einreichungen", {})):
                if accn not in da or accn in bestaetigt.get(c10, {}):
                    continue
                v = {**nachlieferung_vergleichen(erg, roh_liste, accn), "geprueft_um": jetzt().isoformat(timespec="seconds")}
                bestaetigt.setdefault(c10, {})[accn] = {"sec_nachlieferung": v}
                geaendert = True
                eintrag = {"cik": cik, "firma": _name(cik, stand_je_cik), "accn": accn, **v}
                block["nachlieferungen"].append(eintrag)
                text = (f"SEC hat {accn} von {eintrag['firma']} (CIK {cik}) nachgeliefert: {v['ergebnis']} "
                        f"({v['gleich']} gleich, {v['abweichend']} abweichend, {v['fehlt']} nicht geliefert)")
                block["protokoll"].append(text)
                if v["ergebnis"] == "abweichend":
                    block["sofort"].append(text + " – Werte der Ergänzung bleiben, Entscheidung Jakob")
        if geaendert:
            bestaetigung_schreiben(bestaetigt)
    except Exception as f:  # noqa: BLE001
        block["sofort"].append(f"SEC-Ergänzung: Abgleich der Nachlieferungen fehlgeschlagen ({type(f).__name__}: {f})"[:300])

    # 3. Umschaltung (Schritt 9, E4)
    try:
        faellig, text = umschaltung_faellig(heute, konfig_betrieb)
        if faellig:
            soll = soll_scharf(heute, konfig_betrieb)
            kopf = {"scharf": soll, "scharf_ab": block["scharf_ab"], "geschaltet_um": jetzt().isoformat(timespec="seconds")}
            se.sicht_schreiben({**kopf, "tabellen_vollstaendig": False})
            fehler = []
            for c10 in sorted(index):
                try:
                    tabellen_bauen(int(c10), client_offline)
                except Exception as f:  # noqa: BLE001
                    fehler.append(f"CIK {int(c10)}: {type(f).__name__}: {f}"[:200])
            se.sicht_schreiben({**kopf, "tabellen_vollstaendig": not fehler, "ciks": len(index), "fehler": fehler[:20]})
            block["umschaltung"] = {"nach": SCHARF if soll else SCHATTEN, "ciks": len(index), "fehler": fehler[:20]}
            zeile = (f"SEC-Ergänzung {'scharf geschaltet' if soll else 'zurück in den Schatten'}: Tabellen von "
                     f"{len(index) - len(fehler)} von {len(index)} CIKs neu gebaut")
            block["protokoll"].append(zeile)
            if fehler:
                block["sofort"].append(zeile + f" – UNVOLLSTÄNDIG ({len(fehler)} Fehler), nächster Lauf wiederholt")
    except Exception as f:  # noqa: BLE001
        block["sofort"].append(f"SEC-Ergänzung: Umschaltung fehlgeschlagen ({type(f).__name__}: {f})"[:300])

    # 4. Schatten (Schritt 9)
    offen = se.sicht_offen()
    block["modus"] = SCHARF if offen else SCHATTEN
    block["ergaenzte_ciks"] = {str(int(c)): _name(c, stand_je_cik) for c in sorted(index)}
    if not offen:
        kennzahlen = fundamental["kennzahlen"]
        for c10 in sorted(index):
            cik = int(c10)
            try:
                roh, _ = client_offline.companyfacts_aus_cache(cik)
                u = schatten_unterschiede(roh, se.ergaenzung_lesen(cik), heute, kennzahlen)
            except Exception as f:  # noqa: BLE001
                block["protokoll"].append(f"Schatten CIK {cik} nicht berechnet ({type(f).__name__}: {f})"[:300])
                continue
            if u:
                block["schatten"].append({"cik": cik, "firma": _name(cik, stand_je_cik), "kennzahlen": u})
    block["zeile"] = kurzzeile(block)
    block["ende"] = jetzt().isoformat(timespec="seconds")
    return block


def kurzzeile(block: dict) -> str:
    """Eine Zeile für Kurzfassung und Telegram-Sammelzeile."""
    modus = block.get("modus") or SCHATTEN
    teil = [f"SEC-Ergänzung ({modus}" + (f" bis {pd.Timestamp(block['scharf_ab']):%d.%m.%Y}" if modus == SCHATTEN and block.get("scharf_ab") else "") + ")",
            f"{len(block.get('ergaenzte_ciks') or {})} Firmen ergänzt"]
    if block.get("neu"):
        namen = sorted({n['firma'] for n in block['neu']})
        teil.append(f"neu: {', '.join(namen[:8])}" + (f" und {len(namen) - 8} weitere" if len(namen) > 8 else ""))
    if block.get("nachlieferungen"):
        teil.append(f"von der SEC nachgeliefert: {len(block['nachlieferungen'])}")
    if modus == SCHATTEN:
        teil.append(f"bei Scharfschaltung änderten sich {len(block.get('schatten') or [])} Firmen")
    n = len(block.get("verletzungen") or []) + len(block.get("fehler") or []) + (1 if block.get("abbruch") else 0)
    teil.append(f"{n} Meldungen" if n else "keine Meldungen")
    return "; ".join(teil)


def protokoll_zeilen(block: dict, max_schatten: int = 50) -> list[str]:
    """Ausgabe für das Protokoll des SEC-Laufs."""
    z = ["", "=== SEC-Ergänzung (Lücke A2) ===", block.get("zeile", "")]
    if block.get("ausgelassen"):
        z.append(f"ausgelassen (companyfacts der Firma in diesem Lauf nicht frisch): {len(block['ausgelassen'])} CIKs")
    z += block.get("protokoll", [])
    for s in (block.get("schatten") or [])[:max_schatten]:
        z.append(f"SCHATTEN {s['firma']} (CIK {s['cik']}): " + "; ".join(schatten_text(u) for u in s["kennzahlen"]))
    for m in block.get("sofort", []):
        z.append("MELDUNG: " + m)
    return z


def stand_ergaenzen(wurzel, block: dict) -> None:
    """Block `ergaenzung` in die schon geschriebene STAND.json legen (atomar; Probe: Schicht). Ändert sonst nichts."""
    import os

    from tradingbot.daten.schicht import lesepfad, schreibpfad

    datei = Path(wurzel) / "STAND.json"
    inhalt = json.loads(lesepfad(datei).read_text(encoding="utf-8"))
    inhalt["ergaenzung"] = {k: v for k, v in block.items() if k != "protokoll"}
    ziel = schreibpfad(datei)
    temporaer = ziel.with_suffix(".tmp")
    temporaer.write_text(json.dumps(inhalt, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(temporaer, ziel)
