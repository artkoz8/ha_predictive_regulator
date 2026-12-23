<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Rejestr parametrów pracy

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: Phase 2 of 6
- **Range**: 9fb907ee078a97a32c025499de9ebd358faadb42..9fb907ee078a97a32c025499de9ebd358faadb42 (kod fazy niezacommitowany, drzewo 6635d40c26a7233d2e1941f20e033d86859744fe)
- **Date**: 2026-12-23
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 15 warnings, 4 observations (F15–F19 z przeglądów delty)
- **Przebiegi**: A: poprawnosc, testy, reguly · B: operacje, cykl-zycia, bezpieczenstwo · niezmienniki: N1, N2, N3, N8
- **Przeniesione do przeglądu całości**: —
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0001 (repo, śledzona, początek), docs/adr/0002 (repo, śledzona), docs/adr/0003 (repo, śledzona), /Users/artkoz8/.claude/rules/testy.md (osobista, poza repo), /Users/artkoz8/.claude/CLAUDE.md (osobista, poza repo), /Users/artkoz8/Projects/HA/CLAUDE.md (nadrzędna, poza repo)
- **Zasady fazy niesprawdzone**: —

- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii dotyczą kodu sprzed poprawek z triage.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | WARNING |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

Kryteria automatyczne fazy: lint, format i typy oraz testy obszaru przejęte jako zielone z pamięci wyników (implement p2, 10:11:04 i 10:11:11, to samo drzewo). Kryterium 2.3 (reguły przypięte testami, które padają na najprostszej błędnej implementacji) nie jest w pełni spełnione: 8 z 52 mutacji zmieniających zachowanie przeszło testy (F8–F12). Losowe ciągi zapisów (12 000 ciągów po 25 zapisów, połowa na uszkodzonym stanie początkowym) nie dały ani jednego nowego naruszenia reguł, a 60 000 losowych uszkodzonych plików ani jednego wyjątku.

## Findings

### F1 — Zmiana samego zakresu jest odrzucana przez starą sprzeczność wartości, a błąd stoi przy polu, którego nikt nie zmienił

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: R/registry.py:421-424, 451-454
- **Detail**: Sprzeczna para porównuje tylko wartości (`registry.py:344`: „a pair compares values only”), ale to, czy zapis „dotyka” pary, liczy się z widoku, który zawiera też zakres. Plan: „Zapis jest odrzucany tylko za parę, której pole zmienia albo którą psuje”. Odtworzone uruchomieniem: minimalny puls domu 40 min, ochrona masy domyślna 20 min (stan po uszkodzeniu danych). Zmiana samego zakresu ochrony masy na 20–50 jest odrzucona z błędem przy polu wartości. Gdy sprzeczność ma tylko strefa, blokuje ona zmianę zakresu domu. Kontrola klasy odrzuciła automatyczną poprawkę: słowo „pole” w planie obejmuje gdzie indziej także granice zakresu, a nagłówek modułu (`registry.py:13-14`) mówi „whose value or range it changes”, więc dzisiejsze zachowanie mogło być zamierzone. Po poprawce F13 odmowa obejmuje też przywrócenie zakresu domyślnego domu przy takiej sprzeczności.
- **Fix A ⭐ Recommended**: Dla par porównywać tylko własną i obowiązującą wartość, w odmowie i przy wyborze pól błędu. Poprawić zdanie w nagłówku modułu, dodać test dla domu i strefy.
  - Strength: Zgodne z regułą N8 („wprowadzić ani zmienić sprzecznej pary”) i z tym, że para porównuje wartości; błąd nie wskazuje niezmienionego pola.
  - Tradeoff: Administrator zapisze sam zakres, a sprzeczność zostanie tylko w Naprawach.
  - Confidence: HIGH — mała zmiana w `_rejected` i `_errors`.
  - Blind spot: None significant.
