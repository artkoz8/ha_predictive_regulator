<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Podmienialne źródła wejść

- **Plan**: context/changes/input-sources/plan.md
- **Scope**: Phase 3 of 5
- **Range**: 99461c423be18f5d9c2aa0d5f18217339f1237c6..99461c423be18f5d9c2aa0d5f18217339f1237c6 + zmiany niezacommitowane (drzewo przed poprawkami przeglądu e2c0241fc35b233b4335f57727adfb6767307bbc)
- **Date**: 2026-12-25
- **Verdict**: APPROVED (po poprawkach F1, F5 i F6; przed nimi NEEDS ATTENTION)
- **Findings**: 0 critical 4 warnings 9 observations (w tym F13 z przeglądu poprawek; żadna nie jest otwarta)
- **Przebiegi**: A: poprawnosc, testy, reguly · B: wspolbieznosc, cykl-zycia, bledy · niezmienniki: N22, N23, N19, N25
- **Przeniesione do przeglądu całości**: bezpieczenstwo
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0002 (repo, śledzona), docs/adr/0001, 0003 i 0004 (repo, śledzone, 0003 we fragmentach), /Users/artkoz8/Projects/HA/CLAUDE.md, /Users/artkoz8/.claude/CLAUDE.md i /Users/artkoz8/.claude/rules/testy.md (poza repo)
- **Zasady fazy niesprawdzone**: —
- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii w uwagach F1–F12 i w tabeli „Zastosowane automatycznie” dotyczą drzewa po poprawkach przeglądu, sprzed poprawek po decyzjach właściciela. Numery w F13, w „Przeglądzie poprawek” i w tabelach pokrycia dotyczą drzewa po nich.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

Kryteria automatyczne 3.1–3.3 są zielone przed poprawkami przeglądu (791 testów) i po nich (810 testów), a także po poprawkach F1, F5 i F6 (838 testów obszaru, pełny zestaw 1298). Kryterium 3.4 było odhaczone z lukami opisanymi w F2, F3 i F4. Kroki ręczne 3.5–3.9 czekają na testera. Kroków wdrożeniowych plan nie ma i w zmianie nie ma ich śladu.

### Utrata danych: co sprawdzono

| Sytuacja | Wynik |
|---|---|
| Nastawa zmieniona formularzem i akcją, także przy uszkodzonej liście i przy otwartym drugim formularzu | listy zostają |
| Parametry zmienione formularzem | listy zostają |
| Zmiana nazwy albo obiegu strefy, nazwy obiegu, pomieszczenia, encji czujnika | listy zostają |
| Start, przeładowanie, migracja korekty, odświeżenie tytułów sprzężeń, wyłączenie i włączenie wpisu | listy zostają |
| Uszkodzone dane, 19 wariantów na czterech listach | wpis się ładuje, każda lista ma zgłoszenie, formularz ostrzega przy otwarciu |
| Ta sama lista zmieniona w innym oknie, gdy formularz jest otwarty | przed poprawką zmiana przepadała bez śladu (F1); po poprawce zostaje, jeżeli administrator nie ruszył listy w tym formularzu |

### Odstępstwa zgłoszone przez wykonawcę

| Odstępstwo | Ocena |
|---|---|
| Dwa teksty na listę, przyczyny wymienione razem | mieści się w planie; dwie uwagi do treści: F6 i F7 |
| Czujnik należy do pomieszczenia także wtedy, gdy pomieszczenie jest poza modelem | zgodne z planem („liczą się wszystkie zapisane pomieszczenia”) i ADR 0004, ma testy |
| Formularz pomieszczenia odmawia czujnika z listy, także już posiadanego | zgodne z literą planu, ale planu w tym miejscu nie da się czytać tylko jednoznacznie: F5 |
| Pusta lista nie jest zapisywana | zgodne z planem („brak klucza listy to pusta lista”) i ADR 0004, ma testy |
| Nowe powody wykluczenia i rodzaje `circuit`, `home` | wymagają ich wskazówki planu, zgodne z ADR 0002 pkt 6 |

## Findings

