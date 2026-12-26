<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Podmienialne źródła wejść

- **Plan**: context/changes/input-sources/plan.md
- **Scope**: Full plan (phases 1–5 of 5)
- **Range**: 5bf7d7c700466aae87717c4d171b493da0e5ef7f..c00d83f2799eb529e4ef7fec9ddffac82df436c0
- **Drzewo**: 0f08727d18f7e062f56bd4e5841c40b159a1cf7d (po iteracji 1 poprawek; przegląd całości: db13d882508d682208d8d5b618467cbf100cc321)
- **Date**: 2026-12-26
- **Verdict**: APPROVED
- **Findings**: 0 critical 4 warnings 12 observations (czternaście poprawionych, dwie przyjęte jako ryzyko, 0 czeka na decyzję)
- **Pętla poprawek**: iteracja 1 z 3 · stan: `petla-poprawek.md` · otwarte blokujące i ważne: 0 · koniec: brak uwag
- **Przebiegi**: A: poprawnosc, testy, reguly · B: wydajnosc, operacje, wspolbieznosc · C: cykl-zycia, bledy, bezpieczenstwo · niezmienniki: N17, N14, N15, N13 · niezmienniki: N24, N18, N16, N11 · pozostałe 18 reguł: sesja przeglądu, celowe błędy na kopii
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0001–0004 (repo, śledzone), /Users/artkoz8/Projects/HA/CLAUDE.md, /Users/artkoz8/.claude/CLAUDE.md i /Users/artkoz8/.claude/rules/testy.md (poza repo)
- **Zasady fazy niesprawdzone**: —
- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii dotyczą commita c00d83f, a w tabeli „Zastosowane automatycznie” drzewa po poprawkach (163b1d91cecbbb7906bcfb4832b74596a61863ad). W uwagach F15 i F16 oraz w sekcji „Przegląd delty (iteracja 1)” numery dotyczą drzewa 0f08727d18f7e062f56bd4e5841c40b159a1cf7d. W obu tabelach pokrycia numery dotyczą commita z kolumny „SHA sprawdzenia”.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

Oceny są po iteracji 1 poprawek. Przed nią Safety & Quality i Success Criteria miały WARNING (F1 do F4). Pozycja ręczna 6.7 nie była częścią przeglądu delty: wykonał ją osobny tester z wynikiem pozytywnym (`evidence/manual-panel-test-phase6-2026-12-26.md`).

Każda planowana zmiana faz 1–5 jest w kodzie. Kroków wdrożeniowych plan nie ma i w zmianie nie ma ich śladu. Nowego wzorca, zależności ani migracji nie ma.

| Sprawdzenie | Wynik |
|---|---|
| Przed poprawkami (drzewo db13d882) | przejęte z fazy 5: lint, typy, 1502 testy, hassfest 0 błędnych integracji |
| Po poprawkach (drzewo 163b1d91) | lint, format i typy zielone (31 plików), 1507 testów zielonych, hassfest 0 błędnych integracji |
| Celowe błędy w kodzie, na kopiach | sesja przeglądu 56 z 56 wykrytych; przebiegi: A 130 z 139, cisza i bateria 42 z 45, trwałość i zakres zgłoszeń 32 z 33, zgodność z planem 9 z 9. Niewykryte zachowania są w F1, F2 i F3, pozostałe błędne wersje są równoważne albo bez wpływu na zachowanie |
| Po iteracji 1 (drzewo 0f08727d) | uruchomione na kopii w przeglądzie delty: lint, format i typy zielone (31 plików), 1517 testów zielonych, hassfest 0 błędnych integracji, test nastawy 100 na 100 przy ośmiu i 200 na 200 przy dwunastu przebiegach naraz |

## Findings

### F1 — Zgłoszenie o milczącym czujniku pojawia się czasem od razu, bez czekania na limit ciszy

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/inputs.py:227-230, razem z R/schema.py:475-481
- **Detail**: Ostatni odczyt urządzenia jest liczony tylko z encji, które mają teraz normalny stan (`and state.state not in _NO_READING`), a reguła zgłoszenia porównuje go z limitem także wtedy, gdy czujnik nie ma liczby (`for start in (sensor.last_report, missing_since)`). Gdy sama encja temperatury przechodzi na „niedostępny” albo „nieznany”, jej świeży odczyt wypada z rachunku i zostaje stary czas innej encji tego urządzenia, np. baterii, która od godzin pokazuje 100%. Próba na kopii: temperatura odzywała się co 5 minut przez 150 minut, potem przeszła na „niedostępny”, a zgłoszenie „nie daje poprawnego odczytu dłużej niż limit 120 min” pojawiło się w najbliższym cyklu. Tak samo dla „nieznany”. Gdy niedostępne są wszystkie encje urządzenia naraz, błędu nie ma. Wybór źródła działa poprawnie, bo czujnik bez liczby i tak ma odpaść od razu. PRD FR-037, ADR 0004 pkt 17 i przyjęte założenie planu (plan.md:216) mówią, że czas bez liczby biegnie od pierwszej oceny, która to zastała. Zdanie kontraktu fazy 2 (plan.md:353) wymienia „ciszę albo brak liczby” i samo tego przypadku nie rozstrzyga. Żaden test go nie sprawdza. Jak często zdarza się to w domu właściciela, nie sprawdzono. Klasa: regula (tryb cienia).
- **Fix A ⭐ Recommended**: Gdy czujnik nie ma poprawnej liczby, liczyć tylko czas bez liczby, a ciszę urządzenia tylko wtedy, gdy liczba jest. Test na poziomie reguły i test zgłoszenia.
  - Strength: zgodne z PRD, ADR 0004 i założeniem planu. Próba na kopii: błąd znika, 1506 testów zielonych.
  - Tradeoff: czujnik, który milczał prawie cały limit i dopiero wtedy przeszedł na „niedostępny”, dostaje zgłoszenie do 2 godzin później. Tak działa już dziś czujnik, którego urządzenie ma jedną encję.
  - Confidence: HIGH — zmiana jednej linii reguły, sprawdzona na kopii.
  - Blind spot: częstość przypadku u właściciela.
- **Fix B**: Zostawić i opisać w ADR 0004 i PRD.
  - Strength: bez zmiany kodu.
  - Tradeoff: krótka przerwa w łączności daje zgłoszenie z nieprawdziwym zdaniem o przekroczonym limicie, a potem znika.
  - Confidence: HIGH — zachowanie jest znane.
  - Blind spot: None significant.
