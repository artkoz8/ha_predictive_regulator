# Test ręczny w panelu testowego HA: szkielet integracji Predictive Regulator

- Data i godzina: 2026-12-15, 07:45–07:47 CET.
- Środowisko: testowe HA, usługa `ha-dev` z `docker-compose.yaml`, panel http://localhost:18123. Produkcyjnego HA nie dotykano.
- Obraz `ha-dev`: `ghcr.io/home-assistant/raspberrypi4-64-homeassistant:2026.12.2`.
- Kontener `termostat-ha-dev` był już uruchomiony (start 2026-12-14 15:59:42 CET). Tester go nie uruchamiał i go nie zatrzymał.
- Przeglądarka: Claude in Chrome, osobna karta, zamknięta po teście. Sesja w panelu była już zalogowana na konto testowe.
- Kod integracji w kontenerze jest identyczny z drzewem roboczym repo w chwili testu (zgodne sumy MD5 `__init__.py`, `config_flow.py`, `const.py`).
- Punkt odniesienia dziennika przed testem: 17 linii.

## Stan wyjściowy

Integracja „Predictive Regulator” nie była dodana: brak karty na liście integracji i brak wpisu tej domeny w `core.config_entries`. Wstępnego usuwania nie było potrzeby.

## Kroki

### 1.10 Dodanie integracji: wpis bez formularza, załadowany — ZALICZONY

- Co zrobiono: Ustawienia → Urządzenia i usługi → „Dodaj integrację” → wyszukanie „Predictive” → „Predictive Regulator”.
- Oczekiwane: wpis powstaje bez formularza i jest załadowany.
- Faktyczne: od razu, bez żadnego formularza, okno „Sukces” z tekstem „Utworzono konfigurację dla Predictive Regulator.” Na liście pojawiła się karta „Predictive Regulator” (1 usługa), bez oznaczenia błędu. Strona integracji: „Wersja: 0.1.0”, „Integracja niestandardowa”, jeden wpis „Predictive Regulator”. Odczyt przez WebSocket (`config_entries/get`): stan `loaded`, brak powodu błędu, źródło `user`, wpis niewyłączony.

### 1.11 Druga próba dodania: tylko jeden wpis — ZALICZONY

- Co zrobiono: ponownie „Dodaj integrację” → „Predictive Regulator”.
- Oczekiwane: komunikat, że dozwolony jest tylko jeden wpis.
- Faktyczne: okno z tytułem i treścią (dokładny tekst):
  - tytuł: „Ta integracja pozwala na tylko jedną konfigurację”
  - treść: „Predictive Regulator obsługuje tylko jedną konfigurację. Dodawanie dodatkowych nie jest potrzebne.”
  - przyciski: „Zamknij”, „Pokaż integrację”.
- Uwaga: ten komunikat pokazuje frontend HA na podstawie `single_config_entry` w manifeście, zanim uruchomi przepływ konfiguracji; własny tekst przerwania z `translations/en.json` („Predictive Regulator is already configured. Only one entry is allowed.”) nie jest tu używany.
- Sprawdzenie uzupełniające (poza panelem, ten sam test HA): uruchomienie przepływu przez API (`POST config/config_entries/flow`, handler `predictive_regulator`) zwróciło `type: abort`, `reason: single_instance_allowed`, `translation_domain: homeassistant`. Liczba wpisów pozostała 1.

### 1.12 Brak encji i brak zgłoszeń w Naprawach — ZALICZONY

- Co zrobiono: Ustawienia → Encje, wyszukiwanie „predictive”; Ustawienia → Naprawy (strona „Problemy”); dodatkowo odczyt rejestrów przez WebSocket.
- Oczekiwane: zero encji domeny `predictive_regulator`; brak zgłoszenia tej integracji, w szczególności `unsupported_ha_version`.
- Faktyczne:
  - Encje: „No rows matching current filter” (domyślny filtr panelu: encje włączone). Przez WebSocket: 0 encji z platformą `predictive_regulator`, 0 encji przypiętych do wpisu, 0 stanów z „predictive” w identyfikatorze, 0 urządzeń przypiętych do wpisu.
  - Naprawy: „Obecnie nie ma żadnych problemów do naprawy”. Przez WebSocket (`repairs/list_issues`): 0 zgłoszeń, także 0 dla tej domeny.

### 1.13 Przeładowanie i usunięcie wpisu — ZALICZONY

- Co zrobiono: na stronie integracji menu wpisu (trzy kropki) → „Wczytaj ponownie”; potem menu → „Usuń” → potwierdzenie „Usuń” w oknie „Usunąć Predictive Regulator?”.
- Oczekiwane: oba kroki bez błędów.
- Faktyczne:
  - Przeładowanie: komunikat „Integracja została ponownie wczytana”; stan wpisu po przeładowaniu `loaded`, bez powodu błędu.
  - Usunięcie: wpis zniknął, strona integracji pokazuje „Brak wpisów” i przycisk „Dodaj usługę”. Przez WebSocket: 0 wpisów domeny, 0 zgłoszeń w Naprawach.

## Dziennik (`docker logs termostat-ha-dev`)

- Po teście dziennik nadal ma 17 linii: test nie dodał żadnej linii (poziom logowania kontenera pokazuje WARNING i wyżej).
- Linie z ERROR w całym dzienniku: 0.
- Linie z `predictive_regulator` (jedyna, sprzed testu, ze startu kontenera; normalne ostrzeżenie loadera o integracji własnej, nie błąd):

```
2026-12-14 15:59:44.956+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

- Niezwiązane z tą integracją (sprzed testu, ze startu): ostrzeżenie loadera o integracji własnej `pm009_probe`, wynik sondy `pm009_probe` (WARNING z wersjami bibliotek), dwa ostrzeżenia recordera o nieczysto zamkniętej bazie SQLite.

## Czego nie sprawdzono

- Moment importu modułów integracji: kontener działa od 2026-12-14 15:59, a `__init__.py` i `config_flow.py` zmieniono 2026-12-15 07:37. Przed testem domena nie miała wpisu, a dziennik nie wskazuje wcześniejszego użycia, więc moduły najpewniej zaimportowano po raz pierwszy w czasie testu, czyli z aktualnym kodem. Nie da się tego udowodnić bez restartu HA, którego tester nie wykonywał.
- Cykl sterowania (`async_track_time_interval`): loguje na poziomie DEBUG, a poziom dziennika kontenera tego nie pokazuje; działania cyklu nie potwierdzono.
- Ścieżka `unsupported_ha_version` przy zbyt starej wersji HA: obraz to 2026.12.2, więc tylko brak zgłoszenia; utworzenia zgłoszenia nie testowano.
- Zachowanie po restarcie HA z istniejącym wpisem: nie testowano.
- Własny tekst przerwania `single_instance_allowed` z tłumaczeń integracji w panelu: frontend go nie pokazuje (patrz 1.11).
- Zrzutów ekranu nie zapisano; wyniki z odczytu ekranu i WebSocket API.
