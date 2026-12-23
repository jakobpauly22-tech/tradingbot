# Betrieb (Paper Trading) – Abweichungen und Festlegungen

Ablauf am Abend: Abschnitt „Ablauf am Abend“ unten.

## Abweichungen zum Backtest

| Seit | Abweichung | Grund | Wirkung |
| --- | --- | --- | --- |
| 03.11.2026 | **Routing über SMART** mit Xetra (IBIS2) als Primärbörse, Kontrakt per conId, statt Direktrouting an IBIS2 | Direktrouting blockieren die API-Vorsichtseinstellungen (Fehler 10311). Die Einstellungen im Gateway bleiben unverändert (Jakob). | Die Ausführung liegt nicht zwingend in der Xetra-Eröffnungsauktion, die der Backtest unterstellt (Eröffnungskurs). IBKR kann an einen anderen Platz routen, etwa gettex oder Tradegate. Der Ausführungsplatz steht je Ausführung im Journal (`ausfuehrungen.boerse`), damit sich die Abweichung messen lässt. |
| 04.11.2026 | **US-Käufe als Limit-On-Open** (tif OPG) | Ausführung zur Eröffnung, unabhängig von der Freigabezeit | Nimmt IBKR OPG für ein Papier nicht an, wird die Order abgelehnt gemeldet. Ein Ersatz-Ordertyp kommt nur mit Jakobs Zustimmung. Je Ausführung stehen Zeit, Handelsplatz und Eröffnungskurs des Heimatplatzes im Journal, die Abweichung im Protokoll. |
| 03.12.2026 | **US-Käufe einzelner Titel als Tagesorder mit Limit statt Limit-On-Open** (Liste `orders.kauf_tagesorder_statt_opg` in `config/betrieb.yaml`, zunächst nur P) | OPG-Käufe von P verfielen im Paper-Konto an 8 von 13 Tagen, obwohl die Eröffnung unter dem Limit lag (Abschnitt „Diagnose 03.12.2026: OPG-Käufe von P verfallen“). Freigabe Jakob 03.12.2026. | Gleiches Limit (Schluss + 2 %), Gültigkeit DAY statt OPG. Liegt die Eröffnung unter dem Limit, wird kurz nach der Eröffnung im fortlaufenden Handel ausgeführt statt in der Eröffnungsauktion; liegt sie darüber, kann die Order später am Tag noch zum Limit ausgeführt werden, ein Kauf, den der Backtest nicht kennt (er lässt die Order verfallen). Jede Ausführung einer solchen Order ist im Journal markiert (`ausfuehrungen.tagesorder`, `abweichung_eroeffnung`, `eroeffnung_ueber_limit`); bei Eröffnung über dem Limit zusätzlich Ereignis `tagesorder_ueber_limit` und „KAUF OHNE BACKTEST-ENTSPRECHUNG“ im Protokoll. |
| 04.11.2026 | **Nachkauf abgelehnter oder verfallener Käufe** | Restfall eines Aufbaus (Jakob) | Fundamental: bis zum nächsten Quartalsstichtag, mit dem Gewicht vom letzten Stichtag. Technik: solange das Signal gilt (Crossover SMA50 > SMA200, Momentum 12−1 > 0). Der Backtest kennt keine Ablehnungen. **Seit 30.11.2026** nur für Einstiege, die die Strategie selbst nach ihren Regeln erzeugt hat (Technik: Zustand `einstiege_zulaessig`, Ticker → ursprünglicher Signaltag, höchstens 45 Tage; Fundamental: Ziel vom letzten Aufbau bzw. Stichtag). |
| 02.12.2026 | **1-%-Sicherung der Technik-Käufe wieder vom Schluss gemessen (Option 1)** | Entscheidung Jakob 02.12.2026, ersetzt die Sicherung vom 03.11.2026 | Anlass: Am 01.12.2026 bekamen EUNM nur 25 statt 35 Stück (13,9 % statt Ziel 19,7 %), IUSA 27 statt 35 (19,0 % statt 25 %), weil die Sicherung vom Limit (Schluss + 2 %) den Stop-Abstand um etwa 40 % vergrößerte. Jetzt: `n ≤ 1 % × Buchwert / (Schluss − Stop)` in `technikbuch` (momentum und crossover) und im Risk-Manager (Satellite-Käufe), wie im Backtest. **Worst Case bei Ausführung am Limit etwa 1,4 % statt 1,0 % des Buchwerts** (Abstand bis Stop wächst um den Aufschlag von 2 %); der Vorschlag zeigt beide Werte. Wirkt ab dem Lauf vom 02.12.2026. Der Kern der Umstellung (`technikbuch`, Risk-Manager, Tests, diese Zeile) steckt versehentlich im Commit 61ecf11 (c3 Schritt 2); der EUNM-Test vom 01.12.2026 kam danach dazu. |
| 03.11.2026 | **Stückzahl der Technik-Käufe zusätzlich durch die 1-%-Regel vom Limit begrenzt** | Risiko vom schlechtesten Einstieg (Jakob) | Der Backtest begrenzt über das Gewicht (Risiko vom Schluss, Ausführung zur Eröffnung); im Betrieb können es einzelne Stücke weniger sein. Zielgewichte, Reihenfolge nach Stärke und Restkasse kommen aus derselben Funktion `SatelliteStrategie.zielgewichte` wie im Backtest. |
| 23.11.2026 | **Verpasste Ausstiege nur bei weiter erfüllter Bedingung nachgeholt** (Technikbücher) | Verpasster Lauf am 20.11.2026 (Tageslauf wegen nicht verbuchbarer Dividendenbelege gestoppt); am 23.11. wurden vier Stops vom 20.11. nachgeholt, obwohl die Kurse wieder über dem Stop lagen (Jakob) | Der Backtest verkauft zur nächsten Eröffnung nach dem Auslösetag. Im Betrieb entfällt ein verpasster Ausstieg, wenn seine Bedingung am aktuellen Signaltag nicht mehr gilt; die Position bleibt. Jeder Fall steht im Protokoll und im Journal (`ereignisse`, Art `ausstieg_verpasst`), damit sich die Abweichung zählen lässt. Abschnitt „Verpasste Ausstiege (Jakob 23.11.2026)“. |
| 25.11.2026 | **Momentum: Wiedereinstieg am Tag nach einem Stop, wenn das Buch dadurch leer ist („Aufbau wie beim ersten Lauf“)** (Technikbuch momentum; gleicher Pfad gilt für crossover) | Am 25.11. früh liefen Stop-Verkäufe (IUSA, EUNN), das Buch war leer, der Tageslauf schlug 5 Käufe vor (EUNM, EUNN, IUSA, SXR1, EUNK), Jakob gab frei. Begründung Jakob: Einstieg nach starken Kursrückgängen, getrennt vom Signal. Gegenpunkt: Kurs unter SMA200, Momentum-Crash-Risiko (12−1 bleibt nach einem Kurssturz noch eine Weile positiv). | **Backtest:** `Momentum` (`engines/technik/strategien.py`) hat keine Sperre nach einem Stop (`nach_stop` ist leer), prüft Einstiege aber nur einmal je Monat: `tag_ende` setzt `pruefmonat[ticker]` an jedem Handelstag, `einstieg` gibt danach bis zum Monatswechsel `None` zurück. Ein gestoppter Titel kommt also frühestens am ersten Handelstag des Folgemonats zurück, und nur bei 12−1 > 0. **Betrieb:** `tageslauf.py` (ca. Zeile 689–693) setzt bei einem Buch ohne Bestand und ohne Order unterwegs den Zustand zurück (`vor = {}`); `buecher.zustand_laden` setzt dann `pruefmonat = {}` und `gesperrt = {}`. Damit gilt jeder Tag als Monatsprüfung, und alle Titel mit 12−1 > 0 sind sofort kaufbar, auch am Tag nach dem Stop und mitten im Monat. Betrifft jedes Buch, das durch Stops komplett leer wird, nicht nur den ersten Aufbau. Code nicht geändert. **Befund „Zustandsverlust bei leerem Buch“ (momentum und crossover, `tageslauf.py:689-693` / `buecher.zustand_laden`): als Fehler markiert, nicht als gewollte Regel. Behebung geplant in der Woche ab 30.11.2026.** **Behoben am 30.11.2026** (Abschnitt „Zustandsverlust bei leerem Buch“): Die Abweichung besteht seitdem nicht mehr; sie betraf die momentum-Käufe vom 25.11. (SXR1, EUNN, EUNK bis zur Monatsprüfung am 01.12.2026). |
| 03.11.2026 | **Kauflimit auf die gültige Kursstufe abgerundet** (reqMarketRule, gemeinsame Stufe der Regeln von SMART und Xetra) | Fehler 110: SXR1 221,34 € verletzt die Stufe 0,05 € ab 200 € | Das Limit liegt höchstens eine Kursstufe unter Vortagesschluss + 2 %, die 2-%-Grenze bleibt eingehalten. Verkaufslimits (falls künftig) werden aufgerundet. |
| 07.12.2026 | **Tochter einer Abspaltung wird gehalten statt in die Mutter reinvestiert** (dauerhaft, Jakob 07.12.2026, `docs/ABSPALTUNGEN.md`, Festlegung 2) | A4: Fundamental-Bücher halten die Tochter bis zum nächsten Quartalsstichtag; Werte von Hand gibt es nicht | Im Backtest ist die Tochter über den Yahoo-Faktor der Kursreihe stillschweigend in die Mutter reinvestiert, ohne Kosten. Im Betrieb trägt das Buch bis zum Stichtag das Kursrisiko der Tochter und beim Verkauf deren Kosten. Jede gebuchte Abspaltung steht im Journal (`kapitalmassnahmen`, Art `abspaltung`) und ist damit für die Messung „Paper gegen Backtest“ zählbar. |

## Zustandsverlust bei leerem Buch (25.11.2026, behoben 30.11.2026)

- **Fehler (25.11.2026):** Wurde ein Technikbuch (momentum, crossover) durch Stops leer, setzte der Tageslauf den Zustand
  zurück (Monatsprüfung und Sperren gingen verloren, Meldung „noch kein Bestand und keine Order unterwegs – Aufbau wie
  beim ersten Lauf“). Folge: Einstiege mitten im Monat, anders als im Backtest. Dieselbe Fehlerklasse galt für die
  Fundamentalbücher (ein leer gewordenes Buch hätte mitten im Quartal neu aufgebaut).
- **Behebung (Jakob 30.11.2026):**
  - „Erster Aufbau“ nur, wenn das Buch laut Journal noch nie Bestand hatte (`Journal.hatte_bestand`: eine Kauf-Ausführung
    oder ein gebuchter Zugang aus einer Kapitalmaßnahme). Ein durch Ausstiege leeres Buch behält seinen Zustand
    (momentum: `pruefmonat`, Einstieg erst bei der Monatsprüfung; crossover: Sperre nach Stop bis Schluss über SMA50 nach
    dem Stop-Tag; fundamental: Kauf nur am Quartalsstichtag oder über den Nachkauf). Meldung beim ersten Aufbau jetzt
    „noch nie Bestand und keine Order unterwegs – Aufbau wie beim ersten Lauf“.
  - Nachkauf nach Verfall oder Ablehnung (Technik) nur für Einstiege, die die Strategie selbst erzeugt hat
    (`einstiege_zulaessig` im Zustand, Ticker → ursprünglicher Signaltag; ein Nachkauf verlängert die Frist nicht;
    gelöscht bei Bestand oder nach 45 Tagen). Ein Zustand ohne diesen Schlüssel (alle Zustände vor dem 30.11.2026) beginnt
    leer. Verworfene Kandidaten stehen im Protokoll („kein Nachkauf für … – ursprünglicher Einstieg nach den Regeln nicht
    belegt“).
  - Bestandsaufnahme vor der Behebung: real hat keinen Zustand; regime hängt am Monatsprotokoll mit Haltepflicht, nicht
    am Bestand (kein Rücksetzpfad).
- **Gespeicherter Zustand am 30.11.2026 (geprüft gegen das Journal, keine Korrektur nötig):**
  - momentum: `pruefmonat` steht für alle 11 Titel auf 2026-11. Das ist auch der Soll-Stand, weil der Lauf am 25.11.
    die Monatsprüfung für November nach dem Zurücksetzen sofort wieder gesetzt hat. Momentum hat keine Sperren.
    Positionen SXR1, EUNN, EUNK entsprechen dem Bestand (Kauf 26.11.). Die offenen Einträge EUNM und IUSA stammen aus dem
    Nachkauf der stornierten Käufe vom 25.11. und fallen im nächsten Lauf weg, weil der Nachkauf sie nicht mehr erzeugt.
  - crossover: Das Buch war nie leer (IUSP durchgehend im Bestand), der Zustand wurde nie zurückgesetzt. Die Sperren
    stimmen mit den Stops überein (EUNN 06.11., EUNM 17.11., SXR1 18.11.; EUNK 18.11. am 27.11. regulär aufgehoben,
    Schluss 105,12 über SMA50 104,49). Eine Abweichung zum Backtest gibt es nur beim Datum der Sperre von IUSA:
    24.11. statt 20.11., weil der Stop vom 20.11. erst am 24.11. ausgeführt wurde (Verkauf vom 23.11. nicht
    freigegeben). Das ist strenger als der Backtest und eine Folge des verpassten Laufs, nicht des Zustandsverlusts.
- **Probe-Vergleich (Kopie des echten Journals, 30.11.2026 vormittags, Signaltag 27.11.):** Der alte Code schlägt im
  momentum-Buch EUNM (25) und IUSA (27) als Nachkauf vor, der neue Code keinen Kauf. Alle übrigen Vorschläge (keine) und die
  Buchwerte aller sechs Bücher sind gleich. Die crossover-Sperren sind gleich, und es gibt keinen crossover-Vorschlag.
- **Übergangsregel (Jakob 25.11.2026): aufgehoben am 30.11.2026.** Sie lautete: Erscheint „Aufbau wie beim ersten Lauf“
  bei einem Buch, das zuvor Bestand hatte, werden dessen Vorschläge nicht freigegeben.
- **Begrenzung der bisherigen Abweichung (Jakob 26.11.2026):** Jakob hat am 26.11. die offenen momentum-Orders IUSA (27)
  und EUNM (26) im Client Portal storniert (im Journal `verfallen`). SXR1, EUNN und EUNK (ausgeführt 26.11.) bleiben im
  Buch. Die Abweichung vom Backtest besteht für diese Titel bis zur Monatsprüfung am 01.12.2026.

## Gebühren (04.11.2026)

- **Preismodell:** Das Kostenmodell (`config/backtest.yaml`, 1,25 € Minimum an EUR-Börsen) setzt das IBKR-Modell
  „Gestaffelt“ (Tiered) voraus. Das echte Konto ist seit 04.11.2026 darauf umgestellt; vorher galt Festpreis mit 3 €
  Minimum bei SMART.
- **Buchung (Entscheidung Jakob 04.11.2026, ersetzt die Festlegung vom Vormittag):** Das Paper-Konto rechnet Festpreis,
  3 € je Order, und lässt sich nicht umstellen. Journal und Kasse buchen deshalb die tatsächliche IBKR-Gebühr; die Kasse
  je Währung ist Teil des Abgleichs (Toleranz 0,05, Kassenbasis einmalig festgehalten). Die Modellgebühr (Tiered,
  1,25 € Minimum) steht je Ausführung daneben (`gebuehr_modell_eur`). Der Bericht weist den Buchwert zweimal aus: „wie
  gebucht (Paper, Festpreis)“ und „mit Modellgebühr (Tiered)“. Maßgeblich für den späteren Echtbetrieb ist der zweite.
  Der Risk-Manager prüft weiter mit der Modellgebühr. Die gemeldete IBKR-Gebühr steht täglich im Protokoll, damit ein
  späterer Wechsel des Paper-Kontos auf Tiered auffällt.

## Kontrakte (04.11.2026)

`config/kontrakte.yaml` (`tools/kontrakte_pruefen.py`, nur lesend) ordnet 514 Werte zu: Core, Satellite, Xetra-Gold,
EUR.USD (IDEALPRO) und die S&P-500-Aktien. Nicht auflösbar, also beim Senden Veto „Kontrakt unbekannt“:
- **SXRM.DE:** Die ISIN IE00B3VWN518 ist bei IBKR nicht an Xetra handelbar, nur an der SIX (CSBGU0, USD) und der LSE.
  Ob ein Ersatz oder ein anderer Platz kommt, entscheidet Jakob. Bis dahin kann der Satellite diesen Wert nicht kaufen.
- **KVUE:** Unter SMART/USD gibt es keinen Treffer (vermutlich nach der Übernahme nicht mehr gelistet).

## Zusammensetzung des S&P 500 (04.11.2026)

Quelle ist Wikipedia (aktuelle Liste und Änderungstabelle), Stand 01.11.2026; die letzte erfasste Änderung ist vom
06.10.2026 (TWLO rein, WBD und CTVA raus). Kenvue (KVUE) steht dort noch als Mitglied. Der letzte Yahoo-Kurs ist aber
vom 30.10.2026, und bei IBKR gibt es keinen Kontrakt; vermutlich ist die Notierung nach der Übernahme durch Kimberly-Clark
beendet. Seitdem entfernt der Tageslauf vor der Rangliste jeden Titel, dessen letzter Kurs älter als 5 Handelstage ist
oder der in `config/kontrakte.yaml` unter `nicht_aufloesbar` steht, und meldet ihn.

## Ersatz für SXRM (offen, Entscheidung Jakob)

SXRM (IE00B3VWN518) ist bei IBKR nicht an Xetra handelbar. Kandidaten mit demselben Index (ICE US Treasury 7–10 Year)
gibt es nur bei iShares:
- **iShares $ Treasury Bond 7-10yr UCITS ETF USD (Dist), IE00B1FZS798, Xetra IUSM:** Yahoo-Historie ab 02.2009,
  ausschüttend wie IUSA. Replikation laut Quellen „optimiert/Sampling“, also physisch, aber nicht vollständig.
- **EUR-Hedged (Dist) IE00BGPP6697 und (Acc) IE000K1VI152:** Sie folgen der währungsgesicherten Variante des Index.
  Die Xetra-Historie (IBB1 ab 02.2019) reicht nicht bis 2012 zurück.
- Andere 7–10-Jahre-ETFs (Invesco, Xtrackers, Amundi, SPDR) folgen Bloomberg- oder iBoxx-Indizes, nicht dem ICE-Index.

**Entscheidung (Jakob 04.11.2026):** IUSM ersetzt SXRM (gleicher Fonds, ausschüttende Klasse, analog IUSA statt SXR8).
Ausschüttungen fließen wie bei IUSA in die Kasse; es gibt keine neue Variante. Eingetragen in `config/technik.yaml`. Den
Kontrakt trägt `tools/kontrakte_pruefen.py` nach dem Gateway-Start ein, nur wenn IBKR IUSM an Xetra in EUR führt. Bis
dahin bekommt IUSM wie zuvor SXRM ein Veto „Kontrakt unbekannt“.

## Diagnose 03.12.2026: OPG-Käufe von P verfallen (Abhilfe freigegeben von Jakob 03.12.2026)

- **Befund:** P ist Pure Storage, seit 17.04.2026 als Everpure unter dem Ticker P an der NYSE (conId 208813725 unverändert).
  Die Käufe von fundamental_b (Nachkauf) gingen vom 09.11. bis 02.12.2026 dreizehnmal als Limit-On-Open hinaus und
  verfielen jedes Mal. IBKR meldete beim Senden nur `PreSubmitted`, teils mit Warnung 399 („nicht vor 09:30 US/Eastern
  platziert“), wie bei allen ausgeführten US-Käufen. Einen Grund für den Verfall liefert die API ohne laufendes Gateway
  nicht; der Flex-Bericht enthält nur Ausführungen, die Gateway-Logs sind verschlüsselt. „Verfallen“ setzt der Tageslauf,
  wenn die Order nicht mehr offen und die Position unverändert ist.
- **Limit gegen Eröffnung (Yahoo, Ausführungstag):** An 8 von 13 Tagen lag die Eröffnung unter dem Limit, teils deutlich
  (25.11.: Limit 94,04, Eröffnung 86,17; 02.12.: Limit 113,71, Eröffnung 109,85). Nach der Backtest-Regel (Kauf, wenn
  Eröffnung ≤ Limit) hätte P an diesen Tagen gekauft. Am 12.11. wurden alle anderen US-Käufe desselben Abends um 14:30
  UTC ausgeführt (BBY, J, JBHT, WMB, WST), nur P nicht.
- **Unterschied zu den ausgeführten US-Käufen:** im Code keiner (LimitOrder BUY, tif OPG, conId mit Routing SMART,
  Heimatbörse NYSE, USD, Kursstufe 0,01, gleiche Sendezeit). Auffällig ist nur der Titel: Ein-Buchstaben-Ticker nach
  Umbenennung. BF-B verfiel am 10. und 12.11. ebenso trotz Eröffnung unter dem Limit und wurde am 16.11. ohne Änderung
  ausgeführt. Vermutung, nicht belegt: Eigenheit des Paper-Simulators bei Eröffnungsorders dieser Titel.
- **Abhilfe (Jakob 03.12.2026):** Käufe der Titel in `orders.kauf_tagesorder_statt_opg` (zunächst nur P; BF-B nicht,
  solange OPG geht) als Tagesorder mit gleichem Limit. Gesendet wird eine solche Order nur nach dem US-Schluss
  (New-York-Zeit 16:00, halbe Handelstage vorsichtig wie volle); vorher sperrt der Adapter („Tagesorder statt OPG erst
  nach dem US-Schluss“), weil die Order sonst noch in der laufenden Sitzung ausgeführt würde. Der Vorschlag speichert die
  gesendete Gültigkeit (`vorschlaege.tif`).
- **Messung:** Jede Ausführung einer solchen Order trägt `tagesorder = 1`, den Eröffnungskurs, `abweichung_eroeffnung`
  (Preis ÷ Eröffnung − 1) und `eroeffnung_ueber_limit` (1 = Eröffnung über dem Limit, der Backtest hätte nicht gekauft).
  Fehlt der Eröffnungskurs beim Einlesen, holt der nächste Lauf Abweichung und Kennzeichnung nach. Grundlage ist das
  Limit des Vorschlags (Schluss + 2 %) wie im Backtest; gesendet wird es auf die Kursstufe abgerundet.
- **Offen:** Bei laufendem Gateway `reqCompletedOrders` für eine verfallene OPG-Order von P lesen (Status, Grund,
  Zeitstempel). Nach einigen Wochen prüfen, ob P wieder zurück auf OPG kann.

## Kassenbasis und Zeitfenster (04.11.2026)

- Buchungen ohne Buchbezug (Zinsen, Kontogebühren) gehen in die Kassenbasis und werden protokolliert (Ereignis
  `kassenbasis`, Liste im Zustand `_konto`). Der Abgleich stoppt nur, wenn eine Abweichung je Währung 10 € übersteigt
  (`sicherheit.abgleich_buchung_ohne_buchbezug_max`). Ob eine Buchung bis 10 € tatsächlich Zins oder Gebühr ist, kann die
  API nicht belegen (dafür wären Flex-Abfragen nötig). Sie gilt deshalb als „vermutet“ und steht im Protokoll.
- **Zeitpunkt der Freigabe:** Für US-Käufe (Limit-On-Open) und den EUR→USD-Tausch zeigt der Tageslauf einen Hinweis, und
  bei der Freigabe erscheint eine Warnung in der Bestätigung: nicht vor 22:00 Uhr (US-Handel offen) und nicht zwischen
  22:55 und 23:15 Uhr (FX-Tagesschluss). Empfohlen sind 22:05–22:50 Uhr. Das ist ein Hinweis, keine Sperre.
  Ausnahme seit 03.12.2026: US-Käufe als Tagesorder (Liste `orders.kauf_tagesorder_statt_opg`) sendet der Adapter vor dem
  US-Schluss nicht (Sperre; Abschnitt „Diagnose 03.12.2026“).
- **S&P-500-Liste:** Sie wird wöchentlich erneuert (Wikipedia-Cache höchstens 7 Tage alt) und an jedem Quartalsstichtag
  zwingend neu abgerufen. Den Stand zeigt das Protokoll: Abruf der Liste und letzte erfasste Änderung.

## Verpasste Abende: Ausführungen außerhalb des API-Zeitfensters (09.11.2026)

- **Anlass:** Vom 04. bis 08.11.2026 lief kein Tageslauf. Die fünf Orders vom 03.11. wurden am 04.11. ausgeführt, aber
  `reqExecutions` liefert über das Gateway nur den laufenden Tag (am 09.11. geprüft: 0 Ausführungen, auch mit Zeitfilter
  ab 01.11.). Der alte Tageslauf hätte die Orders als „verfallen“ markiert (und als Nachkauf erneut vorgeschlagen) und dann
  am Bestands-Abgleich gestoppt.
- **Festgelegter Weg** (`betrieb/nachtrag.py`, im Tageslauf vor dem Abgleich): Eine Order unterwegs, deren Handelstag vorbei
  ist und die bei IBKR nicht mehr offen ist, gilt nur dann als verfallen, wenn die IBKR-Position nicht von den Büchern
  abweicht (Tausch: USD-Kasse). Weicht sie ab, wird mit Beleg nachgetragen und gemeldet: (a) Flex-Abfrage (Trades;
  `FLEX_TOKEN`, `FLEX_QUERY_ID` in `.env`), sonst (b) Position mit Einstand, nur bei Käufen, die die Position
  allein erklären. Der Preis ergibt sich als Einstand minus angenommener Gebühr je Stück (`config/betrieb.yaml`,
  `nachtrag.gebuehr`, je Markt und Währung, siehe unten), plausibilisiert gegen Limit und Tief/Hoch des Ausführungstags. Ohne Beleg stoppt der Lauf,
  nichts wird gebucht oder verfallen. Quelle je Ausführung in `ausfuehrungen.quelle`, Ereignis `nachtrag` im Journal.
  Werkzeug ohne Tageslauf: `tools/ausfuehrungen_nachtragen.py` (Trockenlauf auf Kopie, `--buchen` mit Sicherung).
- **Beleg des Einstands:** IBKR führt den Einstand inklusive Gebühr. Geprüft am 09.11.: Einstand × Stück − 3,00 € ergibt
  glatte Kurse (IUSA 67,39, SXR1 218,10, IJPA 70,86, IEMA 52,568), und die Kontokasse 990.709,16 € = 1.000.000,00 € −
  9.290,84 € (Summe Einstand × Stück) passt auf den Cent.
- **Kassenbasis erst nach stimmendem Bestand:** Der Kassen-Abgleich (und damit das erstmalige Festhalten der Kassenbasis)
  läuft nur noch, wenn der Bestands-Abgleich stimmt. Sonst hätte die Basis fehlende Käufe verschluckt.
- **Kontokasse:** Das Paper-Konto meldet die Kasse als `$LEDGER-CashBalance`, nicht als `CashBalance`. Bis 09.11. blieb
  der Kassen-Abgleich deshalb stillschweigend ungeprüft („IBKR meldet keine Kontokasse“). Aufgelaufene, noch nicht
  gebuchte Zinsen (`AccruedCash`, am 09.11. 225,74 €) zählen nicht. Werden sie gebucht, gehen sie als Buchung ohne
  Buchbezug in die Kassenbasis, wenn sie unter 10 € liegen. Bei mehr stoppt der Abgleich (siehe offene Punkte im
  Bericht vom 09.11.2026).
- **Probelauf auf einer Kopie des echten Journals:** `tools/tageslauf.py --kopie` (Gateway nur lesend, sendet nie, keine
  Sicherung).

## Verpasste Ausstiege (Jakob 23.11.2026)

**Anlass:** Am 20.11.2026 stoppte der Tageslauf, weil IBKR-Dividendenbelege ohne Ex-Tag und Satz je Stück nicht
verbuchbar waren (Dividendenstopp). Der Lauf vom 23.11. holte die Stops vom 20.11. nach der Regel vom 09.11.2026 nach. Am
23.11. lag der Schluss aber in allen vier Fällen wieder über dem Stop:

| Buch | Titel | Stop | Schluss 20.11. | Schluss 23.11. |
| --- | --- | --- | --- | --- |
| crossover | IUSA.DE | 65,89 € | 64,06 € | 66,30 € |
| crossover | IUSP.DE | 39,48 € | 39,42 € | 39,82 € |
| momentum | EUNN.DE | 68,21 € | 67,03 € | 69,47 € |
| momentum | IUSA.DE | 65,55 € | 64,06 € | 66,30 € |

**Bewusste Nicht-Freigabe (Abweichung):** Jakob hat diese vier Verkäufe vom 23.11.2026 bewusst nicht freigegeben
(`crossover-20261123-IUSA.DE-V`, `crossover-20261123-IUSP.DE-V`, `momentum-20261123-EUNN.DE-V`,
`momentum-20261123-IUSA.DE-V`). Nach der damals geltenden Regel hätten sie verkauft werden müssen. Die Positionen bleiben
also gegen die Regel vom 09.11.2026 im Buch; das ist eine Abweichung vom Backtest. Die neue Regel unten ersetzt die alte
für alle Läufe ab dem 24.11.2026.

**Regel:**
- Ausstiege aus Handelstagen ohne Lauf werden nur vorgeschlagen, wenn ihre Bedingung am aktuellen Signaltag noch gilt
  (`betrieb/buecher.ausstieg_gilt_noch`):
  - Stop: Der Schluss liegt weiter auf oder unter dem Stop (dieselbe Grenze „≤“ wie der Stop der Strategie).
  - Signalende Crossover: SMA50 liegt weiter unter SMA200.
  - Signalende Momentum: 12−1 ist weiter ≤ 0.
  - Bedingter Zeit-Stop (Crossover, Momentum): Das Signal ist weiter erloschen.
- Gilt die Bedingung nicht mehr, gibt es keinen Vorschlag. Die Position bleibt mit Stop und Kauftag im Strategiezustand,
  und die Strategie prüft sie ab dem aktuellen Tag normal weiter. Eine durch den verpassten Stop gesetzte Wiedereinstiegs-
  sperre (Crossover) wird zurückgenommen.
- Protokollzeile: „`<Buch> <Titel>`: Ausstieg vom `<Tag>` verpasst, Bedingung am `<Tag>` nicht mehr erfüllt, Position
  bleibt (Abweichung vom Backtest)“. Journal: Ereignis `ausstieg_verpasst` mit derselben Zeile und dem Auslöser, je Fall
  nur einmal (auch bei mehreren Läufen am selben Abend).
- Einstiege bleiben wie bisher: Einstiege verpasster Tage werden verworfen, gekauft wird nur mit Signal am aktuellen Tag.

**Korrektur der alten Sperren (Jakob 24.11.2026):** Der Lauf vom 23.11. hatte nach der alten Regel im Crossover-Zustand die
Wiedereinstiegssperren IUSA.DE und IUSP.DE (je `gesperrt` = 2026-11-20) gesetzt. Sie wurden am 24.11.2026 einmalig
entfernt (`tools/journal_korrektur_20261124.py`, Sicherung vorher `journal_2026-11-24_103744.sqlite`, je Titel Ereignis
`korrektur` mit altem Wert). Grund: Nach der Regel vom 23.11. ist der verpasste Stop vom 20.11. nicht mehr gültig. Positionen,
Stops und alle übrigen Sperren bleiben unverändert.

## Entscheidungen Jakob 09.11.2026 (nach dem Nachtrag)

- **Verpasste Tage im Technikbuch:** Der Tageslauf prüft die Schlusskurse seit dem letzten Lauf der Reihe nach (Signaltag
  des Vorlaufs im Strategiezustand, `vor_signaltag`). Ausstiege aus verpassten Tagen (Stop, Signalende, Zeit-Stop) werden
  wie im Backtest zur nächsten Gelegenheit nachgeholt; der Vorschlag nennt den Tag („Stop 69.04 gerissen am 06.11.,
  nachgeholt“). Einstiege verpasster Tage werden verworfen, gekauft wird nur, wenn das Signal am aktuellen Tag gilt (auch
  die Monatsprüfung von Momentum läuft am aktuellen Tag). Fundamental- und Realbuch haben keine Tagesausstiege.
  **Geändert am 23.11.2026:** Nachgeholt wird nur noch, wenn die Bedingung am aktuellen Signaltag weiter gilt (Abschnitt
  „Verpasste Ausstiege (Jakob 23.11.2026)“).
- **Zinsen (Jakob 09.11., Zinsbilanz 10.11.2026):** Eine Kassenerhöhung ist eine belegte Zinsbuchung, wenn die
  aufgelaufenen Zinsen (`AccruedCash`) gesunken sind und die **Zinsbilanz** (Gutschrift + aktueller Zinsstand − letzter
  Zinsstand, also die seit dem letzten Lauf neu entstandenen Zinsen) zwischen −0,05 € und geschätztem Tageszins ×
  Kalendertage seit dem letzten Lauf + 1 € liegt. Das deckt zwei Fälle:
  - Die Gutschrift enthält Tage nach dem letzten Lauf.
  - Gutgeschrieben wird nur der Vormonat, während der letzte Lauf schon Tage des neuen Monats enthielt (Rest im neuen
    Zinsstand).

  Weitere Regeln:
  - Der Tageszins wird aus der Veränderung der aufgelaufenen Zinsen zwischen zwei Läufen ohne Gutschrift geschätzt.
    Ohne Schätzung gilt nur der Zuschlag von 1 €.
  - Belegte Zinsbuchungen gehen in die Kassenbasis, mit Ereignis und Protokoll, ohne Stopp. Die Bücher erhalten keine
    Zinsen (wie im Backtest).
  - Andere Abweichungen über 10 € stoppen weiter.
  - Zinsstand, Datum (`zinsstand_tag`) und Tageszins hält jeder stimmende Abgleich im Zustand `_konto` fest.
  - **Änderung 04.12.2026 (Stopp vom 03.12.):** IBKR schreibt am Monatsanfang den aufgelaufenen Stand **zum Zeitpunkt
    der Gutschrift** gut, also inklusive der ersten Monatstage; Flex-Typ „Broker Interest Received“, Beschreibung
    „EUR CREDIT INT FOR NOV-2026“ (03.12.2026: 1.554,52 € = Zinsstand vom 02.12.). Die Grenze der Zinsbilanz war
    Einzelwert × Tage + 1 € (51,37 + 1 = 52,37) und lag unter dem Zuwachs von 54,82 €. Neu: Zinsrate × (Tage + 2
    Nachholtage) + 1 €, weil IBKR nach Wochenende und Feiertag nachbucht (Zuwächse je Lauf 17 bis 164 €). Zinsrate =
    Median der letzten 5 gespeicherten Zuwächse je Lauf ohne Gutschrift (`_konto.zinszuwaechse`, höchstens 10); solange
    weniger als 5 vorliegen, der bisherige Einzelwert `tageszins` mit derselben Formel. Alte Zuwächse aus den
    Journal-Sicherungen werden nicht nachträglich eingelesen.
  - **Flex-Beleg (04.12.2026, `betrieb/zinsen.py`):** Jede belegte Zinsgutschrift wird als „Flex-Beleg folgt“ vorgemerkt
    (`_konto.zins_vormerkungen`, Fenster: letzter Abgleich bis heute). Der Tageslauf bestätigt sie nach den Dividenden
    mit Flex (Währung, Betrag ± 0,05, Tag im Fenster). Weicht der Flex-Betrag ab, oder fehlt der Beleg nach 3
    Xetra-Handelstagen (`dividenden.vormerkung_frist_handelstage`), stoppt der Tageslauf wie bei Dividenden. Ist Flex
    nicht erreichbar, läuft die Frist weiter. Unerklärte Buchungen (keine Abnahme der Zinsen, Zuwachs über der Grenze)
    stoppen unverändert.
