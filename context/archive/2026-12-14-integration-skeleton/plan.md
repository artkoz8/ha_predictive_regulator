# Szkielet integracji z testami w kontenerze — plan implementacji

## Overview

Change type: feature

Pierwszy kod produktu: integracja Home Assistant `predictive_regulator`. Ładuje się w testowym HA z pustego wpisu konfiguracji, przy starcie sprawdza wersję HA i uruchamia własny cykl, który nie zależy od encji. Testy, lint, typy i walidacja hassfest działają w kontenerach z obrazem HA. Zmiana odblokowuje wszystkie kolejne kawałki roadmapy, bo daje im ścieżkę weryfikacji. Odpowiada pozycji „Szkielet integracji z testami w kontenerze” w `context/foundation/roadmap.md`.

## Current State Analysis

- Repo nie ma kodu Pythona: nie ma `custom_components/`, `pyproject.toml`, `hacs.json` ani testów. Jest `docker-compose.yaml` z czterema usługami na obrazie Pi `2026.10.4`:
  - `ha-env`, `ha-a72` i `glibc-env` to kontenery pomiarowe;
  - `ha-dev` to testowe HA na `localhost:18123`.
- Oficjalny pakiet testowy `pytest-homeassistant` istnieje od HA 2026.11. Jego wersje są równe wersjom HA (do 2026.12.2), a pakiet przypina `homeassistant==<ta sama wersja>`. Na obrazie 2026.10.4 nie da się go użyć.
- Najnowsze stabilne HA to 2026.12.2 (2026-12-10). Obrazy `raspberrypi4-64-homeassistant:2026.12.2` (arm64) i `hassfest:2026.12.2` (amd64) istnieją i są pobrane lokalnie. Obraz ma Pythona 3.14.10, numpy 2.3.2, awesomeversion 25.8.0 i uv 0.13.8.
- Instalacja pakietu testowego w obrazie HA wymaga `--index-strategy unsafe-best-match`. Obraz ustawia `UV_EXTRA_INDEX_URL` na indeks kół HA, a w nim nie ma pytest 9.2.0. Z tą opcją dochodzi 14 czystych paczek Pythona. Próbny szkielet przeszedł wtedy 2 testy: wpis ustawiony z `runtime_data` oraz przerwanie drugiego przepływu kodem `single_instance_allowed`.
- Hassfest działa lokalnie: `docker run --rm --platform linux/amd64 -v "$PWD":/github/workspace ghcr.io/home-assistant/hassfest:2026.12.2`. Wymaga posortowanych kluczy manifestu: `domain`, `name`, a potem reszta alfabetycznie. Akcji HACS nie da się uruchomić bez repo na GitHubie i tokenu.
- Produkcyjne HA ma wersję 2026.10.4, czyli niższą niż minimum tej integracji.
- Zdalne repo zostało założone: `github.com/artkoz8/ha_predictive_regulator` (podpięcie zdalnego i push nie są częścią tej zmiany).

### Zachowanie HA potwierdzone w kodzie obrazu 2026.12.2

- `async_setup` zwraca `False` → `setup.py:581` loguje „Integration failed to initialize.”, a `async_setup_component` zwraca `False`, więc wpisy konfiguracji domeny nie są ustawiane (`config_entries.py:2612-2617`).
- Timer `async_track_time_interval` planuje kolejny przebieg przed uruchomieniem bieżącego (`helpers/event.py:1503-1508`). Wyjątek w akcji nie zatrzymuje cyklu, a trafia do obsługi wyjątków pętli („Error doing job”, `runner.py:230-235`; linia 222 to wariant trybu debug).
- Funkcje z `entry.async_on_unload` biegną po udanym `async_unload_entry`, a potem HA usuwa `runtime_data` (`config_entries.py:1160-1175`, `1374-1379`). Biegną też po nieudanym `async_setup_entry`, także przy `ConfigEntryNotReady` (`config_entries.py:1036-1038`).
- Zgłoszenia w Naprawach są domyślnie nietrwałe (`is_persistent`), więc znikają po restarcie HA (`helpers/issue_registry.py:89-92`).

## Desired End State

Integracja `predictive_regulator`:
- instaluje się z katalogu `custom_components/predictive_regulator/`;
- przechodzi hassfest;
- daje się dodać w testowym HA 2026.12.2 jako jeden pusty wpis;
- uruchamia co 5 minut pusty cykl, który zapisuje liczbę przebiegów i czas ostatniego;
- na HA starszym niż 2026.12.0 nie startuje i zostawia błąd w dzienniku oraz zgłoszenie w Naprawach z wymaganą i bieżącą wersją.

Jedna komenda w kontenerze uruchamia ruff, mypy strict i pytest, a zwykły hook gita uruchamia ruff i mypy przed commitem.

### Technical criteria (added by this plan)

- Testy `pytest-homeassistant==2026.12.2` przechodzą w usłudze testowej na obrazie Pi 2026.12.2 i nie działają na Macu.
- `ruff check`, `ruff format --check` i `mypy --strict` przechodzą bez wyjątków w konfiguracji.
- Kod integracji i testów nie ma typów dynamicznych: mypy z `disallow_any_explicit`, `disallow_any_expr`, `disallow_any_unimported` i `disallow_any_decorated` przechodzi (N9).
- Hassfest 2026.12.2 zgłasza „Invalid integrations: 0”.
- Minimalna wersja HA jest zapisana w jednym miejscu kodu, a `hacs.json` się z nią zgadza (pilnuje tego test).
- Integracja nie tworzy encji i nie używa `hass.data[DOMAIN]`.

### Key Discoveries:

- Zasady obowiązujące w tej zmianie są zebrane w `.claude/rules/integracja-ha.md`: `runtime_data`, timer zamiast koordynatora, brak encji, `pytest-homeassistant`, mypy strict, uv, ruff i hook gita.
- Kotwica `x-limits` w `docker-compose.yaml:30-38` montuje katalog prototypu w `/work` i ma limit pamięci 1800m, więc nowa usługa testowa musi mieć własne `volumes` i własny limit.
- Testowe HA ma w konfiguracji sondę z wcześniejszych pomiarów (integracja z YAML, instaluje numpy, scipy, river i lightgbm). Na 2026.12.2 jej błędy w dzienniku nie dotyczą tej zmiany i nie są wzorcem do kopiowania.
- Roadmapa (`roadmap.md:39`, `:91`, `:95`, `:338`, `:386`) i `tech-stack.md` (sekcja „Luki”) opisują wersję HA jako lukę „≥ 2026.11”. Ta zmiana ją rozstrzyga.

