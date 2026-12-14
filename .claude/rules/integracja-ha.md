# Integracja Home Assistant: reguły pracy

Stos i luki opisuje `context/foundation/tech-stack.md`. Te reguły chronią przed starymi wzorcami HA i nowościami z HA 2026.11, których agent nie zna z danych treningowych.

## Home Assistant: wersja i źródła wiedzy
- Docelowa wersja HA to wersja obrazu w `docker-compose.yaml`. Wersja `pytest-homeassistant` jest równa tej wersji i zmienia się razem z tagiem obrazu.
- Przed użyciem API HA sprawdź je w Context7 (`/home-assistant/developers.home-assistant`, `/websites/contributors_home-assistant_io`, `/home-assistant/core` w wersji obrazu) albo w kodzie HA w kontenerze. Nie opieraj się na pamięci: API integracji zmienia się co wydanie, a dokumentacja nie jest wersjonowana.
- Gdy dokumentacja różni się od działania obrazu HA w Dockerze, rozstrzyga obraz. Rozbieżność zapisz w notatce zmiany.

## Dystrybucja: Marketplace HA
- Integrację instaluje Marketplace HA (katalog HACS wbudowany w HA od 2026.11), nie osobna integracja HACS. Nie pisz instrukcji instalacji HACS.
- Układ repo: cały kod w `custom_components/<domena>/`, jedna integracja na repo. W korzeniu `hacs.json` z `name` i `homeassistant` (minimalna wersja HA). W katalogu integracji `manifest.json` z `domain`, `name`, `version`, `documentation`, `issue_tracker`, `codeowners`, oraz `brand/icon.png` i `translations/en.json`.
- Instalacja ręczna omija próg z `hacs.json`, więc integracja sama sprawdza wersję HA przy starcie.
- Danych nie zapisuj w `custom_components/<domena>/`: aktualizacja nadpisuje ten katalog. Dane trafiają do `/config/<domena>/`.

## Zależności runtime
- Wymagania w `manifest.json` deklaruj jako minimalną wersję zgodną z pinem HA (np. `numpy>=2.3.2`), nigdy jako dokładny pin: hassfest odrzuca w integracji własnej dokładny pin paczki, od której zależy HA. Nie deklaruj paczek, które są zależnościami samego HA, ani wymagań sprzecznych z pinami HA.
- Obliczenia biorą się z bibliotek, nie są pisane od zera: `numpy.interp` (krzywe), `numpy.gradient` (pochodne), `numpy.trapezoid` (całki), `homeassistant.helpers.sun` (położenie słońca), encje pogody HA (temperatura zewnętrzna i prognoza).
- Każdą nową bibliotekę runtime najpierw sprawdź instalacją w kontenerze z obrazem HA.

## Wzorce HA: preferowane i zakazane
- Stan integracji w `entry.runtime_data` z typem `type <Nazwa>ConfigEntry = ConfigEntry[<Runtime>]`. Nie używaj `hass.data[DOMAIN]`.
- Konfiguracja przez config flow, opcje i podwpisy (pomieszczenia, strefy). Nie przez YAML.
- Cykl sterowania to `async_track_time_interval` rejestrowany przez `entry.async_on_unload(...)`. Nie używaj `DataUpdateCoordinator`: bez encji-słuchacza nie planuje kolejnych odświeżeń, a jego cykl wyłącza opcja wpisu „wyłącz odpytywanie”. To świadome odstępstwo od zalecenia dokumentacji HA, nie błąd do poprawienia.
- Integracja nie tworzy encji i nie wystawia wartości wewnętrznych (prognoz, wartości wirtualnych, szacunków, metryk) w maszynie stanów. Dane dla panelu idą przez własne komendy WebSocket (`websocket_api.async_register_command`, subskrypcje).
- Akcje dla automatyzacji rejestruj w `async_setup` z `CONFIG_SCHEMA`, nie w `async_setup_entry`. Akcje zmieniające konfigurację są administracyjne. Błędy zgłaszaj przez `ServiceValidationError` i `HomeAssistantError`.
- Praca CPU i zapis na dysk wyłącznie w executorze (`hass.async_add_executor_job`), nigdy w pętli zdarzeń. Porcja pracy kończy się wyraźnie poniżej 10 s albo daje się przerwać bez uszkodzenia stanu: przy zatrzymaniu HA executor czeka na wątki do 10 s, a potem je przerywa. Wynik zapisuj dopiero po zakończeniu porcji.
- `Store` tylko na małe dane (konfiguracja, rejestr parametrów): każdy zapis przepisuje cały plik. Wektory, archiwum odstępstw i metryki czasu działania idą do SQLite (`sqlite3`), zapisywanego w executorze, ze spójnością kopii zapewnioną przez hooki w `backup.py`.
- Nie korzystaj z szablonów integracji społeczności: wnoszą koordynator, encje i stary pakiet testowy.

## Testy
- Pakiet testowy to `pytest-homeassistant` (z repozytorium HA core), import `from pytest_homeassistant.common import MockConfigEntry`. Nie instaluj ani nie importuj `pytest-homeassistant-custom-component` (`pytest_homeassistant_custom_component`): jest zepsuty i nie może być zainstalowany razem z nowym pakietem. Fikstura `enable_custom_integrations` nie jest potrzebna: fikstura `hass` włącza integracje własne domyślnie.
- Konfiguracja pytest w `pyproject.toml`: `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope = "function"`, `addopts = "-p no:respx"`.
- Testuj przez publiczne interfejsy HA (`hass.config_entries`, `hass.services`, klient WebSocket), mockuj bibliotekę, a nie wnętrze HA, wspólne fikstury trzymaj w `conftest.py`.
- Testy uruchamiaj wyłącznie w kontenerze z obrazem HA (`docker compose -f docker-compose.yaml ...`), nigdy na komputerze dewelopera.

## Typy
- mypy w trybie strict od pierwszego kodu, konfiguracja w `pyproject.toml`. Każda funkcja ma adnotacje parametrów i wyniku.
- Kontrakty między warstwami regulatora (wejście logiczne z wartością, jakością, czasem odczytu i rodzajem źródła; głos; weto; decyzja warstwy wykonawczej; wektor) są typami (`dataclass(frozen=True)` albo `TypedDict`), nie słownikami bez typu.
- Tablice numpy typuj przez `numpy.typing.NDArray[np.float64]`.
- Obliczenie modelu leży za wąskim interfejsem bez dostępu do `hass`, z wejściem i wynikiem dającymi się serializować.

## Narzędzia
- Pakiety deweloperskie i testowe przez uv, w `[dependency-groups]` w `pyproject.toml`. Nie używaj pip ani `requirements-dev.txt`.
- Lint i format: ruff z `target-version = "py314"`. Kontrolę przed commitem robi zwykły hook gita `.githooks/pre-commit` (ruff i mypy w kontenerze `ha-test`), włączany raz w klonie przez `git config core.hooksPath .githooks`. Bez prek, `pre-commit` ani innych narzędzi do hooków na komputerze dewelopera.

## Panel
- Panel to element niestandardowy w Lit, z własną kopią Lit dołączoną do pakietu JS. Nie ładuj Lit z CDN i nie pobieraj go z frontendu HA. Nie używaj wbudowanych komponentów frontendu HA (`ha-*`): HA nie wspiera ich użycia w kodzie własnym i zmienia ich API.
- Panel rejestruje integracja (`panel_custom`), pliki serwuje `hass.http.async_register_static_paths`, a `manifest.json` zależy od `http`, `frontend` i `panel_custom`.
