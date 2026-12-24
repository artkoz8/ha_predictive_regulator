# Test ręczny w panelu testowego HA: zgłoszenia w Naprawach (faza 6 zmiany parameter-registry, krok 6.4)

- Data i godzina: 2026-12-24, od ok. 00:30 do ok. 00:39 CET (godziny z dziennika HA).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 6). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Interfejs po polsku.
- Formularze wypełniano i zatwierdzano w panelu. WebSocket panelu służył tylko do odczytu (stan wpisu, podwpisy, `repairs/list_issues`). Pliki edytowano tylko przy zatrzymanym HA.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. wpis załadowany, 13 podwpisów, 0 zgłoszeń | zaliczony |
| A (6.4). jedna uszkodzona wartość domu | zaliczony |
| B1 (dodatkowy). parametr domu, parametr strefy i cała strefa naraz | zaliczony, z uwagą o ostrzeżeniach w formularzu strefy |
| B2 (dodatkowy). wartości, które się wykluczają | zaliczony |
| B3 (dodatkowy). wartość wyuczona na granicy | zaliczony |
| B4 (dodatkowy). plik o złej budowie | zaliczony |
| B5 (dodatkowy). wygląd zgłoszeń | zaliczony, z drobnymi uwagami |

W dziennikach wszystkich przebiegów z testu (A i B1-B4) nie ma ani jednego `Traceback`.

## Odstępstwa i uwagi

1. Formularz strefy przy jednej uszkodzonej wartości („Hysteresis”) pokazuje to samo ostrzeżenie nad trzema polami: „Hysteresis”, „Hysteresis: range from” i „Hysteresis: range to”. Zakresu nie uszkodzono (w pliku `range: null`). W formularzu domu przy uszkodzonym „Valve delay” ostrzeżenie jest jedno.
2. W strefie ostrzeżenie mówi „Check the value shown and submit.”, a pole jest puste. Wartość domu stoi tylko w opisie pod polem.
3. Po uszkodzeniu całej strefy „Nocna” ostrzeżenie stoi nad każdym widzianym polem grupy „Comfort” (widziano cztery pierwsze pola).
4. Teksty zgłoszeń są po angielsku i każą wybrać „Configure”. W polskim interfejsie to przycisk z samą ikoną koła zębatego, z etykietą „Konfiguruj”. Nazwy menu i grup („Parameters of the home”, „Parameters of a zone”, „Valve and safety”, „Basic control”, „Protection of the thermal mass”, „Model and AI”) zgadzają się z menu.
5. Nazwa odłożonego pliku w zgłoszeniu łamie się na dwa wiersze w środku daty.

## Krok 0

- Kopia katalogu po zatrzymaniu HA: `.dev/ha-dev/config.bak-p6-2026-12-24` (`diff -rq` bez różnic).
- Plik ustawień przed testem: `version` 1, `home.offset_lower` -0.5, `home.offset_upper` 1.5, puste `zones`, `skipped` puste, `rebuilt_from` null.
- Po restarcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.

## A (6.4). Jedna uszkodzona wartość: zaliczony

1. W panelu zapisano: dom „Tolerance” 0.6 i „Safety limit” 24, strefa „Dzienna” „Hysteresis” 0.25. W pliku (`version` 4): `home.tolerance` 0.6, `home.safety_limit` 24.0, `zones.<Dzienna>.base_hysteresis` 0.25.
2. Przy zatrzymanym HA dodano `home.valve_delay` z `value` 99.
3. Dziennik po starcie:

```text
2026-12-24 00:32:26.060+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter valve_delay of the home: {'value': 99, 'range': None, 'value_source': 'administrator', 'range_source': None, 'changed_at': '2026-12-23T12:00:00+00:00', 'changed_version': 1}
```

4. Jedno zgłoszenie (ostrzeżenie), klucz `damaged_parameters`:

> **Some stored parameters are damaged**
> The stored data of these parameters could not be read, so it is not used: the home takes the default and a zone takes the value of the home.
> - Parameters of the home > Valve and safety > Valve delay
>
> For each of them select Configure on the integration page, open the form named, check the value and submit.

5. Pozostałe wartości w formularzach: „Tolerance” 0,6; korekty -0,5 i 1,5; „Safety limit” 24; „Hysteresis” strefy „Dzienna” 0,25.
6. Drogą ze zgłoszenia („Konfiguruj”, „Parameters of the home”, „Valve and safety”): „Valve delay” 5, nad polem „The stored value was invalid and is not used. Check the value shown and submit.”
7. Zapis bez zmian: „Opcje pomyślnie zapisane”. Liczba zgłoszeń od razu 0, wpis `loaded`, bez restartu.
8. Plik (`version` 5): `skipped` puste, `valve_delay` nie ma w `home`, ostatni wpis historii `valve_delay` z `source: damaged`.
9. Po kolejnym restarcie: 0 zgłoszeń, w dzienniku brak linii rejestru.

## B1. Trzy uszkodzenia naraz: zaliczony

W pliku: `home.valve_delay` 99, `zones.<Dzienna>.base_hysteresis` 99, `zones.<Nocna>` = `"broken"`.