- **Propozycja automatu**: poprawka-a
- **Decision**: FIXED (P26, Fix A; skutek uboczny opisany w ADR 0004 według P31)

### F2 — Brak testu, że awaria oceny jednego czujnika nie wstrzymuje zgłoszeń następnych

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/issues.py:474-476
- **Detail**: Test awarii oceny ma jeden czujnik. Wersja, która po awarii kończy pętlę (`break` zamiast `continue`), i wersja bez warunku przechodziły wszystkie testy. Pierwsza odcinałaby zgłoszenia wszystkim następnym czujnikom, druga pisałaby fałszywe błędy do dziennika w każdym cyklu. Kod działał poprawnie.
- **Fix**: Test z dwoma czujnikami, z których pierwszy stale rzuca wyjątek.
- **Decision**: FIXED (auto: kod)

### F3 — Brak testu zgłoszenia o ciszy rezerwy, gdy główne źródło działa

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_sensor_issues.py:357-394, egzekucja R/issues.py:474-477
- **Detail**: ADR 0004 pkt 7 i kryterium K23 każą pilnować rezerwy, z której regulator teraz nie korzysta. Jedyny test wyciszał wszystkie czujniki naraz. Wersja pomijająca rezerwę za działającym źródłem przechodziła wszystkie testy. Kod działał poprawnie.
- **Fix**: Test: pierwsze źródło się odzywa, rezerwa milczy ponad limit, zgłoszenie ma tylko rezerwa.
- **Decision**: FIXED (auto: kod)

### F4 — Test dwóch zmian nastawy pod rząd stał się niestabilny

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Success Criteria
- **Location**: tests/test_services.py:389 test_last_of_two_calls_in_a_row_wins, przyczyna R/source_history.py:257, odmowa R/__init__.py:196-200
- **Detail**: Test wywołuje akcję „ustaw nastawę” dwa razy bez przerwy. Pierwsza zmiana przeładowuje wpis, a drugie wywołanie w trakcie przeładowania dostaje odmowę „Predictive Regulator is not loaded”. Pod obciążeniem test padł 8 razy na 60 i 4 razy na 100, bez obciążenia 0 na 100, a na kodzie sprzed zmiany 0 na 100. Przyczyna: testy podmieniają magazyn plików na pamięć, więc przeładowanie kończyło się od razu, a nowe sprawdzenie, czy istnieje plik historii, idzie prawdziwym wątkiem. Zachowanie samego regulatora jest zastane: kod sprzed zmiany przy prawdziwym, wolnym dysku odmawia drugiego wywołania tak samo (próba na kopii). Odmowa jest jawna, a pierwsza zmiana zostaje. Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Zmienić tylko test: drugie wywołanie w trakcie przeładowania dostaje jawną odmowę, a po przeładowaniu wygrywa ostatnia nastawa.
  - Strength: test mówi prawdę o działaniu i przestaje zależeć od obciążenia komputera.
  - Tradeoff: odmowa w trakcie przeładowania zostaje, administrator powtarza wywołanie.
  - Confidence: MED — mechanizm odtworzony, testu nie napisano.
  - Blind spot: None significant.
- **Fix B**: Akcja czeka na koniec przeładowania i dopiero wtedy zapisuje nastawę.
  - Strength: dwa wywołania pod rząd zawsze działają.
  - Tradeoff: zmienia zachowanie akcji z wcześniejszej zmiany i wymaga reguły na przeładowanie, które się nie uda.
  - Confidence: LOW — rozwiązania nie sprawdzono.
  - Blind spot: zakleszczenie, gdy akcję woła coś, na co czeka przeładowanie.
- **Decision**: FIXED (P27, Fix A)

### F5 — Uszkodzony plik historii mógł trafić do dziennika w całości i zakryć nazwę kopii

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/source_history.py:116, :122, :128, wypisanie :264-270
- **Detail**: Gdy na miejscu listy zmian stał obiekt innego rodzaju, komunikat zawierał jego pełną treść, a nazwa odłożonej kopii stała dopiero za nią. Próba z 1000 zmian dała jeden wpis o długości 241 229 znaków.
- **Fix**: W trzech komunikatach podać rodzaj wartości zamiast treści; treść zostaje w kopii.
- **Decision**: FIXED (auto: kod)

### F6 — Opisy przy zapamiętanej liście formularza mówiły o liście pokazanej zamiast zapisanej

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: R/config_flow.py:388, :421-424, :472, :804
- **Detail**: Rzecz zostawiona przez przegląd fazy 3. Po odmowie zapisu zmienione pole trzyma wpis administratora, a formularz pamięta listę zapisaną. Kod był poprawny.
- **Fix**: Cztery opisy zgodne z kodem.
- **Decision**: FIXED (auto: kod)

### F7 — Gdy start wpisu się nie powiedzie, zgłoszenia czujników zostają ze stanem sprzed błędu, czego nic nie opisuje

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/__init__.py:329, :335-338
- **Detail**: Próba na kopii: czujnik miał oba zgłoszenia, przeładowanie skończyło się błędem dysku, potem czujnik podał 21 °C, a bateria 100%. Zgłoszenia zostały do udanego startu i pierwszego cyklu. HA ukrywa zgłoszenia tylko przy wpisie wyłączonym, nie przy błędzie. Strona integracji pokazuje w tym czasie błąd. Ocena: zgodne z decyzją. ADR 0004 pkt 16–17 i plan.md:233, 238 mówią, że zgłoszenie znika po poprawnym, świeżym odczycie, a bez działającego wpisu nikt go nie ocenia. Usuwanie przy błędzie skasowałoby „Ignoruj” i pamięć alarmu baterii. Skutku nie nazywa jednak żaden dokument ani test. Klasa: wlasciciel (treść ADR).
- **Fix**: Zdanie w „Konsekwencjach” ADR 0004 i jeden test. Kod bez zmian.
- **Decision**: FIXED (P28)

