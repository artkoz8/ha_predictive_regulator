<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Podmienialne źródła wejść

- **Plan**: context/changes/input-sources/plan.md
- **Scope**: Phase 4 of 5
- **Range**: ff5885a9e269e2f0ae57a35b6828b0093471a487..ff5885a9e269e2f0ae57a35b6828b0093471a487 + zmiany niezacommitowane (drzewo przed poprawkami przeglądu 17564479e1fbf279e41ab246c1a49a1db948b64a, po nich aa8da4a1f83e568b4f9d9a70e58e988e8fa0069c)
- **Date**: 2026-12-25
- **Verdict**: APPROVED (po poprawce F1; przed nią NEEDS ATTENTION)
- **Findings**: 0 critical 5 warnings 3 observations (żadna nie jest otwarta)
- **Przebiegi**: A: poprawnosc, testy, reguly · B: wydajnosc, operacje, wspolbieznosc · niezmienniki: N8, N26, N25, N4
- **Przeniesione do przeglądu całości**: cykl-zycia, bledy
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0004 i 0003 (repo, śledzone), docs/adr/0002 (repo, śledzona, tylko punkty decyzji), /Users/artkoz8/Projects/HA/CLAUDE.md, /Users/artkoz8/.claude/CLAUDE.md i /Users/artkoz8/.claude/rules/testy.md (poza repo)
- **Zasady fazy niesprawdzone**: —
- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii w uwagach F1–F8 i w tabeli „Zastosowane automatycznie” dotyczą drzewa po poprawkach przeglądu, sprzed poprawki F1. Numery w „Przeglądzie poprawki” i w tabelach pokrycia dotyczą drzewa po niej. Kod w `R/` zmieniła dopiero poprawka F1.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

Wszystkie zdania „Contract” fazy 4 są w kodzie, bez odstępstw i bez dodatków. Nie znaleziono drogi, którą stara, zła albo cudza liczba wchodzi jako wybrana wartość albo pomiar. Kryteria 4.1–4.3 są zielone: przed poprawkami wynik przejęty z fazy (1097 testów obszaru, 1423 w całości), po poprawkach uruchomione od nowa (1109 i 1435, hassfest 0 błędnych integracji). Kryterium 4.4 było odhaczone z lukami opisanymi w F3 i F5. Kroki ręczne 4.5–4.7 czekają na testera. Kroków wdrożeniowych plan nie ma i w zmianie nie ma ich śladu.

### Decyzje podjęte przez wykonawcę

| Decyzja | Ocena |
|---|---|
| Procent baterii liczy się tylko z jednostką `%`, encja bez jednostki to brak odczytu | Dobra. Zgodna z ADR 0004 pkt 18 („odczyt w procentach”). Taka encja nie tworzy alarmu, a trwający trzyma, co ADR nazywa w konsekwencjach |
| Jeden zły wpis w pliku historii opróżnia historię, a następna zmiana nadpisuje plik bez kopii | Pusta historia jest zgodna z planem (plan.md:514). O nadpisaniu bez kopii plan i ADR milczą: F1 |
| Awaria wyboru jednego wejścia zapisuje przejście na „brak wartości” | Dobra. Wynika z planu (plan.md:500 i N8): sterowanie w tym cyklu też widzi brak wartości. Trwała awaria daje jeden wpis. Test dodany w F6 |
| Cykl i start nie czekają na zapis historii, czeka tylko wyładowanie | Dobra. Zgodna z planem (plan.md:513). Zapisy idą po kolei, ostatni wygrywa, a zmiana z cyklu w trakcie wyładowania też trafia do pliku (próby na kopii) |
| Encja czujnika usunięta z rejestru daje pustą baterię | Do przyjęcia. Bez wpisu w rejestrze regulator nie wie, którego urządzenia szukać. W fazie 5 trwający alarm baterii zniknie w następnym cyklu, ale w tym samym cyklu powstanie zgłoszenie o ciszy (`R/inputs.py`, `silence_issue`), a po przeładowaniu alarm i tak znika (plan.md, M7). Czujnik tylko wyłączony zachowuje odczyt baterii. Faza 5 powinna przypiąć to testem |

## Findings

