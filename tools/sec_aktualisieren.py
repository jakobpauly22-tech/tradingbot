r"""SEC-Aktualisierung des Betriebs (Schritt 2; Festlegung Jakob 23.11.2026, docs/BETRIEB.md).

Lädt companyfacts und submissions der heutigen Mitglieder des Betriebsuniversums plus Vorgänger in den SEC-Cache des
Betriebs (daten/betrieb/cache), mit Prüfregel je CIK und STAND.json (betrieb/secaktualisierung.py). Getrennt vom
Abendlauf; nimmt die Laufsperre des Tageslaufs (Probe: die der Probe), läuft also nie neben ihm.

  .venv\Scripts\python tools\sec_aktualisieren.py --probe   komplett in der Probe-Schicht (Betriebs- und Entwicklungsdaten
                                                             bleiben byteweise unverändert), keine Sofortmeldung
  .venv\Scripts\python tools\sec_aktualisieren.py           echter Lauf
  .venv\Scripts\pythonw tools\sec_aktualisieren.py --protokoll --wenn-faellig   Zeitplan (täglich 10:00 und bei Anmeldung,
                                                             tools\sec_aktualisierung_einrichten.ps1): Ausgabe angehängt an
                                                             daten/betrieb/sec_aktualisierung.log
  --wenn-faellig: Ist der letzte Erfolg laut STAND.json jünger als 6 Tage, endet das Werkzeug sofort mit Ausgang 0 (eine
                  Zeile im Protokoll, kein Abruf, kein Ping an Healthchecks). Sonst normaler Lauf. Ohne lesbaren Erfolg: Lauf.

Vorwarnung Abspaltung (Abspaltungen S5, Jakob 07.12.2026): nach der Aktualisierung im selben Lauf 8-K der Ziele und
Form 10-12B/10-12G (daily-index) prüfen, Ergebnis im Betriebsbereich (betrieb/abspaltung_vorwarnung.py); ein Fehler
darin wird nur gemeldet (Telegram) und ändert den Ausgang nicht. Eigene Fälligkeit (Jakob 14.12.2026): War der letzte
Abruf nicht erfolgreich (Abbruch, Schutzgrenze „daily-index fehlt“, Fehler), ist die Vorwarnung beim nächsten Start mit
--wenn-faellig wieder fällig, auch wenn der Datenabruf noch nicht fällig ist; dann läuft nur die Vorwarnung (kein
companyfacts-Abruf, kein Healthchecks-Ping). `--nur-vorwarnung` startet das von Hand.

Healthchecks (Schritt 4, Jakob 23.11.2026): Nach jedem echten Lauf ein Ping an HEALTHCHECKS_SEC_PING_URL (.env): Erfolg
= Ping, Fehlschlag (nicht erfolgreich: Abbruch, Fehlerschwelle, HTTP 403; Laufsperre; unerwarteter Fehler) = …/fail.
Die Probe pingt nie.

SEC-Regeln: höchstens 8 Anfragen je Sekunde (eine gemeinsame Drossel, config/fundamental.yaml), User-Agent aus
SEC_USER_AGENT in .env, HTTP 429/5xx mit Pause wiederholt, HTTP 403 bricht sofort ab. Ausgang 0 nur bei Erfolg.
"""
import argparse
import subprocess
import sys
import time
import warnings
from collections import Counter
from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone

from dotenv import load_dotenv

from tradingbot.konfiguration import PROJEKT_WURZEL, lade_konfiguration

warnings.simplefilter("ignore")


def git_stand() -> str:
    r = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=PROJEKT_WURZEL, capture_output=True, text=True)
    return r.stdout.strip()


def mb(b: int) -> str:
    return f"{b / 1e6:,.1f} MB".replace(",", "X").replace(".", ",").replace("X", ".")


PROTOKOLL = PROJEKT_WURZEL / "daten" / "betrieb" / "sec_aktualisierung.log"
FAELLIG_NACH = timedelta(days=6)