### F8 — ADR 0004 nie mówi, że powrót do starszej wersji gubi też limit ciszy i progi jakości

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md, ostatni punkt „Konsekwencji”
- **Detail**: Zdanie wymienia tylko czujnik nasłonecznienia i listy. Starsza wersja pomija nieznany parametr z ostrzeżeniem w dzienniku, a pierwszy zapis dowolnego parametru usuwa go z pliku (z odczytu kodu 5bf7d7c, bez uruchomienia). Limit wraca wtedy do 2 godzin bez zgłoszenia. Wpis usunięty w starszej wersji zostawia też plik historii. Klasa: wlasciciel (treść ADR).
- **Fix**: Uzupełnić to zdanie o limit, progi i plik historii.
- **Decision**: FIXED (P28)

### F9 — Żaden ADR nie mówi, co dzieje się z martwą pozycją listy i która rola czujnika wygrywa

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:27-33, docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md (pkt 10)
- **Detail**: Z ADR 0002 wynika, że martwe odwołanie wyklucza pozycję z modelu, z wyjątkiem pomieszczenia. W kodzie wypada tylko pozycja listy, a strefa albo obieg zostaje. Przy zapisanych dwóch rolach wygrywa pomieszczenie, potem podłoga, woda, temperatura zewnętrzna i nasłonecznienie. Obie zasady stoją tylko w planie, który po archiwizacji nie jest źródłem. Klasa: wlasciciel (treść ADR).
- **Fix**: Punkt w ADR 0002 pkt 6 i zdanie w ADR 0004 pkt 10.
- **Decision**: FIXED (P28; nasłonecznienia nie ma w kolejności ról, bo jego lista przyjmuje tylko osobny rodzaj czujnika)

### F10 — PRD podaje jeden warunek zniknięcia alarmu baterii, a kod i ADR mają trzy

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/foundation/prd.md:178 (FR-038), R/inputs.py:241-253
- **Detail**: PRD mówi tylko o powrocie do 20%. Zgłoszenie znika też przy stanie „w porządku”, gdy nie ma procentów, i gdy czujnik nie ma już włączonej encji baterii. Z samego PRD wynika, że alarm czujnika bez procentów nie znika nigdy. Zachowanie jest przyjęte (plan.md:220, 231). Klasa: wlasciciel (treść PRD).
- **Fix**: Dopisać oba warunki do FR-038.
- **Decision**: FIXED (P28)

### F11 — Roadmapa przypisuje następnemu kawałkowi wykrywanie czujnika bez stanu, które już działa

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/foundation/roadmap.md:186 (S-06)
- **Detail**: „a brak jej stanu obsługuje ten kawałek”. Czujnik bez stanu nie ma dziś odczytu, a po limicie ciszy dostaje zgłoszenie. Dla S-06 zostaje tylko zachowanie strefy. Klasa: wlasciciel (treść roadmapy).
- **Fix**: Zawęzić zdanie do zachowania strefy.
- **Decision**: FIXED (P28, brzmienie o encji bez stanu według P32)

### F12 — Po wydłużeniu limitu trwające zgłoszenie podaje nieprawdziwy czas ciszy

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/issues.py:446-447, R/translations/en.json:813
- **Detail**: Próba: czujnik niedostępny od 2 h 10 min ma zgłoszenie, administrator zmienia limit na 48 h. Zgłoszenie słusznie zostaje (P12), ale mówi „for longer than the silence limit of 2880 min”. Klasa: wlasciciel (brzmienie tekstu).
- **Fix**: Tekst mówi, że czujnik nie daje poprawnego odczytu, i osobno podaje obecny limit.
- **Decision**: FIXED (P29)

### F13 — Cofnięcie zegara systemu wydłuża odliczanie czasu bez liczby

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/inputs.py:205
- **Detail**: Próba: zegar cofnięty o 6 h, zgłoszenie po 485 minutach zamiast po około 125. Zmiana czasu letniego tego nie wywoła, bo czasy są w UTC. Odczyt „z przyszłości” jest celowo świeży. Klasa: wlasciciel.
- **Fix**: Zostawić jako przyjęte ryzyko. Alternatywa: gdy zapamiętana chwila leży w przyszłości, przyjąć obecną.
- **Decision**: ACCEPTED (przyjęte ryzyko, P29 i P33)

### F14 — Usunięcie wpisu po nieudanym starcie nie czeka na trwający zapis historii

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/source_history.py:283, R/__init__.py:403-404
- **Detail**: Potrzebne są naraz: zapis rozpoczęty przy starcie, wyjątek w dalszej części startu i dysk wolniejszy niż 10 s. Próba ze sztucznym wyjątkiem: plik z pustą historią wrócił po usunięciu wpisu, wbrew zdaniu ADR 0004 pkt 19. Naturalnego wyjątku w tym miejscu nie znaleziono. Klasa: wlasciciel.
- **Fix**: Zostawić jako przyjęte ryzyko. Alternatywa: przy wyjątku w starcie poczekać na zapisy.
- **Decision**: ACCEPTED (przyjęte ryzyko, P29 i P33)

### F15 — Nowy test nastawy zawiesza się, gdy akcja zacznie czekać na koniec przeładowania

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Origin**: delta
- **Location**: tests/test_services.py:419-420
- **Detail**: Limit 10 s obejmuje tylko czekanie na start (`async with asyncio.timeout(10)`, linie 416-417). Drugie wywołanie akcji (`await _set_setpoint(hass, 24.0, context)`) limitu nie ma, a start zwalnia dopiero blok `finally` za nim. Próba na kopii: akcja, która w trakcie przeładowania czeka na działający wpis, zamiast odmówić, zatrzymała ten test na ponad 60 s bez wyniku i przebieg trzeba było przerwać. Limitu czasu testów projekt nie ma (`pyproject.toml`, `[tool.pytest.ini_options]`). Skutek: ktoś, kto kiedyś wybierze odrzucony wariant „akcja czeka”, zobaczy zawieszony przebieg zamiast czerwonego testu z nazwą. Na dzisiejszym kodzie test działa. Klasa: kod.
- **Fix**: Objąć tym samym limitem czasu także drugie wywołanie, czyli cały odcinek od pierwszej zmiany do sprawdzenia opcji.
  - Strength: zepsute zachowanie daje czerwony test po 10 s.
  - Tradeoff: brak istotnego.
  - Confidence: HIGH — zawieszenie odtworzone; poprawki nie uruchomiono.
  - Blind spot: None significant.
- **Decision**: FIXED (właściciel 2026-12-26, pytania.md P34)

