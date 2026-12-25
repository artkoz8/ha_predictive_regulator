<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Podmienialne źródła wejść

- **Plan**: `context/changes/input-sources/plan.md`
- **Mode**: Deep
- **Date**: 2026-12-25
- **Verdict**: SOUND (przed poprawkami: REVISE)
- **Findings**: 0 critical, 8 warnings, 7 observations; wszystkie poprawione (F11–F15 z ponownego przeglądu różnicy)
- **Unchecked**: zachowanie z prawdziwym brokerem MQTT i siecią ZHA; sytuacja w produkcyjnym Home Assistant; formularze list w przeglądarce (kodu jeszcze nie ma); kontrola `ci` (repo nie ma pliku CI)

`R/` to `custom_components/predictive_regulator/`, `ha:` to kod Home Assistant 2026.12.2 w obrazie `termostat/ha-test:2026.12.2`. Numery wierszy planu w opisach F1–F10 dotyczą wersji sprzed poprawek.

## Verdicts

Po poprawkach; w nawiasie ocena pierwotna.

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | PASS (WARNING) |
| Lean Execution | PASS |
| Architectural Fitness | PASS (WARNING) |
| Blind Spots | PASS (WARNING) |
| Plan Completeness | PASS (WARNING) |

## Grounding

Ścieżki i symbole istnieją, brief↔plan zgodne, Progress↔fazy zgodne (29 z 29 pozycji ma identyczny tytuł). Przesłanki: 20 sprawdzonych, 16 potwierdzonych, 1 obalona (F9), 2 częściowo (F8), 1 obalona bez skutku dla planu (wiersz 146: podniesienie wersji wpisu nie psuje migracji offsetu, tylko wykonuje ją na pusto; żadna decyzja na tym nie stoi).

## Findings

### F1 — Zgłoszenie o milczącym czujniku znika, choć czujnik się nie odezwał

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: End-State Alignment
- **Location**: Faza 2 (ocena czujnika, migawka), Faza 4 (odczyt), Faza 5 (zgłoszenia), reguły N17 i N24
- **Detail**: Plan zgłasza „ciszę albo brak liczby dłużej niż limit” (wiersz 328), a za odczyt nie uznaje stanu „niedostępny” (wiersz 457). Czujnik milczy 3 godziny i ma zgłoszenie. Home Assistant oznacza go wtedy jako niedostępny. Brak liczby trwa minutę, a ostatniego odczytu już nie ma, więc żaden warunek nie zachodzi i zgłoszenie znika. Wraca po kolejnych 2 godzinach jako nowe, bez wyboru „Ignoruj”. ZHA domyślnie oznacza czujnik na baterię jako niedostępny po 6 godzinach (`ha:components/zha/helpers.py:1804`). Przeczy to kryterium K22 „Zgłoszenie znika, gdy czujnik się odezwie” i regule N24. Druga część tej samej luki: plan nie mówi, skąd bierze się „od kiedy jej brak” (wiersz 327). Podaje to tylko dla czujnika bez stanu (wiersz 471). Czas zmiany stanu z Home Assistant przesuwa się przy każdej nowej niemożliwej liczbie (−127, potem −126), więc taki czujnik nigdy nie dostałby zgłoszenia. Pamięć regulatora ginie przy przeładowaniu (`R/__init__.py:300`) i wtedy zgłoszenie też by zniknęło. Potwierdzone próbą w kontenerze. (spojnosc)
- **Fix**: Istniejące zgłoszenie o ciszy jest argumentem reguły, tak jak przy baterii: zostaje do pierwszego poprawnego odczytu (świeżego i z liczbą). Brak liczby liczy się od pierwszej oceny, która go zastała, bez przerwy do poprawnej liczby. Klasy danych N17 i N24 dostają: zgłoszenie, potem „niedostępny” od minuty; przeładowanie przy braku liczby; zmieniające się liczby niemożliwe.
  - Strength: spełnia K22 dosłownie; ten sam mechanizm plan ma już dla baterii (N14).
  - Tradeoff: po każdym przeładowaniu odliczanie braku liczby zaczyna się od nowa, więc nowe zgłoszenie może przyjść później.
  - Confidence: HIGH — ciąg zdarzeń wynika z treści planu i z próby na obrazie.
  - Blind spot: w domu właściciela czujniki nie miały w listopadzie włączonej dostępności (`research.md:260`), więc tam przypadek jest dziś rzadszy.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P12)

