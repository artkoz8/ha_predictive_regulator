<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Konfiguracja instalacji — faza 4 (obiegi, strefy i urządzenia)

- **Plan**: context/changes/installation-config/plan.md
- **Scope**: Phase 4 of 6
- **Range**: ab394f981aef634b8bee75b9718a1bd0076002f4..ab394f981aef634b8bee75b9718a1bd0076002f4 plus zmiany niezacommitowane (drzewo fd021b08de8f29b9c7161413ed3610dfabb5f913)
- **Date**: 2026-12-22
- **Verdict**: APPROVED
- **Findings**: 0 critical, 2 warnings, 4 observations; po triage: wszystkie naprawione, bez PENDING
- **Przebiegi**: A: poprawnosc, testy, reguly · B: cykl-zycia, bledy, bezpieczenstwo · niezmienniki: N5, N1, N4
- **Przeniesione do przeglądu całości**: —
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), docs/adr/0001-podmienialne-zrodla-wejsc.md (repo, śledzona), docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), HA/CLAUDE.md (nadrzędny, poza repo), ~/.claude/CLAUDE.md i ~/.claude/rules/testy.md (osobiste, poza repo)
- **Zasady fazy niesprawdzone**: — (plan nie ma linii `Zasady fazy:`)
- słabe testy: niesprawdzone (brak wzorców w konfiguracji projektu)

Gałąź docelowa: lokalna `main` (repo nie ma zdalnego). Przegląd objął drzewo robocze, bo faza nie jest zacommitowana.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

## Kontrole automatyczne

Wyniki przejęte z `evidence/wyniki-weryfikacji.jsonl` dla tego samego drzewa (implement p4, 2026-12-22 18:30): ruff, mypy, pytest (229 testów) i hassfest zielone. Kroki ręczne 4.7–4.10 czekają na osobnego testera.

## Findings

### F1 — Zmiana istniejącego czujnika i odmowy encji przy zmianie urządzenia nie mają testu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_subentry_flows.py:829-873; pilnowany kod: custom_components/predictive_regulator/config_flow.py:278-287, :305-313
- **Detail**: Formularz zmiany urządzenia jest testowany tylko na przełączniku zaworu, z encją poprawną albo zajętą. Odmowy encji wyłączonej, spoza rejestru i o złej klasie są sprawdzone wyłącznie przy dodawaniu. Dwie błędne implementacje przechodzą komplet 229 testów. Pierwsza traktuje w formularzu zmiany każde urządzenie jak przełącznik zaworu, więc czujnika nie da się zmienić. Druga zapisuje encję mimo odmowy, więc czujnik wilgotności staje się czujnikiem temperatury i po cichu wypada z modelu. Obecny kod działa poprawnie. Kryterium 4.6 (test pada na najprostszej błędnej implementacji, `plan.md:475`) nie jest spełnione dla ścieżki zmiany.
- **Fix**: Test zmiany czujnika dla obu rodzajów: podpowiedziane wartości, cztery odmowy bez zmiany zapisu, potem poprawna encja i niezmieniony rodzaj w modelu.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F2 — Testy nie sprawdzają, co formularze pokazują na listach wyboru

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/schema.py:113, :131, :145-149, :160 (brak testu w tests/test_subentry_flows.py)
- **Detail**: Plan wymaga wyboru obiegu „z `subentry_id` i tytułami” oraz `EntitySelector` „filtrowany domeną i klasą” (`plan.md:437-438`). Serwer HA nie sprawdza `filter`, więc błąd widać tylko w interfejsie. Komplet 229 testów zostaje zielony po każdej z pięciu zmian: etykietą obiegu staje się identyfikator, filtr ma złą domenę, filtr nie ma klasy, rodzaj urządzenia albo stan „otwarty” traci klucz tłumaczenia i administrator widzi surową wartość. Obecny kod działa poprawnie.
- **Fix**: Testy konfiguracji selektorów: pary identyfikator i tytuł obiegu, filtr domeny i klasy dla każdego rodzaju, klucze tłumaczeń obu list.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F3 — Powód „encji nie ma w rejestrze” ma inną nazwę niż w planie, a powodu „encja zajęta” plan nie wymienia

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: custom_components/predictive_regulator/models.py:90, :96; plan.md:575, :598
- **Detail**: Kontrakt fazy 6 wylicza powody wykluczeń i nazywa brak encji `missing_entity` (`plan.md:575`). Kod ma `ENTITY_NOT_FOUND = "entity_not_found"`. Powodu `duplicate_entity` lista nie zawiera, choć wynika on z reguły „jedna encja HA to najwyżej jedno urządzenie” (`plan.md:82`). Powody staną się w fazie 6 kluczami tłumaczeń zgłoszeń (`plan.md:586`). Lista wzięta dosłownie da zgłoszenie o zajętej encji bez tekstu. Powody nie są zapisywane w podwpisach, więc zmiana nazwy nie wymaga migracji. Plan odsyła też do listy powodów w `const.py` (`plan.md:598`), a jest ona w `models.py`.
- **Fix**: Nazwać powód w kodzie `missing_entity` (`models.py`, `installation.py`, `translations/en.json`, trzy pliki testów), a w `plan.md:575` dopisać `duplicate_entity` i w `plan.md:598` poprawić plik na `models.py`.
- **Klasa**: regula (nazwę wyznacza plan; klasa jeszcze niewłączona do samodzielnego stosowania)
- **Propozycja automatu**: poprawka
- **Decision**: FIXED (rozstrzygnięte 2026-12-22 przez sesję zlecającą na podstawie planu, nie słowami właściciela: `plan.md:575`, `:82`)