Jedno zgłoszenie, klucz `damaged_parameters_and_zones`:

> **Some stored parameters are damaged**
> The stored data of these parameters could not be read, so it is not used: the home takes the default and a zone takes the value of the home.
> - Parameters of the home > Valve and safety > Valve delay
> - Parameters of a zone > Dzienna > Basic control > Hysteresis
>
> For each of them select Configure on the integration page, open the form named, check the value and submit.
>
> The stored data of these zones could not be read at all: "Nocna". All their own values are lost, so they take the values of the home. Choose Parameters of a zone and the zone, set its own values and submit any group of its parameters.

Kolejne zapisy, bez restartu:

1. Po zapisie „Valve and safety” domu z listy znika pozycja domu. Zostają „Dzienna” i „Nocna”.
2. Po zapisie „Basic control” strefy „Dzienna” zgłoszenie zmienia klucz na `damaged_zones`:

> **Stored parameters of a zone are damaged**
> The stored data of these zones could not be read: "Nocna". All their own values are lost, so they take the values of the home. Select Configure on the integration page, choose Parameters of a zone and the zone, set its own values and submit any group of its parameters.

3. Po zapisie „Comfort” strefy „Nocna” (bez zmian): 0 zgłoszeń.

Dziennik miał trzy ostrzeżenia rejestru: o `base_hysteresis` strefy, o całej strefie (`Ignoring damaged zone 01MAG05CMA3PWKT2G8TFTKXRB0: broken`) i o `valve_delay` domu.

## B2. Wartości, które się wykluczają: zaliczony

W pliku: `home.min_pulse` 40. Jedno zgłoszenie, klucz `mass_shorter_than_pulse`:

> **The protection of the thermal mass is shorter than a heating pulse**
> "Length" of the home is 20 min, shorter than "Shortest heating pulse" of 40 min. To correct one of the two, select Configure on the integration page and choose Parameters of the home: "Length" is in Protection of the thermal mass, "Shortest heating pulse" in Valve and safety.

W „Valve and safety” „Shortest heating pulse” zmieniono z 40 na 20, zapisane, 0 zgłoszeń.

## B3. Wartość wyuczona na granicy: zaliczony

W pliku: `home.prediction_horizon` `value` 90, `value_source` `learned`. Jedno zgłoszenie, klucz `reached_upper`:

> **"Prediction horizon" reached the upper end of its range**
> The regulator tuned "Prediction horizon" of the home to 90 min, the upper end of its range from 60 min to 90 min, so it cannot go any higher. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then Model and AI.

W „Model and AI” „Prediction horizon: range to” zmieniono na 100, zapisane, 0 zgłoszeń. Plik: `value` 90.0, `range` [60.0, 100.0], `value_source` nadal `learned`.

## B4. Plik o złej budowie: zaliczony

Treść pliku ustawień: `{}`.

```text
2026-12-24 00:36:42.552+01:00 ERROR (SyncWorker_0) [custom_components.predictive_regulator.parameter_store] /config/.storage/predictive_regulator.parameters holds no parameter registry; the file is kept as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-23T23:36:42.552517+00:00 and every parameter has its default
```

Jedno zgłoszenie, klucz `rebuilt_registry`:

> **The parameter file was damaged**
> The file of the parameters could not be used, so every parameter of the home and of the zones has its default value, also the safety limits. The damaged file is kept in the .storage folder of the configuration as `predictive_regulator.parameters.corrupt.2026-12-23T23:36:42.552517+00:00`. Select Configure on the integration page, choose Parameters of the home, set the values you need and submit a group; this issue then disappears. Then set the own values of the zones again.

- Odłożony plik jest w `.storage`.
- Po restarcie zgłoszenie jest nadal (nowy plik: `version` 0, puste `home` i `zones`, `rebuilt_from` z nazwą pliku).
- Zapis „Valve and safety” domu bez zmian („Safety limit” domyślne 26,5): 0 zgłoszeń, `rebuilt_from` null.

## B5. Wygląd: zaliczony

- Lista w zgłoszeniu zbiorczym jest wypunktowana i czytelna, nazwa strefy stoi w cudzysłowie.
- W widzianych tekstach nie ma nawiasów klamrowych.
- Drogi z tekstów zgadzają się z nazwami w menu, uwaga 4.
- Zrzuty i kopie plików ustawień oraz dzienników: `/private/tmp/claude-501/s/903289361791/scratchpad/p6-test/` (katalog tymczasowy, może zniknąć po restarcie Maca).

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p6-2026-12-24`. `config` przywrócony przez `cp -a` z `config.bak-p6-2026-12-24` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.

## Czego nie sprawdzono

- Zgłoszeń o wartości poza zakresem (`out_of_range`), o granicy dolnej, o granicy bezpieczeństwa i o progu weta.
- Zgłoszeń o granicy i o wykluczających się wartościach dla strefy.
- Usunięcia strefy przy czekającym zgłoszeniu i wyładowania wpisu.
- Przycisku „Ignoruj”, jasnego motywu i wąskiego ekranu.
