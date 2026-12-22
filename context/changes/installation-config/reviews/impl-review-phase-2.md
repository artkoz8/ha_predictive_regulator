<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Konfiguracja instalacji — faza 2 (ustawienia regulatora, model i przeładowanie)

- **Plan**: context/changes/installation-config/plan.md
- **Scope**: Phase 2 of 6
- **Range**: 923d0d4a7b28bd188ba406d2b3fd3f9cf7657e24..b928fdcb7b40da90794862277588dea0d9bd338c
- **Date**: 2026-12-15
- **Verdict**: APPROVED
- **Findings**: 0 critical, 1 warning, 4 observations
- **Przebiegi**: A: poprawnosc, testy, reguly · B: bledy, bezpieczenstwo · niezmienniki: N7, N8
- **Przeniesione do przeglądu całości**: —
- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

Gałąź docelowa: lokalna `main` (repo nie ma zdalnego). Kod w drzewie roboczym jest taki sam jak w b928fdc; różni się tylko `plan.md` (dopisane SHA w Progress, niezacommitowane).

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

## Kontrole automatyczne (uruchomione w tym przeglądzie, kontener `ha-test` 2026.12.2)

| Kontrola | Wynik |
|---|---|
| `ruff check` i `ruff format --check` | przechodzi („All checks passed!”, „13 files already formatted”) |
| `mypy custom_components tests` | przechodzi („no issues found in 13 source files”) |
| `pytest` | przechodzi (113 passed) |
| `hassfest` | „Invalid integrations: 0” |
| Brak nowego `# type: ignore`, `cast(` tylko w `schema.py` | potwierdzone grepem i testem `test_cast_is_used_only_in_boundary_module` |

Kroki ręczne 2.7–2.9 mają dowód w `evidence/manual-panel-test-phase2-2026-12-15.md` (zrzuty p2-00…p2-13); uwaga F5 dotyczy sposobu potwierdzenia 2.9.

## Findings

### F1 — Brak testu formularza dla przypadku `True` z mapy reguły N7, a sam przypadek jest źle zapisany

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_options_flow.py:149-228; plan.md:84 (mapa, N7)
- **Detail**: Mapa reguły N7 wymienia klasę danych „`True` przyjęte jako liczba”. Żaden test formularza jej nie używa (grep `True` w `tests/test_options_flow.py`: brak trafień), a punkt 2.6 („N7, N8 przypięte testami z klasami danych z mapy”) jest odhaczony. Model odrzuca zapisane `True` i to jest przetestowane (`tests/test_installation_model.py:111`). Przypadek w obecnym brzmieniu nie może być spełniony dla nastawy: selektor HA zamienia `True` na 1.0 i odrzuca je jako „too small”. Przyjęty byłby tylko dla górnej granicy offsetu (zapis 1.0). Skutek dziś: brak zmiany zachowania; zmiana kolejności walidacji albo selektora nie zostanie wychwycona.
- **Fix**: Dodać do testów formularza dwa wiersze: nastawa `True` → `InvalidData` z nazwą pola; górna granica `True` → zapis 1.0. W mapie planu doprecyzować brzmienie przypadku (pole, którego dotyczy).
- **Decision**: FIXED (auto: kod)

### F2 — Komentarz w kroku opcji jest nieprawdziwy dla NaN, a NaN dostaje komunikat o kroku

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:58-60
- **Detail**: Komentarz: „The selectors refuse a wrong type or range before this step runs, so a value can only be refused here for being off the step”. Sprawdzone w obrazie: `NumberSelector` robi `Coerce(float)` i porównuje z min/max (`helpers/selector.py:1540-1548`), więc tekst `"nan"` przechodzi jako NaN (`sel('nan') -> nan`). Potem `read_settings` go odrzuca (nic się nie zapisuje), ale formularz pokazuje „Enter a value in steps of 0.1.”. Dotyczy tylko wywołań API formularza przez administratora; pole w interfejsie NaN nie wyśle.
- **Fix**: Poprawić komentarz; opcjonalnie osobny klucz błędu dla wartości nieskończonej lub NaN i test z `"nan"`.
- **Decision**: FIXED (auto: kod)