### F1 — Formularz otwarty wcześniej po cichu kasuje listę zapisaną w międzyczasie

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/config_flow.py:499 (listy domu), :826 (obieg), :877 (strefa), wspólny odczyt :384-419
- **Detail**: Formularz zapisuje całą listę tak, jak pokazał ją przy otwarciu, i nie sprawdza, czy ktoś ją w tym czasie zmienił (`create_options(self, home_sources_options(options, lists))`). Pusta lista przychodzi z panelu jako brak klucza, więc „nie ruszałem” wygląda jak „wyczyść”. Dwie próby w kontenerze. Pierwsza: dwa otwarte formularze źródeł domu, w drugim zapisano czujnik nasłonecznienia, potem w pierwszym samą temperaturę zewnętrzną, i lista nasłonecznienia zniknęła. Druga: dwa formularze tej samej strefy, w drugim zapisano dwa czujniki podłogi, w pierwszym zmieniono tylko nazwę, i cała lista podłogi zniknęła. Nie ma błędu ani zgłoszenia w Naprawach. Formularz parametrów chroni przed takim cofnięciem (R/config_flow.py `_edits`), a pozostałe formularze pozycji (obieg strefy, urządzenia pomieszczenia) mają zastane „ostatni zapis wygrywa”. Zapisanej decyzji w tej sprawie nie ma (przeszukano `context/` z archiwum i `docs/`). Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Formularz pamięta, co pokazał, a pole, którego administrator nie zmienił, zostawia listę zapisaną teraz.
  - Strength: ten sam sposób co w formularzu parametrów, usuwa cichą utratę listy.
  - Tradeoff: nowy stan w trzech formularzach i trzy testy; gdy obie osoby zmienią tę samą listę, nadal wygrywa ostatni zapis.
  - Confidence: MED — wzorzec istnieje w tym samym pliku, kodu poprawki nie napisano.
  - Blind spot: zachowanie po odmowie zapisu z innego powodu wymaga osobnego przypadku testowego.
- **Fix B**: Zostawić i zapisać jako przyjęte ryzyko.
  - Strength: bez nowego kodu, spójne z pozostałymi formularzami pozycji.
  - Tradeoff: utrata listy zostaje niewidoczna.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: nie wiadomo, ile osób konfiguruje instalację.
- **Decision**: FIXED (Fix A, właściciel 2026-12-25, pytania.md P19: „chronić listę, której administrator nie ruszył”). `_read_list` w R/config_flow.py:409 porównuje przysłaną listę z pokazaną, a nietkniętą zostawia taką, jaka jest teraz zapisana. Działa w formularzu strefy, obiegu i źródeł domu

### F2 — Żaden test nie zmieniał kolejności istniejącej listy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_subentry_flows.py:2677, tests/test_options_flow.py:552
- **Detail**: Kryterium K1 mówi „ustawia i zmienia kolejność źródeł”. Testy zapisywały kolejność tylko przy tworzeniu listy. Błędna wersja, w której zapisana lista zachowuje starą kolejność, przechodziła wszystkie testy. Kod działał poprawnie.
- **Fix**: Testy: zapis dwóch czujników, ponowne otwarcie, zapis w odwrotnej kolejności, sprawdzenie danych i modelu dla strefy, obiegu i domu.
- **Decision**: FIXED (auto: kod)

### F3 — Formularz pomieszczenia nie miał testu dla listy, którą model chwilowo pomija

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:1001-1008, tests/test_subentry_flows.py:2914
- **Detail**: Plan każe liczyć wszystkie zapisane listy, także stref chwilowo wykluczonych. Dwie błędne wersje formularza (listy tylko stref z modelu, rodzaje czujników tylko z modelu) przechodziły wszystkie testy. Skutek takiej regresji: czujnik podłogi strefy bez obiegu daje się dodać do pomieszczenia, a po naprawie strefy ma dwie role. Kod działał poprawnie.
- **Fix**: Test z dwoma przypadkami: strefa bez obiegu i czujnik z wyłączoną encją.
- **Decision**: FIXED (auto: kod)

