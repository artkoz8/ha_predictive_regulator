<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Konfiguracja instalacji — plan implementacji

- **Plan**: context/changes/installation-config/plan.md
- **Mode**: Deep
- **Date**: 2026-12-15
- **Verdict**: REVISE → SOUND po triażu (13 uwag poprawionych w planie)
- **Findings**: 0 critical, 6 warnings, 2 observations
- **Unchecked**: CI (repo go nie ma, plan na nim nie polega); zgodność z analizą biznesową (brak analizy); sposób, w jaki frontend HA pokazuje błąd zakresu (`InvalidData`); czy frontend HA ma wejście do zmiany nazwy podwpisu. Reguły repo czytane z lokalnego `main` (repo bez zdalnego).

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | WARNING |
| Lean Execution | PASS |
| Architectural Fitness | PASS |
| Blind Spots | WARNING |
| Plan Completeness | WARNING |

## Grounding
Ścieżki 7/7 ✓, symbole 4/4 ✓, skrót↔plan ✓, przesłanki: 16 potwierdzonych / 0 obalonych / 0 nieustalonych.

## Findings

### F1 — „Przycisk” odrzucany według planu, a w HA przechodzi

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: End-State Alignment
- **Location**: Desired End State (linia 42), N9, faza 3
- **Detail**: [spojnosc] Plan: „Wywołanie bez użytkownika (automatyzacja, skrypt uruchomiony z automatyzacji, przycisk)” jest odrzucane. Przycisk na pulpicie wołający akcję niesie użytkownika, który kliknął (`homeassistant/components/websocket_api/connection.py:126` `Context(user_id=self.user.id)`); skrypt uruchomiony przez użytkownika też (`components/script/services.py:39`, `helpers/script.py:1330`). Odrzucona jest automatyzacja, także „Uruchom akcje” (`components/automation/entity.py:489` `Context(parent_id=parent_id)`).
- **Fix**: w Desired End State i N9 podział według użytkownika w wywołaniu: przechodzi administrator (także przez przycisk i skrypt), odpadają automatyzacje (także „Uruchom akcje”), skrypty z automatyzacji i nie-administratorzy. Klasy danych N9: skrypt uruchomiony przez administratora (przyjęty) i przez zwykłego użytkownika (odrzucony).
- **Decision**: FIXED (Fix in plan)

### F2 — Zmiana nazwy podwpisu z pominięciem formularza

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Mapa: operacje (M1–M12), N1, M9
- **Detail**: [mapa] Komenda `config_entries/subentries/update` (admin) zmienia tytuł podwpisu bez kroków integracji i bez zmiany `unique_id` (`homeassistant/components/config/config_entries.py:820-856`). Plan bierze nazwę z tytułu (M9: „zmienia `title` i `unique_id`”), więc ta droga omija unikalność nazw z N1 i zostawia nieaktualny `unique_id` (fałszywy duplikat przy późniejszej zmianie). Pewność: prawdopodobne (wejście w interfejsie niesprawdzone).
- **Fix**: dopisać M13; kroki formularzy porównują znormalizowane tytuły pozycji typu (bez samej pozycji), nie `unique_id`; budowa modelu nie zależy od unikalności nazw; test zmiany tytułu tą komendą.
  - Strength: unikalność pilnowana u źródła nazwy, niezależnie od drogi zapisu.
  - Tradeoff: `unique_id` zostaje tylko zabezpieczeniem HA przy wyścigu.
  - Confidence: MED — kod komendy przeczytany, wejście w interfejsie nie.
  - Blind spot: czy HA 2026.12 pokazuje „Zmień nazwę” przy podwpisie.
- **Decision**: FIXED (Fix in plan; delta re-reviewed) (podwpisy z nazwą bez `unique_id`, unikalność po tytułach, M13)

