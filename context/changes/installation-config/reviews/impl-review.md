<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Konfiguracja instalacji — cała zmiana

- **Plan**: context/changes/installation-config/plan.md
- **Scope**: wszystkie fazy (7 z 7); fazę 7 objął przegląd delty na drzewie a32e61d4, zacommitowanym w e16a852
- **Range**: 4aab90eaeb2d741ba4041ea95a1d7dbe970f2802..e16a8525de2e0d1a0a88d6714cf81f0a981287b8
- **Drzewo**: 833403226dfd95431e31c79c6905ddc16669a071
- **Date**: 2026-12-23
- **Verdict**: APPROVED (po poprawkach, drzewo a32e61d4; przed nimi NEEDS ATTENTION)
- **Findings**: 0 critical, 7 warnings, 10 observations (dwie z przeglądów delty: F16, F17); po poprawkach: czternaście naprawionych, jedna rozstrzygnięta planem (F12), dwie odłożone (F16, F17)
- **Pętla poprawek**: iteracja 1 z 3 · stan: `petla-poprawek.md` · otwarte blokujące i ważne: 0 · koniec: brak uwag
- **Przebiegi**: A: poprawnosc, testy, reguly · B: cykl-zycia, bledy, bezpieczenstwo · niezmienniki: N2, N6, N9, N5 · niezmienniki: N1, N3, N4, N7
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md (repo, śledzona), ~/.claude/CLAUDE.md i ~/.claude/rules/testy.md, pisanie-dla-ludzi.md (osobiste, poza repo)
- **Zasady fazy niesprawdzone**: — (plan nie ma linii `Zasady fazy:`)
- słabe testy: niesprawdzone (brak wzorców w konfiguracji projektu)

Gałąź docelowa: lokalna `main` (repo nie ma zdalnego). Numery linii w uwagach dotyczą kodu z 14c8b4d, sprzed poprawek. Poprawki są w commicie e16a852.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

Tabela pokazuje stan po poprawkach. Przed nimi Plan Adherence i Safety & Quality miały WARNING. Sprawdzenia automatyczne i kroki ręczne fazy 7 są zaliczone (`evidence/manual-panel-test-phase7-2026-12-23.md`).

## Kontrole automatyczne

Wyniki dla recenzowanego drzewa przejęte z `evidence/wyniki-weryfikacji.jsonl` (implement p6, 2026-12-23 00:04): ruff, mypy, pytest (362 testy) i hassfest zielone. Po poprawkach uruchomione ponownie: ruff, mypy, pytest (370 testów) i hassfest zielone. Kroki ręczne wszystkich faz mają dowody w `evidence/manual-panel-test-phase*.md`.

## Findings

### F1 — Formularz pomieszczenia bez słowa gubi usunięte urządzenie

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:444-446
- **Detail**: Gdy usunięto strefę, formularz pomieszczenia od otwarcia pokazuje błąd. Gdy usunięto zawór albo czujnik, urządzenie tylko znika z listy. Administrator, który poprawia samą nazwę, zapisuje pomieszczenie bez zaworu, a zgłoszenie w Naprawach znika. Gorszy przypadek: usunięta strefa i jej zawór. Zgłoszenie mówi wtedy tylko o strefie, więc o utracie zaworu w tym pomieszczeniu nie mówi ani formularz, ani Naprawy. To samo usunięcie przy już otwartym formularzu daje błąd. Oba scenariusze odtworzone przez prawdziwe formularze.
- **Fix A ⭐ Recommended**: Otworzyć formularz z komunikatem przy liście urządzeń, że urządzenie pomieszczenia usunięto albo jest uszkodzone. Ponowny zapis przechodzi.
  - Strength: Administrator dowiaduje się w obu scenariuszach. Wystarczą dwie linie i tekst, sprawdzone na kopii.
  - Tradeoff: Komunikat da się przeklikać; przy usuniętej strefie właściciel wybrał mocniejszą ochronę (`pytania.md`, P8).
  - Confidence: HIGH — z istniejących testów pada tylko ten, który utrwala dzisiejsze zachowanie.
  - Blind spot: Wyglądu w panelu nie sprawdzono.
