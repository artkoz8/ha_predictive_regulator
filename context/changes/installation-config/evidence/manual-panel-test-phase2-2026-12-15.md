# Test ręczny w panelu testowego HA: ustawienia regulatora (faza 2 zmiany installation-config)

- Data i godzina: 2026-12-15, 14:46–14:50 CET.
- Środowisko: testowe HA, usługa `ha-dev` z `docker-compose.yaml`, panel http://localhost:18123. Produkcyjnego HA nie dotykano.
- Obraz `ha-dev`: `ghcr.io/home-assistant/raspberrypi4-64-homeassistant:2026.12.2`.
- Kontener `termostat-ha-dev` uruchomiony 2026-12-15 14:45:52 CET (restart przed testem, wykonany poza testerem). Tester go nie restartował i nie edytował plików w `/config`.
- Przeglądarka: Claude in Chrome, osobna karta, zamknięta po teście. Sesja w panelu była już zalogowana na konto testowe (użytkownik „Tester”); logowanie nie było potrzebne.
- Kod integracji w kontenerze jest identyczny z drzewem roboczym repo w chwili testu: zgodne sumy MD5 `__init__.py`, `config_flow.py`, `const.py`, `installation.py`, `models.py`, `schema.py`, `translations/en.json`.
- Punkt odniesienia dziennika (`/config/home-assistant.log`) przed testem: 3 linie (wszystkie ze startu kontenera, poziom WARNING).
- Język panelu: polski. Integracja ma tylko `translations/en.json`, więc formularz opcji jest po angielsku, a przyciski i okna HA po polsku.

## Stan wyjściowy

Integracja „Predictive Regulator” nie miała wpisu: strona integracji pokazywała „Brak wpisów”, a `config_entries/get` dla domeny zwracał pustą listę (wpis usunięto w kroku 1.13 testu poprzedniej zmiany). Zrzut: `p2-00-stan-wyjsciowy-brak-wpisu.jpg`.