### F2 — Znak życia z urządzenia nadrzędnego wykracza poza decyzję właściciela

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: „Założenia do akceptacji”, wiersz pierwszy; Faza 4, odczyt z Home Assistant; reguła N4
- **Detail**: Właściciel wybrał „dowolny odczyt z tego samego urządzenia” (P9). Plan liczy też encje „jego urządzenia nadrzędnego” (wiersze 204 i 457), a w kolumnie „Kiedy przegrywa” nie podaje kosztu. Relację rodzic i dziecko ma nie tylko rozdzielone urządzenie Zigbee (`ha:components/zha/entity.py:149-153`), ale też płytka ESPHome z podłączonymi urządzeniami (`ha:components/esphome/entity.py:517-525`). Gdy płytka żyje i podaje własny odczyt, np. siłę sygnału, martwy czujnik pod nią nigdy nie zostanie uznany za milczący: jego stara liczba dalej steruje i nie ma zgłoszenia. W tym samym wierszu założenie mówi „z tej samej integracji”, a kontrakt fazy 4 „z tego samego wpisu integracji co czujnik” (wiersz 457); przy obu wariantach założenie trzeba zrównać z kontraktem, bo na nim stoi krok testów manualnych (wiersz 611). (rozszerzenie, spojnosc)
- **Fix A ⭐ Recommended**: Do znaku życia liczyć tylko własne urządzenie czujnika. Urządzenie nadrzędne zostaje źródłem poziomu baterii.
  - Strength: dosłownie P9; błąd idzie w bezpieczną stronę, bo sprawny czujnik najwyżej odpadnie i da zgłoszenie.
  - Tradeoff: czujnik wydzielony jako osobna część urządzenia, o stałej wartości, po 2 godzinach uchodzi za milczący, choć reszta urządzenia żyje.
  - Confidence: HIGH — relacja sprawdzona w kodzie trzech integracji.
  - Blind spot: nie sprawdzono, czy czujniki właściciela mają urządzenie nadrzędne.
- **Fix B**: Zostawić urządzenie nadrzędne i dopisać koszt do założeń oraz do ADR 0004.
  - Strength: mniej fałszywych zgłoszeń przy urządzeniach dzielonych na części.
  - Tradeoff: martwy czujnik pod żywą płytką nie wyjdzie na jaw nigdy, nie tylko do 2 godzin.
  - Confidence: MEDIUM — zależy od tego, jakie urządzenia trafią do domu.
  - Blind spot: jak wyżej.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P13)

### F3 — Alarm baterii może zniknąć, gdy słaba bateria chwilowo nie ma odczytu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Completeness
- **Location**: Faza 2, reguła baterii i migawka; reguły N13 i N15
- **Detail**: Reguła bierze „najniższy z poprawnych procentów, a bez procentów stan „słaba”” (wiersz 331). Mapa ma klasę danych „encja z 3% niedostępna, druga pokazuje 90%” (wiersz 103), ale nie podaje oczekiwanego wyniku. Według reguły najniższy poprawny poziom to wtedy 90%, więc alarm znika. Tak samo, gdy encja z procentami jest niedostępna, a encja tak/nie mówi „w porządku”. Kryterium K18 mówi, że chwilowo niedostępny odczyt nie usuwa alarmu. Migawka (wiersz 327) wie tylko, czy urządzenie ma encję baterii, więc reguła nie odróżni tych przypadków. (spojnosc)
- **Fix A ⭐ Recommended**: Migawka mówi też, czy któraś encja baterii jest teraz bez odczytu. Trwający alarm znika dopiero, gdy wszystkie encje baterii mają odczyt i żadna nie jest poniżej progu kasowania. N15 dostaje oczekiwany wynik: alarm zostaje.
  - Strength: K18 bez wyjątku.
  - Tradeoff: encja baterii, która już nigdy nie poda odczytu, trzyma alarm, dopóki administrator jej nie usunie albo nie wyłączy.
  - Confidence: HIGH — sprzeczność wynika z treści planu.
  - Blind spot: nie wiadomo, ile urządzeń ma dwie encje baterii.
- **Fix B**: Zostawić regułę i wpisać do N15 oraz do założeń, że przy kilku encjach decydują te, które mają odczyt.
  - Strength: nic nie wisi przez martwą encję.
  - Tradeoff: alarm potrafi zgasnąć, gdy słaby element zamilknie. Wyjątek od K18.
  - Confidence: HIGH — tak działa reguła w obecnym brzmieniu.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P15)

