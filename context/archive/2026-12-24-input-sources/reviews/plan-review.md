<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Podmienialne źródła wejść, faza poprawek przed MR (iteracja 1)

- **Plan**: `context/changes/input-sources/plan.md`
- **Scope**: tylko „Phase 6: Poprawki przed MR (iteracja 1)”, jej wiersze w `## Progress` i dwie nowe pozycje „What We're NOT Doing”. Raport o fazach 1–5 z 2026-12-25 jest w commicie 47494e6
- **Mode**: Deep
- **Date**: 2026-12-26
- **Verdict**: SOUND (przed poprawkami: REVISE)
- **Findings**: 0 critical 2 warnings 1 observations; wszystkie poprawione
- **Unchecked**: krok ręczny 6.7 w testowym HA (robi go tester po implementacji) · hassfest na kopii · test tekstu zgłoszenia (na kopii zmieniono tekst, testu tekstu nie napisano) · uruchomienie starszej wersji integracji (skutki powrotu sprawdzono w kodzie 5bf7d7c) · wskazana przez agenta z samego kodu droga do pliku z pustą historią bez wolnego dysku, gdy Home Assistant właśnie się zatrzymuje (`ha:helpers/storage.py:526-528`) · kontrola `ci` (repo nie ma pliku CI)

`R/` to `custom_components/predictive_regulator/`, `ha:` to kod Home Assistant 2026.12.2 w obrazie `termostat/ha-test:2026.12.2`.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | PASS |
| Lean Execution | PASS |
| Architectural Fitness | PASS |
| Blind Spots | PASS (przed poprawkami: WARNING) |
| Plan Completeness | PASS (przed poprawkami: WARNING) |

## Grounding

Grounding: 10/10 paths ✓, symbols ✓, brief↔plan ✓, Progress↔faza 7/7 ✓, premises: 6 confirmed / 3 refuted / 0 unsettled (obalone i jedno złe wskazanie linii: F3)

Faza mieści się w liście rozstrzygnięć właściciela (F1, F4, F7–F12 z przeglądu całości) i nie dodaje mechanizmu spoza niej.

Próba na kopii repo:

| Sprawdzenie | Wynik |
|---|---|
| Reguła zgłoszenia w kształcie z planu, nowy tekst, nowe testy z punktów 2, 3 i 4 | typy bez błędów; cały zestaw: 1515 testów zielonych i jeden czerwony przez błąd próby (złe wywołanie startu), po jego poprawieniu zielony |
| Test nastawy poleceniem z kryterium 6.3 | 100 na 100, kod 0 |
| Nowe testy na regule sprzed poprawki (6.4) | 6 czerwonych: 4 na poziomie reguły, 2 na poziomie zgłoszenia |
| Test nieudanego startu, gdy wyładowanie usuwa zgłoszenia czujników (6.5) | czerwony |

Reguła zgłoszenia o ciszy: nie znaleziono czujnika, który przez nią nigdy nie dostanie zgłoszenia. Sprawdzone: cisza całego urządzenia przy obecnej liczbie, restart, przeładowanie, trwające zgłoszenie, encja usunięta i wyłączona, liczby niemożliwe, stany na zmianę, zmiana limitu.

Zdania dla ADR 0002, ADR 0004 i PRD zgadzają się z kodem. Wyjątek od kolejności list temperatury wymaga danych uszkodzonych podwójnie: gdy strefa wypadła z modelu, jej lista nie zajmuje czujnika. Nie jest to uwaga.

## Findings

Delta re-review: not needed (no qualifying fix). Cytaty planu w opisach uwag pochodzą sprzed poprawek.

### F1 — Przyjętego opóźnienia zgłoszenia nie zapisuje żaden trwały dokument, a plan twierdzi, że PRD i ADR już mówią to samo

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 6, „Co z wcześniejszej części planu czyta się razem z F1”, czwarty punkt; punkt 6 „ADR 0004”
- **Detail**: Plan: „Bez zmian zostają też FR-037 oraz ADR 0004 pkt 7 i 17, bo mówią to samo co poprawiona reguła.” Następny akapit planu temu przeczy: czujnik, który milczał prawie cały limit i dopiero wtedy stał się niedostępny, „dostaje zgłoszenie do jednego limitu później niż dotąd”. PRD (`context/foundation/prd.md:177`) i ADR 0004 pkt 7 obiecują zgłoszenie dla czujnika, „który milczy albo nie podaje poprawnej liczby dłużej niż limit”. Przykład przy limicie 2 godzin: urządzenie odezwało się ostatnio o 10:00, a temperatura przeszła na „niedostępny” o 11:55. Według dokumentów zgłoszenie należy się tuż po 12:00, a poprawiona reguła da je około 14:00. ADR 0004 pkt 17 mówi tylko, od kiedy biegnie czas bez liczby. Decyzji P26 uwaga nie podważa. Po archiwizacji plan nie jest źródłem, więc czytelnik ADR uzna to działanie za błąd. (spojnosc)
- **Fix A ⭐ Recommended**: Dopisać jeden punkt w „Konsekwencjach” ADR 0004 i poprawić zdanie planu. Brzmienie: „Czujnik, który milczał krócej niż limit i dopiero wtedy stał się niedostępny, dostaje zgłoszenie do jednego limitu później. Bez poprawnej liczby liczy się tylko czas jej braku, a nie wcześniejsza cisza.”
  - Strength: skutek jest nazwany tam, gdzie stoją pozostałe skutki reguły; plik i tak zmienia ta faza.
  - Tradeoff: FR-037 zostaje ogólniejszy niż działanie.
  - Confidence: HIGH — skutek wynika z reguły i jest przyjęty w P26.
  - Blind spot: None significant.