### F16 — Po niepowodzeniu test nastawy czasem zostawia zegar cyklu, a komentarz przy sprzątaniu mówi nieprawdę

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Origin**: delta
- **Location**: tests/test_services.py:424-426
- **Detail**: Komentarz mówi „A start still held would keep the teardown waiting after a failure”. Próba na kopii z celowo błędną asercją w trakcie wstrzymanego startu: bez zwolnienia startu 20 przebiegów na 20 kończyło się od razu i tylko jednym błędem, bo Home Assistant przerywa start przy zatrzymaniu. Ze zwolnieniem, ale bez czekania na koniec startu, 1 przebieg na 20 w serii i jedna wcześniejsza pojedyncza próba dały drugi błąd „Lingering timer … predictive_regulator cycle”, bo start kończył się już w czasie sprzątania. Ze zwolnieniem i czekaniem 20 na 20 było czystych. Skutek dotyczy tylko testu, który i tak padł: obok właściwej przyczyny pojawia się czasem mylący błąd. Klasa: kod.
- **Fix A ⭐ Recommended**: W bloku `finally` po zwolnieniu startu poczekać na jego koniec (`await hass.async_block_till_done()`) i poprawić komentarz.
  - Strength: niepowodzenie zostawia jeden błąd, właściwy.
  - Tradeoff: jedna linia więcej w teście.
  - Confidence: HIGH — 20 czystych przebiegów na 20.
  - Blind spot: None significant.
- **Fix B**: Usunąć blok `finally` i zostawić przerwanie startu Home Assistantowi.
  - Strength: mniej kodu, 20 czystych przebiegów na 20.
  - Tradeoff: test polega na tym, że sprzątanie pakietu testowego przerywa start.
  - Confidence: MED — zależy od zachowania tej wersji pakietu testowego.
  - Blind spot: zmiana zachowania w następnej wersji HA.
- **Decision**: FIXED (właściciel 2026-12-26, pytania.md P34)

Pozostałe drobne: trzy spostrzeżenia z przeglądu fazy 4 nie miały decyzji. Propozycja: poziom baterii podany encją `number` pomijać świadomie (w sprawdzonych integracjach HA 2026.12.2 to nastawy, np. limit ładowania) · brak testu pętli czekania na zapisy przyjąć (ten sam wzorzec co R/parameter_store.py:252) · rozmiar pliku 1000 zmian to około 490–510 kB, a plan.md:646 szacuje 300 kB.

## Świadome decyzje

Warunki ważności decyzji z wcześniejszych raportów:

- **Dwa nadmiarowe parametry przy sprawdzaniu ról zostają (faza 3, F12)** · confirmed: oba są w R/config_flow.py bez zmian
- **Dwie kopie pomocnika testów, który wstrzymuje zapis (faza 4, F8)** · confirmed: faza 5 nie dodała trzeciej kopii

Decyzje z tego przeglądu:

- **F13 — Cofnięcie zegara systemu wydłuża odliczanie czasu bez liczby** · ACCEPTED (P29, P33) · Why: bardzo rzadkie i nie dotyka sterowania; przyjęty jest też skutek, że trwające zgłoszenie może zniknąć razem z „Ignoruj” i wrócić jako nowe · Evidence: R/inputs.py:205, próba z zegarem cofniętym o 6 h (F13), plan.md:195 · Valid while: czasy są w UTC, a zegar serwera nie bywa cofany o godziny
- **F14 — Usunięcie wpisu po nieudanym starcie nie czeka na trwający zapis historii** · ACCEPTED (P29, P33) · Why: potrzebne są naraz trwający zapis, przerwany start i dysk wolniejszy niż 10 s; zostaje najwyżej plik z pustą historią · Evidence: R/source_history.py:283, próba ze sztucznym wyjątkiem (F14), plan.md:196 · Valid while: między początkiem zapisu historii a końcem startu nie dochodzi nowe miejsce, w którym start może się nie udać

## Zastosowane automatycznie

Klasę potwierdził świeży agent na drzewie db13d882; dla F5 i F6 z warunkami co do treści testu i dwóch zdań, które uwzględniono.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F2 — awaria oceny jednego czujnika | kod | R/issues.py:471-476, plan.md:500 | tests/test_sensor_issues.py: nowy test | test_failed_evaluation_of_a_sensor_stops_no_issue_of_another: czerwony przy `break` i bez warunku, zielony na kodzie | usuń test |
| F3 — milcząca rezerwa | kod | R/issues.py:474, ADR 0004 pkt 7 | tests/test_sensor_issues.py: nowy test | test_silent_reserve_has_an_issue_while_the_first_source_works: czerwony, gdy rezerwa jest pomijana, zielony na kodzie | usuń test |
| F5 — treść pliku w dzienniku | kod | R/source_history.py:116, :122, :128 | trzy komunikaty: `{raw!r}` → `{type(raw).__name__}`, komentarz nad `_mapping`; tests/test_source_history.py: nowy test | test_log_of_a_damaged_file_names_the_copy_without_whole_lists: 3 czerwone przed, zielone po | przywróć `{raw!r}`, usuń komentarz i test |
| F6 — opisy zapamiętanej listy | kod | R/config_flow.py:434, :455 | cztery opisy w R/config_flow.py | testu tekstu nie ma, zielony cały zestaw | przywróć opisy z c00d83f |

**Przegląd delty** (2026-12-26, świeży agent, który nie pisał poprawek; różnica db13d882..163b1d91): bez uwag. Błędne wersje komunikatów i pętli zgłoszeń wywracają nowe testy.

## Przegląd delty (iteracja 1)

- **Baza delty**: 163b1d91cecbbb7906bcfb4832b74596a61863ad
- **Drzewo**: 0f08727d18f7e062f56bd4e5841c40b159a1cf7d
- **Poza drzewem**: `context/foundation/prd.md` i `context/foundation/roadmap.md`, porównane z HEAD c00d83f
- **Data**: 2026-12-26, świeży agent, który nie pisał poprawek
- **Nowe uwagi**: 0 blokujących, 0 ważnych, 2 drobne (F15, F16)

**Reguła ciszy.** Reguła jest poprawna w każdym sprawdzonym przypadku: liczba świeża i stara, brak liczby, liczba niemożliwa, limit krótszy i dłuższy przy braku liczby, trwające zgłoszenie, restart i przeładowanie, encja usunięta, wyłączona i włączona ponownie. Próby na kopii przy limicie 120 minut i cyklu co 5 minut: czujnik milczący 115 minut, który potem stał się niedostępny, dostał zgłoszenie po dalszych 130 minutach, a czujnik tylko milczący po 125 minutach. To skutek przyjęty w P31.