## Mapa zmiany

> Zbudowana przez agenta `plan-mapa` (2026-12-14), bez listy plików gałęzi: bieżąca gałąź to main, czyli gałąź docelowa, a repo nie miało zdalnego. Cały kod tej zmiany jest nowy (`wprowadzana`). Wyjątek to usługa `ha-dev` w `docker-compose.yaml` (`zmieniana`), a usługi pomiarowe są `zastana`. Brak analizy biznesowej, więc źródła reguł to reguły repo, `tech-stack.md` i decyzje właściciela z planowania. Tylko tabele i punkty, bez pól wyboru: stan pracy jest w `## Progress`.

### Reguły
| ID | Reguła | Zakres | Źródło | Miejsca, które jej pilnują | Klasy danych testowych | Faza | Największa wartość pośrednia | Odczyt z kilku źródeł | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|---|
| N1 | Integracja sprawdza wersję HA w `async_setup`. Dla HA starszego niż 2026.12.0 loguje błąd i zwraca False, a cykl nigdy nie startuje. | wprowadzana | `.claude/rules/integracja-ha.md:13`; `tech-stack.md:47`; decyzja właściciela 2026-12-14 (minimum 2026.12.0) | nowe: `__init__.py` (`async_setup`); nowe: stała minimalnej wersji w `const.py`; nowe: `hacs.json` (`homeassistant`); nowe: testy | wersja równa minimalnej (2026.12.0); 2026.12.0b1 (mniejsza niż 2026.12.0); 2026.9.x kontra 2026.12.0 (porównanie tekstowe daje zły wynik); 2026.12.10 kontra 2026.12.2 (porównanie tekstowe); 2026.10.4 (wersja produkcji) | 1 | — | — | Skutek False potwierdzony w kodzie obrazu 2026.12.2: `setup.py:581`, `config_entries.py:2612-2617`. |
| N2 | Przy za starej wersji powstaje zgłoszenie w Naprawach z wymaganą i bieżącą wersją. Po udanym starcie zgłoszenie jest usuwane z rejestru, razem z zapamiętanym zignorowaniem, żeby kolejne zgłoszenie o za starej wersji znów było widoczne. | wprowadzana | decyzja właściciela 2026-12-14; decyzja właściciela z przeglądu planu 2026-12-14 (usuwanie zostaje) | nowe: `__init__.py` (`async_setup`, utworzenie i usunięcie zgłoszenia); nowe: `translations/en.json` (sekcja `issues`); nowe: testy | zgłoszenie utworzone przed startem przez `ir.async_create_issue`, w drugim wariancie także zignorowane przez `ir.async_ignore_issue`, potem udany start: zgłoszenia nie ma w rejestrze (`async_delete` usuwa je bez względu na zignorowanie, `helpers/issue_registry.py:401-402`); usunięcie nieistniejącego zgłoszenia (bez błędu); dwa wywołania funkcji tworzącej zgłoszenie (jedno zgłoszenie); obie wersje w danych zastępczych zgłoszenia. Bez drugiego startu domeny w tej samej instancji HA: po wyniku False HA nie uruchamia `async_setup` ponownie (`setup.py:288-289`, wynik kasowany tylko po sukcesie, `setup.py:622`) | 1 | — | — | Zgłoszenia nietrwałe domyślnie (`helpers/issue_registry.py:667`); po restarcie wracają do rejestru jako nieaktywne, z zachowanym zignorowaniem (`helpers/issue_registry.py:84-92`, `577-595`), w obrazie 2026.12.2. |
| N3 | Integracja ma jeden wpis konfiguracji. Krok `user` tworzy pusty wpis. | wprowadzana | decyzja z planowania (`single_config_entry`) | nowe: `manifest.json` (`single_config_entry`, `config_flow`); nowe: `config_flow.py`; nowe: testy przepływu | pierwszy przepływ tworzy wpis z pustymi danymi; drugi przepływ przy istniejącym wpisie kończy się przerwaniem z kodem `single_instance_allowed` (sprawdzany kod, nie sam typ wyniku) | 1 | — | — | Jedność wymusza HA z manifestu: próbny szkielet w obrazie 2026.12.2 dostał `single_instance_allowed` bez własnego kodu przepływu. |
| N4 | Własny cykl: `async_track_time_interval` co 5 min (stała w `const.py`), rejestrowany przez `entry.async_on_unload`, niezależny od encji. Przebieg zwiększa licznik, zapisuje czas ostatniego przebiegu w `runtime_data` i loguje na poziomie debug. Bez `DataUpdateCoordinator`. | wprowadzana | `.claude/rules/integracja-ha.md:24`; `tech-stack.md:50`; decyzja właściciela 2026-12-14 (5 min, pusty cykl) | nowe: `__init__.py` (`async_setup_entry`); nowe: `const.py`; nowe: `runtime_data`; nowe: testy z `async_fire_time_changed` | czas tuż przed interwałem (brak przebiegu) i równo w interwale (jeden przebieg); trzy interwały z rzędu (licznik 3); po wyładowaniu wpisu brak przebiegów; po przeładowaniu licznik od zera i jeden timer, nie dwa | 1 | 288 przebiegów na dobę, ok. 105 tys. na rok; `int` Pythona bez limitu; czas jako `datetime` UTC. Licznik żyje w pamięci i zeruje się po restarcie albo przeładowaniu | — | Kolejność: następny przebieg planowany przed bieżącym, `helpers/event.py:1503-1508`. |
| N5 | Stan integracji leży w `entry.runtime_data` z typem `type PredictiveRegulatorConfigEntry = ConfigEntry[RuntimeData]`. Integracja nie używa `hass.data[DOMAIN]` i nie tworzy encji. | wprowadzana | `.claude/rules/integracja-ha.md:22`, `:25` | nowe: `__init__.py`; nowe: dataclass `RuntimeData`; nowe: test braku encji domeny | licznik i czas dostępne przez `entry.runtime_data` po starcie; po wyładowaniu `runtime_data` nie istnieje; zero encji domeny po starcie i po przebiegu cyklu | 1 | — | — | Usuwanie `runtime_data` przy wyładowaniu: `config_entries.py:1168-1169`. |
| N6 | Wersje są spójne: `pytest-homeassistant` w tej samej wersji co HA w obrazie testowym (2026.12.2), ten sam tag w hassfest i `ha-dev`; minimum integracji (2026.12.0) jest takie samo w kodzie i `hacs.json`, a obraz testowy je spełnia. | wprowadzana | `.claude/rules/integracja-ha.md:6`; decyzje właściciela 2026-12-14 | nowe: usługa testowa w `docker-compose.yaml`; zmieniana: `ha-dev` (`docker-compose.yaml:76`); nowe: `pyproject.toml` (pin); nowe: `hacs.json`; nowe: `const.py`; nowe: test spójności; zastana: `ha-env`, `ha-a72` (`docker-compose.yaml:44`, `:60`, `:62`) zostają na 2026.10.4 | wersja pakietu testowego różna od wersji HA w obrazie (test pada); `hacs.json` z innym minimum niż stała (test pada); obraz poniżej minimum (test pada) | 1 | — | — | Grep `2026\.1[0-2]` w repo bez `.dev/`: 2026.10.4 tylko w `docker-compose.yaml:41,44,60,62,76` i w dokumentach. |
| N7 | Układ dystrybucji: kod w `custom_components/predictive_regulator/`; `hacs.json` w korzeniu (`name`, `homeassistant`); `manifest.json` z kluczami `domain`, `name`, `codeowners`, `config_flow`, `dependencies`, `documentation`, `integration_type`, `iot_class`, `issue_tracker`, `requirements`, `single_config_entry`, `version`, bez wymagań; `brand/icon.png`; `translations/en.json`. Walidacja hassfest. | wprowadzana | `.claude/rules/integracja-ha.md:12`, `:17`; `tech-stack.md:44` | nowe: `manifest.json`, `hacs.json`, `brand/icon.png`, `translations/en.json`; nowe: usługa hassfest; nowe: test manifestu | brak wymagań (pusta lista); `version` poprawna dla AwesomeVersion; klucze posortowane tak, jak wymaga hassfest; adresy `documentation` i `issue_tracker` wskazują repo na GitHubie | 1 | — | — | Wymagania hassfest odczytane w obrazie hassfest 2026.12.2; ikona inna niż 256×256 daje dla integracji własnej tylko ostrzeżenie, nie błąd (`brand_images.py:42-47`). |
| N9 | Zero typów dynamicznych w kodzie integracji i testach: żadne wyrażenie nie ma typu `Any`, także pochodzące z API HA; jawne `Any` w adnotacjach zakazane. Jedyny wyjątek: linia z zamkniętej listy w zmianie 2 fazy 1, oznaczona `# type: ignore[misc]  # Any from HA API: …`. | wprowadzana | decyzje właściciela z przeglądu planu 2026-12-14 („zakaz Any wszędzie”, „wyjątki w miejscu użycia”) | nowe: `pyproject.toml` (`[tool.mypy]`: `disallow_any_explicit`, `disallow_any_expr`, `disallow_any_unimported`, `disallow_any_decorated`; `[tool.ruff]`: `ANN`, `PGH`); nowe: test pakietu czytający `pyproject.toml` | adnotacja `Any` w kodzie (mypy i ruff `ANN401` padają); wartość `Mapping[str, Any]` z wyniku przepływu użyta bez zawężenia (mypy pada); `# type: ignore` bez kodu (ruff `PGH003` pada); `pyproject.toml` bez jednej z czterech flag mypy albo bez `ANN` (test pakietu pada); `# type: ignore` bez komentarza „Any from HA API:” w `custom_components` albo `tests` (test pakietu pada) | 1 | — | — | API HA zwraca `Any`: `helpers/config_validation.py:1305`, `data_entry_flow.py:174`, `helpers/event.py:1521` w obrazie 2026.12.2. |
| N8 | Testy, lint i typy działają wyłącznie w kontenerze z obrazem HA, nigdy na komputerze dewelopera. Hook gita uruchamia ruff i mypy w kontenerze. | wprowadzana | `.claude/rules/integracja-ha.md:35`; `tech-stack.md:82`; `CLAUDE.md` | nowe: usługa testowa w `docker-compose.yaml`; nowe: `.githooks/pre-commit`; nowe: `pyproject.toml` | uruchomienie od czystego obrazu (budowa, instalacja, testy); mypy strict na typowanym `ConfigEntry`; limit pamięci usługi wystarcza na mypy i pytest | 1 | — | — | Limit 1800m z kotwicy `x-limits` nie był mierzony; usługa testowa ma własny limit sprawdzony w fazie. |

