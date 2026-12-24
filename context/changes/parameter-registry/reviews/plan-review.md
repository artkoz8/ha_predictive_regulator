<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Rejestr parametrów pracy, faza 7 (poprawki przed MR, iteracja 1)

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: tylko delta planu: „Phase 7: Poprawki przed MR (iteracja 1)”, jej wiersze w `## Progress` i wyjątki w E4, E6, E7, E8. Przegląd całego planu z 2026-12-23 jest w historii gita tego pliku (commit 9fb907e).
- **Mode**: Deep
- **Date**: 2026-12-24
- **Verdict**: REVISE → SOUND po poprawkach
- **Findings**: 0 critical, 2 warnings, 5 observations; przegląd poprawek: 5 observations (F8–F12)
- **Unchecked**: wygląd opisu menu w przeglądarce (sprawdzony kod frontendu i hassfest); prawdziwe zatrzymanie procesu HA (odtworzone jako nowy obiekt HA na tym samym katalogu, z rejestrem zgłoszeń czytanym z dysku); zachowanie dysku docelowego sprzętu

`R/` oznacza `custom_components/predictive_regulator/`, `HA/` oznacza `homeassistant/` w obrazie 2026.12.2.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | PASS |
| Lean Execution | PASS |
| Architectural Fitness | PASS |
| Blind Spots | WARNING |
| Plan Completeness | WARNING |

## Grounding

Grounding: ścieżki ✓, symbole ✓, zakres z listą decyzji właściciela ✓ (11 z 11 pozycji, nic poza listą), Progress ↔ faza ✓ (8 automatycznych, 5 ręcznych), premises: 6 confirmed / 4 refuted / 0 unsettled

Potwierdzone próbą na kopii w kontenerze:

- Przeniesienie do `issues.py`: lint, typy i 1010 testów zielone bez zmiany w `tests/`, brak cyklu importów, plik startu używa dokładnie czterech przenoszonych nazw.
- Odkrywanie zgłoszenia: działa przy zwykłym starcie i przy przenoszeniu offsetu, dla uszkodzonej pozycji i dla pliku o złej budowie. Zwykły restart nie rusza świadomie zignorowanego zgłoszenia, gdy plik daje się zapisać. Przeładowanie wpisu usuwa wybór „Ignoruj”, jak dotąd. Błąd dysku przy odczycie pada przed kasowaniem, więc ponowienie niczego nie gubi.
- Porównanie z granicą skrajną równością: zgodne także dla zapisu z formularza, zapisu uczonego i przesunięcia zakresem. Dolna granica domyślna jest skrajna dokładnie przy pięciu wymienionych parametrach.
- Usuwane testy: dokładnie lista z przeglądu bez pozycji z gwiazdką, 12 testów i 2 przypadki, 218 linii (157 i 61). Testy z prawej kolumny istnieją, a 11 celowych błędów jest wykrywanych przed usunięciem i po nim.
- ADR: wzorzec z kryterium 7.6 nie zwraca dziś trafień, a planowane zdania nie zawierają numerów zadań, pytań ani plików spoza gita.

Obalone w brzmieniu z planu: „znane uszkodzenie nie liczy się jako nowe” (F1), „uszkodzenie jest objęte bez osobnego przypadku” (F2), opis utraty nowych pól (F3), opis utraty zgłoszenia bez twardych dowiązań (F4).

## Findings