def letzter_erfolg_aus_stand():
    """`letzter_erfolg` (Zeitpunkt, mit Zeitzone) aus STAND.json des Betriebs; None, wenn Datei oder Wert fehlt oder unlesbar ist."""
    import json

    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.daten.sec import sec_rohwurzel

    try:
        with betriebsmodus("SEC-Aktualisierung: Fälligkeit prüfen"):
            text = (sec_rohwurzel() / "STAND.json").read_text(encoding="utf-8")
        wert = json.loads(text).get("letzter_erfolg")
        zeitpunkt = datetime.fromisoformat(wert) if wert else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None
    if zeitpunkt is not None and zeitpunkt.tzinfo is None:
        zeitpunkt = zeitpunkt.replace(tzinfo=timezone.utc)
    return zeitpunkt


def faelligkeit(letzter_erfolg, jetzt=None) -> tuple[bool, str]:
    """(fällig, Text). Nicht fällig nur, wenn der letzte Erfolg bekannt, nicht in der Zukunft und jünger als 6 Tage ist."""
    jetzt = jetzt or datetime.now(timezone.utc)
    if letzter_erfolg is None:
        return True, "kein lesbarer letzter Erfolg in STAND.json, Lauf"
    alter = jetzt - letzter_erfolg
    if timedelta(0) <= alter < FAELLIG_NACH:
        return False, f"nicht fällig: letzter Erfolg {letzter_erfolg.astimezone():%d.%m.%Y %H:%M} ({alter.total_seconds() / 86400:.1f} Tage, Grenze 6)"
    return True, f"fällig: letzter Erfolg {letzter_erfolg.astimezone():%d.%m.%Y %H:%M}" + (" (liegt in der Zukunft)" if alter < timedelta(0) else "")


def vorwarnung_faellig_aus_stand() -> tuple[bool, str]:
    """Eigene Fälligkeit der Vorwarnung Abspaltung aus abspaltung/vorwarnungen.json (Betriebsbereich)."""
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import abspaltung_vorwarnung as av

    try:
        with betriebsmodus("Vorwarnung Abspaltung: Fälligkeit prüfen"):
            stand = av.lies(av.VORWARNUNGEN)
    except (OSError, ValueError):
        return True, "Stand der Vorwarnung nicht lesbar"
    return av.ist_faellig(stand)


