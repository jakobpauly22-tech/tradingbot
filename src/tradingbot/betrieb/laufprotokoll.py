"""Protokoll je Lauf für die Abendprüfung (Freigabe Jakob 23.12.2026, docs/BETRIEB.md, „Protokolldatei je Lauf“).

`Laufprotokoll` hält den Stand eines Laufs und schreibt ihn über betrieb/protokolldatei.Schreiber: beim Start, nach der
Berechnung, nach jeder Aktion im Fenster, vor und nach dem Senden und beim Schließen. Nur Anzeige: Es liest Ergebnis und
Journal, ändert nichts daran und wirft nie. Der Kopierknopf nimmt denselben Text wie die Datei (`text()`).

Neben jeder Protokolldatei liegt unter `stand/` ein Vergleichsstand (JSON) für „seit dem letzten Lauf“.
"""
from __future__ import annotations

import functools
import hashlib
import json
import subprocess
import traceback
from datetime import datetime
from pathlib import Path

from tradingbot.betrieb.protokolldatei import Schreiber, bereinigen, bereinigt

LAEUFT, BEENDET, ABGEBROCHEN = "läuft noch", "sauber beendet", "abgebrochen"
SENDEN_BEGONNEN = "Senden begonnen"
WARTEN_S = 4.0                                             # höchstens beim Schließen, nie beim Senden
STAND_VERSION = 1


# --- Bericht (bisher tools/tageslauf.py, Wortlaut unverändert) ---------------------------------------------------------------
def _kasse_eur(journal, buch: str, erg) -> float:
    """Kasse in EUR wie im Buchwert (Fremdwährung zum Laufkurs, Befund 1, 25.11.2026); ohne Laufkurs alte Konvention."""
    try:
        return journal.kasse_bewertet(buch, getattr(erg, "fx", None) or {})
    except ValueError:
        return journal.kasse(buch)


def bericht(erg, journal, betrieb: dict) -> str:
    zeilen = [f"Tageslauf {erg.jetzt:%d.%m.%Y %H:%M}", ""]
    zeilen += [f"- {m}" for m in erg.meldungen]
    if getattr(erg, "risiko", None):                  # Risiko-Übersicht: nur im Bericht (Schritt 4, Jakob 30.11.2026)
        zeilen += [""] + list(erg.risiko)
    if erg.gestoppt:
        zeilen += ["", f"GESTOPPT: {erg.gestoppt}"]
    konto = journal.zustand("_konto")
    if konto.get("kassenbasis") is not None:
        zeilen += ["", "Kassenbasis (Kontokasse ohne Bot-Bewegungen): " + ", ".join(f"{w} {v:,.2f}" for w, v in konto["kassenbasis"].items())
                   + f", festgehalten {konto.get('festgehalten', '–')}"]
    for buch, bk in betrieb["buecher"].items():
        vs = [(bv, u) for bv, u in erg.vorschlaege if bv.vorschlag.buch == buch]
        zeilen += ["", f"== {buch} ({bk['art']}, Budget {bk['budget_eur']:,.0f} €, Kasse {_kasse_eur(journal, buch, erg):,.2f} €, "
                       f"Freigabe {'einzeln' if bk['freigabe'] == 'einzeln' else 'als Sammelfreigabe'}) =="]
        bestand = journal.bestand(buch)
        zeilen.append("  Bestand: " + (", ".join(f"{t} {s:g}" for t, s in sorted(bestand.items())) if bestand else "–")
                      + "; Kasse je Währung: " + ", ".join(f"{w} {v:,.2f}" for w, v in journal.kasse_je_waehrung(buch).items()))
        if buch in erg.befunde:
            zeilen.append("  Datenprüfung – keine Vorschläge: " + "; ".join(erg.befunde[buch][:5]))
        if not vs:
            zeilen.append("  keine Vorschläge")
        for bv, u in vs:
            v = bv.vorschlag
            limit = f"Limit {bv.limit_order:.2f} {bv.waehrung}" if bv.limit_order else "ohne Limit"
            art = "TAUSCH" if v.art == "fx" else ("KAUF" if v.richtung > 0 else "VERKAUF")
            zeilen.append(f"  {art} {v.stueck} × {v.ticker} ({limit}, Wert ≈ {v.orderwert:,.2f} €) → {'frei' if u.frei else 'VETO: ' + '; '.join(u.gruende)}")
            zeilen.append(f"     Kern: {bv.kern or v.these}")
            if u.hinweise:
                zeilen.append("     Hinweise: " + "; ".join(u.hinweise))
            zeilen += ["     " + x for x in (bv.details or "").splitlines()]
    return "\n".join(zeilen)