### F1 — Jeden zły wpis w pliku historii kasuje całą historię, bez kopii

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/source_history.py:247-256, nadpisanie :217-231
- **Detail**: Plik historii jest czytany w całości albo wcale (`state = HistoryState()`), a zapis zostaje włączony. Próba na kopii: 999 dobrych zmian i jedna z nieznaną wielkością. Po pierwszym cyklu w pliku został jeden wpis, w `.storage` nie było kopii, a wpis „brak → czujnik” opisywał zmianę, której nie było. Dziennik mówi tylko, że historia zaczyna się pusta. Ten kod sam takiego pliku nie zapisze. Powstanie po ręcznej edycji albo po powrocie do starszej wersji, która nie zna nowej wielkości lub rodzaju źródła. Sterowania to nie dotyka. Plik parametrów jest w takim przypadku odkładany (`R/parameter_store.py:367`), a plan nazywa to „gotowym wzorcem dla historii” (plan.md:154). Plan (plan.md:514) i ADR 0004 pkt 19 mówią o pustej historii, o losie starego pliku milczą. Klasa: wlasciciel.
- **Fix A ⭐ Recommended**: Odłożyć zły plik pod nazwą `.corrupt.<czas>`, podać ją w dzienniku i zacząć od pustej historii.
  - Strength: ten sam sposób co plik parametrów i co HA dla pliku, który nie jest JSON-em; nic nie ginie.
  - Tradeoff: kilkanaście linii, dwa testy i zdanie w ADR 0004; fałszywy wpis „brak → czujnik” zostaje.
  - Confidence: MED — wzorzec istnieje w sąsiednim module, poprawki nie napisano.
  - Blind spot: nikt dziś nie czyta odłożonej kopii.
- **Fix B**: Pomijać tylko złe wpisy, a resztę historii zachować.
  - Strength: historia trwa dalej i nie ma fałszywego wpisu.
  - Tradeoff: więcej kodu i zmiana zdania planu o pustej historii; złe wpisy giną bez kopii.
  - Confidence: MED — rejestr parametrów czyta tak pozycje, tu trzeba to napisać.
  - Blind spot: zachowanie, gdy zły jest wpis o ostatnim źródle.
- **Fix C**: Zostawić i dopisać utratę do ADR 0004.
  - Strength: bez nowego kodu.
  - Tradeoff: do 1000 zmian przepada po jednym złym wpisie.
  - Confidence: HIGH — kod się nie zmienia.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-25, pytania.md P22: „odłożyć kopię pliku”). `async_load_history` w R/source_history.py:240 odkłada uszkodzony plik pod nazwą `.corrupt.<czas>`, podaje ją w dzienniku i od razu zapisuje pustą historię. Odkłada wspólna funkcja `keep_as_corrupt` (R/parameter_store.py:367), z której korzysta też plik parametrów. Gdy pliku nie da się odłożyć, zostaje on na miejscu, a historia nie jest zapisywana do następnego startu. Opisuje to ADR 0004 pkt 19

### F2 — Cztery zachowania odczytu baterii nie miały testu, a dwa z nich chronią pomiar temperatury

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:502-511, tests/test_input_cycle.py:763
- **Detail**: Bez warunku „encja nie ma jeszcze stanu” (osobno dla procentów i dla tak/nie) świeżo dodana bateria unieważnia zdrowy odczyt temperatury. Zgubiony stan „w porządku” nie pozwoliłby nigdy usunąć alarmu. Klasa nadana przez administratora mogłaby przegrać z klasą integracji. Wszystkie cztery błędne wersje przechodziły testy. Kod działał poprawnie.
- **Fix**: Trzy testy baterii.
- **Decision**: FIXED (auto: kod)

### F3 — Ostatnie źródło wody obiegu po restarcie nie miało testu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/__init__.py:319, tests/test_source_history.py:414
- **Detail**: Restart z tym samym źródłem był sprawdzony tylko dla podłogi. Wersja, która zapomina źródła obiegów, dopisywałaby przy każdym przeładowaniu zmianę wody, której nie było, i przechodziła testy. Kod działał poprawnie.
- **Fix**: Test przeładowania z listą wody.
- **Decision**: FIXED (auto: kod)

### F4 — Odliczanie czasu bez liczby po awarii oceny nie miało testu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/input_monitor.py:149-152, tests/test_input_cycle.py:877
- **Detail**: Test awarii kończył się na cyklu z wyjątkiem. Wersja, która po awarii zaczyna odliczanie od nowa, przechodziła testy, a opóźniałaby zgłoszenie o ciszy nawet o cały limit. Kod działał poprawnie.
- **Fix**: Test z cyklem po awarii.
- **Decision**: FIXED (auto: kod)

