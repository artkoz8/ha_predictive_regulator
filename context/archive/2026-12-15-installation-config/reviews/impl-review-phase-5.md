<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Konfiguracja instalacji — faza 5 (pomieszczenia i sprzężenia)

- **Plan**: context/changes/installation-config/plan.md
- **Scope**: Phase 5 of 6
- **Range**: 1d970ce6de31e124b74ea800de4a2e5b52454c7b..1d970ce6de31e124b74ea800de4a2e5b52454c7b plus zmiany niezacommitowane (drzewo 6414d4ac45af1d71c99369bc5cb4386abbb9f58d)
- **Date**: 2026-12-22
- **Verdict**: NEEDS ATTENTION (przed triage; uwagi ważne są naprawione)
- **Findings**: 0 critical, 5 warnings, 4 observations (dwie z przeglądu delty); po triage: siedem naprawionych (F1–F7), dwie drobne odłożone (F8, F9), bez PENDING
- **Przebiegi**: A: poprawnosc, testy, reguly · B: cykl-zycia, bledy · niezmienniki: N6, N3, N1 (część o pomieszczeniu)
- **Przeniesione do przeglądu całości**: —
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md (repo, śledzona), ~/.claude/CLAUDE.md i ~/.claude/rules/testy.md (osobiste, poza repo)
- **Zasady fazy niesprawdzone**: — (plan nie ma linii `Zasady fazy:`)
- słabe testy: niesprawdzone (brak wzorców w konfiguracji projektu)

Gałąź docelowa: lokalna `main` (repo nie ma zdalnego). Przegląd objął drzewo robocze, bo faza nie jest zacommitowana. Numery linii w uwagach dotyczą drzewa sprzed poprawek.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | WARNING |
| Success Criteria | WARNING |

## Kontrole automatyczne

Wyniki przejęte z `evidence/wyniki-weryfikacji.jsonl` dla tego samego drzewa (implement p5, 2026-12-22 22:16–22:17): ruff, mypy, pytest (304 testy) i hassfest zielone. Kroki ręczne 5.6–5.8 czekają na osobnego testera.

## Findings

### F1 — Kod importuje z Home Assistant nazwy, które znikną w wersji 2027.12

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: custom_components/predictive_regulator/config_flow.py:13, :193; custom_components/predictive_regulator/schema.py:20, :338
- **Detail**: Faza dodała import `UNDEFINED` i `UndefinedType`. W obrazie 2026.12.2 to przestarzałe aliasy z terminem usunięcia 2027.12 (`helpers/typing.py`, `_DEPRECATED_UNDEFINED`). Każdy start integracji zapisuje w dzienniku ostrzeżenie z prośbą o zgłoszenie autorowi, a po usunięciu aliasów integracja się nie załaduje. mypy tego nie widzi, bo aliasy istnieją dla niego jako zwykłe nazwy.
- **Fix**: Nie używać znacznika wcale: `update_subentry` przekazuje `unique_id` takie, jakie dostał. Pozycje z nazwą mają `unique_id` równe `None` z założenia (`plan.md:78`), a HA przy tej samej wartości niczego nie zmienia (`config_entries.py`, `async_update_subentry`). Test: import modułów integracji w świeżym procesie nie zapisuje słowa „deprecated”.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F2 — Pomieszczenia usuniętej strefy blokują sobie nawzajem wspólny przełącznik

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:391; custom_components/predictive_regulator/installation.py:370-372, :381
- **Detail**: Dwa pomieszczenia strefy mają wspólny przełącznik. Administrator usuwa strefę i przenosi pomieszczenia do innej. Zapis każdego z nich kończy się błędem „przełącznik obsługuje pomieszczenie innej strefy”, choć tamtej strefy już nie ma i nie wróci, bo nowa dostaje inny identyfikator. Wyjście istnieje, ale trzeba je zgadnąć: zapisać jedno bez przełącznika, drugie z nim, a potem dodać go z powrotem do pierwszego. Model robi odwrotnie: pomieszczenie bez strefy niczego nie zajmuje (`tests/test_installation_model.py`, `test_left_out_room_does_not_hold_its_devices`). Odtworzone w kontenerze przez trzy niezależne przebiegi.
- **Fix A ⭐ Recommended**: Przy przełączniku liczyć tylko strefy, które nadal są zapisane. Strefa bez obiegu dalej się liczy, bo może wrócić. Czujnik zostaje przy swoim pomieszczeniu, bo ono istnieje.
  - Strength: Pomieszczenia usuniętej strefy przenosi się po prostu jedno po drugim. Dwie istniejące strefy nadal nie dostaną wspólnego przełącznika (sprawdzone losowymi przebiegami).
  - Tradeoff: Zanim administrator naprawi osierocone pomieszczenie, inna strefa może przejąć jego przełącznik bez ostrzeżenia.
  - Confidence: HIGH — sprawdzone na kopii, dotychczasowe testy przechodzą.
  - Blind spot: Bez rozstrzygnięcia F3 zmiana samej nazwy pomieszczenia może je po cichu przenieść razem z przełącznikiem, bo znika odmowa, która dziś to zatrzymuje.
