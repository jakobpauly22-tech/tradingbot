"""Start des Tageslaufs nach dem Entfernen der alten Oberfläche (Jakob 30.11.2026): Jedes Fenster ist die neue Oberfläche,
die Aufrufe der .bat-Dateien (`--neu`, `--neu --kopie`) wirken unverändert, und die alte Oberfläche ist nicht mehr da."""
import importlib.util
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).parents[2]


@pytest.fixture
def werkzeug():
    spec = importlib.util.spec_from_file_location("werkzeug_tageslauf_start", WURZEL / "tools" / "tageslauf.py")
    w = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    return w


@pytest.mark.parametrize("argumente, erwartet", [
    (["--neu"], ("fenster", False, False)),                  # Tageslauf_neu.bat
    (["--neu", "--kopie"], ("fenster", True, True)),         # Tageslauf_Probe_neu.bat
    ([], ("fenster", False, False)),                         # früher altes Fenster, jetzt das neue
    (["--probe"], ("fenster", True, False)),                 # Probe-Journal, neues Fenster
    (["--kopie"], ("ohne_fenster", True, True)),
    (["--probe", "--ohne-fenster"], ("ohne_fenster", True, False)),
    (["--kopie", "--ohne-fenster", "--schnappschuss-simulieren"], ("ohne_fenster", True, True, "simuliert")),   # Schritt S
])
def test_aufrufe_waehlen_neue_oberflaeche(werkzeug, monkeypatch, argumente, erwartet):
    gesehen = []
    monkeypatch.setattr(werkzeug, "fenster", lambda probe=False, kopie=False: gesehen.append(("fenster", probe, kopie)) or 0)
    monkeypatch.setattr(werkzeug, "ohne_fenster", lambda probe, kopie=False, schnappschuss_simulieren=False: gesehen.append(
        ("ohne_fenster", probe, kopie) + (("simuliert",) if schnappschuss_simulieren else ())) or 0)
    from tradingbot.daten import schicht
    monkeypatch.setattr(schicht.shutil, "rmtree", lambda p: None)  # die echte Probe-Schicht bleibt unberührt
    monkeypatch.setattr(werkzeug, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["tageslauf.py", *argumente])
    assert werkzeug.main() == 0                                  # über die echte Argumentauswertung
    assert gesehen == [erwartet]


@pytest.mark.parametrize("argumente", [
    ["--schnappschuss-simulieren"], ["--kopie", "--schnappschuss-simulieren"], ["--probe", "--ohne-fenster", "--schnappschuss-simulieren"],
    ["--neu", "--kopie", "--ohne-fenster", "--schnappschuss-simulieren"],
])
def test_schnappschuss_simulieren_nur_mit_kopie_ohne_fenster(werkzeug, monkeypatch, argumente):
    """Prognose-Schnappschuss simulieren (Schritt S, Jakob 15.12.2026): nur `--kopie --ohne-fenster`, nie ein Fenster."""
    monkeypatch.setattr(werkzeug, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["tageslauf.py", *argumente])
    with pytest.raises(SystemExit):
        werkzeug.main()


def test_fenster_nutzt_nur_die_neue_oberflaeche(werkzeug):
    quelle = (WURZEL / "tools" / "tageslauf.py").read_text(encoding="utf-8")
    assert "betrieb.oberflaeche import" not in quelle and "Freigabefenster" not in quelle
    assert "from tradingbot.betrieb.oberflaeche_neu import Tagesfenster" in quelle
    assert importlib.util.find_spec("tradingbot.betrieb.oberflaeche") is None


def test_bat_dateien_unveraendert_und_alte_entfernt():
    assert not (WURZEL / "Tageslauf.bat").exists() and not (WURZEL / "Tageslauf_Probe.bat").exists()
    assert '"tools\\tageslauf.py" --neu\n' in (WURZEL / "Tageslauf_neu.bat").read_text(encoding="utf-8").replace("\r\n", "\n")
    assert '"tools\\tageslauf.py" --neu --kopie' in (WURZEL / "Tageslauf_Probe_neu.bat").read_text(encoding="utf-8")