### F3 — Encja wyłączona, ukryta albo z niezaładowanej integracji bez skutku

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: N5, P6, faza 4 (walidacja), faza 6 (wykluczenia)
- **Detail**: [pole-wskazujace] Plan rozróżnia tylko „w rejestrze” i „spoza rejestru”. Rejestr zwraca też encje wyłączone, ukryte, z niezaładowanej integracji i pozostałości po YAML (`helpers/entity_registry.py:1409-1416`). Wyłączona encja nigdy nie ma stanu (`helpers/entity_platform.py:1199-1207`), a urządzenie na nią wskazujące przejdzie formularz i model jako sprawne; strefa będzie „sterowana” bez stanu dla S-04.
- **Fix**: wyłączoną encję formularz odrzuca, model wyklucza ze zgłoszeniem (powód „encja wyłączona”); ukryte i z niezaładowanej integracji przyjmowane (brak stanu to S-04); każdy rodzaj ma klasę danych w N5 i N2.
  - Strength: każdy rodzaj wpisu rejestru ma opisany skutek.
  - Tradeoff: jeden powód wykluczenia i tłumaczenie więcej.
  - Confidence: HIGH — zachowanie rejestru odczytane w obrazie 2026.12.2.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix in plan; delta re-reviewed) (encja wyłączona odrzucana, powód `entity_disabled`)

### F4 — Formularz bez rodzica do wyboru kończy się błędem technicznym

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: fazy 4 i 5 (kroki `user` strefy, pomieszczenia, sprzężenia)
- **Detail**: `SelectSelector` z pustą listą opcji odrzuca każdy zapis (`homeassistant/helpers/selector.py:2016-2024`, `probatio.In(options)`). Strefa bez obiegu, pomieszczenie bez strefy, sprzężenie przy mniej niż dwóch strefach dają formularz nie do zapisania. Plan tego nie opisuje.
- **Fix**: krok `user` przy braku rodzica kończy się przerwaniem z przetłumaczonym powodem (brak obiegów, brak stref, za mało stref) i testem każdego przypadku.
- **Decision**: FIXED (Fix in plan; delta re-reviewed) (przerwania `no_circuits`, `no_zones`, `not_enough_zones`)

### F5 — Zadania przekazane do S-04 i S-05 nie trafiają nigdzie na stałe

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: M4, M7, M11, „Luki rozstrzygnięte”; faza 1 (roadmapa)
- **Detail**: [obserwacja] Plan: „Zachowanie zaworu takiej strefy należy do S-05”, „Natychmiastowa reakcja to zadanie S-05, wpisane do Open Risks”, „ponowna ocena w S-04 i S-05”. plan.md nie ma sekcji „Open Risks” (jest tylko w plan-brief.md); faza 1 zmienia w roadmapie S-01, S-02 i S-04, a S-05 ma „Unknowns: —”.
- **Fix**: kontrakt fazy 1 dla roadmapy obejmuje S-05 (zawór strefy z wykluczonymi przełącznikami, reakcja na zmianę rejestru encji, przeładowanie a stan w pamięci) i ocenę przeładowania w S-04; odwołania „Open Risks” zastąpione tymi sekcjami roadmapy.
- **Decision**: FIXED (Fix in plan)

### F6 — „Pętla z zaworem” jest w modelu PRD, a plan jej nie konfiguruje

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: End-State Alignment
- **Location**: faza 1 (PRD, „Model instalacji”); What We're NOT Doing
- **Detail**: [spojnosc] `prd.md:105`: „Pętla z zaworem […] należy do jednego pomieszczenia i jednego obiegu”, a FR-001 każe opisać instalację według modelu. Plan nie ma pętli ani w podwpisach, ani w wyłączeniach.
- **Fix**: kontrakt fazy 1 dopisuje do „Model instalacji”, że pętli się nie konfiguruje, a przełącznik przypisany pomieszczeniu reprezentuje jego pętle; to samo w What We're NOT Doing.
- **Decision**: FIXED (Fix in plan)

