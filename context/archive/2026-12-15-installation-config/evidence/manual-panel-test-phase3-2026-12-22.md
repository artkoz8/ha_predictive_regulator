# Test ręczny w panelu testowego HA: akcja „ustaw nastawę” (faza 3 zmiany installation-config)

- Data i godzina: 2026-12-22, ok. 18:10–18:15 CET.
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2. Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome. Karty testowe zamknięte po teście. Zalogowano kontem testowym (użytkownik „Tester”, administrator).
- W trakcie logowania wtyczka Bitwarden pokazała okno „Ta strona zakłóca działanie rozszerzenia Bitwarden…”; zamknięto je, nie dotyczy integracji.

## Wyniki

| Punkt | Wynik |
|---|---|
| A. punkt wyjścia | zaliczony |
| B. krok 3.8 (22.0 przez administratora) | zaliczony |
| C. 26.1 i 23.25 odrzucone | zaliczony |
| D. krok 3.9 (automatyzacja) | zaliczony (druga próba) |
| E. dziennik, brak encji, przywrócenie | zaliczony |

## A. Punkt wyjścia — zaliczony

- Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`: `loaded`, `reason: null`, włączony (`p3-00-wpis-integracji.jpg`).
- Opcje: nastawa 21.0, offset -0.5 i 1.5; formularz pokazuje to samo (`p3-01-formularz-punkt-wyjscia-21.jpg`).
- `/config/home-assistant.log`: 5 linii, wszystkie WARNING ze startu.

## B. Krok 3.8 — zaliczony

- Oczekiwane: wywołanie się udaje, wpis się przeładowuje, formularz pokazuje 22, offset bez zmian.
- Faktyczne: Narzędzia → Akcje → „Set setpoint”, 22.0 → „Wykonaj akcję”, bez komunikatu błędu (`p3-02-akcja-22-przed-wywolaniem.jpg`, `p3-03-akcja-22-po-wywolaniu.jpg`).
- Subskrypcja stanu wpisu (17:12:04 UTC): `unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded`.
- Formularz: 22 / -0,5 / 1,5 (`p3-04-formularz-22.jpg`). Plik opcji: `setpoint: 22.0`, offset -0.5 i 1.5.

## C. Wartości odrzucane — zaliczony

- 26.1 (`p3-05-odrzucenie-26.1.jpg`):
  - pod polem: „Wartość nie może być większa niż 26.”
  - komunikat akcji: „Niepowodzenie wykonania akcji predictive_regulator.set_setpoint. Value 26.1 is too large at 'setpoint'. Got None”
- 23.25 (`p3-06-odrzucenie-23.25.jpg`):
  - pod polem: „Podaj prawidłową wartość. Dwie najbliższe prawidłowe wartości to 23,2 i 23,3.”
  - komunikat akcji: „Enter a value in steps of 0.1.”
- Przycisk „Wykonaj akcję” wysłał oba wywołania mimo ostrzeżenia pod polem, więc odrzucił je serwer.
- Po obu próbach: opcje `setpoint: 22.0`, `modified_at` bez zmian, brak przeładowania.

## D. Krok 3.9 — zaliczony (druga próba, 18:16 CET)

W pierwszej próbie testowe HA nie wczytało zapisanej automatyzacji, bo w `configuration.yaml` brakowało `automation: !include automations.yaml` (zrzuty `p3-07` do `p3-12`); linię dodano i kontener zrestartowano poza testerem.

- Przed testem: nastawa 21.0, wpis `loaded`, dziennik po restarcie 3 linie (WARNING ze startu).
- Utworzono `test_set_setpoint_p3` bez wyzwalacza, z jedną akcją i wartością 22.0 (`p3-14-automatyzacja-akcja-22.jpg`). Encja `automation.test_set_setpoint_p3` powstała (`p3-15-automatyzacja-zaladowana.jpg`), „Uruchom akcje” aktywne (`p3-16-menu-uruchom-akcje-aktywne.jpg`).
- Oczekiwane: błąd braku uprawnień w śladzie, nastawa 21.0, brak przeładowania.
- Faktyczne: ślad z 18:16:17 pokazuje „Błąd: Unauthorized” (`p3-17-slad-blad-unauthorized.jpg`). Opcje: `setpoint: 21.0`, `modified_at` bez zmian; subskrypcja stanu wpisu bez zdarzeń przeładowania.
- Dziennik, linie 4–5:

```
2026-12-22 18:16:17.264+01:00 ERROR (MainThread) [homeassistant.components.automation.test_set_setpoint_p3] test_set_setpoint_p3: Error executing script. Unauthorized for call_service at pos 1: Unauthorized
2026-12-22 18:16:17.265+01:00 ERROR (MainThread) [homeassistant.components.automation.test_set_setpoint_p3] Error while executing automation automation.test_set_setpoint_p3: Unauthorized
```

- Sprzątanie: automatyzację usunięto z panelu; lista pusta (`p3-18-lista-pusta-po-usunieciu.jpg`), brak encji `automation.*`, `automations.yaml` zawiera `[]`.

## E. Stan po teście — zaliczony

- Przed restartem (pierwsza sesja) doszły linie 6–9, wszystkie z celowych prób z punktu C. Po restarcie doszły tylko linie 4–5 z punktu D (wyżej). Innych błędów brak. Linie z punktu C:

```
2026-12-22 18:12:28.492+01:00 ERROR (MainThread) [homeassistant.helpers.script.websocket_api_script] websocket_api script: Error executing script. Invalid data for call_service at pos 1: Value 26.1 is too large at 'setpoint'
2026-12-22 18:12:28.493+01:00 ERROR (MainThread) [homeassistant.components.websocket_api.http.connection] [3524451661136] Error handling message: Value 26.1 is too large at 'setpoint'. Got None (invalid_format) Tester from 172.19.0.1 (Mozilla/5.0 (...) Chrome/159.0.0.0 Safari/537.36)
2026-12-22 18:12:37.190+01:00 ERROR (MainThread) [homeassistant.helpers.script.websocket_api_script] websocket_api script: Error executing script. Error for call_service at pos 1: Enter a value in steps of 0.1
2026-12-22 18:12:37.190+01:00 ERROR (MainThread) [homeassistant.components.websocket_api.http.connection] [3524451661136] Enter a value in steps of 0.1
```

- Odczyt WebSocket: 0 encji, 0 stanów, 0 urządzeń, 0 zgłoszeń w Naprawach dla integracji. Katalog `/config/predictive_regulator/` nie istnieje.
- Nastawę przywrócono akcją na 21.0 (`p3-13-przywrocenie-21.jpg`), z przeładowaniem do `loaded`.

- Po punkcie D: wpis `loaded`, 0 encji, stanów, urządzeń i zgłoszeń w Naprawach dla integracji.

## Stan końcowy

Wpis `loaded`; nastawa 21.0, offset -0.5 i 1.5. Brak automatyzacji. `automations.yaml` istnieje z zawartością `[]`. W `configuration.yaml` testowego HA jest dodana linia `automation: !include automations.yaml`.

## Uwagi

- Ślad i dziennik pokazują samo „Unauthorized”, bez wyjaśnienia, że akcję może wywołać tylko administrator; informuje o tym opis akcji.

- Komunikat dla 26.1 kończy się technicznym „at 'setpoint'. Got None”. Tekst tworzy HA przy walidacji schematu akcji; integracja go nie formułuje.
- Komunikaty serwera są po angielsku, bo integracja ma tylko `translations/en.json`.
