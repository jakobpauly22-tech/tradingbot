# Abspaltungen S8a: Gegenprobe von der Ereignisseite (2026-12-21)

Nur lesend; keine Datenkorrektur, kein Vergleichslauf, kein Eintrag in `varianten.csv`. Festlegungen in `docs/ABSPALTUNGEN.md`, Abschnitt 6; Werkzeug `tools/abspaltungen_s8_gegenprobe.py`. Daten bis 31.12.2024.

## Umfang

- Muttern im Zeitraum 01.10.2016–31.12.2024: 652.
- Form-10-Treffer (EFTS) 17584, fremde Einreicher 4698, davon vorgefiltert (nicht neu oder ohne eigene 10-K/10-Q bis 2024) 847, Dokumente geladen 7032, Einreicher mit der Mutter als Verteilerin 40.
- Fälle mit Ex-Tag im Zeitraum: 51 (davon Fälle der Bestandsaufnahme 37, die übrigen nur per Form 10); ohne bestimmbaren Prüftag: 4. Von den 37 Fällen der Bestandsaufnahme fand die Form-10-Suche 21 (Vollständigkeit der Suche).
- Abruffehler: 0.

## Ergebnis je Klasse

| Klasse | Fälle |
| --- | --- |
| passt | 34 |
| faktor_fraglich | 6 |
| doppelt | 1 |
| als_dividende | 5 |
| fehlt | 1 |
| sprung_ohne_ereignis | 1 |
| kein_sprung | 2 |
| nicht_pruefbar | 1 |

Lücke = (Eröffnung + Dividende) am Ereignistag / Vortagesschluss − 1 in der Reihe wie im Backtest; Schluss = Schlusskursrendite am Ereignistag (ohne Dividende). Toleranz 3 %, Dividende ab 2 % des Vortagesschlusses.

## Auffällige Fälle (nicht „passt“)