### F4 — Zapisane dane z dwiema rolami czujnika nie miały testu w formularzu listy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/installation.py:479, R/config_flow.py:379, tests/test_subentry_flows.py:2939
- **Detail**: Mapa planu wymienia dla reguły jednej roli (N19) klasę „zapisane dane z dwiema rolami”. Sprawdzał ją tylko test modelu. Wersja formularza, która przepuszcza czujnik pomieszczenia już stojący na liście, przechodziła wszystkie testy. Kod działał poprawnie. Druga połowa tej luki, formularz pomieszczenia, jest w F5.
- **Fix**: Test: ponowny zapis obiegu daje błąd „czujnik należy do pomieszczenia”, a po zdjęciu z listy zapisują się obieg i pomieszczenie.
- **Decision**: FIXED (auto: kod)

### F5 — Formularz pomieszczenia odmawia zapisu także wtedy, gdy czujnik z listy już do niego należy

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: R/config_flow.py:1007
- **Detail**: Gdy zapisane dane dają czujnikowi dwie role, model zostawia go pomieszczeniu, a z listy go pomija. Formularz tego pomieszczenia odmawia mimo to każdego zapisu, nawet samej zmiany nazwy, i każe najpierw zdjąć czujnik z listy. Plan ma dwa zdania, z których wynikają różne odpowiedzi: „liczą się wszystkie zapisane listy” (wiersz 419) i „wygrywa pomieszczenie” (wiersz 405). Przez formularze nie da się takiego stanu zapisać, powstaje tylko z danych zapisanych z ich pominięciem. Zachowania nie pilnuje żaden test. Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Zostawić odmowę i dodać test, który ją przypina.
- **Fix B**: Przepuścić czujnik, który pomieszczenie już ma, i dodać test.
- **Decision**: FIXED (Fix A, właściciel 2026-12-25, pytania.md P20). Odmowa zostaje, przypina ją test_room_with_a_sensor_that_is_also_on_a_list_cannot_even_be_renamed (tests/test_subentry_flows.py:3275)

### F6 — Zgłoszenie o liście radzi krok, który nie pomaga przy wyłączonej encji

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/translations/en.json:670, 678, 686, 694
- **Detail**: Tekst mówi: otwórz formularz, sprawdź listę, zapisz. Gdy encja czujnika jest wyłączona, usunięta albo ma inną klasę, formularz otwiera się bez błędu, zapis się udaje, a zgłoszenie zostaje. Pomaga naprawa zgłoszenia samego czujnika albo zdjęcie go z listy. Sąsiedni tekst o pomieszczeniu mówi o tym wprost. Pierwsza propozycja treści została odrzucona w kontroli klasy, bo ukrywała zdjęcie czujnika z listy. Klasa: wlasciciel.
- **Fix A ⭐ Recommended**: Dopisać „Fix the repair issue of each sensor that has one of its own, or take the sensor off the list.” i test tekstów.
- **Fix B**: Zostawić tekst bez zmian.
- **Decision**: FIXED (Fix A, właściciel 2026-12-25, pytania.md P20). Zdanie jest w czterech tekstach R/translations/en.json, pilnuje go test_issue_of_a_skipped_sensor_advises_a_step_that_helps (tests/test_package.py:476)

### F7 — Zgłoszenie o liście obiecywało działające źródła także wtedy, gdy nie zostało żadne

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/translations/en.json:670-698 (osiem tekstów), tests/test_package.py:464
- **Detail**: Teksty mówiły „The rest of the list works.” albo „The regulator works with the other sources.”, także przy liście z jednym czujnikiem i przy liście, której nie da się odczytać. Wejście nie ma wtedy żadnego źródła.
- **Fix**: „The regulator uses only the sources that are left, if any.” we wszystkich ośmiu tekstach.
- **Decision**: FIXED (auto: kod)

### F8 — Zapis parametrów i nastawa przy zmienianych listach nie miały testu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:529, :687, tests/test_options_flow.py:631, :650
- **Detail**: Formularz parametrów to trzeci zapis opcji wpisu, którego mapa planu nie wymienia. Wersja, która zostawia w opcjach samą nastawę, przechodziła wszystkie testy, a kasowałaby obie listy domu. Tak samo nie było testu nastawy przy liście zapisanej w trakcie otwartego formularza. Kod działał poprawnie.
- **Fix**: Dwa testy z listami w opcjach.
- **Decision**: FIXED (auto: kod)

