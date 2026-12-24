<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Rejestr parametrów pracy

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: Full plan (6 of 6)
- **Range**: 9ba99763ef962d6615c78b7cd659ffd423aa8605..91ee002eb9076d5d064412d364c528191a6db288
- **Drzewo**: c6871807d3ca33001ba207067abd67000731f982
- **Date**: 2026-12-24
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 7 warnings, 16 observations (w tym F18 z przeglądu delty w pierwszej pętli i F19–F23 z przeglądu delty w drugiej pętli)
- **Pętla poprawek**: iteracja 1 z 3 · stan: `petla-poprawek.md` · otwarte blokujące i ważne: 0 · koniec: —
- **Przebiegi**: A: poprawnosc, testy, reguly · B: wydajnosc, operacje, wspolbieznosc · C: cykl-zycia, bledy, bezpieczenstwo · niezmienniki: N4, N9, N2, N8 · niezmienniki: N1, N10, N11, N6 · pominięte (limit): N5, N3, N7
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0001 (repo, śledzona), docs/adr/0002 (repo, śledzona, częściowo i jako różnica), docs/adr/0003 (repo, śledzona), /Users/artkoz8/.claude/rules/testy.md (osobista, poza repo), /Users/artkoz8/.claude/rules/pisanie-dla-ludzi.md (osobista, poza repo), /Users/artkoz8/.claude/CLAUDE.md (osobista, poza repo), /Users/artkoz8/Projects/HA/CLAUDE.md (nadrzędna, poza repo)
- **Zasady fazy niesprawdzone**: —

- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii w uwagach dotyczą commita 91ee002, czyli kodu sprzed poprawek z triage.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

W kodzie faz 5 i 6 przegląd nie znalazł błędu zapisu, dziedziczenia ani izolacji stref. Jedyny błąd zachowania dotyczy zgłoszeń: zignorowane zgłoszenie o uszkodzonych ustawieniach ukrywa późniejsze, nowe uszkodzenie (F1). Pozostałe ostrzeżenia to luki w testach, brzmienie kryteriów i objętość testów.

Kryteria automatyczne przejęte z fazy 6 dla tego samego drzewa: `docker compose -f docker-compose.yaml run --rm ha-test` (implement p6, 2026-12-24 00:29:16, 1007 testów) i hassfest (00:29:21). Pozycje ręczne 3.5, 4.5–4.8, 5.5–5.7 i 6.4 są odhaczone i mają dowód w `evidence/`. Testy ręczne szły na kodzie przed commitem, a pozycji fazy 4 nie powtórzono po zmianach faz 5 i 6. Pozycja 1.3 (właściciel czyta ADR) jest odhaczona, ale osobnego zapisu nie znaleziono.

Porównanie 21 parametrów tabeli PRD z katalogiem w kodzie: wartość, zakres, rola i granice skrajne bez rozjazdu.

Wcześniejsze świadome decyzje:

- Dobry plik wgrany przy działającym HA jest odkładany jako uszkodzony (faza 3, F8): confirmed. HA nadal czyta listę plików `.storage` tylko przy starcie (`homeassistant/helpers/storage.py:120, 220-223` w obrazie 2026.12.2; szukanie `_files` nie daje innego miejsca zapisu), a zmiana nie dodaje przenoszenia ustawień.
- Formularz otwarty przed uszkodzeniem zatwierdza uszkodzenie, którego nie pokazał (faza 4, F7): confirmed. Rejestr czyta z pliku tylko migracja i start wpisu (`R/__init__.py:283, 309`; szukanie `async_load_registry(` w `R/` nie daje innych wywołań), a pominięta pozycja trafia do historii.
- Ponawiane przeniesienie offsetu mnoży nazwy uszkodzonego pliku (faza 4, F8): confirmed w zakresie repo (brak tagów, commity niewypchnięte). Innych instalacji nie sprawdzano.
- Dwie funkcje formularza domu do zmiany przed formularzem strefy (faza 4, F17): zamknięte w fazie 5.

Odsiane przez ustalenia: zignorowanie zgłoszenia znika po przeładowaniu wpisu (ADR 0002, Konsekwencje); zapis uczony nie ma wywołania produkcyjnego (What We're NOT Doing, S-18); numer wersji ponad zakres JSON blokuje zapis, a formularz pokazuje powodzenie (What We're NOT Doing, nieudany zapis pliku).

## Findings

### F1 — Zignorowane zgłoszenie o uszkodzonych ustawieniach ukrywa późniejsze, nowe uszkodzenie

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/__init__.py:645 (lista uszkodzonych), R/__init__.py:652 (plik odtworzony)
- **Detail**: Oba zgłoszenia mają stały identyfikator bez względu na treść (`f"{ISSUE_PARAMETER_PREFIX}damaged"`). HA trzyma wybór „Ignoruj” przy identyfikatorze i zachowuje go przez restart, bo restart nie wyładowuje wpisu (`homeassistant/helpers/issue_registry.py`, `_async_load` i `async_get_or_create`). Przykład odtworzony przez dwóch recenzentów: administrator ignoruje zgłoszenie o uszkodzonej wilgotności odniesienia. Po restarcie uszkodzona jest też granica bezpieczeństwa domu i zamiast 23,0 °C działa 26,5 °C. Zgłoszenie dostaje nową treść, ale zostaje ukryte. Ślad jest w dzienniku i przy polu formularza. To samo dotyczy drugiego uszkodzonego pliku. ADR 0003 punkt 14 obiecuje, że administrator widzi uszkodzoną wartość w Naprawach, dopóki jej nie zatwierdzi. Restart odtworzono przez zapis i odczyt rejestru zgłoszeń, nie przez prawdziwy restart procesu.
- **Fix A ⭐ Recommended**: Nowe uszkodzenie znalezione przy odczycie pliku kasuje wcześniejsze „Ignoruj”.
  - Strength: nowe uszkodzenie widać zawsze, a świadomie zignorowane stare nie wraca po każdym restarcie.
  - Tradeoff: magazyn musi przekazać do startu wpisu, że ten odczyt coś pominął. Zmienia `parameter_store.py`, `__init__.py`, `tests/test_repairs.py`.
  - Confidence: MED — uproszczona wersja (kasowanie przy każdym starcie) przeszła testy na kopii, tej nikt nie próbował.
  - Blind spot: uszkodzenie znalezione już w migracji offsetu wymaga osobnego przypadku.
- **Fix B**: Zostawić i opisać w ADR 0003, że „Ignoruj” obejmuje też późniejsze uszkodzenia.
  - Strength: bez zmiany kodu.
  - Tradeoff: granica bezpieczeństwa może wrócić do domyślnej bez widocznego zgłoszenia.
  - Confidence: HIGH — tak działa dziś.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, faza 7, krok 3). Zgłoszenie kasuje odczyt pliku, który sam znalazł uszkodzenie, więc przekazywanie znacznika do startu nie było potrzebne. Przyjęte ograniczenia: „Świadome decyzje”

