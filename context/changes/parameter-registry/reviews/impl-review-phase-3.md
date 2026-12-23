<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Rejestr parametrów pracy

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: Phase 3 of 6
- **Range**: 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7..4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 (kod fazy niezacommitowany, drzewo 7e18bfaebb9dd7c920fe3a011103c0a016da96ea)
- **Date**: 2026-12-23
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 7 warnings, 5 observations (w tym F10–F12 z przeglądu delty)
- **Przebiegi**: A: poprawnosc, testy, reguly · B: operacje, wspolbieznosc, cykl-zycia · niezmienniki: N9, N5, N6, N2
- **Przeniesione do przeglądu całości**: bledy, bezpieczenstwo
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0002 (repo, śledzona, częściowo), docs/adr/0003 (repo, śledzona), /Users/artkoz8/.claude/rules/testy.md (osobista, poza repo), /Users/artkoz8/.claude/CLAUDE.md (osobista, poza repo), /Users/artkoz8/Projects/HA/CLAUDE.md (nadrzędna, poza repo)
- **Zasady fazy niesprawdzone**: —

- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii dotyczą kodu sprzed poprawek z triage.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

Kryteria automatyczne przejęte z implementacji dla tego samego drzewa: lint, format i typy (14:33:44), testy obszaru, 295 zielonych (14:33:57), hassfest (14:34:07). Krok ręczny 3.5 jest otwarty: zrobi go osobny tester.

Wcześniejsze świadome decyzje do ponownego sprawdzenia: brak, przegląd fazy 2 nie ma takiej sekcji.

## Findings

### F1 — Zmiana parametru przepada, gdy wpis przeładuje się w trakcie zapisu pliku

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/__init__.py:389 (razem z R/parameter_store.py:180, 205, 265)
- **Detail**: Każdy start wpisu tworzy nowy `Store` z własną blokadą, a wyładowanie nie czeka na zapis, który trwa. Administrator obniża granicę bezpieczeństwa do 24,0 °C i w tej samej chwili zmiana strefy albo nastawy przeładowuje wpis. Nowy rejestr czyta stary plik i ma 26,5 °C. Zapis kończy się powodzeniem, ale następna dowolna zmiana nadpisuje plik już bez granicy 24,0. Nikt nie dostaje błędu, a ten sam numer wersji oznacza dwa zestawy wartości, wbrew ADR 0003 punkt 10. Przy usunięciu wpisu spóźniony zapis odtwarza skasowany plik i nowy wpis dziedziczy stare wartości. Trzy przebiegi odtworzyły to niezależnie, jeden bez spowalniania zapisu: 29 zgubionych zmian na 30. W fazie 3 żaden kod produkcyjny jeszcze nie zapisuje zmian przy załadowanym wpisie, więc skutek zaczyna się w fazie 4. Kontrola klasy znalazła lukę w pierwszej poprawce (liczenie trwających zapisów): HA przerywa obsługę żądania, gdy przeglądarka zerwie połączenie (`components/http/server.py:656`, `handler_cancellation=True`), a wątek dalej pisze plik, więc samo liczenie nie wystarcza. Klasa: wlasciciel (dwa warianty o różnych skutkach).
- **Fix A ⭐ Recommended**: Zapis pliku działa jako osobne zadanie, którego nie przerywa zerwane połączenie, a wyładowanie wpisu czeka na wszystkie takie zadania.
  - Strength: Zamyka przeładowanie, usunięcie wpisu i zerwane połączenie. HA tak samo osłania przeładowanie i usunięcie wpisu (`components/config/config_entries.py:114-155`). Nie dodaje zapisów.
  - Tradeoff: Wyładowanie trwa tyle, ile trwający zapis. Zapis, który się nie udał, nie jest ponawiany.
  - Confidence: HIGH — na kopii przeszły wszystkie próby, lint i typy kodu produkcyjnego.
  - Blind spot: Zapis zaczęty przez kod, który trzyma rejestr po wyładowaniu. Formularzy dotyczą reguły M8 i N11 planu, zapisu uczonego (S-18) jeszcze żadna.