def main(argv=None, *, lauf=None, letzter_erfolg=None, vorwarnung_faellig=None, vorwarnung_lauf=None) -> int:
    """Rahmen: Protokolldatei (`--protokoll`), Fälligkeit (`--wenn-faellig`), Lauf, danach Healthchecks-Ping (nur echter Lauf).
    Nur die Vorwarnung (`--nur-vorwarnung` oder fällige Vorwarnung bei nicht fälligem Datenabruf): kein Ping.
    `lauf`, `letzter_erfolg`, `vorwarnung_faellig` (Funktionen ohne Argumente) und `vorwarnung_lauf` austauschbar (Tests)."""
    import contextlib
    import traceback

    load_dotenv(PROJEKT_WURZEL / ".env")
    a = argparse.ArgumentParser()
    a.add_argument("--probe", action="store_true", help="nur in der Probe-Schicht, ohne Sofortmeldung")
    a.add_argument("--protokoll", action="store_true", help="Ausgabe an daten/betrieb/sec_aktualisierung.log anhängen (Zeitplan)")
    a.add_argument("--wenn-faellig", action="store_true",
                   help="ohne Abruf und ohne Ping beenden (Ausgang 0), wenn der letzte Erfolg jünger als 6 Tage ist")
    a.add_argument("--nur-vorwarnung", action="store_true",
                   help="nur die Vorwarnung Abspaltung, kein companyfacts-Abruf, kein Healthchecks-Ping")
    arg = a.parse_args(argv)
    with contextlib.ExitStack() as stapel:
        if arg.protokoll:
            PROTOKOLL.parent.mkdir(parents=True, exist_ok=True)
            datei = stapel.enter_context(PROTOKOLL.open("a", encoding="utf-8"))
            stapel.enter_context(contextlib.redirect_stdout(datei))
            stapel.enter_context(contextlib.redirect_stderr(datei))
        nur_vorwarnung = arg.nur_vorwarnung
        if arg.wenn_faellig and not arg.probe and not nur_vorwarnung:
            faellig, text = faelligkeit((letzter_erfolg or letzter_erfolg_aus_stand)())
            if not faellig:
                vw_faellig, vw_text = (vorwarnung_faellig or vorwarnung_faellig_aus_stand)()
                if not vw_faellig:
                    print(f"{datetime.now():%d.%m.%Y %H:%M:%S} SEC-Aktualisierung --wenn-faellig: {text}", flush=True)
                    return 0
                print(f"\n{datetime.now():%d.%m.%Y %H:%M:%S} SEC-Aktualisierung --wenn-faellig: Daten {text}; "
                      f"Vorwarnung fällig: {vw_text} – nur die Vorwarnung", flush=True)
                nur_vorwarnung = True
            else:
                print(f"\n{datetime.now():%d.%m.%Y %H:%M:%S} SEC-Aktualisierung --wenn-faellig: {text}", flush=True)
        if nur_vorwarnung:
            print(f"\n=== Vorwarnung Abspaltung {datetime.now():%d.%m.%Y %H:%M:%S}" + (" (Probe)" if arg.probe else "") + " ===", flush=True)
            try:
                code = (vorwarnung_lauf or _lauf_vorwarnung)(arg.probe)
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                code = 2
            print(f"Ausgang {code}", flush=True)               # kein Healthchecks-Ping für einen reinen Vorwarnungslauf
            return code
        print(f"\n=== SEC-Aktualisierung {datetime.now():%d.%m.%Y %H:%M:%S}" + (" (Probe)" if arg.probe else "") + " ===", flush=True)
        try:
            code = (lauf or _lauf)(arg.probe)
        except Exception:  # noqa: BLE001 – unerwarteter Fehler: Protokoll und …/fail
            traceback.print_exc()
            code = 2
        if not arg.probe:
            from tradingbot.betrieb.benachrichtigung import sec_lebenszeichen, sec_melder_aus_env

            print(sec_lebenszeichen(sec_melder_aus_env(lade_konfiguration("betrieb")), code == 0), flush=True)
        print(f"Ausgang {code}", flush=True)
    return code


