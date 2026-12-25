---
starter_id: none  # poza rejestrem starterów: rejestr nie ma szablonu integracji Home Assistant
package_manager: uv  # narzędzia deweloperskie i testowe; wymagania runtime instaluje HA z manifestu
project_name: predykcyjny-regulator-temperatury
hints:
  language_family: python
  team_size: solo
  deployment_target: hacs-marketplace  # instalacja przez Marketplace HA (wbudowany HACS od HA 2026.11)
  ci_provider: null  # luka: repozytorium nie ma jeszcze zdalnego (GitHub wymagany dla CI i katalogu HACS)
  ci_default_flow: null
  bootstrapper_confidence: null  # /10x-bootstrapper nie ma tu zastosowania
  path_taken: custom
  quality_override: false
  self_check_answers: null
  has_auth: false
  has_payments: false
  has_realtime: true  # panel regulatora: własne komendy WebSocket z subskrypcjami
  has_ai: false  # pierwsza wersja bez AI; model w kolejnych wersjach
  has_background_jobs: true  # cykl sterowania, zbieranie wektorów, później uczenie
---

# Stos techniczny

> Plik powstał poza kontraktem `/10x-tech-stack-selector`. Rejestr starterów nie ma szablonu integracji Home Assistant, a dla typu produktu „other” nie ma rekomendacji. `/10x-bootstrapper` nie ma tu zastosowania, bo szkielet integracji powstaje od zera. Ten plik zastępuje sekcję o stosie w `shape-notes.md`, która opisuje pierwsze podejście („stos przesądzony”).

## Why this stack

Jedynym twardym wymaganiem właściciela jest dystrybucja przez HACS. Od HA 2026.11 HACS działa jako Marketplace HA i instaluje tylko integracje, karty dashboardu, motywy i szablony. Nie instaluje AppDaemon, skryptów Pythona ani dodatków. Rdzeń regulatora jest więc integracją HA w Pythonie, działającą w procesie HA. Reszta stosu wynika z wymagań PRD:
- praca bez internetu,
- brak wystawiania wartości wewnętrznych jako encji,
- instalacja bez dodatków i kompilacji,
- regulator nie blokuje HA,
- termin 2026-12-05 przy pracy po godzinach.

Stąd wynikają cztery wybory:
- Biblioteki: tylko te, które HA ma już w obrazie (numpy jako minimalna wersja) albo w samym sobie (pomocniki słońca, encje pogody).
- Magazyn wektorów: SQLite z biblioteki standardowej.
- Cykl: własny timer niezależny od encji.
- Testy: oficjalny pakiet testowy HA w obrazie HA.

## Decyzje

### Dystrybucja i zgodność
- Marketplace HA (katalog HACS): `hacs.json` w korzeniu (`name`, `homeassistant` jako minimalna wersja HA), cały kod w `custom_components/<domena>/`, `manifest.json` z `version` i `issue_tracker`, `brand/icon.png`, `translations/en.json`. Walidacja hassfest i akcją HACS z kategorią `integration`.
- Cel wsparcia: HAOS i Container, 64-bit. Core i Supervised są bez wsparcia projektu HA od wydania 2025.12 i mogą działać, ale bez testów.
- Python ≥ 3.14.2, czyli wymóg HA core.
- Integracja sama sprawdza wersję HA przy starcie, bo instalacja ręczna omija próg z `hacs.json`.

### Rdzeń w procesie HA
- **Cykl sterowania:** własny timer `async_track_time_interval`, rejestrowany przez `entry.async_on_unload(...)`. Nie zależy od encji ani od opcji „wyłącz odpytywanie” wpisu. Bez `DataUpdateCoordinator`: bez słuchacza koordynator nie planuje kolejnych odświeżeń, a jego cykl wyłącza też opcja wpisu.
- **Obliczenia:** praca poza pętlą zdarzeń idzie wyłącznie w executorze HA (`hass.async_add_executor_job`), w porcjach o zmierzonym czasie. Porcja kończy się wyraźnie poniżej 10 s, bo tyle executor czeka przy zatrzymaniu HA, zanim przerwie wątki, albo daje się przerwać bez uszkodzenia stanu. Pętla zdarzeń tylko planuje pracę i odbiera wynik.
- **Bez obliczeń pisanych od zera, z bibliotek:**
  - numpy: interpolacja krzywych (`numpy.interp`), pochodne (`numpy.gradient`), całki (`numpy.trapezoid`);
  - położenie słońca: pomocniki HA (`homeassistant.helpers.sun`, astral);
  - temperatura zewnętrzna i prognoza: encje pogody HA.
- **Wymagania w manifeście:** numpy jako minimalna wersja zgodna z pinem HA (`numpy>=2.3.2`), nie dokładny pin. Hassfest odrzuca w integracji własnej dokładny pin paczki, od której zależy HA. Minimalna wersja nadąża za aktualizacjami HA, a HA nie pobiera paczki, gdy zainstalowana wersja spełnia wymaganie. Nie deklarować paczek będących zależnościami samego HA ani wymagań sprzecznych z pinami HA (np. `river[pandas]` wymaga pandas ≥ 3.1 przy pinie HA 2.3.3).
- **Akcje dla automatyzacji:** rejestrowane w `async_setup` z `CONFIG_SCHEMA`. Akcje zmieniające konfigurację są administracyjne. Błędy zgłasza się przez `ServiceValidationError` i `HomeAssistantError`.
- **Konfiguracja instalacji:** config flow, opcje i podwpisy konfiguracji (obiegi, strefy, pomieszczenia, urządzenia regulatora, sprzężenia).