- **Fix B**: Zostawić. O usuniętym urządzeniu mówi zgłoszenie w Naprawach.
  - Strength: Bez zmian w kodzie.
  - Tradeoff: Przy usuniętej strefie i zaworze naraz administrator nie dowie się o zaworze.
  - Confidence: HIGH — zachowanie jest przetestowane.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (propozycja `kod` odrzucona przez świeżego agenta: P8 rozstrzyga tylko strefę i obieg)
- **Decision**: FIXED (Fix A; P12, 2026-12-23, faza 7)

### F2 — Zgłoszenie o uszkodzonych danych każe usunąć pozycję, choć wystarczy ją zmienić

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/translations/en.json:260
- **Detail**: Tekst mówił „Delete it on the integration page and add it again.” Usunięcie strefy albo zaworu zostawia w innych pozycjach martwe odwołania i dodaje nowe zgłoszenia (próba: trzy po strefie, dwa po zaworze). Zmiana tej samej pozycji formularzem naprawia wszystko. Usunięcia wymaga tylko urządzenie o nieznanym rodzaju, a jego formularz sam to mówi.
- **Fix**: Tekst kieruje do „Reconfigure” albo do komunikatu, który się tam pokaże.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F3 — Lista wykluczonych urządzeń strefy nie mówi, czy strefa straciła zawór, czy czujnik

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Adherence
- **Location**: custom_components/predictive_regulator/models.py:41-43; context/foundation/roadmap.md:168; plan.md:141, :217
- **Detail**: Plan chce, żeby sterowanie zaworami (S-05) odróżniało po tej liście strefę, która straciła zawór, od strefy niesterowanej z założenia. Lista zawiera też czujniki i nie niesie rodzaju. Strefa bez zaworu po utracie czujnika wygląda tak samo jak strefa po utracie zaworu (próba). Rodzaju usuniętego urządzenia nie da się odtworzyć z zapisu. Dziś listy nikt nie czyta.
- **Fix A ⭐ Recommended**: Poprawić zdania w roadmapie i planie: lista mówi tylko, że strefa straciła jakieś urządzenie, a rozróżnienie ustala S-05.
  - Strength: Bez zmiany kształtu zapisu, zanim wiadomo, czego S-05 potrzebuje.
  - Tradeoff: S-05 może wymagać zmiany zapisu i migracji.
  - Confidence: MED — zależy od decyzji o zachowaniu zaworu w S-05.
  - Blind spot: Potrzeby S-05 nie są znane.
- **Fix B**: Zapisywać rodzaj urządzenia przy odwołaniu pomieszczenia i podawać go w modelu.
  - Strength: Zamiar planu spełniony także dla usuniętych urządzeń; integracja nie działa jeszcze na produkcji.
  - Tradeoff: Zmiana zapisu pomieszczenia, formularza, modelu, testów i ADR 0002; konfiguracja testowego HA do migracji albo ponownego wpisania.
  - Confidence: MED — nie próbowano.
  - Blind spot: Po ponownym zapisie pomieszczenia ślad i tak znika.
- **Klasa**: opis w kodzie `kod` (potwierdzony przez świeżego agenta), reszta wlasciciel
- **Decision**: FIXED (Fix A; roadmapa i plan: P14, 2026-12-23, faza 7; opis w `models.py` i w opisie testu wcześniej, auto: kod)