### F4 — Własne teksty po zmianie pozycji nigdy się nie wyświetlą

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: custom_components/predictive_regulator/schema.py:294-299; custom_components/predictive_regulator/translations/en.json:39, :71, :115
- **Detail**: Plan każe mieć tekst `reconfigure_successful` dla każdego typu podwpisu (`plan.md:458`, `:461`). `async_update_and_abort` wołane bez powodu ustawia w HA 2026.12.2 domenę tłumaczenia `homeassistant` (`config_entries.py`, `ConfigSubentryFlow.async_update_and_abort`), a frontend z obrazu bierze wtedy tekst z tej domeny. Administrator po zmianie strefy widzi ogólne „Reconfiguration was successful”, nie „The zone was changed.”. Test pakietu pilnuje tekstów, których nikt nie zobaczy. Faza 5 powieli ten wzorzec.
- **Fix**: Podać w `update_subentry` jawnie `reason="reconfigure_successful"`: HA nie ustawia wtedy domeny, a frontend bierze tekst integracji. Do tego asercja w teście zmiany, że wynik nie ma obcej domeny tłumaczenia.
- **Klasa**: regula (teksty nakazuje plan; klasa jeszcze niewłączona do samodzielnego stosowania)
- **Propozycja automatu**: poprawka
- **Decision**: FIXED (rozstrzygnięte 2026-12-22 przez sesję zlecającą na podstawie planu, nie słowami właściciela: `plan.md:458`, `:461`)