Wpis dodano przyciskiem „Dodaj usługę” na stronie integracji: bez formularza, okno „Sukces” z tekstem „Utworzono konfigurację dla Predictive Regulator.” (`p2-01-dodanie-wpisu-sukces.jpg`). Odczyt WebSocket: wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`, stan `loaded`, `reason: null`, `supports_options: true`. Dodanie nie dopisało linii do dziennika.

## Kroki

### 2.7 Formularz ustawień: wartości domyślne, zapis i odczyt po zapisie — ZALICZONY

- Co zrobiono: na stronie integracji ikona koła zębatego przy wpisie → formularz „Regulator settings”. Wpisano 21.0 / -0.5 / 1.5 → „Zatwierdź”. Zamknięto okno sukcesu, otwarto formularz ponownie. Odczyt stanu wpisu przez WebSocket (`config_entries/get_single`) i opcji wpisu z pliku `/config/.storage/core.config_entries` (tylko odczyt `cat`; API WebSocket nie zwraca opcji wpisu).
- Oczekiwane: formularz pokazuje 23,5 / −1,0 / +1,0; zapis 21,0 / −0,5 / +1,5 się udaje; po ponownym otwarciu 21,0 / −0,5 / +1,5; wpis `loaded`.
- Faktyczne:
  - Pierwsze otwarcie (nowy wpis, bez zapisanych opcji): „Setpoint” 23,5, „Lowest comfort correction” -1, „Highest comfort correction” 1 (`p2-02-formularz-domyslne-23.5.jpg`). Opis formularza: „Main setpoint and bounds of the comfort correction. Every value is in steps of 0.1 °C.” Pod polami opisy z zakresami (18.0–26.0, -1.5–0, 0–+1.5).
  - Po wpisaniu (`p2-03-formularz-wpisane-21.0.jpg`) i „Zatwierdź”: okno „Sukces” z tekstem „Opcje pomyślnie zapisane.” (`p2-04-zapis-sukces.jpg`).
  - Ponowne otwarcie: 21 / -0,5 / 1,5 (`p2-05-ponowne-otwarcie-21.0.jpg`).
  - WebSocket po zapisie: stan `loaded`, `reason: null`, `modified_at` zmieniony względem utworzenia.
  - Opcje wpisu w pliku: `{"offset_lower": -0.5, "offset_upper": 1.5, "setpoint": 21.0}`; `data` pusty.
- Uwaga: pole pokazuje „21” zamiast „21,0” i „-1”/„1” zamiast „-1,0”/„1,0”. To format pola liczbowego frontendu HA (bez zer końcowych), nie błąd wartości.

### 2.8 Odrzucenie wartości spoza zakresu i spoza kroku — ZALICZONY

Każda próba: zmiana jednego pola przy pozostałych poprawnych (21 / -0,5 / 1,5), „Zatwierdź”, zamknięcie formularza krzyżykiem, ponowne otwarcie.

- Nastawa 26.1:
  - Faktyczne: formularz nie zamknął się, nad polem „Setpoint” czerwony komunikat (dokładny tekst): „Value 26.1 is too large”; etykieta pola na czerwono (`p2-06-blad-nastawa-26.1.jpg`).
  - Po ponownym otwarciu: 21 / -0,5 / 1,5 (`p2-07-po-26.1-bez-zmian.jpg`). Opcje w pliku bez zmian (`modified_at` jak po zapisie z 2.7).
- Dolna granica +0.2:
  - Faktyczne: nad polem „Lowest comfort correction” komunikat (dokładny tekst): „Value 0.2 is too large” (`p2-08-blad-dolna-0.2.jpg`).
  - Po ponownym otwarciu: 21 / -0,5 / 1,5 (`p2-09-po-0.2-bez-zmian.jpg`). Opcje w pliku bez zmian.
- Informacyjnie, nastawa 23.25 (poza krokiem 0,1):
  - Pole pozwala wpisać 23.25 (bez zaokrąglenia ani blokady przy wpisywaniu).
  - Faktyczne: nad polem „Setpoint” komunikat (dokładny tekst): „Enter a value in steps of 0.1.” — to tłumaczenie błędu `not_on_step` integracji; panel pokazał go po angielsku, bo integracja nie ma tłumaczenia polskiego (`p2-10-blad-krok-23.25.jpg`).
  - Po ponownym otwarciu: 21 / -0,5 / 1,5 (`p2-11-po-23.25-bez-zmian.jpg`).
- Pochodzenie komunikatów zakresu: tekst „Value … is too large” generuje selektor liczbowy HA po stronie serwera (`homeassistant/helpers/selector.py`, linia 1548 w obrazie: `raise probatio.Invalid(f"Value {value} is too large")`), nie integracja. Komunikat nie ma tłumaczenia i nie podaje dopuszczalnego zakresu; zakres widać tylko w opisie pola.

### 2.9 Przeładowanie wpisu po zapisie, bez błędów; brak encji i stanów — ZALICZONY

- Co zrobiono: porównanie dziennika z punktem odniesienia; subskrypcja zmian wpisów (`config_entries/subscribe`) z panelu i dwa dodatkowe zapisy formularza (21.1, potem z powrotem 21.0) w celu obserwacji przeładowania; Ustawienia → Urządzenia i usługi → Rejestr encji, wyszukiwanie „predictive”; Narzędzia → Stany, filtr encji „predictive_regulator”; odczyty rejestrów przez WebSocket.
- Oczekiwane: przeładowanie wpisu po zapisie bez błędów i wyjątków; zero encji i stanów `predictive_regulator`.
- Faktyczne:
  - Dziennik po teście nadal ma 3 linie: test (dodanie wpisu, trzy udane zapisy, trzy odrzucone próby) nie dopisał żadnej linii. Poziom logowania kontenera jest domyślny (`configuration.yaml` nie ma sekcji `logger`), więc przeładowanie nie loguje się. Linie z ERROR, „exception” lub „traceback” w dzienniku: 0. W `docker logs` jedyne linie z `predictive_regulator` to ostrzeżenia loadera o integracji własnej przy startach kontenera (14.12 i 15.12), bez błędów.
  - Przeładowanie potwierdzone subskrypcją stanu wpisu. Po zapisie 21.1 (13:48:27 UTC) i po zapisie 21.0 (13:48:41 UTC) ta sama sekwencja: `unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded`, `reason: null` w każdym zdarzeniu. Ten sam mechanizm (zapis opcji wyzwala słuchacza aktualizacji wpisu) działa przy zapisie z 2.7; tamten zapis był przed włączeniem subskrypcji, więc dla niego potwierdzono tylko stan `loaded` i nowe `modified_at`.
  - Rejestr encji, wyszukiwanie „predictive”: „No rows matching current filters” (domyślny filtr panelu: encje włączone) (`p2-12-encje-brak.jpg`).
  - Narzędzia → Stany, filtr „predictive_regulator”: „Brak encji” (`p2-13-stany-brak.jpg`). Strona otworzyła się pod adresem `/config/tools/state` (przekierowanie z `/developer-tools/state`).
  - WebSocket: 0 encji z platformą `predictive_regulator`, 0 encji przypiętych do wpisu, 0 encji i 0 stanów z „predictive” w identyfikatorze (19 stanów w HA ogółem), 0 urządzeń przypiętych do wpisu, 0 zgłoszeń w Naprawach (także 0 dla tej domeny). Wpis `loaded`, `reason: null`.
  - Katalog `/config/predictive_regulator/` nie istnieje (integracja nic nie zapisała poza opcjami wpisu).

## Stan końcowy

Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA` istnieje, jest `loaded`, włączony. Opcje: nastawa 21.0, dolna granica -0.5, górna granica 1.5 (odczyt pliku `core.config_entries` po teście, `modified_at` 2026-12-15T13:48:41 UTC).