### F1 — Gdy pliku ustawień nie da się zapisać, zignorowane zgłoszenie wraca po każdym restarcie, a plan mówi, że nie wraca

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 7, krok 3, „Znany skutek uboczny” (`plan.md:612`)
- **Detail**: Plan: „Uszkodzenia znane wcześniej są w pliku na liście i w nazwie odłożonego pliku, więc nie liczą się jako nowe”. To prawda tylko po udanym zapisie. HA nieudany zapis tylko loguje (`HA/helpers/storage.py:641-644`), więc uszkodzony plik zostaje na miejscu i następny start znajduje to samo uszkodzenie jako nowe (`R/parameter_store.py:405-427`). Próba: trzy kolejne starty z plikiem, którego nie da się zapisać, i „Ignoruj” po każdym. Zgłoszenie za każdym razem było znów widoczne, dla uszkodzonej wartości i dla pliku o złej budowie. Bez twardych dowiązań plik o złej budowie nie zostaje na miejscu, więc tam zgłoszenie nie wraca, tylko przepada (F4). Właściciel wybrał, że świadomie zignorowane zgłoszenie nie wraca przy każdym restarcie (`pytania.md:418`), a wcześniej, że ostrzeżenie o uszkodzonym pliku wraca, dopóki nowy plik się nie zapisze (`pytania.md:158`). Żadna z tych decyzji nie mówi, co ma być, gdy zajdzie jedno i drugie. (warunek-waznosci)
- **Fix A ⭐ Recommended**: Zostawić mechanizm i napisać w kroku 3, że przy pliku, którego nie da się zapisać, zignorowane zgłoszenie wraca po każdym uruchomieniu HA. Poprawić też zdanie, że znane uszkodzenia nie liczą się jako nowe (`plan.md:605`): jest prawdziwe po udanym zapisie.
  - Strength: nowe uszkodzenie jest widoczne także wtedy, gdy dysk odmawia zapisu. Zmienia tylko `plan.md`.
  - Tradeoff: administrator musi ignorować to samo zgłoszenie po każdym restarcie, dopóki nie naprawi dysku.
  - Confidence: HIGH — odtworzone na kopii.
  - Blind spot: None significant
- **Fix B**: Kasować „Ignoruj” dopiero po sprawdzeniu, że nowy plik się zapisał.
  - Strength: świadomie zignorowane zgłoszenie nie wraca nigdy bez nowego uszkodzenia.
  - Tradeoff: przy pliku, którego nie da się zapisać, zostaje ukryte także nowe uszkodzenie, na przykład granicy bezpieczeństwa. Zmienia `plan.md`, `parameter_store.py` i `tests/test_repairs.py`.
  - Confidence: MED — nikt tego nie próbował.
  - Blind spot: przerwanie startu między zapisem a skasowaniem zostawia nowe uszkodzenie ukryte.
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Decyzja o ostrzeżeniu przy pełnym dysku nie wspomina o „Ignoruj”.
- **Decision**: FIXED (Fix A; właściciel, P32, 2026-12-24). Krok 3: dwa zdania, znane ograniczenie i jeden przypadek testu. Przypadek sprawdzony na kopii: przechodzi, a pada, gdy „Ignoruj” kasuje się dopiero po sprawdzonym zapisie.

### F2 — Nagłe wyłączenie HA tuż po starcie może zostawić nowe uszkodzenie ukryte

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 7, krok 3
- **Detail**: Plan: „administrator widzi każde nowe uszkodzenie, także gdy wcześniej zignorował zgłoszenie o starym”. Plik ustawień zapisuje się od razu, a rejestr zgłoszeń HA z opóźnieniem 180 s w czasie startu i 10 s później (`HA/helpers/registry.py:14-15, 82-89`). Przykład odtworzony na kopii: administrator zignorował zgłoszenie o wilgotności odniesienia. Następny start znajduje uszkodzoną granicę bezpieczeństwa i odkrywa zgłoszenie. Przed upływem tych trzech minut znika zasilanie. Po powrocie prądu uszkodzenie jest już w pliku na liście znanych, a w rejestrze HA zostało stare „Ignoruj”, więc zgłoszenie wymienia granicę bezpieczeństwa, ale jest ukryte. Zwykły restart tego nie powoduje, bo HA zapisuje rejestr przy zatrzymaniu. (warunek-waznosci)
- **Fix A ⭐ Recommended**: Przyjąć i dopisać w kroku 3 jako znane ograniczenie.
  - Strength: kod zostaje prosty; ślad jest w dzienniku i przy polu formularza.
  - Tradeoff: granica bezpieczeństwa może pracować na wartości domyślnej bez widocznego zgłoszenia, gdy zbiegną się trzy rzeczy: wcześniejsze „Ignoruj”, nowe uszkodzenie i zanik zasilania do trzech minut po starcie.
  - Confidence: HIGH — odtworzone na kopii.
  - Blind spot: jak często zanika zasilanie na docelowym sprzęcie.
