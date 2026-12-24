# Test ręczny w panelu testowego HA: formularz domu i przeniesienie granic korekty (faza 4 zmiany parameter-registry, kroki 4.5-4.8)

- Data i godzina: 2026-12-23, od ok. 22:09 do ok. 22:29 CET.
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 4). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana.
- Stan odczytywany z WebSocket panelu (stan wpisu, podwpisy, `repairs/list_issues`, subskrypcja stanu wpisu), z treści okien dialogowych, ze zrzutów ekranu, z plików i z dziennika. Pliki edytowane tylko przy zatrzymanym HA.
- Na czas testu w `configuration.yaml` włączono dziennik DEBUG integracji.
- Z dzienników poniżej pominięto linie pomocniczej integracji `pm009_probe` i ostrzeżenie HA o integracji niestandardowej.

## Wyniki

| Przypadek | Wynik |
|---|---|
| A (4.5). przeniesienie granic korekty i restart | zaliczony |
| B (4.6). zapis w pięciu grupach, ponowne otwarcie, restart | zaliczony |
| C (4.7). granica bezpieczeństwa i nastawa równa granicy | zaliczony |
| D (4.8). odstęp cyklu 1 minuta bez restartu | zaliczony |
| E1 (dodatkowy). dwie odrzucone wartości naraz | zaliczony |
| E2 (dodatkowy). uszkodzony parametr domu | zaliczony |
| E3 (dodatkowy). wygląd: liczby, jednostki, nazwy menu | zaliczony, z drobnymi uwagami niżej |

W żadnym z zachowanych dzienników (po A, przed restartem w B, po D, po E2) nie ma `Traceback`.

## Odstępstwa i uwagi (wszystkie drobne)

1. Interfejs panelu jest po polsku, a teksty integracji po angielsku (jest tylko `en.json`), więc w jednym oknie stoją obok siebie np. „Comfort” i „Zatwierdź”.
2. Pola liczbowe pokazują przecinek dziesiętny („0,6”), a opisy pod polami i komunikaty błędów kropkę („From 0.1 to 1 °C”, „23.5 °C”).
3. Zmiana nastawy, inaczej niż zapis parametrów domu, rozpoczyna liczenie cyklu od nowa (wniosek z czasu pierwszego cyklu, patrz D; zdarzeń wpisu przy tym zapisie nie zebrano w raporcie).
4. Po udanym zapisie grupy z uszkodzoną wcześniej wartością lista `skipped` w pliku ustawień jest pusta, więc surowa uszkodzona wartość znika z pliku; w historii zostaje wpis `damaged` bez wartości.

## Stan wyjściowy (przed restartem z nowym kodem)

- Wpis: opcje `offset_lower` -0.5, `offset_upper` 1.5, `setpoint` 21.0, `minor_version` 1, 13 podwpisów. Domyślne granice z katalogu to -1,0 i 1,0, więc wartości są inne niż domyślne.
- Plik ustawień: `version` 0, puste `home`, `zones`, `history`.
- „Configure” w starym kodzie: jedno okno „Regulator settings” z trzema polami: „Setpoint” 21, „Lowest comfort correction” -0,5, „Highest comfort correction” 1,5.
- Kopia katalogu po zatrzymaniu HA: `.dev/ha-dev/config.bak-p4-2026-12-23`.

## A (4.5). Przeniesienie granic korekty: zaliczony

Pierwszy start z nowym kodem (22:10:28):

- Panel: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.
- „Configure”: menu „Regulator settings” z pozycjami „Setpoint” i „Parameters of the home”.
- Formularz „Setpoint”: tylko pole „Setpoint” = 21.
- Menu „Parameters of the home”: „Comfort”, „Basic control”, „Valve and safety”, „Protection of the thermal mass”, „Model and AI”.
- „Comfort”: „Lowest comfort correction” -0,5, „Highest comfort correction” 1,5.
- Wpis w pliku: opcje `{'setpoint': 21.0}`, `minor_version` 2.
- Plik ustawień: `version` 1; `home.offset_lower` = -0.5 i `home.offset_upper` = 1.5, obie z `value_source: migration`; dwa wpisy historii z `source: migration`.

Kolejny restart (22:11): plik ustawień identyczny (`diff` bez różnic), opcje i `minor_version` bez zmian, historia bez nowych wpisów.

## B (4.6). Zapis w pięciu grupach: zaliczony

| Grupa | Pole | Było | Wpisano | Po ponownym otwarciu | Po restarcie |
|---|---|---|---|---|---|
| Comfort | Tolerance | 0,5 | 0,6 | 0,6 | 0,6 |
| Basic control | Lead | 20 | 30 | 30 | 30 |
| Valve and safety | Shortest open time | 20 | 25 | 25 | 25 |
| Protection of the thermal mass | Interval | 3 | 4 | 4 | 4 |
| Model and AI | Heating time | 20 | 25 | 25 | 25 |

Po każdym zapisie panel pokazał „Sukces”, „Opcje pomyślnie zapisane”.

Wpis się nie przeładował: subskrypcja `config_entries/subscribe`, założona przed pierwszym zapisem, przez wszystkie pięć zapisów miała tylko stan początkowy (`2026-12-23T21:12:22.326Z`, `loaded`); ostatni odczyt 21:14:53Z.