- **Fix B**: Zostawić odmowę i dopisać do planu, że zakres też jest polem pary.
  - Strength: Każdy zapis parametru z pary wymusza wyjście ze sprzeczności.
  - Tradeoff: Błąd stoi przy polu wartości, którego nikt nie zmienił, a strefa blokuje zakres domu.
  - Confidence: MED — bez zmiany reguły, ale pole błędu trzeba by poprawić w fazie 4.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (propozycja `kod` odrzucona w kontroli klasy)
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Nie blokuje zakresu”). Przypadek, w którym zmiana zakresu przesuwa wartość uczoną, jest osobną uwagą F15

### F2 — Uczenie parametru staje, gdy jego wartość już leży poza zakresem

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Adherence
- **Location**: R/registry.py:756-759
- **Detail**: Plan każe przycinać zapis uczony do największego kroku i do zakresu i mówi „przycinany, a nie odrzucany”. Gdy wartość leży dalej od zakresu niż jeden krok, obu warunków nie da się spełnić naraz. Kod odmawia także wtedy, gdy wystarczyłby jeden krok (75 przy zakresie 80–90 i kroku 5). Zapis administratora takiego stanu nie utworzy (potwierdzone losowymi ciągami). Powstaje on po odczycie: uszkodzona wartość wraca do domyślnej, a obok został własny zakres strefy, albo aktualizacja zmienia wartość domyślną lub zakres domyślny w katalogu. Stan jest widoczny w `violations()`, więc faza 6 zgłosi go w Naprawach. Uczenie tego parametru stoi do ręcznej zmiany.
- **Fix A ⭐ Recommended**: Zostawić odmowę i dopisać wyjątek do planu i ADR 0003 (punkt 12).
  - Strength: Nie łamie ani kroku, ani zakresu; stan jest nienormalny i zgłoszony; bez zmiany kodu, a pierwsze uczenie powstaje w S-18.
  - Tradeoff: Parametr nie uczy się do reakcji administratora.
  - Confidence: MED — żaden kod produkcyjny jeszcze nie uczy wartości.
  - Blind spot: Jak często aktualizacje będą zmieniać zakresy w katalogu.
- **Fix B**: Przesuwać wartość w stronę zakresu, najwyżej o jeden krok na zapis.
  - Strength: Stan naprawia się sam, a skok nigdy nie przekracza kroku.
  - Tradeoff: Przez kilka zapisów wartość uczona leży poza zakresem, a wartość domyślna wstawiona po uszkodzeniu staje się uczona.
  - Confidence: MED — kilka linii w `change_learned` i testy.
  - Blind spot: Zachowanie razem z zakresami stref (F3).
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Czeka na administratora”)

### F3 — Uczenie domu może oddalić strefę od jej zakresu, choć administratorowi ten sam zapis jest odmawiany

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Adherence
- **Location**: R/registry.py:765-771, 786-787
- **Detail**: Plan mówi bez wyjątku: „Uczona wartość domu jest przycinana także do własnych zakresów stref, które ją dziedziczą”. Kod pomija strefę, której zakres już nie obejmuje bieżącej wartości. Odtworzone uruchomieniem: strefa ma zakres 85–90 i czyta z domu 75; uczenie domu do 70 przechodzi, a zapis 70 przez administratora jest odrzucony z nazwą strefy. Zachowanie przypina test `test_zone_range_that_already_leaves_out_the_value_does_not_hold_the_home`.
- **Fix A ⭐ Recommended**: Uczenie domu nie oddala się od zakresu takiej strefy: ruch w jej stronę przechodzi, ruch w przeciwną zatrzymuje się na bieżącej wartości.
  - Strength: Zapis uczony nigdy nie pogłębia naruszenia, tak jak zapis administratora.
  - Tradeoff: Jedna zapomniana strefa wstrzymuje uczenie domu w jednym kierunku.
  - Confidence: MED — mała zmiana w `change_learned` i jednego testu.
  - Blind spot: Dwie strefy z zakresami po przeciwnych stronach zatrzymają uczenie całkiem.
