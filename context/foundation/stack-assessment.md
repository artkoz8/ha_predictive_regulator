---
project: predykcyjny-regulator-temperatury
assessed_at: 2026-11-21T22:20:00+01:00
agent_readiness: ready-with-compensation
context_type: greenfield  # kodu integracji jeszcze nie ma; oceniany jest stos zapisany w tech-stack.md
stack_components:
  language: Python >= 3.14.2 z mypy w trybie strict
  framework: integracja niestandardowa Home Assistant (config flow, podwpisy, akcje, komendy WebSocket, własny timer)
  build_tool: brak budowania części w Pythonie; pakiet JS panelu (Lit) budowany w CI, narzędzie budowania nieustalone
  test_runner: pytest-homeassistant (wersja równa wersji HA w obrazie testowym)
  package_manager: uv (narzędzia deweloperskie i testowe); wymagania runtime instaluje HA z manifest.json
  ci_provider: null  # luka: brak repozytorium zdalnego
  deployment_target: Marketplace HA (katalog HACS wbudowany w HA od 2026.11); HAOS i Container, 64-bit
gates_passed: 16
gates_failed: 3
---

# Ocena stosu pod kątem pracy z agentem AI

> **Podstawa oceny.** W repozytorium nie ma jeszcze kodu integracji ani pliku projektu Pythona (`pyproject.toml`, `manifest.json`, `hacs.json`). Ocena dotyczy więc stosu zadeklarowanego w `context/foundation/tech-stack.md` (wybór właściciela z 2026-11-21), a nie stosu wykrytego z plików. Z plików pochodzą tylko: środowiska testowe w `docker-compose.yaml`, pliki instrukcji (`CLAUDE.md`, `.claude/settings.json`) i brak CI. Każde „spełnia” w kolumnie typowania i konwencji oznacza „spełni, jeśli kod powstanie zgodnie z deklaracją”. Potwierdzi to dopiero pierwszy kod i ponowna ocena.
>
> Ocena nie wybiera stosu i nie rozstrzyga luk z `tech-stack.md`. Luki opisuje tylko przez ich wpływ na pracę agenta.
>
> Dokumentację sprawdzono w Context7 (2026-11-21): dokumentacja deweloperska HA (`/home-assistant/developers.home-assistant`, `/websites/contributors_home-assistant_io`), kod HA (`/home-assistant/core`, w tym README pakietu `pytest-homeassistant`), HACS (`/hacs/documentation`), stary pakiet testowy (`/matthewflamm/pytest-homeassistant-custom-component`), numpy (`/websites/numpy_doc`), Lit (`/websites/lit_dev`), mypy (`/websites/mypy_readthedocs_io_en_stable`), ruff (`/astral-sh/ruff`), uv (`/astral-sh/uv`), prek (`/j178/prek`, tylko wyszukanie biblioteki).
>
> Oznaczenie **[H]** to hipoteza bez potwierdzenia w źródle.

## Składniki stosu

**Język: Python ≥ 3.14.2 z mypy strict.** Minimalna wersja wynika z wymogu HA core. mypy w trybie strict ma działać od pierwszego kodu, z typowanym `ConfigEntry` przy `runtime_data`. Konfiguracji mypy jeszcze nie ma, bo nie ma `pyproject.toml`. Środowiska testowe w `docker-compose.yaml` stoją na obrazie HA 2026.10.4.

**Framework: integracja niestandardowa Home Assistant.** Cały kod w `custom_components/<domena>/`. Konfiguracja przez config flow, opcje i podwpisy (pomieszczenia i strefy). Akcje dla automatyzacji rejestrowane w `async_setup` z `CONFIG_SCHEMA`. Cykl sterowania na własnym timerze `async_track_time_interval`, bez `DataUpdateCoordinator` i bez encji. Obliczenia w executorze HA, w porcjach kończących się wyraźnie poniżej 10 s. Integracja nie wystawia wartości wewnętrznych jako encji, zgodnie z wymaganiem PRD o panelu regulatora.

**Dystrybucja: Marketplace HA (katalog HACS wbudowany w HA od 2026.11).** `hacs.json` w korzeniu, `manifest.json` z `version` i `issue_tracker`, `brand/icon.png`, `translations/en.json`, walidacja hassfest i akcją HACS. Cel wsparcia: HAOS i Container, 64-bit.

