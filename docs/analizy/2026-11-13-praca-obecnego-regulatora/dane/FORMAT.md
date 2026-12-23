# Dane analizy: format, pochodzenie, braki

Dane wejściowe analizy [pracy obecnego regulatora](../README.md). Skrypty, które je czytają: `tools/thermal_analysis/` (README narzędzia opisuje też klucze konfiguracji). Pliki nie zawierają adresu, sekretów, tokenów ani nazwy miejscowości.

| Plik | Zawartość | Skąd | Okres |
|---|---|---|---|
| `historia_ha.txt.gz` | historia stanów i statystyki godzinowe HA | WebSocket API HA, przeglądarka zalogowana przez właściciela | stany od 2026-11-03, statystyki od 2026-10-01, do 2026-11-13 ok. 13:17 UTC |
| `pogoda.csv` | pogoda modelowa Open-Meteo, prognoza z danymi wstecz | Open-Meteo forecast API (`past_days=21`), GET | 2026-10-23 00:00Z → 2026-11-13 13:00Z, 518 godzin |
| `pogoda_archive.csv` | pogoda modelowa Open-Meteo, reanaliza | Open-Meteo archive API, GET | 2026-10-20 00:00Z → 2026-11-13 13:00Z, 590 godzin |
| `encje.csv` | słownik 61 encji użytych w analizie | rejestr encji i zrzut stanu HA (odczyt przez SSH, tylko odczyt) | stan z 2026-11-13 |
| `konfiguracja-regulatora.yaml` | wyciąg 7 automatyzacji ogrzewania z `automations.yaml` | plik konfiguracji HA, tylko odczyt | stan z 2026-11-13 |
| `analysis_config.json` | konfiguracja analizy: encje, strefy, okresy, ręczne etykiety zdarzeń, parametry metod, parametry eksportu | napisana ręcznie | — |

## `historia_ha.txt.gz`

Tekst w UTF-8 skompresowany gzip, jeden rekord w linii, pola rozdzielone `|`:

```
entity_id|epoch_utc|stan
entity_id|epoch_utc|stan|a1,a2,...                 encje z atrybutami
STAT:statistic_id|epoch_utc_poczatku_godziny|mean,min,max
```

- `epoch_utc` to pełne sekundy UTC. Stan jest zapisany tak, jak podaje HA (`on`, `off`, liczba, `unavailable`, `unknown`).
- Atrybuty mają kolejność z `export.attributes` w `analysis_config.json`: `temperature`, `current_temperature`, `hvac_action`, `cloud_coverage`, `wind_speed`, `humidity`. Puste pole oznacza brak atrybutu. Dla termostatu atrybut 1 to nastawa; dla encji pogody atrybut 1 to temperatura zewnętrzna, 4 zachmurzenie, 5 prędkość wiatru.
- 26 536 rekordów: stany 38 encji oraz 7 315 linii statystyk godzinowych dla 7 wielkości (temperatura i wilgotność obu stref, pochodne z 15 min, moc gniazda).
- Lista encji i statystyk: sekcja `export` w `analysis_config.json` (35 encji stanów, 3 encje z atrybutami, 7 statystyk).
- Pobranie: dwa zapytania tylko do odczytu przez istniejącą sesję panelu HA (`history/history_during_period`, `recorder/statistics_during_period`). Ten plik powstał przed `tools/thermal_analysis/export_history.js`; skrypt odtwarza jego format i ma zastąpić pobranie ręczne.
- sha256: `32f660473a782bf9714185c75bf0996f8f833e4bd0e2519875777c1aa4bee2bd`.

## `pogoda.csv` i `pogoda_archive.csv`

CSV z nagłówkiem, jedna godzina w wierszu, czas UTC.

- Kolumny: `ts_utc`, `ts_local` (Europe/Warsaw, z przesunięciem), potem zmienne z jednostką w nawiasie: `temperature_2m[°C]`, `relative_humidity_2m[%]`, `dew_point_2m[°C]`, `cloud_cover[%]`, `cloud_cover_low[%]`, `shortwave_radiation[W/m²]`, `direct_radiation[W/m²]`, `diffuse_radiation[W/m²]`, `direct_normal_irradiance[W/m²]`, `wind_speed_10m[m/s]`, `wind_direction_10m[°]`, `wind_gusts_10m[m/s]`, `precipitation[mm]`, `surface_pressure[hPa]`. Ostatnia kolumna `zrodlo` opisuje zapytanie (nowe pliki z `fetch_weather.py` mają w tym miejscu `source`; analiza czyta obie nazwy).
- Lokalizacja: współrzędne miejscowości zaokrąglone do 2 miejsc (`weather` w `analysis_config.json`), bez adresu. Siatka reanalizy leży kilka kilometrów dalej.
- Promieniowanie to średnia z godziny poprzedzającej znacznik czasu (konwencja Open-Meteo).
- Ponowne pobranie: `tools/thermal_analysis/fetch_weather.py`.