def _lauf(probe: bool) -> int:

    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import seccache
    from tradingbot.betrieb.secaktualisierung import ZaehlendeSitzung, aktualisieren, ciks_betrieb, hoechste_rate, stand_schreiben
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre
    from tradingbot.daten.abruf import Drossel
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import SecClient, sec_cache, sec_rohwurzel
    from tradingbot.daten.universum import lade_universum

    zweck = "Probe: SEC-Aktualisierung (nur Schicht)" if probe else "SEC-Aktualisierung"
    with betriebsmodus(zweck):
        sperre = betriebspfad("probe/tageslauf.sperre" if probe else "tageslauf.sperre")
        try:
            with laufsperre(sperre, zweck=zweck), (probe_schicht(leeren=True) if probe else nullcontext()):
                beginn = time.perf_counter()
                info = seccache.sicherstellen()
                print(seccache.protokollzeile(info), flush=True)
                t_uebernahme = time.perf_counter() - beginn
                universum, _ = lade_universum(stand="betrieb")
                ciks = ciks_betrieb(universum, date.today())
                print(f"{len(ciks)} CIKs (heutige Mitglieder des Betriebsuniversums plus Vorgänger)", flush=True)
                sitzung = ZaehlendeSitzung()
                drossel = Drossel(min_abstand_s=1.0 / float(lade_konfiguration("fundamental")["sec"]["max_anfragen_pro_sekunde"]))
                client = SecClient(sitzung=sitzung, drossel=drossel)
                client_frisch = SecClient(sitzung=sitzung, drossel=drossel, max_alter=timedelta(0))

                def fortschritt(nr, gesamt, cik, eintrag):
                    if nr % 50 == 0 or nr == gesamt or eintrag["stand"] not in ("übernommen", "ohne Daten"):
                        print(f"  {nr}/{gesamt} CIK {cik}: {eintrag['stand']} – {eintrag.get('text', '')[:160]}", flush=True)

                t_lauf = time.perf_counter()
                quittiert = lade_konfiguration("betrieb").get("sec_quittiert") or []
                erg = aktualisieren(ciks, client=client, client_frisch=client_frisch, sec_tabellen=sec_cache(), fortschritt=fortschritt,
                                    quittiert=quittiert)
                dauer_lauf = time.perf_counter() - t_lauf
                anfr = sitzung.anfragen
                zusatz = {
                    "probe": probe, "git": git_stand(), "user_agent_gesetzt": bool(client.user_agent),
                    "anfragen": dict(Counter(x[1] for x in anfr)), "anfragen_gesamt": len(anfr),
                    "status": dict(Counter(str(x[2]) for x in anfr)),
                    "bytes_entpackt": sum(x[3] for x in anfr), "bytes_uebertragen": sum(x[4] for x in anfr),
                    "hoechste_rate_je_s": hoechste_rate([x[0] for x in anfr]),
                    "dauer_s": round(dauer_lauf, 1), "dauer_uebernahme_s": round(t_uebernahme, 1),
                }
                stand = stand_schreiben(sec_rohwurzel(), erg, ende=datetime.now(timezone.utc), zusatz=zusatz)
                # Vorwarnung Abspaltung (Abspaltungen S5, Jakob 07.12.2026): im selben Lauf, Fehler nur gemeldet
                try:
                    from tradingbot.betrieb import abspaltung_vorwarnung
                    _, vorwarnung = abspaltung_vorwarnung.abrufen(SecClient(sitzung=sitzung, drossel=drossel, max_alter=timedelta(days=1)))
                except Exception as f:  # noqa: BLE001 – die SEC-Aktualisierung bleibt gültig
                    text = f"Vorwarnung Abspaltung nicht abgerufen ({type(f).__name__}: {str(f)[:200]})"
                    vorwarnung = ["MELDUNG: " + text]
                    try:
                        abspaltung_vorwarnung.fehlschlag_vermerken(text)
                    except Exception:  # noqa: BLE001
                        pass
        except LaufGesperrt as f:
            print(f"GESPERRT – {f}")
            return 3

    z = stand["zusammenfassung"]
    neu_je_cik = [e for e in erg.je_cik.values() if e.get("neue_zeilen")]
    filed = sorted(e["neueste_filed"] for e in neu_je_cik if e.get("neueste_filed"))
    print("\n=== Ergebnis" + (" (Probe, nur Schicht)" if probe else "") + " ===")
    print(f"erfolgreich: {stand['erfolgreich']}" + (f" – {stand['abbruch']}" if stand["abbruch"] else ""))
    print(f"CIKs: {z['ciks']} (übernommen {z['übernommen']}, alter Stand {z['alter Stand']}, Fehler {z['Fehler']}, ohne Daten {z['ohne Daten']})")
    print(f"neue Erstmeldungen: {z['neue_zeilen']} in {len(neu_je_cik)} CIKs" + (f", neueste filed {filed[-1]}" if filed else ""))
    print(f"SIC: {sum(1 for e in erg.je_cik.values() if e.get('sic_neu', 0) > 0)} CIKs mit neuen Einträgen")
    print(f"Anfragen: {zusatz['anfragen_gesamt']} {zusatz['anfragen']}, Status {zusatz['status']}, höchste Rate {zusatz['hoechste_rate_je_s']}/s")
    print(f"Daten: {mb(zusatz['bytes_uebertragen'])} übertragen, {mb(zusatz['bytes_entpackt'])} entpackt")
    print(f"Dauer: Abruf {zusatz['dauer_s']} s, Übernahme vorher {zusatz['dauer_uebernahme_s']} s")
    print(f"Hinweise (nachgelieferte Einreichungen vor der Grenze): {len(erg.hinweise)}")
    for h in erg.hinweise:
        print(f"  HINWEIS: {h['firma']} (CIK {h['cik']}), {h['accn']}, {h['form']}, filed {h['filed']}, {h['zeilen']} Erstmeldungen")
    for m in erg.quittiert:                      # quittierte Verletzungen: nur Protokoll, kein Telegram (Jakob 24.11.2026)
        print("QUITTIERT:", m)
    for m in erg.meldungen:
        print("MELDUNG:", m)
    for z in vorwarnung:
        print(z)
    from tradingbot.betrieb.abspaltung_vorwarnung import meldungen_aus_zeilen

    alle = list(erg.meldungen) + meldungen_aus_zeilen(vorwarnung)     # Ausfall der Vorwarnung nie still (Jakob 14.12.2026)
    if alle and not probe:
        from tradingbot.betrieb.benachrichtigung import sec_melder_aus_env

        print(sec_melder_aus_env(lade_konfiguration("betrieb")).melden("\n".join(alle[:10])))
    return 0 if stand["erfolgreich"] else 1


