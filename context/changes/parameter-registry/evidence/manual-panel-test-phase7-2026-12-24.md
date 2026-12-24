# Test ręczny w panelu testowego HA: poprawki przed MR (faza 7 zmiany parameter-registry, kroki 7.9–7.13)

- Data i godzina: 2026-12-24, od ok. 12:14 do ok. 12:22 CET (godziny z dziennika HA).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 7). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własne karty, zamknięte po teście. Interfejs po polsku.
- „Ignoruj”, formularze, usunięcie urządzenia i zmianę pomieszczenia wykonano w panelu. WebSocket panelu służył tylko do odczytu. Pliki edytowano tylko przy zatrzymanym HA. Restarty: `stop -t 90` i `up -d` usługi `ha-dev`.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. wpis załadowany, 13 podwpisów, 0 zgłoszeń | zaliczony |
| A (7.9). nowe uszkodzenie odkrywa zignorowane zgłoszenie o ustawieniach | zaliczony |
| B (7.10). to samo dla zgłoszenia o odtworzonym pliku | zaliczony |
| C (7.11). wartość wyuczona na skrajnej i na zwykłej granicy | zaliczony |
| D (7.12). teksty o uszkodzonej strefie, odtworzonym pliku, strefie poza zakresem | zaliczony |
| E (7.13). nazwa strefy w menu grup, menu domu i główne bez opisu | zaliczony |
| F. zgłoszenie o pozycji instalacji po przeniesieniu kodu | zaliczony |

W dziennikach wszystkich przebiegów i w `docker logs` z czasu testu nie ma ani jednego `Traceback`.

## Odstępstwa i uwagi

Żadne kryterium nie zostało naruszone. Drobne obserwacje:

1. W formularzu strefy przy jednej uszkodzonej wartości („Hysteresis”) ten sam tekst błędu stoi trzy razy: nad wartością i nad oboma końcami zakresu, choć zakres nie był uszkodzony. Plan tego wymaga („wszystkie pola uszkodzonego parametru”).
2. Nazwa odłożonego pliku w zgłoszeniu łamie się na dwa wiersze w środku daty.
3. Teksty integracji są po angielsku przy polskim interfejsie.

