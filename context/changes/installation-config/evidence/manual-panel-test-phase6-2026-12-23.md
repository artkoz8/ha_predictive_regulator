# Test ręczny w panelu testowego HA: zgłoszenia Napraw (faza 6 zmiany installation-config)

- Data i godzina: 2026-12-23, od ok. 00:08 do 00:18 CET (start HA 00:05:59, restart z punktu F 00:17:05).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2. Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana (użytkownik „Tester”).

## Wyniki

| Punkt | Wynik |
|---|---|
| A. punkt wyjścia | zaliczony |
| B. krok 6.7 (usunięta strefa) | zaliczony |
| C. krok 6.8 (usunięty pomocnik) | zaliczony |
| D. wyłączona encja | zaliczony |
| E. usunięte urządzenie | zaliczony |
| F. krok 6.9 (restart) | zaliczony |
| G. stan końcowy | zaliczony, z błędami frontendu HA w dzienniku (nie z integracji) |

## A. Punkt wyjścia: zaliczony

Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`: `loaded`, `reason: null`, 13 podwpisów, 0 zgłoszeń. Dziennik: 3 linie WARNING ze startu (`p6-00`).

## B. Usunięta strefa: zaliczony

Po usunięciu „Nocna” (`p6-01`) dokładnie trzy zgłoszenia `missing_zone_removed`, waga „Ostrzeżenie” (`p6-02`):

- `"Sypialnia" is not used: its zone was removed` / "A zone of "Sypialnia" was removed, so the regulator does not use "Sypialnia". Select Reconfigure on it and choose an existing zone, or delete it." (`p6-03`)
- `"Garderoba" is not used: its zone was removed` / "A zone of "Garderoba" was removed, so the regulator does not use "Garderoba". Select Reconfigure on it and choose an existing zone, or delete it." (`p6-04`)
- `"Dzienna - Nocna" is not used: its zone was removed` / "A zone of "Dzienna - Nocna" was removed, so the regulator does not use "Dzienna - Nocna". Select Reconfigure on it and choose an existing zone, or delete it." (`p6-05`)

„Salon” i „Kuchnia” bez zgłoszeń, wpis `loaded`, dziennik nadal 3 linie. Po wyjściu z Napraw i powrocie te same trzy, każde raz (`p6-06`).

Naprawa: dodana strefa „Nocna” (`p6-07`), po niej nadal 3 zgłoszenia. Reconfigure „Sypialnia” (`p6-08`, `p6-09`): 2 zgłoszenia. „Garderoba” (`p6-10`, `p6-11`): 1. Sprzężenie (`p6-12`, `p6-13`): 0.

## C. Usunięty pomocnik: zaliczony

Zapisane przed usunięciem (opcje wpisu `template`): nazwa „Test temperatura 2”, `entity_id` `sensor.test_temperatura_2`, typ `sensor`, stan `22.0`, `°C`, klasa `temperature`.

Po usunięciu (`p6-14`) i przed przeładowaniem integracji nie było żadnego zgłoszenia (model czyta rejestr tylko przy ładowaniu). Po „Wczytaj ponownie” (`p6-15`):

- `Device "Temp 2" has no entity` / "The entity sensor.test_temperatura_2 of the device "Temp 2" is not in the entity registry, so the regulator does not use the device. Restore the entity and reload the integration, or select Reconfigure on the device and choose another entity." (`p6-16`)
- `Room "Sypialnia" is missing devices` / "The room "Sypialnia" works without these devices, which the regulator does not use: Temp 2. Fix the repair issue of each of them, and this one disappears." (`p6-17`)

Pomocnik odtworzony w panelu z tym samym `entity_id` (`p6-18`, `p6-19`). Po przeładowaniu (stany `unload_in_progress` → `loaded`) oba zgłoszenia zniknęły (`p6-20`). Pierwsze kliknięcie przeładowania nie zadziałało (czasy zgłoszeń się nie odnowiły); to błąd prowadzenia testu.

## D. Wyłączona encja: zaliczony

Encja wyłączona (`p6-21`), po przeładowaniu jedno zgłoszenie (`p6-22`), bo „Wilg 1” nie należy do żadnego pomieszczenia:

- `The entity of the device "Wilg 1" is disabled` / "The entity sensor.test_wilgotnosc_1 of the device "Wilg 1" is disabled, so it has no state and the regulator does not use the device. Enable the entity and reload the integration, or select Reconfigure on the device and choose another entity."

„Ignoruj” (`p6-23`): `ignored: true`, lista pusta. Po przeładowaniu integracji zgłoszenie wróciło z `ignored: false` (`p6-24`), zgodnie z oczekiwaniem. Po włączeniu encji (`p6-25`), odczekaniu ok. 40 s (stan `45.0`, zgłoszenie jeszcze było) i przeładowaniu: brak zgłoszeń (`p6-26`).

## E. Usunięte urządzenie: zaliczony

Pomocnik `Test zawor 3` (`p6-27`), urządzenie „Zawor 3” z otwarciem przy off (`p6-28`, `p6-29`), przypisane do „Garderoba” (`p6-30`). Po usunięciu urządzenia (`p6-31`) zgłoszenie bez ręcznego przeładowania (`p6-32`):

- `Room "Garderoba" is missing devices` / "The room "Garderoba" refers to devices that were removed, and works without them (number of devices: 1). Select Reconfigure on the room, check its list of devices and submit."

Reconfigure „Garderoba” pokazuje pustą listę (`p6-33`); zatwierdzenie bez zmian usunęło zgłoszenie (`p6-34`). Pomocnik usunięty (`p6-35`, `p6-36`).

## F. Restart: zaliczony

`docker compose -f docker-compose.yaml restart ha-dev`, raz. Po restarcie wpis `loaded`, 13 podwpisów, lista Napraw całkowicie pusta (`p6-37`, `p6-38`).

## G. Stan końcowy

0 encji, 0 urządzeń i 0 stanów integracji; `/config/predictive_regulator/` nie istnieje. Pięć pomocników szablonowych jak na początku.

| typ | tytuł | dane |
|---|---|---|
| circuit | Parter | `{}` |
| zone | Dzienna (`…PGXA`), Nocna (nowa, `01MAG05CMA3PWKT2G8TFTKXRB0`) | obieg Parter |
| device | Zawor 1, Zawor 2 | `switch.test_zawor_1/2`, otwarty = off |
| device | Temp 1, Temp 2, Wilg 1 | `sensor.test_temperatura_1/2`, `sensor.test_wilgotnosc_1` |
| room | Salon; Kuchnia | Dzienna: Zawor 1, Temp 1; Dzienna: Zawor 1 |
| room | Sypialnia; Garderoba | Nocna: Zawor 2, Temp 2; Nocna: `[]` |
| coupling | Dzienna - Nocna | Dzienna i nowa Nocna, `unique_id` zaktualizowany |

### Dziennik

Linie dotyczące `predictive_regulator` (po jednej w każdym uruchomieniu):

- `2026-12-23 00:05:59.186+01:00 WARNING (SyncWorker_1) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. ...`
- `2026-12-23 00:17:05.201+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. ...`

Poza nimi w każdym uruchomieniu dwie linie sondy `pm009_probe`. W pierwszym uruchomieniu (`home-assistant.log.1`, razem 15 linii) są też dwa ERROR frontendu HA (00:12:41 i 00:12:50): `TypeError: Cannot read properties of undefined (reading 'entry_id')` w `ha-config-helpers.ts` `_openSettings`. Wywołał je tester: menu „Ustawienia” przy wyłączonym pomocniku na liście Pomocników nic nie otwiera. Stos nie wskazuje na integrację. Drugie uruchomienie: 3 linie, bez błędów.

## Uwagi dla administratora (nie są niezaliczeniem)

- W żadnym zgłoszeniu nie ma `{...}`, pustych cudzysłowów ani surowych identyfikatorów podwpisów. `entity_id` (np. `sensor.test_temperatura_2`) jest w treści celowo.
- Teksty integracji są po angielsku przy polskim interfejsie.
- Usunięcie encji nie daje zgłoszenia, dopóki ktoś nie przeładuje integracji (sprawdzone dla usunięcia; wyłączenie sprawdzano dopiero po przeładowaniu). Administrator nie dowie się o tym sam.
- „Ignoruj” działa tylko do następnego przeładowania integracji (także po każdej zmianie konfiguracji).
- „… is not used: its zone was removed” dla sprzężenia mówi „A zone of "Dzienna - Nocna"”, bez nazwy usuniętej strefy.
- `number of devices: 1` nie mówi, które urządzenie usunięto, a formularz pomieszczenia go nie pokazuje. „Submit” bez zmian wygląda jak brak działania, ale usuwa martwe odwołanie.
- W „Room … is missing devices” wskazówka „Fix the repair issue of each of them” nie ma odnośnika; trzeba samemu znaleźć drugie zgłoszenie.
- Przycisk „Add device” raz otworzył formularz dopiero po drugim kliknięciu; przyczyny nie badano.