- **Fix B**: Wyładowanie zapisuje plik jeszcze raz.
  - Strength: Jedna linia. Ponawia też zapis, który wcześniej się nie udał.
  - Tradeoff: Każde przeładowanie pisze plik na dysk, a błąd utworzenia katalogu zostawia wpis w stanie nieudanego wyładowania.
  - Confidence: MED — próby przeszły, ale po zerwanym połączeniu dwa zapisy mogą iść równolegle i starszy może wygrać (wniosek z kodu, bez próby).
  - Blind spot: Jak w Fix A.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Czeka na koniec zapisu”)

### F2 — Zgłoszenie o powrocie do wartości domyślnych ginie, gdy nie uda się zapisać nowego pliku

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/parameter_store.py:281 (razem z :253)
- **Detail**: Plik o złej budowie najpierw zmienia nazwę, a dopiero potem powstaje nowy ze znacznikiem „odtworzony po uszkodzeniu”. Gdy zapis nowego się nie uda (pełny dysk) albo HA zostanie przerwany między tymi krokami, następny start nie widzi żadnego pliku i uznaje to za pierwsze uruchomienie. Regulator pracuje z domyślną granicą 26,5 °C zamiast ustawionej 24,0 °C, a znacznika, z którego faza 6 policzy zgłoszenie w Naprawach, już nie ma. ADR 0003 punkt 14 każe to zgłaszać. Zostaje tylko wpis w logu z pierwszego startu. Odtworzone w kontenerze. Ustalenie: „What We're NOT Doing” o nieudanym zapisie nazywa inny skutek (zmiana z formularza). Klasa: wlasciciel, bo plan mówi wprost o zmianie nazwy, a poprawka ma koszt.
- **Fix A ⭐ Recommended**: Odłożyć plik twardym dowiązaniem pod nową nazwą, a oryginał zostawić do podmiany przez zapis atomowy; gdzie dowiązań nie ma, zmienić nazwę jak dziś.
  - Strength: Po nieudanym zapisie następny start znów widzi uszkodzony plik i znów go zgłasza. Nie potrzebuje wolnego miejsca na dane.
  - Tradeoff: Przy trwałej awarii zapisu każdy start dokłada kolejną nazwę `.corrupt`. Zmienia zdanie planu.
  - Confidence: HIGH — sprawdzone na kopii.
  - Blind spot: Dowiązania na systemie plików Raspberry Pi niesprawdzone.
- **Fix B**: Zostawić kod i dopisać ograniczenie do ADR 0003.
  - Strength: Kod działa tak samo jak HA przy pliku, który nie jest JSON-em.
  - Tradeoff: Przy dwóch awariach naraz administrator dowiaduje się tylko z logu.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Tak, ostrzegać”)

### F3 — Testy nie pilnują, że nowe uszkodzenie zostawia na liście wcześniejsze, niezatwierdzone

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_parameter_store.py:645 (kod R/parameter_store.py:291)
- **Detail**: Test sprawdza tylko drugie uszkodzenie tej samej pozycji. Po zamianie złączenia list na same nowe pozycje wszystkie testy przechodzą, a uszkodzona granica bezpieczeństwa czekająca na zatwierdzenie znika z listy, gdy uszkodzi się inny parametr (N9). Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Test z jednym parametrem na liście i innym nowo uszkodzonym, oczekiwane oba wpisy.
- **Decision**: FIXED (auto: kod)

### F4 — Testy nie pilnują, że stara wartość i stary zakres trafiają do historii w pliku

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_parameter_store.py:261 (kod R/schema.py, `stored_registry`)
- **Detail**: Test przeładowania zmienia każdy parametr raz, więc stara wartość jest zawsze pusta. Kod zapisujący tam zawsze „brak” przeszedłby wszystkie testy, a ADR 0003 punkt 11 wymaga starej wartości i starego zakresu. Klasa: kod.
- **Fix**: Zmienić w teście tę samą wartość i ten sam zakres drugi raz przed przeładowaniem.
- **Decision**: FIXED (auto: kod)