- **Flex:** Token und Abfrage-ID nur in der `.env` als `FLEX_TOKEN` und `FLEX_QUERY_ID` (richtet Jakob ein).
- **Flex-Token (Jakob 23.12.2026):** Der Token läuft ab. Das Ablaufdatum steht in `config/betrieb.yaml`
  (`flex.token_gueltig_bis`, heute 22.12.2027), der Token selbst nur in der `.env` und in keiner Meldung.
  - **Vorwarnung:** ab 14 Tage vorher (`flex.warnung_tage`) in jedem Tageslauf, im Protokoll und in der Kurzfassung, auch
    ohne Gateway. Fehlt das Datum, steht das dort ebenfalls.
  - **Abgelehnter Token:** Lehnt IBKR ihn ab (Fehler 1012 abgelaufen, 1015 ungültig), kommt am selben Abend eine
    Sofortmeldung „Flex-Token abgelaufen …“ mit Anleitung (Ereignis `flex_token`), auch wenn der Lauf keinen Beleg braucht. Der
    Bericht wird in jedem Lauf mit Gateway abgerufen; bis 22.12.2026 stand ein Tokenfehler ohne Belegbedarf nur als
    „FlexError“ im Protokoll, die Sofortmeldung kam erst am zweiten Handelstag.
  - **Stopp ohne Beleg:** Der Text nennt den Weg nach der Ursache: Token erneuern, später wiederholen, Zeitraum der Abfrage
    prüfen oder Abfrage einrichten.
  - **Erneuern:** Client Portal → Performance & Reports → Flex Queries → Flex Web Service Configuration (Zahnrad) → „Generate
    New Token“, Laufzeit ein Jahr. Der alte Token wird damit ungültig. Dann `FLEX_TOKEN` in der `.env` ersetzen,
    `flex.token_gueltig_bis` anpassen und den Tageslauf wiederholen.
  - **Anlass:** Probe vom 22.12.2026, 22:00 (Fehler 1012, Stopp richtig, Rat falsch). Der echte Lauf um 22:10 lief mit dem neuen
    Token durch.
  - **Nebenbefund behoben:** Antwortet IBKR erst im zweiten Schritt mit einem Fehler (z. B. 1019 „noch in Arbeit“), nahm ib_async
    die Antwort als leeren Bericht. Das zählt jetzt als fehlgeschlagene Abfrage.
- **Gebühr beim Nachtrag über die Position**, je Markt und Währung (`nachtrag.gebuehr`): Xetra EUR 3,00 € je Order
  (Paper-Festpreis); US-Aktien nach IBKR Pro Fixed, 0,005 USD je Aktie, mindestens 1,00 USD, höchstens 1 % des
  Orderwerts (Quelle: interactivebrokers.com/en/pricing/commissions-stocks.php, geprüft 09.11.2026; FINRA-CAT-Gebühr
  0,000003 USD je Stück vernachlässigt). Die Gebühr ist als „angenommen“ markiert (`ausfuehrungen.gebuehr_angenommen`;
  die fünf Nachträge vom 09.11. ebenso). Beim nächsten Flex-Abruf werden sie abgeglichen: Die abgeleitete Zeile wird
  durch die Flex-Ausführungen ersetzt, alt und neu stehen im Ereignis `nachtrag_abgleich`. Weicht die Stückzahl ab, stoppt
  der Lauf. Fehlt eine Order in der Flex-Abfrage, bleibt sie „angenommen“ (Zeitraum der Abfrage weit genug wählen).

## Read-Only-Vorfall 09.11.2026 und Prüfung vor dem Senden (10.11.2026)

- **Ablauf laut Journal, Freigabeprotokoll und Windows-Ereignisanzeige:**
  - 22:06:48: Freigabe mit Read-Only im Gateway. Die ersten beiden Orders (Crossover: Verkauf EUNN.DE, Kauf EUNK.DE)
    bekamen 22:07:05–21 Fehler 321 („Die API befindet sich im schreibgeschützten Modus“, Status ValidationError) und
    gelangten nie zu IBKR.
  - Ab 22:07:22: Die nächsten Orders (Tausch EUR→USD fundamental_a und _b, 20 + 17 US-Käufe) nahm IBKR sofort an
    (PreSubmitted, permId 192793080–117).
  - 22:07:36: Windows schloss das Fenster („Application Hang“). Das Senden lief im Fenster-Thread, und allein die
    Wartezeiten auf die beiden Ablehnungen (je 8 s) froren es ein. WMT und WST wurden deshalb erst im zweiten Lauf um
    22:08 gesendet, zusammen mit den 4 Momentum-Orders.
- **Festgehalten (Jakob 10.11.2026): Das Gateway parkt unter Read-Only blockierte Orders und sendet sie beim Abschalten
  nach.** Darauf, dass Read-Only das Senden blockiert, ist also kein Verlass; deshalb prüft der Bot vor dem Senden selbst.
  Anmerkung aus dem Abgleich: Die beiden Crossover-Orders mit Fehler 321 wurden nicht nachgesendet. Die Orders, die bei
  IBKR angekommen sind, hat der Bot nach seinem Protokoll erst ab 22:07:22 übergeben und IBKR sofort bestätigt. Ein
  Parken lässt sich aus den Protokollen nicht belegen, aber auch nicht ausschließen. Die Folgerung gilt unabhängig davon.
- **Prüfung vor jedem Senden** (`IbkrBroker.schreibzugriff`): eine reine Abfrage ohne Order (`reqCompletedOrders`). Unter
  Read-Only antwortet das Gateway sofort mit Fehler 321 (geprüft 10.11.2026). Fehler 321 oder keine Antwort in 3 s
  bedeutet: kein `placeOrder`, auch kein Tausch, und die Meldung „Read-Only im Gateway ist aktiv – bitte ausschalten und
  Tageslauf neu starten“. Kommt trotzdem während des Sendens eine 321-Ablehnung, bricht der Bot sofort ab und übergibt
  keine weitere Order. `ValidationError` zählt als „abgelehnt“, nicht mehr als „unbestätigt“.
- **Fenster:** Zwischen den Orders und während des Wartens auf IBKR verarbeitet das Fenster seine Ereignisse
  (kein „Keine Rückmeldung“ mehr). Ein zweites Senden ist gesperrt, solange eines läuft. Jede Ausnahme beim Senden wird
  zur Meldung (Ereignis `senden_abbruch`) und beendet das Fenster nie.
- **Korrektur des Journals** (`tools/journal_korrektur_20261110.py`, nichts storniert):
  - Die beiden Crossover-Orders sind von „unbestaetigt“ auf „abgelehnt“ gesetzt.
  - Der Crossover-Strategiezustand ist auf den Stand nach dem Lauf vom 03.11. zurückgesetzt. Der Tageslauf am 10.11.
    prüft damit die Tage ab 04.11. und schlägt den nachgeholten EUNN-Stop und EUNK neu vor.
  - Alle 41 bei IBKR angekommenen Orders standen schon korrekt als „gesendet“ mit Order-ID im Journal.

## Ablauf am Abend (übernommen aus `docs/BETRIEB_ABEND.md`, entfernt 30.11.2026)

Stand der Freischaltung: Am 03.11.2026 hat Jakob das Senden global eingeschaltet, je Buch zuerst nur **real** und
**crossover**. Am 04.11.2026 folgten Fundamental A, Fundamental B und Momentum, am 15.11.2026 regime
(`config/betrieb.yaml`, `buecher.<buch>.senden_freigeschaltet`). Nicht freigeschaltete Bücher zeigen ihre Vorschläge,
sind aber nicht freigebbar.

### Ablauf

1. **IB Gateway starten** und mit dem Paper-Konto anmelden (Port 4002, nur 127.0.0.1). **Read-Only bleibt zunächst an.**
2. **Ab 18 Uhr `Tageslauf_neu.bat`** starten. Der Tageslauf liest die Ausführungen, gleicht die Bestände ab und rechnet
   die Vorschläge. Dafür reicht Read-Only. Im Protokoll sollten „Gateway verbunden, Konto DU…“ und „Journal gesichert: …“
   stehen. Steht dort „Journal NICHT gesichert“, ist `JOURNAL_BACKUP_DIR` in `.env` nicht gesetzt.
3. **Vorschläge prüfen:** Übersicht je Buch und Detailbereich je Vorschlag. Real: einzeln auswählen; Skalierungsbücher:
   Sammelfreigabe je Buch.
4. **Read-Only im Gateway erst unmittelbar vor der ersten Freigabe ausschalten** (Gateway: Konfiguration → API →
   Einstellungen → „Read-Only API“ abwählen → Übernehmen). Das Fenster bleibt dabei offen. Danach **„Status prüfen“**:
   Erst wenn die Lampe „Schreibzugriff“ grün zeigt, ist „Freigeben und senden“ bedienbar. Vor dem Senden verbindet sich
   der Bot neu, liest die Ausführungen ein und gleicht erneut ab.
5. **„Freigeben und senden“** drücken und bestätigen. Vor dem Senden prüft der Bot den Schreibzugriff zusätzlich selbst
   (seit 10.11.2026). Ist Read-Only noch an, wird **nichts** an IBKR übergeben, auch kein Tausch, und es erscheint
   „Read-Only im Gateway ist aktiv – bitte ausschalten und Tageslauf neu starten“. Die Freigaben bleiben bis 24 Uhr
   gültig. Das Protokoll zeigt je Order „von IBKR angenommen (Order …)“ oder den Grund der Ablehnung. Während des
   Sendens bleibt das Fenster bedienbar, lässt sich aber nicht schließen; **nicht schließen**, bis „Verbindung zum
   Gateway getrennt“ im Protokoll steht.
6. **Nach dem Senden** Read-Only im Gateway wieder einschalten. Das Fenster schließen.

Probe: `Tageslauf_Probe_neu.bat` rechnet auf einer Kopie des echten Journals, Gateway nur lesend, sendet nie, kein
Messbeginn. Read-Only darf dabei an bleiben. Eine Probe auf dem eigenen Probe-Journal (`daten/betrieb/probe`) gibt es
nur noch über die Konsole (`tools/tageslauf.py --probe` mit Fenster oder `--probe --ohne-fenster`).

### Was technisch dahintersteht

- Beim Verbinden ruft der Bot Positionen, offene Orders, Kontodaten und Ausführungen ab (reqExecutions, auch unter
  Read-Only erlaubt). Den Abruf abgeschlossener Orders (ReqCompletedOrders) beim Verbinden schaltet der Bot seit dem
  03.11.2026 ab. Er wird dafür nicht gebraucht, und IBKR hat ihn unter Read-Only als Schreibzugriff abgelehnt. Der
  Abgleich hängt also nicht davon ab, ob Read-Only an oder aus ist. Fehlermeldungen des Gateways landen als
  „(kein Abbruch) Gateway-Meldung …“ im Protokoll. Die Prüfung vor dem Senden nutzt ReqCompletedOrders dagegen gezielt
  als Probe (Abschnitt „Read-Only-Vorfall 09.11.2026“).
- Unter Read-Only lehnt das Gateway auch ReqOpenOrders ab (Meldung 321). Bis Read-Only aus ist, sieht der Bot keine
  offenen Orders bei IBKR. Den Schutz vor Doppelorders übernimmt dann das Journal (Orders unterwegs).
- **Laufsperre:** Solange ein Tageslauf-Fenster offen ist, verweigert ein zweiter Start desselben Journals den Lauf
  (Sperrdatei `daten/betrieb/tageslauf.sperre`, Probe getrennt). Nach einem Absturz wird die Sperre automatisch
  übernommen, weil der eintragende Prozess nicht mehr läuft.
- **Orders unterwegs:** Gesendete, noch nicht ausgeführte Orders reservieren die Kasse (Limit plus höchstens 1 % Gebühr)
  und sperren neue Vorschläge für denselben Titel im selben Buch. Ein zweiter Tageslauf am selben Abend wiederholt
  keine Käufe. Am nächsten Abend werden sie entweder als Ausführung eingelesen oder, wenn nicht ausgeführt, als
  „verfallen“ markiert. Danach ist der Titel wieder frei.
- **1-%-Regel (seit 02.12.2026 vom Schluss, zuvor vom Limit):** Satellite-Käufe riskieren höchstens 1 % des Buchwerts,
  gemessen wie im Backtest vom Schluss bis zum Stop (Entscheidung Jakob 02.12.2026, ersetzt die Messung vom Limit vom
  03.11.2026). Die Stückzahl wird schon im Vorschlag entsprechend begrenzt, der Risk-Manager prüft gleich. Worst Case
  bei Ausführung am Limit etwa 1,4 %.

### Korrektur nach dem ersten Sendeversuch (03.11.2026)

- Der erste Versuch um 20:47 scheiterte: Die Orders 3–7 wurden mit dem Xetra-Kürzel als IBKR-Symbol gesendet (conId 0).
  IBKR führt EUNM als „IEMA“ und EUNN als „IJPA“ und lehnte mit Fehler 200 ab; das Protokoll meldete trotzdem
  „gesendet“. Das Journal ist korrigiert: Die Orders sind „abgelehnt“ und der Messbeginn ist zurückgesetzt
  (`tools/journal_korrektur_20261103.py`).
- Seitdem gilt:
  - Vor jedem Senden wird der Kontrakt qualifiziert (`config/kontrakte.yaml`, erzeugt mit `tools/kontrakte_pruefen.py`).
    Bei unbekanntem Kontrakt wird nicht gesendet, und der Vorschlag bekommt ein Veto „Kontrakt unbekannt“.
  - „Gesendet“ erst bei Annahme durch IBKR (PreSubmitted, Submitted). Eine Ablehnung wird „abgelehnt“ mit Fehlertext,
    ohne Reservierung. Bleibt nach 8 s jede Antwort aus, wird die Order „unbestätigt“: Sie reserviert die Kasse und ist
    im Gateway bzw. Client Portal zu prüfen.
  - Der Messbeginn eines Buchs beginnt erst mit seiner ersten angenommenen Order.

### Am nächsten Abend

Ausführungen und Abgleich prüfen: Stimmt der Abgleich („Bestände aller Bücher stimmen mit IBKR überein“), und sind die
Ausführungen plausibel (Preis ≤ Limit, Gebühr)? Nach dieser Prüfung hat Jakob am 04.11.2026 die übrigen Bücher
freigeschaltet; für neu freizuschaltende Bücher gilt dieselbe Prüfung.

## Neue Oberfläche des Tageslaufs (Jakob 10.11.2026)

- **Variante A: Tkinter mit ttk**, Theme sv-ttk 2.6.1 (reines Python/Tcl, unter Python 3.15/Tk 9.0 geprüft; Extra
  `oberflaeche` in `pyproject.toml`, ohne das Paket ein eingebautes Theme). **Eine spätere Weboberfläche wäre nur zur
  Anzeige; Senden bleibt ausschließlich in Tkinter.**
- **Start:**
  - `Tageslauf_neu.bat` (`tools/tageslauf.py --neu`): echtes Journal.
  - `Tageslauf_Probe_neu.bat` (`--neu --kopie`): Probe auf einer Kopie des echten Journals, Gateway nur lesend, sendet
    nie.
  - Die alte Oberfläche (`Tageslauf.bat`, `Tageslauf_Probe.bat`, `betrieb/oberflaeche.py`) ist am 30.11.2026 entfernt
    (Jakob). `--neu` bleibt als Schalter ohne Wirkung, damit die beiden `_neu.bat` unverändert laufen.
- **Nur Darstellung:** Die Daten kommen aus `betrieb/ansicht.py` (nur lesend). Freigabe und Senden laufen unverändert
  über `freigeben_und_senden`. Wählbar ist wie bisher: ohne Veto, in freigeschalteten Büchern (Probe: alle), Realbuch
  einzeln, Skalierungsbücher als Sammelfreigabe. Neu im Laufergebnis, nur zur Anzeige: Signaltage (Xetra/NYSE), letzte
  Schlusskurse in EUR, SPYI-Reihe.
- **Kopfzeile mit Ampel:**
  - Gateway, Schreibzugriff (Read-Only) und Freigabefenster.
  - Uhrzeit US/FX, alle 30 s neu.
  - Letzter Tageslauf: gelb bei verpassten Handelstagen.
  - Datenstand der Schlusskurse und Senden je Buch.
  - Im Probe-Modus ein oranges Band.
  - Gateway und Schreibzugriff werden **nur beim Start und per „Status prüfen“** geprüft (reine Abfrage ohne Order).
    Bei Read-Only ist „Freigeben und senden“ gesperrt, bis „Status prüfen“ grün zeigt. Vor dem Senden prüft der Bot
    zusätzlich selbst.
- **Übersicht je Buch:**
  - Buchwert wie gebucht und mit Modellgebühr; Kasse je Währung mit reserviertem Anteil.
  - Positionen einklappbar, mit Ø Kaufkurs, Kurs und Wert; offene Orders.
  - **Entwicklung seit Messbeginn:** Buch als TWR (`kennzahlen.performance.zeitgewichtete_rendite`) gegen SPYI Kauf und
    Halten ab dem Schlusskurs am Messbeginn, ohne Kosten, Bruchstücke, mit denselben Einzahlungen wie das Buch (zurzeit
    nur das Startkapital; weitere Einzahlungen führt das Journal noch nicht).
- **Vorschläge:** Tabelle mit Filter je Buch und Detailbereich.
- **Protokoll:** eigener Reiter, Meldungen farbig (ok, Hinweis, Fehler), Filter „nur Hinweise und Fehler“.

### Nach dem ersten Probelauf (10.11.2026)

- **Orders unterwegs (Logikfehler im Probelauf 10:04, galt für beide Oberflächen):** Der Probelauf hat die 39 US-Käufe
  von fundamental_a und fundamental_b als verfallen markiert und neu vorgeschlagen, dazu einen Tausch. Die Ursachen:
  - Die Probe-Verbindung (Client-ID 94) sah die offenen Orders von Client 1 nicht.
  - „Handelstag vorbei“ wurde am Signaltag gemessen (NYSE 06.11.), nicht an der Sitzung, für die die Order gilt (10.11.).

  Behoben:
  - Eine Order gilt für die erste Eröffnung ihres Heimatplatzes nach dem Senden (`nachtrag.gueltig_fuer`).
  - Offene Orders werden über `reqAllOpenOrders` für alle Client-IDs gelesen.
  - **Fundamental-Bücher mit Orders unterwegs gelten als aufgebaut** (Jakob): kein Aufbau, kein Nachkauf, kein Tausch;
    nur der Quartalsstichtag rechnet trotzdem.
  - Folge: Läuft der Tageslauf vor dem NYSE-Schluss, gelten nicht ausgeführte US-Käufe bis zum nächsten Abend als
    unterwegs.

  Test: `tests/betrieb/test_unterwegs.py`.
- **Probe sperrt wie der echte Lauf:** Bei Read-Only (oder ohne Gateway) ist „Freigeben“ auch im Probe-Modus gesperrt,
  bis „Status prüfen“ grün zeigt. Die Probe sendet trotzdem nie.
- **Titel:** „Name (Kürzel)“. Die Namen kommen aus lokalen Quellen, ohne Netz:
  - ETFs und ETCs: `config/technik.yaml` (ohne „(Acc)/(Dist)“); Core: `config/betrieb.yaml` (`core.name`).
  - US-Aktien: zuerst der Yahoo-Namenscache (`daten/cache/namen/yahoo.json`, richtige Schreibweise, z. B. „Domino's
    Pizza“), dann SEC `company_tickers` und der IBKR-Name aus `config/kontrakte.yaml`. SEC und IBKR schreiben in
    Großbuchstaben ohne Apostroph („DOMINOS PIZZA INC“) und dienen nur als Ersatz.
  - Die Rechtsform (Inc., Corporation, Ltd. …) wird weggelassen.
- **Detailbereich:** rechts, verschiebbar, anfangs etwa 40 % der Breite, scrollbar. Gegliedert in:
  - Kopf (Name, Buch, Aktion, Stück, Limit, Wert).
  - Warum.
  - Kennzahlen als Tabelle (Kennzahl, Wert, Branchenmedian, ✓/✗ farbig). Accruals und KGV sind besser, wenn sie unter
    dem Branchenmedian liegen; EBIT/EV, wenn darüber.
  - Filter als Ampel: Piotroski ≥ 7 grün, 4–6 gelb, ≤ 3 rot; Altman nach Zone; Beneish über −1,78 rot.
  - Was dagegen spricht (orange), mit den Hinweisen des Risk-Managers.
  - Widerlegt, wenn.
  - Technisches (conId, Routing, These) eingeklappt.

  Bei Technik-Vorschlägen: Kurs, SMA50, SMA200, Abstand, Momentum, Stop und maximaler Verlust in €. Die Werte kommen aus
  dem neuen Anzeigefeld `BuchVorschlag.daten`; die Rechnung bleibt unverändert.
- **Farben:**
  - Aktion als Schriftfarbe: Kauf grün, Verkauf rot, Tausch blau.
  - Status als Hintergrund der Zeile, weil `ttk.Treeview` keine einzelnen Zellen färben kann: Veto hellrot, freigegeben
    hellgelb, gesendet hellblau, ausgeführt hellgrün, abgelehnt/verfallen grau.
  - Abweichung zu SPYI grün oder rot. Alles andere neutral.

## Benachrichtigungen (Jakob 12.11.2026)

Modul `betrieb/benachrichtigung.py`, Schalter in `config/betrieb.yaml` (`benachrichtigung`), Zugangsdaten nur in `.env`.

- **(a) Kurzfassung** nach jedem echten Tageslauf per Telegram: Signaltage, Abgleich ok, gestoppt oder nicht geprüft,
  Vorschläge je Buch (frei/Veto), Bücher mit Datenbefund, abgelehnte und verfallene Orders seit dem letzten Lauf,
  Buchwert je Buch (wie gebucht und mit Modellgebühr, gegenüber Startkapital und Vortag).
- **(b) Erinnerung**, wenn an einem Xetra-Handelstag bis 22:25 kein Tageslauf lief (auch ein gestoppter Lauf zählt als
  gelaufen):
  - lokal: Aufgabe „TradingBot Waechter“ Mo–Fr 22:25 (der Abendlauf startet laut Ablauf erst nach
    22:15; 13.11.2026) (`tools/waechter.py`, einrichten mit
    `powershell -ExecutionPolicy Bypass -File tools\waechter_einrichten.ps1`); Ergebnis in `daten/betrieb/waechter.log`.
    An Xetra-Feiertagen unter der Woche sendet der Wächter nur ein Lebenszeichen an Healthchecks.
  - extern: Healthchecks.io bekommt nach jedem echten Lauf ein Lebenszeichen ohne Inhalt. Einstellung des Checks: Cron
    `0 18 * * 1-5`, Zeitzone Europe/Berlin, Karenz 5 h (Stand 13.11.2026); Benachrichtigung über die Telegram-Integration von
    Healthchecks. Damit kommt der Alarm um 23:00 auch bei ausgeschaltetem Laptop. Grenzen: Ein Lauf vor 18:00 deckt
    den Tag nicht ab; an Xetra-Feiertagen bei ausgeschaltetem Laptop gibt es einen Fehlalarm. Deshalb den Tageslauf-Check
    (Mo–Fr 18:00, Karenz 5 h) an Xetra-Feiertagen vorher pausieren; er wird mit dem nächsten Ping wieder aktiv
    (Jakob 22.12.2026).
- **(c) Sofortmeldung:** Stopp im Tageslauf (als Kurzfassung mit Kopfzeile „GESTOPPT“), Ausnahme im Tageslauf (nur der
  Typ, dazu Lebenszeichen „fail“), Probleme beim Senden (abgelehnt, unbestätigt, Veto bei der zweiten Prüfung, Gateway
  nicht verbunden, Abgleich vor dem Senden weicht ab, Read-Only, Abbruch, bei IBKR offene Order, die im Journal nicht
  unterwegs ist). Grenze: Lehnt IBKR eine Order erst zur Eröffnung ab, erfährt der Bot das erst beim nächsten
  Abendlauf.
- **Warnungen beim Senden (Jakob 13.11.2026, Vorfall BF-B):** ib_async setzt bei Hinweis-Codes wie 399 („wird nicht vor
  09:30 US/Eastern platziert“) den Status auf `ValidationError`, obwohl die Order aktiv ist. Der Bot nimmt den Status
  deshalb aus orderStatus, nicht aus dem Fehlercode: PreSubmitted/Submitted/Filled = angenommen (Warnung im Meldungstext),
  Cancelled/Inactive = abgelehnt, ohne echten Status nach der Wartezeit = unbestätigt. Einzige Ausnahme ist 321
  (Read-Only), die Order kommt dann nie bei IBKR an und gilt als abgelehnt.
- **Abgleich der offenen Orders nach dem Senden (Jakob 13.11.2026):** Alle bei IBKR offenen Orders (alle Client-IDs,
  `reqAllOpenOrders`) werden mit dem Journal verglichen. Fehlt eine offene Order im Journal (auch ohne orderRef, etwa von
  Hand angelegt) oder ist ihr Vorschlag nicht unterwegs (unterwegs = gesendet, unbestätigt, ausgeführt), kommt die
  Sofortmeldung „Order bei IBKR offen, im Journal nicht unterwegs: <Titel>“ (nur Kürzel) und je Order ein Ereignis
  `order_offen_nicht_unterwegs`. Nichts wird automatisch storniert.
- **Sicherheit:** Der Bot sendet nur (Telegram `sendMessage`), ruft nie Nachrichten ab und öffnet keinen Port; über
  Nachrichten lässt sich nichts auslösen. Inhalte kommen aus einer Positivliste; Freitexte des Tageslaufs (etwa
  Kassenstände des Kontos im Stopptext) gehen nie hinaus, aus einem Stopp nur Kategorie und betroffene Titel. Konto-IDs
  und Werte geheimer `.env`-Variablen werden vor dem Versand zusätzlich entfernt. Ein Fehler beim Melden bricht den
  Tageslauf nie ab und steht im Protokoll (Ereignis `benachrichtigung`). Probe und Kopie melden nie.
- **Echtbetrieb:** `eurobetraege: false` zeigt nur Prozente und Status.
- **Einrichtung (Jakob):** Bot bei @BotFather anlegen, Token als `TELEGRAM_BOT_TOKEN` in `.env`; dem Bot eine Nachricht
  schreiben und die Chat-ID einmalig über `https://api.telegram.org/bot<Token>/getUpdates` im Browser ablesen, als
  `TELEGRAM_CHAT_ID` eintragen (der Bot selbst ruft getUpdates nie auf). Check bei Healthchecks.io anlegen, Ping-URL als
  `HEALTHCHECKS_PING_URL`.
- **Verbindungstest:** `.venv\Scripts\python tools\verbindungstest.py` schickt nur „Verbindung ok“ per Telegram und
  pingt Healthchecks über `…/log` (Eintrag im Protokoll ohne Statuswechsel, überdeckt also keinen ausgefallenen
  Abendlauf). Liest weder Journal noch Gateway; Exit-Code 1, wenn etwas nicht eingerichtet ist oder fehlschlägt.

## Bardividenden und Quellensteuer (A0, Jakob 12.11.2026)

Modul `betrieb/dividenden.py`, Einstellungen in `config/betrieb.yaml` (`dividenden`), Tabelle `kassenbuchungen` im Journal.

- **Beleg:** nur Flex-Bargeldtransaktionen (*Dividends*, *Payment In Lieu Of Dividends*, *Withholding Tax*). Kein Buchen
  ohne Flex-Beleg. Gebucht wird automatisch mit Meldung, je `transactionID` und Buch genau einmal; Storno- und
  Korrekturzeilen sind eigene Belege mit Vorzeichen.
- **Aufteilung:** Bestand je Buch zum Handelsschluss vor dem Ex-Tag (Kauf am Ex-Tag: kein Anspruch). Probe:
  Buchstücke × Satz je Stück (aus der Flex-Beschreibung) = Brutto auf 0,05; sonst keine Buchung und Stopp
  („Dividendenbeleg nicht verbuchbar“). Anteilig nach Stück, auf Cent gerundet, Rest an das letzte Buch. Quellensteuer
  folgt der Aufteilung der zugehörigen Dividende (actionID, sonst Conid und Zahltag).
- **Währung:** in der Originalwährung (USD-Dividende in die USD-Kasse des Buchs), Eurowert zum Kurs des Laufs.
- **Steuer:** jede Buchung trägt einen Hinweis „zu prüfen“ (Kapitalertrag § 20 Abs. 1 Nr. 1 EStG; Quellensteuer
  anrechenbar nach § 32d Abs. 5 EStG; Ersatzzahlung).
- **Zahltag:** Flex reicht nur bis zum Vortag. Der Kassenabgleich hält jede Abnahme von `AccruedDividend` mit dem
  Kassenzugang fest. Ist `dividenden.vormerkung` an und `accrued_dividend_ausweis` (netto/brutto) eingetragen, wird ein
  passender Zugang als „Flex-Beleg folgt“ vorgemerkt statt übernommen oder gestoppt; Dividende und Zinsgutschrift am
  selben Tag: der Rest muss die Zinsregel erfüllen. Bestätigt Flex die Vormerkung nicht innerhalb von 3 Xetra-
  Handelstagen oder weicht Flex-Netto über 0,05 ab: Stopp und Sofortmeldung. Offene Vormerkung: gelbe Lampe
  „Dividenden“ und Zeile in der Kurzfassung.
- **Prüfung brutto/netto:** Beim ersten echten Fall vergleicht der Lauf die Abnahme von `AccruedDividend` mit Brutto und
  Netto laut Flex und meldet das Ergebnis (Ereignis `dividende`). Erst danach trägt Jakob den Ausweis ein und schaltet
  `vormerkung` an. Bis dahin: Zahltag bis 10 € als „vermutet“ in die Kassenbasis, darüber Stopp für einen Tag.
- **„vermutet“-Übernahmen:** stehen in der Kurzfassung (Währung und Betrag; ohne Eurobeträge nur „Kassendifferenz
  übernommen“). Belegt Flex später eine Dividende im selben Zeitfenster mit gleichem Betrag, wird die Übernahme aus der
  Kassenbasis zurückgenommen (keine Doppelzählung).
- **Erwartete Dividende auf den Gutschriftstag (Jakob 17.12.2026):** Anlass Stopp 16.12.2026, Kasse USD +14,36 =
  Ersatzzahlungen BBY 10 × 0,96 + DPZ 2 × 1,99 + HCA 1 × 0,78 (Ex-Tag 15.12.), Flex-Beleg erst am Folgetag; das
  Paper-Konto bucht Ersatzzahlungen brutto ohne Abnahme von `AccruedDividend`. Nur bei einer Kassenerhöhung über 10 €
  (darunter unverändert „vermutet“): erwartete Dividenden = Titel mit Ex-Tag in den letzten 45 Tagen, Stück je Buch vor
  dem Ex-Tag × Satz laut Yahoo (ohne Cache), noch nicht per Flex gebucht und nicht vorgemerkt; je Titel brutto und netto
  mit 15 % und 30 % Quellensteuer. Passt eine Teilmenge mit einem Satz für alle Titel auf max(0,05; 0,01 × Titel)
  (Cent-Rundung je Beleg, Dividende und Quellensteuer getrennt), wird sie als „Dividende, Flex-Beleg folgt“ vorgemerkt
  (`_konto.dividende_erwartet`, zählt bis zur Bestätigung zum Soll). Sonst größte Teilmenge unter dem Zugang mit Rest bis
  10 €: Teilmenge vorgemerkt, Rest „vermutet“. Rest über 10 €, mehr als 12 Kandidaten oder Yahoo ohne Antwort: Stopp wie
  bisher. Bestätigung: Teilsumme der danach per Flex gebuchten Einheiten im Fenster (Zahltag bis Gutschrift) = Betrag →
  aufgelöst, Belege verbraucht (`dividende_erwartet_belege`, gleichen keine „vermutet“-Übernahme mehr aus). Haben alle
  vorgemerkten Titel Belege und keine Teilsumme passt: Stopp „Erwartete Dividende weicht vom Flex-Beleg ab“; ohne
  Bestätigung nach 3 Xetra-Handelstagen: Stopp „… ohne Flex-Beleg nach Frist“. Gebucht wird je Buch nur aus Flex.
  Meldung: Kurzfassung und Telegram „Dividende erwartet, Flex-Beleg folgt: USD 14,36 (BBY, DPZ, HCA; seit …)“, gelbe
  Lampe „Dividenden“. Schalter `dividenden.erwartet_vormerkung`, `erwartet_fenster_tage`, `quellensteuersaetze`.
  Offline-Tests fragen Yahoo nie (`tests/conftest.py`).

## Kapitalmaßnahmen: Erkennen und Stopp je Buch (A1, Jakob 12.11.2026)

A1 erkennt Kapitalmaßnahmen und stoppt das betroffene Buch. A1 selbst bucht nichts: Split, Reverse-Split und Tickerwechsel bucht A2 (Abschnitt unten), Übernahme und Delisting kommen in A3, Abspaltung in A4.

- **Quelle:** Flex-Abschnitt „Corporate Actions“ (`CorporateAction`, `betrieb/kapitalmassnahmen.py`). Die Typ-Kürzel stammen aus der IBKR-Referenz (geprüft 12.11.2026):

  | Kürzel | Bedeutung | Art im Journal |
  | --- | --- | --- |
  | FS, FI | Split | split |
  | RS | Reverse-Split | reverse_split |
  | IC | Issue Change | tickerwechsel |
  | TC | Merger | uebernahme |
  | SO | Spin Off | abspaltung |
  | DW | Delist Worthless | delisting |
  | alle übrigen | | sonstige |

  Achtung: **TC ist ein Merger, kein Tickerwechsel.**
- **Annahmen, am ersten echten Beleg zu prüfen:**
  - Die Zeilen einer Maßnahme werden über `actionID` gebündelt; ohne `actionID` über Typ, Stichtag und Beschreibung.
  - Die Barkomponente steht in `proceeds`, die Stückänderung in `quantity`.
- **Journal:**
  - `kapitalmassnahmen` enthält eine Zeile je Beleg und Buch; `_konto` steht für die Flex-Posten des ganzen Kontos. Status: erkannt → bestätigt → gebucht oder abgelehnt.
  - `kapitalmassnahmen_posten` enthält die Posten: Stück, Barbetrag in Originalwährung, übertragener Einstand und Anschaffungstag.
  - Nur gebuchte Posten zählen. Sie gehen ein in:
    - Bestand
    - Kasse und Kasse je Währung
    - Ø Kaufkurs und „gekauft am“
    - Bestand vor dem Ex-Tag bei Dividenden
  - Steuerhinweis immer „zu prüfen“.
- **Neue Conids:** Sie stehen nur als Vorschlag in `conid_vorschlaege`, mit IBKR-Symbol, ISIN und vorgeschlagenem Yahoo-Ticker. `config/kontrakte.yaml` passt Jakob selbst an.
- **Stopp je Buch** (`betrieb/buchstopp.py`, Zustand `_buchstopps` im Journal):
  - Weicht ein Titel ab, stoppen die Bücher, die ihn halten oder eine Order dafür unterwegs haben. Hält ihn keines, stoppen die Bücher einer erkannten Maßnahme mit diesem Titel.
  - Hält kein Buch die Position und passt keine Maßnahme: Stopp für alles.
  - Bei der Kontokasse gilt ebenfalls Stopp für alles. Ausnahme: Die Differenz passt in Währung und Betrag (± 0,05) zur Barkomponente einer erkannten Maßnahme laut Flex. Dann stoppen nur deren Bücher, und die Kassenbasis bleibt bis zur Buchung unverändert.
  - Ein gestopptes Buch:
    - bekommt keine Vorschläge, keinen Buchwert und keinen neuen Strategiezustand;
    - ist nicht freigebbar und wird beim Senden übersprungen;
    - zeigt eine rote Lampe „Stopp &lt;Buch&gt;“ und „Senden &lt;Buch&gt;: gestoppt“;
    - erscheint in der Kurzfassung mit Kategorie und Titeln, ohne Stück und Beträge;
    - löst beim Eintritt eine Sofortmeldung aus.
  - Die übrigen Bücher laufen weiter.
- **Stop-Loss im gestoppten Technik-Buch:**
  - Es gibt keinen Vorschlag, nur die Sofortmeldung „Stop gerissen in gestopptem Buch: &lt;Titel&gt;“.
  - Ist der Titel von der Maßnahme betroffen, kommt der Zusatz „Werte vor Buchung der Maßnahme, ggf. Fehlalarm“.
  - Titel außerhalb des Universums werden nicht geprüft; das steht im Protokoll.