### Operacje, które zmieniają dane reguł
| ID | Operacja | Zakres | Gdzie | Dotyczy | Przelicza | Rozstrzygnięcie | Warunek wyzwolenia wobec rodzeństwa | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|
| M1 | utworzenie wpisu (krok `user`, pusty wpis) | wprowadzana | nowe: `config_flow.py` | N3, N4, N5 | tak (HA woła `async_setup_entry`, który rejestruje timer) | faza 1 | — | — |
| M2 | usunięcie wpisu z UI | wprowadzana | nowe: `async_unload_entry` w `__init__.py` | N2, N4, N5 | tak dla N4 i N5 (timer anulowany, `runtime_data` usunięte). Dla N2 nie i tak ma zostać: zgłoszenie dotyczy wersji HA, nie wpisu; znika z widoku Napraw po restarcie, a z rejestru po udanym starcie | faza 1 | — | Zgłoszenie tworzy `async_setup` domeny, nie wpis; po restarcie nieaktywne: `helpers/issue_registry.py:84-92`, `577-595`. |
| M3 | wyładowanie albo przeładowanie wpisu | wprowadzana | nowe: `async_unload_entry` | N4, N5 | tak (timer anulowany, licznik od zera po przeładowaniu) | faza 1 | — | `config_entries.py:1160-1170`. |
| M4 | restart HA | wprowadzana | nowe: `async_setup`, `async_setup_entry` | N1, N2, N4 | tak (sprawdzenie wersji od nowa, licznik od zera) | faza 1 | Timer startuje po udanym `async_setup_entry`; rodzeństwa w repo nie ma | — |
| M5 | zmiana wersji HA (aktualizacja z za starej na wystarczającą albo cofnięcie) | wprowadzana | nowe: `async_setup` | N1, N2 | tak (zgłoszenie tworzone przy za starej, usuwane po udanym starcie) | faza 1 | Warunek: wersja HA kontra stała minimum; rodzeństwa nie ma | Produkcja 2026.10.4 jest poniżej minimum: krok wdrożeniowy 4. |
| M6 | aktualizacja integracji (nadpisanie katalogu przez Marketplace) | wprowadzana | poza kodem repo | N6, N7 | nie, bo nie ma czego przeliczać: szkielet nie zapisuje danych na dysku | faza 1 (brak danych w katalogu integracji) | — | `.claude/rules/integracja-ha.md:14`. |