| Mutter | Tochter | Prüftag | Quelle / Wahl des Prüftags | Reihe | Klasse | Ereignis | Faktor | Lücke | Dividende | Schluss | Tochter danach | Nachbau | A | Wirkung (nur benannt) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| JCI (833444) | Adient | 2016-10-31 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance JCI | **als_dividende** | 2016-10-31 |  | +0.5% | +10.7% | -7.9% |  | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| HWM (4281) | Alcoa Corp | 2016-11-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HWM | **nicht_pruefbar** |  |  | – | – | – |  | ja | nein | von Hand ansehen |
| XRX (108772) | Conduent / CONDUENT Inc  (CNDT)  (CIK 0001677703) | 2017-01-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | tiingo XRX | **als_dividende** | 2017-01-03 |  | +8.9% | +34.1% | -21.1% |  | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| VAR (203527) | Varex Imaging Corp  (VREX)  (CIK 0001681 | 2017-01-30 | 10-12B/A 2017-01-12 (0001193125-17-008082); größte Dividende im Fenster (Text: 2017-01-30) | tiingo VAR | **als_dividende** | 2017-01-30 |  | -0.7% | +11.4% | -12.5% | erste Einreichung 2016-08-11, erster 10-K/10-Q 2017-03-03 | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| BIIB (875045) | Bioverativ Inc.  (CIK 0001681689) | 2017-02-02 | 10-12B/A 2016-12-20 (0001047469-16-017268); Ex-Tag aus dem Text (Text: 2017-02-02) | yfinance BIIB | **fehlt** | 2017-02-02 |  | -6.4% | +0.0% | -6.2% | erste Einreichung 2016-08-11, erster 10-K/10-Q 2017-03-24 | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| BX (1393818) | Hilton Grand Vacations Inc.  (HGV)  (CIK | 2017-04-27 | 10-12B/A 2016-11-30 (0001193125-16-780313); größte Dividende im Fenster (Text: 2017-01-04) | yfinance BX | **als_dividende** | 2017-04-27 |  | +0.2% | +2.8% | -1.0% | erste Einreichung 2016-06-02, erster 10-K/10-Q 2017-03-02 | nein | nein | Schlusskurs |
| TGNA (39899) | Cars.com Inc.  (CARS)  (CIK 0001683606) | 2017-06-01 | 10-12B/A 2017-05-05 (0001193125-17-159376); größte Dividende im Fenster (Text: 2017-06-01) | tiingo TGNA | **als_dividende** | 2017-06-01 |  | -1.5% | +35.9% | -35.3% | erste Einreichung 2016-09-07, erster 10-K/10-Q 2017-06-20 | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| WYN (1361658) | Wyndham Hotels / WYNDHAM HOTELS & RESORTS, INC.  (WH)  (C | 2018-06-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance TNL | **faktor_fraglich** | 2018-06-01 | 2.2150 | +3.5% | +0.0% | -0.5% |  | nein | ja | Backtest A |
| ARNC (4281) | Arconic Corp | 2020-04-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HWM | **sprung_ohne_ereignis** | 2020-04-01 |  | +25.0% | +0.0% | +7.2% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| RTX (101829) | Carrier/Otis / Carrier Global Corp  (CARR)  (CIK 000178 / Otis Worldwide Corp  (OTIS)  (CIK 000178 | 2020-04-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance RTX | **faktor_fraglich** | 2020-04-03 | 1.5890 | -5.8% | +0.0% | -7.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| DHR (313616) | Vontier Corp  (VNT)  (CIK 0001786842) | 2020-10-12 | 10-12B/A 2020-09-21 (0001193125-20-249546); Ex-Tag aus dem Text (Text: 2020-10-12) | yfinance DHR | **kein_sprung** | 2020-10-12 |  | +0.3% | +0.0% | -0.1% | erste Einreichung 2019-09-06, erster 10-K/10-Q 2020-10-30 | ja | nein | von Hand ansehen |
| PFE (78003) | Viatris | 2020-11-17 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance PFE | **faktor_fraglich** | 2020-11-17 | 1.0540 | +3.0% | +0.0% | +1.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| T (732717) | Warner Bros. Discovery | 2022-04-11 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance T | **faktor_fraglich** | 2022-04-11 | 1.3240 | +3.6% | +0.0% | +7.7% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| FBHS (1519751) | MasterBrand | 2022-12-15 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance FBIN | **faktor_fraglich** | 2022-12-15 | 1.1700 | -3.5% | +0.0% | +8.9% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| TT (1466258) | MasterBrand, Inc.  (MBC)  (CIK 000194136 | 2022-12-15 | 10-12B/A 2022-11-22 (0001193125-22-290185); Ex-Tag aus dem Text (Text: 2022-12-15) | yfinance TT | **kein_sprung** | 2022-12-15 |  | -1.5% | +0.0% | -3.2% | erste Einreichung 2022-08-17, erster 10-K/10-Q 2023-03-10 | ja | nein | von Hand ansehen |
| GE (40545) | GE HealthCare / GE Healthcare Holding LLC  (GEHC)  (CIK  | 2023-01-04 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance GE | **faktor_fraglich** | 2023-01-04 | 1.2810 | +3.1% | +0.0% | +5.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| K (55067) | WK Kellogg / WK Kellogg Co  (KLG)  (CIK 0001959348) | 2023-10-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | tiingo K | **doppelt** | 2023-10-02 | 1.0650 | +6.2% | +6.6% | -6.0% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |

## Alle Fälle mit Ex-Tag

| Mutter | Tochter | Prüftag | Quelle / Wahl des Prüftags | Reihe | Klasse | Ereignis | Faktor | Lücke | Dividende | Schluss | Tochter danach | Nachbau | A | Wirkung (nur benannt) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| HON (773840) | AdvanSix | 2016-10-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HON | **passt** | 2016-10-03 | 1.0053 | -0.1% | +0.0% | +0.1% |  | ja | nein | – |
| JCI (833444) | Adient | 2016-10-31 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance JCI | **als_dividende** | 2016-10-31 |  | +0.5% | +10.7% | -7.9% |  | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| DOC (765880) | Quality Care Properties | 2016-11-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DOC | **passt** | 2016-11-01 | 1.0980 | -0.8% | +0.0% | -2.3% |  | ja | nein | – |
| HWM (4281) | Alcoa Corp | 2016-11-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HWM | **nicht_pruefbar** |  |  | – | – | – |  | ja | nein | von Hand ansehen |
| CAG (23217) | Lamb Weston Holdings, Inc.  (LW)  (CIK 0 | 2016-11-10 | 10-12B/A 2016-10-17 (0001193125-16-739163); Ereignis im Fenster (Text: 2016-11-10) | yfinance CAG | **passt** | 2016-11-10 | 1.2850 | -0.8% | +0.0% | -7.9% | erste Einreichung 2016-07-13, erster 10-K/10-Q 2017-01-10 | ja | nein | – |
| XRX (108772) | Conduent / CONDUENT Inc  (CNDT)  (CIK 0001677703) | 2017-01-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | tiingo XRX | **als_dividende** | 2017-01-03 |  | +8.9% | +34.1% | -21.1% |  | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| HLT (1585689) | Hilton Grand Vacations Inc.  (HGV)  (CIK | 2017-01-04 | 10-12B/A 2016-11-30 (0001193125-16-780313); Ereignis im Fenster (Text: 2017-01-04) | yfinance HLT | **passt** | 2017-01-04 | 0.4873 | +1.9% | +0.0% | +3.2% | erste Einreichung 2016-06-02, erster 10-K/10-Q 2017-03-02 | nein | nein | – |
| VAR (203527) | Varex Imaging Corp  (VREX)  (CIK 0001681 | 2017-01-30 | 10-12B/A 2017-01-12 (0001193125-17-008082); größte Dividende im Fenster (Text: 2017-01-30) | tiingo VAR | **als_dividende** | 2017-01-30 |  | -0.7% | +11.4% | -12.5% | erste Einreichung 2016-08-11, erster 10-K/10-Q 2017-03-03 | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| BIIB (875045) | Bioverativ Inc.  (CIK 0001681689) | 2017-02-02 | 10-12B/A 2016-12-20 (0001047469-16-017268); Ex-Tag aus dem Text (Text: 2017-02-02) | yfinance BIIB | **fehlt** | 2017-02-02 |  | -6.4% | +0.0% | -6.2% | erste Einreichung 2016-08-11, erster 10-K/10-Q 2017-03-24 | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| HPE (1645590) | DXC | 2017-04-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HPE | **passt** | 2017-04-03 | 1.3348 | +1.4% | +0.0% | -1.0% |  | ja | nein | – |
| BX (1393818) | Hilton Grand Vacations Inc.  (HGV)  (CIK | 2017-04-27 | 10-12B/A 2016-11-30 (0001193125-16-780313); größte Dividende im Fenster (Text: 2017-01-04) | yfinance BX | **als_dividende** | 2017-04-27 |  | +0.2% | +2.8% | -1.0% | erste Einreichung 2016-06-02, erster 10-K/10-Q 2017-03-02 | nein | nein | Schlusskurs |
| TGNA (39899) | Cars.com Inc.  (CARS)  (CIK 0001683606) | 2017-06-01 | 10-12B/A 2017-05-05 (0001193125-17-159376); größte Dividende im Fenster (Text: 2017-06-01) | tiingo TGNA | **als_dividende** | 2017-06-01 |  | -1.5% | +35.9% | -35.3% | erste Einreichung 2016-09-07, erster 10-K/10-Q 2017-06-20 | ja | nein | nur Schlusskurs: Prognose V1 Momentum/Crossover/Volatilität 12 Monate ab Ex-Tag |
| VNO (899689) | JBG SMITH Properties  (JBGS)  (CIK 00016 | 2017-07-18 | 10-12B/A 2017-06-21 (0001047469-17-004141); Ereignis im Fenster (Text: 2018-01-02) | yfinance VNO | **passt** | 2017-07-18 | 1.2370 | +0.0% | +0.0% | -1.1% | erste Einreichung 2017-01-24, erster 10-K/10-Q 2017-08-14 | ja | nein | – |
| MET (1099219) | Brighthouse Financial, Inc.  (BHF, BHFAL | 2017-08-07 | 10-12B/A 2017-06-30 (0001193125-17-219694); Ereignis im Fenster (Text: 2017-08-07) | yfinance MET | **passt** | 2017-08-07 | 1.1220 | +0.2% | +0.0% | +1.0% | erste Einreichung 2016-10-05, erster 10-K/10-Q 2017-08-15 | ja | nein | – |
| HPE (1645590) | Micro Focus | 2017-09-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HPE | **passt** | 2017-09-01 | 1.2890 | +0.9% | +0.0% | +2.1% |  | ja | nein | – |
| APTV (1521332) | Delphi Technologies PLC  (CIK 0001707092 | 2017-12-05 | 10-12B/A 2017-11-13 (0001193125-17-339723); Ereignis im Fenster (Text: 2017-12-05) | yfinance APTV | **passt** | 2017-12-05 | 1.1930 | +1.7% | +0.0% | +1.5% | erste Einreichung 2017-06-09, erster 10-K/10-Q 2018-02-26 | ja | nein | – |
| PNR (77360) | nVent Electric plc  (NVT)  (CIK 00017206 | 2018-05-01 | 10-12B/A 2018-04-04 (0001193125-18-107214); Ereignis im Fenster (Text: 2018-05-01) | yfinance PNR | **passt** | 2018-05-01 | 1.4890 | +0.1% | +0.0% | -0.8% | erste Einreichung 2017-10-30, erster 10-K/10-Q 2018-05-08 | ja | nein | – |
| DOV (29905) | Apergy / Apergy Corp  (CHX)  (CIK 0001723089) | 2018-05-09 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DOV | **passt** | 2018-05-09 | 1.2380 | +0.4% | +0.0% | +1.5% |  | ja | nein | – |
| DXC (1688568) | Perspecta / Perspecta Inc.  (CIK 0001724670) | 2018-06-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DXC | **passt** | 2018-06-01 | 1.1560 | +1.4% | +0.0% | +4.7% |  | ja | nein | – |
| WYN (1361658) | Wyndham Hotels / WYNDHAM HOTELS & RESORTS, INC.  (WH)  (C | 2018-06-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance TNL | **faktor_fraglich** | 2018-06-01 | 2.2150 | +3.5% | +0.0% | -0.5% |  | nein | ja | Backtest A |
| HON (773840) | Garrett / Garrett Motion Inc.  (GTX)  (CIK 0001735 | 2018-10-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HON | **passt** | 2018-10-01 | 1.0110 | +1.1% | +0.0% | +1.1% |  | ja | nein | – |
| HON (773840) | Resideo / RESIDEO TECHNOLOGIES, INC.  (REZI)  (CIK | 2018-10-29 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HON | **passt** | 2018-10-29 | 1.0320 | +2.5% | +0.0% | -0.3% |  | ja | nein | – |
| EQT (33213) | Equitrans / Equitrans Midstream Corp  (EQTNP)  (CIK  | 2018-11-13 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance EQT | **passt** | 2018-11-13 | 1.8370 | +0.2% | +0.0% | -1.6% |  | nein | nein | – |
| DWDP (1666700) | Dow / Dow Inc.  (DOW)  (CIK 0001751788) | 2019-04-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DD | **passt** | 2019-04-02 | 1.4870 | -0.2% | +0.0% | -0.3% |  | ja | nein | – |
| DWDP (1666700) | Corteva / Corteva, Inc.  (CTVA)  (CIK 0001755672) | 2019-06-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DD | **passt** | 2019-06-03 | 0.4725 | +1.7% | +0.0% | +17.8% |  | ja | nein | – |
| TT (1466258) | Ingersoll Rand Industrial (Gardner Denver) | 2020-03-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance TT | **passt** | 2020-03-02 | 1.2890 | +0.5% | +0.0% | +0.4% |  | ja | nein | – |
| ARNC (4281) | Arconic Corp | 2020-04-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance HWM | **sprung_ohne_ereignis** | 2020-04-01 |  | +25.0% | +0.0% | +7.2% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| RTX (101829) | Carrier/Otis / Carrier Global Corp  (CARR)  (CIK 000178 / Otis Worldwide Corp  (OTIS)  (CIK 000178 | 2020-04-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance RTX | **faktor_fraglich** | 2020-04-03 | 1.5890 | -5.8% | +0.0% | -7.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| FTV (1659166) | Vontier / Vontier Corp  (VNT)  (CIK 0001786842) | 2020-10-09 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance FTV | **passt** | 2020-10-09 | 1.1950 | +2.3% | +0.0% | +2.0% |  | ja | nein | – |
| DHR (313616) | Vontier Corp  (VNT)  (CIK 0001786842) | 2020-10-12 | 10-12B/A 2020-09-21 (0001193125-20-249546); Ex-Tag aus dem Text (Text: 2020-10-12) | yfinance DHR | **kein_sprung** | 2020-10-12 |  | +0.3% | +0.0% | -0.1% | erste Einreichung 2019-09-06, erster 10-K/10-Q 2020-10-30 | ja | nein | von Hand ansehen |
| PFE (78003) | Viatris | 2020-11-17 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance PFE | **faktor_fraglich** | 2020-11-17 | 1.0540 | +3.0% | +0.0% | +1.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| MRK (310158) | Organon | 2021-06-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance MRK | **passt** | 2021-06-03 | 1.0480 | +1.1% | +0.0% | +2.1% |  | ja | nein | – |
| DTE (936340) | DT Midstream, Inc.  (DTM)  (CIK 00018420 | 2021-07-01 | 10-12B/A 2021-05-26 (0001193125-21-173224); Ereignis im Fenster (Text: 2022-01-03) | yfinance DTE | **passt** | 2021-07-01 | 1.1750 | +0.9% | +0.0% | +1.4% | erste Einreichung 2021-02-05, erster 10-K/10-Q 2021-08-06 | ja | nein | – |
| BBWI (701985) | Victoria's Secret / Victoria's Secret & Co.  (VSCO)  (CIK 00 | 2021-08-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance BBWI | **passt** | 2021-08-03 | 1.2370 | -0.2% | +0.0% | +2.2% |  | ja | nein | – |
| IP (51434) | Sylvamo | 2021-10-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance IP | **passt** | 2021-10-01 | 1.0560 | +0.7% | +0.0% | +0.6% |  | ja | nein | – |
| IBM (51143) | Kyndryl | 2021-11-04 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance IBM | **passt** | 2021-11-04 | 1.0460 | +1.2% | +0.0% | -0.6% |  | ja | nein | – |
| ADS (1101215) | Loyalty Ventures Inc.  (CIK 0001870997) | 2021-11-08 | 10-12B/A 2021-10-14 (0001104659-21-125953); Ereignis im Fenster (Text: 2021-11-08) | yfinance BFH | **passt** | 2021-11-08 | 1.2530 | +0.9% | +0.0% | +2.2% | erste Einreichung 2021-07-15, erster 10-K/10-Q 2021-11-24 | nein | nein | – |
| EXC (1109357) | Constellation Energy | 2022-02-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance EXC | **passt** | 2022-02-02 | 1.4020 | -0.5% | +0.0% | +3.9% |  | ja | nein | – |
| ZBH (1136869) | ZimVie / ZimVie Inc.  (ZIMV)  (CIK 0001876588) | 2022-03-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance ZBH | **passt** | 2022-03-01 | 1.0300 | +1.0% | +0.0% | +0.5% |  | ja | nein | – |
| T (732717) | Warner Bros. Discovery | 2022-04-11 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance T | **faktor_fraglich** | 2022-04-11 | 1.3240 | +3.6% | +0.0% | +7.7% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| FBHS (1519751) | MasterBrand | 2022-12-15 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance FBIN | **faktor_fraglich** | 2022-12-15 | 1.1700 | -3.5% | +0.0% | +8.9% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| TT (1466258) | MasterBrand, Inc.  (MBC)  (CIK 000194136 | 2022-12-15 | 10-12B/A 2022-11-22 (0001193125-22-290185); Ex-Tag aus dem Text (Text: 2022-12-15) | yfinance TT | **kein_sprung** | 2022-12-15 |  | -1.5% | +0.0% | -3.2% | erste Einreichung 2022-08-17, erster 10-K/10-Q 2023-03-10 | ja | nein | von Hand ansehen |
| GE (40545) | GE HealthCare / GE Healthcare Holding LLC  (GEHC)  (CIK  | 2023-01-04 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance GE | **faktor_fraglich** | 2023-01-04 | 1.2810 | +3.1% | +0.0% | +5.8% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| LH (920148) | Fortrea / Fortrea Holdings Inc.  (FTRE)  (CIK 0001 | 2023-07-03 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance LH | **passt** | 2023-07-03 | 1.1640 | -0.6% | +0.0% | +0.8% |  | ja | nein | – |
| BWA (908255) | PHINIA / PHINIA INC.  (PHIN)  (CIK 0001968915) | 2023-07-05 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance BWA | **passt** | 2023-07-05 | 1.1360 | +1.0% | +0.0% | -1.7% |  | ja | ja | – |
| DHR (313616) | Veralto / Veralto Corp  (VLTO)  (CIK 0001967680) | 2023-10-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance DHR | **passt** | 2023-10-02 | 1.1280 | -0.4% | +0.0% | -2.8% |  | ja | nein | – |
| K (55067) | WK Kellogg / WK Kellogg Co  (KLG)  (CIK 0001959348) | 2023-10-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | tiingo K | **doppelt** | 2023-10-02 | 1.0650 | +6.2% | +6.6% | -6.0% |  | ja | nein | Index-Nachbau; Prognose V1 Labels und Kursmerkmale |
| MMM (66740) | Solventum | 2024-04-01 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance MMM | **passt** | 2024-04-01 | 1.1960 | +2.7% | +0.0% | +6.0% |  | ja | nein | – |
| GE (40545) | GE Vernova / GE Vernova LLC  (GEV)  (CIK 0001996810) | 2024-04-02 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance GE | **passt** | 2024-04-02 | 1.2530 | +0.4% | +0.0% | -2.5% |  | ja | nein | – |
| ILMN (1110803) | GRAIL | 2024-06-24 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance ILMN | **passt** | 2024-06-25 | 1.0280 | +0.9% | +0.0% | +2.4% |  | nein | nein | – |
| J (52988) | Amentum / Amazon Holdco Inc.  (AMTM)  (CIK 0002011 | 2024-09-30 | Bestandsaufnahme 21.12.2026; Ex-Tag fest | yfinance J | **passt** | 2024-09-30 | 1.1970 | +1.0% | +0.0% | +0.7% |  | ja | nein | – |

## Ohne bestimmbaren Prüftag

| Mutter | Tochter | Form 10 | Grund | Tochter danach |
| --- | --- | --- | --- | --- |
| HWM (4281) | Arconic Rolled Products Corp  (CIK 00017 | 10-12B/A 2020-02-13 | kein Ereignis, keine Dividende und kein Ex-Tag im Fenster | erste Einreichung 2019-10-30, erster 10-K/10-Q 2020-03-30 |
| HWM (4281) | Alcoa Upstream Corp  (AA)  (CIK 00016751 | 10-12B/A 2016-10-11 | keine Kursreihe | erste Einreichung 2016-06-29, erster 10-K/10-Q 2016-12-01 |
| VTR (740260) | Hilton Grand Vacations Inc.  (HGV)  (CIK | 10-12B/A 2016-07-07 | kein Ereignis, keine Dividende und kein Ex-Tag im Fenster | erste Einreichung 2016-06-02, erster 10-K/10-Q 2017-03-02 |
| WRK (1732845) | Ingevity Corp  (NGVT)  (CIK 0001653477) | 10-12B/A 2016-04-25 | keine Kursreihe | erste Einreichung 2015-10-06, erster 10-K/10-Q 2016-05-17 |

## Nicht geprüft

- Index-Nachbau 01.01.–30.09.2016 (z. B. Fortive 05.07.2016): ungeprüft, nur benannt.
- Abspaltungen 2012–2016: vorgemerkt vor dem Test der Prognose Version 2, nur Einordnung (PROGNOSE.md, Nachtrag (3)).
- Abspaltungen ohne Form 10 (z. B. über Form S-1/S-4 oder Umtauschangebote) findet nur die Bestandsaufnahme.

Entscheidung über S8b (Korrekturen) bei Jakob.

## Einordnung und Nachrechnung (von Hand, Claude, 21.12.2026; nichts korrigiert)

Dieser Abschnitt ist nicht Teil der Werkzeugausgabe. Er wurde nach dem Lauf von Hand ergänzt: unbereinigte Schlusskurse
aus den Rohreihen (c3, `rohkurse_marktwert.rohreihe`), Tochterkurse aus dem Kurscache, alles bis 31.12.2024.
Gesamtrendite am Ex-Tag = (C_Mutter(t) · Reverse-Split + Σ r · C_Tochter(t)) / C_Mutter(t−1) − 1; „Reihe“ = Rendite der
Kursreihe wie im Backtest. Die Verhältnisse r sind aus dem Gedächtnis und vor S8b an SEC-Belegen zu prüfen.

| Mutter | Ex-Tag | Tochter (r) | Rendite Reihe | Gesamtrendite nachgerechnet | Differenz |
| --- | --- | --- | --- | --- | --- |
| CAG | 2016-11-10 | LW 1/3 | −7,9 % | −7,2 % | −0,7 Pp. |
| MET | 2017-08-07 | BHF 1/11 | +1,0 % | +0,4 % | +0,6 Pp. |
| DD | 2019-04-02 | DOW 1/3 | −0,3 % | +1,5 % | −1,8 Pp. |
| **DD** | **2019-06-03** | CTVA 1/3, Reverse-Split 1:3 | **+17,8 %** | **+10,2 %** | **+7,6 Pp.** |
| **RTX (UTX)** | **2020-04-03** | CARR 1, OTIS 1/2 | **−7,8 %** | **+5,2 %** | **−13,0 Pp.** |
| PFE | 2020-11-17 | VTRS 0,124079 | +1,8 % | +2,0 % | −0,2 Pp. |
| MRK | 2021-06-03 | OGN 1/10 | +2,1 % | +2,3 % | −0,2 Pp. |
| EXC | 2022-02-02 | CEG 1/3 | +3,9 % | +4,7 % | −0,8 Pp. |
| GE | 2023-01-04 | GEHC 1/3 | +5,8 % | +6,3 % | −0,5 Pp. |
| DHR | 2023-10-02 | VLTO 1/3 | −2,8 % | −2,4 % | −0,4 Pp. |
| MMM | 2024-04-01 | SOLV 1/4 | +6,0 % | +4,9 % | +1,1 Pp. |
| GE | 2024-04-02 | GEV 1/4 | −2,5 % | −2,2 % | −0,3 Pp. |

Differenzen bis etwa 2 Pp. entstehen auch bei richtigem Faktor: Yahoo bereinigt mit dem Vortagesschluss
(f = P(t−1) / (P(t−1) − D)), die Nachrechnung reinvestiert zum Ex-Tag. FTV/Vontier und J/Amentum sind nicht
nachgerechnet, weil das Verhältnis nicht gesichert ist.

**Befunde (Kandidaten für S8b, Entscheidung Jakob):**
1. **RTX (UTX) 03.04.2020, Carrier und Otis:** Yahoo-Faktor 1,589. Unbereinigt: UTX am Vortag 86,01 USD; am Ex-Tag
   RTX 49,93 + CARR 16,92 + ½ · OTIS 47,32 = 90,51 USD, also +5,2 %. Die Reihe zeigt −7,8 %: **Scheinverlust −13,0 Pp.**
   Nach Yahoo-Art wäre der Faktor 86,01 / (86,01 − 40,58) = 1,893. S2 sah den Tag nicht, weil er ein Ereignis trägt.
2. **DD 03.06.2019, Corteva mit Reverse-Split 1:3:** Rohreihe 30,52 → 76,10 USD (Split 1/3), dazu ⅓ CTVA zu 24,81 USD.
   Gesamtrendite +10,2 %, Reihe +17,8 %: **Scheingewinn +7,6 Pp.** Nach Yahoo-Art wäre der Faktor 1,372 / 3 = 0,457
   statt 0,4725. Die Eröffnungslücke (+1,7 %) zeigt das nicht.
3. **BIIB 02.02.2017, Bioverativ** (Form 10/A vom 20.12.2016, nur durch die Form-10-Suche gefunden): Die Reihe hat kein
   Ereignis, Lücke −6,4 %, Schluss −6,2 %: **Scheinverlust** etwa in Höhe des Tochteranteils. Bioverativ liegt nicht im
   Cache, deshalb ist das nicht nachgerechnet. S2 fand den Tag nicht.
4. **K 02.10.2023, WK Kellogg (Tiingo-Reihe):** Die Kurse vor dem Ex-Tag sind um 1,065 bereinigt, und am Ex-Tag steht
   zusätzlich eine Dividende von 3,67 USD. Die Tochter zählt doppelt: Die Reihe zeigt eine Gesamtrendite von +0,5 %.
   Unbereinigt ergeben sich (52,50 + 3,67) / 59,51 − 1 = −5,6 %: **Scheingewinn etwa +6,1 Pp.**
5. **Als Dividende gebucht** (JCI Yahoo 31.10.2016; Tiingo: XRX 03.01.2017, VAR 30.01.2017, TGNA 01.06.2017): Die
   Gesamtrendite stimmt. Der Schlusskurs zeigt aber einen Scheinverlust (−7,9 %, −21,1 %, −12,5 %, −35,3 %). Das
   betrifft nur Kursmerkmale: die bekannte Datenschwäche der Prognose V1 (PROGNOSE.md, Nachtrag (3)).
6. **HWM 01.04.2020, Arconic Corp:** In der Kursreihe des Caches fehlt die Ereigniszeile; die Rohreihe führt sie (1,304).
   Die Bereinigung ist aber angewandt (Vortag 16,06 / 1,304 = 12,32). Der Schluss +7,2 % entspricht der Yahoo-Art; die
   Eröffnung 15,40 ist ein Datenfehler. Die Rendite stimmt also praktisch. Ereigniserkennungen auf dieser Reihe (S6,
   Ex-Tag) sehen aber kein Ereignis.

**Ohne Befund oder Grenzfall:** WYN 01.06.2018 (Lücke +3,5 %), T 11.04.2022 (+3,6 %) und FBHS 15.12.2022 (−3,5 %)
liegen knapp über der Toleranz; die Tochter ist nicht im Cache, also nicht nachgerechnet. GE und PFE haben die
Toleranz nur wegen der Tagesbewegung verfehlt (Nachrechnung oben). **Fehltreffer der Form-10-Suche:** DHR/Vontier
(Mutter Fortive, dort „passt“), TT/MasterBrand (Mutter Fortune Brands, dort Grenzfall), BX/Hilton Grand Vacations
(Mutter Hilton, „passt“; der BX-Tag ist eine gewöhnliche Dividende) und VTR/HGV. **Nicht prüfbar:** HWM/Alcoa
01.11.2016 (die Reihe HWM beginnt am Ex-Tag).

**Vollständigkeit:** Die Form-10-Suche fand 21 der 37 bekannten Fälle und 14 weitere, die alle „passt“ ergaben, außer
BIIB. Die bekannten Fälle stammen aus dem Gedächtnis; die Liste ist also nicht nachweislich vollständig. Abspaltungen
ohne Form 10 findet nur die Bestandsaufnahme.

**Betroffene Messungen (nur benannt, nichts neu bewertet):**
- Backtest A (c3-Basis) hielt keinen der Befundtitel am Ex-Tag, nur WYN (Grenzfall).
- Der Index-Nachbau enthält RTX, DD, BIIB, K und HWM.
- Die Prognose V1 (eingefroren) enthält in den Labels und Kursmerkmalen der betroffenen Quartale RTX, DD, BIIB und K.
  Die Fälle aus Punkt 5 betreffen dort nur die Kursmerkmale.
- Die Gewichte und die Wirkung in Prozentpunkten werden erst in S8b gerechnet.