### Model i głos AI (kolejne wersje)
- Liczony w procesie HA, w executorze.
- Kształt zaprojektowany tak, żeby liczenie i głos AI dało się później wyjąć do osobnego procesu:
  - czyste obliczenie za wąskim interfejsem, bez dostępu do `hass`;
  - wejście i wynik dające się serializować;
  - wynik z limitem czasu, a po jego przekroczeniu decyduje podstawa.
- Osobny proces w kontenerze HA nie ma wzorca w dokumentacji HA, więc dziś jest odłożony. Wraca, gdy metryki czasu działania pokażą, że regulator spowalnia HA.
- Zewnętrzny serwis obliczeń zostaje późniejszą opcją ze ścieżką awaryjną, zgodnie z wymaganiem PRD o zdalnych obliczeniach.

### Dane
- **SQLite** (`sqlite3` z biblioteki standardowej) na wektory, archiwum odstępstw i metryki czasu działania. Zapis w executorze, plik w `/config/<domena>/`. Spójność kopii zapasowej zapewniają hooki przed i po kopii (`backup.py`).
- **Konfiguracja instalacji** w podwpisach wpisu (obiegi, strefy, pomieszczenia, urządzenia regulatora, sprzężenia), a nastawa główna i listy źródeł domu w opcjach wpisu. Zapisuje je HA w pliku wpisów konfiguracji, razem z kopią zapasową (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`).
- **`Store`** na rejestr parametrów, razem z offsetem (`docs/adr/0003-rejestr-parametrow-pracy.md`), i w osobnym pliku na małą historię zmian źródła wejść, czyli ostatnie 1000 zmian (`docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md`). Nie nadaje się na wektory: każdy zapis przepisuje cały plik, serializacja domyślnie idzie w pętli zdarzeń, brak `fsync`.
- Danych nie trzymać w `custom_components/<domena>/`, bo aktualizacja nadpisuje ten katalog.

### Panel i API
- Panel w integracji przez `panel_custom`, napisany w Lit i spakowany we własny pakiet JS, który buduje się w CI. Pliki serwuje `hass.http.async_register_static_paths`. Manifest zależy od `http`, `frontend` i `panel_custom`.
- Dane panelu przez własne komendy WebSocket (`websocket_api.async_register_command`, subskrypcje), bez wystawiania wartości w maszynie stanów.

### Metryki czasu działania
- Od pierwszej wersji integracja mierzy czasy cyklu, porcji uczenia i innych działań regulatora oraz opóźnienie pętli zdarzeń HA podczas cyklu i uczenia. Zapis idzie do SQLite, a podgląd do lokalnego raportu i panelu. To wymaganie PRD (FR-036) i podstawa decyzji o osobnym procesie.

### Narzędzia
- **Testy:** `pytest-homeassistant` w wersji równej wersji HA w obrazie testowym, aktualizowany razem z obrazem. Konfiguracja według README: `asyncio_mode = "auto"`, `-p no:respx`. Nie instalować razem z `pytest-homeassistant-custom-component`, który jest zepsuty. Testy działają w kontenerze z obrazem HA, nie na komputerze dewelopera.
- **Lint i format:** ruff. Kontrola przed commitem to zwykły hook gita `.githooks/pre-commit` (ruff i mypy w kontenerze), włączany przez `git config core.hooksPath .githooks`. Decyzja właściciela 2026-12-14: bez dodatkowych narzędzi na komputerze dewelopera, więc bez prek.
- **Typowanie:** mypy strict od pierwszego kodu, z typowanym `ConfigEntry` (`type ...ConfigEntry = ConfigEntry[...]`) przy `runtime_data`.
- **Pakiety deweloperskie:** uv.
- **Szkielet:** od zera, bez szablonów społeczności, które wnoszą koordynator, encje i stary pakiet testowy.

## Luki (decyzje właściciela)

- **CI na GitHubie.** Repozytorium `github.com/artkoz8/ha_predictive_regulator` jest założone. Dostawca CI (hassfest, akcja HACS, budowanie panelu), wpis do katalogu HACS i przepływ wydania są nadal nieustalone.
- **Rodzaj modelu predykcji i jego biblioteki** w granicach bibliotek instalowalnych w HA (pytanie otwarte w PRD). Dla river obowiązuje tylko interfejs `learn_one`/`predict_one` bez dodatku `pandas`, a jego twarde zależności (scipy, narwhals) mogą nie być w obrazie HA.
- **Kontrakt zewnętrznego serwisu obliczeń:** dane wychodzące z domu, poświadczenia, ścieżka awaryjna (pytanie otwarte w PRD).
- **Próg spowolnienia HA**, od którego model przechodzi do osobnego procesu (pytanie otwarte w PRD o liczbowy próg czasu odpowiedzi HA).

## Decyzje dotyczące wersji HA

- **Wersja HA w testach i na produkcji (rozstrzygnięta 2026-12-14).** Testy działają na obrazie Pi `raspberrypi4-64-homeassistant:2026.12.2` z `pytest-homeassistant==2026.12.2`. Testowe HA (`ha-dev`) też jest na 2026.12.2. Integracja deklaruje minimum HA 2026.12.0 w kodzie i w `hacs.json`. Produkcja (2026.10.4) jest poniżej minimum, więc przed instalacją integracji trzeba ją zaktualizować. To operacja właściciela za osobną zgodą. Usługi pomiarowe (`ha-env`, `ha-a72`) zostają na 2026.10.4 jako lustro produkcji.