- **Aufhebung:**
  - Automatisch mit Meldung „Stopp aufgehoben“, aber nur, wenn alle Belege des Stopps für das Buch gebucht sind und der Abgleich des Buchs sauber ist.
  - Verschwindet die Abweichung ohne gebuchten Beleg, bleibt das Buch gestoppt, bis Jakob auf der Buchkarte „Stopp quittieren“ drückt. Die Quittung steht als Ereignis `stopp_quittiert` mit Zeitstempel im Journal.
  - Solange die Abweichung besteht, ist keine Quittung möglich.
- **Backlog (vor Echtgeld):** Ausstiege für nicht betroffene Titel im gestoppten Buch.

## Split, Reverse-Split und Tickerwechsel buchen (A2, Jakob 12.11.2026)

A2 bucht Split (FS, FI), Reverse-Split (RS) und Tickerwechsel (IC) mit Flex-Beleg automatisch und meldet die Buchung (`kapitalmassnahmen.buchen`, im Tageslauf direkt nach dem Erkennen und vor dem Abgleich).

- **Nur bei exakt passender Probe** (Entscheidung 1). Sonst wird nichts gebucht, das Buch bleibt gestoppt und eine Meldung nennt den Grund.
  - Verhältnis r = neue Stück je alte Stück. Beim Split kommt es aus der Beschreibung („SPLIT 2 FOR 1“ → 2, „SPLIT 1 FOR 10“ → 0,1), beim Tickerwechsel aus den Stückzahlen.
  - Flex darf eine Zeile mit der Änderung liefern oder zwei Zeilen (alte Stücke ab, neue zu).
  - Bücher vor dem Stichtag × r: Die ganzen Stück müssen exakt der Flex-Angabe entsprechen. Eine Spitze ist nur mit Barausgleich im Beleg erlaubt; ohne Spitze darf kein Barbetrag über 0,05 im Beleg stehen.
  - Nach der Buchung müssen die Bücher je Titel ganzzahlig exakt der IBKR-Position entsprechen.
- **Buchung je Buch:**
  - Grundlage ist der Bestand des Buchs vor dem Stichtag (`journal.bestand_vor`). Ausführungen am Stichtag laufen schon in neuen Einheiten.
  - Gebucht wird: alte Stücke ab, neue zu. Der Einstand bleibt in Summe gleich (gleitender Durchschnitt), das Anschaffungsdatum wird übernommen. Steuer immer „zu prüfen“.
  - Alles läuft in einer Transaktion (`journal.massnahme_buchen`). Bricht etwas ab, bleibt alles beim Alten; ein zweiter Lauf bucht nicht doppelt.
- **Spitzen beim Reverse-Split** (Entscheidung 2): Jedes Buch bekommt zuerst seine ganzen Stücke. Die übrigen ganzen Stücke gehen einzeln an die Bücher mit dem größten rechnerischen Rest; bei Gleichstand entscheidet der Buchname.
  - Die verbleibende Spitze wird zum Barausgleichskurs laut Beleg (Barbetrag ÷ Spitze des Kontos) abgerechnet: Abgang mit anteiligem Einstand, oder Zukauf, wenn ein Buch aufgerundet wurde. Die Beträge sind auf Cent gerundet, ihre Summe entspricht exakt dem Beleg.
  - Ohne Barausgleichskurs, aber mit Aufrundung, wird nicht gebucht.
  - Jede Buchung steht als Ereignis `kapitalmassnahme_gebucht` im Journal (alt → neu, Einstand, Spitze, Steuer).
- **Werte in Kurseinheiten** (Entscheidung 3). Die vollständige Liste steht in `kapitalmassnahmen.EINHEITEN`; `test_kurseinheiten_vollstaendig` prüft, dass jede Journalspalte und jedes gespeicherte Zustandsfeld eingeordnet ist.

  | Feld | Einheit | Bei Split |
  | --- | --- | --- |
  | Technik-Zustand `stop`, `atr_signal` (in „vor“ und „nach“) | Kurs | ÷ r, Ereignis `kurseinheiten` |
  | offene Vorschläge vor dem Stichtag: `limit_preis`, `letzter_kurs_eur`, `stop` | Kurs | ÷ r |
  | offene Vorschläge vor dem Stichtag: `stueck` | Stück | × r (Stück × Limit und damit die Reservierung bleiben gleich) |
  | Ausführungen (Preis, Stück, Eröffnung), Dividenden (Stück, Satz), Posten | historisch | bleiben (Belegprinzip); die Anzeige rechnet Ø = Einstand ÷ Stück |
  | Zielgewichte, Ränge, Beträge gesamt, Daten, Texte | neutral | bleiben; beim Tickerwechsel wird nur der Schlüssel umbenannt |

  Indikatoren (SMA50/200, ATR, 55-Tage-Hoch, 20-Tage-Tief, RSI, ADX, 12−1) sind nicht gespeichert; jeder Lauf rechnet sie aus der Kursreihe neu. Trailing-Stops mit gespeichertem Hochpunkt gibt es nicht (der Stop ist fest: Einstieg − 2 × ATR). Das Risiko bis zum Stop bleibt gleich: 10 × (100 − 90) = 20 × (50 − 45).
- **Kursreihe** (Entscheidung 4): Solange Yahoo die Historie noch nicht bereinigt hat (Sprung am Stichtag von etwa 1/r, Band ± 15 %), bereinigt der Lauf die Reihe selbst: vor dem Sprung Kurse und Ausschüttung ÷ r, Volumen × r.
  - Das geschieht **nur im Speicher des Laufs**. Der Kurs-Cache, der Tresor und die Backtest-Daten bleiben unberührt.
  - Meldung „Kursreihe X selbst bereinigt … Kurs-Cache unverändert“.
  - Jeder Lauf entscheidet neu; ist kein Sprung mehr da, bleibt die Reihe unverändert. Doppelt bereinigt wird also nie.
  - Danach besteht die Reihe die Datenprüfung (Sprung > 15 %) ohne Ausnahme.
- **Fundamental: Kurs und Kennzahlen je Aktie** (Entscheidung 4, Ergänzung):
  - Die Engine rechnet den Marktwert aus Schluss × Aktienzahl (SEC). Die Aktienzahl wird über die Yahoo-Spalte `split` auf die Kursbasis gebracht (`aktien_splitbereinigt`). E/P und EBIT/EV hängen am Marktwert, die Dividende je Aktie an der Reihe. EPS, Buchwert je Aktie und Dividende je Aktie aus SEC nutzt die Engine nicht direkt.
  - Kurs und Kennzahlen passen erst zusammen, wenn die Reihe im Cache bereinigt ist (kein Sprung) **und** Yahoo den Split als Ereignis mit Faktor r führt. Eine nur im Speicher bereinigte Reihe genügt nicht, weil die Bewertung den Cache liest.
  - Bis dahin bleibt ein Fundamental-Buch, das den Titel hält oder eine Order dafür unterwegs hat, gestoppt. Passt es einmal, wird der Beleg nicht erneut geprüft (`kennzahlen_passend` im Kontozustand).
  - **Split ohne Yahoo-Ereignis (SPYI-Fall, Jakob 12.11.2026):** Beim SPYI-Split vom Februar 2026 führte Yahoo kein Split-Ereignis. Ist die Reihe bereinigt, fehlt das Ereignis aber noch 5 Xetra-Handelstage nach dem Flex-Beleg, schlägt der Bot vor, das Verhältnis aus dem Flex-Beleg für die Aktienzahl zu übernehmen (Kennzeichnung „Quelle: Flex“, Ereignis `flex_split_vorschlag`).
    - Es gilt erst nach Jakobs Quittung in der Oberfläche (Knopf „Split … aus Flex übernehmen“ am gestoppten Buch, Ereignis `flex_split_quittiert` mit Zeitstempel). Hing der Stopp nur daran, hebt er sich sofort auf.
    - Danach trägt die Bewertung den Split am ersten Handelstag ab dem Stichtag in die Split-Spalte ein, nur in einer Kopie (`aktuell.split_ereignisse_ergaenzen`); ein Yahoo-Ereignis bleibt vorrangig. Cache und Backtest bleiben unberührt.
    - Ist die Yahoo-Reihe selbst noch unbereinigt, gibt es keinen Vorschlag; das Buch bleibt gestoppt.
  - **Piotroski „keine neuen Aktien“ (vorgemerkt 12.11., umgesetzt 13.11.2026):** Datenkorrektur, keine neue Variante. t−1 kommt aus derselben Einreichung wie t (Rückfall: Split-Faktoren); wirksam ab dem Rebalancing-Stichtag 04.01.2027 für Auswahl A/B und Risk-Manager-Veto, beim ersten Lauf danach einmal Ereignis `datenkorrektur_angewendet`. Bis dahin rechnet die Bewertung beide Werte mit (`eq_offer_alt`, `eq_offer_neu`, `piotroski_filter_korrigiert`). Ergebnis und Neulauf: docs/FUNDAMENTAL.md, Abschnitt Datenkorrektur.
- **Order über den Stichtag:**
  - Offene Vorschläge vor dem Stichtag werden umgerechnet: Ereignis `order_an_split_angepasst` bei gesendeten Orders, sonst `kurseinheiten`.
  - Das Buch bleibt gestoppt, bis die Order abgeschlossen ist (ausgeführt, storniert oder verfallen).
  - Hat IBKR die Order angepasst (ausgeführte Stück = Stück × r), wird das gemeldet und der Stopp nach sauberem Abgleich aufgehoben.
  - Weicht die Ausführung davon ab (unverändert oder teilweise ausgeführt), bleibt das Buch gestoppt, bis Jakob quittiert (`quittung_noetig`).
  - Beim Tickerwechsel wird eine gesendete Order nicht umgedeutet; noch nicht gesendete Vorschläge für den alten Titel werden „ersetzt“.
  - Ein negativer Bestand in einem Buch stoppt das Buch, auch wenn er mit IBKR übereinstimmt (nur long).
- **Tickerwechsel** (Entscheidung 5): Gebucht wird erst, wenn der neue Conid in `config/kontrakte.yaml` steht. Steht der alte Titel im Technik-Universum, muss auch der neue in `config/technik.yaml` stehen. Bis dahin bleibt das Buch gestoppt und die Meldung nennt den fehlenden Eintrag.
- **Aufhebung:** wie in A1, zusätzlich:
  - Jeder Titel des Stopps muss in einem gebuchten Beleg vorkommen.
  - Für die Titel des Stopps darf keine Order mehr unterwegs sein.
  - Steht `quittung_noetig` im Stopp, hebt nur Jakobs Quittung ihn auf.
- **Anzeige:** Ø Kaufkurs und Einstand werden jetzt als gleitender Durchschnitt über Käufe, Verkäufe und Maßnahmen gerechnet (`journal.einstaende`). Vorher galten nur die Käufe; nach einem Teilverkauf und Split ergab das einen falschen Ø.
- **Restrisiko (Paper akzeptiert, Entscheidung 6):** Eine Order, die abends vor einem Ex-Tag gesendet wird, kann über den Split laufen. A2 erkennt das erst danach.
- **Pflicht vor Echtgeld: A5 (Vorwarnung).** Kapitalmaßnahmen müssen vor dem Senden aus einer Vorwarnung (SEC/Yahoo) bekannt sein, damit keine Order über einen Stichtag läuft; das gilt mindestens für Verkäufe über einen Reverse-Split. Ohne A5 kein Echtgeld.

## Übernahme und Delisting buchen (A3, Jakob 12.11.2026)

A3 bucht Übernahmen (TC, Merger) und Delisting wertlos (DW), aber erst nach Jakobs Bestätigung in der Oberfläche und nur mit Flex-Beleg (`kapitalmassnahmen._buchen_uebernahme`).

- **Ablauf:**
  1. Erkennen (A1): Das Buch, das den Titel hält, wird gestoppt. Eine erkannte Maßnahme stoppt das Buch jetzt auch ohne Abweichung zu IBKR.
  2. Am gestoppten Buch zeigt die Oberfläche die Konditionen laut Flex-Beleg (Verhältnis, Barbetrag je Aktie, Flex-Posten) mit den Knöpfen „Bestätigen“ und „Ablehnen“. Beides steht mit Zeitstempel im Journal (`massnahme_bestaetigt`, `massnahme_abgelehnt`).
  3. Gebucht wird im nächsten Tageslauf nach der Bestätigung (Entscheidung 2), nur bei exakt passender Probe. Sonst bleibt der Stopp, und eine Meldung nennt den Grund.
- **Probe:**
  - Abgang laut Flex = Bücher vor dem Stichtag.
  - Neue ganze Stück = floor(Stück × Verhältnis) laut Flex, verteilt nach größtem Rest (wie A2).
  - Barbetrag laut Flex = Stück × Barbetrag je Aktie (Barzuzahlung) + Spitzenausgleich. Gibt es keine Spitze, muss der Barbetrag auf ± 0,05 passen.
  - Danach Bücher = IBKR-Position.
  - Der neue Conid muss in `config/kontrakte.yaml` stehen.
- **Konditionen:** Sie werden aus der IBKR-Beschreibung gelesen („… WITH &lt;ISIN&gt; 14625 FOR 100000 AND USD 3.50“, „… FOR USD 50.00 PER SHARE“). Das Format ist am ersten echten Beleg zu prüfen. Werte von Hand gibt es nicht; ist die Beschreibung nicht lesbar, gelten die Flex-Stückzahlen und -Beträge.
- **Einstand und Barkomponente** (Entscheidung 1):
  - Der Einstand geht voll auf die neuen Aktien über (Anschaffungsdatum übernommen); nur eine verkaufte Spitze nimmt ihren Anteil mit.
  - Jeder Posten trägt eine Art (`kapitalmassnahmen_posten.art`), steuerlich getrennt von Dividenden und Veräußerungen:
    - `barzuzahlung`: „Barzuzahlung (§ 20 Abs. 4a, zu prüfen)“. Lässt sich umrechnen, falls die Vorschrift nicht greift.
    - `barabfindung`: reine Barübernahme, Veräußerung § 20 Abs. 2, zu prüfen.
    - `spitzenausgleich`: Bruchteil, Veräußerung, zu prüfen (gilt auch für die Spitzen aus A2).
    - `bestand`: Stückposten mit übertragenem Einstand.
- **Delisting:**
  - Nur DW gilt als „Delisting wertlos“: Der Titel wird ausgebucht, der Einstand wird zum Verlust.
  - Ein DW mit Gegenleistung im Beleg wird nicht gebucht.
  - Ein Delisting, bei dem der Handel weitergeht (z. B. außerbörslich), ist kein DW. Ein unbekanntes Kürzel stoppt wie in A1 und wird nie automatisch gebucht. Die Oberfläche bietet dafür nur „Ablehnen (nicht buchen)“, danach kommt die Quittung.
- **Ablehnen** (Entscheidung 4): Status „abgelehnt“, das Buch bleibt gestoppt bis zur Quittung. Abweichungen der Titel einer abgelehnten Maßnahme werden weiter dem Buch zugeordnet (kein Stopp für alles). Quittieren geht erst, wenn der Abgleich des Buchs sauber ist.
- **Strategiezustand:** Der untergegangene Titel fällt aus der Technik-Position und aus Fundamental-Ziel und -Rang, damit es keinen Nachkauf eines delisteten Titels gibt. Gesendete Orders werden nicht umgedeutet: Das Buch bleibt gestoppt, bis sie abgeschlossen sind. Nicht gesendete Vorschläge werden „ersetzt“.
- **Fremdtitel** (Entscheidung 3):
  - Fundamental-Bücher halten erhaltene Aktien bis zum nächsten Quartalsstichtag; dann entscheidet die Auswahlregel. Ein Titel außerhalb des gefilterten Universums wird verkauft.
  - Technik-Bücher bekommen im nächsten Lauf einen Ausstiegsvorschlag für jeden Titel außerhalb des Universums (Ausstiege sind immer erlaubt).
- **Kenvue** (Primärquellen geprüft 12.11.2026): Gemeinsame Pressemitteilung vom 03.11.2025: 3,50 USD bar und 0,14625 Kimberly-Clark-Aktien je Kenvue-Aktie. 8-K vom 02.11.2026: Vollzug am 02.11.2026, Bruchteile bar zum VWAP-Durchschnitt der 5 Handelstage vor dem Vollzug. Kein Buch hielt KVUE; der Fall dient als Test (`test_kapitalmassnahmen_a3.py`).


## Abspaltung buchen (A4, Jakob 13.11.2026)

A4 bucht Abspaltungen (SO, Spin-off) nach Jakobs Bestätigung in der Oberfläche, nur mit Flex-Beleg (`kapitalmassnahmen._buchen_abspaltung`).

- **Erkennen:** Die Mutter steht nur in der Beschreibung („CMCSA(US20030N1019) SPINOFF 1 FOR 25 (VSNT, …)“), die Flex-Zeile nennt die Tochter. A1 ergänzt die Mutter, damit das Buch, das sie hält, gestoppt wird. Format am ersten echten Beleg prüfen.
- **Bestätigung** (Entscheidung 1): wie A3. Die Oberfläche zeigt Mutter, Verhältnis und Flex-Posten; gebucht wird im nächsten Tageslauf, nur bei exakt passender Probe.
- **Probe:** Mutter-Stückzahl unverändert; Tochter = floor(Stück × Verhältnis) laut Flex, Spitzen nach größtem Rest, Bruchteile nur mit Barausgleich; danach Bücher = IBKR-Position für Mutter und Tochter. **Keine ganze Tochter** (S7, z. B. 22 CMCSA → 0,88 VSNT): gebucht werden nur Einstandsaufteilung der Mutter und Barausgleich; der Barbetrag kommt aus dem Beleg (Tochter-Zeile mit 0 Stück) oder, ohne Tochter-Zeile, aus genau einer Flex-Bargeldtransaktion „cash in lieu“/„fraction“ mit Bezug auf Mutter oder Tochter (Symbol, ISIN, Conid) im Fenster −3 bis +10 Kalendertage um den Stichtag (nicht Dividenden-Ersatzzahlungen, jede Transaktion nur einmal). Fehlt beides: Abbruch „keine Tochter im Beleg“.
- **Einstand** (Jakobs Regel; Kurstag seit S7, Jakob 08.12.2026): Aufteilung nach den Schlusskursen am **Ex-Tag** = Ereignis der Yahoo-Kursreihe der Mutter bis 3 Handelstage um den Stichtag des Belegs, nie ein früherer Stichtag aus dem Beleg; Kurse unbereinigt (Rohkurs: Yahoo-`close` mal alle späteren Faktoren der Spalte `split`). Ohne Yahoo-Ereignis (APTV-Muster) gilt der Ex-Tag aus der S5-Vorwarnung (Verteilungstag aus 8-K/Form 10 höchstens 10 Tage um den Stichtag, Ex-Tag = erster NYSE-Handelstag danach; Quelle im Buchungstext); fehlt auch die, wartet die Buchung mit Meldung „Ex-Tag nicht bestimmbar“, das Buch bleibt gestoppt. Die S6-Prüfung der Kursreihe rechnet mit demselben Ex-Tag und denselben unbereinigten Kursen. Anteil Tochter = r · C_Tochter / (r · C_Tochter + C_Mutter). Die Summe bleibt gleich; eine verkaufte Spitze nimmt ihren Anteil mit. Fehlt ein Kurs, wartet die Buchung, das Buch bleibt gestoppt. Posten-Art der Mutter: `einstand_aufteilung` (Stück unverändert).
- **Anschaffungsdatum** (Entscheidung 2): Datum der Mutterposten, „zu prüfen“. Das Journal führt den Einstand als gleitenden Durchschnitt mit dem Tag des ersten Kaufs; der Buchungstext nennt zusätzlich alle Kaufposten der Mutter mit Datum und Stück.
- **Form 8937:** In der Oberfläche kann der Anteil der Mutter laut Form 8937 mit Quelle eingetragen werden, auch nach der Buchung. Das Journal (Ereignis `form8937`) zeigt beide Aufteilungen und die Differenz; gebucht bleibt nach Schlusskursen.
- **Steuer:** „zu prüfen“: Abspaltung nach § 20 Abs. 4a Satz 7 EStG oder Sachausschüttung; der Buchungstext nennt den Wert der Tochter am Kurstag.
- **Tochter ohne Conid** (Entscheidung 3): nur Meldung, das Buch läuft weiter. Steht am Quartalsstichtag ihr Verkauf an, ist nur dieser Titel gesperrt (Zustand `verkauf_gesperrt`), mit täglicher Sofortmeldung, bis die Conid in `config/kontrakte.yaml` steht; dann schlägt der nächste Lauf den Verkauf vor.
- **Halten:** Fundamental-Bücher halten die Tochter bis zum nächsten Quartalsstichtag; dann entscheidet die Auswahlregel (wie Fremdtitel in A3).
- **Vorschläge der Mutter** vor dem Stichtag bleiben stehen, mit dem Hinweis „Limit prüfen“ (der Kurs fällt um den Wert der Tochter).
- **Test:** nachgestellt mit Versant (1 VSNT je 25 CMCSA), `tests/betrieb/test_kapitalmassnahmen_a4.py`.
- **Pflicht vor Echtgeld: FIFO-Steuerauswertung** (Jakob 13.11.2026). Das Journal führt den Einstand als gleitenden Durchschnitt; vor Echtgeld kommt eine Auswertung nach FIFO aus den Einzelausführungen (§ 20 Abs. 4 Satz 7 EStG), einschließlich der Anschaffungsdaten aus Kapitalmaßnahmen. Kein Umbau des Journals.

## Vorwarnung Abspaltung und Kursreihe der Mutter (Abspaltungen S5/S6, Jakob 07.12.2026)

Festlegungen und Herleitung in `docs/ABSPALTUNGEN.md` (Festlegungen 4–6, Stand S5 + S6); Code `betrieb/abspaltung_vorwarnung.py`.

- **Woher die Vorwarnung kommt:** Der Tageslauf legt die Ziele ab (Bestand aller Bücher, Top 40 von A und B;
  `daten/betrieb/abspaltung/ziele.json`). Der SEC-Lauf (`tools/sec_aktualisieren.py`, wöchentlich mit `--wenn-faellig`)
  prüft danach im selben Lauf die 8-K der Ziele (Abspaltung mit Ankündigung) und neue Form 10-12B/10-12G, die eine Mutter
  nennen, und schreibt `daten/betrieb/abspaltung/vorwarnungen.json`. Ein Fehler dabei steht nur im Protokoll
  (`daten/betrieb/sec_aktualisierung.log`), der Ausgang des SEC-Laufs bleibt.
- **Neue Meldungen im Tageslauf:**
  - „Vorwarnung Abspaltung: <Titel> – 8-K der Mutter … / Form 10 der Tochter …; erwarteter Verteilungstag TT.MM.JJJJ“
    (oder „Termin nicht lesbar“), mit Grund (Bestand <Buch>, Top 40 A/B). Gemeldet bis 10 Tage nach dem Termin, ohne
    Termin 90 Tage ab Einreichung; „– quittiert“, wenn die Vorwarnung quittiert ist.
  - „Vorwarnung Abspaltung veraltet: letzter Abruf …“ nach 8 Tagen ohne Abruf; „noch kein Abruf im SEC-Lauf“.
  - „Kursreihe der Mutter <Titel> (Abspaltung <Beleg> am …): ohne Yahoo-Ereignis …“ (APTV-Muster) oder „Yahoo-Faktor …
    unplausibel – erwartet …“ (Abweichung über 3 %, `abspaltung_kursreihe_toleranz`). Gilt für Abspaltungen laut Flex
    (erkannt oder gebucht) der letzten 30 Tage, auch als Sofortmeldung. Nur Meldung, keine Bereinigung, kein Stopp.
- **Stopp nach Regel 5:** Ex-Tag = erster NYSE-Handelstag nach dem erwarteten Verteilungstag. Liegt 3 Xetra-Handelstage
  danach kein Flex-Beleg SO für die Mutter vor (erkannt oder gebucht, Stichtag ±10 Tage um den Termin), wird jedes Buch
  gestoppt, das die Mutter vor dem Ex-Tag hielt (Buchstopp „Abweichung zu IBKR ohne Beleg“, Text „Abspaltung angekündigt
  …, Ex-Tag …, 3 Xetra-Handelstage danach kein Flex-Beleg SO – Buch gestoppt (Festlegung 5)“). Werte von Hand gibt es
  nicht; der Scheinverlust bleibt dokumentiert.
- **Weg zur Quittierung:**
  1. Prüfen, warum kein Flex-Beleg kam (Abspaltung verschoben, abgesagt, Fehltreffer, Beleg noch unterwegs). Kommt der
     Beleg noch, läuft alles über A1/A4 (Erkennen, Bestätigen, Buchen) und der Stopp gehört zur Maßnahme.
  2. Sonst die Vorwarnung in `config/betrieb.yaml` unter `abspaltung_vorwarnung_quittiert` eintragen: `schluessel`
     (Accession-Nummer aus der Meldung), `symbol`, `grund`, `datum`, `von`. Ab dem nächsten Lauf greift Regel 5 für diese
     Vorwarnung nicht mehr.
  3. Der Buchstopp bleibt dann mit „Abweichung ohne gebuchten Beleg verschwunden“ stehen; ihn in der Oberfläche
     quittieren (wie jeden Buchstopp ohne Beleg).

### Vorläufiger Anspruch zwischen Ex-Tag und Flex-Buchung (G1, Jakob 21.12.2026)

Code `betrieb/abspaltung_anspruch.py`; Herleitung in `docs/ABSPALTUNGEN.md`, Abschnitt 8.

- **Vorwarnung:** Sie liest jetzt zusätzlich das Verhältnis aus dem 8-K („one share of … for every N shares“) und das
  Tochtersymbol aus dem Form 10 („under the symbol …“). Beides steht in der Meldung: „(VSNT, Verhältnis 0.04)“. Bei zwei
  Töchtern (UTC-Muster) oder widersprüchlichen Angaben gibt es kein Verhältnis.
- **Ab dem Ex-Tag zählt der Anspruch im Buchwert.** Ex-Tag ist das Yahoo-Ereignis der Mutter bis 3 Handelstage um den
  erwarteten Tag, sonst der erste NYSE-Handelstag nach dem Verteilungstag. Je Buch, das die Mutter vor dem Ex-Tag hielt:
  - Wert = Bestand × Verhältnis × letzter Schlusskurs der Tochter (USD) / EURUSD des Laufs.
  - Er wirkt auf Buchwert, Monatsrendite und Abstand vom Hoch im Risk-Manager.
  - Er ist weder Bestand noch Kasse und begründet keine Orders.
  - Ablage in der Journal-Tabelle `abspaltung_ansprueche` (je Buch, Lauftag, Mutter), Meldung „<Buch>: vorläufiger
    Anspruch Abspaltung …“.
- **Ende:** Der Anspruch endet, sobald die Abspaltung im Buch laut Flex gebucht ist (A4). Weicht das Verhältnis laut Flex
  ab, gibt es eine Meldung; die Buchung gilt.
  - Ohne Beleg bleibt der Anspruch bestehen; die Meldung trägt dann „– noch kein Flex-Beleg“, und Regel 5 stoppt das
    Buch wie bisher.
  - Eine Quittung (`abspaltung_vorwarnung_quittiert`) heißt nur „gesehen, in Ordnung“ und beendet ihn nicht (Jakob
    21.12.2026).
  - **Abgesagte Abspaltung:** Eintrag in `config/betrieb.yaml` unter `abspaltung_abgesagt` mit `mutter` (Yahoo-Symbol),
    `datum` und `grund`. Er beendet für alle Vorwarnungen zu dieser Mutter, die bis zu diesem Datum eingereicht sind,
    Meldung, Regel 5 und Anspruch.
  - Sonst endet der Anspruch, wenn die Vorwarnung nach 180 Tagen aus der Ablage fällt.
- **Fehlt etwas** (Verhältnis, Tochtersymbol oder Schlusskurs der Tochter), gibt es keinen Anspruch, nur die Meldung
  „kein vorläufiger Anspruch (…); Buchwert … zeigt bis zur Flex-Buchung einen Scheinverlust“.
- Nichts wird rückwirkend gebucht. Ein Fehler in der Berechnung erzeugt nur eine Meldung.

## Eigener Kurs-Cache des Betriebs (Befund 5, Jakob 16./17.11.2026)

- **Anlass:** Tageslauf, Senden, Fundamental-Bewertung und Regimebuch luden Kurse über `daten/cache/kurse`, den auch die
  Backtests lesen. Bei einem neuen Split lädt der Kurslader die ganze Historie neu; ein Betriebslauf konnte so die
  Entwicklungsdaten bis 2024 ersetzen.
- **Regel:** Im Betriebsmodus nutzt `lade_kurse` ohne ausdrücklichen Cache nur `daten/betrieb/cache/kurse`
  (`daten.kurse.kurscache`, `betrieb/kurscache.py`). Außerhalb des Betriebsmodus ändert sich nichts.
- **Einmalige Übernahme:** Beim ersten Lauf im Betriebsmodus, auch bei einem Probelauf (`--kopie`, `--probe`), werden alle
  Kursdateien aus `daten/cache/kurse` kopiert, ohne Downloads. Die Marke `daten/betrieb/cache/kurse/UEBERNAHME.json` hält
  Zeitpunkt und Zahl der Dateien fest; danach wird nie wieder kopiert. Das Protokoll jedes Laufs nennt den Kurs-Cache, beim
  ersten Mal mit der Zahl der übernommenen Dateien (Jakob 17.11.2026).
- **Nicht umfasst:** SEC-Fakten der Fundamental-Bewertung liegen weiter im Standard-Cache (kein Kurs-Cache; Backtests
  begrenzen sie über `filed`).

## Gegenläufige Orders im selben Titel (Befund 2, Jakob 16.11.2026)

- **Anlass:** Realbuch und „regime“ handeln beide SPYI.DE. Ein Kauf des einen und ein Verkauf des anderen lägen in derselben
  Eröffnungsauktion im selben Konto. Wie IBKR das behandelt, ist nicht verlässlich belegt; der Bot schließt es selbst aus.
- **Regel vor dem Senden** (`betrieb/gegenlaeufig.py`, eingebunden in die Sendeschleife):
  - Liegt im selben Titel schon eine Order eines anderen Buchs in Gegenrichtung (unterwegs oder bei IBKR offen, auch ohne
    Bot-Kennung), wird die neue nicht gesendet.
  - Kommen am selben Abend beide Richtungen neu, geht der Verkauf raus (Risiko senken), der Kauf wartet.
  - „Wartet“: Meldung „WARTET – gegenläufige Order im selben Titel“, Ereignis `wartet_gegenlaeufig`, eigene Kategorie in
    der Sofortmeldung nach dem Senden. Die Freigabe bleibt bis zu ihrem Ablauf stehen; der Vorschlag kommt am nächsten
    Abend von selbst wieder. Gleiche Richtung in mehreren Büchern bleibt erlaubt, Tausch ist nicht betroffen.

## Zwei Orders im selben Titel nach einem verpassten Abend (Befund 17, Jakob 16.11.2026)

- Die Abweichung zur IBKR-Position wird je Titel gemessen; nach einem verpassten Abend gelten deshalb alle Orders eines
  Titels als Verdacht. Bisher stoppte der Lauf, wenn nur eine davon ausgeführt war („alles oder nichts“).
- **Neu** (`betrieb/nachtrag.py`): Eine Verdachts-Order ohne Flex-Treffer gilt als verfallen, wenn der Flex-Bericht ihren
  Handelstag abdeckt (`fromDate` ≤ Handelstag ≤ `toDate`) **und** die belegten Ausführungen die Abweichung des Titels genau
  erklären. Die belegte Order wird gebucht; Ereignis „verfallen“ mit Verweis auf Befund 17. Sonst Stopp wie bisher.

## Wächter gegen ein verschobenes Universum (Jakob 17.11.2026)

- **Anlass:** `daten/universum/kursstatus.csv` hängt an der Zeilennummer des Universums. Der Wikipedia-Abruf der Probe am
  16.11.2026 um 22:18 brachte eine Zeile mehr (896 → 897): DAY steht neu alphabetisch an Stelle 120, ab dort rücken alle
  Zeilen um eins. 653 von 813 Zuordnungen zeigten danach auf ein anderes Symbol (648 verschoben, 5 inhaltlich geändert).
  *Korrektur 18.11.2026: Hier stand „89 Zeilen mehr (fast alle vor 2012 beendet)“; das war falsch (Prüfbericht, Befund 19).* Der echte Lauf um 22:39 lief schon damit; der Vorschlag P (fundamental_b) war nachweislich nicht
  betroffen (gleiche Zeile 893, Kurs 103,68 USD = Yahoo-Schluss von P).
- **Sperre:** `pruefe_zuordnung` (in `lade_firmendaten` und vor dem Kursabruf der Fundamental-Bewertung) verlangt je
  genutzter Zeile denselben Ticker wie in `kursstatus.csv`, sonst `UniversumVerschoben`. Im Tageslauf setzen dann nur die
  Fundamental-Bücher aus (Sofortmeldung, Ereignis `fundamental_gesperrt`, Buchwert trotzdem gespeichert); alle anderen
  Bücher laufen normal. Backtest- und c3-Werkzeuge brechen laut ab.
- **Stand 18.11.2026:** Backtest und c3 nutzen einen eingefrorenen Wikipedia-Stand (Schritt 1,
  `docs/berichte/2026-11-18_universum_eingefroren.md`). `kursstatus.csv` wird in Betrieb und Backtest über den
  Schlüssel (Ticker, von, bis) zugeordnet (Schritt 2, `daten/kursstatus.py`). Am Betriebsstand finden 5 Statuszeilen
  ihre Mitgliedschaft nicht mehr (XEC, IR, CDAY, DAY, KVUE), daher bleibt die Sperre der Fundamental-Bücher.
- **Schritt 3 (18.11.2026, `betrieb/universum_betrieb.py`):** Der Betrieb hat einen eigenen Wikipedia-Cache, ein
  eigenes Universum und einen eigenen Kursstatus in `daten/betrieb/cache/universum/`. Beim ersten Zugriff werden die
  Seiten einmalig aus `daten/cache/universum` übernommen (Zeitstempel bleiben, Marke `UEBERNAHME.json`).
  - Kursstatus: Statuszeilen aus `kursstatus.csv` werden über den Schlüssel zugeordnet, sonst über Ticker und CIK mit
    überlappendem Zeitraum (genau ein Treffer, sonst laut; Jakob 18.11.2026). Heute betrifft das KVUE, IR, DAY und XEC
    (eine Protokollzeile).
  - Neue Mitglieder (heute OKTA) werden wie in `tools/kurse_universum.py` geprüft, einschließlich Namensabgleich
    (`daten.kursquellen.pruefe_mitgliedschaft`), und in `kursstatus_neu.csv` festgehalten. Ohne gültige Reihe bleiben
    sie außen vor (Meldung und Sofortmeldung).
  - Betriebskorrektur (`betrieb_korrekturen` in `config/universum_korrekturen.yaml`): CDAY endet am 01.02.2024.
    Greift sie nicht mehr, gibt es eine Sofortmeldung statt eines Fehlers.
  - Wächter: Eine CIK, die am Stichtag mehrfach Mitglied ist, führt zu `UniversumVerschoben` (Fundamental-Bücher setzen
    aus). Ausgenommen sind bekannte Aktiengattungen aus dem eingefrorenen Stand (GOOG/GOOGL, FOX/FOXA, NWSA/NWS). Ein
    heutiges Mitglied ohne gültige Kursreihe führt zu einer Meldung.
  - `lade_firmendaten` liest Kurse über `kurscache()`. Bis 18.11.2026 las die Fundamental-Bewertung des Betriebs hier
    still `daten/cache/kurse`, das der Betrieb seit Befund 5 nicht mehr aktualisiert. Das hat sich nicht ausgewirkt,
    weil die Sperre seit demselben Tag galt.
  - `tools/kontrakte_pruefen.py` nutzt den Betriebsstand.
  - Probe im Ersatzbereich (Scratchpad, 18.11.2026): 503 heutige Mitglieder, `bewertung_am(17.11.2026)` mit 397 Firmen,
    OKTA enthalten, KVUE und CDAY nicht, keine Sperre.