### F2 — Żaden test nie pilnuje, że lista stref zawiera tylko strefy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:331
- **Detail**: Warunek `if item.subentry_type == SUBENTRY_ZONE` jest jedynym źródłem odpowiedzi „która strefa istnieje” dla formularza, zapisu, czyszczenia przy starcie i zgłoszeń. Po jego usunięciu cały zestaw był zielony, bo wpis w teście miał same strefy. Skutek takiego błędu: „Parameters of a zone” pokazuje obiegi i czujniki i zapisuje im parametry. Kod jest poprawny.
- **Fix**: Dodać obieg do testu listy stref.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F3 — Żaden test nie pilnuje, że strefa uszkodzona w całości zakrywa tylko własne ustawienia

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/__init__.py:617
- **Detail**: Zamiana `continue` na `break` i usunięcie warunku `if zone_id in lost` przechodziły cały zestaw. Przykład skutku: „Day” przepadła w całości, a „Night” ma uszkodzony najkrótszy puls. Zgłoszenie wymienia tylko „Day”. Kod jest poprawny.
- **Fix**: Test z utraconą strefą, jej wcześniej uszkodzonym parametrem i uszkodzonym parametrem następnej strefy.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F4 — Żaden test nie pilnuje, że zatwierdzenie w jednej strefie zostawia to samo uszkodzone ustawienie innej strefy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/parameter_store.py:154
- **Detail**: Porównanie `if item.zone_id != zone_id` dało się osłabić dla wpisów z nazwą parametru do „dom albo jakaś strefa”, a testy były zielone. Przykład skutku: „Day” i „Night” mają uszkodzony puls, a zatwierdzenie „Night” zdejmuje też „Day”, której nikt nie widział. Kod jest poprawny.
- **Fix**: Test z tym samym uszkodzonym parametrem w dwóch strefach.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F5 — Żaden test nie pilnuje, że start czyta konfigurację po ostatnim oczekiwaniu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/__init__.py:309-316
- **Detail**: Słuchacz, który przeładowuje wpis po zmianie, powstaje dopiero po budowie modelu, więc zmiana zrobiona w trakcie startu trafia do modelu tylko dzięki kolejności linii. Pilnuje jej sam komentarz „No await from here on”. Przestawienie odczytu nazw albo czyszczenia stref za budowę modelu przechodzi wszystkie testy. Przykład skutku: administrator zmienia nastawę na 22 °C w chwili startu, a regulator pracuje na starej do następnego przeładowania. Kod jest poprawny.
- **Fix**: Jeden test z dwoma przypadkami: zmiana nastawy w czasie odczytu nazw i w czasie czyszczenia stref. Próba na kopii: zielony na kodzie, każdy przypadek pada na swoim przestawieniu.
- **Klasa**: wlasciciel (kontrola klasy odrzuciła `kod`: pierwsza wersja testu obejmowała jedno z dwóch oczekiwań)
- **Decision**: FIXED (faza 7, krok 1): test_setpoint_changed_while_the_entry_starts_reaches_the_model

### F6 — Kryteria planu są ostrzejsze niż zachowanie, które właściciel przyjął

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/changes/parameter-registry/plan.md:42, 44, 45, 46
- **Detail**: Cztery kryteria nie mówią o wyjątkach z późniejszych decyzji. „Wartość uczona nie zmienia się o więcej niż największy krok” (E7): zawężenie zakresu do 60–70 minut przesuwa ją z 80 na 70 przy kroku 5. „Wykluczające się wartości nie zapisują się” (E4): nowy zakres może pogłębić sprzeczność, która już była (P7), a drugie błędne pole dostaje ogólny tekst (P15). „Jedyny wyjątek to plik z nowszej wersji” (E8): błąd dysku też wstrzymuje start, a HA go ponawia. „Każdy zapis ma starą wartość” (E6): wpis o uszkodzeniu jej nie ma. Kto odbierze zmianę po samych kryteriach, uzna przyjęte zachowanie za błąd.
- **Fix**: Dopisać wyjątki do czterech kryteriów w planie.
- **Klasa**: wlasciciel
- **Decision**: FIXED (faza 7, plan): wyjątki dopisane do kryteriów E4, E6, E7 i E8

### F7 — Testy są ponad 2,5 raza większe niż kod, a część powtarza inne

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Pattern Consistency
- **Location**: tests/test_parameter_flow.py, tests/test_parameters.py
- **Detail**: Zmiana dodała 3207 linii kodu Pythona i 8499 linii testów (2,65 raza). Najgorzej wypada formularz strefy: 203 linie kodu i 1481 testów. Powtórzenia, które niczego dodatkowo nie pilnują, mają około 280 linii. Dowód: po ich usunięciu na kopii 83 ręczne celowe błędy dają ten sam wynik, a z 466 losowych żaden nie był wykrywany wyłącznie przez usuwane całe testy. Lista jest w sekcji „Powtórzone testy”. Samo usunięcie powtórzeń nie zejdzie do dwukrotności: brakowałoby jeszcze około 1800 linii, czyli testów, których plan żąda osobno dla domu i dla strefy.
- **Fix A ⭐ Recommended**: Usunąć powtórzenia poza trzema testami formularza strefy, które plan wiąże z fazą 5 (około 218 linii).
  - Strength: mniej testów do utrzymania przy tym samym wykrywaniu błędów.
  - Tradeoff: stosunek spada tylko do około 2,6. Zmienia `tests/test_parameter_flow.py` i `tests/test_parameters.py`.
  - Confidence: HIGH — sprawdzone na kopii dla całych 280 linii.
  - Blind spot: błędy, których nie było wśród prób.
- **Fix B**: Zostawić testy bez zmian.
  - Strength: część powtórzeń wskazuje przyczynę dokładniej niż test zbiorczy.
  - Tradeoff: każda zmiana tekstu albo formularza poprawia kilka testów naraz.
  - Confidence: HIGH.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, faza 7, krok 5): usunięte 12 testów i 2 przypadki, 218 linii

### F8 — Żaden test nie pilnuje, że wartość uczona poza zakresem nie jest zgłaszana jako „doszła do granicy”

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:421
- **Detail**: Zamiana równości na „mniejsze albo równe” przechodziła testy, bo naruszenia zakresu w Naprawach sprawdzano tylko na wartościach administratora. Skutek takiego błędu: 40 minut przy zakresie 15–30 daje dwa zgłoszenia, w tym jedno nieprawdziwe. Kod jest poprawny.
- **Fix**: Wartość uczona w istniejącym teście naruszeń zakresu.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F9 — Formularz strefy nie ma testu zakresu równego domyślnemu albo zakresowi domu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:206, tests/test_parameter_flow.py:1796
- **Detail**: Test formularza sprawdzał oba przypadki tylko dla wartości. Formularz, który pomija taki zakres, przechodził cały zestaw. Skutek takiego błędu: strefa z wpisanym zakresem 60–90 nadal idzie za domem. Kod jest poprawny.
- **Fix**: Istniejący test sprawdza wartość i zakres naraz.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F10 — Tekst z uszkodzonego pliku mógł udawać osobny wpis dziennika

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/registry.py:1024, 1039, 1047, 1160
- **Detail**: Klucz, strefa i uszkodzona wartość szły do dziennika bez oczyszczenia. Wartość ze znakiem nowej linii dawała osobny wiersz wyglądający jak błąd HA. Plik zmienia tylko ktoś z dostępem do `.storage`, dlatego waga jest niska.
- **Fix**: Zapis tekstu z pliku ze znakami specjalnymi w postaci jawnej (`%r`), jak w sąsiednim kodzie migracji.
- **Klasa**: kod
- **Decision**: FIXED (auto: kod)