- **Fix B**: Związać identyfikator zgłoszenia z uszkodzeniem: przy pliku z nazwą odłożonego pliku, przy ustawieniach z numerem wersji, w której uszkodzenie znaleziono.
  - Strength: stare „Ignoruj” nie pasuje do nowego uszkodzenia, więc nie zależy od chwili zapisu rejestru HA.
  - Tradeoff: numer wersji trzeba trzymać w pliku ustawień, czyli dochodzi nowe pole, i zmienia się mechanizm kroku 3. Zmienia `plan.md`, `parameter_store.py`, `schema.py`, `issues.py`, `const.py` i testy.
  - Confidence: MED — nikt tego nie próbował.
  - Blind spot: zachowanie przy pliku, którego nie da się zapisać.
- **Decision**: FIXED (Fix A; właściciel, P33, 2026-12-24)

### F3 — ADR miałby podać nieprawdziwy powód utraty nowych pól przez starszą integrację

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, krok 6, punkt 15 ADR (`plan.md:684`)
- **Detail**: Plan: „starsza integracja otworzyłaby plik, a HA przepisałby go na starszą wersję i zgubił nowe pola”. HA przepisuje dane w całości (`HA/helpers/storage.py:484-513`), a próba na pliku 1.2 pokazała, że po otwarciu nowe pola nadal w nim są. Gubi je dopiero pierwszy zapis integracji, bo składa plik tylko ze znanych pól (`R/schema.py`, `stored_registry`, od linii 466). Wniosek ADR, że potrzebna jest nowa główna wersja, zostaje bez zmian. (przeslanki)
- **Fix**: Poprawić zdanie w kontrakcie kroku 6.
  - Przed: „Przy nowszej wersji pobocznej starsza integracja otworzyłaby plik, a HA przepisałby go na starszą wersję i zgubił nowe pola;”
  - Po: „Przy nowszej wersji pobocznej starsza integracja otworzyłaby plik, HA oznaczyłby go starszą wersją, a pierwszy zapis integracji zgubiłby nowe pola;”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Treść „Po” jest zgodna z kodem, ale to nowy opis mechanizmu, a jego główne źródło leży w obrazie HA, nie w repo. To samo nieścisłe zdanie jest w `reviews/impl-review.md:192`.
- **Decision**: FIXED (Fix; właściciel, P34, 2026-12-24)

### F4 — ADR miałby niedokładnie opisać, kiedy przepada zgłoszenie na dysku bez twardych dowiązań

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, krok 6, „Konsekwencje” (`plan.md:685`)
- **Detail**: Plan: „zgłoszenie o uszkodzonym pliku przepada, gdy zaraz po odłożeniu go nie uda się zapisać nowego […] a ślad zostaje tylko w dzienniku”. Zgłoszenie jest widoczne do końca tego uruchomienia, bo nazwa pliku jest w pamięci (`R/parameter_store.py:409-412`). Przepada przy następnym starcie, który nie zastaje pliku i tworzy pusty rejestr (`R/parameter_store.py:399-403`). Późniejszy udany zapis je ratuje. Śladem jest też odłożony plik (`R/parameter_store.py:374-377`). (przeslanki)
- **Fix**: Poprawić zdanie w kontrakcie kroku 6.
  - Przed: „na dysku bez twardych dowiązań zgłoszenie o uszkodzonym pliku przepada, gdy zaraz po odłożeniu go nie uda się zapisać nowego. Regulator pracuje wtedy na wartościach domyślnych, a ślad zostaje tylko w dzienniku.”
  - Po: „na dysku bez twardych dowiązań zgłoszenie o uszkodzonym pliku przepada przy następnym starcie, gdy do tego czasu nie uda się zapisać nowego. Regulator pracuje wtedy na wartościach domyślnych, a ślad zostaje w dzienniku i w odłożonym pliku.”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Treść „Po” jest zgodna z kodem, ale to przeredagowany opis zachowania, nie poprawka nazwy, ścieżki ani komendy.
- **Decision**: FIXED (Fix; właściciel, P34, 2026-12-24)