- **Schritt 4 (Befund 20, 18.11.2026, `daten/schicht.py`):** Eine Probe (`--probe`, `--kopie`, Probefenster) verändert
  keine Betriebs- oder Entwicklungsdaten mehr.
  - Der ganze Probe-Prozess läuft in einer Schicht unter `daten/betrieb/probe/cache/`. Gelesen wird zuerst dort, dann
    das Original; geschrieben wird nur dort. Zu Beginn jeder Probe wird die Schicht geleert.
  - Erfasst sind alle Cache-Stellen: Parquet (Kurse, Universum, SIC, SEC-Tabellen, Makro), SEC-JSON und
    Einreichungsköpfe, Tiingo (Kurse, Metadaten, Stundenzähler, Liste), Wikipedia, SEC-Namen, Yahoo-Namen, die
    Übernahmen des Betriebs und `kursstatus_neu.csv`. Journale, Berichte und `betriebsfreigaben.log` der Probe
    bleiben wie bisher in ihren Probe-Pfaden.
  - Grenze: Tiingo-Abfragen einer Probe zählen nur im Stundenzähler der Schicht. Der echte Lauf sieht sie nicht,
    das Limit gilt aber je API-Schlüssel.
  - Nachweis: Test byteweise über jede Schreibstelle (`tests/daten/test_schicht.py`). Gegenprobe am 18.11.2026 an
    echten Daten: Universum des Betriebs und `bewertung_am` mit Kursabruf in der Schicht; 0 von 16.834 Dateien in
    `daten/cache` und `daten/betrieb/cache` geändert, 477 Dateien in der Schicht.

## Zeitmessung im Tageslauf (Jakob 17.11.2026, nur Anzeige)

- Am Ende jedes Tageslaufs steht im Protokoll „Dauer je Abschnitt: …; gesamt … s“ (Vorbereitung, Gateway und Abgleich,
  Realbuch, Regime, Technik-Bücher, Fundamental-Bücher, S&P-500-Liste, Fundamental-Bewertung, Risk-Manager und Speichern,
  Sicherung), beim Senden „Dauer je Abschnitt (Senden): …“. Gespeichert in `Laufergebnis.dauer`; am Ablauf ändert sich
  nichts (`betrieb/zeitmessung.py`).

### Laufzeit der Fundamental-Bewertung (Plan vom 19.11.2026)

- Umgesetzt: Schritte 0–3 und 5b (a05903b, 332dfaa, 0ea8d05), jeweils mit „identisch“ im versiegelten Vergleich.
- **Schritt 4 (doppeltes Lesen der SEC-Dateien je Lauf): geparkt (Jakob 25.11.2026). Grund: Der Lauf passt bequem
  ins Fenster.** Messung im Abendlauf am 24.11.2026 am Netzteil: gesamt 275 s und 291 s, davon Fundamental-Bewertung
  239 s und 223 s. Wieder aufnehmen nur, wenn die Laufzeit das Freigabefenster spürbar verkürzt.

## SEC-Aktualisierung im Betrieb (Festlegung Schritt 0, Jakob 23.11.2026)

Festgelegt vor dem Code. Schwellen und Abnahmekriterien werden nach einem Lauf nicht geändert; eine Verfehlung bleibt
im Bericht stehen, die Ursache wird gesucht und mit Jakob besprochen.

### Anlass

- Die Fundamental-Bewertung des Betriebs liest SEC-Daten nur aus dem Standard-Cache und lädt nie nach:
  `sec_erstmeldungen` über `standard_cache()` (`engines/fundamental/aktuell.py`), dazu `lade_firmendaten`,
  `lade_aktienfakten` und `lade_sic_historien`. Alle 806 companyfacts stammen vom 02.11.2026. Firmen mit zu altem
  Abschluss fallen über `veraltet` still heraus.
- Ohne Aktualisierung fehlen der Bewertung zum Quartalswechsel am 04.01.2027 alle Einreichungen ab dem 02.11.2026.
- **Befund beim Lesen (23.11.2026):** Betrieb und Probe haben in den Entwicklungs-Cache geschrieben. Geprüft und
  festgehalten im Abschnitt „Datenstand des Entwicklungs-Caches“ unten. Schritt 1 schließt diesen Weg; nichts wird
  zurückgedreht (Jakob 23.11.2026).

### Regeln

- **Eigener SEC-Cache des Betriebs.** Er liegt unter `daten/betrieb/cache/` und hat dieselben Bereiche wie der
  Entwicklungs-Cache:
  - `sec/companyfacts`, `sec/submissions`, `sec/koepfe`,
  - `sec_erstmeldungen`, `sec_aktienfakten`, `sec_aktienfakten_quartale`,
  - `universum/sic_historie`.
- **Lesen und schreiben:** Im Betriebsmodus lesen und schreiben alle SEC-Wege nur dort, auch `SecClient`, die
  abgeleiteten Tabellen und die SIC-Historie. Außerhalb des Betriebsmodus ändert sich nichts. `betriebspfad` sperrt den
  Bereich für Backtest- und Auswertungswerkzeuge (Tresor-Trennung).
- **Einmalige Übernahme** wie beim Kurs-Cache (Befund 5):
  - Beim ersten Zugriff im Betriebsmodus werden alle Dateien der genannten Bereiche byteweise kopiert, ohne Downloads.
  - Die Marke `UEBERNAHME.json` hält Zeitpunkt, Quelle und Dateizahl je Bereich fest. Danach wird nie wieder kopiert.
  - Bricht die Übernahme ab, wiederholt der nächste Lauf sie vollständig.
- **Der Tageslauf lädt keine SEC-Daten.** Er liest nur den Betriebs-Cache und `STAND.json`. Ausnahme: Neue Mitglieder
  des Betriebsuniversums werden geprüft wie bisher (`betrieb/universum_betrieb.py`), ab jetzt mit dem Betriebs-Cache.
- **Aktualisierung nur über das Werkzeug `tools/sec_aktualisieren.py`**, getrennt vom Abendlauf:
  - **CIKs:** heutige Mitglieder des Betriebsuniversums plus Vorgänger-CIKs, etwa 550.
  - **Je CIK:** companyfacts neu laden (erzwungen, unabhängig vom Alter). Danach `sec_erstmeldungen`,
    `sec_aktienfakten` und `sec_aktienfakten_quartale` neu bauen.
  - **SIC-Historie wird mit aktualisiert:** Je CIK werden die submissions geladen. Für jedes neue 10-K, dessen Kopf
    noch nicht im Cache liegt, kommt der Einreichungskopf dazu; die SIC-Historie wird ergänzt.
  - **Drosselung nach SEC-Regeln:**
    - höchstens 8 Anfragen je Sekunde über die vorhandene `Drossel` (`config/fundamental.yaml`, SEC-Grenze 10/s),
    - User-Agent aus `SEC_USER_AGENT` in `.env`, gzip,
    - bei 429/503 Wiederholung mit Pause (`mit_wiederholung`),
    - bei 403 lauter Abbruch ohne weitere Anfragen.
  - **Prüfregel vor der Übernahme je CIK:**
    - Alle bisherigen Erstmeldungen bleiben unverändert (taxonomie, konzept, einheit, start, ende, wert, filed, accn,
      form); neu hinzukommen dürfen nur Zeilen.
    - Für die SIC-Historie gilt dasselbe: bestehende Einträge bleiben, neue werden nur angehängt.
    - Ist die Regel verletzt, behält diese CIK ihren alten Stand vollständig, und es gibt eine Meldung im Protokoll des
      Werkzeugs und als Sofortmeldung. Spätere Korrekturen der SEC ersetzen so nie einen zuerst gemeldeten Wert.
    - **Grenze für neue Zeilen:** Neue Zeilen brauchen `filed` am oder nach dem Abrufdatum des bisherigen Stands der
      CIK minus 3 Tage. Für den Stand vom 02.11.2026 ist das der 30.10.2026. CIKs ohne bisherigen Stand haben keine
      Grenze.
    - **Nachtrag 23.11.2026 (Jakob): nachgelieferte Einreichungen.**
      - **Grund:** Im ersten Probelauf fehlte bei 6 Firmen im Stand vom 02.11.2026 das ganze 10-Q von Ende Juli 2026
        (siehe „Stand Schritt 2“ und „Datenstand des Entwicklungs-Caches“). Nach der bisherigen Regel hätten diese
        Firmen nie wieder neue Daten übernommen.
      - **Regel:** Neue Zeilen mit `filed` vor der Grenze sind erlaubt, wenn beides gilt:
        - (a) Ihre Einreichungsnummer (accn) kommt im bisherigen Stand der CIK nirgends vor, in keinem Fakt.
        - (b) Dieselbe Einreichungsnummer steht in den submissions der SEC für diese CIK mit demselben Datum
          (`filingDate` = `filed`).
      - **Meldung:** Solche Zeilen sind ein Hinweis, keine Verletzung. Der Hinweis nennt je Einreichung Firma,
        Einreichungsnummer, Formular und `filed`; er steht in `STAND.json` (`hinweise`) und im Protokoll des Werkzeugs.
      - **Unverändert gilt:** Geänderte oder entfernte bisherige Erstmeldungen bleiben eine Verletzung, ebenso jede
        Zeile vor der Grenze, die (a) oder (b) nicht erfüllt. Die SIC-Historie bleibt bei der alten Regel (nur
        anhängen), auch für Google Inc.
      - Festgehalten vor der Umsetzung im Code.
    - **Quittierte Verletzungen (Jakob 24.11.2026):** `config/betrieb.yaml` `sec_quittiert` führt bekannte
      Verletzungen je CIK mit genau dem alten und dem neuen Wert, Datum und Grund. Trifft eine Verletzung einen Eintrag
      exakt (nur die SIC-Historie verletzt, Fakten übernommen, bisheriger und abgerufener Wert gleich), steht sie nur im
      Protokoll (`QUITTIERT:`) und in `STAND.json` (`quittiert`); es gibt kein Telegram. Jede andere oder abweichende
      Verletzung geht wie bisher per Telegram hinaus. Der alte Stand bleibt in beiden Fällen.
      - Erster Eintrag: Google Inc. (1288776), SIC-Historie 11.02.2016: 7370 → 12.02.2010: 7370, quittiert am
        24.11.2026, Grund „Startdatum verschoben, Code unverändert, Jakob 23.11.“.
    - **Meldetexte:** Datumswerte stehen als TT.MM.JJJJ (24.11.2026), nicht als `Timestamp(...)`.
  - **Übernahme in den Betriebsstand:** jede Datei atomar. Am Ende schreibt das Werkzeug `STAND.json`:
    - Zeitpunkt des Laufs und `erfolgreich` (ja/nein),
    - je CIK Stand „übernommen“, „alter Stand“ (Prüfregel verletzt) oder „Fehler“, mit Abrufzeit und Text,
    - `letzter_erfolg`: Zeitpunkt des letzten erfolgreichen Laufs. Nur ein erfolgreicher Lauf setzt ihn neu; sonst
      wird er unverändert übernommen.
  - **Schutz:**
    - Es nimmt die Laufsperre (`betrieb/sperre.py`), läuft also nie neben einem Tageslauf.
    - Es gilt die `Fehlerschwelle` wie in `tools/sec_fakten_universum.py`. Bei Überschreitung wird `STAND.json`
      trotzdem geschrieben, mit `erfolgreich: false` und unverändertem `letzter_erfolg` (Jakob 23.11.2026). Bereits
      geprüfte CIKs bleiben übernommen.
  - **`--probe`:** läuft vollständig in der Probe-Schicht (`daten/schicht.py`), die zu Beginn geleert wird.
    Betriebs- und Entwicklungsdaten bleiben byteweise unverändert.
- **Zeitplan:**
  - Windows-Aufgabenplanung, Samstag 10:00, verpasste Ausführung nachholen, auch im Akkubetrieb.
  - Eigener Healthchecks-Check mit `HEALTHCHECKS_SEC_PING_URL` in `.env`: Erfolg pingt die URL, ein Fehlschlag
    (Abbruch, Fehlerschwelle, 403) pingt `…/fail`.
  - Erster echter Lauf am Samstag, 05.12.2026. Der Lauf am Samstag, 02.01.2027 liefert den Stand für den
    Quartalswechsel am 04.01.2027.
- **Meldungen im Tageslauf (nur Meldung, nie Stopp):**
  - Das Protokoll nennt immer „SEC-Stand vom …“ (`letzter_erfolg` aus `STAND.json`) und, wenn der letzte Lauf nicht
    erfolgreich war, auch diesen Lauf mit der Zahl der Fehler.
  - Liegt `letzter_erfolg` mehr als **9 Tage** zurück, gibt es eine Sofortmeldung. Dasselbe gilt, wenn
    `STAND.json` fehlt oder unlesbar ist; die Bewertung läuft dann mit dem vorhandenen Betriebs-Cache weiter.
  - **Liste je Firma**, wenn die neueste Erstmeldung (`filed`) mehr als **120 Tage** vor dem Bewertungstag liegt:
    Symbol und Alter in Tagen. Als Meldung zählen nur 10-K, 10-Q, 10-KT und deren Berichtigungen (Korrektur Jakob
    01.12.2026): Prospekte und Registrierungen (424B2, S-3, S-8 …) tragen in den companyfacts nur Gebührenangaben und
    hatten fehlende 10-Qs verdeckt (Diagnose `docs/berichte/2026-12-01_sec_luecke_kandidaten_diagnose.md`).
  - **Immer:** die Zahl der Firmen, die wegen `veraltet` aus der Bewertung fallen (bisher still).

### Entwicklungs-Cache: Aktualisierung nur ausdrücklich (Zusage, Jakob 23.11.2026)

- Der `SecClient` lädt außerhalb des Betriebs nicht mehr von selbst neu; bisher geschah das nach 7 Tagen
  (`cache_max_alter_tage`). Was im Cache liegt, gilt.
- Nachgeladen wird nur, was fehlt, oder auf ausdrücklichen Schalter bzw. mit einem eigenen Werkzeug. Jede solche
  Aktualisierung wird mit Datum und Anlass dokumentiert.
- **Zusage:** Vor jedem Backtest-Neulauf wird festgehalten, ob der Entwicklungs-Cache seit dem letzten Lauf
  aktualisiert wurde und mit welchem Stand der Lauf rechnet. Eine Aktualisierung zwischen zwei Läufen, die verglichen
  werden, braucht Jakobs Zustimmung.
- Umsetzung in Schritt 1, zusammen mit dem eigenen Cache des Betriebs.

### Datenstand des Entwicklungs-Caches (geprüft 23.11.2026)

**Zusage:** Der Entwicklungs-Cache wurde seit dem 16./19.11.2026 vom Betrieb verändert, schon ab dem 09.11.2026 durch
einen Lauf außerhalb der Entwicklung. Verändert wurden die submissions von 3 CIKs, zwei Einreichungsköpfe und der
Eintrag für OKTA in der SIC-Historie; companyfacts und Erstmeldungen sind unverändert. **Auswirkung auf Backtests:
keine.** Keine der betroffenen CIKs hat vor 2025 eine SIC-Zeile, die ein Backtest liest; die SIC-Zeilen aller
Mitglieder des eingefrorenen Universums stammen aus den Köpfen vom 02.11.2026. Der Stand wird nicht zurückgedreht.

Prüfung an den Dateien, ohne Netz (Zuordnung über den eingefrorenen Stand `lade_universum()` und den Betriebsstand):

- **`sic_historie.parquet`** (zuletzt geschrieben 19.11.2026, 22:37, Tageslauf)
  - Meta 807 CIKs, 860 Zeilen mit 804 CIKs. Die 3 übrigen CIKs haben eine leere Historie, also keine Zeile.
  - Drei CIKs mit Zeilen gehören nicht zum eingefrorenen Universum, auch nicht als Vorgänger:
    - **1660134 Okta** (SIC 7372 ab 12.03.2018). Im eingefrorenen Universum nie Mitglied, also auch nicht vor 2025;
      im Betriebsuniversum Mitglied ab 30.10.2026. Beide Köpfe (0001660134-18-000007, 0001660134-26-000020) wurden am
      09.11.2026 um 09:43 geladen, vor Befund 20, während der Betriebsarbeit an 04f2ac4/915f827. Welcher Lauf das
      war, lässt sich nicht mehr feststellen.
    - **75488 Pacific Gas & Electric** und **1069996 FedNat**. In keinem der beiden Universen, Köpfe vom 02.11.2026,
      also Altbestand aus dem ersten Aufbau und nicht vom Betrieb.
  - Warum die Datei bei jedem Lauf neu geschrieben wird: `lade_sic_historien` merkt sich nur CIKs mit Zeilen. CIKs ohne
    10-K gelten deshalb bei jedem Aufruf als neu, werden erneut abgefragt (submissions) und lösen das Schreiben aus. Das
    gilt im Betrieb wie im Backtest. Der Zeitstempel vom 19.11. sagt deshalb nichts über eine inhaltliche Änderung.
  - Inhaltlich ändern kann sich eine Zeile nur über einen neu geladenen Kopf. Außer den beiden OKTA-Köpfen sind alle
    1.814 Köpfe vom 02.11.2026. Die Zeilen aller anderen CIKs entsprechen deshalb dem Stand vom 02.11.2026. Eine
    ältere Kopie der Datei gibt es nicht; alle fünf Kopien unter `daten/` sind gleich (SHA a08f62b3…).
- **submissions vom 16.11.2026, 22:22** (Probe vor Befund 20, dort als „drei SEC-Einreichungen“ gezählt):
  - **2089271 Honeywell Aerospace (HONA):** im eingefrorenen Universum ab 29.06.2026, ohne 10-K.
  - **2115436 ExxonMobil (XOM, neue CIK):** im eingefrorenen Universum durchgehend, mit Vorgänger 34088, ohne 10-K.
  - **2128626 Vylor (VYLR):** im eingefrorenen Universum ab 01.10.2026, ohne 10-K.
  - Die SIC-Historie aller drei ist leer, vorher wie nachher, weil es kein 10-K gibt. XOM bekommt seine SIC über die
    Vorgänger-CIK 34088 (2911 ab 26.02.2010, Kopf vom 02.11.2026), unverändert. HONA und VYLR sind erst ab 2026
    Mitglied und liegen außerhalb jedes Backtests.
- **Übrige submissions:** 2.027 Dateien vom 17.11.2026 um 10 Uhr (Werkzeuge zu Befund 19 in der Entwicklung, Nachladen
  nach 7 Tagen) sowie einzelne vom 13., 15. und 16.11. (Entwicklung). submissions gehen nur über die 10-K-Liste in die
  SIC-Historie ein, und die bleibt für bekannte CIKs unverändert (siehe oben).

#### Fehlende Einreichungen in den companyfacts (geprüft 23.11.2026, nur gelesen)

**Zusage:** Die companyfacts im Entwicklungs-Cache wurden laut Inhalt (`abgerufen_um`) am 02.11.2026 abgerufen,
16 davon am 01.11.2026 ab 23:26 UTC; keine ist älter. Dass einzelnen Firmen Einreichungen fehlen, liegt an der
SEC-API zum Zeitpunkt des Abrufs bzw. an gemeinsamen Einreichungen mehrerer Gesellschaften, nicht an einem alten
Cache-Stand.

**Fundamental-Bücher:** Für die 6 Firmen mit nachgelieferter Einreichung (unten, Gruppe A1) hat die
Fundamental-Bewertung im Betrieb bis zum ersten SEC-Lauf mit dem Stand vor Juli 2026 gerechnet (letzte Meldung
April/Mai 2026). Für die Firmen der Gruppe A2 gilt das auch nach dem SEC-Lauf, solange die SEC die Einreichungen nicht
in den companyfacts führt.

**Auswirkung auf Backtests:** Keine neue. Die Lücken bis 2024 (Gruppe B) sind Teil der Datenbasis, auf der alle Läufe
gerechnet wurden. Sie werden hier nur festgehalten; nichts wird nachgeladen oder korrigiert.

**Prüfung:**
- Abgeglichen wurde jede der 806 CIKs im Entwicklungs-Cache: alle Einreichungen der Formulare 10-K, 10-Q, 10-K/A,
  10-Q/A, 10-KT, 20-F und 40-F mit XBRL laut submissions (Liste „recent“) und `filingDate` von 2012 bis vor dem Abruf,
  deren Einreichungsnummer in keinem Fakt der companyfacts vorkommt.
- **Ergebnis:** 468 Einreichungen in 62 CIKs.
- **A: nach dem neuesten `filed` im Stand** (Stand am Ende unvollständig): 221 Einreichungen in 35 CIKs.
  - **A1, nachgeliefert (6 Firmen):** Abbott, Humana, UDR, Johnson Controls, Visa und Verisk, je das 10-Q vom
    28./29.07.2026. Im Abruf vom 23.11.2026 (Probe) ist es enthalten.
  - **A2, auch am 23.11.2026 nicht in den companyfacts (19 CIKs, Probe):** vor allem Versorger und REITs, die gemeinsam
    mit Tochtergesellschaften einreichen: DTE, Southern, Sempra, Consolidated Edison, PPL, NextEra, PG&E Corp,
    CenterPoint, AEP, FirstEnergy, Alliant, Dominion, Exelon, Regency, Essex, Kimco, Mid-America, Federal Realty und
    Exxon Mobil (alte CIK 34088). Ihnen fehlen 10-Qs aus Juli bzw. Oktober 2026. Das ist ein offener Befund für die
    Bewertung im Betrieb: Er zeigt sich ab Schritt 3 in der Liste „neueste Meldung > 120 Tage“; eine Abhilfe (andere
    Quelle oder Regel) ist nicht Teil dieses Plans.
  - **Übrige A (10 CIKs):** im Probelauf nicht enthalten, weil sie heute keine Mitglieder des Betriebsuniversums
    oder Vorgänger sind. Das sind Gesellschaften, die nach Fusion oder Umbau nur noch als Mitanmelder einreichen
    (Noble Finance, EIDP, Progress Energy, Xerox Corp, Pepco Holdings, Google Inc. mit dem 10-K vom 11.02.2016) und
    einzelne 2026-Fälle (Qorvo, SL Green, American Airlines, Dow Chemical).
- **B: Lücken mittendrin** (der Stand enthält spätere Einreichungen): 247 Einreichungen in 30 CIKs.
  - Überwiegend Mitanmelder: PG&E Co, Apartment Income REIT L.P., Southern Co Gas, Dow Chemical, L3, Noble Finance.
  - **Einzelfälle bis 2024:** CRH (20-F vom 16.03.2016), AMG (10-K/A vom 30.03.2016), Total System Services (10-K/A
    vom 13.04.2016), Expedia (10-Q/A vom 04.06.2020) und Range Resources (10-Q vom 26.04.2021). Berichtigungen
    berühren die Erstmeldungen nicht; bei Range Resources fehlt ein Quartal.
  - Dazu 23 Einreichungen in 19 CIKs aus 2025/2026, nicht einzeln untersucht.

### Abnahme A (Schritt 1, vor dem Merge, ohne Download)

- **A1 Übernahme:** Dateizahl je Bereich und SHA-256 jeder übernommenen Datei sind gleich der Quelle.
- **A2 Bewertung:** `tools/bewertung_vergleich.py` meldet versiegelt „identisch“ gegen die Referenz vom 18.11.2026
  (Git 6e4ff8a, eingefrorene Eingaben).
  - Das Werkzeug bildet dafür die neuen Pfade (`betrieb/cache/<Bereich>`) auf die eingefrorenen Dateien
    (`cache/<Bereich>`) ab, nur für die SEC-Bereiche und mit SHA-Prüfung.
  - Diese Erweiterung bekommt einen eigenen Test. Die Referenz wird nicht ersetzt.
- **A3 Trennung:** Test byteweise, dass Betriebs- und Probewege den Entwicklungs-Cache nicht verändern. Gegenprobe
  an echten Daten mit einer Probe: 0 Dateien außerhalb der Schicht geändert.
- **A4 Entwicklung:** Test, dass `SecClient` außerhalb des Betriebs ohne Schalter nicht nachlädt, auch wenn der Cache
  älter als 7 Tage ist.
- **A5:** volle Testsuite grün, einschließlich `tests/musterloesungen/test_uebungen.py`.

### Stand Schritt 1 (23.11.2026, Branch `sec-betriebscache`)

- `betrieb/seccache.py`: Übernahme und Wege. `daten/sec.py`: `sec_rohwurzel()` und `sec_cache()`, die im
  Betriebsmodus auf den Betriebs-Cache zeigen. Umgestellt sind `SecClient`, `lade_erstmeldungen`,
  `lade_aktienfakten`, `lade_sic_historien`, `lade_firmendaten` (nur Erstmeldungen) und `bewertung_am`.
  `tools/tageslauf.py` schreibt die Protokollzeile zur Übernahme.
- **Zusätzlich übernommen:** `sec/suche` und `sec/company_tickers.json.gz`. Beide liest der `SecClient` ebenfalls aus
  seiner Wurzel; ohne Übernahme würde der Betrieb sie neu abfragen. `sec/volltext_*` (8-K-Texte der
  Entwicklungswerkzeuge) wird nicht übernommen.
- `SecClient` ohne `max_alter` lädt nie von selbst nach. `cache_max_alter_tage` in `config/fundamental.yaml` ist nur
  noch ein Richtwert für ausdrückliches Nachladen.
- **Abnahme A** (23.11.2026):
  - **A1:** 6.907 Dateien übernommen (in der Probe-Schicht), 0 Abweichungen bei SHA-256.
  - **A2:** versiegelt „identisch“ (397 Firmen, 3.376 SEC-Dateien abgebildet). Gegenprobe mit gelöschten Dateien am
    alten Ort: ebenfalls identisch, also liest die Bewertung nur noch den Betriebspfad.
  - **A3:** Bewertung am 18.11.2026 in der Probe: 0 von 16.841 Dateien in `daten/cache` und `daten/betrieb/cache`
    geändert. Tests byteweise in `tests/betrieb/test_seccache.py`.
  - **A4:** Test, dass der `SecClient` auch nach 30 Tagen ohne ausdrückliches `max_alter` nicht nachlädt.
  - **A5:** volle Suite (siehe Commit).
- Die echte Übernahme nach `daten/betrieb/cache` geschieht beim ersten Betriebslauf nach dem Merge, ohne Downloads,
  mit Protokollzeile.

### Stand Schritt 2 (23.11.2026, Branch `sec-betriebscache`)

- `betrieb/secaktualisierung.py` (Prüfregel, Lauf, `STAND.json`) und `tools/sec_aktualisieren.py` (`--probe`,
  Laufsperre, eine gemeinsame Drossel von 8/s für alle Abrufe, Messung).
- In `daten/sec.py`: `SecGesperrt` für HTTP 403 (auch beim Einreichungskopf kein Ausweichen auf den zweiten Weg) sowie
  `companyfacts_holen` und `companyfacts_speichern` (erst prüfen, dann speichern).
- **Grenze für neue Zeilen:** Abrufdatum des bisherigen Stands der CIK minus 3 Tage. Für den Stand vom 02.11.2026 ist
  das der 30.10.2026. CIKs ohne bisherigen Stand haben keine Grenze.
- **`STAND.json` je CIK:** `stand` ist der Gesamtstand; `fakten` und `sic` nennen den Teil, der den alten Stand behält.
- **Erster Probelauf am 23.11.2026** (nur Schicht, echte SEC-Abrufe):
  - 515 CIKs, davon 508 übernommen, 7 mit altem Stand, 0 Fehler.
  - 50.820 neue Erstmeldungen in 233 CIKs, neueste `filed` 23.11.2026.
  - 1.054 Anfragen (515 companyfacts, 517 submissions, 22 Köpfe), alle mit Status 200, höchste Rate 5/s.
  - Datenmenge: 1,18 GB übertragen, 2,06 GB entpackt.
  - Dauer: 683 s Abruf, 12,5 s Übernahme vorher.
  - **6 CIKs haben die Prüfregel „filed vor der Grenze“ verletzt:** Abbott (1800), Humana (49071), UDR (74208),
    Johnson Controls (833444), Visa (1403161) und Verisk (1442145). Ihnen fehlte im Abruf vom 02.11.2026 jeweils das
    **ganze** 10-Q von Ende Juli 2026 (Einreichung vom 28./29.07.; keine einzige accn ab Juli im alten Stand). Die
    SEC-API war für sie am 02.11. unvollständig. Bisherige Erstmeldungen sind nicht geändert.
  - **Google Inc. (1288776):** Die SIC-Historie beginnt neu am 12.02.2010 statt am 11.02.2016, der Code ist gleich
    (7370). Die SIC bleibt auf dem alten Stand, die Fakten (0 neue) wurden übernommen.
  - **Offene Entscheidung (Jakob):** Bleibt die Regel so, übernehmen diese 6 CIKs nie wieder neue Daten, denn die
    Juli-Zeilen bleiben bei jedem Lauf „zu alt“. Es kommt jede Woche dieselbe Meldung. *Entschieden am 23.11.2026:
    Nachtrag zur Prüfregel (nachgelieferte Einreichungen), siehe oben.*
- **Zweiter Probelauf am 23.11.2026** (mit dem Nachtrag, nur Schicht):
  - 515 CIKs: Gesamtstand 514 übernommen, 1 alter Stand, 0 Fehler. Die Fakten wurden bei allen 515 übernommen; die
    SIC-Historie bei 514.
  - Der alte Stand betrifft nur die SIC-Historie von Google Inc. (1288776), wie festgelegt.
  - **6 Hinweise auf nachgelieferte Einreichungen**, jeweils mit Einreichungsnummer, Formular und `filed`, die in den
    submissions mit demselben Datum stehen:
    - Abbott: 0001628280-26-050134, 10-Q, 28.07., 164 Erstmeldungen
    - Humana: 0000049071-26-000050, 10-Q, 29.07., 219 Erstmeldungen
    - UDR: 0000074208-26-000073, 10-Q, 28.07., 220 Erstmeldungen
    - Johnson Controls: 0000833444-26-000087, 10-Q, 29.07., 228 Erstmeldungen
    - Visa: 0001403161-26-000104, 10-Q, 29.07., 170 Erstmeldungen
    - Verisk: 0001437749-26-024749, 10-Q, 29.07., 249 Erstmeldungen
  - 50.820 neue Erstmeldungen in 233 CIKs. Neueste `filed` liegt bei 232 CIKs im November 2026; bei Okta (neues
    Mitglied ohne bisherigen Stand, also ohne Grenze) im August 2026.
  - 1.054 Anfragen, alle mit Status 200, höchste Rate 5/s. 716 s Abruf, 16 s Übernahme vorher.
  - Datenmenge: 2,06 GB entpackt. Die übertragene Menge schwankt zwischen den Läufen (1,18 GB bzw. 0,85 GB), weil
    `Content-Length` nicht bei jeder Antwort mitkommt; sie ist nur ein Richtwert.

### Stand Schritt 3 (24.11.2026): Meldungen im Tageslauf

- `betrieb/secmeldungen.py`; Schwellen und die Gruppe „bekannt“ in `config/betrieb.yaml` (`sec_meldungen`).
- **SEC-Stand:** Gleich zu Beginn jedes Tageslaufs (auch wenn er später stoppt) steht eine Zeile „SEC-Stand vom …“
  bzw. „SEC-Stand unbekannt“ im Protokoll, bei nicht erfolgreichem letzten Lauf mit der Zahl der Fehler.
  Sofortmeldung: `letzter_erfolg` mehr als 9 Tage alt, kein erfolgreicher Lauf, `STAND.json` fehlt oder ist unlesbar.
- **Je Firma** (nur an Tagen mit Fundamental-Bewertung, Alter = Bewertungstag − neueste `filed`): Liste „älter als
  120 Tage“ und getrennt die Gruppe **„bekannt“**. Sie umfasst die 19 CIKs aus Befund A2 (Jakob 24.11.2026): DTE,
  Southern, Sempra, Consolidated Edison, PPL, NextEra, PG&E Corp, CenterPoint, AEP, FirstEnergy, Alliant, Dominion,
  Exelon, Regency, Essex, Kimco, Mid-America, Federal Realty, Exxon Mobil (alte CIK 34088). Eine Firma gehört zur Gruppe,
  wenn eine ihrer CIKs dabei ist. Die REITs darunter sind Finanzwerte und erscheinen nicht, weil sie nicht bewertet werden.
- **Immer bei einer Bewertung:** Zahl (und Symbole) der Firmen, die wegen `veraltet` herausfallen.
- **Telegram nur bei Sofortmeldung** (Jakob 24.11.2026); alle übrigen Zeilen stehen nur im Protokoll.
- **Probe an echten Daten** (24.11.2026, Probe-Schicht, Betriebs-Cache aus der Übernahme, Stand 02.11.2026, Bewertungstag
  23.11.2026, ohne Kursabruf): 397 Firmen bewertet.
  - Älter als 120 Tage: 8 Firmen (OKTA ohne Meldung, ABT, V, VRSK 208 Tage, JCI 201 Tage, DHI 123, CHTR 122, TEL 122).
  - Gruppe „bekannt“: 12 Firmen (LNT, EXC, ED, PPL, FE, SRE, SO, D, DTE, AEP, NEE, PCG; 123 bis 206 Tage).
  - Veraltet: 3 (FERG, OKTA, SKYD).
  - Ohne `STAND.json` (vor dem ersten Lauf am 05.12.) gibt es die Sofortmeldung „STAND.json fehlt“.

### Stand Schritt 4 (24.11.2026): Zeitplan und Healthchecks

- **Einrichtung:** `tools/sec_aktualisierung_einrichten.ps1` einmal von Hand ausführen:
  - Windows-Aufgabe „TradingBot SEC-Aktualisierung“, ursprünglich samstags 10:00; seit 07.12.2026 täglich 10:00 und bei Anmeldung,
    jeweils `pythonw tools\sec_aktualisieren.py --protokoll --wenn-faellig` (siehe „Umstellung des Zeitplans“ unten);
  - verpasster Start wird nachgeholt (`StartWhenAvailable`), auch im Akkubetrieb, höchstens 2 Stunden;
  - der Laptop wird nicht aufgeweckt; dafür gibt es Healthchecks.
- **Protokoll:** `--protokoll` hängt die Ausgabe an `daten/betrieb/sec_aktualisierung.log` an, weil die Aufgabe ohne
  Konsolenfenster läuft.
- **Healthchecks:** eigener Check mit `HEALTHCHECKS_SEC_PING_URL` in `.env`. Nach jedem echten Lauf kommt ein Ping:
  - Erfolg: Ping;
  - Fehlschlag (`/fail`): nicht erfolgreich (Abbruch, Fehlerschwelle, HTTP 403), Laufsperre oder unerwarteter Fehler;
  - die Probe pingt nie.
- **Telegram:** Meldungen der Prüfregel wie bisher, quittierte Verletzungen nur im Protokoll.

### Umstellung des Zeitplans (Jakob 07.12.2026): täglich prüfen, nur bei Fälligkeit laufen

- **Anlass:** Der Samstagsstart am 05.12. lief nicht (Anmeldemodus „Nur interaktiv“) und wurde auch am Sonntag trotz
  laufendem Laptop nicht nachgeholt; `StartWhenAvailable` allein reichte nicht. Letzter automatischer Lauf war der
  30.11.; der Lauf am 07.12. kam von Hand (`schtasks /run`).