### F11 — Trzy drobiazgi: test usunięcia wpisu, komentarz i nieużywana jednostka

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: tests/test_repairs.py:903, R/const.py:165, R/__init__.py:481
- **Detail**: Kontrakt fazy 6 żąda testu, że usunięcie wpisu usuwa zgłoszenia o parametrach, a jest tylko test dla pozycji; to samo sprzątanie pilnuje już test wyładowania. Komentarz o końcówce nazw błędów strefy mówi tylko o formularzu domu, a od fazy 5 używa jej też formularz strefy. Tekst jednostki „na godzinę” nie jest dziś używany w żadnym zgłoszeniu.
- **Fix**: Poprawić komentarz. Testu nie dopisywać, jednostki nie usuwać: tabela opisuje jednostki, które formularze piszą inaczej niż katalog.
- **Klasa**: wlasciciel (kontrola klasy odrzuciła `kod`: przy teście i jednostce są dwa uprawnione warianty)
- **Decision**: FIXED (faza 7, krok 1) w części o komentarzu. Test usunięcia wpisu i nieużywana jednostka zostają bez zmian, jak w propozycji naprawy

### F12 — ADR 0003 i roadmapa pomijają kilka przyjętych zachowań

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: docs/adr/0003-rejestr-parametrow-pracy.md:24-39, context/foundation/roadmap.md:291, R/parameter_store.py:369
- **Detail**: ADR nie mówi: że zawężenie zakresu przesuwa wartość uczoną na granicę, także gdy pogłębia starą sprzeczność (P7); że błąd dysku wstrzymuje start, a HA go ponawia; że zmiana formatu pliku wymaga nowej wersji głównej (plik 1.2 HA przepisuje na 1.1 i gubi nowe pole, odtworzone); że na dysku bez twardych dowiązań ostrzeżenie o uszkodzonym pliku ginie po nieudanym zapisie. Decyzje właściciela z przeglądów stoją w ADR pod nagłówkiem „Wybory techniczne”. Roadmapa mówi, że pytanie o liczenie górnej granicy przy innym źródle ciepła jest do rozstrzygnięcia przed S-14, ale przy S-14 ma „Block: no”.
- **Fix**: Dopisać cztery zdania do ADR 0003, oznaczyć punkty rozstrzygnięte przez właściciela, w roadmapie ustawić „Block: yes” i dodać przy S-14 sprawdzenie dowiązań na docelowym sprzęcie.
- **Klasa**: wlasciciel
- **Decision**: FIXED (faza 7, kroki 6 i 7). Pytanie o inne źródło ciepła ma `Block: no`, bo właściciel zdecydował, że nie blokuje uruchomienia; to samo zdanie poprawione w PRD

### F13 — Teksty o uszkodzonych ustawieniach mówią nieprawdę w dwóch przypadkach

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/translations/en.json, `options.error.invalid_stored_value` i `issues.rebuilt_registry`
- **Detail**: Przy uszkodzonej wartości strefy błąd każe „Check the value shown and submit”, a pole jest puste. Zgłoszenie o odtworzonym pliku mówi „every parameter … has its default value”, a po przeniesieniu offsetu −0,5 dom ma −0,5 (odtworzone).
- **Fix**: Osobny tekst dla strefy („puste pole bierze wartość domu”) i opis zdarzenia zamiast stanu („every parameter went back to its default value”).
- **Klasa**: wlasciciel (kilka brzmień)
- **Decision**: FIXED (faza 7, krok 4)

### F14 — Zgłoszenie o granicy każe rozszerzyć zakres, którego formularz nie pozwoli rozszerzyć

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/translations/en.json, `issues.reached_lower` i pokrewne; R/__init__.py:559
- **Detail**: Próg weta wyuczony na 0 °C daje „Only you can widen the range”, a formularz odrzuca −0,1, bo 0 to granica skrajna (odtworzone). Dotyczy 5 z 10 strojonych parametrów i każdego zakresu rozszerzonego do skraju. Dziś nic się nie uczy, więc skutek pojawi się z S-18.
- **Fix**: Osobny tekst, gdy granica zakresu jest granicą skrajną.
- **Klasa**: wlasciciel (osobny tekst teraz albo razem z S-18)
- **Decision**: FIXED (faza 7, krok 4): osobny tekst na granicy skrajnej

### F15 — Zgłoszenie „poza zakresem” dla strefy mówi, że regulator nie dostraja wartości, a wartość domu może się stroić

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/translations/en.json, `issues.out_of_range_zone`; R/registry.py:872-883
- **Detail**: Strefa bez własnej wartości, z zakresem 50–60, bierze z domu 40 minut. Zgłoszenie mówi „The regulator does not tune it until the value lies in the range”, a uczenie domu może ją przesunąć na 45 (odtworzone, zgodne z P4). Dla własnej wartości strefy zdanie jest prawdziwe.
- **Fix**: Usunąć to zdanie z wersji dla strefy.
- **Klasa**: wlasciciel (kilka brzmień)
- **Decision**: FIXED (faza 7, krok 4)

### F16 — Trzy drobne uwagi o czytelności formularza strefy i zgłoszeń

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/config_flow.py:455 (menu grup), R/registry.py:677 (jedna granica zakresu), R/translations/en.json, `issues`
- **Detail**: Menu grup strefy nie podaje jej nazwy; podaje ją dopiero formularz grupy. HA przyjmuje opis menu ze zmiennym tekstem (`homeassistant/data_entry_flow.py:940-946`), wyglądu w panelu nikt nie sprawdził. Błąd zakresu z jedną granicą stoi przy pustym polu, czyli tam, gdzie brakuje liczby. Teksty zgłoszeń każą wybrać „Configure”, a polski panel pokazuje ikonę „Konfiguruj”; tak samo robią starsze zgłoszenia pozycji, bo integracja ma tylko angielskie teksty.
- **Fix**: Dodać nazwę strefy w opisie menu. Dwie pozostałe zostawić: miejsce błędu jest poprawne, a nazwę przycisku rozwiąże dopiero polskie tłumaczenie.
- **Klasa**: wlasciciel
- **Decision**: FIXED (faza 7, krok 4) w części o nazwie strefy w menu. Miejsce błędu i słowo „Configure” zostają bez zmian, jak w propozycji naprawy

