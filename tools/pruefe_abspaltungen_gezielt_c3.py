r"""c3 Schritt 8 b) (Checkliste c3, docs/FUNDAMENTAL.md): gezielte Prüfung nur der Fälle, die in der Obergrenze am Bestand des
Neulaufs neu sind gegenüber der Prüfung vom 15.11.2026. Methode und Funktionen unverändert aus
tools/pruefe_abspaltungen_gezielt.py; nur die Fallliste und der Berichtspfad sind andere. Nur lesend (SEC über SecClient).

Aufruf:  .venv\Scripts\python tools\pruefe_abspaltungen_gezielt_c3.py
Ergebnis: docs/berichte/2026-12-02_abspaltungen_gezielt_c3.md (Lauf vom 02.12.2026; ein erneuter Lauf überschreibt den
Bericht samt der von Hand ergänzten Einschätzung).
"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pruefe_abspaltungen_gezielt as g  # noqa: E402

BERICHTE = g.PROJEKT_WURZEL / "docs" / "berichte"
C3 = BERICHTE / "2026-12-02_abspaltungen_obergrenze_c3.md"
ALT = BERICHTE / "2026-11-15_abspaltungen_obergrenze.md"


def zeilen_backtest_a(text: str) -> list[str]:
    teil = text.split("## Backtest A")[1].split("## Index-Nachbau")[0]
    return [z for z in teil.splitlines() if z.startswith("| ") and not z.startswith(("| Ticker", "| ---"))]


def schluessel(zeile: str) -> tuple[str, str]:
    teile = zeile.split(" | ")
    return teile[0][2:], teile[1]


def neue_zeilen(c3: str, alt: str) -> list[str]:
    """Kandidatentage von Backtest A im Neulauf, die in der Obergrenze vom 15.11.2026 fehlen (Ticker, Tag)."""
    bekannt = {schluessel(z) for z in zeilen_backtest_a(alt)}
    return [z for z in zeilen_backtest_a(c3) if schluessel(z) not in bekannt]


def main() -> int:
    neu = neue_zeilen(C3.read_text(encoding="utf-8"), ALT.read_text(encoding="utf-8"))
    print(f"{len(neu)} neue Kandidatentage in Backtest A", flush=True)
    with tempfile.TemporaryDirectory() as ordner:
        datei = Path(ordner) / "obergrenze_nur_neu.md"
        datei.write_text("## Backtest A: neue Kandidatentage\n\n" + "\n".join(neu) + "\n\n## Index-Nachbau: Ereignisse\n", encoding="utf-8")
        g.OBERGRENZE = datei
        g.BERICHT = BERICHTE / "2026-12-02_abspaltungen_gezielt_c3.md"
        return g.main()


if __name__ == "__main__":
    sys.exit(main())