**Celowe błędy na kopii.** Z 27 błędnych wersji testy wykryły 25. Jedna jest równoważna: zgłoszenie przy braku porównywanej chwili nie może wystąpić, bo czas braku liczby jest ustalany przed regułą, a czujnik z liczbą zawsze ma ostatni odczyt (R/input_monitor.py:145, R/schema.py:465-481). Jedna zawiesza test zamiast go wywrócić (F15). Stara reguła wywraca 6 testów, stary tekst zgłoszenia 1, a usuwanie zgłoszeń po nieudanym starcie tylko nowy test z F7.

**Dokumenty.** Brzmienia z planu stoją w plikach dosłownie, a zdania zgadzają się z kodem. Zdania o starszej wersji sprawdzono w kodzie 5bf7d7c: nieznany parametr jest pomijany przy odczycie i nie trafia do zapisu, a usunięcie wpisu kasuje tylko plik parametrów. ADR 0004 pkt 7 i 17 oraz FR-037 są ogólniejsze niż reguła i jej nie przeczą po przyjętym punkcie „Konsekwencji” (P31). Pkt 11 zostaje prawdziwy. Wzmianka o encji ukrytej w ADR 0002 i w roadmapie przy S-05 zostaje poza zakresem (P32).

**Tekst zgłoszenia.** Jest zrozumiały także przy encji usuniętej i wyłączonej: podaje ten powód i każe sprawdzić encję. Po zmianie limitu pokazuje nowy limit od następnego cyklu i nie twierdzi, jak długo trwa cisza.

## Pokrycie reguł mapy