### Miejsca wpięcia i ścieżki błędu
| ID | Gdzie nowy kod wchodzi | Co dzieje się po nim | Skutek wyjątku | Rozstrzygnięcie | Kto tworzy, zmienia i usuwa rekord | Dowód przesłanki |
|---|---|---|---|---|---|---|
| P1 | nowe: `async_setup` w `__init__.py`, wołany przez loader HA | Przy True HA ustawia wpisy domeny. Przy False domena nie jest ustawiona i wpis nie startuje. Zgłoszenie w Naprawach powstaje albo znika w tym kroku | HA loguje ślad i pokazuje powiadomienie, domena nie jest ustawiona. Szkielet nie ma źródeł wyjątku poza porównaniem wersji, które nie rzuca dla poprawnej wersji HA | faza 1: porównanie przez AwesomeVersion; wynik zawsze `bool` | — | `setup.py:556-590`. |
| P2 | nowe: `async_setup_entry`, wołany przez cykl życia wpisu | Wpis jest załadowany, a timer zarejestrowany po ustawieniu `runtime_data` | Wpis przechodzi w stan błędu setupu, bez ponowień. Kolejność: najpierw `runtime_data`, potem timer. Funkcje z `async_on_unload` biegną także po nieudanym setupie, więc zarejestrowany timer zostaje anulowany | faza 1 | — | `config_entries.py:887`, `1060`, `1036-1038`. |
| P3 | nowe: akcja cyklu (`async def`, bez `@callback`) | Nic: przebieg kończy się na liczniku, czasie i logu | Kolejny przebieg jest już zaplanowany, a błąd trafia do dziennika („Error doing job”). Cykl się nie zatrzymuje. Ważne dla późniejszego sterowania zaworami | faza 1 (przyjęte zachowanie HA, bez własnej obsługi w szkielecie) | — | `helpers/event.py:1503-1508`; `runner.py:230-235`. |
| P4 | nowe: `async_unload_entry` | HA wykonuje funkcje z `async_on_unload` (anuluje timer) i usuwa `runtime_data` | Wyjątek zostawiłby timer w działaniu. Szkielet zwraca None bez pracy, więc nie ma źródła wyjątku | faza 1 | — | `config_entries.py:1160-1178`; None jako wynik udany, a bool tylko tolerowany w integracjach własnych: `config_entries.py:348-366`. |
| P5 | nowe: krok `user` w `config_flow.py` | Powstaje wpis, HA woła `async_setup_entry` | Wyjątek kończy przepływ błędem w UI bez wpisu. Krok nie ma źródeł wyjątku | faza 1 | — | Próbny szkielet w obrazie 2026.12.2. |

### Wiedza do zastosowania
- Lekcji i faktów projektu nie ma (brak `lessons.md` we wszystkich warstwach).
- `.claude/rules/integracja-ha.md:13`: instalacja ręczna omija próg z `hacs.json`, więc wersję wymusza tylko kod w `async_setup`. Test pilnuje kodu.
- `.claude/rules/integracja-ha.md:24`: timer zamiast `DataUpdateCoordinator` to świadome odstępstwo od dokumentacji HA.
- `.claude/rules/integracja-ha.md:32-35`: tylko `pytest-homeassistant`; `pytest-homeassistant-custom-component` jest zakazany; fikstura `enable_custom_integrations` jest zbędna.
- `.claude/rules/integracja-ha.md:7-9`: gdy dokumentacja różni się od obrazu, rozstrzyga obraz. Rozbieżność „voluptuous usunięty z HA” (blog) kontra voluptuous 0.16.0 obecny w obrazie 2026.12.2 trafia do notatek zmiany.
- `docker-compose.yaml:7`: zawsze `-f docker-compose.yaml`, bo `COMPOSE_FILE` w powłoce wskazuje inny projekt.
- Sonda pomiarowa w testowym HA (konfiguracja YAML, `hass.states.async_set`) używa wzorców zakazanych w tym kodzie. Nie jest wzorcem.

### Luki rozstrzygnięte w planowaniu
- N1, P1: czy False z `async_setup` blokuje wpisy i w jakim stanie zostają — rozstrzygnięte odczytem kodu obrazu 2026.12.2: domena nie jest ustawiona, wpis nie startuje (2026-12-14).
- M2: co ze zgłoszeniem w Naprawach po usunięciu wpisu przy za starej wersji — zgłoszenie dotyczy wersji HA, nie wpisu, jest nietrwałe i znika z widoku po restarcie (w rejestrze zostaje jako nieaktywne do udanego startu); zostaje bez dodatkowego kodu (2026-12-14).
- P2, P3, P4: skutki wyjątków w setupie wpisu, w cyklu i w wyładowaniu — rozstrzygnięte odczytem kodu obrazu; cykl przeżywa wyjątek, a szkielet nie ma źródeł wyjątków w setupie i wyładowaniu (2026-12-14).
- N7: adresy w manifeście — właściciel podał repo `github.com/artkoz8/ha_predictive_regulator`; `documentation` wskazuje repo, `issue_tracker` jego zakładkę Issues, `codeowners` zostaje puste (2026-12-14).
- N6: produkcja 2026.10.4 jest poniżej minimum 2026.12.0 — aktualizacja produkcji to krok wdrożeniowy przed instalacją na produkcji, wykonywany przy uruchomieniu u właściciela, za osobną zgodą (2026-12-14).
- N4: licznik i czas ostatniego przebiegu żyją tylko w pamięci — wynika z decyzji o pustym cyklu; zapis trwały dochodzi z pomiarami czasu działania (2026-12-14).
- N8: limit pamięci usługi testowej — usługa ma własny limit, sprawdzany w fazie (kryterium automatyczne) (2026-12-14).