- **Fix B**: Zostawić odmowę, a w komunikacie napisać, że przełącznik może też trzymać pomieszczenie usuniętej strefy i że najpierw trzeba go tam odznaczyć. Dodać test tego zachowania.
  - Strength: Przełącznik osieroconego pomieszczenia jest chroniony przed przejęciem. Zgodne z dosłownym brzmieniem `plan.md:83` i `:506`.
  - Tradeoff: Przeniesienie pomieszczeń nadal wymaga dodatkowych zapisów (przy trzech pięć zamiast trzech).
  - Confidence: HIGH — kod reguły się nie zmienia.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (propozycja `kod` odrzucona przez świeżego agenta: PRD, plan i ADR 0002 nie mówią o strefie usuniętej, a obie opcje mają uprawniony powód)
- **Decision**: FIXED (Fix A; decyzja właściciela 2026-12-22, `pytania.md` P9)

### F3 — Edycja pozycji po usunięciu jej strefy podstawia w panelu pierwszą strefę z listy, bez ostrzeżenia

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:430-437 (pomieszczenie), :486-496 (sprzężenie), :269-277 (strefa po usunięciu obiegu, wzorzec z fazy 4)
- **Detail**: Gdy zapisanej strefy już nie ma, formularz otwiera się bez podpowiedzi i bez błędu. Panel HA wypełnia wymaganą listę pierwszą pozycją (frontend w obrazie: dla pola `select` wartością początkową jest `options[0]`). Administrator, który chce tylko poprawić nazwę pomieszczenia, zapisuje je razem z przełącznikiem w przypadkowej strefie, a wykluczenie znika i nic już nie wskazuje błędu. Sprzężenie dostaje tak samo przypadkową parę. Pewność: prawdopodobne, bo zachowanie panelu odczytano z kodu, bez klikania.
- **Fix A ⭐ Recommended**: Otworzyć formularz od razu z błędem przy tym polu („This zone does not exist any more. Choose another one.”).
  - Strength: Tekst błędu już istnieje; administrator widzi, że wartość w polu nie jest zapisaną.
  - Tradeoff: Pole nadal jest wypełnione pierwszą strefą, więc zignorowany błąd daje ten sam skutek.
  - Confidence: MED — wygląd błędu przy otwarciu formularza trzeba sprawdzić w panelu.
  - Blind spot: Panel nie był klikany.
- **Fix B**: Pole nieobowiązkowe w schemacie i odmowa w kroku, gdy nic nie wybrano, jak przy stanie „otwarty” przełącznika.
  - Strength: Panel niczego nie podstawia, także przy dodawaniu nowej pozycji.
  - Tradeoff: Znika oznaczenie pola wymaganego, a każde dodanie wymaga świadomego wyboru, także przy jednej strefie.
  - Confidence: HIGH — ten sam sposób działa już dla stanu „otwarty”.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (dwie uprawnione opcje; plan, PRD, frame i ADR 0002 o tym nie mówią)