**Biblioteki obliczeniowe: numpy jako minimalna wersja zgodna z pinem HA (`numpy>=2.3.2`).** Do interpolacji krzywych, pochodnych i całek. Położenie słońca z pomocników HA, pogoda z encji pogody HA. Bibliotek modelu predykcji jeszcze nie wybrano (luka).

**Magazyn danych: `sqlite3` z biblioteki standardowej i `Store` HA.** SQLite na wektory, archiwum odstępstw i metryki czasu działania, zapis w executorze, plik w `/config/<domena>/`, hooki kopii zapasowej w `backup.py`. `Store` na konfigurację i rejestr parametrów.

**Panel: Lit we własnym pakiecie JS, budowanym w CI.** Rejestracja przez `panel_custom`, pliki przez `hass.http.async_register_static_paths`, dane przez własne komendy WebSocket z subskrypcjami. Język panelu (JavaScript czy TypeScript), narzędzie budowania i menedżer paczek Node nie są ustalone w `tech-stack.md`.

**Testy: `pytest-homeassistant`.** Oficjalny pakiet z repozytorium HA core, w wersji równej wersji HA w obrazie testowym, uruchamiany w kontenerze z obrazem HA. Konfiguracja według README pakietu: `asyncio_mode = "auto"`, `-p no:respx`. Bez starego `pytest-homeassistant-custom-component`.

**Narzędzia: ruff (lint i format), prek (uruchamianie hooków), mypy strict, uv (pakiety deweloperskie).** *Dopisek 2026-12-14: prek odpadł decyzją właściciela (bez dodatkowych narzędzi na komputerze dewelopera). Hooki uruchamia zwykły hook gita `.githooks/pre-commit`; ocena prek niżej jest historyczna.*

**CI: brak.** Nie ma `.github/workflows/` ani innego CI. Repozytorium nie ma zdalnego, a dostawca CI jest luką w `tech-stack.md`.

**Środowiska testowe: Docker.** `docker-compose.yaml` ma cztery usługi na obrazie `raspberrypi4-64-homeassistant:2026.10.4`: środowisko z tym samym Pythonem i pinami co Pi, środowisko z glibc, emulację procesora Cortex-A72 i osobne, puste HA do testów panelu na `localhost:18123`.

**Pliki instrukcji:** `CLAUDE.md` (zasady projektu), `.claude/settings.json`. Nie ma `AGENTS.md`.

## Ocena według kryteriów

| Składnik | Typowany | Konwencje | Dane treningowe | Dokumentacja | Werdykt |
|---|---|---|---|---|---|
| Python ≥ 3.14.2 z mypy strict | ✓ (deklaracja) | — | — | — | spełnia po konfiguracji |
| Integracja niestandardowa HA | — | ✓ | ~ | ~ | spełnia z kompensacją |
| Marketplace HA (katalog HACS) | — | ✓ | ✗ | ✓ | spełnia z kompensacją |
| `pytest-homeassistant` | — | ✓ | ✗ | ~ | spełnia z kompensacją |
| Panel w Lit | luka | ~ | ✓ | ✓ | spełnia z kompensacją, typowanie nieocenione |
| numpy | ✓ | — | ✓ | ✓ | spełnia |
| `sqlite3` | — | — | ✓ | ✓ | spełnia |
| ruff, mypy, uv | — | ✓ | ✓ | ✓ | spełnia |
| prek | — | — | ✗ [H] | ✓ | spełnia z kompensacją |

Legenda: ✓ spełnia, ✗ nie spełnia, ~ częściowo, — nie dotyczy, „luka” to brak decyzji, więc brak oceny.

Bilans: 16 kryteriów spełnionych, 3 niespełnione, 4 częściowo, 1 nieoceniony z powodu luki.

### Szczegóły