### F7 — Niepełna lista wymaganych tłumaczeń

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Current State (linia 26), fazy 2–4 (tłumaczenia)
- **Detail**: hassfest wymaga też `step` w każdym typie podwpisu i w `options` (`script/hassfest/translations.py:243`), `name`/`description` akcji i `name` pola (`:615-624`), `message` w `exceptions`. `already_configured` i `reconfigure_successful` nie są wymagane, ale bez nich interfejs pokaże surowy klucz.
- **Fix**: dopisać te klucze do kontraktów tłumaczeń faz 2–4 i do `test_translations_have_required_keys`.
- **Decision**: FIXED (Fix in plan)

### F8 — Testy zakresów muszą oczekiwać właściwego błędu

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 2 (punkt 4), faza 3 (testy)
- **Detail**: [tresc-wykonawcza, TE-3] Faza 2: walidacja w kroku robi „krok 0,1 i znak granic”. Znak granic wymusza już min/max selektora (`InvalidData` przed krokiem, `homeassistant/data_entry_flow.py:406-425`); krok selektor pomija (`helpers/selector.py:1521-1522`), więc sprawdzenie na liczbach zmiennoprzecinkowych potrzebuje tolerancji. W akcji schemat działa przed obsługą (`homeassistant/core.py:3000`).
- **Fix**: kontrakty testów: 26,1 → `InvalidData` z kluczem pola; 23,3 przyjęte, 23,25 odrzucone w kroku; test odmowy uprawnień z wartością poprawną.
- **Decision**: FIXED (Fix in plan; delta re-reviewed) (tolerancja kroku, oczekiwane typy błędów)

## Delta re-review (2026-12-15)

Nowe uwagi z kontroli poprawek F2, F3, F4, F8 (świeży agent, diff planu).

### F9 — Wyłączenie encji i przyjęta encja bez stanu bez trasy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Mapa: operacje M7; N5; faza 1 (roadmapa)
- **Detail**: [mapa, obserwacja] Wyłączenie i włączenie encji w rejestrze zmienia dane N2 i N5, a tabela operacji go nie ma (M7 obejmuje tylko usunięcie i zmianę `entity_id`); wpis się wtedy nie przeładowuje. N5: „brak ich stanu obsługuje sterowanie (S-04)” — S-04 w roadmapie tego nie ma, a lista spraw przekazywanych w fazie 1 tego nie obejmuje.
- **Fix**: rozszerzyć M7 o wyłączenie i włączenie encji („Przelicza: nie”, to samo rozstrzygnięcie) i dopisać obie sprawy do listy przekazywanej do roadmapy w fazie 1.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F10 — Akcja: gdzie zakres, gdzie krok i jakiego błędu oczekują testy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 3 (punkt 3, kontrakt akcji, kryterium 3.5)
- **Detail**: [spojnosc, TE-1] Faza 3 mówi, że schemat akcji odrzuca wartość spoza zakresu przed handlerem, ale kontrakt schematu to tylko „liczba; `bool` odrzucony”. Błąd schematu wychodzi jako surowe `probatio.Invalid` (`homeassistant/core.py:2998-3008`). Brak testu kroku w akcji.
- **Fix**: kontrakt: zakres w schemacie akcji (`probatio.Invalid`), krok w handlerze (`ServiceValidationError` z kluczem); w 3.5 dopisać odrzucenie wartości spoza kroku i przyjęcie wartości z błędem zaokrąglenia, z oczekiwanym typem błędu.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F11 — Dane testowe nie przypinają tolerancji kroku

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: N7, N8 (klasy danych)
- **Detail**: [TE-1] N7: „23,3 przyjęte (wartość niedokładna w zapisie zmiennoprzecinkowym)”. W Pythonie `23.3*10 == 233.0`; żadna dziesiąta część z zakresów N7 i N8 nie daje niecałkowitego iloczynu (sprawdzone), więc implementacja bez tolerancji przejdzie test.
- **Fix**: dodać klasę wyniku obliczenia, np. górna granica `0.1 + 0.2` (×10 = 3.0000000000000004), przyjętą w formularzu i w akcji; 23,3 zostawić jako przypadek przeciw implementacji z modulo.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F12 — Dwie niespójności po poprawkach

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: P6; faza 4 (teksty)
- **Detail**: [spojnosc] P6: „wycinek: `entity_id` → domena i klasa”, a Implementation Approach ma już „to, czy encja jest wyłączona”. Faza 4 wymienia tekst `already_configured` dla obiegu, strefy i urządzenia, które po F2 nie mają `unique_id`; przerwanie daje tylko sprzężenie.
- **Fix**: ujednolicić P6; przenieść `already_configured` do tekstów sprzężenia w fazie 5.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F13 — Przerwanie przy braku rodzica bez testu edycji

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: N1 (klasy danych); fazy 4, 5 (testy)
- **Detail**: [TE-5] Plan każe przerywać także krok `reconfigure`, ale klasy danych i testy obejmują tylko dodawanie.
- **Fix**: dodać klasę i test przerwania przy edycji strefy, pomieszczenia i sprzężenia, gdy ich pozycje nadrzędne zniknęły.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