### F4 — ADR i plan twierdziły, że selektor encji sprawdza domenę po stronie serwera

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:14; plan.md:33
- **Detail**: W obrazie 2026.12.2 `EntitySelector` sprawdza tylko domenę podaną wprost w konfiguracji (`helpers/selector.py:1183`), a formularz podaje ją w `filter`. Próba: selektor przełącznika przyjął `light.kitchen`. Domenę sprawdza `read_device`, więc kod jest poprawny. Kto uwierzyłby ADR i usunął to sprawdzenie, dopuściłby światło jako zawór.
- **Fix**: Poprawić zdanie w obu dokumentach.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F5 — Żaden test nie pilnował, że encja urządzenia wykluczonego z modelu jest nadal zajęta

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/config_flow.py:356
- **Detail**: Kod działał poprawnie. Formularz porównujący encje z modelem zamiast z zapisem przyjąłby jedną encję w dwóch urządzeniach, a komplet testów byłby zielony.
- **Fix**: Test: encja wyłączona, przeładowanie, encja włączona, drugie urządzenie z tą encją odrzucone.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F6 — Przy jednym uszkodzonym ustawieniu formularz „Konfiguruj” podstawia domyślne także za poprawne wartości

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:129-133
- **Detail**: Zapis 21,0 / −0,5 / 9,0 ma złą tylko górną granicę. Formularz pokazuje 23,5 / −1,0 / +1,0 bez wskazania złego pola, a zatwierdzenie kasuje poprawne 21,0 i −0,5. Akcja „ustaw nastawę” w tej samej sytuacji chroni poprawne wartości i odsyła do tego formularza. Zgłoszenie w Naprawach podaje wartości domyślne, ale nie mówi, że zapisane były inne. Taki zapis powstaje tylko poza formularzem. Plan każe modelowi wziąć komplet domyślnych (`plan.md:306`), a o zawartości formularza nie mówi.
- **Fix A ⭐ Recommended**: Pokazać poprawne zapisane wartości, a domyślną tylko za uszkodzoną, z błędem przy tym polu od otwarcia.
  - Strength: Administrator widzi, co było złe, i niczego nie traci. Zgodne z zachowaniem akcji.
  - Tradeoff: Do zapisu formularz pokazuje 21,0, choć regulator pracuje na domyślnych 23,5.
  - Confidence: HIGH — sprawdzone na kopii, zmienia się jeden test.
  - Blind spot: Wyglądu w panelu nie sprawdzono.
- **Fix B**: Zostawić.
  - Strength: Formularz pokazuje to, na czym regulator teraz pracuje.
  - Tradeoff: Poprawne wartości giną po zatwierdzeniu.
  - Confidence: HIGH — zachowanie jest przetestowane.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (dwie uprawnione opcje)
- **Decision**: FIXED (Fix A; P12, 2026-12-23, faza 7)

### F7 — Zgłoszenie i lista podają sprzężenie pod nazwami stref sprzed zmiany

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:490; custom_components/predictive_regulator/__init__.py:166
- **Detail**: Tytuł sprzężenia powstaje przy jego zapisie. Po zmianie nazwy „Night” na „Attic” sprzężenie dalej nazywa się „Day - Night”. Od fazy 6 tę nazwę pokazują Naprawy. Gdy inna strefa dostanie zwolnioną nazwę „Night”, na liście mogą być dwa „Day - Night”, a zgłoszenie „delete it” nie mówi, którego dotyczy (próba).
- **Fix A ⭐ Recommended**: Odświeżać tytuł sprzężenia przy starcie wpisu, gdy obie strefy istnieją.
  - Strength: Naprawia listę w panelu i zgłoszenia. Sprawdzone na kopii: bez dodatkowego przeładowania.
  - Tradeoff: Nadpisuje nazwę, którą administrator nadał sprzężeniu poleceniem „Zmień nazwę”.
  - Confidence: MED — próba na kopii, bez panelu.
  - Blind spot: Uszkodzone dane sprzężenia wymagają sprawdzenia typów przed odczytem.
- **Fix B**: Zostawić i zapisać w ADR, że tytuł sprzężenia pochodzi z chwili zapisu.
  - Strength: Nazwa nadana ręcznie zostaje.
  - Tradeoff: Lista i Naprawy mogą wskazywać złe sprzężenie.
  - Confidence: HIGH — kod się nie zmienia.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (dwie uprawnione opcje)
- **Decision**: FIXED (Fix A; P13, 2026-12-23, faza 7)