- **Decision**: FIXED (wariant pośredni: błąd od otwarcia i pole nieobowiązkowe, ale tylko gdy odwołanie już nie istnieje; decyzja właściciela 2026-12-22, `pytania.md` P8)

### F4 — Dwa zachowania formularza sprzężenia nie mają testu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/config_flow.py:479-483; custom_components/predictive_regulator/schema.py:160; tests/test_subentry_flows.py (`test_zone_removed_while_the_coupling_form_is_open`)
- **Detail**: Obecny kod działa poprawnie. Komplet testów zostaje zielony po dwóch zmianach. Pierwsza zawsze oznacza błędem drugą strefę, także gdy usunięto pierwszą. Druga robi strefy nieobowiązkowymi, więc zapis bez strefy kończy się błędem, dla którego sprzężenie nie ma tekstu.
- **Fix**: Rozszerzyć test o usuniętą pierwszą strefę i o obie, dodać test sprzężenia bez jednej ze stref.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F5 — Żaden test nie pilnuje, że przełącznik strefy bez obiegu nadal jest zajęty

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/config_flow.py:391 (brak testu w tests/test_subentry_flows.py)
- **Detail**: Obecny kod działa poprawnie. Strefa, której obieg usunięto, wypada z modelu, ale istnieje i może wrócić. Formularz liczący tylko strefy z modelu przyjąłby jej przełącznik w innej strefie. Po naprawie obiegu ten sam przełącznik byłby zapisany w dwóch strefach. Taka zmiana przechodzi wszystkie testy.
- **Fix**: Test: usunięty obieg, odmowa przełącznika w pomieszczeniu innej strefy, naprawa strefy, brak wykluczeń.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F6 — Część zabezpieczeń przed uszkodzonym zapisem nie ma testu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/installation.py:386, :388, :416, :434-435
- **Detail**: Obecny kod działa poprawnie. Testy nie wykrywają usunięcia sprawdzenia typu pierwszej strefy sprzężenia, po którym uszkodzony zapis zatrzymuje start wpisu, ani zabezpieczenia przed pomieszczeniem bez listy urządzeń, po którym uszkodzone pomieszczenie wywraca formularz każdego innego.
- **Fix**: Dodać wiersz z uszkodzoną pierwszą strefą do testu modelu oraz test formularzy pomieszczenia i sprzężenia obok uszkodzonych pozycji.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F7 — Lista powodów wykluczeń w planie fazy 6 nie zna czterech powodów z fazy 5

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/changes/installation-config/plan.md:575; custom_components/predictive_regulator/models.py:138-146
- **Detail**: Kod ma powody `switch_in_other_zone`, `sensor_in_other_room`, `same_zone` i `duplicate_coupling`. Wynikają z reguł fazy 5 (`plan.md:506-507`, `:523`), a lista w kontrakcie fazy 6 ich nie wymienia. Test tekstów zgłoszeń ma iść po całym `ExclusionReason` (`plan.md:598`), więc brak tekstu by wykrył.
- **Fix**: Dopisać cztery powody do listy w `plan.md:575`.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F8 — Zbieg zajętej nazwy z usuniętą strefą albo obiegiem nie ma testu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/config_flow.py:288, :443
- **Origin**: delta
- **Detail**: Obecny kod pokazuje oba błędy naraz. Gdyby błąd odwołania zastępował błąd nazwy, testy byłyby zielone, a administrator dowiadywałby się o zajętej nazwie dopiero przy następnym zapisie. Złe dane by się nie zapisały.
- **Fix**: Test formularza strefy i pomieszczenia: zajęta nazwa i brak wyboru, oczekiwane dwa błędy.
- **Decision**: FOLLOW-UP