### F3 — `is_on_step` rzuca wyjątek dla NaN i nieskończoności, wbrew opisowi modułu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/installation.py:4, :72-79
- **Detail**: Opis modułu: „No input makes these functions raise”. Publiczna `is_on_step(float("nan"))` rzuca `ValueError` (sprawdzone w kontenerze), dla `inf` `OverflowError`. Dziś jedyny wywołujący (`_setting_value`, :95) sprawdza zakres wcześniej, więc nic się nie psuje. Faza 3 każe akcji `set_setpoint` użyć tej samej tolerancji kroku; wywołanie `is_on_step` przed sprawdzeniem zakresu dałoby nieobsłużony wyjątek zamiast `ServiceValidationError`.
- **Fix**: W `is_on_step` zwracać `False` dla wartości nieskończonej (`math.isfinite`), albo zawęzić opis modułu i zostawić kolejność sprawdzeń wywołującym.
- **Decision**: FIXED (auto: kod)

### F4 — W `schema.py` nie ma funkcji zapisu i zmiany podwpisu, które plan przypisał fazie 2

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: custom_components/predictive_regulator/schema.py:88-104
- **Detail**: Kontrakt fazy 2 (plan, punkt 1) wymienia funkcje „pokazania formularza, zapisu podwpisu, zmiany podwpisu i zapisu opcji”. Są tylko `show_options_form` i `create_options`. Faza 2 nie ma formularzy podwpisów, więc funkcje nie miałyby wywołującego; przesunięcie do fazy 4 nie jest jednak nigdzie zapisane.
- **Fix**: Dopisać w planie (faza 4, punkt 1), że funkcje zapisu i zmiany podwpisu w `schema.py` powstają w fazie 4.
- **Decision**: FIXED (auto: kod)

### F5 — Krok ręczny 2.9 potwierdzono subskrypcją stanu wpisu, nie dziennikiem

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: plan.md:709 (Progress 2.9); evidence/manual-panel-test-phase2-2026-12-15.md:53-54, :85
- **Detail**: Kryterium: „Po zapisie dziennik pokazuje przeładowanie wpisu”. Przy domyślnym poziomie logowania przeładowanie się nie loguje. Tester potwierdził je subskrypcją stanu wpisu (`unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded`) dla dwóch zapisów, a zapis z 2.7 tylko pośrednio. Cel kryterium jest spełniony, brzmienie nie; metoda jest opisana tylko w pliku dowodu.
- **Fix**: Dopisać przy 2.9 metodę weryfikacji (subskrypcja stanu wpisu, dziennik bez błędów) albo zmienić brzmienie kryterium dla kolejnych faz.
- **Decision**: FIXED (decyzja właściciela 2026-12-22: zmiana brzmienia kryterium w `plan.md`, linie 349, 652 i 710)

## Zastosowane automatycznie