Poprawki po przeglądzie są w commicie f647714. Zmieniły `R/config_flow.py` (opisy), `R/inputs.py`, `R/source_history.py`, `tests/test_inputs.py`, `tests/test_package.py`, `tests/test_sensor_issues.py`, `tests/test_services.py` i `tests/test_source_history.py`. Wiersze oparte na tych plikach mają SHA f647714: 2026-12-26, przy samoprzeglądzie, przeczytano na tym commicie wskazane w nich testy i miejsca egzekucji i poprawiono numery linii. N1 i N12 oraz K7 i K8 zostają przy c00d83f, bo ich pliki się nie zmieniły. Celowe błędy na kopii pochodzą z przeglądu całości i przeglądu delty, a po commicie ich nie powtarzano. Dla reguł sprawdzonych przez sesję każde miejsce egzekucji zostało wtedy zepsute i wykryte.

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N1 | całość | c00d83f2799eb529e4ef7fec9ddffac82df436c0 | `custom_components/predictive_regulator/installation.py:418`, `custom_components/predictive_regulator/installation.py:775`; `tests/test_installation_model.py:826` test_every_zone_circuit_and_the_home_have_an_input_with_a_list_of_their_own (dwa obiegi i dwie strefy); `tests/test_installation_model.py:857` test_configuration_stored_without_lists_gives_empty_inputs_and_no_issue (dane sprzed zmiany); `tests/test_subentry_flows.py:2620` test_zones_and_circuits_keep_their_own_lists_in_the_order_of_choosing (kolejność); `tests/test_options_flow.py:522` test_lists_of_the_home_keep_the_order_of_choosing (dom) |
| N2 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:181`, `custom_components/predictive_regulator/input_monitor.py:168`; `tests/test_inputs.py:184` test_source_without_a_valid_reading_is_passed_over; `tests/test_inputs.py:215` test_old_number_is_not_kept_when_every_source_turns_bad; `tests/test_input_cycle.py:94` test_input_takes_the_next_source_while_the_first_is_silent (powrót po jednym odczycie); `tests/test_input_cycle.py:115` test_input_without_a_good_source_says_no_value_and_keeps_no_old_number |
| N3 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:157`; `tests/test_inputs.py:56` test_reading_holds_value_quality_time_of_the_last_report_and_source; `tests/test_input_cycle.py:253` test_input_has_the_value_its_quality_the_time_of_reading_and_the_source; `tests/test_input_cycle.py:274` test_time_of_reading_is_the_latest_report_of_the_device (świeża wilgotność) |
| N4 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:143`, `custom_components/predictive_regulator/schema.py:457`; `tests/test_inputs.py:120` test_reading_is_valid_up_to_the_silence_limit (2 h); `tests/test_inputs.py:125` test_reading_older_than_the_silence_limit_is_no_reading (2 h 1 s); `tests/test_input_cycle.py:295` test_same_number_reported_again_keeps_the_sensor_alive; `tests/test_input_cycle.py:327` test_only_a_reading_of_the_own_device_keeps_a_sensor_alive (inny wpis, urządzenie nadrzędne); `tests/test_input_cycle.py:398` test_sensor_without_a_device_counts_only_its_own_reports |
| N5 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:132`, `custom_components/predictive_regulator/schema.py:431`, `custom_components/predictive_regulator/schema.py:443`; `tests/test_inputs.py:76` test_number_on_a_physical_limit_is_a_value; `tests/test_inputs.py:100` test_impossible_or_missing_number_is_no_reading; `tests/test_input_cycle.py:450` test_reading_needs_a_possible_number_in_a_known_unit (°F, K, inna jednostka) |
| N6 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:181`, `custom_components/predictive_regulator/input_monitor.py:52`; `tests/test_inputs.py:227` test_source_below_the_quality_threshold_is_passed_over; `tests/test_inputs.py:239` test_highest_quality_threshold_still_takes_a_sensor; `tests/test_input_cycle.py:496` test_threshold_of_a_quantity_refuses_low_quality_of_that_quantity_only |
| N7 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/parameters.py:369`, `custom_components/predictive_regulator/config_flow.py:678`, `custom_components/predictive_regulator/input_monitor.py:109`; `tests/test_parameters.py:343` test_silence_limit_from_15_minutes_to_48_hours_is_saved; `tests/test_parameters.py:358` test_silence_limit_outside_its_range_or_step_is_refused; `tests/test_parameter_flow.py:298` test_each_group_saves_its_parameters_without_reloading_the_entry; `tests/test_parameter_flow.py:1623` test_parameters_of_a_zone_are_offered_in_five_groups; `tests/test_input_cycle.py:528` test_new_silence_limit_applies_from_the_next_cycle_without_a_reload |
| N8 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/source_history.py:59`, `custom_components/predictive_regulator/source_history.py:87`, `custom_components/predictive_regulator/__init__.py:317`, `custom_components/predictive_regulator/__init__.py:352`; `tests/test_source_history.py:74` test_every_change_of_the_source_is_recorded_also_to_no_value_and_back; `tests/test_source_history.py:129` test_only_the_last_1000_changes_are_kept; `tests/test_source_history.py:406` test_restart_records_only_a_difference_to_the_last_source; `tests/test_source_history.py:475` test_zone_without_a_circuit_for_a_while_comes_back_without_an_entry |
| N9 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:79`, `custom_components/predictive_regulator/inputs.py:181`; `tests/test_inputs.py:257` test_only_a_sensor_gives_a_measurement; `tests/test_inputs.py:247` test_quality_threshold_does_not_apply_to_the_measurement; `tests/test_inputs.py:267` test_measurement_is_the_first_sensor_behind_a_chosen_other_source; `tests/test_package.py:666` test_entity_field_of_a_device_says_to_choose_a_sensor_that_measures; `tests/test_input_cycle.py:496` test_threshold_of_a_quantity_refuses_low_quality_of_that_quantity_only |
| N10 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/__init__.py:349`; `tests/test_input_cycle.py:817` test_choosing_sources_creates_no_entity_and_no_state; `tests/test_sensor_issues.py:1024` test_issues_of_sensors_create_no_state_and_no_entity |
| N11 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/installation.py:283`, `custom_components/predictive_regulator/issues.py:122`, `custom_components/predictive_regulator/inputs.py:138`, `custom_components/predictive_regulator/schema.py:521`; `tests/test_repairs.py:1052` test_dead_entry_of_a_list_is_reported_by_name_until_taken_off (wyłączona, usunięta, zła klasa); `tests/test_repairs.py:1034` test_removed_sensors_are_reported_at_every_list_that_had_them; `tests/test_repairs.py:1085` test_dead_entries_of_the_lists_of_the_home_are_reported_by_name; `tests/test_input_cycle.py:156` test_dead_first_source_is_passed_over; `tests/test_sensor_issues.py:227` test_entity_gone_or_disabled_gives_the_issue_at_the_next_cycle |
| N12 | całość | c00d83f2799eb529e4ef7fec9ddffac82df436c0 | `custom_components/predictive_regulator/installation.py:775`; `tests/test_installation_model.py:868` test_removed_circuit_takes_its_water_input_with_it; `tests/test_subentry_flows.py:3043` test_removing_a_circuit_removes_its_water_input |
| N13 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:242`, `custom_components/predictive_regulator/schema.py:484`, `custom_components/predictive_regulator/issues.py:436`; `tests/test_inputs.py:447` test_issue_appears_below_5_percent_or_on_the_low_state (5, 4,9, 0, „słaba”); `tests/test_inputs.py:558` test_sensor_with_a_low_battery_is_still_read; `tests/test_sensor_issues.py:451` test_battery_below_five_percent_has_an_issue_and_the_sensor_is_still_used; `tests/test_sensor_issues.py:471` test_battery_said_to_be_low_counts_only_without_a_level; `tests/test_sensor_issues.py:490` test_lowest_battery_of_the_device_and_of_its_parent_decides |
| N14 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:250`, `custom_components/predictive_regulator/issues.py:425`; `tests/test_inputs.py:509` test_existing_issue_goes_only_from_20_percent_or_on_the_fine_state (19,9 i 20); `tests/test_inputs.py:544` test_existing_issue_goes_once_the_silent_entity_is_disabled; `tests/test_sensor_issues.py:512` test_issue_about_the_battery_goes_only_from_twenty_percent; `tests/test_sensor_issues.py:529` test_issue_of_a_low_flag_goes_when_the_battery_is_in_order; `tests/test_sensor_issues.py:546` test_ignored_battery_issue_stays_ignored_while_the_level_wavers (4, 6, 4); `tests/test_sensor_issues.py:565` test_battery_issue_saved_before_a_restart_is_shown_again_at_six_percent; `tests/test_sensor_issues.py:700` test_issue_goes_when_the_mute_battery_is_disabled |
| N15 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:240`, `custom_components/predictive_regulator/schema.py:504`, `custom_components/predictive_regulator/issues.py:475`; `tests/test_inputs.py:479` test_entities_with_a_reading_decide_whether_the_issue_appears; `tests/test_inputs.py:537` test_existing_issue_stays_while_any_entity_is_without_a_reading; `tests/test_inputs.py:553` test_existing_issue_goes_when_no_battery_entity_is_left; `tests/test_sensor_issues.py:590` test_battery_without_a_reading_raises_no_issue; `tests/test_sensor_issues.py:607` test_battery_without_a_reading_takes_no_issue_away; `tests/test_sensor_issues.py:649` test_batteries_with_a_reading_decide_whether_an_issue_appears; `tests/test_sensor_issues.py:677` test_mute_battery_keeps_the_issue_whatever_the_others_say; `tests/test_sensor_issues.py:724` test_issue_goes_when_the_sensor_has_no_battery_entity_any_more; `tests/test_sensor_issues.py:747` test_failed_evaluation_of_a_sensor_leaves_both_its_issues |
| N16 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/input_monitor.py:114`, `custom_components/predictive_regulator/issues.py:474`; `tests/test_input_cycle.py:553` test_every_sensor_of_the_regulator_is_evaluated_and_no_switch; `tests/test_sensor_issues.py:384` test_every_sensor_of_the_regulator_is_watched_and_no_switch; `tests/test_sensor_issues.py:424` test_silent_reserve_has_an_issue_while_the_first_source_works (rezerwa za działającym źródłem, F3) |
| N17 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:228`, `custom_components/predictive_regulator/input_monitor.py:145`, `custom_components/predictive_regulator/issues.py:428`; `tests/test_inputs.py:333` test_issue_appears_when_the_sensor_is_silent_over_the_limit; `tests/test_inputs.py:368` test_silence_of_the_device_does_not_count_without_a_number (milcząca inna encja, F1); `tests/test_input_cycle.py:630` test_time_without_a_number_starts_at_the_first_evaluation_that_finds_it; `tests/test_sensor_issues.py:293` test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number; `tests/test_sensor_issues.py:156` test_issue_about_silence_stays_until_a_valid_fresh_reading; `tests/test_sensor_issues.py:227` test_entity_gone_or_disabled_gives_the_issue_at_the_next_cycle |
| N18 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/issues.py:400`, `custom_components/predictive_regulator/issues.py:442`, `custom_components/predictive_regulator/issues.py:454`, `custom_components/predictive_regulator/__init__.py:329`; `tests/test_sensor_issues.py:861` test_removing_a_sensor_removes_both_its_issues_and_no_other (jedno zignorowane, drugi czujnik urządzenia, usunięcie wpisu); `tests/test_sensor_issues.py:887` test_sensor_removed_while_the_entry_runs_on_gets_no_issue |
| N19 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/installation.py:371`, `custom_components/predictive_regulator/installation.py:479`, `custom_components/predictive_regulator/installation.py:481`, `custom_components/predictive_regulator/config_flow.py:1085`; `tests/test_installation_model.py:1030` test_sensor_of_a_room_is_on_no_list; `tests/test_installation_model.py:1073` test_of_two_quantities_the_floor_wins_then_the_water; `tests/test_installation_model.py:1131` test_room_does_not_take_a_solar_sensor; `tests/test_subentry_flows.py:2870` test_sensor_of_a_room_is_refused_on_the_lists; `tests/test_subentry_flows.py:2892` test_sensor_of_a_list_is_refused_in_a_room; `tests/test_subentry_flows.py:2914` test_sensor_of_a_list_the_model_leaves_out_is_refused_in_a_room; `tests/test_subentry_flows.py:3000` test_sensor_of_a_list_is_refused_for_another_quantity; `tests/test_options_flow.py:743` test_sensor_of_a_room_or_of_a_floor_list_is_refused_outside |
| N20 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/installation.py:138`, `custom_components/predictive_regulator/installation.py:440`, `custom_components/predictive_regulator/installation.py:459`; `tests/test_installation_model.py:806` test_solar_sensor_takes_an_irradiance_entity_only (irradiance i illuminance); `tests/test_installation_model.py:958` test_entry_a_list_cannot_use_is_dropped_and_the_rest_works; `tests/test_subentry_flows.py:2827` test_list_offers_temperature_sensors_only; `tests/test_subentry_flows.py:2846` test_items_are_saved_without_any_sensor; `tests/test_subentry_flows.py:2858` test_sensor_sent_twice_is_stored_once; `tests/test_package.py:531` test_texts_of_an_entity_that_does_not_fit_name_the_class_of_every_sensor |
| N21 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/__init__.py:349`; `tests/test_input_cycle.py:592` test_nothing_is_evaluated_until_home_assistant_is_fully_started; `tests/test_input_cycle.py:611` test_after_a_reload_the_inputs_are_evaluated_at_the_next_cycle; `tests/test_source_history.py:382` test_nothing_is_recorded_until_home_assistant_is_fully_started |
| N22 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/installation.py:202`, `custom_components/predictive_regulator/installation.py:445`, `custom_components/predictive_regulator/__init__.py:219`, `custom_components/predictive_regulator/config_flow.py:587`; `tests/test_services.py:308` test_action_keeps_the_source_lists_of_the_home (także uszkodzona nastawa); `tests/test_services.py:292` test_offset_left_in_the_options_does_not_refuse_the_call; `tests/test_options_flow.py:613` test_setpoint_form_keeps_the_lists_of_the_home; `tests/test_options_flow.py:715` test_setpoint_changed_while_the_list_form_is_open_is_kept |
| N23 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/config_flow.py:414`, `custom_components/predictive_regulator/config_flow.py:900`, `custom_components/predictive_regulator/config_flow.py:953`; `tests/test_subentry_flows.py:2648` test_renaming_and_moving_an_item_keep_its_list; `tests/test_subentry_flows.py:2704` test_taking_every_sensor_off_a_list_empties_it; `tests/test_subentry_flows.py:2730` test_sensor_of_a_disabled_entity_stays_on_a_zone_list; `tests/test_subentry_flows.py:2753` test_removed_sensor_of_a_list_is_said_when_the_change_form_opens |
| N24 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/const.py:91`, `custom_components/predictive_regulator/__init__.py:329`, `custom_components/predictive_regulator/issues.py:425`, `custom_components/predictive_regulator/issues.py:450`; `tests/test_sensor_issues.py:918` test_ignored_issues_stay_ignored_over_a_reload (także bez poprawnej liczby); `tests/test_repairs.py:904` test_unload_keeps_the_issues_of_sensors_and_no_other; `tests/test_repairs.py:885` test_unload_removes_the_issues_of_items_only; `tests/test_repairs.py:2188` test_unload_removes_the_issues_of_parameters_for_good |
| N25 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/installation.py:402`, `custom_components/predictive_regulator/installation.py:418`, `custom_components/predictive_regulator/source_history.py:168`, `custom_components/predictive_regulator/source_history.py:244`; `tests/test_installation_model.py:1010` test_list_that_cannot_be_read_is_empty_and_reported; `tests/test_installation_model.py:958` test_entry_a_list_cannot_use_is_dropped_and_the_rest_works (nieznany rodzaj, brak identyfikatora); `tests/test_source_history.py:569` test_damaged_file_is_set_aside_and_the_history_starts_empty; `tests/test_source_history.py:724` test_file_of_a_newer_version_stays_untouched_and_nothing_is_saved; `tests/test_source_history.py:743` test_unreadable_file_stops_saving_and_not_the_start |
| N26 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/source_history.py:214`, `custom_components/predictive_regulator/__init__.py:385`, `custom_components/predictive_regulator/__init__.py:404`; `tests/test_source_history.py:777` test_change_survives_a_reload_during_its_write; `tests/test_source_history.py:801` test_removal_during_a_write_leaves_no_file; `tests/test_source_history.py:827` test_removal_of_the_entry_deletes_the_file_and_keeps_the_copies |