- **Fix B**: Zostawić kod i dopisać wyjątek do planu i ADR.
  - Strength: Naruszenie jednej strefy nie blokuje domu.
  - Tradeoff: Strefa oddala się od swojego zakresu bez udziału administratora.
  - Confidence: HIGH — bez zmiany kodu.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Nie może oddalać”)

### F4 — Jedna uszkodzona strefa kasuje cały rejestr, a brak całej sekcji przechodzi bez śladu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/registry.py:1028-1029, 1041-1043, 816-823
- **Detail**: Dwa przeciwne zachowania przy popsutej strukturze pliku, oba odtworzone uruchomieniem. (1) Zapis jednej strefy nie jest obiektem: cały rejestr wraca do wartości domyślnych, więc granica bezpieczeństwa domu 24,0 staje się 26,5, choć mapa planu mówi „błędna pozycja pomija tylko siebie”. (2) W pliku nie ma sekcji domu: granica też wraca do 26,5, ale wynik nie ma ani znacznika odtworzenia, ani listy pominiętych, ani wpisu w logu, więc faza 6 nie ma czego zgłosić (ADR 0003 punkt 14 obiecuje zgłoszenie). Taki plik powstaje tylko po ręcznej edycji albo błędzie przyszłego zapisu. Oba zachowania są przypięte testami. Lista pominiętych nie umie dziś opisać całej strefy, bo wymaga nazwy parametru, a faza 3 utrwali jej kształt.
- **Fix A ⭐ Recommended**: Uszkodzona strefa przepada sama i trafia na listę pominiętych bez nazwy parametru; brak sekcji domu albo stref to plik o złej budowie.
  - Strength: Uszkodzenie jednej strefy nie zmienia granicy bezpieczeństwa domu, a utrata sekcji jest zgłoszona.
  - Tradeoff: Lista dostaje drugi rodzaj wpisu, a faza 3 musi rozstrzygnąć, co go zdejmuje (zatwierdzenie dowolnej grupy tej strefy).
  - Confidence: MED — zmiana kontraktu przed jego utrwaleniem.
  - Blind spot: Tekst zgłoszenia w fazie 6.
- **Fix B**: Każda zła struktura, także brak sekcji, odtwarza cały rejestr.
  - Strength: Jedna prosta reguła; stary plik zostaje odłożony i zgłoszony.
  - Tradeoff: Błąd w jednej strefie nadal kasuje ustawienia domu.
  - Confidence: HIGH — dwie linie i dwa testy.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Tylko ta strefa”)

### F5 — Obowiązująca wartość może się zmienić, a numer wersji rejestru zostaje ten sam

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Architecture
- **Location**: R/registry.py:1047-1054
- **Detail**: Wartość zmienia się bez zapisu w dwóch przypadkach: odczyt pomija uszkodzoną pozycję albo nowa wersja integracji ma inną wartość domyślną. Odtworzone: plik z wersją 12 i uszkodzonym horyzontem daje wersję 12 z wartością 75. Przyjęte założenie planu mówi „Z numeru wersji da się odtworzyć wartości z okresu objętego historią”, a wektory mają zapisywać wersję parametrów (FR-018). Dane sprzed zmiany i po niej miałyby ten sam numer. Odbiorca numeru powstanie dopiero w S-11.
- **Fix A ⭐ Recommended**: Uszkodzenie wykryte przy odczycie tworzy w fazie 3 nową wersję z wpisem w historii i nowym pochodzeniem, a S-11 zapisuje obok wersji parametrów także wersję integracji.
  - Strength: Numer wersji zawsze oznacza jeden zestaw wartości, a kształt pliku ustala się przed fazą 3.
  - Tradeoff: Nowe pochodzenie w regułach, dopisek w planie fazy 3 i w roadmapie S-11.
  - Confidence: MED — nie ma jeszcze kodu, który czyta numer.
  - Blind spot: Ile razy ta sama uszkodzona pozycja mogłaby podnieść wersję; musi tylko raz.