**Typowanie języka: spełnia, na razie jako deklaracja.** `tech-stack.md` przesądza mypy strict od pierwszego kodu i typowany `ConfigEntry`. Dokumentacja HA (reguła skali jakości `strict-typing`) mówi, że typy sprawdza mypy, a przy `runtime_data` obowiązuje własny typ `type <Nazwa>ConfigEntry = ConfigEntry[...]` w całej integracji. Dokumentacja mypy podaje zestaw opcji odpowiadający `--strict` i sposoby na biblioteki bez typów (paczki stubów, nadpisania dla modułów). Dowód braku: w repo nie ma `pyproject.toml` ani sekcji `[tool.mypy]`. Źródła: https://github.com/home-assistant/developers.home-assistant/blob/master/docs/core/integration-quality-scale/rules/strict-typing.md ; https://mypy.readthedocs.io/en/stable/existing_code.html

**Konwencje integracji HA: spełnia.** Framework narzuca układ plików, cykl życia wpisu (`async_setup_entry`, `async_unload_entry`, `entry.async_on_unload`), stan w `entry.runtime_data`, rejestrację akcji i komend WebSocket w `async_setup`. Skala jakości daje gotową listę reguł. Dwa zastrzeżenia:
- Stos świadomie odchodzi od wzorca z dokumentacji. Dokumentacja każe do cyklicznego odpytywania używać koordynatora zamiast `async_track_time_interval`. Regulator używa timera, bo koordynator bez słuchacza (a regulator nie ma encji) nie planuje kolejnych odświeżeń, a jego cykl wyłącza też opcja wpisu „wyłącz odpytywanie”. Agent, który zna tylko wzorzec z dokumentacji, będzie wracał do koordynatora. Źródło: https://contributors.home-assistant.io/core/integrations/fetching-data/
- Framework nie daje konwencji dla wnętrza regulatora: podstawy, blokady, warstwy wykonawczej, wejść logicznych, wektorów i nadzorcy. `tech-stack.md` tego podziału nie ustala, więc to luka (patrz niżej).

**Dane treningowe integracji HA: częściowo.** HA jest najpopularniejszą platformą automatyki domowej w Pythonie, a Context7 ma dla dokumentacji deweloperskiej ok. 5,7 tys. fragmentów kodu i wersjonowane migawki kodu core (do 2026.10.4). Częściowo, bo duża część wiedzy modelu pochodzi ze starszych wersji API: `hass.data[DOMAIN]` zamiast `entry.runtime_data`, koordynator i encje jako domyślny kształt integracji, konfiguracja w YAML. Szablony społeczności, które agent zna najlepiej, wnoszą koordynator, encje i stary pakiet testowy, a `tech-stack.md` każe ich unikać.

**Dokumentacja integracji HA: częściowo.** Dokumentacja jest oficjalna i aktualna (od 2026 pod `contributors.home-assistant.io`, stare adresy przekierowują), ale nie jest wersjonowana razem z wydaniami HA. Część zachowań, od których zależy ten stos, wynika tylko z kodu HA, a nie z dokumentacji:
- koordynator bez słuchacza nie planuje cyklu;
- executor HA ma 64 wątki i przy zatrzymaniu czeka na nie do 10 s, a potem przerywa;
- `Store` przepisuje cały plik przy każdym zapisie i domyślnie serializuje w pętli zdarzeń;
- hassfest dla integracji własnej odrzuca dokładny pin paczki, od której zależy HA, i każe podać minimalną wersję.

Przykład z dokumentacji panelu ładuje Lit z `unpkg.com` i rejestruje panel w YAML, a stos rejestruje panel z kodu integracji. Źródła: https://contributors.home-assistant.io/core/internals/blocking-operations/ ; https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/update_coordinator.py ; https://github.com/home-assistant/core/blob/dev/homeassistant/util/executor.py ; https://github.com/home-assistant/core/blob/dev/homeassistant/helpers/storage.py ; https://github.com/home-assistant/core/blob/dev/script/hassfest/requirements.py

**Konwencje Marketplace HA: spełnia.** Dokumentacja Marketplace i HACS precyzyjnie opisuje układ repo (jedna integracja w `custom_components/<domena>/`, `hacs.json` w korzeniu), klucze `hacs.json` (`name`, `homeassistant` jako minimalna wersja, `persistent_directory`), wymagane pola manifestu (`domain`, `documentation`, `issue_tracker`, `codeowners`, `name`, `version`), folder `brand/` z `icon.png` i listę kontroli akcji HACS. Źródła: https://contributors.home-assistant.io/marketplace/reference/hacs-json/ ; https://contributors.home-assistant.io/marketplace/reference/validation/ ; https://contributors.home-assistant.io/marketplace/guides/catalog/