### F4 — Czujnik, który tylko wylicza wartość, uchodzi za pomiar

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: „Założenia do akceptacji” (wybrana wartość i pomiar), Faza 2 (rodzaj źródła), Faza 3 (pole listy), reguła N9
- **Detail**: Plan mówi „pomiarem jest tylko czujnik” (wiersz 324) i „Wartość wirtualna nigdy nie jest pomiarem” (N9), a przy tym założeniu „Nie znaleziono przypadku”, w którym przegrywa (wiersz 217). Taki przypadek jest. Czujnikiem regulatora może być każda encja o właściwej klasie, bez sprawdzenia pochodzenia (`R/installation.py:238-243`). Należą do nich czujnik temperatury z serwisu pogody (`ha:components/openweathermap/sensor.py:76-81`) oraz pomocniki Home Assistant, np. średnia albo szablon. Regulator poda ich wartość jako zmierzoną, więc w S-04 blokada może zamknąć zawór na podstawie szacunku. Przeczy to ADR 0001, punkt 5. (warunek-waznosci)
- **Fix A ⭐ Recommended**: Zostawić przyjmowanie takich encji i powiedzieć to wprost: w założeniu, w ADR 0004 i w opisie formularza czujnika („wybierz czujnik, który mierzy; wartość wyliczoną regulator potraktuje jak pomiar”).
  - Strength: bez nowych odmów; testy manualne planu używają pomocników szablonu.
  - Tradeoff: pilnuje tego administrator, nie kod.
  - Confidence: HIGH — Home Assistant nie oznacza, czy wartość jest zmierzona.
  - Blind spot: None significant.
- **Fix B**: Odrzucać encje znanych pomocników (szablon, średnia, pochodna, statystyka).
  - Strength: część pomyłek wychodzi już w formularzu.
  - Tradeoff: lista integracji w kodzie, nie łapie serwisu pogody, a testy manualne potrzebują innego źródła czujników.
  - Confidence: MEDIUM — nie sprawdzono pełnej listy integracji liczących wartości.
  - Blind spot: administrator może świadomie używać średniej z dwóch czujników w pokoju.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P14)

### F5 — Plan nie mówi, który czas jest czasem odczytu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Completeness
- **Location**: reguła N3; Faza 2, typ odczytu
- **Detail**: Wejście ma „czas odczytu ze strefą czasową” (wiersz 326). Gdy czujnik żyje dzięki wilgotności, są dwa czasy: ostatni odczyt z urządzenia i starsza chwila zapisu samej temperatury. Mapa zostawia pytanie bez odpowiedzi: „który czas jest czasem odczytu” (wiersz 91). Z tego pola skorzystają S-04, S-06 i S-11, więc wykonawca nie powinien zgadywać.
- **Fix A ⭐ Recommended**: Czas odczytu to ostatni odczyt z urządzenia, ten sam, po którym oceniana jest świeżość.
  - Strength: jedna definicja świeżości; migawka z fazy 2 już ma to pole.
  - Tradeoff: nie widać, że sama liczba jest starsza.
  - Confidence: HIGH — zgodne z P9 i ze zmianą ADR 0001 w fazie 1.
  - Blind spot: potrzeby uczenia w S-11 nie są jeszcze opisane.
- **Fix B**: Czas odczytu to chwila ostatniego zapisu tej jednej wielkości.
  - Strength: mówi prawdę o wieku liczby.
  - Tradeoff: poprawny odczyt może mieć czas starszy niż limit ciszy, więc następne kawałki muszą pamiętać, żeby nie liczyć z niego świeżości. Migawka dostaje dodatkowe pole.
  - Confidence: MEDIUM — nikt nie wskazał odbiorcy, który tego potrzebuje.
  - Blind spot: jak wyżej.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P15)

### F6 — Drugi plik `Store` mija się z opisem stosu, a faza dokumentów go nie poprawia

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Architectural Fitness
- **Location**: Faza 1, dokumenty i ADR 0004; Faza 4, historia zmian źródła
- **Detail**: Stos opisuje `context/foundation/tech-stack.md` (`CLAUDE.md`, „Granice”), a tam `Store` jest „na rejestr parametrów” (wiersz 72). Reguła `.claude/rules/integracja-ha.md` dopuszcza `Store` „tylko na małe dane (rejestr parametrów)”, a archiwa kieruje do SQLite. Plan dodaje drugi plik `Store` do około 300 kB (wiersz 618). Faza 1 nie wymienia `tech-stack.md`, a warianty ADR 0004 (wiersz 290) pomijają SQLite. Sam wybór ma precedens: rejestr parametrów też trzyma 1000 zmian w `Store` (`R/registry.py:64`).
- **Fix**: Faza 1 poprawia też `context/foundation/tech-stack.md`, sekcja „Dane” (`Store` także na historię zmian źródła), a ADR 0004 dostaje SQLite wśród rozważonych wariantów.
- **Decision**: FIXED (Fix; operator 2026-12-25, P15)