- **Fix B**: Zostawić i zapisać ograniczenie w ADR 0003.
  - Strength: Bez zmiany kodu.
  - Tradeoff: Wektory z okresu uszkodzenia są opisane błędnymi ustawieniami.
  - Confidence: HIGH — zachowanie dzisiejsze.
  - Blind spot: None significant.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Zawsze jeden zestaw”). W tej fazie czysta reguła, wywołanie i zapis w fazie 3

### F6 — Odczyt pliku przyjmuje wartość uczoną dla twardej granicy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/registry.py:887
- **Detail**: Zapis uczony twardej granicy jest odrzucany (`registry.py:749-750`), a zakres przy twardej granicy odczyt uznaje za uszkodzenie (`registry.py:896-897`), ale pochodzenia „uczona” przy twardej granicy nie sprawdza. Odtworzone: tolerancja 0,8 z pochodzeniem „uczona” wchodzi bez śladu. Reguła N3 planu: „Parametr twardy nie przyjmuje zapisu uczonego”. Stan wymaga ręcznej edycji pliku albo zmiany roli parametru w nowej wersji.
- **Fix**: Dla parametru bez uczenia nie dopuszczać pochodzenia „uczona”; pozycja trafia na listę pominiętych jak zakres przy twardej granicy.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F7 — Uczona wartość domu równa domyślnej zostaje w pliku, choć ADR mówi o samych odstępstwach

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Architecture
- **Location**: R/registry.py:781; docs/adr/0003-rejestr-parametrow-pracy.md punkt 7
- **Detail**: ADR 0003: „Plik trzyma tylko wartości i zakresy inne niż domyślne”. Uczenie, które sprowadza wartość do domyślnej, zostawia ją w pliku jako uczoną, więc nowa wartość domyślna z aktualizacji do domu nie dotrze. Kod jest celowy (test `test_learned_value_equal_to_the_default_stays_stored_as_learned`) i potrzebny: domyślna ochrona masy (20) i próg weta (0) leżą na dolnej granicy zakresu, więc bez zapisanej pozycji dojście uczenia do granicy nie byłoby zgłoszone.
- **Fix**: Zostawić kod i dopisać wyjątek jednym zdaniem w ADR 0003 (punkt 7), w regule N1 planu i w nagłówku modułu.
- **Klasa**: wlasciciel
- **Decision**: FIXED (właściciel 2026-12-23: „Zapisywać”)

### F8 — Testy nie pilnują ruchu wartości uczonej w dół zakresu ani tego, że strefy nie ograniczają się nawzajem

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:657, 762, 772; tests/test_parameters.py
- **Detail**: Mutacje, które przeszły wszystkie testy: przesunięcie wartości uczonej zawsze na górną granicę oraz usunięcie dolnego ograniczenia zakresem strefy. Trzecia luka (zakres jednej strefy ogranicza uczenie innej) wynika z czytania testów. Kod działa dziś poprawnie.
- **Fix**: Trzy testy: zakres podniesiony ponad wartość uczoną daje dolną granicę; uczenie domu w dół staje na dolnej granicy strefy; zakres z2 nie ogranicza uczenia z1.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F9 — Testy nie pilnują, że zakres strefy równy domyślnemu zostaje własny i że zapisane zero jest wartością

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:619, 885; tests/test_parameters.py
- **Detail**: Obie mutacje przeszły testy. Bez warunku o domu strefa z wpisanym zakresem 60–90 dostałaby zakres domu 70–80. Przy odczycie, który traktuje zero jak brak, wyłączone wyprzedzenie (0) wróciłoby do 20 min po restarcie. To klasy danych reguły N1. Kod działa dziś poprawnie.
- **Fix**: Dwa testy: zakres strefy równy domyślnemu przy innym zakresie domu oraz odczyt zapisanego zera.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F10 — Testy nie pilnują historii przy przesunięciu wartości strefy i przy zapisie wartości razem z zakresem

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:697, 709-715; tests/test_parameters.py
- **Detail**: Mutacja, która pomija strefy przy zbieraniu wpisów, przeszła testy: uczona wartość strefy zmieniłaby się bez wpisu w historii i bez nowej wersji pozycji. Podwójny wpis przy zmianie wartości i zakresu jednym zapisem też nie jest sprawdzany (z czytania testów). Kod działa dziś poprawnie.
- **Fix**: Asercja dokładnej historii w obu przypadkach, a w pierwszym także wersji pozycji strefy.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F11 — Testy nie pilnują, że cudzy zapis nie przesuwa wartości uczonej strefy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:653; tests/test_parameters.py
- **Detail**: Mutacja przeszła testy. Strefa ma uczoną wartość, która już leży poza niezmienionym zakresem (np. po aktualizacji). Zmiana samej wartości domu ma jej nie ruszać: plan przesuwa wartość uczoną tylko przy zawężeniu zakresu. Kod działa dziś poprawnie.
- **Fix**: Test: taka strefa zachowuje wartość po zmianie wartości domu.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F12 — Testy nie pilnują, że błąd nazywa i dom, i strefę, gdy zapis psuje parę w obu miejscach

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:432; tests/test_parameters.py
- **Detail**: Mutacja przeszła testy. Bez tego warunku administrator zobaczy tylko błąd domu, a o strefie dowie się po następnej próbie. Plan: „błąd podaje strefę”. Kod działa dziś poprawnie.
- **Fix**: Test z dokładną parą błędów: puls domu 60 przy ochronie masy 20 w domu i 25 w strefie.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F13 — Wpisanie w domu wartości domyślnej nie usuwa uczonej wartości, która jest jej równa