### F5 — Testy nie pilnują treści błędów startu ani ponowienia, gdy pliku nie da się odłożyć

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_parameter_store.py:801, 817 (kod R/parameter_store.py:316-328)
- **Detail**: Testy sprawdzają tylko klucz tekstu. Literówka w nazwie zmiennej przeszłaby, a administrator zobaczyłby dosłownie „{file}”. Przeszłaby też zamiana wersji znalezionej z obsługiwaną. Usunięcie zwykłego błędu dysku z obsługiwanych przechodzi testy, a wtedy nieudana zmiana nazwy pliku zatrzymuje start na stałe zamiast go ponawiać (P1 mapy). Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Asercje na pełnej treści błędu i test nieudanej zmiany nazwy z oczekiwanym ponowieniem startu.
- **Decision**: FIXED (auto: kod)

### F6 — Dane testu uszkodzonej listy przechodzą także bez kontroli, które mają sprawdzać

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_parameter_store.py:662, 669 (kod R/parameter_store.py:222, 241, 247)
- **Detail**: Test ma chronić start przed uszkodzoną listą. Bez kontroli „to nie jest lista” tekst daje ten sam wynik, a liczba zatrzymuje start. Bez kontroli typu strefy liczba daje ten sam wynik, a lista w tym polu zatrzymuje start. Uszkodzona nazwa odłożonego pliku nie ma testu wcale. Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Dopisać do danych testu liczbę zamiast listy, listę jako strefę i liczbę jako nazwę odłożonego pliku.
- **Decision**: FIXED (auto: kod)

### F7 — Wyjątek w słuchaczu zmian pomija zapis pliku

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/parameter_store.py:203-205
- **Detail**: Stan w pamięci jest już zmieniony, gdy rejestr woła słuchaczy, a zapis następuje po nich. Wyjątek słuchacza przerywa metodę przed zapisem, więc zmiana działa do restartu i potem znika. Dziś jedyny słuchacz ustawia zegar cyklu i realnego wyjątku w nim nie widać. Faza 6 liczy zgłoszenia po każdej zmianie rejestru, więc może dodać następnego. Odtworzone z podstawionym słuchaczem. Klasa: wlasciciel (dwie uprawnione opcje o różnym skutku dla administratora).
- **Fix A ⭐ Recommended**: Wyjątek każdego słuchacza trafia do logu, pozostali słuchacze są wołani, a plik zapisuje się zawsze.
  - Strength: Tak robi HA w tym samym układzie (`helpers/update_coordinator.py:235-245`). Zmiana odstępu cyklu działa, nawet gdy zawiedzie zgłoszenie w Naprawach.
  - Tradeoff: Formularz kończy się powodzeniem, a błąd widać tylko w logu.
  - Confidence: HIGH — sprawdzone na kopii.
  - Blind spot: Słuchacz zgłoszeń z fazy 6 jeszcze nie istnieje.
- **Fix B**: Plik zapisuje się zawsze, a wyjątek trafia do wywołującego.
  - Strength: Błąd programu widać od razu.
  - Tradeoff: Formularz pokazuje błąd, choć zapis się udał, a dalsi słuchacze są pominięci.
  - Confidence: HIGH — sprawdzone na kopii.
  - Blind spot: Jak w Fix A.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Zapis udany”)

