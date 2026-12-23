"""Protokolldatei des Tageslaufs schreiben, ohne den Lauf oder das Senden je aufzuhalten (Jakob 23.12.2026,
docs/BETRIEB.md, Abschnitt „Protokolldatei je Lauf“). Inhalt: betrieb/laufprotokoll.py.

- `Schreiber`: ein eigener Thread schreibt; der Aufrufer übergibt nur den fertigen Text und läuft sofort weiter. Liegen
  mehrere Fassungen an, zählt die neueste. Geschrieben wird in eine Nebendatei, dann ersetzt sie die alte Fassung; bis
  dahin bleibt der letzte Stand unversehrt. Ist die Datei gesperrt, wird kurz erneut versucht, danach entsteht
  `<Name>_ersatz.txt`. Jeder Fehler wird zur Meldung (`probleme_abholen`), nie zur Ausnahme.
- `bereinigen`: geheime Werte aus .env nur als ganze Werte ersetzen, Kontonummern kürzen, Beträge, Stückzahlen und
  Ordernummern unverändert lassen.
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

UNKRITISCH = {"IB_HOST", "IB_PORT", "IB_CLIENT_ID", "TRADING_MODE", "JOURNAL_BACKUP_DIR"}      # Einstellungen, keine Schlüssel
MIN_LAENGE = 6                                             # kürzere Werte (Ports, Schalter) werden nie ersetzt
SCHALTER = {"true", "false", "ja", "nein", "paper", "live", "localhost"}
SCHLUESSELNAME = re.compile(r"KEY|TOKEN|SECRET|PASS|CHAT_ID|QUERY_ID", re.I)       # Name sagt: geheim, auch wenn der Wert wie ein Pfad beginnt
ENTFERNT = "[entfernt]"
KONTO = re.compile(r"\b((?:DU[A-Z]?|U)\d{5,})\b")            # Paper „DU1234567“/„DUR345678“, Live „U1234567“; nie eine ISIN („US45…“)
VERSUCHE, PAUSE_S = 5, 0.2                                 # gesperrte Datei: höchstens eine Sekunde


# --- Geheimnisse -----------------------------------------------------------------------------------------------------------
def _muster(wert: str) -> re.Pattern[str]:
    """Nur der ganze Wert, nie ein Teil einer Zahl oder eines Wortes. Reine Zahlen zusätzlich nie als Betrag oder Ordernummer.
    Einzige Ausnahme von der Wortgrenze: Telegram-Adressen schreiben den Token direkt hinter „/bot“."""
    w = re.escape(wert)
    if wert.isdigit():
        return re.compile(rf"(?<![\w.,\-])(?<!Order ){w}(?!\w|[.,]\d| ?[€×]| (?:EUR|USD|Stück)\b)")
    return re.compile(rf"(?:(?<!\w)|(?<=/bot)){w}(?!\w)")


def geheime_muster(eintraege: dict[str, str | None]) -> list[re.Pattern[str]]:
    """Suchmuster aus den .env-Einträgen; unbekannte Namen gelten als geheim, außer der Wert ist erkennbar unkritisch
    (kurz, Schalter, Pfad). Aus Adressen zählen auch lange Pfadteile (Ping-Kennung), aus dem User-Agent die E-Mail."""
    werte: list[str] = []
    for name, wert in eintraege.items():
        w = (wert or "").strip().strip('"')
        if name in UNKRITISCH or len(w) < MIN_LAENGE or w.lower() in SCHALTER:
            continue
        if not SCHLUESSELNAME.search(name) and re.match(r"[A-Za-z]:[\\/]|[\\/~.]", w):         # Pfad
            continue
        werte.append(w)
        if "://" in w:
            werte += [t for t in urlsplit(w).path.split("/") if len(t) >= 16]
        werte += [m for m in re.findall(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+", w) if m != w]
    return [_muster(w) for w in sorted(set(werte), key=len, reverse=True)]


def muster_aus_env(env_datei: Path) -> list[re.Pattern[str]]:
    """Muster aus .env und aus der Umgebung (gleiche Namen), damit auch ein abweichend gesetzter Wert entfernt wird."""
    from dotenv import dotenv_values

    datei = dict(dotenv_values(env_datei)) if Path(env_datei).exists() else {}
    from tradingbot.betrieb.benachrichtigung import GEHEIME_VARIABLEN
    aus = {f"{n}#umgebung": os.environ.get(n) for n in {*datei, *GEHEIME_VARIABLEN} - UNKRITISCH}
    return geheime_muster({**datei, **aus})


def bereinigen(text: str, muster) -> str:
    for m in muster:
        text = m.sub(ENTFERNT, text)
    return KONTO.sub(lambda m: m.group(1)[:4] + "…", text)


def bereinigt(x, muster):
    """`bereinigen` für alle Texte in einer JSON-Struktur (Zahlen bleiben Zahlen)."""
    if isinstance(x, str):
        return bereinigen(x, muster)
    if isinstance(x, dict):
        return {bereinigt(k, muster): bereinigt(v, muster) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [bereinigt(v, muster) for v in x]
    return x


# --- Schreiben ---------------------------------------------------------------------------------------------------------------
def _nebendatei(pfad: Path, text: str) -> Path:
    halb = pfad.with_name(f"{pfad.name}.{os.getpid()}.halb")
    with halb.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    return halb


def ersatzpfad(pfad: Path) -> Path:
    return pfad.with_name(f"{pfad.stem}_ersatz{pfad.suffix}")


def ablegen(pfad: Path, text: str, *, schlafen=time.sleep) -> str | None:
    """Datei ersetzen; gibt eine Meldung zurück, wenn sie nur unter dem Ersatznamen abgelegt werden konnte. Wirft OSError,
    wenn gar nicht geschrieben werden konnte (die alte Fassung bleibt dann unverändert)."""
    pfad.parent.mkdir(parents=True, exist_ok=True)
    halb = _nebendatei_oder_weg(pfad, text)
    try:
        for i in range(VERSUCHE):
            try:
                os.replace(halb, pfad)
                break
            except PermissionError:
                if i < VERSUCHE - 1:
                    schlafen(PAUSE_S)
        else:
            ersatz = ersatzpfad(pfad)
            os.replace(halb, ersatz)
            return f"Protokolldatei gesperrt (in einem anderen Programm offen?), neuester Stand abgelegt als {ersatz.name}"
    finally:
        _weg(halb)
    _weg(ersatzpfad(pfad))                                  # eigener älterer Ersatz ist damit überholt
    return None


def _nebendatei_oder_weg(pfad: Path, text: str) -> Path:
    try:
        return _nebendatei(pfad, text)
    except BaseException:
        _weg(pfad.with_name(f"{pfad.name}.{os.getpid()}.halb"))
        raise


def _weg(pfad: Path) -> None:
    try:
        pfad.unlink(missing_ok=True)
    except OSError:
        pass


class Schreiber:
    """Schreibt im Hintergrund; `auftrag` kehrt sofort zurück und wirft nie."""

    def __init__(self, ablegen_=None):
        self._ablegen = ablegen_ or (lambda p, t: ablegen(p, t))
        self._bedingung = threading.Condition()
        self._auftraege: dict[Path, str] = {}
        self._arbeitet, self._thread = False, None
        self._neu: list[str] = []
        self._stand: dict[Path, str | None] = {}           # je Datei die Meldung des letzten Versuchs, None = geschrieben

    def auftrag(self, pfad: Path, text: str) -> None:
        try:
            with self._bedingung:
                self._auftraege[Path(pfad)] = text
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._lauf, name="Protokolldatei", daemon=True)
                    self._thread.start()
                self._bedingung.notify_all()
        except Exception as f:  # noqa: BLE001 – kein Thread möglich: nur melden
            self._merken(Path(pfad), f"Protokoll nicht gespeichert ({type(f).__name__})")

    def _merken(self, pfad: Path, meldung: str | None) -> None:
        if meldung and meldung != self._stand.get(pfad):    # dieselbe Störung nur einmal melden
            self._neu.append(meldung)
        self._stand[pfad] = meldung

    def _lauf(self) -> None:
        while True:
            with self._bedingung:
                while not self._auftraege:
                    self._bedingung.wait()
                pfad = next(iter(self._auftraege))
                text = self._auftraege.pop(pfad)
                self._arbeitet = True
            try:
                meldung = self._ablegen(pfad, text)
            except Exception as f:  # noqa: BLE001 – Platte voll, Ordner weg, …
                grund = getattr(f, "strerror", None) or type(f).__name__
                meldung = f"Protokoll nicht gespeichert: {pfad.name} ({grund}); der letzte gespeicherte Stand bleibt"
            with self._bedingung:
                self._merken(pfad, meldung)
                self._arbeitet = False
                self._bedingung.notify_all()

    def warten(self, sekunden: float) -> bool:
        """Bis alles geschrieben ist, höchstens `sekunden`; False = noch nicht fertig."""
        with self._bedingung:
            return self._bedingung.wait_for(lambda: not self._auftraege and not self._arbeitet, timeout=sekunden)

    def probleme_abholen(self) -> list[str]:
        neu, self._neu = self._neu, []
        return neu

    def problem(self) -> str | None:
        return next((m for m in self._stand.values() if m), None)