- **Severity**: 🔵 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: R/registry.py:603-607, 615-623
- **Detail**: Plan: „Wartość równa domyślnej w domu usuwa pozycję”. Porównanie z bieżącą wartością stoi przed sprawdzeniem domyślnej, więc pozycja uczona zostaje. Odtworzone. Skutek jest mały, bo formularz fazy 4 wyśle tylko różnice.
- **Fix**: Zamienić kolejność obu sprawdzeń, tak samo dla zakresu, i dodać test.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F14 — Uszkodzona historia daje osobne ostrzeżenie na każdy wpis

- **Severity**: 🔵 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/registry.py:1008-1013
- **Detail**: Tysiąc nieczytelnych wpisów to tysiąc identycznych linii w logu przy starcie, bez liczby.
- **Fix**: Jedno ostrzeżenie po pętli, z liczbą pominiętych wpisów.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F15 — Stara sprzeczność nadal blokuje zmianę zakresu, gdy ta zmiana przesuwa wartość uczoną

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Adherence
- **Location**: R/registry.py:736-737, 431-447 (po poprawkach)
- **Origin**: delta
- **Detail**: Zmiana zakresu, który nie obejmuje już wartości uczonej, przesuwa ją na najbliższą granicę. Dla sprzecznej pary to zmiana wartości, więc zapis jest odrzucany. Odtworzone: minimalny puls domu 40 min, uczona ochrona masy 25 min, administrator zmienia tylko zakres ochrony masy na 30–50. Odmowa stoi przy polu wartości, którego nikt nie zmienił. Tak samo strefa z wartością uczoną blokuje zakres domu. Decyzja do F1 mówi naraz „nie blokuje zakresu” i „porównuj tylko wartości”, a tu te dwa zdania dają różny wynik. Zachowanie jest takie samo jak przed poprawkami.
- **Fix A ⭐ Recommended**: Dla sprzeczności, która istniała wcześniej, nie liczyć przesunięcia wartości uczonej jako zmiany pary. Nowa sprzeczność powstała przez przesunięcie nadal odrzuca zapis.
  - Strength: Zmiana samego zakresu przechodzi zawsze, gdy sprzeczność jest stara; błąd nie wskazuje niezmienionego pola.
  - Tradeoff: Zawężenie zakresu może pogłębić sprzeczność (25 → 22 przy zakresie 20–22), a przypominają o niej tylko Naprawy. Wyjątek trzeba dopisać do reguły N8.
  - Confidence: MED — mała zmiana w `change_by_administrator` i testy dla domu i strefy.
  - Blind spot: None significant.