### F5 — Tekst o skrajnej granicy w strefie mógłby przypisać strefie strojenie, którego nie było

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, krok 4, wiersz „to samo dla strefy” (`plan.md:635`)
- **Detail**: Plan nie podaje tekstu, tylko „jak wyżej […] wzorem `reached_lower_zone`”, a „jak wyżej” zaczyna się od „The regulator tuned”. Strefa z samym własnym zakresem bierze wartość z domu i też dostaje to zgłoszenie (`R/registry.py:415-418`). Przykład: próg weta domu wyuczony na 0, strefa „Day” z zakresem 0–0,3. Zdanie „The regulator tuned … of the zone "Day"” byłoby nieprawdziwe, bo regulator dostroił dom. Dzisiejszy tekst strefy omija to zdaniem „"{parameter}" of the zone "{zone}", tuned by the regulator, is {value}” (`R/translations/en.json:633`).
- **Fix**: Wpisać w tabeli pełny tekst strefy.
  - Przed: „jak wyżej, z nazwą strefy w tytule i drogą „Parameters of a zone, the zone "{zone}", then {group}”, wzorem `reached_lower_zone`”
  - Po: „tytuł: "{parameter}" reached its lowest possible value in the zone "{zone}" (highest). Opis, wzorem `reached_lower_zone`: "{parameter}" of the zone "{zone}", tuned by the regulator, is {value}. No lower value is allowed, so its range from {lower} to {upper} cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of a zone, the zone "{zone}", then {group}. (higher, upwards)”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Problem jest prawdziwy, ale dokładnego brzmienia nie ma w żadnym źródle.
- **Decision**: FIXED (Fix; właściciel, P34, 2026-12-24)

### F6 — Mapa zmiany i tabele testów nie znają zachowań z fazy 7

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: „Mapa zmiany”, reguły N4 i N9 (`plan.md:68, 73`); „Poziomy testów” (`plan.md:741-742`); „Kryteria i testy”, E7 i E8 (`plan.md:758-759`)
- **Detail**: Krok 3 powołuje się na regułę: „Świadomie zignorowane stare nie wraca przy zwykłym restarcie (N9)”, a N9 nic nie mówi o „Ignoruj”. Reguły N4 i N9, kryteria E7 i E8 oraz tabela poziomów kończą się na fazie 6, a pozycja 7.11 jest testem ręcznym E7, którego tabela nie przewiduje. Przegląd różnicy idzie po regułach mapy, więc nie zobaczyłby nowego zachowania. (mapa, poziomy-testow)
- **Fix**: Dopisać brakujące komórki i zdanie w N9, bez zmiany kryteriów.
  - N4: klasy danych „…; wartość na granicy skrajnej, także w zakresie rozszerzonym do skraju, w domu i w strefie”; faza „6” → „6, 7”; testy miejsc „faza 6” → „fazy 6 i 7”.
  - N9: reguła „… Uszkodzenie znalezione przy odczycie pliku odkrywa zgłoszenie, które administrator zignorował. Uszkodzenie, które jest już na liście albo w nazwie odłożonego pliku, go nie odkrywa.”; źródło „decyzje [właściciel, czat, 2026-12-23 i 2026-12-24]”; miejsca „…, odczyt pliku, który kasuje zignorowane zgłoszenie”; klasy danych „zignorowane zgłoszenie bez nowego uszkodzenia, z nową uszkodzoną wartością i z nowym plikiem o złej budowie, przy starcie i w migracji; strefa uszkodzona w całości przy zignorowanym zgłoszeniu”; fazy „3, 4, 5, 6” → „3, 4, 5, 6, 7”; testy miejsc „…; odczyt kasujący zignorowane zgłoszenie → `tests/test_repairs.py` · Docker · faza 7”. Wyjątek przy pliku, którego nie da się zapisać, zależy od decyzji w F1.
  - Poziomy testów: Docker „2, 3, 4, 5, 6” → „2, 3, 4, 5, 6, 7”, ręczny „1, 3, 4, 5, 6” → „1, 3, 4, 5, 6, 7”.
  - E7: poziom „Testy w Dockerze” → „Testy w Dockerze, Test manualny”, faza „2, 6” → „2, 6, 7”, test „…; Manual: E7 — skrajna granica”. E8: faza „3, 6” → „3, 6, 7”, test „…, zignorowane zgłoszenie”.
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Do reguły N9 dochodzi nowe zdanie. Pierwsza jego wersja była nieścisła dla pozycji uszkodzonej drugi raz, wersja wyżej jest poprawiona po kontroli.
- **Decision**: FIXED (Fix; właściciel, P34, 2026-12-24). Zdanie w N9 mówi też o pliku, którego nie da się zapisać (F1), i o zaniku zasilania (F2).