- **`--wenn-faellig`** (`tools/sec_aktualisieren.py`): Ist `letzter_erfolg` in `STAND.json` jünger als 6 Tage, endet das
  Werkzeug sofort mit Ausgang 0: kein Abruf, keine Laufsperre, **kein Ping an Healthchecks**, nur eine Zeile im Protokoll
  („nicht fällig: …“). Sonst läuft alles wie bisher (Protokollzeile „fällig: …“, danach Lauf und Ping).
  - Fällig ist auch: `STAND.json` fehlt oder ist unlesbar, `letzter_erfolg` fehlt, oder der Zeitpunkt liegt in der Zukunft.
  - Ein fehlgeschlagener Lauf setzt `letzter_erfolg` nicht neu. Die Aufgabe versucht es deshalb bei jedem folgenden Start
    wieder (täglich 10:00 und bei der nächsten Anmeldung), jeweils mit `/fail`-Ping, bis ein Lauf gelingt.
  - Die Probe (`--probe`) ignoriert die Option.
  - Wirkung im Rhythmus: Ein Lauf endet nach dem Start um 10:00, der nächste 10:00-Start liegt dann knapp unter 6 Tagen
    zurück und entfällt, der übernächste (7 Tage nach dem Lauf) läuft. Praktisch also wöchentlich, bei einem verpassten
    Tag spätestens am nächsten Tag oder bei der nächsten Anmeldung.
- **Einrichtung:** `tools/sec_aktualisierung_einrichten.ps1` neu ausführen (ersetzt die Aufgabe mit `-Force`):
  - Auslöser 1 täglich 10:00, Auslöser 2 bei Anmeldung des Benutzers mit 10 Minuten Verzögerung;
  - Argumente jeweils `--protokoll --wenn-faellig`;
  - unverändert: `StartWhenAvailable`, Akkubetrieb erlaubt, höchstens 2 Stunden, `pythonw`, Protokoll;
  - neu ausdrücklich `-MultipleInstances IgnoreNew`: Fällt die Anmeldung mit dem Tagesstart zusammen, startet keine
    zweite Instanz (zusätzlich schützt die Laufsperre).
- **Healthchecks (erledigt: von Jakob am 07.12.2026 auf Period 7 Tage umgestellt):** Der Check „SEC-Aktualisierung“ stand
  auf Cron `0 10 * * 6` mit Karenz 2 Tage. Das passte nicht mehr, weil der Lauf nicht mehr am Samstag liegen muss. Deshalb
  **Period 7 Tage statt Cron**. Eingestellt sind **Period 1 Woche, Karenz (Grace Time) 2 Tage** (Stand 22.12.2026, von
  Jakob bestätigt); der Vorschlag „Karenz 2 bis 3 Tage“ ist damit erledigt.
  - Healthchecks erwartet so einen Ping alle 7 Tage ab dem letzten Ping, der Wochentag driftet mit dem Laptop mit;
  - Alarm erst, wenn 7 + 2 Tage ohne Ping vergangen sind (Laptop eine Woche aus oder Aufgabe defekt);
  - bei einem Fehlschlag kommt `/fail` sofort, unabhängig von der Periode;
  - nicht fällige Starts pingen nie, sonst würde ein täglicher Ping einen ausgefallenen Wochenlauf verdecken.

### Stand Schritt 5 (24.11.2026, vorgezogen)

- Der erste echte Lauf war am 24.11.2026, auf Jakobs Entscheidung vom selben Tag vorgezogen.
- **Abnahme nach Jakobs Kriterien (a) bis (c): bestanden mit erklärter Ausnahme INTU** (gleicher `filed`, Auswahl
  nach Zeilenfolge). Bericht: `docs/berichte/2026-11-24_sec_aktualisierung_abnahme_b.md`.
- `tools/bewertung_vergleich.py --sec-betrieb`: eingefrorene Eingaben, SEC-Dateien aus dem echten Betriebs-Cache.

### Abnahme B (Schritt 5, erster echter Lauf am 05.12.2026, Bericht in `docs/berichte/`)

- **B1 Bestand:** Je CIK sind alle Erstmeldungen des Entwicklungs-Caches (Stand 02.11.2026) im Betriebs-Cache
  identisch (alle Spalten aus der Prüfregel). Kriterium: keine Abweichung. Abweichende CIKs bleiben nach der
  Prüfregel auf dem alten Stand und stehen einzeln im Bericht.
- **B2 Neue Zeilen:** Neue Erstmeldungen haben `filed` am oder nach dem 30.10.2026 (letzter Handelstag vor dem Abruf
  am 02.11.2026 und ein Tag Puffer für die Verzögerung der SEC-API). Kriterium: keine neue Zeile mit früherem `filed`.
  Jede gefundene Zeile steht einzeln im Bericht.
- **B3 Bewertung, begrenzt:** Mit dem Betriebs-Cache, SEC-Zeilen begrenzt auf `filed` ≤ 01.11.2026, liefert
  `bewertung_am(18.11.2026)` im versiegelten Vergleich „identisch“ gegen die Referenz. Dafür bekommt das Werkzeug die
  Begrenzung als Schalter, mit Test.
- **B4 Bewertung, voll:** Ohne Begrenzung weichen nur Firmen ab, die eine neue Erstmeldung mit `filed` ab dem
  02.11.2026 haben. Jede Abweichung steht mit Firma, Einreichung und geänderten Kennzahlen im Bericht.
- **B5 Trennung:** Der Entwicklungs-Cache ist vor und nach dem Lauf byteweise gleich (SHA-Liste).
- **B6 Lauf:**
  - Das Protokoll nennt Zahl der Anfragen, Dauer, gemessene höchste Rate (≤ 8/s), Fehler unter der Fehlerschwelle,
    `STAND.json` und den Erfolgs-Ping.
  - Die Probe davor (`--probe`) hat 0 Dateien außerhalb der Schicht geändert.
- **B7 Tageslauf:** Der Tageslauf nach dem 05.12.2026 zeigt den SEC-Stand, die Liste über 120 Tage und die Zahl der
  wegen `veraltet` herausfallenden Firmen.

## SEC-Lücke bei gemeinsamen Einreichungen (Befund A2; Festlegung Jakob 25.11.2026)

**Status: festgelegt, Umsetzungsplan freigegeben (Jakob 01.12.2026, Abschnitt „Umsetzungsplan“ unten), noch kein
Code.** Ziel: scharf vor den ersten 10-Ks der Versorger (ab etwa 10.02.2027); die Frist ist faktisch das
April-Rebalancing 2027 (siehe „Rückfall“). Festgelegt vor dem Code; Regeln und Abnahmekriterien werden nach einem Lauf nicht
geändert. Eine Verfehlung bleibt im Bericht stehen, die Ursache wird gesucht und mit Jakob besprochen.

### Befund (Probe 25.11.2026, nur gelesen, Abrufe in eigener Ablage außerhalb der Caches)

- **Bild:** Geprüft wurden DTE, Southern, Exelon und NextEra. Bei allen fehlen in den eigenen companyfacts genau die
  10-Qs vom Juli und Oktober 2026; das 10-K vom Februar 2026 und das 10-Q aus dem 1. Quartal sind vorhanden.
- **Ursache:** Seit Juli 2026 führt die SEC die Konzernwerte gemeinsamer Einreichungen unter der CIK eines
  Mitanmelders, nicht immer desselben:
  - DTE, 10-Q Juli: unter DTE Electric (CIK 28385);
  - Southern, 10-Q Juli: unter Southern Company Gas (CIK 1004155), dort als „The Southern Company“ benannt;
  - Southern, 10-Q Oktober: unter Mississippi Power (CIK 66904), ebenfalls als „The Southern Company“ benannt.
- **Es sind die Konzernwerte.** Beispiel DTE: Jahresüberschuss im 1. Halbjahr 2026 = 529 Mio. USD, gleich in der
  XBRL-Instanz (Kontext ohne Rechtsträger-Achse), in den Financial Statement Data Sets (FSDS) und in den companyfacts
  von DTE Electric.
- **FSDS 2026q3:** Die Einreichungen stehen dort unter der Mutter-CIK (Mitanmelder in `aciks`). Die Werte sind gleich
  der Instanz. Das Periodenende ist aufs Monatsende gerundet, Startdaten fehlen (Probe: P mit 52/53-Wochen-Jahr
  0 Treffer, Abbott 248 von 248 gleich). Die Quartalsdatei erscheint etwa eine Woche nach Quartalsende.
- **Wirkung ohne Abhilfe:** Heute gering, weil die Engine mit Geschäftsjahren rechnet und die 10-Qs vor allem über die
  Aktienzahl wirken. Landet auch das 10-K für 2026 beim Mitanmelder, wären rund 12 Versorger ab dem 31.03.2027
  (15 Monate nach Geschäftsjahresende) `veraltet` und fielen aus der Bewertung. Die REITs der Gruppe sind Finanzwerte
  und nicht im Universum.

### Entscheidung

- **Option (b):** Fehlende Einreichungen werden aus der XBRL-Instanz der Einreichung selbst ergänzt.
- **Option (a) als Gegenprobe:** Die FSDS prüfen die ergänzten Werte, sobald das jeweilige Quartal erscheint.
- Verworfen:
  - (c) hinnehmen: ab April 2027 stille Sektorverzerrung in den Schattenportfolios, Abweichung vom Backtest.
  - companyfacts der Mitanmelder nach Einreichungsnummer: Die Zuordnung springt zwischen den Töchtern, die Namen sind
    falsch, die SEC kann es jederzeit ändern. Höchstens als Diagnose.

### Regeln

- **Nur Betrieb.** Backtest, Entwicklungs-Cache und Tresorgrenze bleiben unberührt; die Lücken bis 2024 (Gruppe B)
  bleiben Teil der Datenbasis.
- **Erkennung, ohne Sonderliste:** Ergänzt wird eine Einreichung, wenn sie in den submissions der aktuellen CIK
  einer Firma des Betriebsuniversums (oder eines Vorgängers wie bisher) steht und
  - ein Formular 10-K, 10-Q, 10-K/A, 10-Q/A oder 10-KT mit XBRL ist,
  - und ihre Einreichungsnummer in keinem Fakt der eigenen companyfacts vorkommt.
  Die Gruppe „bekannt“ (`sec_meldungen.bekannt`) bleibt nur für Meldungen; sie steuert die Ergänzung nicht. Für
  Exxon gibt es keine Ausnahme: Es entscheiden die submissions der aktuellen CIK (Jakob 25.11.2026).
- **Quelle:** die Instanz (`*_htm.xml`) aus dem Archiv der Einreichung, gefunden über `index.json`. Abruf im
  Samstagslauf `tools/sec_aktualisieren.py` mit denselben Regeln (Drossel ≤ 8/s, User-Agent, Fehlerschwelle),
  Ablage im Betriebs-Cache in einem eigenen Bereich.
- **Gelesen werden:**
  - nur Fakten im Konzernkontext: ohne Dimension, Identifier = CIK der Firma, `dei:EntityCentralIndexKey` ohne Achse
    gleich dieser CIK (sonst keine Ergänzung, Meldung);
  - nur die Begriffe aus `config/fundamental.yaml` und die Aktienzahlen, die die Bewertung heute nutzt;
  - Werte wie in der Instanz, Einheiten und Perioden (Start, Ende) exakt.
- **Format und Markierung:** Die Zeilen haben das Format von `fakten_tabelle` (Taxonomie, Konzept, Einheit, Start,
  Ende, Wert, `filed`, Formular, `accn`) und die Quelle „XBRL-Instanz“. Danach gelten die Regeln wie für alle
  SEC-Zeilen: `erstmeldungen` (Erstmeldung zählt), `verfuegbar_ab` (Handelstag nach `filed`), Prüfregel der
  SEC-Aktualisierung.
- **Point-in-Time:** `filed` aus den submissions der Firma, wie bei den companyfacts.
- **Spätere Nachlieferung durch die SEC (Jakob 25.11.2026):**
  - Die Werte aus der Instanz bleiben; nichts wird überschrieben oder ersetzt.
  - Die Nachlieferung dient nur als Bestätigung: gleich → vermerken, abweichend → Meldung.
- **Gegenprobe mit FSDS:** Erscheint das Quartal, werden die ergänzten Einreichungen gegen `num.txt` geprüft
  (Mutter-CIK, ohne `segments` und `coreg`, Periodenende nach Monatsende-Rundung, Dauer über `qtrs`). Gleich →
  vermerken, abweichend → Meldung, nichts überschreiben.
- **Meldungen:** Im Protokoll der SEC-Aktualisierung steht jede ergänzte Einreichung. Im Tageslauf zeigt die Gruppe
  „bekannt“, welche Firmen ergänzt sind; Telegram nur bei Sofortmeldung wie bisher.

### Abnahme (vor dem Scharfschalten)

- **C1 Reproduktion:** Für mindestens 20 Einreichungen der betroffenen CIKs, die in den eigenen companyfacts stehen
  (zum Beispiel 10-K Februar 2026, 10-Q 1. Quartal 2026), liefert der Leser für alle genutzten Begriffe dieselben
  Werte, Einheiten, Start- und Enddaten. Kriterium: 100 %, jede Abweichung einzeln im Bericht.
- **C2 Gegenprobe FSDS:** Die ergänzten 10-Qs vom Juli 2026 stimmen mit FSDS 2026q3 überein, die vom Oktober mit
  2026q4, sobald es erscheint. Kriterium: 100 %.
- **C3 Bewertung:** Im versiegelten Vergleich sind alle Firmen ohne ergänzte Einreichung identisch. Firmen mit
  Ergänzung stehen einzeln mit Einreichung und geänderten Kennzahlen im Bericht.
- **C4 Trennung:** Entwicklungs-Cache vor und nach dem Lauf byteweise gleich (SHA-Liste); die Probe ändert 0 Dateien
  außerhalb der Schicht.
- **C5 Erkennung:** Die Liste der ergänzten Einreichungen enthält die A2-Fälle der Firmen im Universum und keine
  Einreichung, die schon in den eigenen companyfacts steht.

### Ablauf

1. Leser und Tests; Testdaten aus den Einreichungen der Probe, neu abgerufen.
2. Abnahme C1–C5 mit Bericht in `docs/berichte/`.
3. Einbau in den Samstagslauf und in die Meldungen, nach Jakobs Okay.

### Umsetzungsplan (Freigabe Jakob 01.12.2026)

Ergänzt die Regeln oben, ändert keine. Die Entscheidungen zu den offenen Annahmen A1–A10 stehen am Ende des Abschnitts.

**Datenweg**

- **Erkennung** ohne zusätzliche Abrufe: Die submissions je CIK lädt der Samstagslauf ohnehin frisch. Kandidat ist eine
  Einreichung mit Formular nach den Regeln, `isXBRL = 1`, accn in keinem Fakt der companyfacts (nach deren
  Aktualisierung im selben Lauf), `filed` ab 01.01.2025 (A1) und mindestens 3 Kalendertage vor dem Lauf (A2).
  **Präzisierung (Jakob 01.12.2026):** „eigene companyfacts“ sind die companyfacts aller CIKs der Firma, also Firma und
  Vorgänger wie in `ciks_betrieb`. Anlass: Exxon (Holding-Umstrukturierung 01.07.2026, 8-K12B); das 10-Q Q2 2026 steht
  unter der neuen CIK 2115436, die Prüfung je CIK hätte es unter 34088 als Kandidat geführt (Diagnose
  `docs/berichte/2026-12-01_sec_luecke_kandidaten_diagnose.md`). Gilt ab Schritt 3; `erkenne_kandidaten` bekommt dann
  die accn aller CIKs der Firma.
- **Abruf** je Kandidat zwei Anfragen über den bestehenden `SecClient` (gemeinsame Drossel ≤ 8/s, 429/5xx mit Pause
  wiederholt, 403 bricht den Lauf ab):
  - `https://www.sec.gov/Archives/edgar/data/<Mutter-CIK>/<accn ohne Striche>/index.json`; erwartet genau eine Datei
    `*_htm.xml`, sonst keine Ergänzung und Meldung. Plausibilität: Name passt zu `primaryDocument` der submissions.
  - Die Instanz selbst; Ablage `daten/betrieb/cache/sec/instanzen/<accn>.xml.gz` mit SHA-256. Sie ändert sich nie und
    wird nie neu geladen.
- **Zuordnung zur Mutter-CIK** (Leser `daten/xbrl_instanz.py`):
  - Einreichung als Ganzes: genau ein `dei:EntityCentralIndexKey` in einem Kontext ohne `segment` und `scenario`,
    gleich der Mutter-CIK; sonst keine Ergänzung der Einreichung, Meldung.
  - Je Fakt: Kontext ohne `segment` und `scenario` (damit ohne `LegalEntityAxis` der Mitanmelder und ohne
    Klassen-Achsen), Identifier mit Schema `http://www.sec.gov/CIK` gleich der Mutter-CIK.
  - Taxonomie über den Namensraum (`fasb.org/us-gaap/*` → `us-gaap`, `xbrl.sec.gov/dei/*` → `dei`), nicht über das
    Präfix im Dokument. Einheiten wie in den companyfacts (`USD`, `shares`, `USD/shares` aus `divide`, `pure`).
    Perioden: `instant` → nur Ende; `startDate`/`endDate` → Start und Ende.
  - Nur genutzte Begriffe; `xsi:nil` übersprungen. Doppelte Fakten (Präzisierung Jakob 01.12.2026, XBRL-Regel für
    doppelte Fakten): verträglich, wenn alle Werte auf die kleinste Genauigkeit (`decimals`) gerundet gleich sind; dann
    gilt der genaueste Wert, wie in den companyfacts. Sonst verworfen und gemeldet. Anlass: DTE 10-K Februar 2026,
    Gewinnrücklage einmal genau (`decimals=-6`) und einmal gerundet aus dem Text (`decimals=-8`).
  - `form` und `filed` aus den submissions; `fy`/`fp` aus den dei-Angaben (vom Code nicht gelesen); `frame` leer.
- **Sicherheit des Parsers** (Jakob 01.12.2026): Die Instanzen sind Daten von außen. Schritt 1 prüft, ob der Parser der
  Standardbibliothek (Python- und expat-Version) gegen Entity-Expansion und externe Entitäten geschützt ist, mit einem
  Test mit präparierter Datei. Ist er es nicht, wird `defusedxml` genutzt; sonst keine neue Abhängigkeit.

**Einbau**

- Teil von `tools/sec_aktualisieren.py`, kein eigener Lauf. Je CIK nach den companyfacts (deren Prüfregel bleibt
  unverändert) und vor der SIC-Historie; Baustein `betrieb/secergaenzung.py`.
- Ein Fehler der Ergänzung kostet nicht das companyfacts-Update dieser CIK: eigener Eintrag in `STAND.json`
  (`ergaenzung`: übernommen, alter Stand oder Fehler) und Meldung. 403 bricht wie bisher alles ab.
- **Ablage:** `daten/betrieb/cache/sec/ergaenzung/CIK##########.json.gz` im Aufbau der companyfacts (A3), je accn mit
  Quelle „XBRL-Instanz“, SHA der Instanz, Abrufzeit und Stand der Bestätigungen (SEC-Nachlieferung, FSDS).
  `fakten_tabelle` macht daraus genau das festgelegte Zeilenformat.
- **Lesen:** `lade_erstmeldungen` und `lade_aktienfakten` legen im Betriebsmodus die Ergänzung über die companyfacts;
  die Engines bleiben unverändert. Für eine accn der Ergänzung gelten deren Zeilen; liefert die SEC dieselbe accn
  später in den companyfacts nach, werden deren Zeilen nur verglichen. Die Meta-Daten der Parquet-Caches bekommen im
  Betrieb zusätzlich `ergaenzung_sha`.
- **Prüfregel analog:**
  - P1: Die Ergänzungsdatei wird nur fortgeschrieben; eine ergänzte accn wird nie neu gelesen oder geändert.
  - P2: `pruefe_erstmeldungen` auf der gemischten Sicht (companyfacts plus Ergänzung) vorher gegen nachher: bisherige
    Erstmeldungen unverändert, neue Zeilen vor der Grenze nur mit Beleg (accn neu, `filed` = `filingDate`).
    Verletzt → Ergänzung dieser CIK nicht übernommen, Meldung.
  - Alle fehlenden Einreichungen einer CIK werden in einem Zug ergänzt.

**FSDS-Gegenprobe**

- Datei `https://www.sec.gov/files/dera/data/financial-statement-data-sets/<JJJJqN>.zip`, Quartal des `filed` (Juli
  2026 → 2026q3, Oktober 2026 → 2026q4, erwartet etwa 08.01.2027). Abruf im Samstagslauf, solange ungeprüfte
  Einreichungen offen sind; 404 → nächste Woche erneut; 45 Tage nach Quartalsende noch nicht erschienen → Meldung.
- Abgelegt werden nur der Auszug der betroffenen Zeilen aus `sub.txt` und `num.txt` sowie SHA-256 und Größe des Zips;
  das Zip selbst nicht (A6).
- Abgleich: `sub.txt` accn (`adsh`) unter der Mutter-CIK, Mitanmelder in `aciks`. `num.txt`: gleiche accn, `segments`
  und `coreg` leer, `tag` = Konzept, `version` mit passender Taxonomie, `uom` über eine Zuordnungstabelle (in Schritt 5
  an den Daten festgelegt und getestet), `ddate` = Periodenende der Instanz nach Monatsende-Rundung, `qtrs` = 0 bei
  Stichtagswerten, sonst gerundete Dauer in Quartalen.
- Toleranz: gleich nach Rundung des Instanzwerts auf 4 Nachkommastellen (Genauigkeit der FSDS, am Readme geprüft),
  sonst keine; beide Werte stammen aus derselben Instanz.
- Ergebnis je Fakt: gleich, abweichend, fehlt in FSDS, nicht eindeutig (mehrere Zeilen auf einen Schlüssel, etwa bei
  52/53-Wochen-Jahren). **Abweichend → Telegram, Entscheidung durch Jakob** (A5); der Wert bleibt bis dahin in der
  Ergänzung. „Fehlt“ und „nicht eindeutig“ nur im Protokoll, im Bericht gezählt.

**Backtest bleibt unberührt**

- Ablage nur unter `daten/betrieb/cache/` (`betriebspfad` wirft außerhalb des Betriebsmodus); der neue Bereich kommt
  nicht in `seccache.BEREICHE`.
- Gemischte Sicht nur mit `im_betriebsmodus()`. Test: präparierte Ergänzungsdatei, im Entwicklungsmodus liefern
  `lade_erstmeldungen` und `lade_aktienfakten` dasselbe und schreiben keine Meta-Daten.
- Zweite Sicherung: `fakten_tabelle` begrenzt außerhalb des Betriebs auf `filed ≤ 31.12.2024`; Ergänzungen gibt es
  erst ab 2025 (A1).
- Referenz: `tools/bewertung_vergleich.py` ohne `--sec-betrieb` versiegelt „identisch“ gegen die Referenz vom
  18.11.2026; SHA-Liste aus C4. Der Tresor wird nicht geöffnet. Neues Wissen ab 2025 in `docs/TRESOR_BEKANNT.md`.

**Abnahme konkret**

| | Umfang | Kennzahlen | Handrechnung |
| --- | --- | --- | --- |
| C1 | 13 Versorger der Gruppe „bekannt“ mit 10-K Februar 2026 und 10-Q 1. Quartal 2026 = 26 Einreichungen (Mitgliedschaft prüft Schritt 4); Kontrolle ohne gemeinsame Einreichung: Abbott und Apple (52/53-Wochen-Jahr), getrennt ausgewiesen | alle Begriffe aus `config/fundamental.yaml`, in beide Richtungen (jede companyfacts-Zeile der accn gefunden und umgekehrt), Wert, Einheit, Start, Ende | Jakob am HTML-Dokument: DTE 10-Q Q1 2026 und Southern 10-K 2026, je `NetIncomeLoss`, `Assets`, Deckblatt-Aktienzahl |
| C2 | Teil 1: ergänzte 10-Qs Juli 2026 gegen 2026q3; Teil 2: Oktober gegen 2026q4 | dieselben Begriffe, soweit in FSDS (A7) | Fixpunkt DTE, Jahresüberschuss 1. Halbjahr 2026 (Befund oben) |
| C3 | `bewertung_vergleich.py --sec-betrieb` am selben Stichtag ohne und mit Ergänzung (neuer Schalter mit Test, Referenz unverändert) | Firmen ohne Ergänzung identisch; Firmen mit Ergänzung einzeln mit accn und geänderten Kennzahlen | DTE: neue Aktienzahl × Kurs → Marktwert → ein Multiple |
| C4 | SHA-Liste von `daten/cache/sec`, `sec_erstmeldungen`, `sec_aktienfakten*`, `universum/sic_historie` vor und nach dem Probelauf | 0 Dateien außerhalb der Schicht geändert | – |
| C5 | Erkennung über das ganze Betriebsuniversum in der Probe | enthält die 26 A2-Fälle (13 Versorger × Juli/Oktober), keine accn aus den eigenen companyfacts (automatisch geprüft); weitere Funde getrennt und einzeln erklärt (A8) | – |

**Schritte** (je eine Sitzung und ein Commit, einzeln abnehmbar; Stand 01.12.2026)

| Nr. | Woche | Inhalt | Abnahme des Schritts |
| --- | --- | --- | --- |
| 1 | KW 49 | Vorprüfung an neu abgerufenen Probe-Instanzen (DTE Juli, Southern Juli/Oktober, je ein 10-K Februar): Identifier und `EntityCentralIndexKey`; steht dort die Tochter-CIK, Halt und Besprechung mit Jakob, keine stille Anpassung. Sicherheit des Parsers (Test mit präparierter Datei). Leser `daten/xbrl_instanz.py` mit Tests (verkleinerte Testdateien per Werkzeug erzeugt, volle Instanzen nur unter `daten/`). | Tests grün; DTE-Fixpunkt reproduziert |
| 2 | KW 50 | Abruf (`index.json` → Instanz), Ablage mit SHA, Kandidatenregel (A1, A2); Tests mit gefälschter Sitzung | Tests; Drossel im Test belegt |
| 3 | KW 50/51 | Ergänzungsdatei, gemischte Sicht, Prüfregel P1/P2, Schutz des Backtests | versiegelt „identisch“ gegen 18.11.2026 |
| 4 | KW 51 | Werkzeug C1 (nur lesend, eigene Schicht) und Lauf; Bericht Teil C1 | Handrechnung durch Jakob |
| 5 | KW 52 | FSDS-Gegenprobe (Modul, Zuordnungstabelle, Tests); C2 Teil 1 mit 2026q3 | C2 Teil 1 = 100 % |
| 6 | KW 53 | Probelauf der Abnahme C3–C5, Bericht in `docs/berichte/` | Okay von Jakob zum Einbau |
| – | 04.01.2027 | Quartalswechsel ohne Änderung am SEC-Weg (A4) | – |
| 7 | KW 1 | Einbau in den Samstagslauf (STAND.json, Protokoll, Fehlerzählung, Bestätigung bei Nachlieferung); Probelauf | C4 erneut |
| 8 | KW 2 | Meldungen im Tageslauf (Gruppe „bekannt“ zeigt ergänzte Firmen und offene FSDS-Prüfungen), Doku; erster echter Lauf Samstag 16.01.2027 | Protokoll des Laufs |
| 9 | um den 08.01.2027, vor Schritt 8 | C2 Teil 2 mit 2026q4, Schlussbericht (Termin berichtigt 23.12.2026) | C2 Teil 2 = 100 % |

Puffer: KW 3 bis KW 5 (bis 06.02.2027) für Abweichungen aus C1–C5.

**Rückfall, wenn bis 10.02.2027 nicht fertig**

Die Frist ist faktisch das **April-Rebalancing 2027**, nicht der 10.02.: Die Werte für das Geschäftsjahr 2025 bleiben bis
31.03.2027 gültig (15 Monate nach Geschäftsjahresende). Betroffen sind nur die Schattenbücher Fundamental A und B, kein
echtes Geld.

- **Stufe 1 (10.02. bis etwa 20.03.2027):** nichts tun. Die Bewertung rechnet mit dem Geschäftsjahr 2025, der Tageslauf
  meldet die Gruppe „bekannt“ wie heute.
- **Stufe 2 (Abnahme bestanden, Einbau unfertig):** einmaliger Ergänzungslauf mit dem Abnahmewerkzeug (gleicher Code,
  gleiche Prüfregel) vor dem April-Rebalancing, nur mit Jakobs Okay.
- **Stufe 3 (Abnahme nicht bestanden):** Option (c) für dieses eine Rebalancing. Die Firmen fallen nach der bestehenden
  Regel als `veraltet` heraus; der Bericht der Schattenbücher weist Zahl und Indexgewicht der fehlenden Versorger aus.
  Keine Schätzung, keine companyfacts der Mitanmelder.

**Stand Schritt 1 (01.12.2026)**

- **Vorprüfung bestanden:** In allen fünf neu abgerufenen Probe-Instanzen (DTE 10-Q Juli und 10-K Februar 2026;
  Southern 10-Q Juli, 10-Q Oktober und 10-K Februar 2026) ist der Identifier jedes Kontexts die Mutter-CIK, und genau
  ein `dei:EntityCentralIndexKey` ohne Dimension nennt die Mutter-CIK. Die Mitanmelder (DTE Electric 28385; Alabama
  Power, Georgia Power, Mississippi Power 66904, Southern Power, Southern Company Gas 1004155) stehen nur mit
  `dei:LegalEntityAxis`. Die Zuordnung zur Tochter ist also ein Fehler der companyfacts, nicht der Einreichung.
- **Parser:** Python 3.15.1 mit expat 2.9.0. expat bricht Billion Laughs und quadratische Aufblähung selbst ab,
  ElementTree lädt keine externen Entitäten oder DTDs. Zusätzlich weist der Leser jede Instanz mit `<!DOCTYPE>` oder
  Entity-Deklaration ab, bevor er sie parst (XBRL-Instanzen haben keine DTD). Tests mit präparierten Dateien; kein
  `defusedxml`.
- **Leser** `daten/xbrl_instanz.py` mit Tests (`tests/daten/test_xbrl_instanz.py`); verkleinerte Testdateien in
  `tests/daten/xbrl/` (gzip, nur dei-Fakten und genutzte Begriffe samt ihren Kontexten), erzeugt mit
  `tools/sec_instanz_probe.py` (Abruf in eigene Ablage `daten/sec_ergaenzung_probe/`, nie in die Caches).
- **Fixpunkt:** DTE, Jahresüberschuss 1. Halbjahr 2026 reproduziert.
- **Gegencheck vor C1** (nicht Teil der Abnahme): Die beiden 10-Ks vom Februar 2026 stimmen in allen Zeilen der
  genutzten Begriffe mit den companyfacts des Betriebs-Caches überein (DTE 64 von 64, Southern 56 von 56), nachdem die
  Duplikat-Regel präzisiert war. Die drei A2-10-Qs fehlen in den companyfacts weiterhin (Stand 30.11.2026).

**Stand Schritt 2 (01.12.2026)**

- **Baustein** `betrieb/secergaenzung.py`, noch nicht im Samstagslauf: Kandidatenregel (`erkenne_kandidaten`), Abruf
  und Ablage (`instanz_holen`, `instanz_lesen`). `SecClient` hat dafür `archiv_index` und `bytes_holen` bekommen
  (Bytes unverändert, die SHA-256 läuft über die Datei, wie die SEC sie ausliefert); `text_holen` ist unverändert.
- **Kandidatenregel** wie im Plan: Formular 10-K, 10-Q, 10-K/A, 10-Q/A, 10-KT; `isXBRL = 1`; accn in keinem Fakt der
  eigenen companyfacts (alle Taxonomien, also auch eine accn mit nur dei-Fakten, A10); `filed` ab 01.01.2025 (A1, ältere
  nur gezählt); `filed` höchstens Lauftag − 3 Kalendertage (A2, jüngere warten). Zusatzseiten der submissions werden nur
  geladen, wenn sie bis 01.01.2025 oder später reichen (`filingTo`); eine nicht ladbare Seite wird gemeldet. Ältere
  Kandidaten werden deshalb nur aus den geladenen Listen gezählt.
- **Abruf:** `index.json`, dann die Instanz, beide über Drossel und Wiederholung des `SecClient`. Keine Ergänzung
  (`ErgaenzungAbgelehnt`, Meldung), wenn nicht genau eine Datei `*_htm.xml` im Ordner liegt, ihr Name ungültig ist oder
  nicht zu `primaryDocument` passt (`dte-20260630.htm` → `dte-20260630_htm.xml`), oder wenn die Datei keine XBRL-Instanz
  ist (sicher geparst, Wurzel `xbrl`). Abgelehnte Dateien werden nicht abgelegt.
- **Ablage** `sec/instanzen/<accn>.xml.gz` (gzip ohne Zeitstempel) und daneben `<accn>.json` mit CIK, Formular,
  `filed`, Name, URL, Größe, SHA-256 und Abrufzeit; die JSON-Datei entsteht zuletzt und macht die Ablage vollständig.
  Vorhandene Instanzen werden nie neu geladen; beim Lesen wird die SHA geprüft, eine Abweichung ist ein Fehler, kein
  Anlass zum Nachladen. Nur im Betriebsmodus, in der Probe nur in der Schicht (Tests).
- **Tests** `tests/betrieb/test_secergaenzung.py` mit gefälschter Sitzung, darunter die Drossel: sechs Anfragen für drei
  Kandidaten mit dem Abstand aus der Konfiguration (8/s) und nachgestellter Uhr, jede mindestens 1/8 s nach der vorigen,
  höchstens 8 je Sekunde; 429/503 mit Pause wiederholt, 403 bricht ohne Ablage ab.
- **Kandidatenregel auf die Betriebsdaten** (01.12.2026, nur lesend aus `daten/betrieb/cache/sec`, ohne Netz, CIK-Liste
  des Samstagslaufs vom 30.11.2026, Lauftag 01.12.2026): 515 CIKs, 64 Kandidaten. 33 davon bei allen 19 Firmen der
  Gruppe „bekannt“, 31 bei 23 sonstigen Firmen (A8, Erklärung je Fund in der Abnahme C5). 3 Einreichungen vor der
  Untergrenze nur gezählt, keine in der Wartefrist, keine fehlende Zusatzseite. 4 der 64 accn stehen in den
  companyfacts einer anderen CIK des Caches (Mitanmelder), die übrigen in keiner. Der Cache war vorher und nachher
  gleich (Größe und Änderungszeit aller 4.776 Dateien).

**Stand Schritt 3 (03.12.2026)**

- **Ergänzungsdatei** `sec/ergaenzung/CIK##########.json.gz` im Betriebs-Cache, im Aufbau der companyfacts (A3):
  - `facts` enthält nur die genutzten Begriffe, wie `daten/xbrl_instanz.py` sie liest.
  - `einreichungen` hält je accn:
    - Quelle „XBRL-Instanz“, Formular, `filed`;
    - Name, SHA-256 und Abrufzeit der Instanz;
    - Zeilenzahl, Zeitpunkt der Ergänzung;
    - Stand der Bestätigungen (`sec_nachlieferung`, `fsds`, beide noch leer).
- **Index** `sec/ergaenzung/INDEX.json` (Entscheidung Jakob 03.12.2026):
  - Inhalt: je CIK die SHA-256 der ungepackten Datei, die accn und die Änderungszeit.
  - Der Index wird nach der Datei geschrieben und macht sie sichtbar. Gelesen werden nur CIKs, die im Index stehen.
  - Weicht die SHA der Datei vom Index ab, ist das ein Fehler, kein Anlass zum Neuschreiben.
- **Gemischte Sicht nur im Betrieb** (`gemischt`, eingebaut in `lade_erstmeldungen` und `lade_aktienfakten`):
  - Für eine accn der Ergänzung gelten deren Zeilen. Liefert die SEC dieselbe accn nach, fallen deren Zeilen der
    genutzten Begriffe aus der Sicht; sie werden nur verglichen (Schritt 7). Alle übrigen Begriffe bleiben unberührt.
  - Die Meta-Daten der Tabellen tragen dann `ergaenzung_sha`; der Cache gilt nur für genau diesen Stand. Ein fehlender
    Schlüssel gilt als „ohne Ergänzung“, bestehende Tabellen bleiben also gültig.
  - Außerhalb des Betriebsmodus wird weder der Index noch eine Ergänzung gelesen, und es entsteht kein neuer
    Meta-Schlüssel (Schutz des Backtests, Test).