### F8 — Dobry plik rejestru wgrany przy działającym HA jest odkładany jako uszkodzony

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/parameter_store.py:273-281
- **Detail**: HA robi listę plików `.storage` raz, przy starcie, i dla pliku spoza niej oddaje „brak” bez czytania dysku (`helpers/storage.py`, `_StoreManager.async_fetch`). Integracja sprawdza dysk osobno, widzi plik i uznaje go za zły. Administrator, który przy działającym HA wgrał kopię rejestru z granicą 24,0 °C i dopiero potem dodał integrację, dostaje domyślne 26,5 °C. Plik nie ginie, zostaje pod nazwą `.corrupt`, a znacznik odtworzenia jest ustawiony. Odtworzone w kontenerze. Klasa: wlasciciel, bo są dwie uprawnione opcje.
- **Fix**: Przyjąć świadomie: pliki `.storage` wgrywa się przy zatrzymanym HA, a dane da się odzyskać.
- **Decision**: ACCEPTED (właściciel, 2026-12-23: „Nie obsługiwać”)

### F9 — Przypadek „prawda zamiast liczby” w teście odczytu pliku sprawdza przedział, a nie typ

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_parameter_store.py:373
- **Detail**: `True` liczy się jak 1, a minimalny puls dopuszcza od 5 do 60, więc pozycję odrzuca przedział. Po usunięciu kontroli typu test nadal przechodzi (N2). Tę samą funkcję pilnuje `tests/test_parameters.py`, więc ryzyko jest małe. Klasa: kod.
- **Fix**: Użyć limitu zmian zaworu, którego przedział od 1 do 6 zawiera 1.
- **Decision**: FIXED (auto: kod)

### F10 — Żaden test nie pilnuje, że wyładowanie czeka na wszystkie zapisy, a nie tylko na pierwszy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Origin**: delta
- **Location**: tests/test_parameter_store.py (kod R/parameter_store.py:218-225)
- **Detail**: Po zamianie pętli na czekanie na jeden zapis wszystkie testy przechodziły, a przy dwóch zmianach pod rząd i wolnym dysku wracała utrata zmiany z F1. Kod był poprawny.
- **Fix**: Test z dwoma zapisami puszczanymi osobno: druga zmiana przed wyładowaniem i w jego trakcie.
- **Decision**: FIXED (w zakresie decyzji właściciela do F1: „na wszystkie trwające zapisy”)

### F11 — Po przerwanym pierwszym starcie usunięcie wpisu czekało na zapis najwyżej 10 s

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Origin**: delta
- **Location**: R/parameter_store.py:191
- **Detail**: HA nie woła wyładowania dla wpisu, który nie wystartował, i sam czeka na jego zadania 10 s (`config_entries.py`, `_async_process_on_unload`). Dłuższy zapis odtwarzał plik po usunięciu wpisu.
- **Fix**: Anulowany start czeka na trwające zapisy, zanim się zakończy.
- **Decision**: FIXED (w zakresie decyzji właściciela do F1: „usunięcie wpisu czeka na wszystkie trwające zapisy”)

### F12 — Opis nie mówił, że na dysku bez twardych dowiązań ostrzeżenie nadal ginie po nieudanym zapisie

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: R/parameter_store.py:296, plan.md, faza 3, „Magazyn rejestru”
- **Detail**: Tam plik zmienia nazwę jak przed poprawką F2, więc następny start widzi brak pliku. Komentarz i plan obiecywały ponowne zgłoszenie bez tego wyjątku.
- **Fix**: Dopisać wyjątek w komentarzu i w planie. Zachowanie wynika z decyzji do F2 („gdzie dowiązań nie ma, zmiana nazwy jak dziś”).
- **Decision**: FIXED (tylko opis)

## Świadome decyzje

