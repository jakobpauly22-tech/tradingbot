"""Testsperren: echte Zugänge (Jakob 24.11.2026, tests/_testsperre.py) und Schreiben im Betriebsbereich daten/betrieb/
(Jakob 15.12.2026, tests/_betriebssperre.py); beide beim Import aktiv."""
import pytest

import _betriebssperre as betriebssperre
import _testsperre as sperre


@pytest.fixture(autouse=True)
def _zugaenge_gesperrt(request):
    """Vor jedem Test: Zugänge aus der Umgebung entfernen (auch wenn ein früherer Test sie gesetzt hat)."""
    sperre._ZUSTAND["netz"] = request.node.get_closest_marker("netz") is not None
    sperre.entfernen()
    yield
    sperre.entfernen()


@pytest.fixture(autouse=True)
def _dividenden_ohne_yahoo(request, monkeypatch):
    """Erwartete Dividenden (Jakob 17.12.2026): Offline-Tests fragen Yahoo nie; ohne Marker netz liefert die Quelle
    keine Dividenden (der Kassenabgleich stoppt dann wie vor der Vormerkung). Tests geben eigene Quellen mit."""
    if request.node.get_closest_marker("netz") is None:
        from tradingbot.betrieb import dividenden

        monkeypatch.setattr(dividenden, "dividenden_yahoo", lambda ticker: [])
    yield


@pytest.fixture(autouse=True)
def _betriebsbereich_gesperrt():
    """Jeder Schreibversuch unter daten/betrieb/ bricht ab und lässt den Test fehlschlagen, auch wenn der Code die
    Ausnahme abfängt (z. B. Schritte, die „nie werfen“). Tests schreiben in tmp_path oder geben protokoll= an."""
    betriebssperre.VERSUCHE.clear()
    betriebssperre._AKTIV["an"] = True
    try:
        yield
    finally:
        betriebssperre._AKTIV["an"] = False
    if betriebssperre.VERSUCHE:
        pytest.fail("Schreiben im Betriebsbereich daten/betrieb/ (gesperrt): " + "; ".join(betriebssperre.VERSUCHE[:5]))