### F7 — Istniejący test wymaga odwrotnego zachowania niż nowy zapis nastawy

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Faza 3, testy; reguła N22
- **Detail**: Plan mówi: „`settings_options` dostaje dotychczasowe opcje i zmienia tylko nastawę” (wiersz 381). Test `test_offset_left_in_the_options_does_not_refuse_the_call` wymaga, żeby akcja usunęła z opcji pozostały klucz offsetu (`tests/test_services.py:290-302`). Próba w kontenerze potwierdziła, że test pada po zmianie. Plan wymienia plik, ale nie mówi, że to oczekiwanie się zmienia, więc wykonawca może uznać test za wykrytą regresję.
- **Fix A ⭐ Recommended**: Akcja zachowuje wszystkie pozostałe opcje. W fazie 3, punkt „Testy”, dopisać, że ten test zmienia oczekiwanie: pozostały klucz offsetu zostaje w opcjach, a akcja nadal go nie czyta.
  - Strength: jedna prosta reguła „zmienia tylko nastawę”; nowe opcje w kolejnych zmianach są bezpieczne same z siebie.
  - Tradeoff: ślad po starym ustawieniu może zostać w zapisie; nic go nie czyta.
  - Confidence: HIGH — migracja i tak usuwa te klucze (`R/__init__.py:269-276`).
  - Blind spot: None significant.
- **Fix B**: Akcja zachowuje listy źródeł, a stare klucze offsetu dalej usuwa. Test zostaje bez zmian.
  - Strength: zgodne z ADR 0003, punkt 8: offset znika z opcji.
  - Tradeoff: zapis nastawy zna nazwy kluczy, których już nikt nie używa.
  - Confidence: HIGH — zachowanie dzisiejszego kodu.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A; operator 2026-12-25, P15)

### F8 — Zła jednostka w danej testowej i dwa dowody, które nie dowodzą swojego twierdzenia

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: reguły N5 i N26; „What We're NOT Doing”, wpis o natychmiastowej reakcji
- **Detail**: (a) N5 podaje daną testową „0 lx (poprawne)” (`plan.md:93`), a ta sama reguła i kontrakt fazy 4 mówią „nasłonecznienie tylko w W/m²” (`plan.md:93, 458`), więc luksy zawsze odpadają. (b) N26: „`Store.async_remove` anuluje oczekujący zapis i czeka na trwający” (`plan.md:114`). To prawda tylko dla tego samego obiektu, a usunięcie wpisu tworzy nowy (`R/__init__.py:344`, `R/schema.py:429-435`). Naprawdę chroni oczekiwanie na zapisy przy wyładowaniu (`R/__init__.py:354-362`), które kontrakt fazy 4 przewiduje. (c) „regulator czyta rejestr przy starcie i w cyklu (`R/__init__.py:295-299`)” (`plan.md:181`): wskazane linie pokazują tylko start, a odczyt w cyklu dodaje dopiero faza 4. Decyzje planu pozostają słuszne. (spojnosc, warunek-waznosci)
- **Fix**: (a) „0 W/m² (poprawne)”; (b) dowód: usunięcie tworzy nowy obiekt `Store`, więc chroni oczekiwanie na zapisy przy wyładowaniu; (c) „czyta rejestr przy starcie (`R/__init__.py:295-299`), a od fazy 4 także w cyklu”.
- **Decision**: FIXED (poprawka automatyczna: oczywista odpowiedź). Przed i po: (a) „0 lx (poprawne)” → „0 W/m² (poprawne)”; (b) „`Store.async_remove` anuluje oczekujący zapis i czeka na trwający” → „usunięcie wpisu tworzy nowy obiekt `Store`, który nie czeka na zapis poprzedniego, więc chroni oczekiwanie na zapisy przy wyładowaniu”; (c) „czyta rejestr przy starcie i w cyklu” → „czyta rejestr przy starcie, a od fazy 4 także w cyklu”