### F9 — Opis reguły urządzeń nie mówi, że formularz i model podają inny zbiór stref

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/installation.py:366
- **Origin**: delta
- **Detail**: Opis mówi „existing zones”. Formularz podaje wszystkie zapisane strefy, model tylko te, które przyjął. Dziś bez skutku, bo model zbiera urządzenia wyłącznie z pomieszczeń przyjętych stref.
- **Fix**: Dopisać w docstringu, co podaje formularz, a co model.
- **Decision**: FOLLOW-UP

## Świadome decyzje

- **F8 — Zbieg zajętej nazwy z usuniętą strefą albo obiegiem nie ma testu** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty, kod działa poprawnie · Evidence: — · Valid while: —
- **F9 — Opis reguły urządzeń nie mówi, że formularz i model podają inny zbiór stref** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty, bez wpływu na zachowanie · Evidence: — · Valid while: —

## Poprawki po decyzjach właściciela

Poprawki F2 i F3 (baza: drzewo 99023c3892faf53e8a6d330b6c98bd2c0a0ff0a3, po poprawkach: bb65b5e1eabffc87fbe9812ca7f34c978314589b):
- `config_flow.py`: formularze pomieszczenia, sprzężenia i strefy wspólnie rozpoznają odwołanie, którego już nie ma, i od razu pokazują błąd przy tym polu.
- `schema.py`: pole takiego odwołania jest nieobowiązkowe, więc panel niczego nie podstawia. W pozostałych przypadkach pole jest wymagane.
- `installation.py`: przełącznik jest zajęty tylko przez pomieszczenie istniejącej strefy, także bez obiegu. Czujnik zostaje przy swoim pomieszczeniu.
- `plan.md`: zdanie w kontrakcie formularzy fazy 5 i w regule N6 mapy.
- `tests/test_subentry_flows.py`: pola formularza tak, jak dostaje je panel, przeniesienie pomieszczeń po kolei, przejęcie wolnego przełącznika. Na kodzie sprzed poprawki pada 16 przypadków.

Teksty błędów bez zmian: „This zone does not exist any more. Choose another one.” i „This heating circuit does not exist any more. Choose another one.”

Po poprawkach zielone: ruff, mypy, pytest (330 testów), hassfest. Przegląd delty przez świeżego agenta: bez uwag krytycznych i ważnych, dwie drobne (F8, F9). Losowe ciągi kroków (360 przebiegów po 120) nie złamały reguł przełącznika i czujnika.

## Zastosowane automatycznie