Plik ustawień przed restartem: `version` 6, pięć wpisów historii z `source: administrator` (`tolerance` 0.6, `base_lead` 30.0, `min_open_time` 25.0, `mass_protection_interval` 4.0, `heating_time` 25.0). Po restarcie (22:15) plik identyczny.

## C (4.7). Granica bezpieczeństwa i nastawa: zaliczony

1. Formularz „Setpoint”: wpisano 23.5, „Opcje pomyślnie zapisane”.
2. „Valve and safety”, „Safety limit” 23.0: odrzucone, komunikat przy polu: „The safety limit must be higher than the setpoint of 23.5 °C.”
3. „Safety limit” 24.0: zapisane.
4. Formularz „Setpoint”, 24.0: odrzucone, komunikat przy polu: „The setpoint must be lower than the safety limit of 24 °C.”
5. Narzędzia, Akcje, `predictive_regulator.set_setpoint` z `setpoint` 24.0: odrzucone, komunikat: „The setpoint must be lower than the safety limit of 24 °C.”

Po próbach: opcje wpisu `{'setpoint': 23.5}`, w pliku ustawień `safety_limit` 24.0.

## D (4.8). Odstęp cyklu 1 minuta: zaliczony

„Basic control”, „Cycle interval” zmieniony z 5 na 1 ok. 22:22:05 (`changed_at` 21:22:05.415Z), bez restartu.

```text
2026-12-23 22:21:34.334+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 1 ran at 2026-12-23T21:21:34.334608+00:00
2026-12-23 22:23:05.420+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 2 ran at 2026-12-23T21:23:05.420562+00:00
2026-12-23 22:24:05.426+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 3 ran at 2026-12-23T21:24:05.426340+00:00
2026-12-23 22:25:05.432+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 4 ran at 2026-12-23T21:25:05.432106+00:00
2026-12-23 22:26:05.437+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 5 ran at 2026-12-23T21:26:05.437030+00:00
2026-12-23 22:27:05.439+01:00 DEBUG (MainThread) [custom_components.predictive_regulator] Cycle 6 ran at 2026-12-23T21:27:05.439781+00:00
```

Cykl 1 to ostatni sprzed zmiany (przy odstępie 5 min). Pierwszy po zmianie przyszedł minutę po zapisie, kolejne co 60 s. Numeracja biegnie dalej, więc wpis się nie przeładował.

## E1. Dwie odrzucone wartości: zaliczony

„Model and AI”: „Heating time” 31 (zakres 15-30), „Cooling time” 91 (zakres 30-90), „Zatwierdź”. Oba pola zaznaczone:

- przy „Heating time”: „The value lies outside its range. The nearest end of the range is 30.”
- przy „Cooling time”: „This value is refused too. Correct the other refused fields and submit to see the reason.”

Okno zamknięto bez zapisu.

## E2. Uszkodzony parametr domu: zaliczony

Przy zatrzymanym HA wstawiono do `data.home`: `"valve_delay": {"value": 99, "range": null, "value_source": "administrator", "range_source": null, "changed_at": "2026-12-23T12:00:00+00:00", "changed_version": 1}`.

```text
2026-12-23 22:27:24.126+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter valve_delay of the home: {'value': 99, 'range': None, 'value_source': 'administrator', 'range_source': None, 'changed_at': '2026-12-23T12:00:00+00:00', 'changed_version': 1}
```

- Po starcie przy „Valve delay” (wartość 5): „The stored value was invalid and is not used. Check the value shown and submit.”
- Zapis odrzucony z powodu innego pola („Safety limit” 23.0): komunikat o granicy przy tym polu, ostrzeżenie przy „Valve delay” zostało.
- Udany zapis („Safety limit” 24.0) i ponowne otwarcie: ostrzeżenia nie ma.
- Plik: `version` 9, `valve_delay` nie ma w `home`, `skipped` puste, ostatni wpis historii to `valve_delay` z `source: damaged`.

## E3. Wygląd: zaliczony

- W widzianych komunikatach liczby są wstawione, bez nawiasów klamrowych.
- Pola mają jednostki (°C, °C/%, %, min, h, 1/h).
- Menu mają czytelne nazwy.
- Komunikaty błędów HA rysuje nad polem, którego dotyczą.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p4-2026-12-23`. `config` przywrócony przez `cp -a` z `config.bak-p4-2026-12-23` (`diff -rq` bez różnic przed startem); kopia zostaje.
- Po starcie (22:28): wpis `loaded`, 13 podwpisów, 0 zgłoszeń, opcje `{'setpoint': 21.0}`, `minor_version` 2, w pliku ustawień `offset_lower` -0.5 i `offset_upper` 1.5 z `value_source: migration`. `configuration.yaml` bez sekcji `logger`.

## Czego nie sprawdzono

- Pozostałych parametrów każdej grupy poza wymienionymi i zapisu samych zakresów.
- Komunikatów błędów innych niż przytoczone.
- Konsoli przeglądarki, jasnego motywu, wąskiego ekranu.