## What We're NOT Doing

- Konfiguracja instalacji (pomieszczenia, strefy, zawory), rejestr parametrów, źródła wejść, podstawa, blokada i warstwa wykonawcza: kolejne kawałki roadmapy.
- Magazyn danych (SQLite, `Store`), pomiary czasu działania, panel, akcje dla automatyzacji.
- Konfigurowalny odstęp cyklu: stała 5 min do czasu rejestru parametrów.
- Podpięcie zdalnego repo, push, CI na GitHubie i akcja HACS: osobna praca po założeniu repo.
- Aktualizacja produkcyjnego HA do 2026.12: operacja właściciela przy uruchomieniu u niego (krok wdrożeniowy 4).
- Zmiana obrazów usług pomiarowych `ha-env`, `ha-a72`, `glibc-env`: zostają lustrem produkcji 2026.10.4.
- Usunięcie sondy pomiarowej z konfiguracji testowego HA.
- Lint i typy skryptów analizy w `tools/thermal_analysis/`: osobne zadanie z tym samym rygorem (ruff, mypy strict bez typów dynamicznych), decyzja właściciela z przeglądu planu 2026-12-14. Warunek ważności: skrypty nie są częścią integracji ani testów; gdy trafią do gita przed końcem tej zmiany, filtr plików hooka gita je pominie, a zadanie trzeba wykonać przed ich commitem.
- Test ręczny ścieżki „za stary HA” w testowym HA: konfiguracji po migracji do 2026.12 nie da się bezpiecznie cofnąć, więc tę ścieżkę pokrywają testy automatyczne.

## Implementation Approach

Jedna faza. Najpierw środowisko: usługa testowa i hassfest w `docker-compose.yaml`, `pyproject.toml`, hook gita. Potem kod integracji z testami, walidacja hassfest, aktualizacja dokumentów fundamentu i test ręczny w testowym HA.

Usługa testowa jest budowanym obrazem na bazie `raspberrypi4-64-homeassistant:2026.12.2`, tak jak `ha-a72`. Pakiety testowe instaluje się przy budowie z grupy uv w `pyproject.toml`, z `--index-strategy unsafe-best-match`, żeby każde uruchomienie testów nie instalowało ich od nowa. Wersja obrazu i pin `pytest-homeassistant` zmieniają się razem. Pilnuje tego test spójności N6: rozjazd wersji kazałby uv doinstalować inne HA niż to w obrazie.

## Critical Implementation Details

- **Odczyt wersji HA w czasie wywołania.** Sprawdzenie wersji to czysta funkcja `(bieżąca, minimum) → bool` na AwesomeVersion, testowana klasami danych z N1. `async_setup` odczytuje `homeassistant.const.__version__` przez moduł w chwili wywołania, nie przez import nazwy przy ładowaniu modułu. Dzięki temu test integracyjny może podstawić wersję.
- **Kolejność w `async_setup_entry`.** Najpierw `runtime_data`, potem rejestracja timera przez `entry.async_on_unload`. Akcja cyklu jest `async def` bez `@callback` (zakaz `Any`, N9) i bez pracy w executorze; HA uruchamia ją jako zadanie w tle.

## Phase 1: Szkielet integracji z testami w kontenerze

### Overview

Środowisko testowe i narzędzia, kod integracji `predictive_regulator` z testami reguł N1–N9, walidacja hassfest, dopisanie decyzji o wersji HA do dokumentów fundamentu i test ręczny w testowym HA.

Przegląd fazy: po całości — jedyna faza planu.

### Changes Required:

#### 1. Środowisko testowe

**File**: `docker-compose.yaml`

**Intent**: Dodać usługę testową i usługę hassfest na 2026.12.2 oraz przenieść testowe HA na 2026.12.2 z integracją montowaną z repo. Usługi pomiarowe zostają bez zmian.

**Contract**:
- Nowa usługa `ha-test` buduje obraz `termostat/ha-test:2026.12.2` z `raspberrypi4-64-homeassistant:2026.12.2`, instaluje przy budowie grupę testową z `pyproject.toml` (`uv pip install --system`, `--index-strategy unsafe-best-match`), montuje korzeń repo jako `.:/repo`, ma `working_dir: /repo` (komendy i względne ścieżki z hooka gita działają w repo) i własny `mem_limit`, bez kotwicy `x-limits`.
- Domyślna komenda uruchamia kolejno `ruff check custom_components tests`, `ruff format --check custom_components tests`, `mypy custom_components tests` i `pytest`. Ruff i mypy sprawdzają tylko integrację i testy; skrypty analizy w `tools/` są poza tą zmianą (decyzja właściciela z przeglądu planu 2026-12-14).
- Nowa usługa `hassfest` (`ghcr.io/home-assistant/hassfest:2026.12.2`, `platform: linux/amd64`) montuje korzeń repo w `/github/workspace`.
- `ha-dev`: obraz `2026.12.2` i dodatkowy wolumen `./custom_components/predictive_regulator:/config/custom_components/predictive_regulator:ro`.
- Komentarz w nagłówku pliku opisuje nowe usługi i komendy, z `-f docker-compose.yaml`.

#### 2. Konfiguracja narzędzi

**File**: `pyproject.toml`, `.githooks/pre-commit`

**Intent**: Jedno miejsce konfiguracji narzędzi deweloperskich zgodne z regułami repo i kontrola przed commitem zwykłym hookiem gita.