### F5 — Encja, która opuściła urządzenie w trakcie pracy, nie miała testu jako znak życia

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:457-481, tests/test_input_cycle.py:369
- **Detail**: Plan każe czytać rejestry przy każdej ocenie. Wersja, która zapamiętuje encje urządzenia przy pierwszej ocenie, przechodziła testy, a martwy czujnik żyłby dzięki encji już usuniętej, wyłączonej albo przeniesionej. Kod działał poprawnie.
- **Fix**: Test z trzema przypadkami.
- **Decision**: FIXED (auto: kod)

### F6 — Nic nie pilnowało, że historia zapisuje wybraną wartość, także po progu jakości i po awarii

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/__init__.py:347-354, tests/test_source_history.py:431, :449
- **Detail**: Historia liczona z pomiaru zamiast z wybranej wartości przechodziła testy. Dziś obie są równe, rozjadą się przy pierwszym źródle wyliczonym. Zapisu po awarii wyboru też nikt nie sprawdzał. Kod działał poprawnie.
- **Fix**: Dwa testy historii.
- **Decision**: FIXED (auto: kod)

### F7 — Plik, którego Home Assistant nie może odłożyć, nie miał testu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/source_history.py:257, tests/test_source_history.py:585
- **Detail**: Gdy plik nie jest JSON-em, a dysk jest tylko do odczytu, HA rzuca zwykły błąd dysku. Bez jego obsługi regulator by nie wystartował. Usunięcie tej obsługi przechodziło testy. Kod działał poprawnie.
- **Fix**: Test z odmową zmiany nazwy pliku.
- **Decision**: FIXED (auto: kod)

### F8 — Kolejna kopia pomocnika, który w testach wstrzymuje zapis na dysk

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: tests/test_source_history.py:173, tests/test_parameter_store.py:75
- **Detail**: Klasa wstrzymująca zapis jest prawie taka sama w obu plikach, a powtarzają się też fikstury katalogu i magazynu. Reguła repo mówi „wspólne fikstury trzymaj w `conftest.py`”, ale cztery starsze pliki testów mają ten sam układ, więc nie jest jasne, czy to jej złamanie. Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Zostawić, a wydzielenie zrobić osobno dla wszystkich plików testów.
- **Fix B**: Przenieść klasę do `tests/conftest.py` teraz i zmienić oba pliki.
- **Decision**: ACCEPTED (Fix A, właściciel 2026-12-25, pytania.md P23: „zostawić dwie kopie”). Obie klasy zostają świadomie, testy bez zmian

Pozostałe drobne: ponowne sprawdzenie zapisów w pętli przy wyładowaniu nie ma testu (`R/source_history.py:214`, ten sam wzorzec co `R/parameter_store.py:252`; próba na kopii potwierdza działanie) · poziom baterii podany encją `number` jest pomijany, a plan o takiej encji milczy (`R/schema.py:505-511`) · plik z 1000 zmian miał w próbie około 490 kB przy długich nazwach, plan szacuje do 300 kB.

## Zastosowane automatycznie

Klasę każdej uwagi potwierdził świeży agent na drzewie 17564479. Zmieniły się tylko testy. Każdy był uruchomiony na zwykłej kopii z podaną błędną wersją kodu i padł, a na kodzie jest zielony. Żadna poprawka nie wnosi mechanizmu, więc przeglądu delty nie było.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F2 — odczyt baterii | kod | `R/schema.py:502`, `:506`, `:510`, `:511`; plan.md:487 | tests/test_input_cycle.py: trzy nowe testy | test_battery_entity_without_a_state_does_not_cost_the_sensor_its_value (dwa przypadki), test_battery_said_to_be_in_order_is_a_reading, test_entity_the_administrator_gave_another_class_is_no_battery: czerwone każdy na swojej wersji | usuń trzy testy |
| F3 — źródło wody po restarcie | kod | `R/__init__.py:319`; plan.md:512 | tests/test_source_history.py: nowy test | test_restart_with_the_same_source_of_a_circuit_records_nothing: czerwony bez obiegów | usuń test |
| F4 — odliczanie po awarii | kod | `R/input_monitor.py:151`; plan.md:499-500 | tests/test_input_cycle.py: nowy test | test_failure_of_a_sensor_does_not_restart_its_time_without_a_number: czerwony, gdy awaria kasuje pamięć | usuń test |
| F5 — encja opuszcza urządzenie | kod | `R/schema.py:469-474`; plan.md:488 | tests/test_input_cycle.py: nowy test, trzy przypadki | test_entity_that_left_the_device_is_no_sign_of_life_from_the_next_cycle: trzy czerwone przy zapamiętanej liście encji | usuń test |
| F6 — historia z wybranej wartości | kod | `R/__init__.py:350`, `R/input_monitor.py:171-173`; ADR 0004 pkt 19 | tests/test_source_history.py: dwa nowe testy i importy `input_monitor`, `inputs`, `ValueEdit`, `Configure` | test_source_below_the_quality_threshold_is_recorded_as_no_value: czerwony przy pomiarze; test_failure_of_the_choice_is_recorded_as_no_value: czerwony, gdy awaria oddaje ostatni wybór | usuń oba testy i importy |
| F7 — plik nie do odłożenia | kod | `R/source_history.py:257`; plan.md:514 | tests/test_source_history.py: nowy test i import `os` | test_file_that_cannot_be_set_aside_stays_and_nothing_is_saved: czerwony bez obsługi błędu dysku | usuń test i import |