**Dane treningowe Marketplace HA: nie spełnia.** Marketplace istnieje od HA 2026.11 (wydanie z 2026-11-04). Agent zna stary HACS jako osobną integrację instalowaną ręcznie, z innymi adresami dokumentacji i bez wbudowanego katalogu. Grozi to wskazówkami o instalacji HACS, starymi kluczami albo pominięciem `brand/` i `issue_tracker`. Źródło: https://www.home-assistant.io/blog/2026/11/04/release-202611/

**Dokumentacja Marketplace HA: spełnia.** Aktualna, w Context7 (`/websites/contributors_home-assistant_io`), z tabelami kluczy i kontroli. Zastrzeżenie: ścieżki Marketplace nikt w tym projekcie nie sprawdził w praktyce, bo obrazy testowe są na 2026.10.4.

**Konwencje `pytest-homeassistant`: spełnia.** Pakiet daje te same fikstury co testy core (`hass`, `hass_ws_client`, `MockConfigEntry`, migawki syrupy), a dokumentacja HA mówi, jak testować: przez publiczne interfejsy (`hass.config_entries`, `hass.services`, WebSocket), z mockiem biblioteki, a nie wnętrza HA, i z fiksturami w `conftest.py`. Fikstura `hass` włącza integracje własne domyślnie. Źródła: https://github.com/home-assistant/core/tree/dev/packages/pytest-homeassistant ; https://contributors.home-assistant.io/core/development/tests/

**Dane treningowe `pytest-homeassistant`: nie spełnia.** Pakiet jest nowy (od HA 2026.11). Agent zna `pytest-homeassistant-custom-component` z importami `pytest_homeassistant_custom_component.common` i fiksturą `enable_custom_integrations`. README starego pakietu mówi wprost, że jest zepsuty i że trzeba przejść na pakiet centralny. Dwa pakiety nie mogą być zainstalowane razem. Nazwa jest też łatwa do pomylenia ze starym, niezwiązanym pakietem `pytest-homeassistant` autorstwa boralyl. Źródła: https://github.com/MatthewFlamm/pytest-homeassistant-custom-component ; https://pypi.org/project/pytest-homeassistant/

**Dokumentacja `pytest-homeassistant`: częściowo.** Jest README w repozytorium core (konfiguracja pytest, instalacja przez uv, przykład z `MockConfigEntry`) i ogólna dokumentacja testów HA. Nie ma osobnej, wersjonowanej referencji fikstur dla integracji własnych. Wersja pakietu jest przypięta do wersji HA, więc dopasowanie dokumentacji do wersji zależy od luki o wersji HA w testach.

**Typowanie panelu: nieocenione.** `tech-stack.md` przesądza Lit, ale nie język panelu. W TypeScript typowanie spełnia kryterium. W czystym JavaScript nie spełnia. Typów obiektu `hass` przekazywanego do panelu HA nie publikuje jako paczki [H].

**Konwencje panelu w Lit: częściowo.** Lit to biblioteka komponentów, a nie framework aplikacji: nie narzuca układu katalogów, routingu ani sposobu pobierania danych. HA ustala tylko kontrakt panelu (element niestandardowy dostaje `hass`, `narrow`, `route`, `panel`). Dokumentacja HA odradza używanie wbudowanych komponentów frontendu HA w kodzie własnym, bo ich API może się zmienić, i zaleca dołączenie własnej kopii Lit do pakietu. Źródła: https://contributors.home-assistant.io/frontend/custom-ui/panel/ ; https://github.com/home-assistant/developers.home-assistant/blob/master/blog/2026-03-25-frontend-component-updates-2026.4.md

**Dane treningowe i dokumentacja Lit: spełnia.** Lit jest głównym wyborem dla komponentów webowych w ekosystemie JS, ma aktualną dokumentację z przewodnikiem budowania produkcyjnego (Rollup jako rekomendacja). Źródło: https://lit.dev/docs/tools/production/