### F17 — Kod zgłoszeń zajmuje prawie połowę pliku startu integracji

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Architecture
- **Location**: R/__init__.py:378-687
- **Detail**: Plik miał 325 linii przed zmianą, a ma 703. Zgłoszenia pozycji (około 100 linii) stały tam wcześniej, faza 6 dodała obok około 210 linii o parametrach razem z klasą czytającą nazwy z tłumaczeń. Plan wskazuje ten plik wprost, a żadna reguła repo tego nie zabrania, więc kod jest zgodny z planem. Pozostałe tematy mają w repo własne moduły.
- **Fix A ⭐ Recommended**: Przenieść oba rodzaje zgłoszeń do osobnego modułu `issues.py`, bez zmiany zachowania.
  - Strength: plik startu wraca do około 390 linii i zostaje w nim sam cykl życia wpisu.
  - Tradeoff: duża różnica w kodzie bez zmiany działania. Zmienia `__init__.py`, nowy `issues.py`, zdanie w `plan.md`.
  - Confidence: MED — testy idą przez publiczne API HA, ale przeniesienia nikt nie próbował.
  - Blind spot: testy, które podmieniają nazwy w module startu, mogą wymagać zmiany ścieżki.
- **Fix B**: Zostawić, przenieść przy następnym kawałku, który doda zgłoszenia.
  - Strength: ta zmiana nie rośnie.
  - Tradeoff: następny autor zastanie plik jeszcze większy.
  - Confidence: HIGH.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, faza 7, krok 2): `R/issues.py`, 369 linii; plik startu ma 362

### F18 — ADR nie mówi, że nowe uszkodzenie pokazuje znów zignorowane zgłoszenie

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: docs/adr/0003-rejestr-parametrow-pracy.md:40, docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:64, R/parameter_store.py:419, 434
- **Detail**: Właściciel zdecydował, że nowe uszkodzenie ustawień pokazuje znów zgłoszenie, które administrator zignorował, i przyjął trzy ograniczenia. ADR 0003 mówi tylko: „Administrator widzi ją w Naprawach i przy polu, dopóki jej nie zatwierdzi”. Jedyne zdanie o ignorowaniu stoi w ADR 0002: „Zignorowanie zgłoszenia trwa do następnego przeładowania wpisu”. Dla ustawień to już nie cała prawda: przy nowym uszkodzeniu kończy się wcześniej, przy starcie HA. Przykład skutku: dysk nie przyjmuje zapisu i zignorowane zgłoszenie wraca po każdym uruchomieniu HA. Kto szuka przyczyny w ADR, uzna to za błąd, bo decyzja jest dziś tylko w planie, opisie funkcji i testach. Kod jest zgodny z decyzją, dlatego uwaga jest drobna.
- **Fix A ⭐ Recommended**: Dopisać zachowanie w punkcie 14 ADR 0003 i ograniczenia w „Konsekwencjach”.
  - Strength: przy regule „ADR opisuje decyzję i jej konsekwencje” to brak: jest decyzja właściciela, odrzucone warianty i skutki, które widzi administrator. ADR 0002 opisuje już zachowanie „Ignoruj” w swoich konsekwencjach.
  - Tradeoff: ADR rośnie o trzy lub cztery zdania. Zmienia tylko `docs/adr/0003-rejestr-parametrow-pracy.md`.
  - Confidence: HIGH — zachowanie i ograniczenia sprawdzone w kodzie i na kopii.
  - Blind spot: None significant.
- **Fix B**: Zostawić ADR bez zmian.
  - Strength: lista zmian w ADR zostaje taka, jaką właściciel zatwierdził.
  - Tradeoff: po archiwizacji zmiany decyzję widać tylko w planie, opisie funkcji i testach. Nie zmienia żadnego pliku.
  - Confidence: HIGH.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (dwa uprawnione warianty; zatwierdzona lista zmian w ADR tego zdania nie obejmuje)
- **Decision**: FIXED (Fix A): punkt 14 i trzy punkty w „Konsekwencjach” ADR 0003 (właściciel, 2026-12-24)

### F19 — ADR mówi dwa razy, że dojście do granicy widać w Naprawach, a drugie zdanie brzmi jak zaprzeczenie wyjątku

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: docs/adr/0003-rejestr-parametrow-pracy.md:38
- **Detail**: Pierwsze zdanie („Dzięki temu dojście do granicy widać w Naprawach”) dotyczy wartości, która się nie ruszyła. Drugie („Dojście do granicy widać w Naprawach”) to dawna reguła ogólna. Stoi teraz zaraz po zdaniu, że wartości administratora to nie dotyczy. Przykład: administrator wpisał w domu 30 minut ochrony masy przy zakresie od 20 do 30, a uczenie chce 40. Zgłoszenia nie ma (sprawdzone na kopii), a następne zdanie ADR mówi, że dojście do granicy widać. Usunięcie drugiego zdania nie wystarcza, bo ginie reguła dla wartości, która do granicy doszła sama.
- **Fix**: Przenieść regułę ogólną przed „Gdy uczenie od początku…” w brzmieniu „Dojście wartości uczonej do granicy widać w Naprawach.”, a „Dzięki temu dojście do granicy widać w Naprawach.” zamienić na „Dzięki temu zgłoszenie powstaje także wtedy.”
- **Klasa**: wlasciciel (brzmienie pochodzi z przyjętego planu, faza 8, krok 4)
- **Decision**: FIXED (właściciel, 2026-12-24: „Wgraj porządki”): ADR 0003, punkt 12

### F20 — ADR mówi, że identyfikator odróżnia numery z dwóch różnych plików, choć kopia zapasowa ma ten sam identyfikator

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: docs/adr/0003-rejestr-parametrow-pracy.md:36
- **Detail**: Ostatnie zdanie punktu 10: „Identyfikator jest stały i losowy, więc numerów z dwóch różnych plików nie da się pomylić.” Ten sam punkt mówi wcześniej, że po przywróceniu kopii zapasowej numer się powtarza. Kopia to inny plik z tym samym identyfikatorem. Przykład: plik ma numer 13, przywrócona kopia numer 12, a następna zmiana znów dostaje 13. Rozróżnia je dopiero czas. Zdanie jest prawdziwe tylko dla rejestrów założonych osobno.
- **Fix**: „Identyfikator jest stały i losowy, więc odróżnia rejestr założony od nowa od poprzedniego.”
- **Klasa**: wlasciciel (brzmienie pochodzi z przyjętego planu, faza 8, krok 4)
- **Decision**: FIXED (właściciel, 2026-12-24: „Wgraj porządki”): ADR 0003, punkt 10

### F21 — Opis funkcji i ADR pomijają przypadek, w którym wartość leżąca na granicy nie jest zapisywana

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: R/registry.py:870-872, docs/adr/0003-rejestr-parametrow-pracy.md:38
- **Detail**: Oba opisy mówią bez wyjątku, że miejsce bez własnej wartości dostaje ją, gdy cel leży za granicą. Kod nie zapisuje jej w domu, gdy cel oddala dom od własnego zakresu strefy, która tej wartości nie obejmuje. Przykład: dom ma domyślne 20 minut przy zakresie od 20 do 30, strefa ma zakres od 25 do 30, a cel to 10. Kod jest zgodny z planem, a administrator widzi zgłoszenie, że wartość strefy leży poza zakresem (sprawdzone na kopii). Taki stan powstaje tylko po uszkodzeniu danych albo aktualizacji.
- **Fix**: Po jednym zdaniu w opisie funkcji i w ADR, np. „Nie dotyczy to uczenia, które oddala dom od zakresu strefy nieobejmującego jego wartości, bo to zgłasza już osobny wpis w Naprawach.”
- **Klasa**: wlasciciel (kilka brzmień, ADR)
- **Decision**: FIXED (właściciel, 2026-12-24: „Wgraj porządki”): opis `change_learned` i ADR 0003, punkt 12