### F9 — Nieczytelna lista domu nie miała testu formularza

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:416, R/installation.py:504, tests/test_options_flow.py:673, tests/test_subentry_flows.py:2971
- **Detail**: ADR 0002 pkt 6 wymaga błędu już przy otwarciu. Dla list domu nikt tego nie sprawdzał, tak samo jak zapisu innych formularzy obok uszkodzonej listy. Kod działał poprawnie.
- **Fix**: Test otwarcia i zapisu formularza domu z dwiema uszkodzonymi listami oraz test zapisu strefy i pomieszczenia obok uszkodzonej listy.
- **Decision**: FIXED (auto: kod)

### F10 — Pomijanie czujnika złego rodzaju przy liczeniu ról nie miało testu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/installation.py:507, tests/test_subentry_flows.py:2987
- **Detail**: Czujnik temperatury błędnie zapisany na liście nasłonecznienia nie ma tam roli, więc wolno go dać na listę podłogi. Usunięcie tego warunku nie psuło żadnego testu. Kod działał poprawnie.
- **Fix**: Test formularza strefy z takim czujnikiem.
- **Decision**: FIXED (auto: kod)

### F11 — Nikt nie pilnował, czy tekst o niepasującej encji wymienia nowy rodzaj czujnika

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/translations/en.json:139, :662, tests/test_package.py:475
- **Detail**: Plan wymaga, żeby błąd i zgłoszenie wymieniały klasę nasłonecznienia. Teksty ją mają, ale jej usunięcie nie psuło żadnego testu.
- **Fix**: Test, że oba teksty wymieniają klasę każdego rodzaju czujnika.
- **Decision**: FIXED (auto: kod)

### F12 — Pomijanie edytowanej pozycji przy sprawdzaniu ról dziś niczego nie zmienia

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: R/config_flow.py:361, :373, :391, :491
- **Detail**: Formularz listy przy sprawdzaniu ról pomija edytowaną strefę albo obieg, a formularz domu podaje puste opcje. Reguła odmawia tylko czujnika z listy innej wielkości, a edytowana pozycja ma jedną listę tej samej wielkości, więc wynik jest taki sam bez tych dwóch parametrów (dwie mutacje równoważne). Plan pisze jednak „bez edytowanej pozycji”, a sąsiednie formularze mają ten sam wzorzec. Klasa: wlasciciel (preferencja, nie reguła).
- **Fix A ⭐ Recommended**: Zostawić.
- **Fix B**: Usunąć oba parametry.
- **Decision**: ACCEPTED (Fix A, właściciel 2026-12-25, pytania.md P20: zostawić). Oba parametry zostają świadomie, kod bez zmian

### F13 — Testy nie pilnują drugiego zapisu po odmowie, gdy lista zmienia się obok niej

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:883 (obieg), :943 (strefa), :544 (dom), :456 (`return _ListField(…, now)`); tests/test_subentry_flows.py:3232, :3254, tests/test_options_flow.py:913
- **Detail**: Uwaga z przeglądu poprawek, dotyczy testów F1. Kod działa poprawnie. Po odmowie formularz zapamiętuje na nowo, z czym porówna następny zapis (`self._shown_list = floor.shown`). Dwie proste błędne wersje przechodzą wszystkie testy. Pierwsza nie odświeża tej podstawy: drugie okno zapisuje czujnik, pierwsze dostaje odmowę z powodu nazwy i pokazuje ten czujnik, administrator go zdejmuje, a zapis po cichu go zostawia. Druga bierze za podstawę wpis administratora: administrator zmienia listę i dostaje odmowę, drugie okno zapisuje inną listę, a ponowny zapis pierwszego po cichu gubi jego zmianę. Klasa: kod (tylko testy, jedna odpowiedź), potwierdzona przez świeżego agenta na drzewie 0f4f3124, z warunkiem, że test wyczyszczonej listy zaczyna od pustej listy.
- **Fix**: Dwa testy dla strefy i obiegu oraz dwa dla domu: lista wyczyszczona po odmowie jest pusta, a lista zmieniona przed odmową wygrywa z zapisem drugiego okna zrobionym po odmowie. Takie próby na kopii są zielone na kodzie i czerwone na swojej błędnej wersji.
- **Decision**: FIXED (auto: kod)