Klasę każdej uwagi potwierdził świeży agent, a poprawki przeszły przegląd delty bez nowych uwag (baza: drzewo 2c6cf838205b16857afd062ec76c61060e6fc582, po poprawkach: cbdd71711787b44a72b98fe0e0182012f0015faf). Zmiany są niezacommitowane.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F1 — Brak testu formularza dla przypadku `True` | kod | `custom_components/predictive_regulator/const.py:38` i `:42` (zakresy); selektor HA zamienia `True` na 1.0 | `tests/test_options_flow.py`: wiersz z nastawą `True` i test zapisu górnej granicy `True` jako liczby 1.0; `plan.md`, mapa: N7 mówi, że nastawa `True` jest odrzucona, N8, że górna granica `True` jest przyjęta jako 1.0 | `test_out_of_range_value_is_refused_before_the_step`, `test_true_in_a_bound_is_stored_as_the_number_one`: zielone na obecnym kodzie, czerwone na kopii z zepsutym selektorem | usuń wiersz i test z `tests/test_options_flow.py`, przywróć oba fragmenty wierszy N7 i N8 w `plan.md` |
| F2 — Komentarz nieprawdziwy dla NaN | kod | `custom_components/predictive_regulator/config_flow.py:58-60` | komentarz nazywa NaN jedynym wyjątkiem; bez osobnego klucza błędu; dodany test istniejącego zachowania | `test_nan_is_refused_with_field_error` zielony; komentarza nie da się przypiąć testem | przywróć komentarz w `config_flow.py`, usuń test z `tests/test_options_flow.py` |
| F3 — `is_on_step` rzuca wyjątek | kod | `custom_components/predictive_regulator/installation.py:4` (obietnica „No input makes these functions raise”) | `installation.py`: `is_on_step` zwraca `False` dla NaN, nieskończoności i liczb zbyt dużych. Samo `math.isfinite(value)` nie wystarczało: `10**400` nadal rzuca, a `1e308` daje nieskończoną liczbę kroków. Dopasowany komentarz przy sprawdzeniu zakresu i komentarz w `tests/test_installation_model.py` | `test_value_without_a_number_of_steps_is_off_the_step`: 5 przypadków czerwonych przed, zielonych po | odwróć zmiany w `installation.py` i `tests/test_installation_model.py` |
| F4 — Brak funkcji podwpisów w `schema.py` | kod | `custom_components/predictive_regulator/schema.py:88-104`; brak `ConfigSubentryFlow` w kodzie | `plan.md`, faza 4, pkt 1, Contract: funkcje pokazania formularza, zapisu i zmiany podwpisu powstają w fazie 4 | bez testu (sam plan); testy obszaru zielone | usuń pierwszy punkt kontraktu fazy 4 w `plan.md` |

## Sprawdzone bez uwag

- Słuchacz zmian: rejestrowany przez `entry.async_on_unload(entry.add_update_listener(...))` (`__init__.py:101`), woła `async_schedule_reload`; po przeładowaniu jest jeden słuchacz, po wyładowaniu żaden (`tests/test_init.py:150`, `:183`). Pętli przeładowań nie ma, bo konfiguracja wpisu nie zapisuje opcji.
- `build_model` nie rzuca dla żadnego typu z zapisanych opcji (bool, tekst, `None`, lista, słownik, NaN, ±inf, `10**400`): `tests/test_installation_model.py:110-122`; uszkodzone opcje zostawiają wpis załadowany (`tests/test_init.py:101`).
- Formularz opcji jest tylko dla administratora (trasy `/options/flow` z `require_admin` w HA).
- Każdy nowy warunek odrzucający w `installation.py` i `config_flow.py` ma test, który padnie po jego usunięciu.
- Kroki wdrożeniowe: brak sygnałów w diffie, zgodnie z „Brak.” w planie.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N7 | faza 2 | b928fdcb7b40da90794862277588dea0d9bd338c | brak dowodu: uwaga F1 |
| N8 | faza 2 | b928fdcb7b40da90794862277588dea0d9bd338c | `custom_components/predictive_regulator/const.py:41` (egzekucja); `custom_components/predictive_regulator/const.py:42` (egzekucja); `custom_components/predictive_regulator/installation.py:86` (egzekucja); `tests/test_installation_model.py:87` test_valid_settings_are_read (klasa: 0/0, górna 0.1+0.2, asymetria −0,5/+1,5, ±1,5); `tests/test_installation_model.py:125` test_invalid_stored_value_gives_defaults_and_exclusion (klasa: dolna +0,1, górna −0,1, ±1,6); `tests/test_installation_model.py:58` test_missing_key_takes_its_own_default (klasa: brak kluczy daje −1,0/+1,0); `tests/test_options_flow.py:177` test_out_of_range_value_is_refused_before_the_step (klasa: ±1,6 i dolna +0,2 odrzucone w formularzu) |