### F8 — Pozycja z pustą nazwą dawała zgłoszenie z pustym miejscem

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/__init__.py:221-239
- **Detail**: Formularze odrzucają pustą nazwę, ale „Zmień nazwę” w panelu HA woła polecenie, które ją przyjmuje. Zgłoszenie brzmiało wtedy `Zone "" has no heating circuit` albo „these zones either: .”.
- **Fix**: Za pusty tytuł podstawiać w zgłoszeniach „no name”.
- **Klasa**: kod (brzmienie „(no name)” odrzucone przez świeżego agenta, przyjęte jego „no name”, bez nawiasów)
- **Decision**: FIXED (auto: kod)

### F9 — Dwa teksty zgłoszeń podawały niepełną drogę naprawy

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/translations/en.json:284, :308
- **Detail**: Przy kilku brakujących urządzeniach tekst kazał odpiąć zawór od jednego z dwóch pomieszczeń, choć może go trzymać więcej. Przy zajętej encji radził usunąć urządzenie i nie mówił, że jego pomieszczenia mają wtedy własne zgłoszenie. Oba stany powstają tylko poza formularzami.
- **Fix**: Poprawić oba zdania.
- **Klasa**: kod (brzmienie podane przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F10 — Trzy miejsca ADR i planu nie zgadzały się z gotowym kodem

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:60; plan.md:103, :112, :587
- **Detail**: ADR i plan mówiły, że zapis z dwóch otwartych formularzy może zostawić martwe odwołanie, a formularze to odrzucają. Plan podawał jeden tekst na powód, a kod ma trzy dodatkowe klucze. Plan nie wiedział, czy panel ma przycisk zmiany nazwy; ma.
- **Fix**: Poprawić zdania.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F11 — Trzy decyzje właściciela z faz 3 i 5 nie były zapisane w PRD ani w ADR

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/foundation/prd.md:107, :209; docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:26-30
- **Detail**: Brakowało odmowy dla kont systemowych, zwolnienia przełącznika po usunięciu strefy i wymaganego wyboru nowej strefy albo obiegu. Po archiwizacji zmiany powody zostałyby tylko w archiwum.
- **Fix**: Po jednym zdaniu na decyzję.
- **Klasa**: kod (potwierdzona dla tych trzech zdań; zdanie „przy konflikcie zostaje pierwsza pozycja” odrzucone, bo nikt o tym nie zdecydował, i nie zostało dopisane)
- **Decision**: FIXED (auto: kod)

### F12 — Zignorowanie zgłoszenia trwa tylko do następnej zmiany konfiguracji

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: custom_components/predictive_regulator/__init__.py:174
- **Detail**: Każda zmiana konfiguracji, także nastawy, przeładowuje wpis i tworzy zgłoszenia od nowa, więc „Ignoruj” znika. Wynika to z decyzji planu, że zgłoszenia są usuwane przy wyładowaniu i odtwarzane przy starcie (`plan.md:139`), ale skutku nikt nie nazwał. Podobnie nienazwany był skutek czytelnego `entity_id` (`plan.md:129`, `:155`): encja, która przejmie dawną nazwę innej, jest dla modelu tą samą encją.
- **Fix**: Zapisać oba skutki w konsekwencjach ADR. Kodu nie zmieniać.
- **Klasa**: kod dla zdań w ADR (potwierdzona); zachowanie rozstrzyga plan
- **Decision**: ACCEPTED (zachowanie według `plan.md:139`, `:155`, nie słowami właściciela; oba skutki dopisane do ADR)

### F13 — Nieużywana wartość w kodzie i lista typów niepowiązana z formularzami

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: custom_components/predictive_regulator/models.py:114; custom_components/predictive_regulator/const.py:76
- **Detail**: `ItemKind.CIRCUIT` nie miało użyć, bo obieg nigdy nie wypada z modelu. Listę typów podwpisów czytają tylko testy tekstów, więc nowy formularz bez wpisu na liście nie miałby sprawdzonych tekstów. Pozostałe stałe czytane tylko przez testy każe trzymać w `const.py` plan (`plan.md:332`, `:383`, `:461`).
- **Fix**: Usunąć wartość, dodać test zgodności listy z formularzami.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F14 — Reguły projektu i roadmapa opisują jeszcze model sprzed tej zmiany

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: CLAUDE.md:15; .claude/rules/integracja-ha.md:28; context/foundation/roadmap.md:77
- **Detail**: `CLAUDE.md` wymienia kondygnacje, które wypadły z modelu, i nie wymienia obiegów. Reguła i roadmapa mówią, że konfiguracja może iść do `Store`, a ADR 0002 i `tech-stack.md` trzymają ją w podwpisach i opcjach. Treść jest rozstrzygnięta (`frame.md`, ADR 0002), ale to pliki instrukcji spoza planu.
- **Fix**: W `CLAUDE.md` „kondygnacje” → „obiegi”; w regule usunąć „konfiguracja” z listy danych dla `Store`; w roadmapie „`Store` na konfigurację” → „`Store` na rejestr parametrów”.
- **Klasa**: wlasciciel (zgoda na zmianę plików instrukcji projektu)
- **Decision**: FIXED (P14, 2026-12-23, faza 7)

### F15 — Uwagi testerów nie miały żadnej trasy

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: evidence/manual-panel-test-phase4-2026-12-22.md, -phase5-, -phase6-2026-12-23.md
- **Detail**: Żadna uwaga testerów nie jest błędem względem planu ani PRD, ale kilka życzeń zniknęłoby przy archiwizacji.
- **Fix**: Wpisać je do `follow-ups/review-fixes.md`.
- **Klasa**: kod (sam zapis trasy, bez kontroli świeżego agenta)
- **Decision**: FIXED (wpisane do `follow-ups/review-fixes.md`)

### F16 — Test pustej nazwy nie obejmuje zgłoszenia o kilku brakujących urządzeniach

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: custom_components/predictive_regulator/__init__.py:235; tests/test_repairs.py
- **Origin**: delta
- **Detail**: Kod działa poprawnie. Usunięcie podstawienia „no name” w gałęzi z nawiasami nie kładzie żadnego testu.
- **Fix**: W teście dodać pomieszczenie z zaworem i czujnikiem zajętymi przez pozycje bez nazwy.
- **Decision**: FOLLOW-UP

### F17 — Urządzenie usunięte przy otwartym formularzu pomieszczenia znika bez słowa, gdy zapis zatrzymał inny błąd

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/config_flow.py:460-465 (drzewo a32e61d4)
- **Origin**: delta
- **Detail**: Błąd o utraconym urządzeniu pada tylko przy otwarciu (`user_input is None`). Komentarz obok mówi „Entered devices are checked above”, ale przy usuniętej strefie urządzeń nikt nie sprawdza, a przy kilku błędach urządzeń formularz pokazuje tylko pierwszy. Dwie próby przez prawdziwe formularze. Pierwsza: formularz otwarty, w drugiej karcie usunięto zawór i strefę. Zatwierdzenie pokazuje tylko błąd strefy, zawór znika z listy, a po wyborze nowej strefy pomieszczenie zapisuje się bez zaworu i bez zgłoszenia. Druga: w zatwierdzonej liście jest zawór zajęty przez inną strefę i usunięty czujnik. Formularz mówi tylko o zaworze. Tak samo było przed fazą 7. Kontrakt fazy 7 obejmuje tylko otwarcie, więc F1 jest zamknięta. Waga niska, bo przepada tylko informacja o urządzeniu, które ktoś usunął w czasie edycji tego pomieszczenia.
- **Fix**: Usunąć warunek `user_input is None` i drugie zdanie komentarza, dodać test pierwszego scenariusza. Na kopii obie próby pokazują wtedy błąd przy liście, a testy formularzy, Napraw, startu i modelu są zielone (326).
- **Klasa**: kod (propozycja, niepotwierdzona przez świeżego agenta)
- **Decision**: FOLLOW-UP

## Świadome decyzje

- **F12 — Zignorowanie zgłoszenia trwa tylko do następnej zmiany konfiguracji** · ACCEPTED · Why: wynika z decyzji planu o nietrwałych zgłoszeniach usuwanych przy wyładowaniu · Evidence: `plan.md:139`, `tests/test_repairs.py` test_ignored_issue_is_shown_again_after_a_reload · Valid while: zgłoszenia są usuwane przy wyładowaniu wpisu
- **F16 — Test pustej nazwy nie obejmuje zgłoszenia o kilku brakujących urządzeniach** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty, kod działa poprawnie · Evidence: — · Valid while: —
- **F17 — Urządzenie usunięte przy otwartym formularzu pomieszczenia znika bez słowa, gdy zapis zatrzymał inny błąd** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty; przepada tylko informacja o urządzeniu, które ktoś usunął w czasie edycji tego pomieszczenia, a tak samo było przed fazą 7 · Evidence: `custom_components/predictive_regulator/config_flow.py:460-465`, dwie próby przez formularze opisane w F17 · Valid while: błąd o utraconym urządzeniu pada tylko przy otwarciu formularza

### Wcześniejsze decyzje sprawdzone na HEAD

| Raport | Decyzja | Wynik |
|---|---|---|
| faza 3, F4 | test tylko konta chmury, dopóki warunek sprawdza `system_generated` | potwierdzone (`custom_components/predictive_regulator/__init__.py:125`); domknięte testem konta Supervisora |
| faza 3, F5 | plan nie wymieniał odmowy dla konta systemowego | domknięte w `plan.md:185` i `:370`; opisu kryterium 3.5 nie zmieniono, bo tytułów kroków w Progress się nie zmienia |
| faza 5, F8 | brak testu dwóch błędów naraz | domknięte testem |
| faza 5, F9 | opis reguły urządzeń | domknięte w `installation.py` |

## Zastosowane automatycznie

Baza: drzewo 833403226dfd95431e31c79c6905ddc16669a071, po poprawkach: 18391baefaf49fb1f6762f9f9ae32995127189f9. Klasy potwierdził świeży agent, a drugi zrobił przegląd delty: jedna drobna uwaga (F16). „Czerwony na zepsutej wersji” znaczy, że kod był poprawny, a test pada na celowo zepsutym kodzie, na którym stare testy były zielone.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F2 — Tekst o uszkodzonych danych | kod | `translations/en.json:260` | „Delete it … and add it again.” → „Select Reconfigure on it, check every value, fill in what is missing and submit, or do what the message shown there says.” | `test_damaged_item_is_repaired_without_deleting_it`: czerwony przed, zielony po | przywróć zdanie, usuń test |
| F3 — Opis listy wykluczonych urządzeń | kod | `models.py:41-43` | docstring `Zone` i opis testu w `tests/test_installation_model.py` | opisu nie da się przypiąć; testy obszaru zielone | przywróć oba opisy |
| F4 — Selektor encji w ADR | kod | `helpers/selector.py:1183` w obrazie | zdanie w ADR i w `plan.md:33` | dokument | przywróć zdania |
| F5 — Encja wykluczonego urządzenia | kod | `config_flow.py:356` | nowy test | `test_entity_of_a_left_out_device_is_still_taken`: czerwony na zepsutej wersji | usuń test |
| F8 — Pusta nazwa | kod | `__init__.py:221-239` | `const.py`: `ISSUE_UNNAMED_ITEM`; `__init__.py`: `_shown_name` | `test_item_without_a_name_leaves_no_gap_in_the_texts`: czerwony przed, zielony po | usuń stałą, funkcję i test |
| F9 — Dwa teksty | kod | `translations/en.json:284`, `:308` | nowe zdania o nawiasach i o pomieszczeniach usuniętego urządzenia | testy obszaru zielone; drogi naprawy sprawdzone próbami | przywróć zdania |
| F10 — ADR i plan wobec kodu | kod | `config_flow.py:174-184`; `__init__.py:198-207` | ADR „Konsekwencje”; `plan.md:103`, `:112`, `:587` | dokument | przywróć zdania |
| F11 — Decyzje w PRD i ADR | kod | `pytania.md` P4, P8, P9 | dwa zdania w PRD, jedno w ADR | dokument | usuń zdania |
| F12 — Skutki w ADR | kod | `__init__.py:174`; próba w kontenerze | dwa zdania w „Konsekwencjach” ADR | dokument | usuń zdania |
| F13 — Nieużywana wartość | kod | `models.py:114` | usunięte `ItemKind.CIRCUIT`, opis klasy | `test_every_item_type_has_a_form`: czerwony na zepsutej wersji | przywróć wartość, usuń test |
| Faza 3 F4 — Konto Supervisora | kod | `components/hassio/__init__.py:228` w obrazie | test sparametryzowany dwoma kontami | czerwony na zepsutej wersji | przywróć test |
| Faza 3 F5 — Odmowy w planie | kod | `__init__.py:125` | `plan.md:185`, `:370` | dokument | przywróć zdania |
| Faza 5 F8 — Dwa błędy naraz | kod | `config_flow.py:288`, `:443` | nowy test | `test_taken_name_and_removed_reference_are_both_shown`: czerwony na zepsutej wersji | usuń test |
| Faza 5 F9 — Opis reguły urządzeń | kod | `installation.py:367` | docstring `room_device_reason` | opis | przywróć opis |

## Sprawdzone bez uwag

- Próba losowa przez prawdziwe formularze: 400 ciągów po 100 kroków. Po każdym kroku model i zbiór zgłoszeń zgadzały się z osobno napisanym sprawdzeniem reguł, a pozycja przyjęta przez formularz nigdy nie dała konfliktu w modelu.
- Naprawa w losowej kolejności według tekstów zgłoszeń: 200 z 200 instalacji doszło do pustych Napraw.
- Uszkodzone dane: 150 tysięcy losowych konfiguracji bez wyjątku, każde zgłoszenie z kompletem wartości w tekście.
- Zgłoszenia pozycji nie zostają po nieudanym starcie, wyłączeniu, wyładowaniu ani usunięciu wpisu. Zgłoszenia wersji HA i innych integracji są nietknięte. Po restarcie zapisane wpisy są nieaktywne i sprzątane.
- 56 celowych zepsuć kodu fazy 6: testy wykryły 53, trzy pozostałe niczego nie zmieniają dla administratora.
- Wszystkie pozycje planu są zrobione, „What We're NOT Doing” zachowane, kroki wdrożeniowe „Brak.” zgodne z diffem.

## Czego nie sprawdzono

- Panelu w przeglądarce: nowych tekstów i pustej nazwy w oknie „Zmień nazwę” (odczyt kodu frontendu).
- HA 2026.12.0, czyli wersji minimalnej: próby szły na 2026.12.2.
- Reguły offsetu (N8) w przebiegu niezmienników: limit ośmiu reguł.
- Prawdziwej chmury HA i Supervisora.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N1 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F2 |
| N2 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F1 |
| N3 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F7 |
| N4 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F2 |
| N5 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F5 |
| N6 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | `custom_components/predictive_regulator/installation.py:355` (egzekucja); `custom_components/predictive_regulator/config_flow.py:398` (egzekucja); `tests/test_subentry_flows.py:1377` (klasa: wspólny przełącznik raz w strefie); `tests/test_subentry_flows.py:1462` (klasa: przełącznik w dwóch strefach); `tests/test_subentry_flows.py:1504` (klasa: usunięta strefa); `tests/test_subentry_flows.py:1557` (klasa: przeniesienie pomieszczenia); `tests/test_subentry_flows.py:1595` (klasa: czujnik w dwóch pomieszczeniach); `tests/test_installation_model.py:586` test_stored_switch_of_two_zones_stays_in_the_first_room |
| N7 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: uwaga F6 |
| N8 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | brak dowodu: nie sprawdzono: limit |
| N9 | całość | 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3 | `custom_components/predictive_regulator/__init__.py:113` (egzekucja); `tests/test_services.py:142` (klasa: bez użytkownika); `tests/test_services.py:157` (klasa: nie-administrator); `tests/test_services.py:176` test_system_account_with_administrator_rights_is_refused (klasa: konto systemowe); `tests/test_services.py:194` test_unknown_user_is_refused (klasa: nieznany użytkownik); `tests/test_services.py:379` (klasa: skrypt administratora) |