### F5 — Trzy drobne zachowania formularzy nie mają testu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/config_flow.py:160, :192; custom_components/predictive_regulator/schema.py:218
- **Detail**: Komplet testów zostaje zielony po trzech zmianach. Bez przycięcia nazwy przy zmianie tytuł zapisuje się ze spacjami na brzegach. Bez podpowiedzi formularz zmiany obiegu otwiera się z pustą nazwą. Gdy za wyłączoną uznaje się tylko encję wyłączoną przez użytkownika, formularz przyjmuje encję wyłączoną przez integrację, która nigdy nie ma stanu. Obecny kod działa poprawnie.
- **Fix**: Dodać test zmiany obiegu z podpowiedzią i nazwą ze spacjami, a test encji wyłączonej rozszerzyć o wyłączenie przez integrację.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F6 — Opis funkcji odczytującej encję z selektora obiecuje sprawdzenie, którego nie ma

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/schema.py:199-201
- **Detail**: Opis `registry_entity_id` mówi „None if unknown”. `er.async_resolve_entity_id` zwraca każdy poprawnie zbudowany `entity_id` bez zaglądania do rejestru (`helpers/entity_registry.py:3168-3169`), a `None` daje tylko dla nieznanego UUID albo złego kształtu. Dziś bez skutku, bo formularz sprawdza encję potem przez `registry_view`. Kto użyje funkcji jako sprawdzenia istnienia, przepuści encję spoza rejestru.
- **Fix**: Napisać w opisie, że `entity_id` wraca bez sprawdzenia w rejestrze, a `None` oznacza nieznany UUID.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

## Poprawki po decyzjach

Poprawki F3 i F4 (baza: drzewo c6031bfa5d0e056d6311367892f44e75802c2fa3, po poprawkach: 4444a04461426f276fc411d77f6bc2112b7f9d88):
- `models.py`, `installation.py`, `translations/en.json` i trzy pliki testów: powód `missing_entity` zamiast `entity_not_found`. Treść komunikatu bez zmian.
- `plan.md`, faza 6: `duplicate_entity` na liście powodów, zdanie o urządzeniu z zajętą encją, `models.py` jako miejsce listy powodów.
- `schema.py`: `update_subentry` podaje jawnie `reason="reconfigure_successful"`.
- `tests/test_subentry_flows.py`: każde przerwanie formularza jest sprawdzane pod kątem obcej domeny tłumaczenia. Bez jawnego powodu pada 7 testów, dla wszystkich trzech typów podwpisów.

Po poprawkach zielone: ruff, mypy, pytest (238 testów), hassfest. Przegląd delty przez świeżego agenta: bez uwag. Odpowiedź HTTP po zmianie obiegu nie ma już domeny `homeassistant`, a frontend z obrazu bierze wtedy tekst integracji (odczyt kodu, bez klikania).

## Zastosowane automatycznie

Przegląd delty przez świeżego agenta: bez uwag (baza: drzewo fd021b08de8f29b9c7161413ed3610dfabb5f913, po poprawkach: c6031bfa5d0e056d6311367892f44e75802c2fa3). Po poprawkach zielone: ruff, mypy, pytest (238 testów), hassfest. Zmiany są niezacommitowane. „Czerwony” znaczy: test pada na celowo zepsutym kodzie, na którym stare 229 testów było zielone.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F1 — Zmiana istniejącego czujnika bez testu | kod | `custom_components/predictive_regulator/config_flow.py:283-287`, `:310-311` | `tests/test_subentry_flows.py`: nowy test; pomocnik `_register` przyjmuje `disabled_by` zamiast `disabled` | `test_change_of_a_sensor_checks_the_entity`: czerwony na 2 zepsutych wersjach, zielony na obecnym kodzie | usuń ten test |
| F2 — Listy wyboru bez testu | kod | `custom_components/predictive_regulator/schema.py:113`, `:131`, `:145-149`, `:160` | `tests/test_subentry_flows.py`: trzy nowe testy, protokół `SchemaSelector`, pomocnik `_selector_config` | `test_zone_form_offers_circuits_by_name`, `test_device_form_offers_entities_of_the_kind`, `test_device_choices_are_shown_translated`: czerwone na 5 zepsutych wersjach, zielone na obecnym kodzie | usuń te testy, protokół i pomocnik |
| F5 — Trzy drobne zachowania bez testu | kod | `custom_components/predictive_regulator/config_flow.py:160`, `:192`; `custom_components/predictive_regulator/schema.py` `disabled=entry.disabled` | `tests/test_subentry_flows.py`: nowy test zmiany obiegu, parametr `disabled_by` w teście encji wyłączonej | `test_change_of_a_circuit_shows_its_name_and_trims_the_new_one`, `test_disabled_entity_is_refused[integration]`: czerwone na 3 zepsutych wersjach, zielone na obecnym kodzie | usuń nowy test i parametr |
| F6 — Opis funkcji obiecuje sprawdzenie | kod | `helpers/entity_registry.py:3168-3169` w obrazie 2026.12.2 | `custom_components/predictive_regulator/schema.py`: docstring `registry_entity_id` „…None if unknown.” → opis, że `entity_id` wraca bez zmian, a `None` to nieznany UUID | opisu nie da się przypiąć testem; testy obszaru zielone | przywróć poprzedni docstring |