**numpy: spełnia.** Podstawowa biblioteka ekosystemu Pythona, z wersjonowaną dokumentacją i typami w `numpy.typing` (`NDArray[np.float64]`). Zachowanie `numpy.interp` poza zakresem punktów jest udokumentowane (domyślnie wartość skrajnego punktu, opcjonalnie `left`/`right`), co ma znaczenie dla wymagania PRD o krzywych grzewczych poza zakresem punktów. Źródła: https://numpy.org/doc/stable/reference/generated/numpy.interp.html ; https://numpy.org/doc/stable/reference/typing.html

**`sqlite3`: spełnia.** Biblioteka standardowa Pythona, z dokumentacją i typami w typeshed. Brak wymagań w manifeście. Wzorca własnej bazy SQLite w integracji HA dokumentacja HA nie opisuje. Opisuje tylko hooki kopii zapasowej. Źródło: https://contributors.home-assistant.io/core/integrations/backup/

**ruff, mypy, uv: spełnia.** Wszystkie trzy są głównym wyborem w ekosystemie Pythona, używa ich też HA core, mają aktualną dokumentację w Context7. ruff obsługuje `target-version = "py314"`. uv trzyma narzędzia deweloperskie w `[dependency-groups]`, a grupę `dev` instaluje domyślnie. Źródła: https://github.com/astral-sh/ruff/blob/main/crates/ruff_workspace/src/options.rs ; https://github.com/astral-sh/uv/blob/main/docs/concepts/projects/dependencies.md ; https://mypy.readthedocs.io/en/stable/running_mypy.html

**prek: dane treningowe nie spełniają [H].** prek to nowy uruchamiacz hooków zgodny z formatem pre-commit (HA core używa go w swoich narzędziach). Context7 ma jego dokumentację. Hipoteza: model zna pre-commit dużo lepiej niż prek i może podawać polecenia `pre-commit`. Format pliku konfiguracji jest wspólny, więc skutek jest drobny.

## Braki i kompensacja

1. **Wiedza agenta sprzed Marketplace HA i sprzed `pytest-homeassistant`.** To dwa składniki z HA 2026.11, młodsze niż większość danych treningowych. Ryzyko: agent zaproponuje instalację HACS jako dodatku, import ze starego pakietu testowego albo oba pakiety testowe naraz. Kompensacja: jawne reguły w pliku instrukcji, lista zakazanych pakietów i importów, obowiązek sprawdzania w Context7.

2. **Przestarzałe wzorce HA w pamięci agenta i świadome odstępstwa stosu od wzorców dokumentacji.** Chodzi o `hass.data[DOMAIN]`, koordynator, encje i YAML. Stos celowo nie używa koordynatora ani encji, choć dokumentacja i szablony społeczności prowadzą w tę stronę. Kompensacja: lista wzorców preferowanych i zakazanych, z jednozdaniowym uzasadnieniem przy każdym odstępstwie, żeby agent nie „naprawiał” kodu do wzorca z dokumentacji.

3. **Zachowania znane tylko z kodu HA, nie z dokumentacji.** Limit 10 s przy zatrzymaniu executora, całoplikowy zapis `Store`, reguły hassfest dla wymagań. Kompensacja: zapisać te fakty w pliku instrukcji. Gdy dokumentacja różni się od działania obrazu HA w Dockerze, rozstrzyga obraz.

4. **Brak konwencji wnętrza regulatora.** Framework HA nie mówi, gdzie leży podstawa, blokada, warstwa wykonawcza, wejścia logiczne i zbieranie wektorów. `tech-stack.md` ustala tylko zasady przekrojowe: obliczenie modelu za wąskim interfejsem bez dostępu do `hass`, serializowalne wejście i wynik. To największa luka dla agenta: bez podziału modułów każdy agent ułoży kod inaczej. Kompensacja dopiero po decyzji o podziale. Do tego czasu w pliku instrukcji można zapisać tylko zasady, które `tech-stack.md` już przesądza.

5. **Panel: język, narzędzie budowania i menedżer paczek Node są nieustalone.** Wpływ na ocenę: typowania panelu nie da się ocenić, a bez narzędzia budowania nie ma konwencji układu plików panelu ani kroku w CI. Kompensacja dopiero po decyzji. Teraz można tylko zapisać, że Lit jest dołączany do pakietu, a komponenty frontendu HA nie są używane.