### F22 — Zakres z jedną wartością daje zgłoszenie o dolnym końcu także wtedy, gdy uczenie chce w górę

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Origin**: delta
- **Location**: R/registry.py:444-446, 923-930
- **Detail**: Zakres może mieć jedną wartość, np. od 75 do 75 minut horyzontu przewidywania. Gdy uczenie celuje w 80, rejestr zapisuje teraz 75 jako wartość uczoną i zgłasza „the lower end of its range … cannot go any lower” (odtworzone na kopii, w domu i w strefie). Strefa przestaje przy tym iść za domem. Przed fazą 8 nie działo się nic. Wybór dolnego końca był w kodzie wcześniej, nowe jest to, że trafia tam wartość startowa. Zdanie jest prawdziwe, ale mylące. Ktoś, kto celowo zatrzymał dostrajanie takim zakresem, dostanie zgłoszenie. Dziś nic się nie uczy, więc skutku nie widać przed S-18.
- **Fix**: Dopisać przy S-18 w roadmapie, że zakres z jedną wartością wymaga decyzji: osobny tekst albo brak zgłoszenia.
- **Klasa**: wlasciciel (dwa uprawnione zachowania; plan i decyzja o strefie tego przypadku nie nazywają)
- **Decision**: FIXED w roadmapie (właściciel, 2026-12-24: „Wgraj porządki”): pytanie w S-18, „Unknowns”; kod bez zmian

### F23 — Jeden nowy test i dwie asercje powtarzają to, czego pilnuje linia obok albo starszy test

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Origin**: delta
- **Location**: tests/test_parameters.py:1532, tests/test_parameter_store.py:738, tests/test_parameter_store.py:755
- **Detail**: `test_write_that_changes_nothing_keeps_the_mark` (9 linii): starszy test w linii 1445 sprawdza, że zapis bez zmiany zwraca ten sam stan, a ten sam stan ma to samo oznaczenie. Żaden z 27 celowych błędów w rejestrze nie był wykryty tylko przez ten test. Dwie asercje oznaczenia stoją po porównaniu całego stanu, z którego oznaczenie wynika, więc nie mogą paść same. Pozostałe nowe testy mają osobne przypadki. Test z linii 656 zawiera się w teście z linii 674, ale plan wskazuje go jako dowód błędu i opisuje go najprościej.
- **Fix**: Usunąć test i dwie asercje, razem około 13 linii, i poprawić listę testów w kroku 1 fazy 8.
- **Klasa**: wlasciciel (testy wymienia przyjęty plan)
- **Decision**: FIXED (właściciel, 2026-12-24: „Wgraj porządki”): usunięty test i dwie asercje

Pozostałe drobne: brak.

## Świadome decyzje

Uwagi `plan F…` pochodzą z przeglądu planu poprawek (`reviews/plan-review.md`).

- **plan F1 — Zignorowane zgłoszenie wraca po każdym uruchomieniu HA, gdy pliku ustawień nie da się zapisać** · ACCEPTED · Why: przy zepsutym dysku ważniejsze jest, żeby nowe uszkodzenie było widać (właściciel, 2026-12-24) · Evidence: `R/parameter_store.py:434` kasuje zgłoszenie przed zapisem w linii 436; tests/test_repairs.py:1856 potwierdza to dla jednego startu, a uszkodzony plik zostaje bez zmian · Valid while: zapis po odczycie nie przerywa startu
- **plan F2 — Zanik zasilania w ciągu około 3 minut od startu może zostawić nowe uszkodzenie ukryte** · ACCEPTED · Why: muszą się zbiec trzy rzadkie rzeczy (właściciel, 2026-12-24) · Evidence: HA 2026.12.2, `homeassistant/helpers/registry.py:15` `SAVE_DELAY_LONG = 180` i linia 88, która wybiera to opóźnienie, dopóki HA nie działa w pełni · Valid while: na docelowym sprzęcie zasilanie rzadko zanika tuż po starcie
- **plan F11 — Uszkodzona wartość usuniętej strefy raz pokazuje zignorowane zgłoszenie bez nowej treści** · ACCEPTED · Why: zdarza się raz i kończy ponownym „Ignoruj” (właściciel, 2026-12-24) · Evidence: próba na kopii: pierwszy start pokazuje zgłoszenie, drugi go nie rusza · Valid while: odczyt zapisuje plik bez pominiętych pozycji

## Przegląd delty, iteracja 1

- **Data**: 2026-12-24
- **Zakres**: baza delty `790446e7` → drzewo `a8e868c1`, osobno samo przeniesienie zgłoszeń `790446e7` → `7d426131`
- **Drzewo po poprawkach przeglądu**: 78fb0f13c687f37f0c3a69e4783c1714b92d0d2e
- **Nowe uwagi**: blokujące 0, ważne 0, drobne 1 (F18, poprawiona po decyzji właściciela)
- **Recenzent**: wykonawca przeglądu, który nie pisał ani poprawek, ani planu; bez dodatkowego agenta

Co sprawdzono:

- Przeniesienie do `R/issues.py`: treść funkcji jest ta sama, różnią się tylko cztery nazwy bez podkreślnika. W `R/const.py` zmienił się w tym kroku jeden komentarz, a w testach doszedł test startu.
- Zignorowane zgłoszenie: kod HA 2026.12.2 w kontenerze potwierdza mechanizm. `async_get_or_create` nie rusza `dismissed_version`, `_async_load` odtwarza wybór „Ignoruj” po restarcie, a `async_delete` usuwa cały wpis. Próba na kopii z wpisem dokładnie takim, jaki HA ładuje po restarcie (nieaktywny, bez treści), dała ten sam wynik przy starcie i przy przenoszeniu offsetu. Innych ograniczeń niż trzy przyjęte przez właściciela nie znaleziono.
- Teksty: brzmienie zgadza się z planem. Tekst o granicy skrajnej porównuje wartość z granicą, której nie przepuści formularz, a nie z zakresem domyślnym.
- Usunięte testy: dokładnie 12 testów i 2 przypadki z planu, 157 i 61 linii, krok niczego nie dopisał. Testy zbiorcze, które pilnują tego samego, są w repo.
- ADR, roadmapa i PRD: zgodne z kodem i decyzjami, z wyjątkiem braku z F18, uzupełnionego później (niżej). ADR nie odsyła do numerów pytań, uwag, zadań ani plików spoza gita.

Celowe błędy na kopii, każdy wykryty przez testy (20 z 20):