- **F8 — Dobry plik rejestru wgrany przy działającym HA jest odkładany jako uszkodzony** · ACCEPTED · Why: właściciel wybrał „Nie obsługiwać” (2026-12-23): przypadek wymaga ręcznego wgrania pliku w złej chwili, przy zatrzymanym HA wgranie działa, a dane da się odzyskać z odłożonego pliku · Evidence: HA czyta listę plików tylko przy starcie (`homeassistant/helpers/storage.py:159-162, 262-265`; szukanie `_files` w tym pliku nie daje innego miejsca zapisu) i dla pliku spoza niej oddaje „nie istnieje” (`:203-205`); treść zostaje pod nazwą `.corrupt` (`custom_components/predictive_regulator/parameter_store.py:289-300`, test_file_with_no_registry_is_set_aside_and_reported_until_approved) · Valid while: ręczne przenoszenie ustawień między instalacjami nie jest zwykłą czynnością, a HA czyta listę plików `.storage` tylko przy starcie

## Zastosowane automatycznie

Klasę potwierdził świeży agent. Zmienił się tylko `tests/test_parameter_store.py`, kod produkcyjny nie. Każdy nowy test przechodzi na kodzie fazy i pada na mutacji, której wcześniejsze testy nie wykrywały. Po poprawkach (drzewo 06dd9a8282142df7eec020835ab67b124d6c0cbd): lint, format i typy zielone, testy obszaru 301 zielonych, hassfest 0 błędnych integracji.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F3 — nowe uszkodzenie zostawia na liście wcześniejsze | kod | `parameter_store.py:291` | brak testu → nowy test | test_new_damage_keeps_the_other_positions_of_the_list: pada na gubieniu starych wpisów | usuń ten test |
| F4 — stara wartość i stary zakres w historii pliku | kod | `schema.py`, `stored_registry` | brak testu → nowy test | test_history_in_the_file_keeps_what_a_change_replaced: pada na pustej starej wartości i na pustym starym zakresie | usuń ten test i import `Bounds` |
| F5 — treść błędów startu i ponowienie, gdy pliku nie da się odłożyć | kod | `parameter_store.py:311-329` | sam klucz tekstu → pełna treść; nowy test | test_file_of_a_newer_version_stops_the_start_and_stays, test_damaged_file_that_cannot_be_set_aside_makes_home_assistant_retry: padają na złej nazwie zmiennej, zamianie wersji i pominięciu błędu dysku | usuń asercję `reason` i nowy test |
| F6 — dane uszkodzonej listy | kod | `parameter_store.py:222, 241, 247` | tekst i liczba jako strefa → także liczba zamiast listy i lista jako strefa; nowy test nazwy pliku | test_damaged_list_of_damaged_positions_does_not_stop_the_start[number], [list-as-the-zone], test_damaged_name_of_a_replaced_file_is_no_report: każdy pada na usunięciu swojej kontroli | usuń dwa przypadki i nowy test |
| F9 — prawda zamiast liczby | kod | `parameters.py:138` | `min_pulse` → `valve_changes_per_hour` | test_damaged_position_acts_as_missing_and_goes_to_the_list[bool]: pada na usunięciu kontroli typu | przywróć `min_pulse` |

## Zastosowane po decyzjach właściciela

Numery linii dotyczą kodu po poprawkach.

| Uwaga | Poprawka | Test |
|---|---|---|
| F1 | R/parameter_store.py:192-225: zapis jako osobne zadanie osłonięte przed anulowaniem i czekanie na wszystkie zapisy; R/__init__.py, `async_unload_entry`: czeka przed wyładowaniem | test_change_survives_a_reload_during_its_write, test_removal_during_a_write_leaves_no_file, test_abandoned_change_that_waits_for_another_write_is_saved, test_removal_after_an_abandoned_first_start_leaves_no_file: czerwone przed, zielone po |
| F2 | R/parameter_store.py:62, 296-309: twarde dowiązanie zamiast zmiany nazwy, zmiana nazwy tylko przy błędzie „brak dowiązań”; plan, faza 3, „Magazyn rejestru”. ADR 0003 bez zmian: punkt 14 pozostaje prawdziwy | test_damaged_file_is_reported_again_until_a_new_one_is_written, test_damaged_file_stays_in_place_when_the_disk_refuses_its_second_name: czerwone przed, zielone po; test_damaged_file_is_renamed_where_the_file_system_has_no_hard_links: zielony przed i po, pada na usunięciu wariantu zapasowego |
| F7 | R/parameter_store.py:246-250: wyjątek słuchacza do logu, potem zapis | test_failure_of_a_listener_stops_neither_the_write_nor_the_others: czerwony przed, zielony po |
| F10 | tylko testy | test_reload_waits_for_every_write_however_long_it_takes: zielony na kodzie, pada na czekaniu na jeden zapis i na usunięciu czekania |
| F11 | R/parameter_store.py, `async_save`: przy anulowanym starcie wpisu czeka na zapisy i ponawia anulowanie | test_removal_after_an_abandoned_first_start_leaves_no_file ze skróconym limitem HA: czerwony przed, zielony po |
| F12 | komentarz `_set_aside` i zdanie planu | bez testu, zmiana opisu |