## Przegląd fazy 7 (pętla poprawek, iteracja 1)

- **Plan**: context/changes/installation-config/plan.md, `## Phase 7`, reguły N10 i N11, kroki 7.1–7.8
- **Mode**: Deep (jeden świeży agent, bez dalszych podagentów; próby na kopii w kontenerze HA 2026.12.2)
- **Date**: 2026-12-23
- **Verdict**: REVISE
- **Findings**: 0 critical, 4 warnings, 3 observations
- **Unchecked**: wygląd w przeglądarce (tylko odczyt kodu frontendu z obrazu); odświeżenie listy na stronie integracji po zmianie tytułu (krok 7.8); prawdziwy restart HA (start odtworzony w teście przez `async_setup_component`); HA 2026.12.0; „Kryteria i testy” i „Strażnik dostępu” (zmiana założona 2026-12-15, przed progiem); mapa bez kolumny „Testy miejsc”

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | WARNING |
| Lean Execution | PASS |
| Architectural Fitness | PASS |
| Blind Spots | WARNING |
| Plan Completeness | WARNING |

Grounding: ścieżki ✓, symbole ✓, tytuły kroków 7.1–7.8 zgodne z kryteriami fazy ✓, przesłanki N10 i N11 potwierdzone. Faza nie wychodzi poza decyzje P12, P13 i P14.

Potwierdzone próbą albo odczytem:
- Poprawa tytułu przed rejestracją słuchacza daje jedno uruchomienie wpisu po zmianie nazwy strefy w formularzu, jedno po komendzie `config_entries/subentries/update` i jedno przy pierwszym starcie. Ta sama poprawa po rejestracji słuchacza daje odpowiednio 2, 2 i 3, więc test liczby uruchomień wykryje złą kolejność. Dowód: `config_entries.py:2933-2977` i `_async_save_and_notify` w obrazie wołają tylko zarejestrowanych słuchaczy, a stary słuchacz znika przy wyładowaniu.
- `read_settings` wystarcza: drugie wywołanie bez kluczy z `InvalidSettings.keys` oddaje poprawne wartości zaokrąglone i domyślne za uszkodzone. Druga kopia reguły nie jest potrzebna.
- Błąd przy polu nie blokuje zatwierdzenia i nie ginie: `step-flow-form` w obrazie pokazuje `step.errors` do następnego kroku, a przed wysłaniem sprawdza tylko pola wymagane. Tekst bierze z `component.<domena>.options.error.<klucz>`.
- Po `missing_device` przy otwarciu formularz pomieszczenia zapisuje się bez utraconego urządzenia.