## Zastosowane automatycznie

Klasę każdej uwagi potwierdził świeży agent na drzewie e2c0241f, a dla F13 kontrola klasy była na drzewie 0f4f3124. Testy były sprawdzone na kopii: każdy pada na podanej błędnej wersji kodu.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F2 — kolejność istniejącej listy | kod | `R/config_flow.py:404-413`, `R/installation.py:438-442` | tests/test_subentry_flows.py i tests/test_options_flow.py: dwa nowe testy | test_choosing_the_sensors_again_changes_the_order_of_a_list, …_of_the_lists: czerwone przy zachowanej starej kolejności, zielone na kodzie | usuń oba testy |
| F3 — lista pominięta przez model | kod | `R/config_flow.py:1001-1008`, plan.md:419 | tests/test_subentry_flows.py: nowy test, dwa przypadki | test_sensor_of_a_list_the_model_leaves_out_is_refused_in_a_room: czerwony na obu mutacjach | usuń test |
| F4 — dwie role w formularzu listy | kod | `R/installation.py:479`, plan.md:405 | tests/test_subentry_flows.py: nowy test | test_list_holding_a_sensor_of_a_room_is_saved_only_without_it: czerwony, gdy lista przepuszcza posiadany czujnik | usuń test |
| F7 — „reszta listy działa” | kod | `R/issues.py` `_issue_key`, `R/translations/en.json:670-698` | en.json: osiem zdań zamienionych na „The regulator uses only the sources that are left, if any.” | test_issue_of_a_source_list_does_not_claim_that_a_source_is_left: 8 czerwonych przed, zielone po | przywróć „The rest of the list works.” (cztery teksty z nazwą) i „The regulator works with the other sources.” (cztery `_removed`), usuń test |
| F8 — parametry i nastawa obok list | kod | `R/config_flow.py:529`, `:687` | tests/test_options_flow.py: dwa nowe testy | test_parameter_form_keeps_the_lists_of_the_home, test_lists_stored_while_the_setpoint_form_is_open_are_kept: czerwone, gdy zapis zostawia samą nastawę | usuń oba testy |
| F9 — nieczytelna lista domu | kod | `R/config_flow.py:416`, `R/installation.py:504`, docs/adr/0002 pkt 6 | tests/test_options_flow.py i tests/test_subentry_flows.py: dwa nowe testy | test_unreadable_lists_of_the_home_are_said_on_opening, test_damaged_list_of_the_home_does_not_block_the_other_forms: czerwone na swoich mutacjach | usuń oba testy |
| F10 — czujnik złego rodzaju | kod | `R/installation.py:507` | tests/test_subentry_flows.py: nowy test | test_sensor_on_a_list_that_cannot_take_it_is_free_for_another: czerwony bez warunku | usuń test |
| F11 — klasa w tekście | kod | plan.md:393, `R/translations/en.json:139`, `:662` | tests/test_package.py: nowy test | test_texts_of_an_entity_that_does_not_fit_name_the_class_of_every_sensor: czerwony po usunięciu klasy z każdego z tekstów | usuń test i import `DEVICE_ENTITIES` |
| F13 — drugi zapis po odmowie | kod | `R/config_flow.py:456`, `:544`, `:883`, `:943` | tests/test_subentry_flows.py i tests/test_options_flow.py: cztery nowe testy, dla strefy i obiegu w dwóch przypadkach | test_list_emptied_after_a_refusal_stays_empty, test_list_of_the_home_emptied_after_a_refusal_stays_empty: czerwone bez odświeżenia podstawy po odmowie, w każdym z trzech formularzy osobno; test_list_changed_before_a_refusal_is_stored_over_a_later_window, test_list_of_the_home_changed_before_a_refusal_is_stored_over_a_later_window: czerwone przy podstawie równej wpisowi; zielone na kodzie | usuń cztery testy |