## Przegląd poprawki po decyzjach właściciela

- **Data**: 2026-12-25
- **Zakres**: wyłącznie poprawka F1, różnica drzew aa8da4a1f83e568b4f9d9a70e58e988e8fa0069c..f6950d1d5ae9229ab83b085e135e51a128bb1104 (`R/parameter_store.py`, `R/source_history.py`, `docs/adr/0004`, `tests/test_source_history.py`), oraz pozostawienie F8
- **Nowe uwagi**: 0
- **Recenzent**: świeży agent, który nie pisał poprawki; bez dodatkowego agenta

F1 działa. Sprawdzono w kodzie, testami z repo i 20 dodatkowymi próbami na kopii (wszystkie zielone):

| Sytuacja | Wynik |
|---|---|
| JSON o złej budowie, także `{}`, `"data": null`, `null`, lista, liczba, zła albo brakująca wersja, inna wersja podrzędna | jedna kopia, nazwa w dzienniku, pusta historia, start idzie dalej |
| Plik niebędący JSON-em, pusty albo z błędnym kodowaniem | odkłada go sam HA (`_async_load_data` w `helpers/storage.py`, obraz 2026.12.2), oddaje pusty wynik i zgłasza to w Naprawach. Regulator widzi, że pliku już nie ma, więc jest jedna kopia i nic nie ginie |
| Brak pliku | pusta historia, bez kopii i bez wpisu w dzienniku |
| Nowsza wersja, błąd odczytu, odmowa odłożenia pliku | plik nietknięty, bez kopii, historia tylko w pamięci do następnego startu |
| Dysk bez twardych dowiązań | plik dostaje nową nazwę, treść zostaje |
| Nie udaje się zapisać pustej historii | uszkodzony plik zostaje pod obiema nazwami, a następny start odkłada go jeszcze raz |
| Cykl, a potem przeładowanie albo usunięcie wpisu, gdy pierwszy zapis pustej historii trwa dłużej niż 10 s | oba czekają na zapis; po przeładowaniu w pliku jest zmiana z cyklu, po usunięciu pliku nie ma, a kopia zostaje |

Sprawdzenie, czy plik istnieje, i odłożenie go idą w executorze. Zapis pustej historii rusza po odczycie i tą samą drogą co zapisy z cyklu, więc wyładowanie czeka na niego tak samo. Plik parametrów zachowuje się jak przed wydzieleniem funkcji: kolejność kroków, obsługa błędów, treść i poziom komunikatu są bez zmian. Zdania ADR 0004 (pkt 19 i konsekwencja o pierwszym wpisie) zgadzają się z kodem.

Celowe błędy na zwykłej kopii repo, uruchamiane w kontenerze (25, wykryte 19):

| Obszar | Wykryte przez testy | Niewykryte |
|---|---|---|
| Kopia | brak kopii; przeniesienie zamiast dowiązania; stała nazwa kopii; brak nowej nazwy na dysku bez dowiązań; usunięcie wpisu kasuje kopie | odkładanie w pętli zdarzeń zamiast w executorze: wynik ten sam, różni się tylko wątek |
| Rozpoznanie | pusty wynik HA zawsze jako brak pliku i zawsze jako uszkodzenie; nowsza wersja albo błąd odczytu odkładane; każdy z czterech rodzajów wyjątku nieobsłużony | — |
| Zapis | brak natychmiastowego zapisu; brak zapisu do końca uruchomienia; zapis mimo nieudanego odłożenia; nieudane odłożenie przerywa start | pierwszy zapis z pominięciem wspólnej metody, na który wyładowanie nie czeka; start czekający na zapis |
| Dziennik | brak nazwy kopii | brak ścieżki pliku: jest w ścieżce kopii |
| Plik parametrów | zwrócona ścieżka zamiast nazwy | komunikat bez nazwy kopii i niższy poziom: luka sprzed tej zmiany, treść sprawdzona w różnicy |