Przegląd delty (baza: drzewo 7e18bfaebb9dd7c920fe3a011103c0a016da96ea) zrobił świeży agent, który nie pisał poprawek. Zgłosił F10–F12, a potem potwierdził ich zamknięcie i nie miał nowych uwag. Końcowy stan: lint, format i typy zielone, testy obszaru 315 zielonych, pełny pytest 717 zielonych, hassfest 0 błędnych integracji, drzewo f001a22021f94a64989d76e66ee9b3c01de9634c. Niesprawdzone: prawdziwy system plików bez twardych dowiązań, prawdziwe zerwanie połączenia HTTP, zapis rzeczywiście dłuższy niż 10 s i dwukrotne anulowanie tego samego startu (zostaje wtedy limit 10 s z HA).

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N9 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F2, F3 |
| N5 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F1, F4 |
| N6 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: niezacommitowane zmiany (w drzewie: `custom_components/predictive_regulator/__init__.py:213`, `custom_components/predictive_regulator/parameter_store.py:170`; `tests/test_parameter_store.py:914` test_zone_without_a_circuit_keeps_its_values; `tests/test_parameter_store.py:846` test_zone_removed_while_not_loaded_loses_its_values_at_the_next_start) |
| N2 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: niezacommitowane zmiany (w drzewie: `custom_components/predictive_regulator/registry.py:925` wołane z `custom_components/predictive_regulator/parameter_store.py:279`; `tests/test_parameter_store.py:394` test_damaged_position_acts_as_missing_and_goes_to_the_list; `tests/test_parameter_store.py:421` test_stored_numbers_at_the_limits_are_read_and_nothing_is_written; `tests/test_parameter_store.py:560` test_damaged_home_value_leaving_zones_out_of_range_blocks_nothing_else) |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| E1 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F1 | klasy danych N1 |
| E6 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F4 | klasy danych N5 |
| E8 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F2 | brak dowodu: niezacommitowane zmiany (w drzewie: brak pliku: `tests/test_parameter_store.py:232`; zły JSON: `tests/test_parameter_store.py:773`; JSON o złej budowie, także bez sekcji domu albo stref: `tests/test_parameter_store.py:721`; jedna zła pozycja obok dobrych: `tests/test_parameter_store.py:394`; strefa uszkodzona w całości: `tests/test_parameter_store.py:505`; plik z nowszej wersji: `tests/test_parameter_store.py:790`) |
| E9 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: uwaga F1 | klasy danych N6 |
| E10 | faza 3 | 4d24e9f22e6c11d2146f44dcc87b83e6ca399af7 | brak dowodu: niezacommitowane zmiany (w drzewie: `tests/test_init.py:332` test_new_interval_replaces_the_timer_at_once) | brak dowodu: niezacommitowane zmiany (w drzewie: najmniejszy odstęp: `tests/test_init.py:332`; największy odstęp i zmiana dwa razy z rzędu: `tests/test_init.py:356`; zmiana innego parametru: `tests/test_init.py:377`; wyładowanie po zmianie: `tests/test_init.py:416`) |