- **Fix B**: Zostawić odmowę i dopisać wyjątek do reguły N8 planu i ADR 0003 (punkt 13).
  - Strength: Żaden zapis nie zmienia wartości w sprzecznej parze, chyba że ją kończy.
  - Tradeoff: Błąd stoi przy polu wartości, którego nikt nie zmienił, a strefa może zablokować zakres domu.
  - Confidence: HIGH — bez zmiany kodu.
  - Blind spot: Tekst błędu w formularzu fazy 4.
- **Klasa**: wlasciciel
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Przepuścić zapis”)

### F16 — Testy nie pilnują, że nowy zakres, który nadal pomija wartość, jest odrzucany

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:401-447 (po poprawkach)
- **Origin**: delta
- **Detail**: Cztery mutacje funkcji dodanych przy F1 (`_value_changed`, `_range_changed`) przeszły wszystkie testy. Kod działa poprawnie.
- **Fix**: Testy: zmiana na zakres, który nadal pomija wartość (dom, strefa, zakres czytany z domu, zakres równy zakresowi domu), oraz strefa wpisująca wartość równą odziedziczonej przy sprzecznej parze.
- **Klasa**: część poprawki F1 („Kod i testy”)
- **Decision**: FIXED

### F17 — Zdanie o jedynym wyjątku od zapisu samych odstępstw pomijało strefy

- **Severity**: 🔵 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Architecture
- **Location**: docs/adr/0003-rejestr-parametrow-pracy.md punkt 7; plan.md reguła N1; R/registry.py:8-13
- **Origin**: delta
- **Detail**: Strefa zachowuje każdą wpisaną wartość, także równą domyślnej, a zdanie dopisane przy F7 mówiło o jednym wyjątku.
- **Fix**: Dopisać zdanie o strefie w trzech miejscach.
- **Klasa**: część poprawki F7
- **Decision**: FIXED

### F18 — Opis zgłoszenia w fazie 6 mówił, że czyszczenie stref go nie zdejmuje

- **Severity**: 🔵 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: plan.md, faza 6, zgłoszenia i testy
- **Origin**: delta
- **Detail**: Według decyzji do F4 wpis znika razem ze strefą, więc zdanie było prawdziwe tylko dla innych stref.
- **Fix**: „Czyszczenie innych stref”, a wpisy usuniętej strefy znikają razem z nią.
- **Klasa**: część poprawki F4
- **Decision**: FIXED

### F19 — Testy nie pilnują dwóch zachowań obok wyjątku dla przesuniętej wartości

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:432-450, 836 (po poprawce F15)
- **Origin**: delta
- **Detail**: Dwie mutacje przeszły testy: reguła wartości w zakresie liczona przed przesunięciem oraz zapis uczony, który pogłębia starą sprzeczność. Kod działa poprawnie.
- **Fix**: Dwa testy: zakres domu, który oddala wartość od zakresu strefy, jest odrzucany; uczenie nie pogłębia sprzeczności.
- **Klasa**: część poprawki F15
- **Decision**: FIXED

Pozostałe drobne: porównanie z naruszeniami sprzed zapisu (R/registry.py:413-420) jest dziś zbędne logicznie, ale wprost wyraża regułę planu, więc zostaje; brak testu, że odmowa zakresu dla nieznanego miejsca wskazuje pole zakresu (R/registry.py:682) i że `true` w historii jest uszkodzeniem (R/registry.py:948); brak testu, że odmowa uczenia powyżej zakresu podaje górną granicę, uzupełniony razem z F2; plan nie mówi, czy wartość uczona wpisana ponownie przez administratora razem z węższym zakresem zostaje uczona (dziś zostaje i jest przesuwana na granicę).

odsiane przez ustalenia: brak

Przegląd delty (świeży agent, poprawki F6 i F8–F14): brak uwag.