### F7 — Lista dopisków „(decyzja właściciela)” w ADR pomija jedno rozstrzygnięte zdanie

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, krok 6, lista dopisków, punkt 14 (`plan.md:692`)
- **Detail**: Właściciel wybrał opcję, w której strefa uszkodzona w całości „schodzi z niej po zatwierdzeniu dowolnej grupy jej parametrów” (`pytania.md:11`). ADR ma to zdanie w punkcie 14, a lista dopisków w planie go nie wymienia, więc po poprawce wyglądałoby na wybór techniczny.
- **Fix**: Uzupełnić punkt 14 listy.
  - Przed: „punkt 14: uszkodzona strefa przepada sama, a brak całej części domu albo stref to plik o złej budowie.”
  - Po: „punkt 14: uszkodzona strefa przepada sama, zgłoszenie o niej znika po zatwierdzeniu dowolnej grupy jej parametrów, a brak całej części domu albo stref to plik o złej budowie.”
- **Decision**: FIXED (Fix; poprawka automatyczna: oczywista odpowiedź; źródło `pytania.md:11`, potwierdził świeży agent)

## Uwagi z przeglądu poprawek

Świeży recenzent sprawdził różnicę planu po poprawkach F1 do F6 i przeczytał całą fazę 7.

### F8 — Opis śladu po zaniku zasilania jest nieprawdziwy dla odtworzonego pliku

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, krok 3, „Znane ograniczenia”, trzeci punkt
- **Detail**: Plan: „ślad zostaje w dzienniku i przy polu formularza”. Znak przy polu powstaje tylko z listy uszkodzonych pozycji (`R/config_flow.py:243-249`), a odtworzony plik takiej listy nie ma (`R/parameter_store.py:409-412`). (warunek-waznosci)
- **Fix**: „a ślad zostaje w dzienniku i przy polu formularza” → „a ślad zostaje w dzienniku i przy polu formularza, a przy odtworzonym pliku w dzienniku i w odłożonym pliku”.
- **Decision**: FIXED (Fix; poprawka automatyczna: oczywista odpowiedź, potwierdził świeży agent; not re-reviewed)

### F9 — Kryterium testów zignorowanego zgłoszenia przeczy przyjętemu wyjątkowi

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 7, „Automated Verification”, trzeci punkt, i wiersz 7.3 w `## Progress`
- **Detail**: Kryterium mówi „nie wraca bez niego”, a krok 3 opisuje przyjęty przez właściciela wyjątek przy pliku, którego nie da się zapisać (`pytania.md`, P32). (spojnosc)
- **Fix**: W obu miejscach tak samo: „nie wraca bez niego, przy starcie wpisu” → „nie wraca bez niego, gdy plik da się zapisać, przy starcie wpisu”.
- **Kontrola oczywistej odpowiedzi**: pierwsza, szersza wersja (dwa dodatkowe przypadki i trzecia próba na kopii) nie została potwierdzona i odpadła. Agent potwierdził, że z decyzji właściciela (P32) wynika sam ten dopisek. Przypadki testów opisuje krok 3.
- **Decision**: FIXED (Fix; właściciel, P32, 2026-12-24; not re-reviewed)

### F10 — Reguła N9 nie wymienia zmiany formularza strefy w fazie 7

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: „Mapa zmiany”, N9, kolumna „Testy miejsc” i klasy danych
- **Detail**: N9 ma „formularze → `tests/test_parameter_flow.py` · Docker · fazy 4 i 5”, a krok 4 zmienia znak uszkodzenia przy polach strefy i sprawdza go w tym pliku. Niedomknięta część F6 (właściciel, P34). (mapa)
- **Fix**: „fazy 4 i 5” → „fazy 4, 5 i 7”, a w klasach danych „znak uszkodzenia przy polu ma inny tekst w strefie niż w domu, także po odrzuconym zapisie”.
- **Decision**: FIXED (Fix; poprawka automatyczna: oczywista odpowiedź, potwierdził świeży agent; not re-reviewed)