# --- Programmstand und Vergleichsstand -------------------------------------------------------------------------------------
def _git(*argumente: str) -> str:
    from tradingbot.konfiguration import PROJEKT_WURZEL

    aus = subprocess.run(["git", *argumente], cwd=PROJEKT_WURZEL, capture_output=True, text=True, encoding="utf-8", timeout=5,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if aus.returncode:
        raise RuntimeError("git")
    return aus.stdout.rstrip("\n")


def programmstand() -> dict:
    """Commit und nicht committete Änderungen an Programm und Einstellungen (zwei Fenster arbeiten im selben Ordner)."""
    try:
        geaendert = [z[3:] for z in _git("status", "--porcelain", "--", "src", "tools", "config").splitlines()]
        return {"commit": _git("rev-parse", "--short", "HEAD"), "geaendert": geaendert}
    except Exception as f:  # noqa: BLE001 – nur Anzeige
        return {"commit": None, "geaendert": [], "fehler": type(f).__name__}


def einstellungen_summen() -> dict[str, str]:
    from tradingbot.konfiguration import PROJEKT_WURZEL

    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((PROJEKT_WURZEL / "config").glob("*.yaml"))}


def buch_stand(erg, journal, buch: str) -> dict:
    """Bestand, Kurse und Kasse eines Buchs am Ende der Berechnung; dazu die Kennungen aller bis dahin gebuchten Vorgänge,
    damit der nächste Lauf neue auch dann erkennt, wenn sie nachträglich mit älterem Datum gebucht werden."""
    fx, positionen = getattr(erg, "fx", None) or {}, {}
    waehrung = {t: z["waehrung"] or "EUR" for t, z in journal.einstaende(buch).items()}
    for t, s in sorted(journal.bestand(buch).items()):
        w, k_eur = waehrung.get(t, "EUR"), erg.kurse_eur.get(t)
        kurs = None if k_eur is None or (w != "EUR" and w not in fx) else k_eur * (1.0 if w == "EUR" else fx[w])
        positionen[t] = {"stueck": s, "waehrung": w, "kurs": kurs, "kurs_eur": k_eur}

    def ids(sql):
        return [z[0] for z in journal.db.execute(sql, (buch,))]
    return {"positionen": positionen, "kasse": journal.kasse_je_waehrung(buch), "buchwert": (getattr(erg, "buchwerte", None) or {}).get(buch),
            "ausfuehrungen": ids("SELECT exec_id FROM ausfuehrungen WHERE buch=? ORDER BY exec_id"),
            "tausche": ids("SELECT exec_id FROM tausche WHERE buch=? ORDER BY exec_id"),
            "kassenbuchungen": ids("SELECT beleg_id FROM kassenbuchungen WHERE buch=? ORDER BY beleg_id"),
            "massnahmen": ids("SELECT beleg_id FROM kapitalmassnahmen WHERE buch=? AND status='gebucht' ORDER BY beleg_id")}


def orderstatus(journal, ids) -> list[str]:
    """Stand der Vorschläge dieses Laufs und aller Orders unterwegs, aus dem Journal."""
    offen = {z["id"] for z in journal.unterwegs()}
    zeilen = []
    for i in list(ids) + sorted(offen - set(ids)):
        z = journal.db.execute("SELECT id, status, order_id, tif, meldung FROM vorschlaege WHERE id=?", (i,)).fetchone()
        if z is not None:
            zeilen.append(f"{z['id']}: {z['status']}" + (f", Order {z['order_id']}" if z["order_id"] else "") + (f", {z['tif']}" if z["tif"] else "")
                          + (f" – {z['meldung']}" if z["meldung"] else "") + ("" if i in set(ids) else " (aus einem früheren Lauf)"))
    return zeilen


def letzter_lauf_offen(ordner: Path, ausser: str = "") -> str | None:
    """Meldung, wenn die neueste Protokolldatei ohne Abschluss blieb (Absturz, Laptop aus, Prozess beendet)."""
    dateien = sorted(p for p in Path(ordner).glob("*.txt") if p.name != ausser)
    if not dateien:
        return None
    with dateien[-1].open(encoding="utf-8", errors="replace") as f:
        kopf = [f.readline().rstrip("\n") for _ in range(12)]
    werte = {k: w for k, _, w in (z.partition(": ") for z in kopf)}
    if not werte.get("Abschluss", "").startswith(LAEUFT):
        return None
    schritt = werte.get("Letzter Schritt", "unbekannt")
    return (f"Letzter Lauf nicht sauber beendet: {dateien[-1].name}, letzter Schritt: {schritt}"
            + (" – Orders im Client Portal prüfen" if SENDEN_BEGONNEN in schritt else ""))