Żadna z tych poprawek nie zmienia działania kodu ani nie dodaje mechanizmu, więc przeglądu delty nie było.

## Przegląd poprawek po decyzjach właściciela

- **Data**: 2026-12-25
- **Zakres**: wyłącznie poprawki F1, F5 i F6 oraz pozostawienie F12, na drzewie 0f4f3124265c67700fc8ebee93f2b4ca38647bd5 (kod i testy niezacommitowane). Drzewo sprzed poprawek nie jest zapisane, więc poprawki odczytano z `git diff HEAD` według treści uwag
- **Nowe uwagi**: blokujące 0, ważne 0, drobne 1 (F13)
- **Recenzent**: świeży agent, który nie pisał poprawek; bez dodatkowego agenta

F1 działa we wszystkich trzech formularzach. Sprawdzono w kodzie, testami z repo i dodatkowymi próbami na kopii (31 zielonych). Próby z listą uszkodzoną i z zajętym czujnikiem objęły strefę i obieg, dom używa tej samej funkcji:

| Sytuacja | Wynik |
|---|---|
| Lista nietknięta, a w drugim oknie zapisana inna | zostaje zapisana w drugim oknie; w formularzu domu każda z dwóch list osobno |
| Lista wyczyszczona świadomie, także po odmowie | jest pusta |
| Obie osoby zmieniły tę samą listę, także po odmowie | wygrywa ostatni zapis |
| Odmowa z powodu nazwy albo drugiej listy | nietknięta lista pokazuje stan bieżący, zmieniona zostaje z wpisem administratora. Panel po odmowie buduje formularz od nowa z podpowiedzi (`_processStep` w paczce frontendu w obrazie 2026.12.2), więc widać to, co porówna następny zapis |
| Nowa strefa i nowy obieg, odmowa i ponowny zapis | zapisuje się wybrana lista |
| Lista uszkodzona przy otwarciu, naprawiona w drugim oknie | zostaje naprawiona; bez zmiany obok zapis usuwa uszkodzenie, jak dotąd |
| Lista uszkodzona, gdy formularz był otwarty | odmowa z komunikatem przy polu |
| Lista z drugiego okna z usuniętym czujnikiem | pierwszy zapis nazwy odrzucony z komunikatem, wpisana nazwa, obieg i pozostałe czujniki zostają, drugi zapis przechodzi |
| Lista z drugiego okna z czujnikiem zajętym przez pomieszczenie | odmowa z powodem, formularz pokazuje tę listę |
| Sprawdzenie ról i zapis | ta sama lista (`saved`, R/config_flow.py:448, :453) |

Ponowne wybranie tej samej listy liczy się jak nietknięcie. To przyjęte ograniczenie.

Opis w R/config_flow.py przy `_ShownList` (ok. 388 i 422-423) mówi o liście „pokazanej”, a po odmowie pamiętana jest lista zapisana; kod jest poprawny, opis do poprawienia przy przeglądzie całości.

Celowe błędy na zwykłej kopii repo, uruchamiane w kontenerze:

| Poprawka | Wykryte przez testy | Niewykryte |
|---|---|---|
| F1 | brak ochrony w ogóle i w każdym z trzech formularzy osobno; pusta lista zawsze jako nietknięta; po odmowie zawsze wpis z okna; sprawdzanie wpisanej listy zamiast zapisywanej; usunięty czujnik z drugiego okna bez komunikatu; brak porównania z zapisaną listą; ochrona domu wyłączona przy jakimkolwiek wpisie w formularzu; kolejność bez znaczenia; zapis wpisanej listy mimo ochrony; zapisana lista wygrywa także nad zmianą | podstawa nieodświeżona po odmowie (trzy formularze) i podstawa równa wpisowi: F13. Porównanie samych dostępnych czujników: z odczytu kodu różni się tylko wtedy, gdy na liście z drugiego okna doszły lub ubyły same martwe pozycje, więc bez uwagi |
| F5 | czujnik już posiadany przechodzi; brak odmowy w ogóle | — |
| F6 | brak zdania w każdym z czterech tekstów osobno | — |