**Contract**:
- `pyproject.toml`:
  - `requires-python = ">=3.14.2"`;
  - `[dependency-groups]` z grupą testową: `pytest-homeassistant==2026.12.2`, ruff, mypy;
  - `[tool.pytest.ini_options]` z `asyncio_mode = "auto"`, `asyncio_default_fixture_loop_scope = "function"`, `addopts = "-p no:respx"`, `pythonpath = ["."]`, `testpaths = ["tests"]`;
  - `[tool.mypy]` z `strict = true`, `python_version = "3.14"` i zakazem typów dynamicznych (N9): `disallow_any_explicit = true`, `disallow_any_expr = true`, `disallow_any_unimported = true`, `disallow_any_decorated = true`; obejmuje `custom_components` i `tests`. HA w obrazie jest zainstalowany w trybie edytowalnym przez hak importu (`__editable___homeassistant_2026_12_2_finder.py`), którego mypy nie widzi, więc `mypy_path = "/usr/src/homeassistant"` oraz `[[tool.mypy.overrides]]` dla `module = "homeassistant.*"` z `follow_imports = "silent"` (typy HA są czytane, a błędy kodu HA nie są zgłaszane);
  - `[tool.ruff]` z `target-version = "py314"` i jawną listą reguł: `E`, `F`, `W`, `I`, `UP`, `B`, `SIM`, `RUF`, `ASYNC`, `PTH`, `TC`, `ANN` (w tym `ANN401`), `PGH` (zakaz `# type: ignore` bez kodu błędu).
  - Wartość z API HA, której typ zawiera `Any`, nasz kod najpierw zawęża adnotacją albo `cast` do nazwanego typu. Gdzie mypy zgłasza błąd mimo zawężenia, bo `Any` siedzi w samym typie HA, linia dostaje wyjątek w miejscu użycia: `# type: ignore[misc]  # Any from HA API: <funkcja HA i jej typ>` (decyzja właściciela z przeglądu planu 2026-12-14: pełny zakaz także w testach, wyjątki w miejscu użycia). Inny `# type: ignore` jest zakazany.
  - Zamknięta lista miejsc, w których wyjątek jest dopuszczony (sprawdzona próbnym mypy z czterema flagami): zwrot kroku przepływu `async_create_entry(...) -> ConfigFlowResult` z `data: Mapping[str, Any]` (`config_entries.py:3665-3675`, `data_entry_flow.py:174`); `CONFIG_SCHEMA = cv.config_entry_only_config_schema(...)` (`helpers/config_validation.py:1305`); w testach: `await hass.config_entries.flow.async_init(...)` (`config_entries.py:1590-1596`), odczyt pól wyniku przepływu, `async_setup_component(hass, DOMAIN, {})`, `MockConfigEntry(..., data={})`. Nowe miejsce spoza listy wymaga dopisania go do planu albo notatki zmiany z sygnaturą HA.
  - Akcja cyklu to `async def` bez dekoratora `@callback`: dekorator ma w typie `Any` (`core.py:217`), a `async_track_time_interval` przyjmuje korutynę (`helpers/event.py:1521`).
- `.githooks/pre-commit`: skrypt powłoki uruchamiający ruff check, ruff format --check i mypy przez `docker compose -f docker-compose.yaml run --rm -T ha-test …`, tylko gdy commit dotyka `custom_components/`, `tests/` albo `pyproject.toml`. Włączany raz w klonie: `git config core.hooksPath .githooks`. Decyzja właściciela 2026-12-14: bez prek i innych narzędzi do hooków na komputerze dewelopera.
- Bez `requirements-dev.txt` i bez pip.

#### 3. Integracja

**File**: `custom_components/predictive_regulator/` (`manifest.json`, `const.py`, `__init__.py`, `config_flow.py`, `translations/en.json`, `brand/icon.png`), `hacs.json`

**Intent**: Szkielet integracji, który realizuje reguły N1–N7.

**Contract**:
- `manifest.json`:
  - `domain` `predictive_regulator` i `name` „Predictive Regulator” na początku, reszta kluczy alfabetycznie;
  - `codeowners: []`, `config_flow: true`, `dependencies: []`;
  - `documentation: https://github.com/artkoz8/ha_predictive_regulator`, `issue_tracker: https://github.com/artkoz8/ha_predictive_regulator/issues`;
  - `integration_type: service`, `iot_class: calculated`, `requirements: []`, `single_config_entry: true`, `version: 0.1.0`.
- `hacs.json`: `name` „Predictive Regulator”, `homeassistant` „2026.12.0”.
- `const.py`: `DOMAIN`, `MIN_HA_VERSION = "2026.12.0"`, `CYCLE_INTERVAL = timedelta(minutes=5)` z komentarzem, że wartość zastąpi rejestr parametrów.
- `__init__.py`:
  - `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)`;
  - `async_setup` sprawdza wersję (N1, N2): za stara wersja oznacza błąd w dzienniku, nietrwałe zgłoszenie `unsupported_ha_version` z poziomem błędu i bez naprawy (dane zastępcze `required_version`, `current_version`) oraz `return False`; wystarczająca wersja oznacza usunięcie zgłoszenia i `return True`;
  - `@dataclass(slots=True) RuntimeData` (licznik przebiegów, czas ostatniego przebiegu jako `datetime | None`);
  - `type PredictiveRegulatorConfigEntry = ConfigEntry[RuntimeData]`;
  - `async_setup_entry` ustawia `runtime_data`, a potem rejestruje timer (N4, N5); zwraca None (`-> None`), błąd zgłasza wyjątkiem;
  - `async_unload_entry` zwraca None (`-> None`). Obie funkcje nie zwracają bool: HA 2026.12.2 traktuje bool jako przestarzały (`config_entries.py:348-366`).
- `config_flow.py`: klasa przepływu z `VERSION = 1`, krok `user` tworzy wpis z pustymi danymi; jednego wpisu pilnuje manifest.
- `translations/en.json`:
  - `config.step.user` (tytuł i opis);
  - `config.abort.single_instance_allowed`;
  - `issues.unsupported_ha_version` (tytuł, opis z obiema wersjami).
- `brand/icon.png`: prosta ikona 256×256 PNG.

#### 4. Testy

**File**: `tests/conftest.py`, `tests/test_init.py`, `tests/test_config_flow.py`, `tests/test_version.py`, `tests/test_package.py`