Niewykryte wersje nie dały uwagi. Przeładowanie i usunięcie w trakcie pierwszego zapisu pustej historii nie ma własnego testu, bo ten zapis idzie metodą `async_save`, którą w tych momentach sprawdzają testy zapisu z cyklu (`tests/test_source_history.py:755`, `:779`).

F8: obie klasy są w testach bez zmian (`tests/test_source_history.py:173`, `tests/test_parameter_store.py:75`).

Wyniki w repo: lint, format i typy zielone, pełny pytest 1441 zielonych, hassfest 0 błędnych integracji.

Nie sprawdzono: uszkodzonego pliku w testowym HA z panelem oraz reszty fazy, która nie była w zakresie tego przeglądu. Kroki ręczne 4.5–4.7 tester zaliczył osobno (`evidence/manual-panel-test-phase4-2026-12-25.md`). Zdanie o nich pod tabelą „Verdicts” i wiersze K5, K8 i K9 opisują stan z przeglądu fazy.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N8 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: uwaga F3; `R/source_history.py:59-100`, `R/__init__.py:315-321`, `:345-354`; `tests/test_source_history.py:74`, `:129`, `:331`, `:406`, `:423`, `:475`, `:501` |
| N26 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; `R/source_history.py:210-237`, `R/__init__.py:379-380`, `:398-399`; `tests/test_source_history.py:755`, `:779`, `:805` |
| N25 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany (F1 poprawiona i sprawdzona w przeglądzie poprawki); część o pliku: `R/source_history.py:106-172`, `:240-284`, `R/parameter_store.py:367-380`; `tests/test_source_history.py:569`, `:588`, `:604`, `:618`, `:633`, `:662`, `:676`, `:702`, `:721`, `:737` |
| N4 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: uwaga F5; `R/inputs.py:142-154`, `R/schema.py:457-481`; `tests/test_input_cycle.py:274`, `:295`, `:327`, `:369`, `:398` |
| N2 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N3 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N5 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N6 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N7 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N9 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N10 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N11 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N16 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N17 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |
| N21 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 4 mają testy (przebieg zgodności z planem) |

## Pokrycie kryteriów

W kolumnie „Test” `IC` to `tests/test_input_cycle.py`, `SH` to `tests/test_source_history.py`, `PF` to `tests/test_parameter_flow.py`.

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| K2 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:94 test_input_takes_the_next_source_while_the_first_is_silent | klasy danych N2 |
| K3 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:253 test_input_has_the_value_its_quality_the_time_of_reading_and_the_source | klasy danych N3 |
| K4 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: uwaga F5; IC:274, IC:295, IC:369 | klasy danych N4 |
| K5 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: uwaga F3; SH:331, SH:406, SH:423, SH:129; ręczny: pozycja 4.6 nieodhaczona | klasy danych N8 |
| K6 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:253, IC:496 | klasy danych N9 |
| K8 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; PF:298, IC:528; ręczny: pozycja 4.5 nieodhaczona | klasy danych N7 |
| K9 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:817; ręczny: pozycja 4.7 nieodhaczona | klasy danych N10 |
| K10 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:115, IC:133 | klasy danych N2 |
| K11 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:156, IC:208 | klasy danych N11 |
| K13 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:94 | klasy danych N2 |
| K14 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:94 | klasy danych N4 |
| K16 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:553, sam alarm w fazie 5 | klasy danych N16 |
| K19 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: nie sprawdzono: plan daje test dopiero w fazie 5 | klasy danych N13 |
| K21 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:496 | klasy danych N6 |
| K22 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: uwaga F4; IC:630, IC:658, IC:877, zgłoszenie w fazie 5 | klasy danych N17 |
| K26 | faza 4 | ff5885a9e269e2f0ae57a35b6828b0093471a487 | brak dowodu: niezacommitowane zmiany; IC:450, IC:468 | klasy danych N5 |