| Obszar | Celowy błąd |
|---|---|
| Start | odczyt nazw za budową modelu; czyszczenie stref za budową modelu |
| Zignorowane zgłoszenie | brak kasowania; brak kasowania tylko jednego z dwóch zgłoszeń (dwie próby); kasowanie przy każdym starcie; strefa uszkodzona w całości pominięta; nowa wartość kasuje oba zgłoszenia; kasowanie dopiero po udanym zapisie; kasowanie tylko przy starcie wpisu |
| Teksty | strefa z błędem domu; zakres domyślny zamiast granicy skrajnej; osobny tekst tylko dla domu; menu z pustą nazwą strefy; opis menu bez nazwy; dwa dawne zdania zgłoszeń (dwie próby) |
| Po usunięciu testów | zgłoszenie granicy obejmuje wartość administratora; pomija strefę; zatwierdzenie domu nie kończy zgłoszenia o pliku |

Poprawione w przeglądzie: usunięty pusty nagłówek sekcji „Limits reached” w `tests/test_parameters.py` (3 linie).

Wyniki po tej poprawce: lint, format i typy zielone, pełny pytest 1013 zielonych (`evidence/wynik-impl-review-delta-1-20261224T121000283232.log`), hassfest 0 błędnych integracji (`evidence/wynik-impl-review-delta-1-20261224T121015296478.log`).

Nie sprawdzono: pozycji ręcznych 7.9–7.13, prawdziwego restartu procesu HA i zaniku zasilania, wyglądu opisu menu w panelu (kod panelu w obrazie HA pobiera ten opis) oraz całej listy 83 celowych błędów z pierwszego przeglądu. Tabele pokrycia niżej opisują commit 91ee002 i nie obejmują zmian z tej iteracji, bo nie są one jeszcze zacommitowane.

Dopisek po decyzji właściciela o F18 („Dopisać do ADR”): przejrzana różnica `78fb0f13` → `20797bea`, tylko `docs/adr/0003-rejestr-parametrow-pracy.md`. Autorem edycji był inny wykonawca. Zdania zgadzają się z kodem, z krokiem 3 fazy 7 i z decyzjami właściciela, nie przeczą ADR 0002 i nie odsyłają do rzeczy spoza gita. Przegląd poprawił jedną nieścisłość: punkt o pliku, którego nie da się zapisać, przeczył punktowi obok, bo na dysku bez twardych dowiązań zgłoszenie o pliku o złej budowie przepada, a nie wraca. Doszło zdanie o tym wyjątku, a w dwóch miejscach słowo „HA” przy restarcie i starcie. Kod i testy bez zmian, więc komend nie powtarzano. Nowych uwag: 0. Drzewo po poprawkach: fa56d8bf6570b580c2aca0b218b6aceb8d257d1c.

## Przegląd delty, druga pętla, iteracja 1

- **Data**: 2026-12-24
- **Zakres**: baza delty `fa56d8bf` (commit eab79b6) → drzewo `5749ea8f`, faza 8 planu
- **Drzewo po przeglądzie**: 5749ea8f7761120af87a55df68da8a647bbab00a (bez zmian)
- **Nowe uwagi**: blokujące 0, ważne 0, drobne 5 (F19–F23)
- **Recenzent**: wykonawca przeglądu i jeden świeży agent; żaden nie pisał poprawek

Kod i teksty zgłoszeń są zgodne z fazą 8 i decyzjami właściciela P40–P47. Numery linii w F19–F23 dotyczą drzewa `5749ea8f`.

Co sprawdzono:

- Zapis wartości, która się nie rusza: przegląd wszystkich kombinacji na kopii (około 1,9 mln przypadków agenta: ochrona masy i próg weta, dom i dwie strefy). Każdy taki zapis daje zgłoszenie. Brak zapisu przy celu za granicą zdarza się tylko przy własnej wartości miejsca albo przy oddalaniu się od zakresu strefy, a to drugie ma zgłoszenie „poza zakresem”. Granice zakresów zawsze leżą na kroku, bo pilnuje tego odczyt liczby z formularza i z pliku.
- Dwie strefy naraz: gdy cel oddala dom od jednej, a druga kończy się na jego wartości, zgłoszona jest tylko pierwsza. Po jej poprawieniu następna próba zgłasza drugą.
- Oznaczenie wersji: takie samo po zapisie i odczycie, bez czasu przy braku albo uszkodzeniu wpisu historii, z czasem po usunięciu strefy, po pominięciu uszkodzonych danych i po ucięciu historii. Nie ma jeszcze wywołania w kodzie, bo użyje go zbieranie danych (S-11), zgodnie z decyzjami P41 i P45.
- Celowe błędy na kopii: 31, w tym 26 w pojedynczych miejscach rejestru, 1 podwójny i 4 w tekstach. Testy wykryły 29. Dwa niewykryte nie zmieniają zachowania. Pierwszy to usunięcie warunku o własnej wartości miejsca: 48 600 porównań dało ten sam wynik, bo zapis bez zmiany wartości i zakresu i tak nie tworzy wersji. Test wartości administratora pada dopiero, gdy zepsute są oba miejsca. Drugi to porównanie także pochodzenia przy tworzeniu wpisu historii. Warunek może zostać, bo mówi wprost, o co chodzi.
- ADR: polecenie z kryterium 8.4 nic nie zwraca. Zdania w roadmapie przy S-11 i S-18 są prawdziwe.

Przejęte: `docker compose -f docker-compose.yaml run --rm ha-test` (implement p8, 2026-12-24 15:05:16, 1065 testów, lint, format i typy) oraz hassfest (15:05:44), to samo drzewo.

Nie sprawdzono: pozycji ręcznej 8.7 (cztery teksty w panelu testowego HA) i prawdziwego restartu procesu HA po nieudanym zapisie. Tabele pokrycia niżej nadal opisują commit 91ee002.

Dopisek po decyzji właściciela „Wgraj porządki” (2026-12-24): przejrzana różnica `5749ea8f` → `7ba60712` oraz dopisek w roadmapie i dopasowane brzmienia fazy 8 w planie. Autorem edycji był inny wykonawca. Nowych uwag: 0.

- Zmieniły się tylko cztery pliki kodu, testów i ADR: opis `change_learned`, punkty 10 i 12 ADR 0003 i dwa pliki testów. Żadna linia działającego kodu się nie zmieniła.
- Nowe zdania ADR i opisu funkcji zgadzają się z kodem. Strefę, od której uczenie oddala dom, `violations()` zawsze wymienia, bo strefa ma własny zakres. Punkty 10 i 12 ADR mają co do słowa brzmienie z planu.
- Usunięty test i dwie asercje były powtórkami. Zapis bez zmiany zwraca ten sam stan, czego pilnuje `test_write_that_changes_nothing_is_no_version`, a oznaczenie wynika tylko z pól stanu, który porównuje linia obok. We wcześniejszych próbach żaden celowy błąd nie był wykryty tylko przez ten test.
- F22 jest pytaniem w roadmapie przy S-18 i zgadza się z zachowaniem kodu.

Przejęte dla drzewa `7ba60712`: pełny `ha-test` (implement p8, 2026-12-24 16:08:48, 1064 testy, o jeden mniej po usunięciu) i hassfest (16:08:54), oba zielone. Drzewo po tym przeglądzie: 7ba6071283074039479099c2312ad8ed56efcd8f.

## Powtórzone testy

Lista do uwagi F7. Razem około 280 linii. Trzy pozycje oznaczone gwiazdką (62 linie) dotyczą operacji, którą plan wiąże także z fazą 5, więc rekomendacja ich nie obejmuje.