F6: wersje zgłoszeń `_removed` nie mają nowego zdania i go nie potrzebują, bo dotyczą usuniętych czujników i uszkodzonych danych, a te znikają po zapisaniu listy. F12: oba parametry są w kodzie bez zmian (R/config_flow.py:531, :532, :870, :926).

Wyniki w repo: lint, format i typy zielone, testy obszaru 838 zielonych, pełny pytest 1298 zielonych, hassfest 0 błędnych integracji.

Nie sprawdzono: dwóch okien klikanych w prawdziwym panelu, pozycji ręcznych 3.5–3.9 oraz reszty fazy, która nie była w zakresie tego przeglądu.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N22 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany; `R/installation.py:202`, `:445`, `R/__init__.py:206`, `R/config_flow.py:543`, `:581`, `:739`; `tests/test_services.py:306`, `:290`, `tests/test_options_flow.py:613`, `:631`, `:650`, `:694`, `:715` |
| N23 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany (F1 poprawiona i sprawdzona w przeglądzie poprawek); `R/installation.py:236`, `:244`, `R/config_flow.py:409`, `:882`, `:935`; `tests/test_subentry_flows.py:2648` test_renaming_and_moving_an_item_keep_its_list, `:2704` test_taking_every_sensor_off_a_list_empties_it, `:2730` test_sensor_of_a_disabled_entity_stays_on_a_zone_list, `:2753` test_removed_sensor_of_a_list_is_said_when_the_change_form_opens, `:3122` test_list_stored_in_another_window_is_kept_when_another_field_changes, `:3144` test_list_emptied_in_a_window_stays_empty_after_a_change_in_another |
| N19 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: uwaga F3 i F4 |
| N25 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany; część o listach: `R/installation.py:402`, `:418`, `:504`, `:775`; `tests/test_installation_model.py:958`, `:1010`, `tests/test_repairs.py:1105`, `tests/test_subentry_flows.py:2787`, `:2971`, `tests/test_options_flow.py:673` |
| N1 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: nie sprawdzono: limit; klasy danych mają testy (przebieg zgodności z planem) |
| N9 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: nie sprawdzono: limit; klasy danych mają testy (przebieg zgodności z planem) |
| N11 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: nie sprawdzono: limit; klasy danych fazy 3 mają testy (przebieg zgodności z planem) |
| N12 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: nie sprawdzono: limit; klasy danych mają testy (przebieg zgodności z planem) |
| N20 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: nie sprawdzono: limit; klasy danych mają testy (przebieg zgodności z planem) |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| K1 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany (F1 i F2 poprawione i sprawdzone w przeglądzie poprawek); `tests/test_subentry_flows.py:2620` test_zones_and_circuits_keep_their_own_lists_in_the_order_of_choosing, `:2677` test_choosing_the_sensors_again_changes_the_order_of_a_list, `:3122` test_list_stored_in_another_window_is_kept_when_another_field_changes, `tests/test_options_flow.py:552` test_choosing_the_sensors_again_changes_the_order_of_the_lists, `:845` test_list_of_the_home_stored_in_another_window_is_kept, `tests/test_services.py:306` test_action_keeps_the_source_lists_of_the_home; ręczny: pozycje 3.5 i 3.7 nieodhaczone | klasy danych N1, N22, N23 |
| K7 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany; `tests/test_installation_model.py:826` test_every_zone_circuit_and_the_home_have_an_input_with_a_list_of_their_own; ręczny: pozycja 3.6 nieodhaczona | klasy danych N1 |
| K11 | faza 3 | 99461c423be18f5d9c2aa0d5f18217339f1237c6 | brak dowodu: niezacommitowane zmiany; `tests/test_repairs.py:1010` test_removed_sensors_are_reported_at_every_list_that_had_them, `:1028` test_dead_entry_of_a_list_is_reported_by_name_until_taken_off, `:1061` test_dead_entries_of_the_lists_of_the_home_are_reported_by_name; ręczny: pozycja 3.8 nieodhaczona | klasy danych N11 |