- **Ergänzung einer CIK in einem Zug** (`ergaenze_cik`):
  - Alle offenen Kandidaten einer CIK werden zusammen bearbeitet. Eine schon ergänzte accn wird nie neu gelesen.
  - Keine Ergänzung dieser Einreichung, mit Meldung, wenn: die Instanz abgelehnt wird, die Vorprüfung scheitert oder
    keine Fakten der genutzten Begriffe darin stehen.
  - Prüfregel:
    - **P1:** Die Datei wird nur fortgeschrieben; jede bisherige accn und jede bisherige Zeile bleibt genau gleich.
    - **P2:** `pruefe_erstmeldungen` auf der gemischten Sicht, vorher gegen nachher. Grenze ist der Abruf der
      companyfacts minus 3 Tage; die Belege kommen aus den submissions (Nachtrag 23.11.2026).
  - Bei Verletzung bleibt der alte Stand, und es wird nichts geschrieben.
  - Nach „übernommen“ baut `tabellen_neu_bauen` die Erstmeldungen und Aktienfakten der CIK offline neu. Die Bewertung
    liest die Tabelle `sec_erstmeldungen` direkt, deshalb ist dieser Schritt nötig.
- **„Eigene companyfacts“ = alle CIKs der Firma** (V2):
  - `ciks_der_firmen` ordnet jeder CIK des Samstagslaufs alle CIKs ihrer Firma zu (Firma und Vorgänger).
  - `accn_der_firma` liefert die accn aus den companyfacts all dieser CIKs, als Eingang der Kandidatenregel.
- **Noch nicht eingebaut:** Aufruf im Samstagslauf (Schritt 7), Meldungen im Tageslauf (Schritt 8). Die echte Ablage
  ist leer, im Betrieb ändert sich also noch nichts.
- **Vergleichswerkzeug:**
  - `tools/bewertung_vergleich.py` führt in der Laufkopie genau den Pfad `betrieb/cache/sec/ergaenzung/INDEX.json` als
    „fehlte bei der Referenz“. Referenz und Vergleichsregeln sind unverändert.
  - Mit `--sec-betrieb` und einer schon vorhandenen echten Ergänzung bricht der versiegelte Lauf laut ab, statt sie still
    wegzulassen; der Vergleich mit und ohne Ergänzung kommt mit Abnahme C3.
- **Abnahme (03.12.2026):** `bewertung_vergleich.py` ohne `--sec-betrieb`, versiegelt: „identisch (398 Firmen,
  Bewertung und Ranglisten A und B)“.
- **Tests:** `tests/betrieb/test_secergaenzung_schritt3.py` mit 15 Tests, darunter:
  - DTE-10-Q Juli mit dem Fixpunkt 529 Mio. USD in der Ergänzung, zweiter Lauf ohne Abruf;
  - P2 verletzt (andere Werte derselben accn, fehlender Beleg);
  - Rundreise zwischen Tabelle und Aufbau der companyfacts.

**Stand Schritt 4 (09.12.2026): Abnahme C1 bestanden**

- **Werkzeug** `tools/sec_ergaenzung_c1.py`, nur lesend: companyfacts und submissions aus dem SEC-Cache des Betriebs ohne
  Netz; Instanzen über `index.json` (Sitzung lässt nur `www.sec.gov/Archives/` durch), Ablage nur in der Schicht
  `daten/betrieb/probe/sec_c1`. Danach kein Ordner `instanzen` im Betriebs-Cache. Tests `tests/test_sec_ergaenzung_c1.py`.
- **Auswahl:** 10-K mit Periode 31.12.2025 und 10-Q mit Periode 31.03.2026 (Originalformulare). Apple: 10-K GJ 2025
  (27.09.2025) und 10-Q mit Quartalsende 28.03.2026.
- **Ergebnis** (`docs/berichte/2026-12-09_sec_luecke_c1.md`): 13 Versorger, alle heute im Betriebsuniversum; 26 von 26
  Einreichungen in beide Richtungen gleich (1.549 von 1.549 Zeilen, Wert, Einheit, Start, Ende). Kontrolle Abbott und
  Apple: 4 von 4 (286 Zeilen). Keine Meldung des Lesers. Zu A10 (teilweise vorhandene Einreichungen): in C1 kein Fall,
  jede accn ist vollständig in den companyfacts.
- **Offen:** Handrechnung durch Jakob am HTML-Dokument (DTE 10-Q Q1 2026, Southern 10-K 2026; Werte und Links im Bericht).
- **Nachtrag 17.12.2026:** Die Handrechnung ist von Jakob abgenommen. Er hat sie am 09.12.2026 gegen die
  SEC-Originaldokumente geprüft: DTE 10-Q Q1 2026 mit Jahresüberschuss 247 Mio. USD, Bilanzsumme 55.108 Mio. USD und
  208.028.313 Aktien; Southern 10-K 2025 mit 1.119.391.291 Aktien auf dem Deckblatt.

**Stand Schritt 5 (17.12.2026): C2 Teil 1 gelaufen, Urteil bei Jakob**

- **Modul** `daten/fsds.py` mit Tests (`tests/daten/test_fsds.py`): Quartal des `filed`, URL, Rundung des
  Periodenendes auf das nächste Monatsende (bei gleichem Abstand das spätere), Dauer in Quartalen (Kalendertage
  einschließlich beider Enden / 91,3125, kaufmännisch gerundet), Rundung des Instanzwerts auf 4 Nachkommastellen,
  Auszug aus `sub.txt`/`num.txt`, Ablage von Auszug, SHA-256 und Größe (A6), Prüfung der Einreichung (Mutter-CIK in
  `sub.txt`) und Abgleich je Fakt (gleich, abweichend, fehlt in FSDS, nicht eindeutig). Readme 2026q3 gelesen: Schlüssel
  `adsh, tag, version, ddate, qtrs, uom, segments, coreg`; `coreg` leer = Konzern; `value` mit höchstens 4 Nachkommastellen.
- **Zuordnungstabelle der Einheiten** (an den Daten 2026q3): Die genutzten Begriffe führen in FSDS nur Währungscodes
  (ISO 4217) und `shares`, in derselben Schreibweise wie der Leser. `USD/shares` und `pure` kommen nicht vor und stehen
  nicht in der Tabelle; eine Einheit ohne Zuordnung ergibt „fehlt in FSDS“ mit Hinweis.
- **A7:** dei-Begriffe stehen nicht in FSDS (2 Zeilen im ganzen Quartal, keine bei den Versorgern). Für die
  Deckblatt-Aktienzahl tritt die Handrechnung aus C1/C3 an die Stelle von C2.
- **Werkzeug** `tools/sec_ergaenzung_c2.py`, Tests `tests/test_sec_ergaenzung_c2.py`. Nur lesend aus dem SEC-Cache des
  Betriebs, Netz nur für das SEC-Archiv und die FSDS-Datei, Ablage nur in der Schicht `daten/betrieb/probe/sec_c2`, Zip
  nach dem Auszug gelöscht. Auswahl je Versorger: Kandidat der Regel mit 10-Q, Periode 30.06.2026 und `filed` in
  2026q3. Betriebs-Cache und `daten/cache/sec` vor und nach dem Lauf gleich (Größe und Änderungszeit aller Dateien).
- **Ergebnis** (`docs/berichte/2026-12-17_sec_luecke_c2_teil1.md`): Das Werkzeug urteilt „nicht bestanden“, weil es vor
  dem Lauf 13 Einreichungen erwartete und nur 12 Kandidaten fand. Inhaltlich gibt es keine Abweichung: 756 von 756
  Fakten, die FSDS führt, sind gleich, der Fixpunkt DTE (529 Mio. USD) ist bestätigt, alle 12 stehen unter der
  Mutter-CIK.
  - PG&E ist kein Kandidat mehr: Die SEC hat das 10-Q Juli inzwischen in die companyfacts von PG&E nachgeliefert
    (Stand 13.12.2026), also wird es nach der Regel nicht ergänzt. Für C5 sind es damit 25 statt 26 A2-Fälle.
  - 100 Fakten „fehlt in FSDS“ sind Anhangangaben. FSDS enthält nur die Hauptabschlüsse (Readme, Abgleich mit
    `pre.txt`).
  - **Offen:** Jakob entscheidet, ob C2 Teil 1 damit erfüllt ist. Die Regel wird nicht nachträglich geändert.
- **Nachtrag 17.12.2026, Entscheidung Jakob:**
  - **C2 Teil 1 gilt als bestanden, mit Vermerk.** Das Soll von 13 Einreichungen beruhte auf dem Stand vom 01.12.2026.
    PG&E fiel unabhängig vom Test aus der Lücke, weil die SEC das 10-Q Juli bis 13.12.2026 unter der eigenen CIK
    nachgeliefert hat. Alle 12 ergänzten 10-Qs sind ohne Abweichung. Die Regel im Werkzeug bleibt unverändert, und das
    Urteil im Bericht bleibt stehen.
  - **C5 (Schritt 6):** Es gelten 25 A2-Fälle. Zusätzlich wird in Schritt 6 geprüft, ob das PG&E-10-Q vom Juli
    (`0001004980-26-000048`) jetzt vollständig über den normalen companyfacts-Weg ankommt.
  - **Anhangangaben:** Die 100 Werte, die in FSDS fehlen, sind bauartbedingt nicht dort, weil FSDS nur die
    Hauptabschlüsse enthält. Für sie gilt C1 als Beleg.
  - **Deckblatt-Aktienzahl (A7):** Für sie gilt die von Jakob abgenommene Handrechnung aus C1 (Nachtrag zu Schritt 4).
- **Nebenbefund behoben:** `secergaenzung.ciks_der_firmen` brach mit dem echten Universum ab (`vorgaenger_ciks` aus
  Parquet ist ein numpy-Array). Jetzt wird wie in `ciks_betrieb` gelesen, mit Test. Die Funktion war noch nicht im
  Betrieb eingebaut (Schritt 7).

**Stand Schritt 6 (17.12.2026): Probelauf C3–C5 gelaufen, angehalten, Entscheidung bei Jakob**

- **Werkzeug** `tools/sec_ergaenzung_c3_c5.py` mit Tests (`tests/test_sec_ergaenzung_c3_c5.py`).
  - Ergänzung aller Kandidaten nur in der Schicht `daten/betrieb/probe/sec_c3_c5`.
  - Neuer Schalter `bewertung_vergleich.py --ergaenzung-aus` (nur mit `--sec-betrieb`, Test): Er legt die Ergänzung und
    die neu gebauten Tabellen der ergänzten CIKs in die versiegelte Laufkopie. Referenz und Vergleichsregeln bleiben
    unverändert.
- **Bericht** `docs/berichte/2026-12-17_sec_luecke_c3_c5.md` mit Diagnose-Nachtrag. Ergebnis je Kriterium:
  - **C3 nicht bestanden, laut Regel des Werkzeugs.** Die Vorbedingung „Erstmeldungstabelle des Betriebs gleich dem
    Neubau ohne Ergänzung“ scheitert bei 35 CIKs nur an der Zeitauflösung von `verfuegbar_ab` (Parquet `ms`, Neubau
    `s`); die Werte sind gleich. Der Vergleich ohne gegen mit Ergänzung selbst ist ohne Abweichung: Alle Firmen ohne
    Ergänzung sind identisch. 25 Firmen haben eine Ergänzung, 21 davon mit geänderter Bewertung (`ep`, `ebit_ev`,
    Marktwerte). Handrechnung DTE: 208.163.081 Aktien × 136,86 USD = 28.489.199.393 USD.
  - **C4 bestanden:** 29.776 Dateien gleich (SHA-256). Außerhalb davon hat sich nur das Protokoll
    `betriebsfreigaben.log` geändert.
  - **C5 nicht bestanden:** 24 von 25 Fällen erkannt. Das ConEd-10-Q vom Oktober steht inzwischen in den eigenen
    companyfacts (480 Fakten). Keine Kandidaten-accn steht in eigenen companyfacts; 40 weitere Funde sind einzeln
    erklärt.
  - **Zusatz PG&E-10-Q Juli:** kommt vollständig über companyfacts an (70 von 70 Zeilen gleich, 152 Zeilen in der
    Erstmeldungstabelle).
- **Neuer Befund:** P2 lehnt eine Ergänzung ab, wenn eine spätere Einreichung mit Vergleichszahlen schon in den
  companyfacts steht. Fünf CIKs bleiben deshalb auf „alter Stand“: ConEd, 21076, 64040, 91142, 827052. Entscheidung
  durch Jakob.
- **Nebenbefund behoben:** `tabellen_neu_bauen` baute nur die Jahrestabelle der Aktienfakten und reichte den Client
  nicht weiter. Jetzt baut sie Jahr und Quartale wie dokumentiert, mit Test.
- **Offen:** Urteil zu C3 und C5 sowie zum P2-Befund; danach Okay zum Einbau (Schritt 7).
- **Nachtrag 17.12.2026, Entscheidungen Jakob:**
  - **C3:** Die Vorbedingung vergleicht `verfuegbar_ab` jetzt auf Sekunden normalisiert (`vorbedingung_gleich` in
    `tools/sec_ergaenzung_c3_c5.py`, mit Test). Alles andere bleibt exakt: Form, Spalten, übrige Datentypen und Werte.
    Danach lief C3 ohne weitere Änderung neu und ist **bestanden** (`docs/berichte/2026-12-17_sec_luecke_c3_c5_lauf2.md`):
    keine Meldung zur Vorbedingung, alle Firmen ohne Ergänzung identisch. 25 Firmen haben eine Ergänzung, 21 davon mit
    geänderter Bewertung, wie im ersten Lauf. C4 ist erneut bestanden.
  - **C5 bestanden mit Vermerk (24 von 24):** Das ConEd-10-Q vom Oktober fiel durch Nachlieferung der SEC unabhängig
    vom Test aus der Lücke. Zusatzprüfung: Es kommt vollständig über die companyfacts an (79 von 79 Zeilen gleich dem
    Leser, 265 Zeilen in der Erstmeldungstabelle).
  - **P2 bleibt:** Vorhandene Erstmeldungen werden nie geändert. Ein späteres Verfügbarkeitsdatum ist vorsichtig und
    kein Look-ahead.
  - **Präzisierung P2:** Die Ergänzung darf Fakten hinzufügen, die in den companyfacts überhaupt nicht vorkommen
    (Schlüssel Taxonomie, Konzept, Einheit, Start, Ende über alle CIKs der Firma). Analyse vor der Umsetzung, nur
    lesend (Instanzen aus der Schicht `sec_c3_c5`); Zahl der neuen Fakten je Einreichung:
    - ConEd 10-Q Juli: 31 neue Fakten von 74, darunter Bilanz zum 30.06.2026, Halbjahres- und Quartalswerte 2026 und
      die Deckblatt-Aktienzahl.
    - Edison 10-Q Juli (827052): 36 von 79, gleiche Art.
    - Clorox 10-K August (21076): 13 von 73, nämlich die Jahreswerte GJ 2026 (Umsatz, Herstellkosten, Bruttogewinn,
      Vorsteuerergebnis, Zinsaufwand, Abschreibungen, operativer Cashflow, `ProfitLoss`, gewichtete Aktienzahlen) sowie
      `LongTermDebt` und die Deckblatt-Aktienzahl.
      - Nicht dabei ist `NetIncomeLoss` GJ 2026: Dieser Schlüssel steht schon aus dem DEF 14A vom 07.10.2026 in den
        companyfacts, und K1 schließt ihn aus den Jahreswerten aus.
      - Für den Jahresüberschuss bliebe damit `ProfitLoss` (zweiter Begriff der Kennzahl, gleicher Wert 601 Mio. USD).
      - Die Bilanz zum 30.06.2026 kommt schon aus dem 10-Q vom 02.11.2026.
    - S&P Global 10-K Februar 2025 (64040): 2 neue Fakten (Deckblatt-Aktienzahl, ein Zinsaufwand 2022).
    - A. O. Smith 10-K Februar 2025 (91142): keine neuen Fakten.
  - **Bewertungsstand heute** (versiegelt am 18.11.2026, mit Ergänzung ohne Präzisierung): ConEd, Edison, S&P Global
    und A. O. Smith sind vollständig bewertet (GJ 2025). Clorox fehlt nach K1 als `veraltet`. Ob Clorox mit der
    Präzisierung vollständig bewertet wird und ob dann jede Firma des Universums eine vollständige aktuelle Bewertung
    hat, zeigt erst der Lauf nach der Umsetzung.
  - **Die Präzisierung berührt P1/P2** (was `ergaenze_cik` schreibt). Deshalb liegt Jakob zuerst ein Plan vor; noch
    kein Code.
- **Nachtrag 17.12.2026, Umsetzung der Präzisierung (Freigabe Jakob 17.12.2026):**
  - **Regel, immer angewendet:** `ergaenze_cik` schreibt nur Fakten, deren Schlüssel (Taxonomie, Konzept, Einheit,
    Start, Ende) in keinen companyfacts der Firma vorkommt. Die Schlüssel kommen aus `schluessel_der_firma` über alle
    CIKs der Firma (Aufrufer übergibt `vorhanden`; ohne Angabe gelten die Schlüssel von `roh`).
    - Weggelassene Fakten werden je Einreichung gezählt (`zeilen_vorhanden`).
    - Bleibt nichts übrig, gibt es die Meldung „keine neuen Fakten“ und keine Ergänzung.
    - P1 und P2 bleiben unverändert als Sicherung.
  - **Keine Sonderregel für Clorox:** Steht `NetIncomeLoss` GJ 2026 nur über den DEF 14A in den companyfacts, greift
    der vorhandene Fallback auf `ProfitLoss`.
  - **Tests** (`tests/betrieb/test_secergaenzung_schritt3.py`):
    - Schlüsselfilter.
    - Konfliktfall mit späterer Einreichung (10-Q) und Clorox-Muster (DEF 14A): nur neue Schlüssel, die vorhandene
      Erstmeldung bleibt.
    - „Keine neuen Fakten“.
    - Der Fixpunkt DTE ohne Konflikt bleibt.
  - **Werkzeug:** `tools/sec_ergaenzung_c3_c5.py` übergibt die Schlüssel der Firma und weist die Vollständigkeit aus
    (Definition vor dem Lauf: jede Nicht-Finanzfirma in der Bewertung mit Wert für `ep`, `ebit_ev`, `marktwert_usd`,
    `piotroski_filter`; Clorox gesondert).
  - **Lauf mit unveränderten Kriterien** (`docs/berichte/2026-12-17_sec_luecke_c3_c5_lauf3_praezisierung.md`):
    - **C3 bestanden:** alle Firmen ohne Ergänzung identisch. 29 Firmen haben eine Ergänzung, 22 davon mit geänderter
      Bewertung. Die 25 aus dem zweiten Lauf sind unverändert, neu sind ConEd, Clorox, S&P Global und Edison.
    - **C4 bestanden.**
    - **C5:** bestanden mit Vermerk, 24 von 24.
    - Keine Einreichung mehr auf „alter Stand“; A. O. Smith hat keine neuen Fakten.
  - **Clorox ist vollständig bewertet:** GJ 30.06.2026, Jahresüberschuss über `ProfitLoss` 601 Mio. USD, Piotroski 4,
    nicht ausgeschlossen.
  - **Vollständigkeit:** Mit Ergänzung bleiben 48 Nicht-Finanzfirmen unvollständig (meist ohne `ebit_ev`, einige ohne
    `ep` und `marktwert_usd`). Ohne Ergänzung sind es 49: dieselben plus Clorox. Die Lücken sind unabhängig von der
    SEC-Lücke A2; ihre Ursachen sind nicht untersucht. **Offen bei Jakob**, ob und wann.
  - **Nächster Schritt:** Schritt 7 (Einbau in den Samstagslauf) an einem anderen Tag.
- **Nachtrag 17.12.2026, Schritte 7–9 umgesetzt (Plan Jakob 17.12.2026, freigegeben mit E1–E5):**
  - Die Schritte heißen hier anders als in der Tabelle oben: Schritt 9 ist jetzt der Datumsschalter. C2 Teil 2 (FSDS
    2026q4, erwartet etwa 08.01.2027) und der wöchentliche FSDS-Abruf sind nicht enthalten und bleiben ein eigener
    Schritt.
  - **Schritt 7, Einbau** (`betrieb/secergaenzung_lauf.py`, aufgerufen in `tools/sec_aktualisieren.py`):
    - **E1:** Die Ergänzung ist eine eigene Phase nach dem companyfacts-Update aller CIKs und nach `STAND.json`, vor
      der Vorwarnung Abspaltung. Sie läuft nur nach erfolgreichem Update.
    - Ergänzt wird nur eine Firma, deren CIKs in diesem Lauf alle frische companyfacts haben („übernommen“ oder „ohne
      Daten“); sonst wird sie ausgelassen und gezählt.
    - Je Lauf: Kandidatenregel mit den accn aller CIKs der Firma, dann `ergaenze_cik` mit den Schlüsseln aller CIKs
      der Firma (Präzisierung P2), P1 und P2.
    - **Fehler** einer CIK: Eintrag und Sofortmeldung, nie Wirkung auf `erfolgreich`, Ausgang oder Healthchecks-Ping.
    - **E2:** HTTP 403 stoppt nur die Ergänzung, der SEC-Lauf bleibt erfolgreich.
    - **E3:** Die Bestätigung bei Nachlieferung steht einmal je accn in `ergaenzung/BESTAETIGUNG.json`; die CIK-Datei
      bleibt unverändert (P1). Gleich wird vermerkt, abweichend gibt eine Sofortmeldung; nichts wird überschrieben.
  - **Schritt 8, Meldungen:**
    - **`STAND.json`** bekommt den Block `ergaenzung`.
    - **Protokoll des SEC-Laufs:** jede neue Ergänzung, jede Verletzung, jeder Fehler, jede Nachlieferung und die
      Schattenliste je Firma.
    - **Telegram:** sofort bei Verletzung, Fehler, 403, abweichender Nachlieferung und unvollständiger Umschaltung.
      Dazu eine Sammelzeile je Lauf bei neuen Ergänzungen, Nachlieferungen, Schattenänderungen oder Umschaltung.
    - **Tageslauf:** Eine Zeile aus dem Block steht in Protokoll und Kurzfassung (`secmeldungen.ergaenzung_zeilen`),
      nie als Sofortmeldung.
    - **Gruppe „bekannt“:** Sie wird aus den ergänzten Firmen abgeleitet (V5, `bekannt_aus_stand`).
      `sec_meldungen.bekannt` ist nur noch Rückfall, solange es keine Ergänzung gibt.
  - **Schritt 9, Datumsschalter** `config/betrieb.yaml` `sec_ergaenzung.scharf_ab: 2027-01-16`:
    - Die Ergänzung wird immer gerechnet und in der echten Ablage abgelegt.
    - **E4:** Die gemischte Sicht (`ergaenzung_im_betrieb`) öffnet nur die Freischaltung `ergaenzung/SCHARF.json`.
      - Der erste SEC-Lauf am oder nach `scharf_ab` schreibt sie, baut die Tabellen aller CIKs des Index neu und
        vermerkt `tabellen_vollstaendig`. Bei einem Fehler wiederholt der nächste Lauf.
      - Eine fällige Umschaltung macht `--wenn-faellig` zum normalen Lauf; am 16.01.2027 greift das also um 10:00.
      - Liegt `scharf_ab` wieder in der Zukunft, schaltet der nächste Lauf zurück und baut die Tabellen ohne Ergänzung.
      - Ohne Datum in der Konfiguration bleibt es beim Schatten.
    - **Schatten:** Je Lauf werden die Eingänge der Bewertung ohne und mit Ergänzung verglichen: je Kennzahl aus
      `config/fundamental.yaml` der jüngste bekannte Wert, K1 wie in der Bewertung. Die Betriebsbewertung bleibt
      unverändert.
    - Das Abnahmewerkzeug C3–C5 schreibt die Freischaltung nur in seine Schicht.
  - **Tests** (`tests/betrieb/test_secergaenzung_lauf.py`, ergänzt in `test_sec_zeitplan.py` und
    `test_secergaenzung_schritt3.py`):
    - Der Schatten ändert die Sicht nicht; erst die Freischaltung öffnet sie.
    - Der Schalter wirkt erst am Datum, schaltet zurück, und eine unvollständige Umschaltung wird gemeldet und
      wiederholt.
    - Fehler, 403 und Verletzungen sind Meldungen; das Werkzeug lässt `STAND.json` erfolgreich.
    - Nachlieferung gleich oder abweichend wird nur einmal vermerkt, die CIK-Datei bleibt unverändert.
    - Meldungen in Tageslauf und Kurzfassung.
    - Fällige Umschaltung führt zu einem normalen Lauf mit Ping.
  - **Probe `--probe --offline`** (E5, Bericht `docs/berichte/2026-12-17_sec_luecke_schritt7_9_probe.md`):
    - 0 Netzzugriffe, Ausgang 0.
    - 39 CIKs ergänzt, ohne Verletzung oder Fehler.
    - **Schattenmeldung:** 33 Firmen mit geänderten Eingängen, nämlich Clorox mit GJ 2026 und sonst die
      Deckblatt-Aktienzahl.
    - **C4 bestanden:** 29.776 Dateien gleich.
  - **Wirkung im Betrieb:** Ab dem nächsten wöchentlichen SEC-Lauf läuft die Ergänzung im Schatten und füllt die echte
    Ablage (rund 130 Anfragen für die Instanzen). Die Bewertung bleibt bis zur Freischaltung am 16.01.2027 unverändert.
  - **Offen:**
    - C2 Teil 2 mit FSDS 2026q4.
    - Auffälliger Schattenwert Vivmark Residential: 375 → 775 Mio. Aktien, REIT, nicht in der Bewertung, nicht
      untersucht.

**Entscheidungen zur Diagnose der Kandidatenliste (Jakob 01.12.2026)**

- V2: „eigene companyfacts“ = alle CIKs der Firma (Präzisierung oben, ab Schritt 3).
- V4: Altersprüfung sofort repariert (Commit bcdc4f9): als Meldung zählen nur 10-K, 10-Q, 10-KT und Berichtigungen.
  Die Meldung „Einreichung bei der SEC, fehlt in den companyfacts“ aus der Kandidatenliste folgt mit Schritt 8.
- V5: `sec_meldungen.bekannt` wird nicht von Hand erweitert; die Gruppe wird mit Schritt 8 aus der Kandidatenliste
  abgeleitet.
- Nebenbefund DEF 14A: eigener Befund (`docs/berichte/2026-12-01_def14a_befund.md`), kein Fix ohne Jakobs Okay. Umgesetzt als K1 am
  07.12.2026 (`docs/FUNDAMENTAL.md`, Abschnitt K1): Clorox fällt bis zum 10-K als `veraltet` aus der Bewertung.

**Entscheidungen zu den offenen Annahmen (Jakob 01.12.2026)**

- **A1 Untergrenze:** ergänzt wird nur bei `filed` ab 01.01.2025; ältere Kandidaten werden nur gezählt (Gruppe B
  bleibt Teil der Datenbasis).
- **A2 Wartefrist:** `filed` mindestens 3 Kalendertage vor dem Lauf (wie `PUFFER_TAGE`), damit normale Verzögerungen
  der SEC-API nicht über den eigenen Leser laufen.
- **A3 Format:** Ablage im Aufbau der companyfacts; die Quelle steht in der Datei, nicht als neue Tabellenspalte, das
  Tabellenschema bleibt in Betrieb und Entwicklung gleich.
- **A4 Scharfschalten:** nach dem Quartalswechsel vom 04.01.2027, erster echter Lauf 16.01.2027.
- **A5 FSDS-Abweichung:** keine Sperrliste; Telegram, Entscheidung durch Jakob.
- **A6 FSDS-Zip:** nur Auszug und SHA-256 behalten.
- **A7 dei-Begriffe in FSDS:** in Schritt 5 geprüft; fehlen sie, tritt für die Deckblatt-Aktienzahl die Handrechnung
  aus C1/C3 an die Stelle von C2, im Bericht ausgewiesen.
- **A8 Firmen außerhalb des Universums** (REITs, Mitanmelder in `ciks_betrieb`): werden nach der Regel ergänzt, im
  Bericht getrennt gezählt.
- **A9 C2 Teil 2:** Bedingung für das Scharfschalten ist nur Teil 1 (2026q3); Teil 2 läuft danach im Samstagslauf und
  schließt die Abnahme ab. **Berichtigt 22./23.12.2026 (Jakob):** Teil 2 (FSDS 2026q4) kommt um den 08.01.2027, also vor dem ersten
  scharfen SEC-Lauf am 16.01.2027 (`docs/ENTSCHEIDUNGEN.md` Nr. 10).
- **A10 teilweise vorhandene Einreichungen** (accn in einzelnen Fakten der companyfacts): nach der Regel keine
  Ergänzung; in der Diagnose von Schritt 4 gezählt.

## Punkte zum Buchwert (aufgenommen 25.11.2026)

Gefunden beim Plan der Risiko-Übersicht (`docs/RISIKO_UEBERSICHT.md`). Punkt 1 ist entschieden und umgesetzt (siehe
„Entscheidung“ unter Punkt 1), Punkt 2 bleibt offen; die Risiko-Übersicht weist Unterschiede sichtbar aus, ohne still
anzugleichen.

1. **USD-Kasse zum Tageskurs bewerten?** (Befund 1, entschieden 25.11.2026) `Journal.kasse()` rechnet Fremdwährungskasse zum Kurs der jeweiligen Ausführung
   bzw. des Tauschs, nicht zum EURUSD des Bewertungstags. Der gespeicherte Buchwert enthält damit keine Wechselkursänderung
   auf die USD-Kasse. Die Risiko-Übersicht zeigt die USD-Kasse zusätzlich zum Tageskurs und den Unterschied als eigene Zeile.
   - **Nachmessung 24.11.2026 (Journal-Kopie, nur gelesen):** Der Unterschied ist größer als die Kursbewegung der
     Restkasse, weil `Journal.kasse()` den Tausch nur mit der Gebühr bucht und jeden USD-Kauf mit `preis_eur` (Kurs des
     Ausführungstags), während die Dollar tatsächlich zum Tauschkurs gekauft wurden. Die Fremdwährungskasse im Buchwert ist
     damit ein Rest, der alle Kursunterschiede zwischen Tausch und Käufen enthält.
     | Buch | Tausch 09.11. | Käufe in USD / in EUR laut Journal (Kurs) | Fremdkasse im Buchwert | USD-Kasse zum Tageskurs 1,09673 | Unterschied |
     | --- | --- | --- | --- | --- | --- |
     | fundamental_a | 9.067,00 € → 10.173,17 $ (1,1220) | 9.854,75 $ / 8.868,06 € (1,1113) | 186,31 € | 277,44 € (304,27 $) | +91,13 € (0,92 % des Buchwerts) |
     | fundamental_b | 7.831,00 € → 8.786,38 $ (1,1220) | 8.038,32 $ / 7.219,71 € (1,1134) | 600,51 € | 671,02 € | +70,51 € (0,71 % des Buchwerts) |
     Zerlegung fundamental_a: rund 84,8 € aus der Bewertung der Käufe zu 1,1113 statt zum Tauschkurs 1,1220
     (9.854,75 $ / 1,1220 = 8.783,21 €), rund 6,3 € aus der Kursänderung der Restkasse seit dem Tausch, Rest Gebühren
     und Zinsen. Der gespeicherte Buchwert liegt also um diese Beträge unter dem Wert zum Tageskurs. Die übrigen Bücher
     haben keine Fremdwährungskasse (Unterschied 0,00 €).
   - **Entscheidung Jakob 25.11.2026:**
     - Buchwert = Σ Positionen zum Tageskurs (USD-Titel / EURUSD des Laufs) + EUR-Kasse + Σ Fremdwährungskasse /
       Kurs des Laufs (`Journal.kasse_bewertet`). Die Beträge je Währung sind dieselben, die der Kassenabgleich gegen
       IBKR prüft; so bewertet auch der Backtest. Bücher ohne Fremdwährung behalten genau `Journal.kasse`.
     - Tabelle `buchwerte`: Spalte `kasse` in der neuen Konvention, neue Spalte `fx` mit dem Laufkurs (D4).
     - Historie korrigiert statt Bruch (D3): `tools/buchwert_korrektur_20261125.py`, Bericht
       `docs/berichte/2026-11-25_buchwert_fremdwaehrungskasse.md` mit Vorher/Nachher je Buch und Tag.
     - Risk-Manager und Fundamental-Sizing ziehen nach (D2, Schritt C, 25.11.2026): `kasse_frei` gesamt in EUR und
       `reserviert` mit `kasse_bewertet`; die Sizing-Basis (Kasse + Reserviert + Positionen) ist damit genau der Buchwert.
       Die zweite Prüfung beim Senden bekommt jetzt den Laufkurs (vorher ohne Kurs: ein Tausch unterwegs zählte 1:1).
       Probe-Vergleich 25.11.2026 (Journal-Kopie, alter gegen neuen Code): Vorschläge und Buchwerte aller Bücher gleich;
       an diesem Tag lief kein Fundamental-Sizing, die Rechnung ist per Test abgedeckt. Wirkung ab dem nächsten Sizing:
       Basis fundamental_a rund +91 €, fundamental_b rund +71 € (je knapp 1 %).
     - Risiko-Übersicht: Zeile „Unterschied USD-Kasse“ bleibt als Kontrollzeile, erwartet 0,00 € (D5).
     - **Einstand und Steuer (D1):** Der Einstand einer USD-Aktie bleibt der Kurs des Anschaffungstags (`preis_eur`,
       § 20 Abs. 4 S. 1 EStG: Anschaffungskosten zum Devisenkurs im Zeitpunkt der Anschaffung). Der Unterschied zum
       Tauschkurs ist ein Währungsergebnis der USD-Tranchen (§ 23 Abs. 1 S. 1 Nr. 2 EStG, FIFO der Fremdwährungsbeträge);
       es wird mit dem Steuerbericht (Roadmap Punkt 9) aus dem Journal ausgewertet, ohne neue Speicherung.
       **Vor Echtgeld steuerlich prüfen** (Lesart Claude, auch Sonderfälle wie Zinsen auf USD-Guthaben).
2. **Kurse je Buch statt gemeinsamem Verzeichnis?** Die Fundamental-Bücher bewerten auf zwei Wegen: ohne Bewertungsbedarf
   mit dem Schluss aus `kurse_laden` (`kurse_usd`), mit Bewertungsbedarf mit `schluss_usd` aus der Fundamental-Bewertung
   (`preise`). Beide schreiben in das gemeinsame `Laufergebnis.kurse_eur`; ein Titel in beiden Büchern kann so den Kurs des
   anderen Wegs überschreiben.
   - **Nachmessung 24.11.2026 (nur gelesen):** fundamental_b lief über `preise` (Vorschlag P), fundamental_a ohne
     Vorschlag. Beide gespeicherten Buchwerte lassen sich mit dem Schluss vom 24.11. aus dem Betriebs-Kurs-Cache und
     EURUSD 1,09673 (Cache, 24.11.) auf den Cent nachrechnen (fundamental_a 9.900,07 €, fundamental_b 9.869,66 €,
     Differenz je 0,00 €). Die fünf gemeinsamen Titel BBY (5/5 Stück), DPZ (1/1), DVA (2/2), LVS (13/13) und NEM (4/4)
     hatten in beiden Büchern denselben Kurs. Wirkung an diesem Tag: keine.
   - Möglich bleibt eine Abweichung, wenn Yahoo einen Schluss zwischen dem Laden für die Bewertung und dem späteren
     `kurse_laden` korrigiert (Beispiel MDLZ, 18.11.2026). Die Risiko-Übersicht meldet dann die Abweichung zum Buchwert.

## Briefing-Übernahme (Jakob 30.11.2026)

`tools/briefing_uebernehmen.py` kopiert das Briefing-Archiv aus Google Drive nach `daten/briefings/`, prüft alle Dateien und
meldet Lücken (Schema und Regeln: `docs/BOT_ANHANG.md`). Die Quelle wird nur gelesen, nie beschrieben.