6. **Luki z `tech-stack.md` i ich wpływ na pracę agenta** (bez rozstrzygania):
   - *Wersja HA w testach i na produkcji.* `pytest-homeassistant` istnieje od HA 2026.11, a obrazy w `docker-compose.yaml` i produkcja są na 2026.10.4. Dopóki to trwa, agent nie ma wersji pakietu testowego zgodnej z obrazem, więc testy integracji nie ruszą, a ścieżki Marketplace nie da się sprawdzić. To blokuje pierwszą pętlę „kod – test” dla agenta. *Dopisek 2026-12-14: blokada zdjęta. Usługa testowa działa na obrazie 2026.12.2 z `pytest-homeassistant==2026.12.2`, a minimum integracji to 2026.12.0.*
   - *Repozytorium na GitHubie i CI.* Bez CI hassfest, akcja HACS i budowanie panelu działają najwyżej lokalnie w kontenerze. Agent nie dostaje automatycznej informacji zwrotnej po zmianie.
   - *Rodzaj modelu predykcji i jego biblioteki.* Nie dotyczy pierwszej wersji (bez AI). Wpływ na ocenę: biblioteki modelu nie są ocenione.
   - *Kontrakt zewnętrznego serwisu obliczeń* i *próg spowolnienia HA.* Nie wpływają na ocenę narzędzi pierwszej wersji.

7. **Reguły ruff i hooki prek nie są wybrane.** `tech-stack.md` przesądza narzędzia, ale nie zestaw reguł lint ani listę hooków. Wpływ: bez zestawu reguł ruff działa na ustawieniach domyślnych. Kompensacja dopiero po decyzji. Nie proponuję zestawu.

### Wpisy do pliku instrukcji, gotowe do wklejenia

Do `CLAUDE.md` (albo `AGENTS.md`). Wpisy z punktów 4, 5 i 7 dopisuje się po decyzjach właściciela.

```markdown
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
- Lint i format: ruff z `target-version = "py314"`. Hooki uruchamia prek (`prek run`), nie `pre-commit`; plik konfiguracji ma format pre-commit.

## Panel
- Panel to element niestandardowy w Lit, z własną kopią Lit dołączoną do pakietu JS. Nie ładuj Lit z CDN i nie pobieraj go z frontendu HA. Nie używaj wbudowanych komponentów frontendu HA (`ha-*`): HA nie wspiera ich użycia w kodzie własnym i zmienia ich API.
- Panel rejestruje integracja (`panel_custom`), pliki serwuje `hass.http.async_register_static_paths`, a `manifest.json` zależy od `http`, `frontend` i `panel_custom`.
```

## Podsumowanie

**Gotowość dla agenta: gotowy po kompensacji.** Spełnione 16 kryteriów, 3 niespełnione, 4 częściowo, 1 nieoceniony z powodu luki.

- **Mocne strony:** Python z mypy strict, silne konwencje integracji HA i Marketplace, dokumentacja wszystkich składników dostępna w Context7, główne narzędzia ekosystemu (numpy, `sqlite3`, ruff, mypy, uv), biblioteki zamiast obliczeń pisanych od zera.
- **Główne braki:** dwa składniki z HA 2026.11 (Marketplace i `pytest-homeassistant`), których agent nie zna z danych treningowych; przestarzałe wzorce HA w pamięci agenta i świadome odstępstwa od wzorca z dokumentacji (timer zamiast koordynatora, brak encji); brak konwencji wnętrza regulatora; nieustalony język i budowanie panelu.
- **Blokada praktyczna:** dopóki obrazy testowe są na HA 2026.10.4, nie ma wersji `pytest-homeassistant` zgodnej z obrazem, więc pętla „kod – test” agenta nie ruszy. Rozstrzygnięcie należy do właściciela (luka o wersji HA w `tech-stack.md`). *Dopisek 2026-12-14: blokada zdjęta. Usługa testowa działa na obrazie 2026.12.2 z `pytest-homeassistant==2026.12.2`.*
- **Następny krok:** `/10x-health-check` ma sens dopiero po pierwszym kodzie. Ta ocena powinna zostać powtórzona, gdy powstaną `pyproject.toml`, `manifest.json` i `hacs.json`, żeby zamienić deklaracje na dowody z plików.