## Krok 0

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p7-2026-12-24` (`diff -rq` bez różnic).
- Po restarcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń. Rejestr zgłoszeń pusty.

## A (7.9). Wilgotność odniesienia, potem granica bezpieczeństwa

1. `home.humidity_reference.value` = 999, start. Dziennik:

```text
2026-12-24 12:15:25.032+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter humidity_reference of the home: {'value': 999, ...}
```

2. Zgłoszenie (ostrzeżenie):

> **Some stored parameters are damaged**
> The stored data of these parameters could not be read, so it is not used: the home takes the default and a zone takes the value of the home.
> - Parameters of the home > Comfort > Reference humidity
>
> For each of them select Configure on the integration page, open the form named, check the value and submit.

3. Przycisk „Ignoruj” w oknie zgłoszenia. Po zatrzymaniu w `repairs.issue_registry`: `issue_id` `parameter_damaged`, `dismissed_version` `"2026.12.2"`.
4. Zwykły restart: „Obecnie nie ma żadnych problemów do naprawy”. Po „Pokaż ignorowane problemy” zgłoszenie jest na liście jako zignorowane w wersji 2026.12.2.
5. Zatrzymanie, dodatkowo `home.safety_limit.value` = 99, start:

```text
2026-12-24 12:16:31.428+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter safety_limit of the home: {'value': 99, ...}
```

6. Zgłoszenie znów widoczne bez pokazywania zignorowanych, z dwiema pozycjami:

> - Parameters of the home > Comfort > Reference humidity
> - Parameters of the home > Valve and safety > Safety limit

Po kolejnym zatrzymaniu `dismissed_version` = `null`.

## B (7.10). Odtworzony plik

1. Treść pliku ustawień `{}`, start:

```text
2026-12-24 12:16:59.804+01:00 ERROR (SyncWorker_5) [custom_components.predictive_regulator.parameter_store] /config/.storage/predictive_regulator.parameters holds no parameter registry; the file is kept as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-24T11:16:59.803614+00:00 and every parameter has its default
```

2. Zgłoszenie:

> **The parameter file was damaged**
> The file of the parameters could not be used, so every parameter of the home and of the zones went back to its default value, also the safety limits. The damaged file is kept in the .storage folder of the configuration as `predictive_regulator.parameters.corrupt.2026-12-24T11:16:59.803614+00:00`. Select Configure on the integration page, choose Parameters of the home, set the values you need and submit a group; this issue then disappears. Then set the own values of the zones again.

3. „Ignoruj”. Po zatrzymaniu: `parameter_rebuilt`, `dismissed_version` `"2026.12.2"`. Zwykły restart: brak widocznych zgłoszeń, na liście ignorowanych jest to zgłoszenie. `rebuilt_from` bez zmian.
4. Zatrzymanie, usunięte `data.home`, start:

```text
2026-12-24 12:18:00.565+01:00 ERROR (SyncWorker_4) [custom_components.predictive_regulator.parameter_store] ... the file is kept as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-24T11:18:00.564663+00:00 and every parameter has its default
```

5. Zgłoszenie znów widoczne, ten sam tekst z nową nazwą `predictive_regulator.parameters.corrupt.2026-12-24T11:18:00.564663+00:00`.

## C (7.11). Wartości wyuczone na granicach

Przed etapem przywrócono plik ustawień sprzed testu. Wpisane z `value_source` `learned`: dom `veto_threshold` 0, `heating_time` 30, `prediction_horizon` 180 (zakres 60–180); „Dzienna” `veto_threshold` 0; „Nocna” `base_hysteresis` 1.0 (zakres 0.05–1.0). Pięć zgłoszeń:

> **"Veto threshold" reached its lowest possible value**
> The regulator tuned "Veto threshold" of the home to 0 °C. No lower value is allowed, so its range from 0 °C to 0.5 °C cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then Model and AI.

> **"Heating time" reached the upper end of its range** (zwykła granica, tekst dotychczasowy)
> The regulator tuned "Heating time" of the home to 30 min, the upper end of its range from 15 min to 30 min, so it cannot go any higher. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then Model and AI.

> **"Prediction horizon" reached its highest possible value**
> The regulator tuned "Prediction horizon" of the home to 180 min. No higher value is allowed, so its range from 60 min to 180 min cannot be widened upwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then Model and AI.

> **"Veto threshold" reached its lowest possible value in the zone "Dzienna"**
> "Veto threshold" of the zone "Dzienna", tuned by the regulator, is 0 °C. No lower value is allowed, so its range from 0 °C to 0.5 °C cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of a zone, the zone "Dzienna", then Model and AI.

> **"Hysteresis" reached its highest possible value in the zone "Nocna"**
> "Hysteresis" of the zone "Nocna", tuned by the regulator, is 1 °C. No higher value is allowed, so its range from 0.05 °C to 1 °C cannot be widened upwards. To set another value yourself, select Configure on the integration page, choose Parameters of a zone, the zone "Nocna", then Basic control.

## D (7.12). Uszkodzona strefa i strefa poza zakresem

Plik sprzed testu plus: `home.valve_delay` 99, „Dzienna” `base_hysteresis` 99, „Nocna” `prediction_horizon` z samym zakresem 85–90 (`value` i `value_source` puste).

- Formularz „Basic control” strefy „Dzienna”: pola „Hysteresis”, „Hysteresis: range from”, „Hysteresis: range to” są puste (pod polem „Value of the home: 0.15 °C”), a nad każdym stoi:

> The stored value of the zone was invalid and is not used. An empty field takes the value of the home. Enter an own value or leave the field empty, then submit.

- Formularz „Valve and safety” domu: „Valve delay” 5, nad polem dotychczasowy tekst:

> The stored value was invalid and is not used. Check the value shown and submit.

- Oba formularze zamknięto bez zapisu.
- Zgłoszenie o uszkodzonych ustawieniach wymienia „Parameters of the home > Valve and safety > Valve delay” i „Parameters of a zone > Dzienna > Basic control > Hysteresis”.
- Zgłoszenie o strefie poza zakresem (bez zdania o niedostrajaniu):

> **"Prediction horizon" lies outside its range in the zone "Nocna"**
> "Prediction horizon" of the zone "Nocna" is 75 min, outside its range from 85 min to 90 min. To correct the value or the range, select Configure on the integration page, choose Parameters of a zone, the zone "Nocna", then Model and AI. What the zone takes from the home is corrected in Parameters of the home.

- Zdanie zgłoszenia o odtworzonym pliku o powrocie do wartości domyślnych: etap B.

## E (7.13). Menu

- Menu główne „Regulator settings”: „Setpoint”, „Parameters of the home”, „Parameters of a zone”. Bez opisu.
- Menu „Parameters of the home”: pięć grup, bez opisu.
- Menu „Parameters of the zone” po wyborze „Dzienna”: pod tytułem `Own values of the zone "Dzienna".`, niżej pięć grup.

## F. Zgłoszenie o pozycji instalacji

1. W panelu usunięto urządzenie „Zawor 2” (strefa „Nocna”, pomieszczenie „Sypialnia”). Od razu, obok dwóch zgłoszeń z etapu D:

> **Room "Sypialnia" is missing devices**
> The room "Sypialnia" refers to devices that were removed, and works without them (number of devices: 1). Select Reconfigure on the room, check its list of devices and submit.

2. „Change room”: nad listą „A device of this room was removed or has damaged data, so it is not in the list. Check the list and save.”, na liście tylko „Temp 2”.
3. „Zatwierdź”: „The room was changed.”, zgłoszenie znika (zostają dwa z etapu D). Urządzenie „Zawor 2” wróciło dopiero z przywróceniem kopii konfiguracji.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p7-2026-12-24`. `config` przywrócony przez `cp -a` z `config.bak-p7-2026-12-24` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.
- Kopie plików ustawień, rejestru zgłoszeń i dzienników z etapów: `/private/tmp/claude-501/s/903289361791/scratchpad/p7-test/` (katalog tymczasowy, może zniknąć po restarcie Maca). Zrzutów ekranu nie zapisano jako plików w tym katalogu.

## Czego nie sprawdzono

- Przeniesienia offsetu (wpis z `minor_version` 1) przy zignorowanym zgłoszeniu.
- Niezależności obu zgłoszeń (nowa uszkodzona wartość przy zignorowanym zgłoszeniu o pliku) i pliku, którego nie da się zapisać.
- Strefy uszkodzonej w całości i błędu strefy po odrzuconym zapisie. Formularzy z uszkodzeniem nie zatwierdzano.
- Menu strefy bez nazwy („no name”).
- Zakresu rozszerzonego do skraju przy dolnej granicy.