# --- Protokoll eines Laufs ---------------------------------------------------------------------------------------------------
def _nie_werfen(f):
    @functools.wraps(f)
    def huelle(self, *a, **k):
        try:
            return f(self, *a, **k)
        except Exception as e:  # noqa: BLE001 – das Protokoll hält Lauf, Fenster und Senden nie auf
            zeile = f"Protokoll unvollständig ({f.__name__}: {type(e).__name__}: {bereinigen(str(e)[:160], self._muster)})"
            self._probleme.append(zeile)
            if zeile not in self._luecken:                  # steht auch in der Datei, nicht nur im Fenster
                self._luecken.append(zeile)
            return None
    return huelle


class Laufprotokoll:
    def __init__(self, ordner: Path | None, *, betrieb: dict, lauf: str = "echter Lauf", muster=(), jetzt_fn=datetime.now,
                 git: dict | None = None, schreiber: Schreiber | None = None, problem: str | None = None):
        self._ordner, self._betrieb, self._lauf, self._muster, self._jetzt = ordner, betrieb, lauf, list(muster), jetzt_fn
        self._git, self._schreiber = git or {}, schreiber or Schreiber()
        self._probleme: list[str] = [problem] if problem else []
        self.beginn = jetzt_fn()
        self.datei: Path | None = None
        self._berechnet = self._ende = None
        self._abschluss, self._schritt = LAEUFT, "gestartet"
        self._aktionen: list[str] = []
        self._fehler: list[str] = []                       # Abbruch: Meldungen bis dahin und Fundstellen
        self._luecken: list[str] = []                      # was im Protokoll fehlt
        self._erg = self._journal = None
        self._bericht, self._status = "", []

    @_nie_werfen
    def beginnen(self) -> None:
        if self._ordner is None:
            return
        name = stamm = f"{self.beginn:%Y-%m-%d_%H%M%S}"
        n = 1
        while (self._ordner / f"{name}.txt").exists():
            n += 1
            name = f"{stamm}_{n}"
        self.datei = self._ordner / f"{name}.txt"
        self._schreiben()

    @_nie_werfen
    def vorlauf_meldung(self) -> str | None:
        return None if self._ordner is None else letzter_lauf_offen(self._ordner, self.datei.name if self.datei else "")

    @_nie_werfen
    def berechnet(self, erg, journal) -> None:
        """Nach der Berechnung; wird nach Telegram und Lebenszeichen noch einmal aufgerufen (weitere Meldungen)."""
        self._erg, self._journal = erg, journal
        if self._berechnet is None:
            self._berechnet = self._jetzt()
            self._schritt = "Berechnung fertig" + (" (gestoppt)" if erg.gestoppt else "")
        self._bericht = bericht(erg, journal, self._betrieb)
        self._schreiben()
        self._stand_ablegen()

    @_nie_werfen
    def abgebrochen(self, ausnahme: BaseException, meldungen=()) -> None:
        if self._abschluss == ABGEBROCHEN:
            return
        self._abschluss, self._ende = ABGEBROCHEN, self._jetzt()
        orte = traceback.extract_tb(ausnahme.__traceback__)[-8:]
        self._fehler = [f"{type(ausnahme).__name__}: {ausnahme}"] + [f"  {Path(o.filename).name}:{o.lineno} in {o.name}" for o in orte]
        if meldungen:
            self._fehler += ["", "Meldungen bis zum Abbruch:"] + [f"- {m}" for m in meldungen]
        self._schreiben()

    @_nie_werfen
    def aktion(self, meldungen, schritt: str | None = None) -> None:
        zeit = f"{self._jetzt():%H:%M:%S}"
        self._aktionen += [f"{zeit} {m}" for m in meldungen]
        if schritt:
            self._schritt = f"{schritt} {zeit}"
        self._schreiben()

    @_nie_werfen
    def senden_beginnt(self, ids) -> None:
        """Direkt vor dem Senden: Auswahl festhalten. Das Schreiben selbst läuft im Hintergrund."""
        ids = list(ids)
        zeilen = [f"Freigabe: {len(ids)} ausgewählt: {', '.join(ids)}"]
        try:
            uebrig = [(bv.vorschlag.id, u) for bv, u in self._erg.vorschlaege if bv.vorschlag.id not in set(ids)]
            nicht = ", ".join(i + ("" if u.frei else " (Veto)") for i, u in uebrig)
            zeilen.append(f"Freigabe: {len(uebrig)} nicht ausgewählt: {nicht or '–'}")
        except Exception as f:  # noqa: BLE001 – die Auswahl selbst muss in jedem Fall festgehalten werden
            zeilen.append(f"Freigabe: nicht ausgewählte unbekannt ({type(f).__name__})")
        self.aktion(zeilen, SENDEN_BEGONNEN)

    @_nie_werfen
    def gesendet(self, meldungen) -> None:
        self.aktion(meldungen, "Senden abgeschlossen")

    @_nie_werfen
    def schliessen(self) -> None:
        """Abschluss festhalten; nach einem Abbruch bleibt der Abbruch stehen."""
        if self._abschluss == LAEUFT:
            self._abschluss, self._ende = BEENDET, self._jetzt()
            self._schreiben()

    def warten(self, sekunden: float = WARTEN_S) -> str | None:
        """Nur beim Schließen: kurz auf die Datei warten; gibt das Problem zurück, wenn der letzte Stand nicht gespeichert ist."""
        try:
            if not self._schreiber.warten(sekunden):
                return "Protokoll noch nicht gespeichert (Datenträger antwortet nicht)"
            return self._schreiber.problem() or (self._probleme[-1] if self.datei is None and self._probleme else None)
        except Exception as f:  # noqa: BLE001
            return f"Protokoll nicht gespeichert ({type(f).__name__})"

    def probleme_abholen(self) -> list[str]:
        aus, self._probleme = self._probleme + self._schreiber.probleme_abholen(), []
        return aus

    # --- Text -------------------------------------------------------------------------------------------------------------
    def _kopf(self) -> list[str]:
        g = self._git
        stand = (g.get("commit") or "unbekannt") + (f", nicht committet: {', '.join(g['geaendert'])}" if g.get("geaendert") else "")
        abschluss = self._abschluss + (f" {self._ende:%d.%m.%Y %H:%M:%S}" if self._ende else "")
        return [f"PROTOKOLL TAGESLAUF: {self._lauf}", f"Beginn: {self.beginn:%d.%m.%Y %H:%M:%S}",
                "Berechnung fertig: " + (f"{self._berechnet:%d.%m.%Y %H:%M:%S}" if self._berechnet else "–"),
                f"Abschluss: {abschluss}", f"Letzter Schritt: {self._schritt}", f"Programmstand: {stand}",
                f"Datei: {self.datei.name if self.datei else 'keine'}"]

    def text(self) -> str:
        """Der ganze Text, bereinigt; Quelle für Datei und Kopierknopf."""
        try:
            if self._journal is not None and self._erg is not None:
                try:
                    self._status = orderstatus(self._journal, [bv.vorschlag.id for bv, _ in self._erg.vorschlaege])
                except Exception:  # noqa: BLE001 – Journal schon geschlossen: letzter bekannter Stand
                    pass
            z = self._kopf()
            if self._fehler:
                z += ["", "ABBRUCH"] + self._fehler
            if self._luecken:
                z += [""] + self._luecken
            z += ["", "AKTIONEN"] + (self._aktionen or ["keine"])
            if self._status:
                z += ["", "ORDERSTATUS (Journal)"] + self._status
            if self._bericht:
                z += ["", "STAND NACH DER BERECHNUNG", self._bericht]
            return bereinigen("\n".join(z) + "\n", self._muster)
        except Exception as f:  # noqa: BLE001
            return f"PROTOKOLL TAGESLAUF: {self._lauf}\nProtokoll nicht lesbar ({type(f).__name__})\n"

    def _schreiben(self) -> None:
        if self.datei is not None:
            self._schreiber.auftrag(self.datei, self.text())

    def _stand_ablegen(self) -> None:
        if self.datei is None:
            return
        e, j = self._erg, self._journal
        stand = {"version": STAND_VERSION, "beginn": self.beginn.isoformat(timespec="seconds"), "protokoll": self.datei.name,
                 "gestoppt": bool(e.gestoppt), "git": self._git, "einstellungen": einstellungen_summen(),
                 "xetra": None if e.xetra is None else str(e.xetra)[:10], "nyse": None if e.nyse is None else str(e.nyse)[:10],
                 "fx": dict(e.fx), "meldungen": [str(m) for m in e.meldungen],
                 "buecher": {b: buch_stand(e, j, b) for b in self._betrieb["buecher"]}}
        self._schreiber.auftrag(self._ordner / "stand" / f"{self.datei.stem}.json",
                                json.dumps(bereinigt(stand, self._muster), ensure_ascii=False, indent=1))