- **Doppelte item_keys** (gleicher Schlüssel im selben Block) werden nur in der Kopie eindeutig gemacht: Das erste
  Vorkommen behält den Schlüssel, weitere heißen `-d1`, `-d2` … in Reihenfolge des Auftretens, der ursprüngliche Schlüssel
  steht im Feld `item_key_original`. Dubletten in verschiedenen Blöcken bleiben. Dateien mit Fehlern (zum Beispiel
  2026-11-19) und Dateien ohne Dubletten bleiben byteidentisch zu Drive; das Format (eingerückt oder kompakt) bleibt.
  Der Vergleich Quelle gegen Ablage läuft über die umgewandelte Quelle, ein zweiter Lauf ändert deshalb nichts. Alte Kopien
  werden beim nächsten Lauf einmal „nachgezogen“ (ohne Warnung „geändert“, `erstellt_um` bleibt gleich).
- **Quittierte Dateien:** Bekannte ungültige Dateien stehen in `config/briefing.yaml` unter `quittiert` (Datei, Grund,
  Datum). Sie bleiben ungültig, erscheinen als QUITTIERT und lösen weder Code 1 noch eine Tageslauf-Zeile aus. Code 1 gibt es
  nur bei nicht quittierten ungültigen oder nicht lesbaren Dateien. Eintrag heute: `2026-11-19.json` (altes item_key-Format
  vor der Prompt-Verschärfung, quittiert 30.11.2026, Jakob).
- **Aufgabe:** Windows-Aufgabe „TradingBot Briefing-Übernahme“, täglich 22:00 (der Export landet gegen 21:41 in Drive), verpasster
  Start wird nachgeholt (`StartWhenAvailable`), auch im Akkubetrieb, `pythonw`, Zeitlimit 30 Minuten.
  - Einrichten (einmal, normaler Benutzer): `powershell -ExecutionPolicy Bypass -File toolsriefing_uebernahme_einrichten.ps1`.
  - Entfernen: `Unregister-ScheduledTask -TaskName "TradingBot Briefing-Übernahme" -Confirm:$false`.
  - Von Hand mit Ausgabe im Fenster: `.venv\Scripts\python toolsriefing_uebernehmen.py`; `--ohne-kopie` prüft nur die Ablage.
- **Log:** `datenetriebriefing_uebernahme.log` (Option `--protokoll`, je Lauf Kopfzeile und „Ausgang n“). Ausgang: 0 in
  Ordnung (Lücken allein ändern ihn nicht), 1 nicht quittierte ungültige oder nicht lesbare Datei, 2 Quelle nicht erreichbar
  (ein erneuter Versuch nach 5 s), 3 unerwarteter Fehler (Traceback im Log). Kein Healthchecks-Ping.
- **Keine Laufsperre:** Die Übernahme schreibt nur nach `daten/briefings` (atomar über `.tmp` und `os.replace`), nie ins
  Journal oder in den Betriebs-Cache, und nichts im Tageslauf liest dort Inhalte außer der Meldezeile unten. Die
  SEC-Aktualisierung braucht die Sperre wegen ihrer Schreibzugriffe auf den Cache, hier entfällt der Grund.
- **Zeile im Tageslauf** (`betrieb/briefingstand.py`, Kurzfassung/Telegram, nur Meldung, nie Sofortmeldung oder Stopp, auch
  im Protokoll): Das neueste Briefing in `daten/briefings` (Datum aus dem Dateinamen) ist mehr als 2 Kalendertage älter als der
  Tag des Laufs (`meldung_max_alter_tage` in `config/briefing.yaml`), der Ordner fehlt oder ist leer, oder eine ungültige,
  nicht quittierte Datei liegt dort („Briefing-Archiv: 2026-12-03.json ungültig“). Ist alles in Ordnung, entsteht keine Zeile.

## Prognose-Schnappschuss (Prognose-Engine Schritt S, Jakob 15.12.2026)

Regeln in `docs/PROGNOSE.md`, Abschnitt 2.9. Kurz für den Abend:

- Am ersten NYSE-Handelstag jedes Monats ab 04.01.2027 legt der Tageslauf die Eingänge der Prognose-Engine unveränderlich
  unter `daten/betrieb/prognose/eingaenge/<stichtag>/` ab. Fenster: vom NYSE-Schluss am Stichtag (22:00 Uhr) bis zum
  NYSE-Schluss am nächsten Handelstag. Für den 04.01.2027 also Tageslauf am 04.01. nach 22:00 Uhr oder am 05.01. vor
  22:00 Uhr.
- Kurzfassung: „Prognose-Schnappschuss TT.MM.JJJJ (regulär|nachgeholt): …“. Bei einem Fehler Sofortmeldung; ein weiterer
  Tageslauf im Fenster holt nach. Nach dem Fenster Sofortmeldung „entfallen“, nichts wird nachgebaut.
- An Nicht-Quartalsmonaten rechnet der Schritt die Fundamental-Bewertung selbst (einige Minuten Laufzeit).
- Probe: `.venv\Scripts\python tools\tageslauf.py --kopie --ohne-fenster --schnappschuss-simulieren` (Ablage nur in der
  Schicht unter `daten/betrieb/probe/`).

## Quartals-Review (Festlegungen, eingefroren am 15.12.2026, Jakob)

**Eingefroren.** Inhalt, Kennzahlen, Formeln, Quellen, Benchmarks, Referenzläufe, Abschneideregel, Auslöser und Ausgabe
stehen fest, bevor das erste Review gerechnet wird. Änderungen nur mit Jakobs Zustimmung, als datierter Nachtrag unter
diesem Abschnitt; nichts wird nach Sicht eines Ergebnisses angepasst. Code folgt (Sitzung 1: Kern mit Tests). Anlass:
`docs/ROADMAP.md`, Entwicklungsreihenfolge Punkt 5. Das Review **urteilt nicht**: keine Ampeln, keine Schwellen, keine
Wirkung auf Vorschläge, Freigaben, Risk-Manager oder Journal.

### Q1. Zeitraum, Abschneideregel und Auslöser

- **Quartal:** Kalenderquartal. **Zeitraum je Buch:** vom späteren von Quartalsbeginn und Messbeginn (`buecher.messbeginn`)
  bis zum **Stichtag S** = letzter Tag ≤ Quartalsende mit Buchwert des Buchs (`buchwerte`). Liegt der Messbeginn im
  Quartal, heißt es **Rumpfquartal** (Q4/2026: alle Bücher). Für Q4/2026 ist S voraussichtlich der 30.12.2026 (Xetra am
  31.12. geschlossen); fehlt der Buchwert am letzten Xetra-Handelstag, nennt das Review den tatsächlichen S.
- **Abschneideregel:** Es zählt nur, was wirtschaftlich bis zum Quartalsende geschah. Maßgeblicher Tag: Ausführung →
  Ausführungstag (`ausfuehrungen.zeit`), Tausch → `tausche.zeit`, Kassenbuchung → Zahltag (`zahltag`, sonst `gebucht`),
  Kapitalmaßnahme → `tag`, Ereignis → `zeit`, Risiko-Übersicht → `tag`. Flex-Belege mit Tag im Quartal, die erst nach
  dem Quartalsende gebucht wurden, zählen mit und werden als „nach Quartalsende gebucht“ markiert; noch offene
  Vormerkungen (Dividende, Zinsen) stehen als „offen“ und gehen nicht in die Summen ein. Das Rebalancing am
  Quartalsstichtag des Folgequartals und der Prognose-Schnappschuss liegen damit außerhalb.
- **Rebalancing-Lauf:** der echte Tageslauf, in dem die Fundamental-Bücher den Quartalsstichtag des Folgequartals (erster
  NYSE-Handelstag des Quartals) verarbeiten.
- **Auslöser:** der erste echte Tageslauf (Betriebsmodus, nicht Probe, nicht gestoppt) an einem **späteren Kalendertag
  als der Rebalancing-Lauf**, solange für das Quartal noch kein Review abgelegt ist. Für Q4/2026: Rebalancing-Lauf
  04.01.2027, Review am 05.01.2027. Fällt ein Lauf aus oder wird er gestoppt, holt der nächste echte Lauf nach.
- **Stelle im Tageslauf:** letzter Schritt, nach Risiko-Übersicht und Journal-Sicherung; nur lesend, in `try/except`;
  ein Fehler ergibt nur eine Meldungszeile, Lauf und Sicherung bleiben unberührt. Ziel unter 10 s (eigener Abschnitt
  in der Zeitmessung). Keine Netzabrufe, kein Gateway, kein Flex-Abruf.
- **Werkzeug** `tools/quartalsreview.py --quartal 2026q4`: Nachholen oder Neuerzeugen aus denselben Quellen; überschreibt
  nie, eine neue Fassung heißt `review.v2.md` usw. mit Grund im Manifest.

### Q2. Kennzahlen je Buch (Formeln)

Alle Beträge in EUR. V_t = Buchwert am Tag t (`buchwerte.wert`), E_t = Einzahlung am Tag t (Startkapital am Messbeginn;
weitere, sobald das Journal sie führt), A_t = Auszahlung. Dividenden, Zinsen und Ersatzzahlungen sind Erträge im Buch,
keine Zuflüsse. Alles **vor Steuern** (Paper Trading führt keine Steuer).

| Kennzahl | Definition |
| --- | --- |
| TWR Zeitraum und seit Messbeginn | r_t = (V_t + A_t − E_t) / V_{t−1} − 1 über aufeinanderfolgende Tage mit Buchwert (Lücken durch ausgefallene Läufe werden überbrückt, ein r über die Lücke), Index = Π(1 + r_t); Startwert am Messbeginn = Startkapital, sonst V am Stichtag des Vorquartals. Rechenweg `kennzahlen.performance.zeitgewichtete_rendite` wie `betrieb/ansicht.rendite_seit_messbeginn`. Nicht annualisiert. |
| Benchmark-TWR, Differenz | TWR des Benchmarks (Q3) mit denselben E_t; Differenz = TWR Buch − TWR Benchmark in Prozentpunkten. |
| Mittlerer Buchwert V̄ | arithmetisches Mittel der V_t an den Tagen mit Buchwert im Zeitraum. |
| Kosten | Σ `ausfuehrungen.gebuehr_eur` + Σ `tausche.gebuehr_eur` + Σ Quellensteuer (`kassenbuchungen`), je einzeln und gesamt, in EUR und in % von V̄. Angenommene, noch nicht mit Flex abgeglichene Gebühren werden gezählt und genannt. |
| Umschlag | min(Σ Käufe, Σ Verkäufe) / V̄, Kurswert ohne Gebühren (Stück × `preis_eur`); Definition der Portfolio Turnover Rate nach SEC Form N-1A, Item 13 (dort Monatsmittel, hier Tagesmittel). Der Erstaufbau und Einzahlungen erhöhen den Umschlag so nicht. Dazu Σ Käufe, Σ Verkäufe und Zahl der Ausführungen getrennt. |
| Orders | Vorschläge je Status (`vorschlaege.status`: ausgeführt, verfallen, abgelaufen, abgelehnt, Veto, ersetzt); Verfallquote = verfallen / (ausgeführt + verfallen). |
| Maximaler Drawdown | min_t (Index_t / max_{s ≤ t} Index_s − 1) des TWR-Index im Zeitraum (`kennzahlen.performance.max_drawdown`). |
| Volatilität | Standardabweichung der r_t × √252, nur ab 60 Tagesrenditen im Zeitraum, sonst „zu kurz“. |
| VaR-Kontrolle | Zahl der Tage mit Verlust über dem VaR(1 Tag, 99 %) des Vortags und Zahl der ausgeschlossenen Tage, aus `risiko/uebersicht.parquet` (`kontrolle_*`). |
| Klumpen am Stichtag | größte Position und Anteile je Dimension am Tag S aus `risiko/uebersicht.parquet`; Stress am Tag S aus `stress.parquet`. |
| Limits | Satellite-Limits (−10 % Monat, −20 % vom Höchststand): Ereignisse `haette_gesperrt` und `buchstopp` im Zeitraum. |

### Q3. Benchmarks je Buch

| Buch | Benchmark | Rechenweg |
| --- | --- | --- |
| real, regime | SPYI.DE (MSCI ACWI IMI) | wie `ansicht.rendite_spyi`: Kauf zum Schluss am Messbeginn, jede Einzahlung kauft zum Schluss ihres Tages, Bruchstücke, ohne Kosten. |
| fundamental_a, fundamental_b | SPYI.DE und IUSA.DE (S&P 500 in EUR), je eigene Zeile | wie oben; IUSA ist ausschüttend: Ausschüttung (`dividende` im Betriebs-Kurscache) wird zum Schluss des Ex-Tags wieder angelegt, ohne Quellensteuer. Der Vergleich mit dem S&P 500 ohne Finanzwerte entfällt im Betrieb (keine Reihe im Betriebs-Cache). |
| crossover, momentum | Buy-and-Hold-Zwilling der 11 ETFs aus `config/technik.yaml` | gleiche Einzahlungen, Start zum Schluss am Messbeginn mit gleichen Gewichten, Rebalancing auf gleiche Gewichte zum Schluss des ersten Xetra-Handelstags jedes Quartals, Bruchstücke, Gebühr je Kauf und Verkauf nach dem Kostenmodell des Betriebs (`tageslauf.modellgebuehr_eur`), Ausschüttungen in die Kasse und beim nächsten Rebalancing angelegt (Lehre aus Phase 2: Technik am Zwilling). |

Kurse nur aus dem Betriebs-Kurscache (`daten/betrieb/cache/kurse`). Fehlt ein Kurs, steht „fehlt (Grund)“; nichts wird
geschätzt oder nachgeladen.

### Q4. Abweichungen zum Backtest (nur ausweisen, Jakob 15.12.2026)

- **Zählung je Art im Zeitraum:** verpasste Ausstiege (`ausstieg_verpasst`), Tagesorder über Limit
  (`tagesorder_ueber_limit`), gebuchte Abspaltungen (`kapitalmassnahmen`, Art `abspaltung`), verfallene Orders,
  Ausführungen außerhalb Xetra (`ausfuehrungen.boerse`), Ausführungspreis gegen Eröffnung des Ausführungstags in
  Basispunkten (Mittel und Median, Käufe und Verkäufe getrennt, Handelswährung; ohne Eröffnung im Cache gezählt als
  „ohne Vergleich“). Bezug: Tabelle „Abweichungen zum Backtest“ oben.
- **Einordnung gegen den Referenzlauf:** Für TWR-Differenz zum Benchmark, Umschlag und Kostenquote das Perzentil des
  Ist-Werts (Anteil der Backtest-Fenster mit Wert ≤ Ist). Fenster: alle Kalenderquartale im gewerteten Zeitraum des
  Laufs; im Rumpfquartal Fenster gleicher Länge in Xetra-Handelstagen, je ab dem ersten Handelstag jedes Quartals.
  Gleiche Formeln wie Q2, aus `werte.csv` bzw. `wertreihen.csv` und `trades.csv` des Laufs.
- **Keine Ampel, keine Schwelle.** Die Schwelle für Go-Live-Kriterium 5 („starke Abweichung“) wird getrennt vor dem
  Review Q2/2027 festgelegt.
- **Referenzläufe** (fest, Entwicklungsdaten bis 31.12.2024; das Review liest nur deren abgelegte Dateien, startet nie
  einen Backtest und berührt den Tresor nicht):

| Buch | Referenzlauf (`daten/backtests/`) | Benchmark im Lauf | Hinweis |
| --- | --- | --- | --- |
| real | `20261116T100519_phase2_gesamtdepot` (`werte_realbuch.csv`) | SPYI.DE aus dem Entwicklungs-Kurscache, Tresor-begrenzt | 500 €, ganze Stücke |
| fundamental_a | `20261202T105807_fundamental_schatten_c3` (`wertreihen.csv`, Spalte „Schattenportfolio nach Kosten, vor Steuern“) | Spalten „MSCI ACWI IMI (SPYI.DE)“ und „S&P 500 (SXR8.DE)“ | Lauf hat SXR8 (thesaurierend) statt IUSA |
| fundamental_b | **keiner** | – | keine Variante „nur Qualität“ auf 2016–2024 (`docs/FUNDAMENTAL.md`, Entscheidung 3); nur Zählung |
| crossover | `20261116T111112_technik_crossover` | `20261116T111254_technik_buy_and_hold` | Lauf mit 1.250 €, Betrieb 10.000 €: Kostenquote nur bedingt vergleichbar (Mindestgebühr) |
| momentum | `20261116T111139_technik_momentum` | `20261116T111254_technik_buy_and_hold` | wie crossover |
| regime | `20261116T100449_regime_V1` (`regime_V1/werte.csv`) | `benchmark_regime_V1` desselben Laufs | – |

### Q5. Über alle Bücher

- Übersicht Buch × Kennzahl (Q2 bis Q4), Sicht Core/Satellite nach `docs/RISIKO_UEBERSICHT.md`, Abschnitt 2.
- **Stand der Go-Live-Kriterien** (nur Zahlen, kein Urteil): 1 Monate Paper Trading seit Messbeginn real; 3 Limits
  (Ereignisse aus Q2); 4 TWR crossover und momentum gegen real seit Messbeginn, nach Kosten, **vor Steuern** (Steuer
  fehlt im Paper Trading, ausdrücklich vermerkt); 5 Perzentile aus Q4.
- **Betriebsqualität:** Xetra-Handelstage im Quartal, davon mit Buchwert des Buchs real; gestoppte Läufe und Buchstopps;
  Sofortmeldungen (Ereignis `benachrichtigung`); offene Vormerkungen am Stichtag.

### Q6. Datenquellen (je Wert eine maßgebliche Quelle)

| Wert | Quelle |
| --- | --- |
| Buchwert, Kasse | `journal.sqlite`, Tabelle `buchwerte` |
| Messbeginn, Startkapital | `buecher` |
| Einzahlungen, Dividenden, Ersatzzahlungen, Quellensteuer, Zinsen | `kassenbuchungen` (Flex-belegt) |
| Käufe, Verkäufe, Gebühren, Handelsplatz | `ausfuehrungen` (Gebühren mit Flex abgeglichen, angenommene markiert) |
| Kosten Währungstausch | `tausche` |
| Orders je Status | `vorschlaege` |
| Abspaltungen und andere Kapitalmaßnahmen | `kapitalmassnahmen` |
| Ereignisse (Abweichungen, Limits, Stopps, Meldungen) | `ereignisse` |
| VaR-Kontrolle, Klumpen, Stress | `daten/betrieb/risiko/uebersicht.parquet`, `stress.parquet` |
| Kurse für Benchmarks und Eröffnungen | `daten/betrieb/cache/kurse` |
| Backtest-Einordnung | Referenzläufe aus Q4 |

### Q7. Ausgabe

- **Ablage** nur im Betriebsbereich (nicht in Git, nicht in `docs/berichte/`; Jakob 15.12.2026):
  `daten/betrieb/review/<JJJJ>q<N>/` mit `review.md` (lesbar, Abschnitte Q2 bis Q5), `kennzahlen.csv` (Spalten buch,
  kennzahl, wert, einheit, quelle, hinweis) und `manifest.json` (Quartal, Zeitraum und S je Buch, Erstellungszeit,
  Git-Stand, SHA-256 aller gelesenen Dateien, Referenzläufe, Fassung und Grund). Unveränderlich; Backtest- und
  Auswertungswerkzeuge lesen den Bereich nicht. In der Probe nur über `schreibpfad` in die Schicht.
- **Kurzfassung und Telegram,** eine Zeile: „Quartals-Review Q4/2026 (Rumpf ab 03.11.): real +x,x % (SPYI +y,y %);
  n Abweichungen; daten/betrieb/review/2026q4/review.md“. Bei Fehler: „Quartals-Review Q4/2026 nicht erstellt: <Grund>;
  nächster echter Lauf versucht erneut“.
- **Prüfung** (Umsetzung): Tests mit künstlichem Journal (TWR mit Einzahlung und Lücke, Abschneideregel, Umschlag,
  „fehlt“ statt Schätzung, Ausnahme ohne Wirkung auf den Lauf, Betriebsdateien unverändert); Handrechnung Buch real (TWR,
  SPYI) durch Jakob; Probe `tools/tageslauf.py --kopie --ohne-fenster --quartalsende-simulieren <tag>` nur in der Schicht.
- **Tresor:** Das Review enthält Wertentwicklung aus dem Zeitraum ab 2025; Eintrag der Kategorie in
  `docs/TRESOR_BEKANNT.md` (Nr. 27).

### Nachtrag 16.12.2026 (Jakob, nach Sitzung 1, vor dem ersten Review)

Entscheidungen zu Punkten, die Q1 bis Q7 offenließen; sie gelten vor dem ersten gerechneten Review (05.01.2027) und
ändern Q1 bis Q7 nur, wo hier genannt.

1. **Ein Schnitt für alles am Stichtag S** (ändert die Abschneideregel in Q1): TWR, Kosten, Umschlag, Orders, Ereignisse
   (Limits, Abweichungen, Stopps, Meldungen) und VaR-Kontrolle zählen bis einschließlich S. Alles danach gehört ins
   nächste Quartal; dessen Flüsse beginnen am Tag nach dem S des Vorquartals (Rumpfquartal: am Messbeginn). Flex-Belege
   mit Tag bis S, die erst nach dem Quartalsende gebucht wurden, zählen weiter mit und bleiben markiert. Betriebsqualität
   (Q5) über den Flusszeitraum des Buchs real.
2. **Zuordnung:** Orders und Verfallquote nach Signaltag (`vorschlaege.signaltag`), mit dem Status zum Zeitpunkt des
   Reviews; Kosten nach Ausführungstag.
3. **Benchmark-Kurse** (ändert „Fehlt ein Kurs …“ in Q3): letzter Schlusskurs an der eigenen Börse bis einschließlich des
   benötigten Tags, wie die Bewertung der Xetra-Positionen im Buchwert. Grund: S kann der 31.12. sein (NYSE offen, Xetra
   geschlossen). Der verwendete Tag je Benchmark und Tag steht im Manifest (`benchmark_kurstage`) und im Hinweis der
   Kennzahl. „fehlt (Grund)“ nur, wenn es bis zu diesem Tag gar keinen Kurs gibt. Gilt auch für den Zwilling (im Manifest
   der früheste verwendete Schlusstag der ETFs) und für SPYI im Referenzlauf real.
4. **Zwilling-Gebühren wie umgesetzt:** Gebühr aus dem Anteil des jeweiligen ETF bezahlt, berechnet auf den gehandelten
   Betrag (Fixpunkt Ziel_i = (V − Σ Gebühr_j) / n, fünf Durchgänge); Startwert am Messbeginn = Startkapital vor Gebühren,
   wie beim Buch.
5. **Referenz fundamental_a** (ändert die Tabelle der Referenzläufe in Q4): Trades aus `trades_vor_steuern.csv` des Laufs
   `20261202T105807_fundamental_schatten_c3` statt `fundamental_schatten_c3/trades.csv`, passend zur Wertreihe „vor Steuern“.

Weitere Festlegung aus der Umsetzung (Sitzung 1, ohne Widerspruch): In der Einordnung zählen nur Quartale, deren erster
Xetra-Handelstag im gewerteten Zeitraum des Laufs liegt und deren letzter Xetra-Handelstag nicht nach dessen Ende liegt
(regime_V1 beginnt am 31.10.2012, Q4/2012 entfällt; Läufe bis 30.12.2024 behalten Q4/2024).

### Nachtrag 21.12.2026 (Jakob, 2): Ungeprüfte Abspaltungen zur Bestätigung

Am Ende des Reviews steht der Abschnitt „Zur Bestätigung durch Jakob (nicht gewertet)“, wenn es ihn braucht. Er listet
die offenen ungeprüften Abspaltungen aus `daten/betrieb/prognose/abspaltungen_ungeprueft.jsonl` (PROGNOSE.md, Nachtrag
21.12.2026 (5) mit Zusatz). Er ändert keine Kennzahl, keine Übersicht und kein Kriterium. Bestätigen heißt: den Eintrag
in `config/prognose_vorwaerts.yaml` übernehmen und committen; der nächste Tageslauf vermerkt ihn in der Datendatei als
„übernommen“.

### Nachtrag 21.12.2026 (Jakob): Gleichgewichtung des Universums als Information (Q3)

Zusatz zum eingefrorenen Abschnitt, vor dem ersten Review. Kennzahlen (Q2), Benchmarks und Differenzen (Q3),
Abweichungen (Q4), Übersicht (Q5) und Kriterien bleiben unverändert; die neue Zeile geht in keine Differenz, keine
Übersicht und kein Kriterium ein.

- **Nur für `fundamental_a` und `fundamental_b`:** zusätzliche Zeile `info_gleichgewichtung` im Abschnitt Q2/Q3:
  Rendite der Gleichgewichtung des **ungefilterten** Betriebsuniversums (Entscheidung c), nicht annualisiert.
- **Universum:** alle Titel der Bewertungstabelle (`bewertung.parquet`, mit Symbol, vor Piotroski-, Altman- und
  Beneish-Filter; S&P 500 des Betriebsstands ohne Finanzwerte) aus dem Prognose-Schnappschuss des ersten
  Quartals-Stichtags im Quartal (`daten/betrieb/prognose/eingaenge/`, Prüfsummen geprüft). Gibt es ihn nicht (Q4/2026,
  Schnappschüsse erst ab 04.01.2027), steht „fehlt (kein Schnappschuss)“.
- **Rechenweg:** gleiche Gewichte zum Schluss am Anfang des Zeitraums des Buchs (derselbe Tag wie bei den Benchmarks),
  danach Kauf und Halten bis zum Stichtag S, ohne Kosten, Dividenden zum Schluss des Ex-Tags wieder angelegt, ohne
  Quellensteuer, in EUR (Schluss EURUSD=X am jeweiligen Tag). Je Titel der letzte Schluss bis einschließlich des Tags.
  R = Mittel_i [TRI_i(S) / TRI_i(A) · FX(A) / FX(S)] − 1. Ohne Einzahlungsgewichtung (reine Marktgröße).
- **Kurse** nur aus dem Betriebs-Kurscache. Ein Titel ohne Kurs am Anfang oder mit letztem Kurs vor S wird ausgelassen
  und in der Zeile gezählt; nichts wird geschätzt oder nachgeladen.

### Nachtrag 22.12.2026 (Jakob): Ausführung und Whipsaw als Information

Zusatz vor dem ersten Review (Plan und Entscheidungen (c), (d) freigegeben von Jakob 22.12.2026). Reine Messung: keine
Regeländerung, keine Ampel, keine Schwelle; Kennzahlen (Q2), Benchmarks (Q3), Abweichungen und Perzentile (Q4), Übersicht
und Kriterien (Q5) bleiben unverändert, die neuen Zeilen gehen in kein Kriterium ein. Neuer Abschnitt im Review
„Ausführung und Whipsaw (nur Information)“, Zeilen auch in `kennzahlen.csv`. Festgelegt vor der ersten Auswertung; die
Festlegungen werden nach Sicht eines Ergebnisses nicht geändert.

**Quellen:** Journal (`ausfuehrungen` mit den aus Flex abgeglichenen Gebühren, `vorschlaege`), Betriebs-Kurscache
(Eröffnung, Tief, Schluss), Trades der Referenzläufe aus Q4. Kein Flex-Abruf, kein Gateway, kein Netz.

**Orders:** Teilausführungen derselben Order (`order_ref`) am selben Tag werden zu einer Order zusammengefasst
(Stückzahl, mittlerer Preis nach Stück, Gebühren summiert). Bestand je Buch und Titel aus den Ausführungen seit
Messbeginn. Beträge in Handelswährung (Satellite-ETFs: EUR), Gebühren in EUR (`gebuehr_eur`, angenommene gezählt).
Handelstage: Xetra für `.DE`, sonst NYSE (`betrieb/kalender.py`); Abstand = Zahl der Handelstage nach dem ersten und bis
einschließlich des zweiten Ausführungstags.

**W1 Whipsaw (Bücher crossover und momentum):** Ein Verkauf bringt den Bestand eines Titels auf 0 (Ausstieg), und der
nächste Kauf desselben Titels im selben Buch (Wiedereinstieg) folgt nach höchstens **N = 20 Handelstagen**. Zugeordnet
wird der Fall dem Tag des Wiedereinstiegs. Kosten je Fall, positiv = Nachteil:
- Gebühren beider Orders;
- implizite Kosten: Verkauf Stück · (Eröffnung − Preis), Kauf Stück · (Preis − Eröffnung), Eröffnung des
  Ausführungstags aus dem Kurscache;
- verpasste Rendite: Stück des Wiedereinstiegs · (Eröffnung Wiedereinstieg − Eröffnung Ausstieg);
- Summe auch in bp vom Kurswert des Wiedereinstiegs. Fehlt eine Eröffnung, wird die verpasste Rendite mit den
  Ausführungspreisen gerechnet (enthält dann die impliziten Kosten), und der Fall ist „ohne Eröffnung“ markiert.
  Dividenden zwischen Aus- und Einstieg werden nicht berücksichtigt.

**W2 Fehlausbruch (dieselben Bücher):** Ein Kauf eröffnet einen Titel aus Bestand 0 (Einstieg), und der Bestand ist nach
höchstens N = 20 Handelstagen wieder 0 (Ausstieg). Zugeordnet dem Tag des Ausstiegs. Gleiche Kostenrechnung über alle
Orders der Runde, mit **realisierter** statt verpasster Rendite: Σ Verkäufe Stück · Eröffnung − Σ Käufe Stück ·
Eröffnung; Kosten = Gebühren + implizite Kosten − realisierte Rendite, in bp vom Kurswert der Käufe.

**W3 Zählung und Vergleich:** je Art die Fälle im Zeitraum und seit Messbeginn, Fälle je 100 Ausstiege (W1) bzw. je
100 Einstiege (W2), Summen der Kostenbestandteile, mittlere Kosten in bp, Verteilung der Abstände (bis 5, 6–10, 11–20
Handelstage; dazu nur als Information die Wiedereinstiege nach 21–63 Tagen) und offene Beobachtungen (Ausstieg bzw.
Einstieg vor weniger als N Handelstagen bis S). Backtest-Erwartungswert: dieselben Regeln auf `trades.csv` der
Referenzläufe aus Q4 (Ausführung = `ausfuehrungspreis`, Eröffnung = `eroeffnung`, Gebühr = `gebuehr`): Fälle je 100
Ausstiege bzw. Einstiege, mittlere Kosten in bp, Perzentil der Fallzahl im Zeitraum unter den Fenstern aus Q4 (Rumpf:
gleiche Länge). Der Referenzlauf rechnet mit 1.250 € statt 10.000 €: Gebühren in bp sind nur bedingt vergleichbar. Bei
weniger als 10 Fällen seit Messbeginn steht beim Vergleich „zu wenige Fälle“.

**L1 Limits (alle Bücher, Käufe mit Limit, Zuordnung nach Signaltag wie Orders in Q2):**
- gesendet = Status ausgeführt, verfallen oder abgelehnt (mit Order-Nummer); nicht gesendet (abgelaufen) und noch
  unterwegs werden getrennt gezählt; Ausführungsquote = ausgeführt / gesendet;
- Abstand Limit zu Ausführung in bp: (Limit / Ausführungspreis − 1) · 10.000;
- genutzter Puffer in bp: (Ausführungspreis / Schluss des Signaltags − 1) · 10.000, verglichen mit dem Aufschlag von
  +2 % (letzter Schluss bis einschließlich Signaltag);
- Eröffnung über Limit: Anzahl gesendeter Käufe, deren Eröffnung am Ausführungstag (verfallen: erster Handelstag nach
  dem Signaltag) über dem Limit lag;
- verfallene Käufe: Tagestief und Schluss dieses Tages gegen das Limit in bp, je Order gelistet.

**L2 Slippage gegen Eröffnung:** wie Q4 (Käufe und Verkäufe getrennt), zusätzlich nach Gültigkeit getrennt: Tagesorder
(DAY, seit 03.12.2026) und Eröffnungsorder (vorher OPG). Zuordnung nach Ausführungstag.

**Wann:** ab dem Review Q4/2026 (05.01.2027) jedes Quartal, je Zeitraum und kumuliert seit Messbeginn, jeder Fall
einzeln gelistet. Der Vergleich mit dem Backtest steht jedes Quartal (mit dem Vermerk bei weniger als 10 Fällen); ein
statistischer Test frühestens nach vier Quartalen und nur nach Entscheidung von Jakob. Regeln wie Aufschlag, Limit oder
Haltedauer werden frühestens nach dem Review Q2/2027 und nur mit eigenem Plan besprochen.

### Nachtrag 22.12.2026 (Jakob): Einspruch-Protokoll, nur Information

Plan und Ergänzungen freigegeben von Jakob am 22.12.2026; festgelegt vor Code und Zahlen, danach nicht geändert.

**Zweck:** Jakob vermerkt, welche Vorschläge er mit echtem Geld abgelehnt hätte. Im Paper werden sie normal freigegeben.
Ein Einspruch wirkt auf nichts: nicht auf Vorschlag, Urteil, Freigabe, Order, Bestand, Journal oder die übrigen Kennzahlen.
Er heißt „Einspruch (nur Protokoll)“, weil „Veto“ den Risk-Manager bezeichnet.

**E1 Ablage:** `daten/betrieb/einsprueche.jsonl`, nur anhängend, jede Zeile mit SHA-256 aller Bytes davor. Das Journal wird
nicht berührt. Proben schreiben in die Probe-Schicht. Je Satz: Art (Einspruch, Rücknahme), Vorschlag, Buch, Titel, Richtung,
Stück, Signaltag, Grund, Freitext, Zeitstempel, Grenze. Ein neuer Einspruch zum selben Vorschlag ersetzt Grund und Text; für
die Rechtzeitigkeit zählt der erste nicht zurückgenommene.

**E2 Gründe:** Signal unplausibel; Kosten; Nachricht oder Ereignis; Datenfehler vermutet; Klumpen; Kein Verkauf im
Rücksetzer; Sonstiges (nur mit Freitext). Kein Knopf bei Veto und Devisentausch.

**E3 Zeitgrenze:** erste Börseneröffnung nach der Erstellung des Vorschlags (Xetra 09:00 Berlin für `.DE`, sonst NYSE 09:30
New York), oder die erste Ausführung, falls sie früher war. Ab der Grenze gilt ein Einspruch als „nachträglich“.
Rücknahme vor der Grenze: Der Einspruch zählt nicht. Rücknahme ab der Grenze: Er zählt weiter, die Rücknahme wird vermerkt.

**E4 Gruppen** je Buch und Richtung, nur ausgeführte Orders:
- **Einspruch:** rechtzeitig und nicht rechtzeitig zurückgenommen.
- **Ohne Einspruch:** alle übrigen mit Signaltag ab 22.12.2026 (Beginn des Protokolls).
- **Nachträglich:** eigene Gruppe, in keiner der beiden anderen und nicht im Unterschied. Die vier Altfälle vom 15.12.2026
  stehen nur hier, mit dem Vermerk „nachträglich, Ergebnis teils bekannt“.

Einsprüche zu nicht ausgeführten Vorschlägen werden nur gezählt.

**E5 Wert je Fall:** positiv = Der Einspruch hätte Geld gespart. S = Stück der Order, P₀ = ihr mittlerer Ausführungspreis.
- **Verkauf** (Halten gegen Verkaufen): S · (P₁ − P₀) + Gebühren. P₁ = Preis des nächsten Kaufs desselben Titels im selben Buch
  innerhalb von 20 Handelstagen, sonst Schlusskurs des 20. Handelstags. Gebühren: Verkauf, dazu Wiedereinstieg, wenn es einen gibt.
- **Kauf** (nicht kaufen): −S · (P₁ − P₀) + Gebühren. P₁ = Preis der Order, die den Bestand des Titels im Buch innerhalb von
  20 Handelstagen auf 0 bringt, sonst Schlusskurs des 20. Handelstags. Gebühren: Kauf, dazu Ausstieg, wenn es einen gibt.