## `encje.csv`

CSV z nagłówkiem: `entity_id`, `nazwa`, `strefa_pomieszczenie`, `rola`, `jednostka`, `zrodlo_ustalenia`. Lista ręcznie zestawiona z rejestru encji, zrzutu stanu i konfiguracji helperów. Skrypty analizy jej nie czytają; to słownik dla czytelnika i dla kolejnych analiz.

## `konfiguracja-regulatora.yaml`

Wyciąg automatyzacji zaworów obu stref: główne kontrolery stanu, ochrona masy względem pochodnych, okresowe otwarcia po postoju i wyłączona predykcyjna ochrona przed przegrzaniem. Opcje termostatów (tolerancje 0,1 °C, cykl i przerwa 30 min, zakres nastawy 23-24 °C) nie są w tym pliku; analiza bierze potrzebne wartości z `analysis_config.json` (`control`, progi w `zones`). Kryterium wyciągu: automatyzacje z `automations.yaml`, które odwołują się do encji z sekcji `zones` w `analysis_config.json` (zawory, flagi sterujące, czujniki temperatury, pochodne, termostaty). W tym pliku jest ich 7 (`id`: 1767488808567, 1767601890753, 1767604224038, 1767619064494, 1767619702569, 1767619995827, 1768642329566). Pierwotny wycinek kończył się wiszącą linią `- id:` ósmej, niezwiązanej automatyzacji (furtka); linię usunięto 2026-11-13, reszta pliku jest bez zmian. Plik przeszukano pod kątem sekretów, tokenów, haseł, `!secret`, adresów URL i IP, `notify`, `device_id` i nazwy miejscowości. Nic nie znaleziono.

sha256 po usunięciu linii: `ce59184058350a1630773091b7f94ed0b930223c95fbd76442d5c2d966f27793`.

## `analysis_config.json`

Wszystko, co dotyczy tej instalacji, a nie metody: encje stref, role stref, pasmo ±0,5 °C, tolerancja termostatu 0,1 °C, granice okresów BEFORE i FULL, strefa czasowa Europe/Warsaw, okno kominka (ręczna etykieta na podstawie wykrycia w `a5_fireplace.py`), okna kontroli po recenzji, współrzędne pogody i parametry eksportu historii. Czas bez przesunięcia jest lokalny, czas z `Z` to UTC.

## Znane braki

- **Retencja recordera ok. 10 dni.** W konfiguracji HA nie ma sekcji `recorder:`, więc obowiązuje domyślne `purge_keep_days` = 10 (wniosek z konfiguracji, zgodny z danymi: najstarszy stan z 2026-11-03). Starszych stanów nie da się już pobrać. Statystyki godzinowe zostają dłużej.
- **Czujniki temperatury przed 2026-11-06 ok. 09:00 UTC** są niewiarygodne (wymiana baterii). Statystyki godzinowe do 05.11 są nieświeże, z wieloma godzinami bez zmiany.
- **Przed 2026-11-10 07:45 UTC zawory stały włączone** (stara konfiguracja). Obecny łańcuch sterowania działa od tej chwili.
- **HA zapisuje tylko zmiany wartości**, więc odstęp między rekordami to odstęp między zmianami, a nie między raportami czujnika.
- **Brak czujników:** temperatury podłogi, temperatury czynnika, fizycznej temperatury zewnętrznej, nasłonecznienia, obecności w strefie dziennej, mocy komputera, otwarcia okien. Czujnik obecności i światła w gabinecie jest odłączony (brak wierszy). Jedyne gniazdo z pomiarem mocy (rekuperator) pokazuje 0 W.
- **Kocioł:** tylko ręcznie spisywane liczniki palnika; brak danych o krzywej i nocnym obniżeniu.
- **Dwie linie ze stanem `undefined`** (pierwsze wiersze dwóch świateł pokoju dziennego) to ślad pierwotnego eksportu. Analiza tych encji nie używa.
- **Pogoda jest modelowa**, dla punktu siatki. Ostatnie dni reanalizy mogą być uzupełnione prognozą; nie sprawdzono, od kiedy. Zestawy forecast i archive różnią się w zachmurzeniu (r = 0,70).