## Dziennik (`/config/home-assistant.log`)

- Przed testem i po teście: 3 linie, wszystkie ze startu kontenera 14:45:54–14:45:57, poziom WARNING.
- Wiersz dotyczący integracji (normalne ostrzeżenie loadera o integracji własnej, nie błąd):

```
2026-12-15 14:45:54.693+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

- Niezwiązane z tą integracją: ostrzeżenie loadera o integracji własnej `pm009_probe` i wynik sondy `pm009_probe` (WARNING z wersjami bibliotek).

## Anomalie i pytania

- Komunikaty zakresu („Value 26.1 is too large”, „Value 0.2 is too large”) pochodzą z HA, są po angielsku i nie podają dopuszczalnego zakresu. Dla dolnej granicy „too large” jest poprawne, ale mało pomocne dla użytkownika. Pytanie: czy to wystarcza, czy integracja ma podawać własny komunikat z zakresem?
- Przy błędzie zakresu opis pola (z zakresem) znika spod pola, a etykieta pola robi się czerwona; przy błędzie kroku (23.25) opis zostaje, a etykieta nie robi się czerwona. To różnica w sposobie wyświetlania błędów walidacji schematu i błędów zwracanych przez krok przepływu w frontendzie HA, nie w integracji.
- Pole liczbowe pokazuje wartości bez zer końcowych („21”, „-1”, „1”), nie „21,0”.
- Formularz jest po angielsku przy polskim panelu, bo integracja ma tylko `translations/en.json`. Jeśli polskie teksty są wymagane, to luka do decyzji.
- Dwa dodatkowe zapisy (21.1 i powrót do 21.0) wykonano tylko do obserwacji przeładowania; stan końcowy jest zgodny z wymaganym.

## Czego nie sprawdzono

- Wpisów przeładowania w dzienniku: poziom logowania kontenera ich nie pokazuje, a tester nie zmieniał konfiguracji loggera. Przeładowanie potwierdzono subskrypcją stanu wpisu.
- Zachowania po restarcie HA z zapisanymi opcjami: nie testowano (tester nie restartował kontenera).
- Wartości granicznych (18.0, 26.0, -1.5, 0, 1.5) i zbyt małych (np. 17.9, -1.6): nie były w zakresie kroków.