### F14 — Nieczytelna lista urządzeń pomieszczenia dalej ginie bez słowa

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: End-State Alignment
- **Location**: faza 7, punkt 1; N10
- **Detail**: N10 obiecuje błąd „za utraconą albo niepoprawną” wartość, a kontrakt mówi tylko o liście, która „zawiera urządzenie, którego formularz nie oferuje”. Gdy lista jest uszkodzona, `stored_device_ids` zwraca `None` (`installation.py`, `stored_device_ids`), a formularz pomija wtedy całe pole (`config_flow.py:445`). Próba na kopii z fazą 7 według kontraktu: zapis `[zawór, 5]` otwiera formularz bez błędu i z pustą listą, zatwierdzenie zapisuje `[]`, a zgłoszenie w Naprawach znika. Pomieszczenie traci dobry zawór bez słowa, czyli to, czego zabrania decyzja P12. Tak samo przy braku klucza i przy tekście zamiast listy. (spojnosc)
- **Fix**: w kontrakcie punktu 1 po „(usunięte albo o uszkodzonym rodzaju)” dopisać: „albo gdy zapisanej listy nie da się odczytać (`stored_device_ids` zwraca `None`)”. Do klas danych N10 dopisać: „lista z elementem, który nie jest tekstem, i brak listy (błąd, zapis przechodzi)”.
- **Decision**: PENDING

### F15 — Reguła tytułu sprzężenia ma dwa odczytania

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: N11; faza 7, punkty 3 i 5
- **Detail**: N11 mówi „w kolejności zapisu pary”, a punkt 3 „jedna funkcja, wspólna z formularzem”. Formularz składa tytuł z pary posortowanej (`config_flow.py:490`, `read_coupling`), więc para zapisana poza formularzem jako (z2, z1) dostaje inny tytuł zależnie od odczytania. Przy kolejności formularza pada istniejący `test_conflict_or_damage_is_reported_with_what_it_is_about` (przypadek „Night - Day”), a plan tego nie zapowiada. Nie wiadomo też, czy sprzężenie strefy z nią samą to „obie strefy istnieją”, czy „uszkodzone dane”. (spojnosc)
- **Fix**: w N11 zamiast „w kolejności zapisu pary” wpisać „w kolejności pary z `read_coupling`”. W punkcie 3 dopisać: „O tym, które sprzężenie poprawić, decyduje `read_coupling` z identyfikatorami wszystkich zapisanych stref i bez zajętych par: sprzężenie strefy z nią samą zachowuje tytuł, duplikat dostaje nowy”. W punkcie 5 dopisać, że zmieniają się też dwa testy: `test_conflict_or_damage_is_reported_with_what_it_is_about` (tytuł duplikatu) i `test_change_of_a_room_after_its_zone_or_device_was_removed` (drugi błąd).
- **Decision**: PENDING