| Test | Linie | Co pilnuje tego samego |
|---|---|---|
| `tests/test_parameter_flow.py:2259` test_change_of_the_home_is_refused_by_what_was_set_for_a_zone | 47 | testy zmiany domu, która psuje strefę albo parę w strefie, z tymi samymi liczbami |
| `tests/test_parameter_flow.py:761` test_second_error_that_names_another_number_is_marked_without_it | 25 | test_refused_form_keeps_marks_entries_and_changes_of_others_together |
| `tests/test_parameter_flow.py:431` test_value_changed_while_the_form_was_open_survives_a_refusal | 16 | ten sam test zbiorczy |
| `tests/test_parameter_flow.py:359` test_zero_is_a_value_of_its_own | 13 | test_each_group_saves_its_parameters_without_reloading_the_entry, grupa base |
| `tests/test_parameter_flow.py:305` test_saved_parameter_is_read_from_the_registry_at_once | 17 | ten sam test zapisu grup i test przeładowania magazynu |
| `tests/test_parameter_flow.py:1432` test_submitting_a_group_of_the_home_ends_the_report_of_a_replaced_file | 19 | test_rebuilt_file_is_reported_with_its_name_until_the_home_is_approved |
| `tests/test_parameter_flow.py:2348`, `:2371`, `:2393` cudza zmiana, przeładowanie i koniec zakresu w strefie * | 62 | te same testy domu, wspólny kod formularza |
| `tests/test_parameter_flow.py:2020` dwa przypadki: „Two mistakes at once”, „Two errors of one kind” | 20 | testy domu, wspólny kod błędów pól |
| `tests/test_parameters.py:1406` test_broken_pair_of_the_home_is_reported_once | 7 | test_safety_limit_must_be_above_the_setpoint |
| `tests/test_parameters.py:1337` test_safety_limit_of_a_zone_names_the_zone | 7 | inne testy par strefy i formularz strefy |
| `tests/test_parameters.py:993`, `:1011` dojście do granicy zakresu | 25 | testy granicy w `tests/test_repairs.py` |
| `tests/test_parameters.py:1212` test_change_of_a_range_alone_is_a_version | 13 | test_narrowed_home_range_records_the_moved_value_of_a_zone |
| `tests/test_parameters.py:1247` test_learned_write_is_recorded_as_learned | 9 | test_values_ranges_history_and_version_survive_a_reload |

## Zastosowane automatycznie

Klasę potwierdził świeży agent, który sam odtworzył celowe błędy i przejrzał poprawki, zanim trafiły do repo. Potwierdził F2, F3, F4, F8, F9 i F10. Odrzucił klasę dla F5 i F11, więc te poprawki nie zostały zastosowane. Test do F9 jest w wersji skróconej, którą zaproponował ten agent, a sprawdziła sesja przeglądu. Kod produkcyjny zmienia tylko F10.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F2 — lista stref zawiera tylko strefy | kod | `R/schema.py:331` | wpis z samymi strefami → także obieg | test_every_zone_is_offered_and_no_other_item (wcześniej …_also_one_without_a_circuit): pada po usunięciu warunku | usuń obieg z testu i importy `MappingProxyType`, `ConfigSubentry` |
| F3 — utracona strefa zakrywa tylko swoje ustawienia | kod | `R/__init__.py:617` | brak testu → nowy test | test_lost_zone_covers_its_own_damaged_parameters_only: pada na `break` i na usuniętym warunku | usuń ten test |
| F4 — zatwierdzenie w jednej strefie | kod | `R/parameter_store.py:154` | brak testu → nowy test | test_approval_in_one_zone_leaves_the_same_parameter_of_another: pada na porównaniu „dom albo jakaś strefa” | usuń ten test |
| F8 — wartość uczona poza zakresem | kod | `R/registry.py:421` | wartość administratora → wartość uczona | test_stored_values_outside_their_range_are_reported_while_they_are: pada na nierówności | przywróć `_stored(40)` i docstring |
| F9 — zakres strefy równy domyślnemu albo domowi | kod | `R/registry.py:712, 726` | sama wartość → wartość i zakres | test_zone_keeps_every_number_it_was_given (wcześniej …_every_value_…): pada na pominięciu zakresu | przywróć poprzednią wersję testu |
| F10 — tekst pliku w dzienniku | kod | `R/registry.py:1024, 1039, 1047, 1160` | `%s` → `%r` dla klucza, strefy i wartości z pliku | test_text_of_a_damaged_file_starts_no_line_of_the_log: czerwony przed, zielony po; zmienione oczekiwanie w test_log_names_the_home_and_the_zone_of_an_ignored_parameter | cofnij cztery miejsca w `R/registry.py` i oba testy |