### F11 — Po usunięciu strefy zignorowane zgłoszenie może raz wrócić bez nowej treści

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 7, krok 3, „Intent” i pierwszy punkt „Znanych ograniczeń”
- **Detail**: Plan zalicza do „przyjętych wyjątków” skutek, którego właściciel nie nazwał. Administrator zignorował zgłoszenie o wilgotności odniesienia. Strefę usunięto, gdy wpis nie był załadowany, a jej zapisana wartość w pliku jest uszkodzona. Start odczytuje uszkodzoną pozycję i kasuje „Ignoruj” (`R/registry.py:1156-1165`), a dopiero potem czyści usunięte strefy (`R/__init__.py:309, 314`). Zgłoszenie wymienia tylko istniejące strefy (`R/__init__.py:607-616`), więc wraca z samą wilgotnością, którą administrator już zignorował. Gdy plik da się zapisać, następny start tego nie powtarza. (obserwacja)
- **Fix A ⭐ Recommended**: Przyjąć i podać decyzję jako źródło tego punktu.
  - Strength: kod bez dodatkowego warunku. Zmienia tylko `plan.md`.
  - Tradeoff: administrator raz zobaczy zgłoszenie, które już zignorował.
  - Confidence: HIGH — wynika z kolejności odczytu i czyszczenia.
  - Blind spot: None significant
- **Fix B**: Kasować „Ignoruj” tylko wtedy, gdy uszkodzona pozycja należy do domu albo do istniejącej strefy.
  - Strength: zgłoszenie nie wraca bez nowej treści.
  - Tradeoff: dodatkowy warunek w odczycie pliku i jeden test. Zmienia `plan.md`, `parameter_store.py` i `tests/test_repairs.py`.
  - Confidence: MED — nikt tego nie próbował.
  - Blind spot: None significant
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Decyzja P24 nie mówi o usuniętej strefie.
- **Decision**: FIXED (Fix A; właściciel, P35, 2026-12-24; not re-reviewed)

### F12 — Po poprawce roadmapy PRD nadal wiąże pytanie o inne źródło ciepła z uruchomieniem

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: Phase 7, krok 7
- **Detail**: Właściciel ustalił, że to pytanie nie blokuje uruchomienia (`pytania.md`, P27), a krok 7 poprawia tylko roadmapę. PRD mówi „Kto: właściciel; przed uruchomieniem na jego instalacji. Block: no.” (`context/foundation/prd.md:286`). (spojnosc)
- **Fix A ⭐ Recommended**: Zostawić PRD bez zmian.
  - Strength: PRD ma już „Block: no”, więc nie przeczy decyzji. Faza nie rośnie.
  - Tradeoff: słowa „przed uruchomieniem” mogą kogoś znów zmylić.
  - Confidence: HIGH — treść odczytana.
  - Blind spot: None significant
- **Fix B**: Dodać do kroku 7 poprawkę tego zdania w PRD.
  - Strength: oba dokumenty mówią to samo tymi samymi słowami.
  - Tradeoff: wychodzi poza listę, którą zatwierdził właściciel. Zmienia `plan.md` i `context/foundation/prd.md`.
  - Confidence: HIGH — jedno zdanie.
  - Blind spot: None significant
- **Decision**: FIXED (Fix B; właściciel, P36, 2026-12-24; not re-reviewed). Rozszerzenie listy o PRD zatwierdził właściciel.

## Triage

- Rozstrzygnięte przez właściciela 2026-12-24: F1 (P32), F2 (P33), F3, F4, F5, F6 (P34), F11 (P35), F12 (P36).
- Poprawione automatycznie: F7, F8, F10. F9 to dopisek wynikający z decyzji P32.
- Delta re-review: 5 new findings (F8–F12). Poprawek F8–F12 nikt już osobno nie czytał w całości planu.
- Czekają na decyzję właściciela: brak.
- Werdykty w tabeli wyżej opisują plan przed poprawkami.