**Intent**: Przypiąć reguły N1–N7 testami przez publiczne interfejsy HA (`hass.config_entries`, rejestr zgłoszeń, `async_fire_time_changed`), z klasami danych z mapy.

**Contract**:
- Import `MockConfigEntry` i `async_fire_time_changed` z `pytest_homeassistant.common`.
- Wspólna fikstura wpisu w `conftest.py`.
- Test spójności wersji (N6):
  - `importlib.metadata.version("pytest-homeassistant")` jest równe `homeassistant.const.__version__`;
  - `hacs.json` ma minimum równe `MIN_HA_VERSION`;
  - wersja HA w obrazie spełnia minimum.
- Test pakietu (N7): klucze i ich kolejność w manifeście, puste `requirements`, wersja poprawna dla AwesomeVersion, wymagane klucze tłumaczeń obecne.
- Test konfiguracji typów (N9): `pyproject.toml` ma w `[tool.mypy]` `strict` i cztery flagi `disallow_any_*` równe `true`, a w `[tool.ruff]` reguły `ANN` i `PGH`; asercja każdej flagi osobno, z dokładną wartością. Każda linia z `# type: ignore` w plikach `.py` w `custom_components` i `tests` ma kod `[misc]` i komentarz „Any from HA API:”; test najpierw sprawdza, że przeszukał niepustą listę plików.
- Asercje muszą paść na złym wyniku:
  - wynik, który da się policzyć, ma asercję dokładnej wartości, nie nierówności (licznik równy 3 po trzech interwałach, równy 0 przed interwałem; zgłoszenie z `required_version` równym `2026.12.0` i `current_version` równym podstawionej wersji);
  - przerwanie przepływu sprawdza kod powodu (`single_instance_allowed`), nie sam typ wyniku;
  - odczyt klucza ze słownika wyniku albo danych zastępczych najpierw sprawdza, że klucz istnieje.

#### 5. Dokumenty fundamentu

**File**: `context/foundation/tech-stack.md`, `context/foundation/roadmap.md`, `context/foundation/stack-assessment.md`

**Intent**: Zastąpić lukę „wersja HA w testach i na produkcji” podjętą decyzją, żeby kolejne kawałki nie czytały jej jako otwartej.

**Contract**:
- `tech-stack.md`, sekcja „Luki”: wpis o wersji HA przechodzi do decyzji:
  - testy na obrazie Pi 2026.12.2;
  - minimum integracji 2026.12.0;
  - produkcję trzeba zaktualizować przed instalacją;
  - repo na GitHubie założone, CI nadal otwarte.
- `roadmap.md`: w F-01 warunek „≥ 2026.11” zmienia się na „2026.12.2 w testach, minimum 2026.12.0”, a niewiadoma o wersji HA zostaje rozstrzygnięta (pytanie otwarte nr 22). Blokada w S-14 brzmi „HA ≥ 2026.12.0”. Statusu kawałka nie zmieniamy, bo robi to archiwizacja. Wiersz „Deploy / infra” (`roadmap.md:79`) mówi, że `ha-dev` i usługa testowa są na 2026.12.2, usługi pomiarowe na 2026.10.4, a repo na GitHubie jest założone (CI nadal brak).
- `stack-assessment.md`: luka o wersji HA (`:127`) i „Blokada praktyczna” (`:192`) dostają dopisek, że blokada jest zdjęta (usługa testowa na 2026.12.2 z `pytest-homeassistant==2026.12.2`); zdania o stanie z dnia oceny (`:30`, `:48`, `:92`) zostają jako zapis tamtego stanu.

### Success Criteria:

#### Automated Verification:

- Obraz testowy buduje się: `docker compose -f docker-compose.yaml build ha-test`
- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`, a mypy odczytuje typy HA (jednorazowa próbka z celowym błędem typu wobec API HA, np. `entry.runtime_data` przypisane do `int`, jest zgłaszana; próbka z adnotacją `Any` jest zgłaszana przez mypy i ruff `ANN401`, a próbka z niezawężoną wartością `data` z wyniku przepływu HA przez mypy; próbki nie trafiają do repo)
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Hook gita przechodzi: `.githooks/pre-commit` kończy się kodem 0 przy zmianach w `custom_components/` i `tests/` w indeksie
- Usługa testowa mieści się w swoim limicie pamięci (pełny przebieg bez zabicia procesu przez limit, kod wyjścia 0)
- Reguły N1, N2, N3, N4, N5, N6, N7, N9 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- Testowe HA na 2026.12.2 startuje po kopii konfiguracji, a dziennik nie ma błędów `predictive_regulator`
- Integrację „Predictive Regulator” da się dodać z panelu i wpis jest załadowany
- Druga próba dodania kończy się komunikatem o jednym dozwolonym wpisie
- Po dodaniu nie ma żadnej encji domeny `predictive_regulator`, a Naprawy nie mają zgłoszenia tej integracji
- Przeładowanie i usunięcie wpisu z panelu kończą się bez błędów w dzienniku

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome (Claude in Chrome), wyłącznie na testowym HA `localhost:18123`, i oddaje raport z przebiegu. Kopia konfiguracji testowego HA (krok wdrożeniowy 1) idzie przed pierwszym startem na 2026.12.2.

---

## Testing Strategy

### Unit Tests:

- Funkcja porównania wersji: klasy danych z N1 (równa minimum, wersja beta, porównania, w których tekst daje zły wynik, wersja produkcji).
- Manifest, `hacs.json` i tłumaczenia (N6, N7).

### Integration Tests:

- Setup i wyładowanie wpisu przez `hass.config_entries`: stan LOADED, `runtime_data`, brak encji (N5).
- Cykl z `async_fire_time_changed`: przed interwałem, w interwale, trzy interwały, po wyładowaniu, po przeładowaniu (N4).
- Za stara wersja: setup zwraca False, wpis nie jest LOADED, zgłoszenie z obiema wersjami w rejestrze, brak przebiegów cyklu (N1, N2).
- Zgłoszenie utworzone przed startem przez `ir.async_create_issue` (w drugim wariancie także zignorowane przez `ir.async_ignore_issue`), potem udany start w świeżej instancji HA: zgłoszenia nie ma w rejestrze (N2). Test nie robi drugiego startu domeny po porażce w tej samej instancji, bo HA zapamiętuje wynik False.
- Przepływ: pierwszy tworzy wpis, drugi kończy się `single_instance_allowed` (N3).

### Manual Testing Steps:

1. Kopia konfiguracji testowego HA z datą i sumą kontrolną, potem `docker compose -f docker-compose.yaml up -d ha-dev`.
2. W panelu `localhost:18123`: Ustawienia → Urządzenia i usługi → Dodaj integrację → „Predictive Regulator”. Wpis załadowany.
3. Druga próba dodania: komunikat o jednym wpisie.
4. Encje: brak encji `predictive_regulator`. Naprawy: brak zgłoszenia integracji.
5. Przeładowanie i usunięcie wpisu, potem przegląd dziennika.

## Performance Considerations

Jedyna ścieżka cykliczna to przebieg co 5 minut: jedno zwiększenie licznika i jedno przypisanie czasu w pamięci, bez odczytów i zapisów. Koszt nie rośnie z czasem, a licznik po roku ma ok. 105 tys. Sprawdzenie wersji biegnie raz przy starcie domeny.

## Migration Notes

Brak danych do migracji: integracja nie zapisuje niczego na dysku. Konfiguracja testowego HA przechodzi migrację HA z 2026.10.4 do 2026.12.2 przy pierwszym starcie. Powrót oznacza przywrócenie kopii z kroku 1 i obrazu 2026.10.4.

Rozbieżność do notatki zmiany: według bloga deweloperów HA voluptuous nie jest już instalowany, a obraz 2026.12.2 ma voluptuous 0.16.0. Rozstrzyga obraz.

### Kroki wdrożeniowe

| # | Co | Gdzie | Kiedy | Jak sprawdzić | Faza |
|---|---|---|---|---|---|
| 1 | Kopia katalogu konfiguracji testowego HA (zmienna `HA_DEV_CONFIG`, domyślnie katalog konfiguracji `ha-dev`) do katalogu z datą w nazwie, z sumą kontrolną SHA-256 listy plików | środowisko testów ręcznych (testowe HA) | przed pierwszym startem `ha-dev` na 2026.12.2 | suma kontrolna kopii równa sumie oryginału; plik `.HA_VERSION` w kopii ma 2026.10.4 | 1 |
| 2 | Obraz `ha-test` budowany automatycznie przy każdym `docker compose -f docker-compose.yaml run --rm ha-test` (z pamięci warstw, także po zmianie tagu obrazu albo grupy testowej); ręczne `docker compose -f docker-compose.yaml build ha-test` jest opcjonalne | każda maszyna deweloperska | przy pierwszym uruchomieniu testów, bez osobnej czynności | obraz `termostat/ha-test:2026.12.2` na liście `docker images`; `run --rm ha-test pytest` kończy się kodem 0 | 1 |
| 3 | `git config core.hooksPath .githooks` w korzeniu repo | każdy klon repo | przed pierwszym commitem tej zmiany | `git config --get core.hooksPath` zwraca `.githooks` | 1 |
| 4 | Aktualizacja produkcyjnego HA do wersji co najmniej 2026.12.0 (operacja właściciela, osobna zgoda) | produkcja | przed instalacją integracji na produkcji | Ustawienia → Informacje pokazuje wersję ≥ 2026.12.0; integracja startuje bez zgłoszenia `unsupported_ha_version` | 1 |

## References

- Roadmapa: `context/foundation/roadmap.md` (F-01)
- Stos: `context/foundation/tech-stack.md`
- Reguły: `.claude/rules/integracja-ha.md`
- Kod HA 2026.12.2 w obrazie: `homeassistant/setup.py:556-590`, `homeassistant/config_entries.py:1109-1178`, `2588-2620`, `homeassistant/helpers/event.py:1465-1525`, `homeassistant/helpers/issue_registry.py:72-120`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Szkielet integracji z testami w kontenerze

#### Automated

- [x] 1.1 Obraz testowy buduje się: `docker compose -f docker-compose.yaml build ha-test` — b951fd6
- [x] 1.2 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — b951fd6
- [x] 1.3 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`, a mypy odczytuje typy HA (jednorazowa próbka z celowym błędem typu wobec API HA, np. `entry.runtime_data` przypisane do `int`, jest zgłaszana; próbka z adnotacją `Any` jest zgłaszana przez mypy i ruff `ANN401`, a próbka z niezawężoną wartością `data` z wyniku przepływu HA przez mypy; próbki nie trafiają do repo) — b951fd6
- [x] 1.4 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — b951fd6
- [x] 1.5 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — b951fd6
- [x] 1.6 Hook gita przechodzi: `.githooks/pre-commit` kończy się kodem 0 przy zmianach w `custom_components/` i `tests/` w indeksie — b951fd6
- [x] 1.7 Usługa testowa mieści się w swoim limicie pamięci (pełny przebieg bez zabicia procesu przez limit, kod wyjścia 0) — b951fd6
- [x] 1.8 Reguły N1, N2, N3, N4, N5, N6, N7, N9 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — b951fd6

#### Manual

- [x] 1.9 Testowe HA na 2026.12.2 startuje po kopii konfiguracji, a dziennik nie ma błędów `predictive_regulator` — b951fd6, raport `evidence/manual-panel-test-2026-12-15.md`
- [x] 1.10 Integrację „Predictive Regulator” da się dodać z panelu i wpis jest załadowany — b951fd6, raport `evidence/manual-panel-test-2026-12-15.md`
- [x] 1.11 Druga próba dodania kończy się komunikatem o jednym dozwolonym wpisie — b951fd6, raport `evidence/manual-panel-test-2026-12-15.md`
- [x] 1.12 Po dodaniu nie ma żadnej encji domeny `predictive_regulator`, a Naprawy nie mają zgłoszenia tej integracji — b951fd6, raport `evidence/manual-panel-test-2026-12-15.md`
- [x] 1.13 Przeładowanie i usunięcie wpisu z panelu kończą się bez błędów w dzienniku — b951fd6, raport `evidence/manual-panel-test-2026-12-15.md`