Po poprawkach (drzewo 790446e745aeeee5a3097c05bbecf9c473c471c8): lint, format i typy zielone, pełny pytest 1010 zielonych, hassfest 0 błędnych integracji (`evidence/wynik-impl-review-20261224T081908359109.log`, `evidence/wynik-impl-review-20261224T081924692814.log`).

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N1 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/registry.py:172` (egzekucja: odczyt); `custom_components/predictive_regulator/registry.py:713` (egzekucja: zapis); `custom_components/predictive_regulator/config_flow.py:159` (egzekucja: formularze); `tests/test_parameters.py:335` test_zone_value_equal_to_the_default_beats_the_value_of_the_home (reguły); `tests/test_parameter_flow.py:326` test_submitting_the_defaults_stores_nothing (formularz domu); `tests/test_parameter_flow.py:1752` test_form_of_a_zone_submitted_unchanged_keeps_following_the_home (formularz strefy); `tests/test_parameter_flow.py:1796` test_zone_keeps_every_value_it_was_given (formularz strefy) |
| N2 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/parameters.py:135`, `custom_components/predictive_regulator/registry.py:478`, `custom_components/predictive_regulator/registry.py:984`, `custom_components/predictive_regulator/config_flow.py:524`, `custom_components/predictive_regulator/__init__.py:574` (egzekucja); `tests/test_parameters.py:533` test_value_that_is_no_number_of_its_parameter_is_refused; `tests/test_parameter_store.py:688` test_damaged_position_acts_as_missing_and_goes_to_the_list; `tests/test_parameter_flow.py:738` test_refused_field_shows_why_and_nothing_is_saved; `tests/test_parameter_flow.py:2020` test_refused_field_of_a_zone_shows_why_and_nothing_is_saved; `tests/test_repairs.py:1251` test_stored_values_outside_their_range_are_reported_while_they_are |
| N3 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: nie sprawdzono: limit |
| N4 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/registry.py:404`, `custom_components/predictive_regulator/__init__.py:559` (egzekucja: start i każdy zapis); `tests/test_repairs.py:1022` test_learned_value_on_a_bound_is_reported_until_it_leaves_it; `tests/test_repairs.py:1052` test_bound_reached_by_a_sum_of_small_steps_is_reported; `tests/test_repairs.py:1104` test_home_and_every_zone_on_a_bound_have_an_issue_each; `tests/test_repairs.py:1148` test_narrowed_range_that_moves_a_learned_value_reports_it; `tests/test_repairs.py:1173` test_learning_of_the_home_stopped_by_the_range_of_a_zone_is_reported_there; `tests/test_repairs.py:1090` test_value_of_the_administrator_on_a_bound_is_not_reported |
| N5 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: nie sprawdzono: limit |
| N6 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F2 |
| N7 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: nie sprawdzono: limit |
| N8 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/registry.py:387`, `custom_components/predictive_regulator/registry.py:478`, `custom_components/predictive_regulator/config_flow.py:370`, `custom_components/predictive_regulator/config_flow.py:524`, `custom_components/predictive_regulator/__init__.py:220`, `custom_components/predictive_regulator/__init__.py:574` (egzekucja); `tests/test_parameters.py:1466` test_existing_contradiction_does_not_block_a_range_that_moves_a_learned_value; `tests/test_parameter_flow.py:1087` test_contradicting_pair_is_refused_at_the_changed_field; `tests/test_options_flow.py:281` test_setpoint_not_below_a_safety_limit_is_refused; `tests/test_services.py:344` test_setpoint_at_the_safety_limit_of_a_zone_is_refused_with_its_name; `tests/test_parameter_flow.py:2510` test_contradicting_pair_in_a_zone_is_refused_at_the_changed_field; `tests/test_repairs.py:1360` test_contradicting_values_are_reported_until_they_agree |
| N9 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F1, F3, F4 |
| N10 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/registry.py:678` (egzekucja: zapis); `custom_components/predictive_regulator/registry.py:1010` (egzekucja: plik); `custom_components/predictive_regulator/schema.py:117` (egzekucja: pole formularza); `tests/test_parameters.py:732` test_range_reaches_the_outermost_limits_and_not_a_step_past; `tests/test_parameters.py:748` test_zone_range_may_be_wider_than_the_range_of_the_home; `tests/test_parameters.py:1771` test_damaged_position_is_listed_and_the_others_stay; `tests/test_parameter_flow.py:844` test_value_one_step_beyond_the_limits_is_refused; `tests/test_parameter_flow.py:2099` test_value_of_a_zone_one_step_beyond_the_limits_is_refused |
| N11 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `custom_components/predictive_regulator/config_flow.py:327`, `custom_components/predictive_regulator/config_flow.py:361`, `custom_components/predictive_regulator/config_flow.py:442`, `custom_components/predictive_regulator/config_flow.py:509` (egzekucja); `tests/test_options_flow.py:375` test_entry_unloaded_at_the_open_form_stores_no_setpoint; `tests/test_parameter_flow.py:1480` test_entry_unloaded_at_the_open_form_stores_no_parameter; `tests/test_parameter_flow.py:2911` test_entry_unloaded_at_the_open_form_of_a_zone_stores_nothing |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| E1 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_parameter_flow.py:279` test_each_group_saves_its_parameters_without_reloading_the_entry; `tests/test_parameter_store.py:339` test_values_ranges_history_and_version_survive_a_reload; brak dowodu: pozycja ręczna 4.6 bez plików | klasy danych N1 |
| E2 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_parameter_flow.py:1752` test_form_of_a_zone_submitted_unchanged_keeps_following_the_home; `tests/test_parameter_flow.py:1796` test_zone_keeps_every_value_it_was_given; `tests/test_parameter_flow.py:1832` test_zero_in_a_zone_is_a_value_and_an_empty_field_is_none; brak dowodu: pozycja ręczna 5.5 bez plików | klasy danych N1 |
| E3 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_parameters.py:533` test_value_that_is_no_number_of_its_parameter_is_refused; `tests/test_parameters.py:555` test_range_that_is_none_is_refused; `tests/test_parameter_flow.py:738` test_refused_field_shows_why_and_nothing_is_saved; `tests/test_parameter_flow.py:2020` test_refused_field_of_a_zone_shows_why_and_nothing_is_saved | klasy danych N2 |
| E4 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F6 (brzmienie; testy zachowania: wiersz N8) | klasy danych N8 |
| E5 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_migration.py:149` test_offset_moves_to_the_parameters_of_the_home; `tests/test_migration.py:192` test_stored_offset_is_the_one_in_force_afterwards; `tests/test_migration.py:281` test_failed_write_keeps_the_options_and_the_retry_moves_them; `tests/test_parameter_flow.py:1920` test_each_group_of_a_zone_saves_without_reloading_the_entry; brak dowodu: pozycje ręczne 4.5, 5.6 bez plików | klasy danych N7 |
| E6 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F6 (brzmienie; testy zachowania: `tests/test_parameters.py:1152` test_one_write_of_several_parameters_is_one_version, `tests/test_parameter_store.py:380` test_history_in_the_file_keeps_what_a_change_replaced) | klasy danych N5 |
| E7 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F6 (brzmienie; testy zachowania: `tests/test_parameters.py:773` test_learned_value_moves_at_most_the_largest_step, `tests/test_parameters.py:783` test_learned_value_stops_at_the_range, wiersz N4) | klasy danych N3, N4 |
| E8 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | brak dowodu: uwaga F1, F6 | brak pliku: `tests/test_parameter_store.py:310` test_first_start_saves_an_empty_registry_that_the_next_start_reads; zły JSON: `tests/test_parameter_store.py:1167` test_file_that_is_no_json_is_replaced_without_a_report_of_our_own; JSON o złej budowie, także bez sekcji domu albo stref: `tests/test_parameter_store.py:1048` test_file_with_no_registry_is_set_aside_and_reported_until_approved; jedna zła pozycja obok dobrych: `tests/test_parameter_store.py:688` test_damaged_position_acts_as_missing_and_goes_to_the_list; strefa uszkodzona w całości: brak dowodu: uwaga F3; plik z nowszej wersji: `tests/test_parameter_store.py:1184` test_file_of_a_newer_version_stops_the_start_and_stays |
| E9 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_parameter_store.py:1251` test_removing_a_zone_of_a_loaded_entry_drops_its_values; `tests/test_parameter_store.py:1272` test_zone_removed_while_not_loaded_loses_its_values_at_the_next_start; `tests/test_parameter_store.py:1359` test_removing_the_entry_deletes_the_file_and_a_new_one_starts_anew; `tests/test_parameter_flow.py:2850` test_new_zone_of_the_name_of_a_removed_one_starts_empty; brak dowodu: pozycja ręczna 5.7 bez plików | klasy danych N6 |
| E10 | całość | 91ee002eb9076d5d064412d364c528191a6db288 | `tests/test_init.py:332` test_new_interval_replaces_the_timer_at_once; brak dowodu: pozycja ręczna 4.8 bez plików | najmniejszy odstęp: `tests/test_init.py:332` test_new_interval_replaces_the_timer_at_once; największy odstęp i zmiana dwa razy z rzędu: `tests/test_init.py:356` test_interval_changed_twice_keeps_one_timer; zmiana innego parametru: `tests/test_init.py:377` test_change_of_another_parameter_keeps_the_timer; wyładowanie po zmianie: `tests/test_init.py:416` test_no_cycle_after_unload_also_when_the_interval_changed |