- Ist die Gegenorder größer als S, zählt ihre Gebühr anteilig. Handelstage wie in W1.
- Fremdwährung: Kursbewegung mit dem Wechselkurs der Ausführung in Euro; Währungsbewegung und Dividenden zählen nicht.
- Basispunkte vom Kurswert S · P₀.
- **Abgleich mit W1 und W2:** Ist der Verkauf der Ausstieg eines Whipsaw-Falls oder der Kauf der einzige Kauf eines
  Fehlausbruchs, werden dessen Kosten in Euro und Basispunkten übernommen (gleiches Vorzeichen) und der Fall ist
  gekennzeichnet. Die Summen werden nie zusammengezählt.
- **Offen:** kein Gegenstück und weniger als 20 Handelstage bis S; nur gezählt. Fehlt der Schlusskurs oder gab es im
  Zeitraum einen Split, ist der Fall „nicht bewertbar“ und wird gezählt.

**E6 Ausgabe:** Abschnitt „Einspruch (nur Protokoll)“ im Quartals-Review, je Zeitraum und seit Beginn, Zuordnung nach dem Tag,
an dem der Fall endet. Je Gruppe: Fallzahl, Summe in Euro, Mittel in Basispunkten. **Unterschied** = Mittel „Einspruch“ minus Mittel
„ohne Einspruch“ in Basispunkten (jeder Fall gleich gewichtet), mit beiden Fallzahlen. Positiv heißt: Die Auswahl war besser
als ein Einspruch gegen alles. Unter 10 Fällen in einer der Gruppen steht „zu wenige Fälle“ dabei. Jeder Einspruch wird
einzeln mit Grund gelistet. Kein Test, keine Schwelle, keine Regeländerung daraus ohne eigenen Plan. Ohne einen einzigen
Einspruch gibt es nur den Satz „keine Einsprüche“ und keine Kennzahlen.

**Bedienung:** Reiter „Vorschläge“, Zeile anklicken, im grauen Feld rechts Grund wählen, „Einspruch (nur Protokoll)“. Danach
normal freigeben. Nachträge und Liste per Konsole: `tools/einspruch_nachtragen.py`. Code: `betrieb/einspruch.py`. Die Datei
wird seit 22.12.2026 bei jeder Journal-Sicherung mitgesichert (gleicher Name, Endung `_einsprueche.jsonl`, nach dem Kopieren
geprüft); ein Fehler steht im Ereignis „sicherung“ und hält nichts auf.

## Prognose-Vorwärtsprotokoll im Tageslauf (Nachtrag 21.12.2026, Jakob)

Festlegungen in `docs/PROGNOSE.md`, Nachtrag 21.12.2026 (2), V1 und V2.

- **Schritt:** direkt nach dem Prognose-Schnappschuss (Schritt S), auch an Tagen ohne Schnappschuss. Er rechnet die
  Prognose für jeden Schnappschuss, zu dem noch keine abgelegt ist, und die Labels aller Stichtage, deren e' erreicht ist
  (`betrieb/prognose_vorwaerts.py`, Ablage `daten/betrieb/prognose/vorwaerts/`).
- **Fehlertolerant:** Der Schritt wirft nie. Ein Fehler steht als Sofortmeldung (Telegram) und in den Meldungen des
  Laufs; Schnappschuss, Vorschläge, Freigaben und Senden laufen weiter. Der nächste Tageslauf versucht es erneut.
- **Meldung:** Erfolg eine Zeile in der Kurzfassung (Stichtag, Titel, Labels, kein Label je Grund). Vor dem Januar 2030
  nur Zählungen, keine Kennzahlen (PROGNOSE.md V2).
- **Manuell:** `tools/prognose_vorwaerts.py` (gleiche Funktion, Betriebsmodus), `--probe` nur in der Probe-Schicht.
- **Abspaltung im Labelzeitraum (G2, Nachtrag 21.12.2026 (3) in PROGNOSE.md):** Bestätigte Abspaltungen stehen in
  `config/prognose_vorwaerts.yaml` unter `abspaltungen` (Eintrag erst nach Jakobs Prüfung, z. B. nach einer S6-Meldung
  „ohne Yahoo-Ereignis“). Betroffene Labels haben `faktor_roh` und `faktor` (um den Tochterwert ergänzt, maßgeblich) und
  die Markierung `abspaltung`; die Meldung nennt „Abspaltung im Horizont markiert n (ergänzt m)“.

## Fehlende Schlusskurse (Jakob 22.12.2026)

Anlass: Yahoo lieferte für SPYI und die 11 Technik-ETFs am 21.12.2026 keinen Schluss; auch der 18.12. verschwand
nachträglich aus der Antwort. Code: `betrieb/kursluecken.py`, `daten/kurse.py`. Bericht:
`docs/berichte/2026-12-22_kursluecken.md`.

**Grundsatz:** Kein Kurs wird geschätzt oder ersetzt. NaN oder ≤ 0 gilt als fehlend, wird nie als Kurs gespeichert und
überschreibt nie einen gültigen Wert. Eröffnung, Hoch und Tief eines solchen Tags bleiben als Vermerk in den
Cache-Metadaten (`ohne_schluss`), aber nur, wenn sie vor der nächsten Eröffnung der Börse abgerufen wurden (siehe unten). Im Betrieb werden Lücken ab 01.12.2026 (`config/daten.yaml`, `kurse.luecken_ab`) per
Handelskalender erkannt und bei jedem Lauf neu abgerufen.

**Letzter Schluss fehlt:** Nur die betroffenen Bücher machen keine Vorschläge und bekommen keinen neuen Buchwert.

| Fehlt | Pausiert |
| --- | --- |
| SPYI.DE | real, regime |
| ein ETF des Technik-Universums | crossover, momentum |
| Aktie im Bestand oder in der Auswahl | das jeweilige Fundamental-Buch, auch an Tagen ohne Bewertung |
| EURUSD | fundamental_a, fundamental_b und jedes Buch mit USD-Kasse |

An Tagen ohne Bewertung sperrt bei den Fundamental-Büchern nur ein fehlender Schluss, nicht der 15-%-Sprung: Ein echter
Kurssprung sperrt den Buchwert nicht. **Nachtrag (Jakob 22.12.2026):** Ein Tagessprung über 15 % ohne Kapitalmaßnahme (kein
Split, keine Ausschüttung an diesem Tag) steht je gehaltenem Titel als Hinweis im Tagesbericht („fundamental_a: Hinweis …,
nichts gesperrt“), ohne Sofortmeldung. Geprüft wird nur der letzte Handelstag; an Abenden mit Bewertung gilt weiter die
bisherige Sperre der Vorschläge.

**Wirkung je Kennzahl:**

| Kennzahl | Regel |
| --- | --- |
| SMA, ATR | rechnen mit den vorhandenen Schlüssen, solange höchstens 2 der letzten 20 Handelstage fehlen (`config/betrieb.yaml`, `datenpruefung.max_luecken_20_tage`), sonst pausieren die Technik-Bücher; die Zahl je ETF steht im Bericht |
| Momentum 12−1 | fehlt ein benötigter Monatsschluss, ist die Monatsprüfung des Titels ausgesetzt und wird nachgeholt; Kurs-Stops gelten weiter |
| Regime | fehlt der Schluss am letzten Handelstag des Monats, ist die Bewertung ausgesetzt und wird nachgeholt (`betrieb/regimebuch.py`; `engines/regime/signale.py` unverändert) |
| Stop nach Kauf | Eröffnung des Ausführungstags: gültiger Yahoo-Wert, sonst abgelegter Wert der Zweitquelle mit Quelle, sonst vorläufig der Ausführungskurs aus dem Journal (gemeldet); der erste bessere Wert ersetzt den Stop genau einmal; fehlt alles, pausiert das Buch |
| Buchwert, SPYI-Vergleich | kein neuer Wert |
| VaR | trägt den letzten Schluss vor (Hinweis im Bericht); fehlt der letzte Schluss, „nicht berechenbar“ |

**Pausiertes Technik-Buch:** Stops gehaltener Titel mit gültigem Schluss werden geprüft, ein gerissener Stop kommt als
Sofortmeldung (kein Vorschlag). Titel ohne Schluss stehen namentlich als „Stop nicht geprüft“ in Bericht und Kurzfassung.

**Meldung:** Eine neue Lücke wird einmal sofort gemeldet, danach steht sie als eine Zeile im Tagesbericht, die
Nachlieferung einmal ebenso. Den Handelskalender ergänzen keine Sonderschließungen: Sie erscheinen als Lücke.

**Falsch beschriftete Yahoo-Werte (Befund und Korrektur, Jakob 23.12.2026):** Fehlt der Schluss des Vortags, liefert Yahoo ab
der nächsten Eröffnung unter dem Datum des Vortags Eröffnung, Hoch und Tief des laufenden Tages.

- Gespeichert wird ein solcher Wert nur, wenn der Abruf vor der nächsten Eröffnung der Heimatbörse lag (Xetra 09:00 Uhr
  Frankfurt, NYSE 09:30 Uhr New York; Feiertage und Zeitumstellung nach Handelskalender). Der Vermerk trägt seine Abrufzeit
  (`geholt_um`). Devisen haben keinen festen Handelsbeginn, dort wird nichts gespeichert.
- Schon gespeicherte falsche Werte entfernt der nächste Lauf, ohne neuen Abruf. Der Tag bleibt als „ohne Schluss“ vermerkt.
- Die Zweitquelle wird für die Eröffnung nur aus der Ablage gelesen (Xetra: Alpha Vantage, US: Tiingo). Bedingungen: Abruf nach
  dem Tag, Kerze stimmig und nicht fortgeschrieben, letzter echter gemeinsamer Schluss höchstens 0,5 % neben Yahoo.
- „Genau einmal“: Güte Yahoo vor Zweitquelle vor Ausführungskurs. Der erste bessere Wert ersetzt den Stop, danach bleibt er.
  Alter und neuer Wert stehen im Protokoll und als Ereignis `stop_umgestellt` im Journal.
- Gebuchte Eröffnungen von Ausführungen: Fehlende werden bei jedem Lauf nachgeholt, solche aus der Zweitquelle
  (`eroeffnung_quelle`) einmal durch Yahoo ersetzt (Ereignis `eroeffnung_nachgetragen`).
- Betroffen waren nur IUSA und EUNN (Käufe im Buch crossover am 21.12.2026). Korrektur: `tools/stop_korrektur_20261223.py`.

| Stelle | Nutzt den Vermerk | Folge |
| --- | --- | --- |
| Stop nach Kauf | ja | berichtigt |
| Abweichung zur Eröffnung bei Ausführungen | ja | berichtigt, IUSA und EUNN über das Werkzeug |
| Einordnung der Tagesorders (P als DAY) | ja | berichtigt; keine Buchung betroffen |
| Xetra- und US-Nachtrag (Gegenprobe) | ja | falsche Werte zählen nicht, die Anzeige sagt es |
| Limit- und Whipsaw-Messung, Quartals-Review | nein, nur Tage mit Schluss | unverändert, der 21.12. zählt als „ohne Eröffnung“ |

**Zweite Quelle:** siehe nächster Abschnitt.

## Zweite Quelle für Xetra (Alpha Vantage, Jakob 22.12.2026)

Nur Gegenprobe und Nachtrag mit Freigabe, nie stiller Ersatz. Code: `daten/alphavantage.py`, `betrieb/xetra_gegenprobe.py`,
`betrieb/xetra_nachtrag.py`; Einstellungen in `config/alphavantage.yaml`; Daten in `daten/betrieb/alphavantage/`.

| Was | Wann | Abrufe |
| --- | --- | --- |
| Wochenvergleich aller 12 Titel gegen den Kurs-Cache des Betriebs (rund 100 Handelstage) | samstags 12:00 | 12 |
| Messung „liegt der Schluss von heute vor?“ (IUSA, 4GLD) | Mo–Fr 18:15 und 22:15, je ein Titel, täglich vertauscht | 2 |

- **Einrichten (einmal, Jakob):** `powershell -ExecutionPolicy Bypass -File tools\alphavantage_einrichten.ps1`. Eigene Aufgaben,
  getrennt von Tageslauf und SEC-Lauf; ein Fehler hält beide nicht auf. Ausgabe in `daten/betrieb/alphavantage.log`.
- **Limit:** höchstens 14 eigene Abrufe je Tag (Anbieter: 25), mindestens 1,5 s Abstand, keine Wiederholung. Den Rest brauchen die
  Analysten-Schätzungen. Abrufe einer Probe zählen beim Anbieter mit, im eigenen Zähler nur in der Probe-Schicht.
- **Schlüssel:** nur `.env` (`ALPHAVANTAGE_API_KEY`). Er steht in der Abruf-Adresse, deshalb nennen Fehlertexte nur die Art des
  Fehlers. Fehlt er, ruht nur die Gegenprobe.
- **Fortgeschriebener Kurs:** Eröffnung = Hoch = Tief = Schluss, oder Schluss = Vortagesschluss. Die Regel erkennt beide
  Abweichungen vom 18.12.2026 (IUSA 66,53, 4GLD 110,40).

**Fehlenden Tag nachtragen (nur Jakob, je Tag):**

    .venv\Scripts\python tools\xetra_nachtragen.py --tag 2026-12-21               # nur Anzeige
    .venv\Scripts\python tools\xetra_nachtragen.py --tag 2026-12-21 --eintragen   # Rückfrage, dann „FREIGABE 2026-12-21“ tippen

- Eingetragen wird nur, was fehlt, abgeschlossen ist, nicht fortgeschrieben aussieht und zu Eröffnung, Hoch und Tief von Yahoo passt
  (0,5 %, falls Yahoo sie liefert). Vorher entsteht eine Sicherung der Kursdatei; ohne Konsole wird nie eingetragen.
- Der Eintrag gilt ab dann in Signalen, Stops und Buchwerten wie ein Yahoo-Kurs. Er steht jeden Abend als eine Zeile mit Quelle im
  Tagesbericht. Yahoo wird weiter abgefragt; liefert Yahoo den Schluss, gilt Yahoo.
- Ausschüttungen und Splits an einem nachgetragenen Tag sind aus dieser Quelle nicht zu sehen.
- Offen: Nutzungsbedingungen von Alpha Vantage und Unabhängigkeit von Yahoo sind nicht geklärt.

## Analysten-Schätzungen mitschreiben (Alpha Vantage, Jakob 23.12.2026)

Nur sammeln: keine Auswertung, keine Wirkung auf Score, Auswahl, Risk-Manager oder Orders. Code `daten/analysten_mitschrift.py`, Werkzeug
`tools/analysten_mitschreiben.py`, Einstellungen `config/analysten_mitschrift.yaml`, Daten `daten/betrieb/analysten/`.

- **Quelle:** `EARNINGS_ESTIMATES`, ein Abruf je Firma, ohne Wiederholung.
- **Einrichten (einmal, Jakob):** `powershell -ExecutionPolicy Bypass -File tools\analysten_mitschreiben_einrichten.ps1`. Täglich 14:30 Uhr, verpasste
  Starts werden nachgeholt. Ausgabe in `daten/betrieb/analysten_mitschrift.log`.
- **Kontingent:** höchstens 11 Abrufe am Tag mit eigenem Zähler. Die 14 der Gegenprobe bleiben frei; ergeben beide Einstellungen zusammen mehr als
  25, startet das Werkzeug nicht. Gezählt wird vor dem Abruf, deshalb zählt auch ein abgebrochener. Probe und echter Lauf teilen das Kontingent.
  Wann der Anbieter neu zählt, ist nicht belegt; gerechnet wird nach dem Tag in Berlin und in New York, der strengere Wert gilt.
- **Limit gemeldet:** Schluss für den Tag, auch nach einem Neustart. Nach drei Fehlern in Folge endet der Lauf.
- **Vorrang der Gegenprobe:** Beim Aufwachen starten verpasste Aufgaben gleichzeitig. Die Mitschrift beginnt deshalb drei Minuten später, hält 15 s
  Abstand und wartet, bis der letzte Abruf der Gegenprobe eine Minute her ist.
- **Firmen:** gehaltene Titel und Top 40 von A und B aus `abspaltung/ziele.json`. Wer aufgenommen ist, bleibt dabei, mit Datum und Grund. Eine Firma
  wird an der CIK erkannt; wechselt ihr Symbol, steht das als neue Zeile da.
- **Reihenfolge:** neue Firmen zuerst, dann die am längsten nicht abgerufenen, jede höchstens einmal in sieben Tagen. 11 Abrufe am Tag reichen für
  77 Firmen pro Woche; darüber dauert eine Runde länger. Am 24.12.2026 sind es 51, die Top 40 von A fehlen in der Zielliste noch.
- **Ablage:** jede Antwort Byte für Byte in `antworten/`, dazu eine Kette mit Prüfsummen wie bei der Newsletter-Mitschrift (eigener Eingangsstempel
  in UTC, Symbol, CIK, Prüfsumme der Antwort). Leere Antworten, Fehler und Limit haben eine eigene Zeile. Bei Fehlern und Limit steht nur die Art da,
  weil der Anbieter den Schlüssel in Limit-Meldungen wiederholt. Jeder Lauf prüft vorher und nachher alles.
- **Sicherung:** gehört zur täglichen Datensicherung. Rund 43 KB je Antwort, komprimiert 2 bis 3 KB.
- **Gewertet ab 04.01.2027.** Frühere Zeilen sind Probe. Auswertungen lesen nur über `gewertete()`.
- **Prüfen von Hand:** `.venv\Scripts\python tools\analysten_mitschreiben.py --pruefen` zeigt Kette, Zahl der Abrufe und den letzten Erfolg.
- **Probe am 24.12.2026:** 2 Abrufe (ADBE, APA), beide mit Schätzungen, Kette in Ordnung, kein Schlüssel in der Ablage.

**Was die Daten nicht können:**
- **Rückblicke sind kein Beleg.** Die Antwort nennt Schätzungen von vor 7, 30, 60 und 90 Tagen. Dass sie dem damaligen Stand entsprechen, ist nicht
  belegt. Eine Revision entsteht nur aus dem Unterschied zweier eigener Abrufe.
- **Ausgeschiedene Firmen fehlen meist** (bei der Stichprobe 8 von 9, `docs/PROGNOSE.md`). Ein Rückblick würde vor allem Überlebende zeigen.
- **Keine Zufallsauswahl:** Es sind nur Titel, die der Bot hält oder hoch bewertet.
- **Lizenz offen:** Ob Speichern und Auswerten im kostenlosen Tarif erlaubt sind, ist zu klären, bevor etwas ausgewertet wird.

**Vorschlag, einen Ausfall zu bemerken (nicht gebaut, braucht Jakobs Freigabe):** Der Wächter (`tools/waechter.py`, Mo–Fr 22:25 Uhr) liest zusätzlich
den letzten Erfolg. Liegt er mehr als fünf Tage zurück, kommt eine Telegram-Nachricht, danach höchstens eine pro Woche. Kürzer geht es nicht: Bei 51
Firmen ist eine Runde nach fünf Tagen fertig, und zwei Tage ohne Abruf sind normal. Ist der Laptop ganz aus, meldet sich schon der Check des Tageslaufs.

## Zweite Quelle für US-Titel (Tiingo, Jakob 23.12.2026)

Nur Nachtrag mit Freigabe je Tag, nie stiller Ersatz. Code `betrieb/us_nachtrag.py`, gemeinsame Prüf- und Eintragsregeln mit Xetra in
`betrieb/schluss_nachtrag.py`; Einstellungen in `config/us_nachtrag.yaml`; Antworten, Protokoll und Sicherungen in
`daten/betrieb/tiingo_nachtrag/`.

    .venv\Scripts\python tools\us_nachtragen.py --tag 2026-12-22               # nur Anzeige
    .venv\Scripts\python tools\us_nachtragen.py --tag 2026-12-22 --eintragen   # Rückfrage, dann „FREIGABE 2026-12-22“ tippen

- **Titel:** Bestand und Top 40 von Fundamental A und B laut letztem Tageslauf, dazu `--titel KO,PEP`. Abgefragt wird nur, wem der Tag fehlt.
- **Zeitpunkt:** ab 02:00 Uhr am Folgetag, so lange korrigiert Tiingo. Vorher muss ein Tageslauf Yahoo nach dem Tag gefragt haben.
- **Prüfungen** wie bei Xetra. Zusätzlich muss der letzte gemeinsame Schluss davor bei beiden Quellen auf 0,05 % gleich sein. Nennt Tiingo ab
  dem Tag einen Split, wird nicht eingetragen. Eine Dividende wird angezeigt und mit eingetragen.
- **Drei Urteile je Titel (Jakob 23.12.2026):** Eine nicht mögliche Gegenprobe ist keine bestandene.

  | Urteil | Bedeutung | Eintragbar |
  | --- | --- | --- |
  | bestätigt | Eröffnung, Hoch und Tief von Yahoo liegen für den Tag vor und passen (0,5 %) | ja, mit Freigabe je Tag |
  | ungeprüft | Yahoo-Werte fehlen oder wurden erst nach der nächsten Eröffnung geholt | nein, bis zu einer zweiten Bestätigung des Schlusses |
  | abgelehnt | Werte passen nicht oder eine andere Prüfung ist gescheitert | nein |

- **Eine Ablehnung wegen der Werte bleibt für den Tag bestehen** (`daten/betrieb/tiingo_nachtrag/ablehnungen.jsonl`), auch wenn die
  Gegenprobe später entfällt. Gründe des Ablaufs (zu früh, Tiingo noch ohne Wert) gelten nur für den einen Aufruf.
- **Zweite Bestätigung und Freigabe je Titel** für ungeprüfte und nur wegen Eröffnung, Hoch oder Tief abgelehnte Titel: nur Vorschlag,
  nicht eingebaut (`docs/berichte/2026-12-23_us_zweitquelle.md`). Weicht der Schluss selbst ab, bleibt der Titel gesperrt.
- **Der Tageslauf am Abend des Tags ist wichtig:** Nur ein Abruf bis zur nächsten US-Eröffnung (15:30 Uhr am Folgetag) liefert gültige
  Yahoo-Werte. Sie bleiben mit Abrufzeit in der Kursdatei, die Gegenprobe ist damit auch später möglich.
- **Grenzen von Tiingo:** 50 Abrufe je Stunde, 1.000 am Tag, 500 verschiedene Titel im Monat. An der Stundengrenze bleibt der Rest offen,
  derselbe Aufruf setzt später fort. Am Umschichtungstag sind es rund 66 Titel, also zwei Stundenfenster.
- **Ein abgelehnter oder ungeprüfter Titel sperrt weiter sein ganzes Buch** (`tageslauf.pruefen`), wenn er gehalten oder vorgeschlagen ist.
- **Yahoo gilt, sobald es liefert.** Bis dahin steht der Eintrag jeden Abend mit Quelle im Tagesbericht.

**Freigabe von US-Orders nach einem Nachtrag am Folgetag:** erst ab 22:05 Uhr. Vor 22:00 Uhr würden Verkäufe und der Tausch EUR→USD noch am
selben Tag ausgeführt, Käufe (Limit-On-Open) erst zur nächsten Eröffnung. Ablauf für den 04. und 05.01.2027:
`docs/berichte/2026-12-23_nachholweg_plan.md`, Abschnitt 5.

## Umschichtung: Meldungen und Frist (Jakob 23.12.2026)

Die Bücher fundamental_a und fundamental_b werden nur in einem Lauf umgeschichtet, der zwischen dem NYSE-Schluss des
Quartalsstichtags (22:15 Uhr) und dem des nächsten NYSE-Handelstags beginnt. Für den ersten Stichtag heißt das: Start ab
**04.01.2027, 22:15 Uhr**, spätestens **05.01.2027, 22:15 Uhr**. Programm: `betrieb/umschichtung.py`, Werte in
`config/betrieb.yaml` (`umschichtung`). Es sind nur Meldungen, Vorschläge und Orders ändern sich dadurch nicht.

| Lage | Meldung |
| --- | --- |
| Lauf am Stichtag vor 22:15 Uhr | „ZU FRÜH“ oben im Protokoll, als Kopf der Telegram-Kurzfassung und als Hinweisfenster. Healthchecks bekommt nur einen Protokolleintrag, der Lauf gilt nicht als erledigt. |
| Nicht gerechnet (Datenprüfung, Buch oder Lauf gestoppt, kein Lauf) | „steht aus“ mit Grund, Ende des Rechenfensters und Frist |
| Gerechnet, noch freigebbar | Hinweis: heute bis 24 Uhr freigeben, Fenster nicht schließen |
| Gerechnet, nicht freigegeben | „aber nicht freigegeben“ mit Anzahl der Verkäufe und Käufe |
| Verkauf von IBKR abgelehnt oder verfallen | eigene Meldung; Käufe holt der Nachkauf nach, Verkäufe bisher nichts |
| Frist vorbei | einmal „ist verfallen“ (Ereignis `umschichtung_verfallen`) |

- **Frist:** fünf NYSE-Handelstage nach dem Stichtag, 24 Uhr. Für den 04.01.2027 ist das der 11.01.2027.
- **Nachholen ist noch nicht eingebaut.** Nach Ende des Rechenfensters nennt die Meldung die Frist, rechnet aber nichts. Beschlossen
  und vorgemerkt in `docs/ROADMAP.md` (Schritte 2 und 3).
- **Warnung vor einem weiteren Lauf:** Sind Umschichtungsvorschläge noch freigebbar, fragt der Tageslauf vor dem Rechnen nach und
  sagt, ob sie neu gerechnet würden oder verloren gingen. „Nein“ ist voreingestellt. Ohne Fenster bricht der Lauf ab, bis er mit
  `--trotzdem` gestartet wird. Auch beim Schließen des Fensters wird gefragt, denn freigeben geht nur dort.
- **Wächter:** Am Stichtag zählt um 22:25 Uhr nur ein Lauf mit dem Signaltag des Stichtags. Am nächsten NYSE-Handelstag erinnert er
  um 10:00 Uhr (rechtzeitig für den Nachtrag fehlender US-Schlüsse) und um 21:30 Uhr, solange etwas aussteht. Dafür muss
  `tools\waechter_einrichten.ps1` einmal neu ausgeführt werden. An allen anderen Tagen sind die beiden Zeiten still.

## Datensicherung (Jakob 22.12.2026)

Sichert die Bestände unter `daten/`, die weder in Git noch in der Journal-Sicherung liegen und sich nicht (identisch) neu
erzeugen lassen. Code `betrieb/datensicherung.py`, Werkzeug `tools/datensicherung.py`, Bestände und Schalter in
`config/datensicherung.yaml`. Ziel ist der Unterordner `datensicherung` im Sicherungsordner des Journals.

- **Schalter:** `taeglich`, `gross` und `kurse` sind seit 23.12.2026 EIN (Freigabe Jakob). Mit AUS verhält sich der Tageslauf wie vor
  dem Einbau (Test).
- **Täglich:** letzter Schritt des Tageslaufs nach dem Quartals-Review, nie in der Probe und nie bei gestopptem Lauf.
  Zeitgrenze 20 s in eigenem Thread; hängt das Ziel, geht der Lauf weiter. Der Rest folgt beim nächsten Lauf.
- **Monatlich:** Windows-Aufgabe (`tools/datensicherung_einrichten.ps1`, sonntags 11:00, das Werkzeug sichert je Kalendermonat nur
  einmal) für `gross` (Einordnung, Backtests, Tiingo; nach dem Erstlauf nur Änderungen) und `kurse` (Yahoo).
- **Ablage:** Inhalte xz-komprimiert unter ihrer Prüfsumme, gleicher Inhalt nur einmal. Je Lauf mit Änderung ein Verzeichnis aller
  Dateien. Jede Kopie wird zurückgelesen und geprüft, bevor sie gilt. Am Ziel wird nie etwas gelöscht oder überschrieben.
- **Ältere Fassungen:** Wächst eine Datei nur am Ende (Protokolle, Logs), kommt nur das neue Ende dazu, nach 60 Teilstücken wieder
  eine volle Fassung. Unveränderte Dateien kosten nichts. Neu geschriebene Tabellen (z. B. Risiko-Übersicht) werden bei
  jeder Änderung voll abgelegt. Jede Fassung bleibt wiederherstellbar.
- **Platz:** Vor dem Kopieren müssen am Ziel nach der Sicherung 5 GB frei bleiben, und der Ordner darf 10 GB nicht überschreiten,
  sonst nur Meldung. Der freie Platz im OneDrive-Konto ist lokal nicht lesbar, deshalb die Obergrenze.
- **Schlüssel:** nur eingetragene Bestände, `.env`, `.pem` und `.key` nie. Dateien mit einem Wert aus `.env` werden übersprungen und
  gemeldet, bei reinen Ziffernwerten nur als eigenständige Zahl. In Parquet- und Zip-Dateien wird nur der Rohinhalt durchsucht.
- **Meldungen in der Kurzfassung:** nur Fehler und Hinweise. Verschwindet eine Datei an der Quelle, bleibt die Kopie. Neue,
  nicht eingeordnete Ordner unter `daten/` stehen im Protokoll.
- **OneDrive:** Hinweis nur, wenn OneDrive nicht läuft oder Windows eine der letzten fünf Sicherungen, die älter als 12 Stunden
  ist, als wartend oder fehlerhaft führt. Ist der Stand nicht lesbar, gibt es keinen Hinweis.
- **Rücksicherung:** `tools/datensicherung.py --ruecksichern <leerer Ordner>`, einmal je Quartal. Der leere Ordner ist Pflicht,
  jede Prüfsumme wird geprüft. `--abnahme` macht Sicherung und Rücksicherung nur in der Probe-Schicht.
- **Abnahme 22.12.2026 (Probe-Schicht):** 4.011 Dateien, 427 MB, am Ziel 294 MB; Rücksicherung in einen leeren Ordner, alle
  4.011 Prüfsummen gleich, zweiter Lauf ohne neue Daten.
- **Erstlauf 23.12.2026 (echter Sicherungsordner):** täglich 224 Dateien in 7 s, groß 2.515 in 137 s, Kurse 1.278 in 63 s, am Ziel
  294,5 MB. Danach in einen leeren Ordner zurückgeholt: alle 4.017 Prüfsummen gleich, alle 3.356 Objekte am Ziel lesbar. Gegen die
  Quelle wich nur `betriebsfreigaben.log` ab, weil die Prüfung selbst dort Zeilen anhängt. Die Einspruch-Datei liegt seit dem
  Tageslauf vom 22.12.2026 auch neben der Journal-Kopie (bytegleich).
- **Platzbedarf im ersten Jahr (Schätzung, Obergrenze):** Erstlauf 0,3 GB, Yahoo-Kurse 11 × 95 MB = 1,05 GB (falls sich jeden Monat
  jede Datei ändert), tägliche Bestände rund 0,35 GB (Annahmen: 250 Läufe, Prognose-Schnappschuss 8 MB je Monat,
  Risiko-Übersicht wächst 3 KB je Tag). Zusammen rund 1,7 GB, dazu die Journal-Kopien wie bisher.
- **Vorgemerkt, nicht gebaut (Jakob 22.12.2026):** monatliche Kopie auf einen USB-Datenträger; derzeit ist keiner vorhanden.

## Protokolldatei je Lauf (Jakob 23.12.2026)

Für die Abendprüfung durch die Beratung. Nur Anzeige: Vorschläge, Risk-Manager, Freigabe und Senden sind unverändert.
Code: `betrieb/laufprotokoll.py` (Inhalt), `betrieb/laufvergleich.py` (Vergleich, Bücher, Datenstand), `tradingbot/meldung.py`
(Art der Meldung), `betrieb/protokolldatei.py` (Schreiben, Geheimnisse), `betrieb/zwischenablage.py`.
Plan und spätere Schritte: `docs/OBERFLAECHE.md`.

- **Ablage:** `daten/betrieb/protokolle/JJJJ-MM-TT_HHMMSS.txt`, Proben unter `daten/betrieb/probe/protokolle/`. Daneben liegt
  unter `stand/` je Lauf ein Vergleichsstand (JSON) für „seit dem letzten Lauf“, unter `stand/einstellungen/` jeder Wortlaut
  der Dateien in `config/` einmal. Die alten `bericht_*.txt` bleiben liegen,
  neue entstehen nicht mehr.
- **Aufbau (Schritt 2):** Kopf, Zusammenfassung, Aktionen, Orderstatus, geänderte Einstellungen, Bücher, Datenstand, danach
  der vollständige bisherige Bericht.
- **Zusammenfassung:** Fehler, neue Hinweise und „Unklar“ oben, unveränderte Hinweise darunter. Die Art (Fehler, Hinweis,
  Info) wird dort festgelegt, wo die Meldung entsteht (`mld.fehler(…)`, `mld.hinweis(…)`, `mld.info(…)`). Texte ohne Art
  zählen als „unklar“, nie als in Ordnung; das betrifft noch die Meldungen beim Senden (Umstellung mit Schritt 3). „Neu“
  richtet sich nach Art der Meldung, Titeln und Tagen: Kommt ein Titel oder Tag dazu, ist der Hinweis neu. Ändert sich nur
  eine laufende Zahl oder fällt ein Titel weg, steht er unter „unverändert, Wert geändert“ mit altem und neuem Wert. Ausnahme:
  Abweichungen beim Abgleich mit IBKR (Kasse, Bestände) sind bei jeder Änderung von Betrag oder Stückzahl neu. Kürzt
  ein Text seine Liste („…“), gibt die Meldung alle Titel über `betrifft` mit.
- **Vergleich:** immer mit dem letzten abgelegten Stand, der Lauf steht dabei. Eine Probe auf der Journalkopie vergleicht
  mit dem letzten echten Lauf, solange es keinen gibt, mit der letzten Probe. Ohne Stand: „erster Lauf mit Vergleich“.
- **Bücher:** Kasse je Währung, Positionen mit Kurs und Kursdatum, Einstand gesamt, Gewinn/Verlust, Stop und Abstand, Summe
  gegen Buchwert. Kurse und EURUSD haben so viele Stellen, dass Stück × Kurs den Wert auf den Cent ergibt. Ohne Vorschlag
  steht der Grund dabei, ohne aktuellen Buchwert der letzte vollständige („ALT, nicht aktuell“) mit Datum. Die
  Änderung gilt seit dem letzten Lauf mit Buchwert, aufgeteilt in Kurs, Handel (Ausführungspreis gegen Schluss), Gebühren,
  Dividenden und Währung (Formel in `laufvergleich.aenderung`). Nicht Trennbares steht als Rest mit Grund da, z. B. bei
  Kapitalmaßnahmen. Fehlt ein Schluss, steht der letzte bekannte Kurs mit Datum da, bewertet wird er nicht.
- **Zeitpunkte:** beim Start („läuft noch“), nach der Berechnung (vor und nach Telegram), nach jeder Aktion im Fenster,
  direkt vor und nach dem Senden, beim Schließen.
- **Abbruch:** Die Meldungen bis dahin und die Fundstelle stehen in der Datei. Blieb der letzte Lauf ohne Abschluss, meldet
  der nächste „Letzter Lauf nicht sauber beendet“ mit dem letzten Schritt. Stand dort „Senden begonnen“, die Orders im
  Client Portal prüfen.
- **Schreiben im Hintergrund:** Der Sendeweg wartet nie auf die Datei. Ist sie gesperrt (in einem anderen Programm offen),
  folgen fünf Versuche in knapp einer Sekunde, dann entsteht `<Name>_ersatz.txt` mit Meldung. Ist die Platte voll, bleibt der
  letzte Stand erhalten, und das Fenster meldet es. Nur beim Schließen wartet das Fenster höchstens vier Sekunden.
- **Kopieren:** „Protokoll kopieren“ im Reiter Protokoll nimmt denselben Text wie die Datei. Er bleibt auch nach dem
  Schließen in der Zwischenablage; geht das ausnahmsweise nicht, steht es neben dem Knopf.
- **Geheimnisse:** Werte aus `.env` werden nur als ganze Werte ersetzt („[entfernt]“), Kontonummern gekürzt. Beträge,
  Stückzahlen, Ordernummern, Ports, Schalter und Pfade bleiben. Ist `.env` nicht lesbar, entsteht keine Datei (mit Meldung).
- **Datensicherung:** `betrieb/protokolle` gehört zur täglichen Sicherung. Sie läuft im Tageslauf vor den Aktionen im
  Fenster; die Endfassung eines Abends wird deshalb erst beim nächsten Lauf gesichert.
