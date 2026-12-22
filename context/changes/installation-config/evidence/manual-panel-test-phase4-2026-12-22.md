# Test ręczny w panelu testowego HA: obiegi, strefy i urządzenia (faza 4 zmiany installation-config)

- Data i godzina: 2026-12-22, ok. 21:53–22:01 CET; powtórka C.4 ok. 22:04–22:07 CET po restarcie z poprawką.
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2. Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana (użytkownik „Tester”).

## Wyniki

| Punkt | Wynik |
|---|---|
| A. punkt wyjścia | zaliczony |
| B. krok 4.7 (encje pomocnicze) | zaliczony |
| C. krok 4.8 | zaliczony (C.4 w drugiej próbie, po poprawce) |
| D. krok 4.9 | zaliczony |
| E. krok 4.10 | zaliczony |
| F. usuwanie obiegu | zaliczony |

## A. Punkt wyjścia: zaliczony

- Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`: `loaded`, `reason: null`, włączony, 0 podwpisów (`p4-00-strona-integracji-przed.jpg`).
- Opcje: `setpoint: 21.0`, `offset_lower: -0.5`, `offset_upper: 1.5`.
- `/config/home-assistant.log`: 3 linie, wszystkie WARNING ze startu.
- Przed testem HA nie miał żadnego pomocnika.

## B. Krok 4.7: zaliczony

Utworzone przez Ustawienia → Pomocnicy → Szablon, bez akcji sterujących (`p4-01`, `p4-02`). Wszystkie są w rejestrze encji, włączone:

| entity_id | stan | klasa | jednostka |
|---|---|---|---|
| `switch.test_zawor_1` | off | | |
| `switch.test_zawor_2` | off | | |
| `sensor.test_temperatura_1` | 21.5 | temperature | °C |
| `sensor.test_temperatura_2` | 22.0 | temperature | °C |
| `sensor.test_wilgotnosc_1` | 45.0 | humidity | % |

## C. Krok 4.8: zaliczony (C.4 po poprawce)

1. Zaliczony. „Add zone” bez obiegu: „A zone belongs to a heating circuit. Add a heating circuit first.” (`p4-03`).
2. Zaliczony. Obieg „Parter” dodany, „Utworzono konfigurację dla Parter.” (`p4-04`).
3. Zaliczony. Lista obiegów pokazuje „Parter”, nie identyfikator (`p4-05`); strefa „Dzienna” dodana (`p4-06`). Przy jednym obiegu jest on wybrany z góry.
4. Zaliczony (druga próba). W pierwszej próbie wykryto błąd, potem poprawiony: „On” było zaznaczone z góry i zapis bez wyboru zapisywał `open_state: on` (`p4-08`, `p4-10`, `p4-11`; „Zawor 1” usunięto i dodano ponownie z „Off”, `p4-12`).
   - „Zawor 2” z `Test zawor 2`: żaden stan nie jest zaznaczony (`p4-27`). „Zatwierdź” bez wyboru: „Choose the switch state in which the valve is open.” przy tym polu, nazwa i encja zostają, bez zapisu (`p4-28`).
   - Po wyborze „Off” zapis się udaje (`p4-29`, `p4-30`); zapisane `open_state: off`.
   - Reconfigure: zaznaczony zapisany „Off” (`p4-31`). Zmiana na „On”: „The device was changed.”, zapisane `on` (`p4-32`); ponowne otwarcie pokazuje „On” (`p4-33`). Powrót na „Off”: ten sam tekst, zapisane `off` (`p4-35`).
   - Odznaczenie: ponowne kliknięcie zaznaczonego pola, spacja i kliknięcie etykiety nie odznaczają wyboru (`p4-34`), więc z panelu nie da się wysłać zmiany bez stanu. Sprawdzone dodatkowo przez API (reconfigure bez `open_state`): `errors: {"open_state": "open_state_required"}`, bez zapisu.
   - Po powtórce: wpis `loaded`, 6 podwpisów, 0 encji, stanów, urządzeń i zgłoszeń w Naprawach. Dziennik od restartu o 22:04: tylko 3 startowe ostrzeżenia (`pm009_probe`, `predictive_regulator` jako integracje niestandardowe, wynik `pm009_probe`), po nich żadnych nowych linii.
5. Zaliczony. „Temp 1” i „Wilg 1” dodane; formularze czujników nie pytają o stan „otwarty” (`p4-13` do `p4-17`).
6. Zaliczony. Zmiana na „Dzienna 2” i z powrotem, oba razy „The zone was changed.” (`p4-19` do `p4-21`); po każdej `unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded`.
7. Zaliczony. „dzienna”: „Another zone has this name already.”, bez zapisu (`p4-22`).

Podwpisy odczytane z `/config/.storage/core.config_entries` po teście (zgodne z wpisanymi i z oczekiwanymi):

| typ | tytuł | dane |
|---|---|---|
| circuit | Parter | `{}` |
| zone | Dzienna | `{"circuit_id": "01MAFRMF7HH55WKTTQHN09N86N"}` (identyfikator obiegu Parter) |
| device | Zawor 1 | `{"entity_id": "switch.test_zawor_1", "kind": "valve_switch", "open_state": "off"}` |
| device | Temp 1 | `{"entity_id": "sensor.test_temperatura_1", "kind": "temperature_sensor"}` |
| device | Wilg 1 | `{"entity_id": "sensor.test_wilgotnosc_1", "kind": "humidity_sensor"}` |
| device | Zawor 2 (z powtórki C.4) | `{"entity_id": "switch.test_zawor_2", "kind": "valve_switch", "open_state": "off"}` |

## D. Krok 4.9: zaliczony

1. Drugi czujnik temperatury z `sensor.test_temperatura_1`: „Another device uses this entity already.”, bez zapisu (`p4-18`). Zajęta encja nadal jest na liście wyboru.
2. Lista encji czujnika temperatury pokazuje tylko „Test temperatura 1” i „Test temperatura 2”; wilgotności nie ma (`p4-14`). Odmowę serwera sprawdzono drogą API (`hass.callApi`, `config/config_entries/subentries/flow`, sesja konta testowego): odpowiedź `type: form`, `step_id: entity`, `errors: {"entity_id": "entity_mismatch"}`. Tłumaczenie tego klucza: „This entity does not fit the kind of the device. A valve switch needs a switch, a sensor needs a sensor with the device class temperature or humidity, as chosen.” (z `translations/en.json`, nie widziane na ekranie). Flow zamknięto; nic nie zapisano.

## E. Krok 4.10: zaliczony

- Odczyt WebSocket: 0 encji, 0 stanów, 0 urządzeń, 0 zgłoszeń w Naprawach dla integracji; strona Naprawy pusta (`p4-26`). Katalog `/config/predictive_regulator/` nie istnieje.
- Dziennik: nadal 3 linie, żadnych nowych. Jedyna linia o `predictive_regulator` to startowe ostrzeżenie o integracji niestandardowej. Odmowy formularzy nie trafiają do dziennika.

## F. Usuwanie: zaliczony

- Obieg „Do usuniecia” dodany i usunięty z menu (`p4-23` do `p4-25`); wpis `loaded`, 5 podwpisów.

## Stan końcowy

Wpis `loaded`; opcje bez zmian (21.0, -0.5, 1.5). Obieg „Parter”, strefa „Dzienna”, urządzenia „Zawor 1” i „Zawor 2” (otwarty = off), „Temp 1”, „Wilg 1”. Pięć encji pomocniczych szablonów zostaje.

## Uwagi

- Okno usuwania obiegu (i urządzenia) mówi „Jego urządzenia i encje zostaną trwale usunięte.” (`p4-24`). To tekst HA; dla obiegu brzmi, jakby usuwał też urządzenia integracji.
- Menu pozycji ma obok zębatki „Zmień nazwę” z HA. Nie sprawdzono, czy omija walidację integracji (np. pozwala na dwie strefy o tej samej nazwie).
- Rodzaj urządzenia „Valve switch” jest zaznaczony z góry, a opis mówi, że rodzaju nie da się później zmienić.
- Teksty integracji są po angielsku przy polskim interfejsie (tylko `translations/en.json`).