## Pokrycie kryteriów

Pozycje ręczne to klikanie w panelu i nie czytają plików repo, więc dowodem wiersza jest test automatyczny, a pozycja ręczna stoi po nim. Wszystkie pozycje 3.5–3.9, 4.5–4.7, 5.4–5.7 i 6.7 mają dowód w raportach testera. Kryteria bez wiersza w planie też mają testy: K12 `tests/test_installation_model.py:868`, K20 i K23 `tests/test_sensor_issues.py:384` (K23 w pełni od poprawki F3: `tests/test_sensor_issues.py:424`), K24 `tests/test_installation_model.py:826`, K25 `tests/test_sensor_issues.py:861`.

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| K1 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_subentry_flows.py:2620` test_zones_and_circuits_keep_their_own_lists_in_the_order_of_choosing; `tests/test_subentry_flows.py:2677` test_choosing_the_sensors_again_changes_the_order_of_a_list; `tests/test_options_flow.py:613` test_setpoint_form_keeps_the_lists_of_the_home; `tests/test_services.py:308` test_action_keeps_the_source_lists_of_the_home; pozycje ręczne 3.5, 3.7 | klasy danych N1, N22, N23 |
| K2 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:171` test_first_source_of_the_list_wins; `tests/test_input_cycle.py:94` test_input_takes_the_next_source_while_the_first_is_silent | klasy danych N2 |
| K3 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:56` test_reading_holds_value_quality_time_of_the_last_report_and_source; `tests/test_input_cycle.py:253` test_input_has_the_value_its_quality_the_time_of_reading_and_the_source | klasy danych N3 |
| K4 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:120` test_reading_is_valid_up_to_the_silence_limit; `tests/test_input_cycle.py:295` test_same_number_reported_again_keeps_the_sensor_alive; `tests/test_input_cycle.py:274` test_time_of_reading_is_the_latest_report_of_the_device | klasy danych N4 |
| K5 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_source_history.py:331` test_every_switch_of_the_source_is_saved_with_time_input_and_sources; `tests/test_source_history.py:406` test_restart_records_only_a_difference_to_the_last_source; pozycja ręczna 4.6 | klasy danych N8 |
| K6 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:257` test_only_a_sensor_gives_a_measurement; `tests/test_input_cycle.py:253` test_input_has_the_value_its_quality_the_time_of_reading_and_the_source | klasy danych N9 |
| K7 | całość | c00d83f2799eb529e4ef7fec9ddffac82df436c0 | `tests/test_installation_model.py:826` test_every_zone_circuit_and_the_home_have_an_input_with_a_list_of_their_own; pozycja ręczna 3.6 | klasy danych N1 |
| K8 | całość | c00d83f2799eb529e4ef7fec9ddffac82df436c0 | `tests/test_parameter_flow.py:298` test_each_group_saves_its_parameters_without_reloading_the_entry; `tests/test_input_cycle.py:528` test_new_silence_limit_applies_from_the_next_cycle_without_a_reload; pozycja ręczna 4.5 | klasy danych N7 |
| K9 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_input_cycle.py:817` test_choosing_sources_creates_no_entity_and_no_state; `tests/test_sensor_issues.py:1024` test_issues_of_sensors_create_no_state_and_no_entity; pozycja ręczna 4.7 | klasy danych N10 |
| K10 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:208` test_without_a_valid_reading_the_input_has_no_value; `tests/test_input_cycle.py:115` test_input_without_a_good_source_says_no_value_and_keeps_no_old_number | klasy danych N2 |
| K11 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_repairs.py:1052` test_dead_entry_of_a_list_is_reported_by_name_until_taken_off; `tests/test_input_cycle.py:156` test_dead_first_source_is_passed_over; `tests/test_sensor_issues.py:227` test_entity_gone_or_disabled_gives_the_issue_at_the_next_cycle; pozycja ręczna 3.8 | klasy danych N11 |
| K13 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_input_cycle.py:94` test_input_takes_the_next_source_while_the_first_is_silent; `tests/test_inputs.py:192` test_better_source_is_back_with_its_first_valid_reading | klasy danych N2 |
| K14 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:125` test_reading_older_than_the_silence_limit_is_no_reading; `tests/test_input_cycle.py:94` test_input_takes_the_next_source_while_the_first_is_silent | klasy danych N4 |
| K15 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:447` test_issue_appears_below_5_percent_or_on_the_low_state; `tests/test_sensor_issues.py:451` test_battery_below_five_percent_has_an_issue_and_the_sensor_is_still_used; pozycja ręczna 5.5 | klasy danych N13 |
| K16 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_sensor_issues.py:384` test_every_sensor_of_the_regulator_is_watched_and_no_switch | klasy danych N16 |
| K17 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:509` test_existing_issue_goes_only_from_20_percent_or_on_the_fine_state; `tests/test_sensor_issues.py:546` test_ignored_battery_issue_stays_ignored_while_the_level_wavers; `tests/test_sensor_issues.py:565` test_battery_issue_saved_before_a_restart_is_shown_again_at_six_percent; pozycja ręczna 5.6 | klasy danych N14 |
| K18 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:537` test_existing_issue_stays_while_any_entity_is_without_a_reading; `tests/test_sensor_issues.py:590` test_battery_without_a_reading_raises_no_issue; `tests/test_sensor_issues.py:607` test_battery_without_a_reading_takes_no_issue_away | klasy danych N15 |
| K19 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_sensor_issues.py:451` test_battery_below_five_percent_has_an_issue_and_the_sensor_is_still_used; `tests/test_inputs.py:558` test_sensor_with_a_low_battery_is_still_read | klasy danych N13 |
| K21 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:227` test_source_below_the_quality_threshold_is_passed_over; `tests/test_input_cycle.py:496` test_threshold_of_a_quantity_refuses_low_quality_of_that_quantity_only | klasy danych N6 |
| K22 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:333` test_issue_appears_when_the_sensor_is_silent_over_the_limit; `tests/test_inputs.py:368` test_silence_of_the_device_does_not_count_without_a_number; `tests/test_sensor_issues.py:134` test_silent_sensor_has_an_issue_with_its_name_and_limit_past_the_limit; `tests/test_sensor_issues.py:156` test_issue_about_silence_stays_until_a_valid_fresh_reading; `tests/test_sensor_issues.py:293` test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number; `tests/test_input_cycle.py:630` test_time_without_a_number_starts_at_the_first_evaluation_that_finds_it; pozycje ręczne 5.4, 6.7 (`evidence/manual-panel-test-phase6-2026-12-26.md`) | klasy danych N17 |
| K26 | całość | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:100` test_impossible_or_missing_number_is_no_reading; `tests/test_input_cycle.py:450` test_reading_needs_a_possible_number_in_a_known_unit | klasy danych N5 |