### F16 — Klasy danych nie wykryją formularza ustawień, którego nie da się zapisać

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: N10, N11 (klasy danych); faza 7, punkt 5
- **Detail**: Dla pomieszczenia N10 wymaga „zapis przechodzi”, a dla ustawień opisuje tylko otwarcie. Implementacja, która dolicza błąd zapisanej wartości także po zatwierdzeniu, przejdzie wszystkie wymienione klasy i nigdy nie zapisze ustawień. W N11 brakuje startu z tytułem nieaktualnym od wcześniej, czyli stanu każdej instalacji sprzed tej poprawki, oraz strefy z pustą nazwą, którą przyjmuje okno „Zmień nazwę” (M13). Próba: tytuł sprzężenia to wtedy „Day - ” i tak pokażą go Naprawy. (TE-1, mapa)
- **Fix**: w N10 po „(21,0 i −0,5 zostają, górna 1,0 z błędem” dopisać „, zatwierdzenie bez zmian zapisuje 21,0 / −0,5 / 1,0 i usuwa zgłoszenie”. W N11 dopisać klasy: „nieaktualny tytuł przy pierwszym starcie wpisu (poprawiony, jedno uruchomienie)” i „strefa z pustą nazwą (tytuł z pustą częścią, bez wyjątku)”.
- **Decision**: PENDING

### F17 — Mapa i opis kolejności startu nie znają poprawy tytułu

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: `## Critical Implementation Details`; mapa: M2, M4, M9, M13, P2
- **Detail**: Opis kolejności mówi: „odczyt rejestru, budowa modelu, `runtime_data`, zgłoszenia, słuchacz, timer”. Faza 7 stawia przed tym zapis tytułów, a od tej kolejności zależy brak drugiego przeładowania. Wiersze M9 i M13 (zmiana nazwy) nie wskazują N11 ani fazy 7, M2 nie wskazuje N11, M4 nie wskazuje N10, a P2 nie wymienia zapisu do wpisu w czasie startu. (spojnosc, mapa)
- **Fix**: opis kolejności zacząć od „poprawa tytułów sprzężeń, odczyt podwpisów i rejestru, …” z dopiskiem „poprawa przed rejestracją słuchacza, inaczej wpis przeładuje się drugi raz”. Dopisać N11 i fazę 7 w M9 i M13, N11 w M2, N10 w M4, a w P2 „najpierw poprawa tytułów sprzężeń (faza 7)”.
- **Decision**: PENDING

### F18 — Tekst `missing_device` jest nieprawdziwy dla urządzenia o uszkodzonym rodzaju

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 7, punkt 1
- **Detail**: Plan każe użyć błędu „z istniejącym tekstem”: „A chosen device does not exist any more. Check the list and save again.” (`translations/en.json`, `config_subentries.room.error`). Dla usuniętego urządzenia pasuje. Urządzenie o uszkodzonym rodzaju nadal jest na liście integracji i ma zgłoszenie, więc „does not exist” myli. Tekst nie mówi też, że urządzenia nie ma już na liście w formularzu.
- **Fix**: w punkcie 1 dodać plik `translations/en.json`, a „z istniejącym tekstem” zamienić na „z tekstem pasującym do otwarcia i do zapisu: »A device of this room was removed or has damaged data, so it is not in the list. Check the list and save.«”.
- **Decision**: PENDING

### F19 — Uszkodzonej górnej granicy `true` nie da się naprawić samym zatwierdzeniem

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: faza 7, punkt 2; N10 (klasa `True`)
- **Detail**: Dla zapisu 21,0 / −0,5 / `true` formularz pokaże 1,0 z błędem. HA zapisuje opcje tylko wtedy, gdy różnią się od starych (`_async_update_entry`: `entry.options != options`), a w Pythonie `True == 1.0`. Próba: zatwierdzenie kończy się sukcesem, w opcjach zostaje `True`, wpis się nie przeładowuje, a zgłoszenie zostaje. Dziś ten sam zapis naprawia się przez podstawienie kompletu domyślnych. Skutek wymaga ręcznego wpisania `true` w pliku, a obejściem jest zapis innej wartości.
- **Fix**: w N10 zapisać klasę jako „`True` w nastawie” i dopisać: „`True` w górnej granicy: błąd przy otwarciu; zatwierdzenie 1,0 niczego nie zapisuje, bo HA uznaje `True` i 1,0 za równe. Przyjęte, dopóki taki zapis powstaje tylko przez ręczną edycję pliku”.
- **Decision**: PENDING

### F20 — Krok 7.6 nie sprawdza roadmapy, ADR ani planu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: faza 7, Automated Verification; krok 7.6
- **Detail**: Krok obiecuje cztery dokumenty, a oba polecenia `grep` czytają tylko `CLAUDE.md` i regułę HA. Przejdzie więc przy niepoprawionych `roadmap.md:77` i `:168`, `plan.md` (M4 w lukach i S-05 w fazie 1) i ADR 0002.
- **Fix**: w kryterium i w kroku 7.6 dopisać: „`grep -n "na konfigurację)\|odróżnia ją od strefy" context/foundation/roadmap.md` nic nie zwraca, a `grep -n "bieżących nazw stref" docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md` zwraca zdanie o nazwie sprzężenia”.
- **Decision**: PENDING