### F9 — Wyłączenie o ukrytym odczycie opisuje zachowanie, które nie dotyczy każdego czujnika

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: „What We're NOT Doing”, wpis o uszkodzonym odczycie; „Skutki, które warto znać przed akceptacją”
- **Detail**: Plan mówi: „czujnik z klasą urządzenia po odczycie bez sensu zostawia poprzednią liczbę” (`plan.md:180`). Tak jest przy MQTT (`ha:components/mqtt/models.py:549`). Czujnik szablonu przechodzi na „nieznany” (`ha:components/template/sensor.py:231`) i odpada od razu. Skutek dla planu jest łagodny: część czujników odpada wcześniej, niż plan zapowiada. (warunek-waznosci)
- **Fix**: „czujnik z klasą urządzenia może po odczycie bez sensu zostawić poprzednią liczbę (tak robi MQTT: `ha:components/sensor/entity.py:673`, `ha:components/mqtt/models.py:549`)”, a w polu `zamyka`: „taki czujnik”.
- **Decision**: FIXED (Fix; operator 2026-12-25, P15)

### F10 — „Wejść, których już nie ma” nie mówi, kto o tym rozstrzyga

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Faza 4, historia zmian źródła
- **Detail**: „Przy starcie znika zapamiętane źródło wejść, których już nie ma” (`plan.md:484`). Model pomija strefę bez obiegu, choć strefa nadal jest zapisana (`R/installation.py:653-664`). Gdyby decydował model, chwilowo wykluczona strefa straciłaby zapamiętane źródło, a po naprawie historia pokazałaby zmianę „brak wartości” na czujnik zamiast braku zmiany. Dla parametrów ADR 0003, punkt 16 (`docs/adr/0003-rejestr-parametrow-pracy.md:42`), patrzy na podwpisy, nie na model.
- **Fix**: Dopisać: „decydują zapisane strefy i obiegi, nie model; wejścia domu istnieją zawsze”.
- **Decision**: FIXED (Fix; operator 2026-12-25, P15)

## Ponowny przegląd różnicy

Świeży agent przejrzał poprawki F1–F10 przed przeniesieniem szkicu. Pięć uwag dotyczyło zapisu poprawek, nie decyzji. Każda ma jedno rozwiązanie wynikające z decyzji właściciela, więc poprawki naniesiono od razu.

### F11 — Zapis poprawki baterii blokował też powstanie alarmu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: reguła N15, faza 2
- **Detail**: N15 mówiła, że brak odczytu jednej z kilku encji „nie tworzy” zgłoszenia, choć decyzja dotyczy tylko nieusuwania. Czujnik z baterią 3% i drugą, martwą encją baterii nie dostałby alarmu (K15).
- **Fix**: O powstaniu alarmu decydują encje, które mają odczyt; trzy nowe klasy danych.
- **Decision**: FIXED (Fix; dokończenie F3, P2 i P15; not re-reviewed)

### F12 — Odwrócony warunek zniknięcia alarmu baterii

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: reguła N14
- **Detail**: „Zostaje, dopóki wszystkie encje nie mają odczytu, a poziom nie dojdzie do 20%” kazało usunąć alarm przy 19,9%. Brakowało danych dla samego stanu tak/nie i dla wyłączenia niemej encji.
- **Fix**: Warunek zapisany wprost: znika, gdy wszystkie włączone encje mają odczyt i poziom to co najmniej 20%; dwie nowe klasy danych.
- **Decision**: FIXED (Fix; dokończenie F3, P7 i P15; not re-reviewed)

### F13 — Opis wyjątków przy zgłoszeniu o ciszy był za wąski

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: założenia, skutki, M12, ADR 0004 w fazie 1
- **Detail**: Plan wymieniał tylko restart Home Assistant. Stara liczba dostaje nowy czas także po ponownym połączeniu z brokerem i przeładowaniu integracji czujnika (`research.md:60-63`).
- **Fix**: Wszystkie miejsca wymieniają trzy przypadki oraz usunięcie czujnika, wymianę encji i wykluczenie z modelu.
- **Decision**: FIXED (Fix; dokończenie F1, P9 i P12; not re-reviewed)

### F14 — Opis w formularzu czujnika nie miał testu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 3, reguła N9
- **Detail**: Opis jest jedynym zabezpieczeniem przed podaniem blokadzie wartości wyliczonej, a żaden test go nie sprawdzał.
- **Fix**: N9 dostaje fazę 3 i test obecności opisu w obu krokach formularza (`tests/test_package.py`).
- **Decision**: FIXED (Fix; dokończenie F4, P14; not re-reviewed)

### F15 — Wyjątek przy ocenie czujnika mógł skasować alarm baterii

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 4, ocena w cyklu
- **Detail**: Plan nie mówił, co z trwającym alarmem baterii, gdy ocena czujnika rzuci wyjątek.
- **Fix**: Zgłoszenie zostaje bez zmian, jak przy braku odczytu; klasa danych w N15.
- **Decision**: FIXED (Fix; dokończenie F3, P7 i P15; not re-reviewed)