## Zastosowane automatycznie

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F6 — odczyt przyjmuje wartość uczoną dla twardej granicy | kod | R/registry.py:749-750, 896-897 (przed) | R/registry.py: źródła z `_VALUE_SOURCES` dla każdego parametru → bez „uczona”, gdy parametr nie ma uczenia (`_HARD_LIMIT_SOURCES`) | test_learned_value_of_a_hard_limit_damages_the_position: czerwony przed, zielony po; test_hard_limit_moved_from_the_entry_options_is_read: zielony (pilnuje migracji) | przywróć `_VALUE_SOURCES` w `_read_position` i usuń stałą oraz oba testy |
| F8 — ruch wartości uczonej w dół zakresu bez testu | kod | R/registry.py:657, 762, 772 (przed) | tylko testy | test_range_raised_above_the_learned_value_moves_it_to_the_lower_bound, test_learned_home_value_stops_at_the_lower_bound_of_a_zone_too, test_learned_value_of_a_zone_is_not_held_by_the_range_of_another_zone: padają na mutacji, zielone na kodzie | usuń te testy |
| F9 — zakres strefy równy domyślnemu i zapisane zero bez testu | kod | R/registry.py:619, 885 (przed) | tylko testy | test_zone_range_equal_to_the_default_beats_the_range_of_the_home, test_stored_zero_is_read_as_a_value: padają na mutacji, zielone na kodzie | usuń te testy |
| F10 — historia przesuniętej wartości strefy i zapisu wartości z zakresem bez testu | kod | R/registry.py:697, 709-715 (przed) | tylko testy | test_narrowed_home_range_records_the_moved_value_of_a_zone, test_value_and_range_changed_together_are_one_record: padają na mutacji, zielone na kodzie | usuń te testy |
| F11 — cudzy zapis a wartość uczona strefy bez testu | kod | R/registry.py:653 (przed) | tylko test | test_write_of_the_home_value_does_not_move_a_learned_value_of_a_zone: pada na mutacji, zielony na kodzie | usuń ten test |
| F12 — błąd dla domu i strefy naraz bez testu | kod | R/registry.py:432 (przed) | tylko test | test_home_change_that_breaks_a_pair_in_the_home_and_a_zone_names_both: pada na mutacji, zielony na kodzie | usuń ten test |
| F13 — wartość domyślna nie usuwa równej jej wartości uczonej | kod | R/registry.py:603-607, 615-623 (przed) | R/registry.py `_edited`: porównanie z bieżącą wartością, potem z domyślną → najpierw domyślna, potem bieżąca; tak samo dla zakresu | test_default_typed_over_an_equal_stored_value_removes_it, test_default_range_typed_over_an_equal_stored_range_removes_it: czerwone przed, zielone po | zamień kolejność z powrotem i usuń oba testy |
| F14 — osobne ostrzeżenie na każdy uszkodzony wpis historii | kod | R/registry.py:1008-1013 (przed) | R/registry.py `_read_history`: ostrzeżenie w pętli → jedno po pętli, z liczbą | test_damaged_history_is_logged_once_with_the_number_of_records: czerwony przed, zielony po | przywróć ostrzeżenie w pętli i usuń test |

Po poprawkach: lint, format i typy zielone (19 plików), testy obszaru 333 zielone (przed: 319), drzewo c4b5e0ca8b2dc54152d317e24839a2cd6bb69b98. Powtórzone mutacje: żadna z opisanych w F8–F12 nie przechodzi testów. Powtórzone losowe ciągi zapisów: bez nowych naruszeń i wyjątków.

## Zastosowane po decyzjach właściciela

Baza: drzewo c4b5e0ca8b2dc54152d317e24839a2cd6bb69b98. Numery linii dotyczą kodu po poprawkach.