def _lauf_vorwarnung(probe: bool) -> int:
    """Nur die Vorwarnung Abspaltung (kein companyfacts-Abruf): Laufsperre wie der Datenlauf, Meldungen per Telegram,
    Ausgang immer 0 (ein Ausfall ist eine Meldung, kein Fehlschlag der SEC-Daten)."""
    from tradingbot.backtest.tresor import betriebsmodus
    from tradingbot.betrieb import abspaltung_vorwarnung
    from tradingbot.betrieb.sperre import LaufGesperrt, laufsperre
    from tradingbot.betrieb.speicher import betriebspfad
    from tradingbot.daten.abruf import Drossel
    from tradingbot.daten.schicht import probe_schicht
    from tradingbot.daten.sec import SecClient

    zweck = "Probe: Vorwarnung Abspaltung (nur Schicht)" if probe else "Vorwarnung Abspaltung"
    with betriebsmodus(zweck):
        sperre = betriebspfad("probe/tageslauf.sperre" if probe else "tageslauf.sperre")
        try:
            with laufsperre(sperre, zweck=zweck), (probe_schicht(leeren=True) if probe else nullcontext()):
                drossel = Drossel(min_abstand_s=1.0 / float(lade_konfiguration("fundamental")["sec"]["max_anfragen_pro_sekunde"]))
                try:
                    _, zeilen = abspaltung_vorwarnung.abrufen(SecClient(drossel=drossel, max_alter=timedelta(days=1)))
                except Exception as f:  # noqa: BLE001
                    text = f"Vorwarnung Abspaltung nicht abgerufen ({type(f).__name__}: {str(f)[:200]})"
                    zeilen = ["MELDUNG: " + text]
                    try:
                        abspaltung_vorwarnung.fehlschlag_vermerken(text)
                    except Exception:  # noqa: BLE001
                        pass
        except LaufGesperrt as f:
            print(f"GESPERRT – {f}")
            return 3
    for z in zeilen:
        print(z)
    meldungen = abspaltung_vorwarnung.meldungen_aus_zeilen(zeilen)
    if meldungen and not probe:
        from tradingbot.betrieb.benachrichtigung import sec_melder_aus_env

        print(sec_melder_aus_env(lade_konfiguration("betrieb")).melden("\n".join(meldungen[:10])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