## Sprawdzone bez uwag

- Wszystkie punkty „Contract” fazy 4 są zrealizowane zgodnie z zamiarem. Dwa dodatki spoza planu są nieszkodliwe: błąd pustej nazwy i przerwanie zmiany urządzenia o nieznanym rodzaju (`config_flow.py:150-151`, `:284-285`).
- Kształt zapisu pasuje do faz 5 i 6: strefa ma `circuit_id`, urządzenie `kind`, `entity_id` i dla przełącznika `open_state`, odwołania idą przez `subentry_id`, podwpisy nie mają `unique_id`.
- Sprawdzenie i zapis są w jednym kroku bez oddania sterowania. Pięć równoczesnych zapisów tej samej nazwy albo encji daje jeden zapis i cztery błędy pola.
- Zapis zmiany pozycji usuniętej w drugiej karcie kończy się w HA odpowiedzią 500 i wpisem w dzienniku, bez zapisu danych. `bayesian` z HA core zachowuje się tak samo (sprawdzone próbą), wyjątek rzuca metoda HA.
- Uszkodzone podwpisy nie zatrzymują startu wpisu ani formularzy innych pozycji.
- Formularze i polecenia zmiany tytułu oraz usunięcia są tylko dla administratora.
- Po dodaniu, zmianie, zmianie tytułu i usunięciu powstaje nowy model, zostaje jeden słuchacz, a stary cykl nie działa.
- `cast` jest tylko w `schema.py`, nowych `# type: ignore` nie ma, integracja nie tworzy encji. Kroki wdrożeniowe: brak sygnałów w diffie. Diff planu to same odhaczenia i SHA.

## Poza zakresem fazy

- ADR 0002 (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:14`) i plan (`plan.md:33`) mówią, że selektor encji sprawdza po stronie serwera domenę. W obrazie robi to tylko dla domeny podanej wprost w konfiguracji, nie w `filter`, którego używa formularz. Kod jest poprawny, bo domenę sprawdza `read_device`. Zdanie powstało w fazie 1, do poprawienia przy przeglądzie całości.

## Czego nie sprawdzono

- Wyglądu i komunikatów w przeglądarce (kroki 4.7–4.10).
- Uruchomienia na HA 2026.12.0, czyli wersji minimalnej: próby szły na 2026.12.2.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N5 | faza 4 | ab394f981aef634b8bee75b9718a1bd0076002f4 | brak dowodu: uwaga F1 |
| N1 | faza 4 | ab394f981aef634b8bee75b9718a1bd0076002f4 | brak dowodu: uwaga F2 |
| N4 | faza 4 | ab394f981aef634b8bee75b9718a1bd0076002f4 | brak dowodu: niezacommitowane zmiany; sprawdzone w drzewie roboczym: `custom_components/predictive_regulator/schema.py:154`, `custom_components/predictive_regulator/installation.py:256` (egzekucja); `tests/test_subentry_flows.py` test_valve_switch_stores_the_state_that_means_open, test_valve_switch_needs_a_state_that_means_open, test_sensor_has_no_state_that_means_open |