| Uwaga | Poprawka | Test |
|---|---|---|
| F1 | R/registry.py:401-447, 478-509: dla pary liczy się tylko własna i obowiązująca wartość, w odmowie i przy polach błędu | test_existing_contradiction_does_not_block_a_change_of_a_range, test_contradiction_is_shown_at_the_changed_value_and_not_at_the_range: czerwone przed, zielone po |
| F2 | plan (N3, założenia, faza 2), ADR 0003 punkt 12; kod bez zmian | test_learned_value_outside_its_range_waits_for_the_administrator: zielony przed i po, pada na mutacji zawsze dolnej granicy |
| F3 | R/registry.py:810-812: zakres, który pomija bieżącą wartość, kończy się na niej; plan (N3, M7, faza 2), ADR 0003 punkt 12 i konsekwencje | test_learned_home_value_only_moves_toward_the_range_of_a_zone_it_is_outside_of, test_zones_with_ranges_on_both_sides_stop_learning_of_the_home: czerwone przed, zielone po |
| F4 | R/registry.py:855-864, 1055-1097: uszkodzona strefa na liście bez nazwy parametru, brak sekcji to zła budowa; plan (N9, M9, fazy 2, 3 i 6), ADR 0003 punkt 14 | test_zone_damaged_as_a_whole_is_lost_alone i przypadki „no home”, „no zones”: czerwone przed, zielone po |
| F5 | R/registry.py:1100-1123: `record_skipped` i pochodzenie `damaged`; plan (N5, M9, założenia, fazy 2 i 3), ADR 0003 punkty 10 i 11, roadmapa S-11 | test_everything_skipped_at_one_reading_is_one_version, test_damage_recorded_once_makes_no_version_at_the_next_start: przed poprawką moduł testów nie importował się (brak funkcji), zielone po |
| F7 | ADR 0003 punkt 7 i konsekwencje, plan N1, nagłówek R/registry.py; kod bez zmian | test_learned_value_equal_to_the_default_stays_stored_as_learned: istniejący |
| F16 | tylko testy | test_new_range_that_still_leaves_out_the_value_is_refused, test_zone_cannot_take_over_the_contradicting_value_of_the_home: padają na czterech mutacjach, które wcześniej przeszły |

Po poprawkach: lint, format i typy zielone (19 plików), testy obszaru 358 zielone (przed: 333), drzewo 8c0da3b615932a87efd1009ecb92b8b9b74bf3f5. Przegląd delty zrobił świeży agent: 32 mutacje, 40 000 prób uczenia i 40 000 uszkodzonych plików bez wyjątku i bez złamania reguły. Ten sam agent potwierdził potem zamknięcie F16–F18: padają wszystkie 32 mutacje.

F15 poprawiona po osobnej odpowiedzi właściciela (baza: drzewo 8c0da3b615932a87efd1009ecb92b8b9b74bf3f5): w R/registry.py `_changed_members`, `_rejected` i `_errors` dostają osobno stan wpisany i stan po przesunięciu wartości uczonych, a para liczy tylko wartości wpisane. Plan N8 i faza 2 opisują wyjątek, ADR 0003 punkt 13 zgadza się z kodem bez zmian. Testy test_existing_contradiction_does_not_block_a_range_that_moves_a_learned_value, test_range_that_moves_a_learned_value_into_a_new_contradiction_is_refused i test_typed_value_that_keeps_a_contradiction_is_refused_also_with_a_range: czerwone przed, zielone po. Drugi przegląd delty (świeży agent): 400 000 losowych zapisów różni się od poprzedniej wersji tylko tam, gdzie zakres przesunął wartość uczoną; jedna uwaga o testach (F19), poprawiona. Końcowy stan: lint, format i typy zielone, pełny pytest 638 zielonych, drzewo 50af9ff4ae82a5713af5c6a5ca57b398abd3340a.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N1 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F9 |
| N2 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F11 |
| N3 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F2 |
| N8 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F1 |
| N5 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: nie sprawdzono: limit |
| N10 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: nie sprawdzono: limit |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| E1 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: niezacommitowane zmiany | klasy danych N1 |
| E2 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F9 | klasy danych N1 |
| E3 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: niezacommitowane zmiany | klasy danych N2 |
| E4 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F1 | klasy danych N8 |
| E6 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F10 | klasy danych N5 |
| E7 | faza 2 | 9fb907ee078a97a32c025499de9ebd358faadb42 | brak dowodu: uwaga F2 | klasy danych N3 |