- **Fix B**: Rozdzielić oba przypadki wprost w ADR 0004 pkt 17 i w FR-037.
  - Strength: PRD i ADR mówią dokładnie to, co robi kod.
  - Tradeoff: zmienia zaakceptowane wymaganie, żeby opisać rzadki przypadek.
  - Confidence: MEDIUM — brzmienia FR-037 nie przygotowano.
  - Blind spot: inne miejsca, które cytują FR-037.
- **Decision**: FIXED (Fix A; operator 2026-12-26, P31): plan ma nowy punkt „Konsekwencji” ADR 0004 i poprawione zdanie o FR-037 i pkt 7 i 17; PRD bez zmian

### F2 — Nowe zdanie roadmapy mówi nieprawdę o encji ukrytej

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 6, punkt 9 „Roadmapa (F11)”
- **Detail**: Plan: „Czujnik z encją przyjętą bez stanu (encja ukryta albo z integracji, która się nie załadowała): regulator traktuje go już jak czujnik bez odczytu, a po limicie ciszy zgłasza go w Naprawach.” Encja ukryta ma w Home Assistant zwykły stan. Przy starcie HA pomija tylko encje wyłączone (`ha:helpers/entity_registry.py:3029-3037`), a `ha:helpers/entity.py` ukrycia nie sprawdza. Regulator też go nie sprawdza (wyszukanie „hidden” w `R/*.py`: brak trafień) i czyta stan każdej włączonej encji (`R/schema.py`, `sensor_snapshot`). Ukryty, działający czujnik jest więc zwykłym źródłem bez zgłoszenia. Druga połowa nawiasu jest prawdziwa w skutku. Nawias pochodzi z obecnej roadmapy, ale dopiero nowe zdanie opisuje nim działanie regulatora. To samo błędne założenie mają ADR 0002, „Konsekwencje”, i roadmapa S-05. Oba miejsca są poza tą fazą. (warunek-waznosci)
- **Fix**: Brzmienie punktu 9: „Czujnik, którego encja nie ma stanu albo jest niedostępna, na przykład dlatego, że jej integracja się nie załadowała: regulator traktuje go już jak czujnik bez odczytu, a po limicie ciszy zgłasza go w Naprawach. Dla tego kawałka zostaje tylko zachowanie strefy z takim czujnikiem. — Owner: plan. Block: no.”
- **Decision**: FIXED (operator 2026-12-26, P32): nowe brzmienie punktu 9; ADR 0002 i S-05 zostają, poza zakresem

### F3 — Opisy dwóch przyjętych ryzyk pomijają skutek, mają nieprawdziwy warunek i złe wskazanie linii

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: „What We're NOT Doing”, dwie nowe pozycje
- **Detail**: Decyzji P29 uwaga nie podważa, dotyczy tylko opisu. (warunek-waznosci)
  1. Cofnięcie zegara, skutek. Plan zamyka tylko „zgłoszenie o ciszy przychodzi o tyle samo później”. Trwające zgłoszenie może też zniknąć razem z wyborem „Ignoruj” i wrócić później jako nowe. Przykład: czujnik z liczbą milczy 3 godziny, zegar cofa się o 2 godziny, więc odczyt ma znowu godzinę i jest ważny (`R/inputs.py:223-224`), a zgłoszenie jest usuwane (`R/issues.py:436-438`).
  2. Cofnięcie zegara, dowód. Plan: „czasy są w UTC […] (`R/inputs.py:205`)”. Pod tą linią stoi `return now if since is None else since`. Twierdzenie jest prawdziwe, ale dowodzą go miejsca, z których czasy pochodzą: `R/schema.py:476` (czas ostatniego odczytu), `ha:core.py:2542` i `:2550` (HA ustawia go w UTC) oraz `ha:helpers/event.py:1508` (czas cyklu).
  3. Zapis historii po nieudanym starcie. Plan: „po starcie zapisu nie ma w `async_setup_entry` znanego wyjątku”. Taki wyjątek jest znany: kod parametrów sam obsługuje przerwanie trwającego startu, czeka wtedy tylko na zapis parametrów i podnosi wyjątek dalej (`R/parameter_store.py:216-221`, wołane przy starcie po odczycie historii). Potrzebne są do tego naraz uszkodzony plik historii i strefa do usunięcia z pliku parametrów, więc przypadek dalej jest skrajnie rzadki.
- **Fix**: W pierwszej pozycji dopisać do pola „zamyka”: „trwające zgłoszenie może zniknąć razem z »Ignoruj« i wrócić jako nowe”, a `R/inputs.py:205` zamienić na cztery miejsca z punktu 2. W drugiej zastąpić warunek: „między startem zapisu a końcem startu wyjątek daje tylko przerwany start albo błąd dysku, i to przy uszkodzonym pliku historii oraz strefie usuwanej z pliku parametrów (`R/parameter_store.py:216-221`)”.
- **Kontrola oczywistości**: świeży agent nie potwierdził samej zamiany wskazania linii, bo pierwsza wersja podawała `ha:core.py:2002`, czyli tylko wartość zapasową. Numery są już poprawione, a uwaga idzie do właściciela.
- **Decision**: FIXED (operator 2026-12-26, P33): poprawione obie pozycje „What We're NOT Doing”; ryzyko nadal przyjęte, kod bez zmian
