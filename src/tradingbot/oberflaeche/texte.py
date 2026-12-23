"""Texte der Bücher und Erklärungen (Jakob 23.12.2026): kurze Sätze, einfache Sprache.

Jeder Satz mit einer Zahl trägt seine Quelle als `Beleg(datei, fundstelle)`; die Fundstelle ist ein wörtlicher Ausschnitt der
Datei. Der Test liest beide und schlägt an, wenn sich Quelle oder Zahl ändern."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Beleg:
    datei: str
    fundstelle: str


@dataclass(frozen=True)
class Satz:
    text: str
    belege: tuple[Beleg, ...] = ()


def _s(text: str, *belege: tuple[str, str]) -> Satz:
    return Satz(text, tuple(Beleg(*b) for b in belege))


@dataclass(frozen=True)
class Buchtext:
    name: str
    kurz: str
    ziel: Satz
    regeln: tuple[tuple[str, Satz], ...]                     # Auswahl, Kauft, Verkauft, Prüft
    wissen: tuple[Satz, ...] = field(default=())


FUND, TECH = "docs/FUNDAMENTAL.md", "docs/berichte/2026-11-16_1112_technik_satellite.md"
K_FUND, K_TECH, K_BETR = "config/fundamental.yaml", "config/technik.yaml", "config/betrieb.yaml"
REGIME = "docs/REGIME.md"
BEWERTUNG = "docs/berichte/2026-12-18_datenkorrektur_bewertung.md"

_ETFS = _s("11 ETFs: Aktien, Anleihen und Gold", (TECH, "11 ETFs/ETCs laut"))
_FIRMEN = _s("Bis zu 20 Firmen aus dem S&P 500, ohne Banken, Versicherer und Immobilienfirmen", (K_FUND, "titel: 20 "))
_FIRMA_RAUS = _s("Wenn eine Firma nicht mehr zu den besten 30 gehört, durch einen Filter fällt oder den Index verlässt",
                 (K_FUND, "puffer_rang: 30 "), (K_FUND, "ausgeschiedene Titel werden am nächsten Stichtag immer verkauft"))
_QUARTAL = _s("Einmal im Quartal, am ersten US-Handelstag")
_STOP = "Wenn der Schlusskurs unter dem Stop liegt"
_ZEITSTOP = (K_TECH, "crossover: 63 ")

BUECHER: dict[str, Buchtext] = {
    "real": Buchtext(
        "Echtes Depot", "Welt-ETF kaufen und halten",
        _s("Mit dem Weltmarkt wachsen, günstig und ohne viel Handel."),
        (("Auswahl", _s("Ein ETF auf den gesamten Weltmarkt")), ("Kauft", _s("Sobald die Kasse für ein ganzes Stück reicht")),
         ("Verkauft", _s("Nur beim Umschichten")), ("Prüft", _s("Jeden Abend"))),
        (_s("Breite Streuung schützt nicht vor Krisen. Im Test von Dezember 2018 bis Ende 2024 fiel der Welt-ETF zeitweise um 34,7 %.",
            (REGIME, "| 2 (01.12.2018–31.12.2024) | 0,64 | 0,69 | 0,64 | −18,18 % | −34,71 % |")),)),
    "fundamental_a": Buchtext(
        "Fundamental A", "Solide und günstige US-Firmen",
        _s("Gute Firmen kaufen, solange sie günstig sind."),
        (("Auswahl", _FIRMEN), ("Kauft", _s("Die beste Mischung aus Qualität und günstigem Preis, je zur Hälfte gewichtet")),
         ("Verkauft", _FIRMA_RAUS), ("Prüft", _QUARTAL)),
        (_s("Der Test ist insgesamt nicht bestanden. Das Ziel für die Rendite wurde sehr knapp erreicht, die beiden Ziele für das Risiko nicht.",
            (BEWERTUNG, "(a) knapp bestanden, Gesamturteil weiter verfehlt")),
         _s("Nach Kosten brachte die Auswahl 13,15 % im Jahr. Alle geprüften Firmen zu gleichen Teilen brachten 13,01 %, ohne Kosten gerechnet. "
            "Der Vorsprung ist sehr klein.",
            (BEWERTUNG, "| (a) Rendite ≥ Kontrollportfolio | 13,15 % gegen 13,01 % |")),
         _s("Der Ertrag je Risiko (Sharpe Ratio) lag bei 0,56, beim Vergleichsindex bei 0,80.",
            (BEWERTUNG, "| (b1) Sharpe ≥ S&P 500 ohne Finanzwerte (EUR) | 0,56 gegen 0,80 |")),
         _s("Der größte Rückgang war 44,7 %. Erlaubt waren höchstens 36,6 %.", (BEWERTUNG, "| −44,66 % | −36,57 % |")),
         _s("Vor den Berichtigungen der Daten waren es nach Kosten nur 10,2 % im Jahr.", (FUND, "| Schattenportfolio nach Kosten, vor Steuern | 10,24 % |")),
         _s("Testzeitraum: Oktober 2016 bis Ende 2024, vor Steuern.", (FUND, "| Reihe (01.10.2016–31.12.2024) |")))),
    "fundamental_b": Buchtext(
        "Fundamental B", "Solide US-Firmen, nur Qualität",
        _s("Herausfinden, ob gute Firmen allein reichen, auch wenn ihre Aktien teuer sind."),
        (("Auswahl", _FIRMEN), ("Kauft", _s("Die Firmen mit der besten Qualität, der Preis zählt nicht")), ("Verkauft", _FIRMA_RAUS),
         ("Prüft", _QUARTAL)),
        (_s("Für dieses Buch gibt es keinen eigenen Rücktest. Es läuft als Vergleich zu Fundamental A mit."),)),
    "crossover": Buchtext(
        "Crossover", "Kauft ETFs im Aufwärtstrend",
        _s("Von längeren Aufwärtstrends profitieren und früh aussteigen, wenn sie enden."),
        (("Auswahl", _ETFS),
         ("Kauft", _s("Wenn der 50-Tage-Schnitt über dem 200-Tage-Schnitt liegt", (K_TECH, "crossover:   {schnell: 50, langsam: 200}"))),
         ("Verkauft", _s(f"{_STOP} oder der Trend dreht")), ("Prüft", _s("Jeden Abend"))),
        (_s("Das Testziel wurde verfehlt.", (TECH, "| crossover | **nein** | **nein** |")),
         _s("Ohne Kosten war der größte Rückgang 14,2 %. Kaufen und Halten derselben ETFs kam auf 18,4 %, auch ohne Kosten.",
            (TECH, "| crossover | ohne Kosten | gesamt | 4,35% | 0,55 | -14,19% | 5,14% | 0,59 | -18,41% |")),
         _s("Die Rendite war dabei kleiner: 4,4 % statt 5,1 % im Jahr.",
            (TECH, "| crossover | ohne Kosten | gesamt | 4,35% | 0,55 | -14,19% | 5,14% | 0,59 | -18,41% |")),
         _s("Nach Kosten und mit 1.250 € Startkapital war der größte Rückgang 21,6 %. Kaufen und Halten wurde nach Kosten nicht gerechnet.",
            (TECH, "| crossover | nach Kosten | gesamt | 2,57% | 0,28 | -21,56% |"), (TECH, "Kapital 1,250 € (Schatten)")),
         _s("Testzeitraum: 2013 bis 2024, vor Steuern.", (TECH, "Zeitraum 2013-01-02 bis 2024-12-31"), (TECH, "## Kennzahlen vor Steuern")))),
    "momentum": Buchtext(
        "Momentum", "Hält ETFs, die ein Jahr gestiegen sind",
        _s("Auf das setzen, was im letzten Jahr gestiegen ist. Solche Bewegungen halten oft noch eine Weile an."),
        (("Auswahl", _ETFS),
         ("Kauft", _s("Was auf Jahressicht im Plus liegt, ohne den letzten Monat gerechnet. Verfallene Käufe werden nachgeholt")),
         ("Verkauft", _s(f"{_STOP} oder das Jahresplus bei der Monatsprüfung weg ist. Nach 63 Handelstagen nur, wenn das Signal nicht mehr gilt",
                         (K_TECH, "momentum: 63 "), _ZEITSTOP)),
         ("Prüft", _s("Das Jahresplus einmal im Monat, die Stops jeden Abend"))),
        (_s("Das Testziel wurde verfehlt.", (TECH, "| momentum | **nein** | **nein** |")),
         _s("Ohne Kosten brachte das Buch 4,7 % im Jahr, Kaufen und Halten derselben ETFs 5,1 %, auch ohne Kosten.",
            (TECH, "| momentum | ohne Kosten | gesamt | 4,65% | 0,47 | -13,98% | 5,14% |")),
         _s("Testzeitraum: 2013 bis 2024, vor Steuern.", (TECH, "Zeitraum 2013-01-02 bis 2024-12-31"), (TECH, "## Kennzahlen vor Steuern")))),
    "regime": Buchtext(
        "Regime", "Welt-ETF, steigt bei Gefahr aus",
        _s("Schwere Krisen meiden: Aktien halten, solange die Lage ruhig ist, sonst in die Kasse gehen."),
        (("Auswahl", _s("Welt-ETF oder Kasse")), ("Kauft", _s("Wenn die Warnsignale wieder aus sind")),
         ("Verkauft", _s("Wenn der Welt-ETF unter seinem 10-Monats-Schnitt liegt und zusätzlich Zinsen, Kredite oder Arbeitsmarkt warnen",
                         ("CLAUDE.md", "(10-Monats-Durchschnitt) negativ ist und zugleich Zinskurve, Kreditaufschlag oder Sahm-Regel"))),
         ("Prüft", _s("Einmal im Monat. Nach einem Wechsel bleibt es zwei Monate dabei", ("CLAUDE.md", "monatlich, zwei Monate Haltepflicht")))),
        (_s("Der Rücktest wurde nicht bestanden. Das Buch läuft nur zur Beobachtung mit.", (REGIME, "**V1 hat nicht bestanden.**")),
         _s("Bis 2018 fiel das Buch stärker als der Welt-ETF: 33,3 % statt 24,1 %. Danach fiel es weniger: 18,2 % statt 34,7 %.",
            (REGIME, "| 1 (01.11.2012–30.11.2018) | 0,45 | 0,65 | 0,65 | −33,29 % | −24,12 % |"),
            (REGIME, "| 2 (01.12.2018–31.12.2024) | 0,64 | 0,69 | 0,64 | −18,18 % | −34,71 % |")))),
}


def buchtext(buch: str) -> Buchtext:
    """Text des Buchs; ein neues Buch ohne Text zeigt nur seinen Namen."""
    return BUECHER.get(buch) or Buchtext(buch, "", _s("Für dieses Buch gibt es noch keinen Text."), ())


# Kurze Erklärungen zu Fachbegriffen (Punkt 7). Schlüssel = Begriff, wie er auf den Seiten steht.
ERKLAERUNGEN: dict[str, str] = {
    "Stop": "Fällt der Schlusskurs darunter, schlägt der Bot den Verkauf vor.",
    "Limit": "Mehr als diesen Preis zahlt der Bot beim Kauf nicht.",
    "Seit Start": "Rendite seit dem ersten Tag des Buchs. Einzahlungen verfälschen sie nicht.",
    "Seit Kauf": "Gewinn oder Verlust in Euro gegenüber dem Kauf, einschließlich gebuchter Gebühren. Dividenden zählen hier nicht mit.",
    "Größter Rückgang": "Der größte Verlust vom letzten Höchststand bis zum folgenden Tief, seit Start des Buchs.",
    "Unterschied zum Welt-ETF": "Rendite des Buchs minus Rendite des Welt-ETFs im selben Zeitraum, in Prozentpunkten. Der Welt-ETF ist ohne Kosten gerechnet.",
    "Freie Kasse": "Geld im Buch, das nicht angelegt ist. Dollar sind umgerechnet.",
    "Luft bis Stop": "So weit darf der Kurs fallen, bis der Stop erreicht ist.",
    "50-Tage-Schnitt": "Durchschnitt der letzten 50 Schlusskurse. Er zeigt die mittlere Richtung.",
    "200-Tage-Schnitt": "Durchschnitt der letzten 200 Schlusskurse. Er zeigt die lange Richtung.",
    "Plus auf Jahressicht": "Kursänderung über zwölf Monate, ohne den letzten Monat.",
    "Veto": "Der Risk-Manager verbietet diese Order. Sie lässt sich nicht auswählen.",
    "Read-Only": "Schalter im Gateway. Solange er an ist, kann der Bot nichts senden.",
    "Übungsbuch": "Handelt mit Spielgeld im Paper-Konto und wird immer als Ganzes freigegeben.",
    "Einspruch": "Notiz, dass du die Order mit echtem Geld abgelehnt hättest. Sie ändert nichts an der Order.",
    "Umschichtung": "Einmal im Quartal tauschen die Fundamental-Bücher Firmen aus.",
}