Przegląd delty przez świeżego agenta: bez uwag (baza: drzewo 6414d4ac45af1d71c99369bc5cb4386abbb9f58d, po poprawkach: 99023c3892faf53e8a6d330b6c98bd2c0a0ff0a3). Po poprawkach zielone: ruff, mypy, pytest (312 testów), hassfest. Zmiany są niezacommitowane. Przy F4, F5 i F6 kod był poprawny, więc „czerwony” znaczy: test pada na celowo zepsutym kodzie, na którym stare 304 testy były zielone.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F1 — Nazwy HA do usunięcia w 2027.12 | kod | `helpers/typing.py` w obrazie 2026.12.2 (`_DEPRECATED_UNDEFINED`, termin 2027.12); `config_entries.py`, `async_update_subentry` | `schema.py`: parametr `unique_id: str \| UndefinedType = UNDEFINED` → `str \| None = None`, bez importu, docstring; `config_flow.py`: `unique_id or UNDEFINED` → `unique_id`, bez importu | `test_integration_uses_no_deprecated_names_of_ha`: czerwony przed, zielony po | przywróć importy, parametr i wywołanie, usuń test |
| F4 — Formularz sprzężenia bez testu | kod | `custom_components/predictive_regulator/config_flow.py:479-483`; `custom_components/predictive_regulator/schema.py:160` | `tests/test_subentry_flows.py`: test usuniętej strefy sparametryzowany (pierwsza, druga, obie), nowy test braku strefy | `test_zone_removed_while_the_coupling_form_is_open`, `test_coupling_without_one_of_its_zones_is_refused`: czerwone na zepsutych wersjach, zielone na obecnym kodzie | przywróć poprzedni test, usuń nowy |
| F5 — Przełącznik strefy bez obiegu bez testu | kod | `custom_components/predictive_regulator/config_flow.py:391`; `context/foundation/prd.md:107` | `tests/test_subentry_flows.py`: nowy test | `test_valve_switch_of_a_zone_without_its_circuit_is_still_taken`: czerwony na zepsutej wersji, zielony na obecnym kodzie | usuń test |
| F6 — Uszkodzony zapis bez testu | kod | `custom_components/predictive_regulator/installation.py:386`, `:388`, `:416`, `:434-435` | `tests/test_installation_model.py`: wiersz z uszkodzoną pierwszą strefą; `tests/test_subentry_flows.py`: nowy test | `test_coupling_that_joins_no_two_zones_is_left_out`, `test_damaged_rooms_and_couplings_do_not_break_the_forms`: czerwone na pięciu zepsutych wersjach, zielone na obecnym kodzie | usuń wiersz i test |
| F7 — Lista powodów w planie | kod | `custom_components/predictive_regulator/models.py:121-146` | `plan.md:575`: dopisane `switch_in_other_zone`, `sensor_in_other_room`, `same_zone`, `duplicate_coupling` | sam dokument; lista porównana z `ExclusionReason`, zgodna | usuń cztery powody z listy |

## Sprawdzone bez uwag

- Wszystkie punkty „Contract” fazy 5 są zrealizowane. Diff planu przed przeglądem to same odhaczenia i SHA. Kroki wdrożeniowe: brak sygnałów w diffie.
- Czterech reguł nie udało się złamać formularzami, usuwaniem ani danymi spoza formularza: przełącznik najwyżej w jednej strefie, czujnik w jednym pomieszczeniu, para różnych stref bez powtórzeń, urządzenia strefy bez powtórzeń. Próby: 700 losowych kroków przez HA i 200 tysięcy losowych konfiguracji samego modelu, bez wyjątku.
- Zajęty `unique_id` sprzężenia daje przerwanie z tekstem przy dodaniu i przy zmianie, bez częściowego zapisu. Dwa równoczesne zapisy dają jeden zapis i jeden błąd pola.
- Kolizja zapisana poza formularzem: pierwsze pomieszczenie zachowuje urządzenie, następne traci tylko to odwołanie. Potwierdzone testami modelu. Tak samo działa zajęta encja z fazy 4, a plan każe wyłączać samo odwołanie (`plan.md:79`, `:137`). Formularze takiego stanu nie zapisują.
- Integracja nie tworzy encji przy pełnej konfiguracji (test). `cast` jest tylko w `schema.py`, nowych `# type: ignore` nie ma.

## Do fazy 6

- Zgłoszenie ma podać „nazwę brakującego elementu” (`plan.md:575`, `:586`), a przy czterech nowych powodach nic nie brakuje, tylko coś jest w konflikcie. Treść tych zgłoszeń ustala faza 6.

## Czego nie sprawdzono

- Wyglądu i komunikatów w przeglądarce (kroki 5.6–5.8), w tym pustego pola i błędu po usunięciu strefy albo obiegu (F3).
- Uruchomienia na HA 2026.12.0, czyli wersji minimalnej: próby szły na 2026.12.2.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N6 | faza 5 | 1d970ce6de31e124b74ea800de4a2e5b52454c7b | brak dowodu: uwaga F2 |
| N3 | faza 5 | 1d970ce6de31e124b74ea800de4a2e5b52454c7b | brak dowodu: uwaga F4 |
| N1 | faza 5 | 1d970ce6de31e124b74ea800de4a2e5b52454c7b | brak dowodu: uwaga F3 |
