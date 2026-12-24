<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Rejestr parametrów pracy, faza 8 (poprawki przed MR, iteracja 1 drugiej pętli)

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: tylko delta planu: „Phase 8: Poprawki przed MR (iteracja 1)”, jej wiersze w `## Progress` oraz zmienione razem z nią wiersze N4, N5, tabeli założeń, poziomów testów, E6 i E7. Przegląd fazy 7 jest w historii gita tego pliku (commit eab79b6), przegląd całego planu w commicie 9fb907e.
- **Mode**: Deep
- **Date**: 2026-12-24
- **Verdict**: SOUND (przed poprawkami REVISE)
- **Findings**: 0 critical, 1 warning, 7 observations; przegląd poprawek: 5 observations (F9–F13)
- **Unchecked**: ruff i mypy na próbnym kodzie; brzmienia z F9 do F12 po ich wpisaniu; celowe błędy wymienione w kryteriach 8.1 i 8.2; wygląd zgłoszeń w panelu (sprawdzi go krok 8.7)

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

Grounding: ścieżki ✓, symbole ✓, zakres z listą decyzji właściciela ✓ z jednym wyjściem poza nią (F3), Progress ↔ faza ✓ (4 automatyczne, 0 ręcznych), premises: 9 confirmed / 2 refuted / 0 unsettled

Potwierdzone próbą na kopii w kontenerze:

- Obie poprawki dają się wykonać tak, jak opisuje plan. Z próbnym kodem przechodzi cały istniejący zestaw, 1013 testów, bez zmiany żadnego testu.
- Czas wersji zawsze jest w ostatnim wpisie historii i przeżywa zapis oraz odczyt pliku. Każda droga zmiany dopisuje wpis (`R/registry.py:825, 903, 920, 1200`).
- Trzy nieudane zapisy, ponowny start i nowa zmiana: numer się powtarza, oznaczenie z czasem nie.
- Zapis wartości na granicy działa w domu, w strefie dziedziczącej, w strefie z samym zakresem i przy zakresie strefy, który zatrzymuje dom. Sprzeczna para daje odmowę, a sprzeczność tylko w strefie nie blokuje domu.

Obalone w brzmieniu z planu: „luka powstaje tylko wtedy, gdy ostatni zapis się nie udał” (F6) oraz ogólne założenie, że dwa oznaczenia bez czasu nigdy nie oznaczają dwóch zestawów. To drugie wymaga dwóch osobnych uszkodzeń historii i powtórzonego numeru, więc nie daje uwagi.

Wskazówka dla wykonawcy: celu uczenia nie wolno przycinać do dozwolonego przedziału parametru. Przy progu weta 0 cel −1 zrównałby się wtedy z wartością i zapis by nie powstał. Działa przycięcie do obecnej wartości plus i minus największy krok.

## Findings

### F1 — Zgłoszenie mówi, że regulator dostroił wartość, która się nie ruszyła, a jego rada nie wystarcza przy długości ochrony masy

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 8, krok 2 (`plan.md:809`)
- **Detail**: Plan: „teksty zgłoszeń zostają. Mówią, że regulator dostroił wartość do granicy, co jest tu nieścisłe, […] ale podana wartość, zakres i rada są prawdziwe”. Po pierwsze, tekst domu mówi „The regulator tuned "…" of the home to 20 min” (`R/translations/en.json:631, 639, 647, 655`), choć wartość wynosiła 20 od początku. Teksty stref są ścisłe: „tuned by the regulator, is 20 min”. Po drugie, rada każe rozszerzyć zakres. Przy długości ochrony masy to za mało, bo minimalny puls też ma domyślnie 20 minut, a ochrona nie może być od niego krótsza (`R/registry.py:302-307`, `R/parameters.py:293, 313`). Próba na kopii: po rozszerzeniu zakresu do 10–30 zgłoszenie znika, a uczenie w dół nadal jest odrzucane, już bez zgłoszenia. Odłożenie tekstów nie ma źródła ani wpisu w „What We're NOT Doing”. (obserwacja, przeslanki)
- **Fix A ⭐ Recommended**: Poprawić teraz cztery teksty domu na wzór stref: „"{parameter}" of the home, tuned by the regulator, is {value}, …”. Radę o pulsie odłożyć wpisem w „What We're NOT Doing” z trasą S-18.
  - Strength: tekst przestaje mówić nieprawdę; na kopii `tests/test_repairs.py` i `tests/test_package.py` przechodzą bez zmian.
  - Tradeoff: wychodzi poza listę uwag pętli. Zmienia `plan.md`, `R/translations/en.json` i jedno zdanie przy S-18 w `context/foundation/roadmap.md`.
  - Confidence: HIGH — sprawdzone na kopii.
  - Blind spot: administrator do S-18 nie dowie się o pulsie z tekstu; dziś nic się jeszcze nie uczy.
- **Fix B**: Zostawić wszystkie teksty i dopisać oba braki do „What We're NOT Doing” z trasą S-18.
  - Strength: faza nie rośnie.
  - Tradeoff: nieprawdziwe zdanie zostaje w kodzie do S-18. Zmienia `plan.md` i `context/foundation/roadmap.md`.
  - Confidence: HIGH — tylko dokumenty.
  - Blind spot: None significant
- **Decision**: FIXED (Fix A; właściciel, P43, 2026-12-24). Krok 3 fazy 8 ma cztery teksty i nowy test, wyłączenie z trasą S-18 jest w „What We're NOT Doing”, zdanie do roadmapy w kroku 4, kryteria 8.5 i 8.6, krok ręczny 8.7. Na kopii test pada na dzisiejszych tekstach domu i przechodzi na nowych, a hassfest zgłasza 0 błędów.

### F2 — Strefa, która zapisała wartość na granicy, blokuje też zmianę innego ustawienia domu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Phase 8, krok 2 (`plan.md:804`) i krok 3, zdania do ADR (`plan.md:842-843`)
- **Detail**: Plan: „Strefa przestaje iść za domem, dopóki administrator nie wyczyści pola”. Pytanie, na które odpowiedział właściciel, mówiło, że „psuje się tylko to, że strefa odłącza się od domu” (`pytania.md`, P42). Jest drugi skutek, odtworzony na kopii. Strefa ma zapisane 20 minut ochrony masy. Administrator podnosi w domu ochronę do 30 minut, a potem minimalny puls do 25. Drugi zapis jest odrzucany z nazwą strefy, bo jej 20 minut jest krótsze niż puls (`R/registry.py:343-347, 494-499`). Bez zapisu w strefie ta sama zmiana przechodzi. Sam mechanizm nie jest nowy: tak działa każda własna wartość strefy. (warunek-waznosci)
- **Fix A ⭐ Recommended**: Przyjąć i dopisać do „Konsekwencji” ADR jedno zdanie oraz do kroku 2 jeden test.
  - Strength: zachowanie jest takie jak przy każdej własnej wartości strefy, a błąd nazywa strefę.
  - Tradeoff: administrator musi wyczyścić albo podnieść pole w każdej takiej strefie. Zmienia `plan.md`, a w fazie 8 `docs/adr/0003-rejestr-parametrow-pracy.md` i `tests/test_parameters.py`.
  - Confidence: HIGH — odtworzone.
  - Blind spot: ile stref dostanie własną wartość, okaże się dopiero z uczeniem.
- **Fix B**: Przyjąć bez opisu.
  - Strength: nic nie dochodzi do fazy.
  - Tradeoff: ADR wymienia tylko jeden z dwóch skutków decyzji.
  - Confidence: HIGH — bez zmian.
  - Blind spot: None significant
- **Decision**: FIXED (Fix A; właściciel, P44, 2026-12-24). Skutek i test w kroku 2, punkt „Konsekwencji” ADR w kroku 4 (brzmienie po F9), reguła N8 i operacja M7. Na kopii test pada bez poprawki i przechodzi z próbnym kodem.

### F3 — Plan dodaje do zbieranych danych identyfikator rejestru, o którym właściciel nie decydował, i sam sobie w tym przeczy

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Lean Execution
- **Location**: Phase 8, krok 1 (`plan.md:770`), krok 3 (`plan.md:841, 844`), „Założenia do akceptacji” (`plan.md:162`)
- **Detail**: Właściciel wybrał, że zbieranie danych zapisuje numer i czas (`pytania.md`, P41, opcja A). Plan dla S-11 żąda trzech rzeczy: „identyfikator rejestru, numer i czas powstania wersji”. Tabela założeń wymienia tylko numer z czasem. Identyfikator jest już w pliku, a przyjęte założenie mówi, że dzięki niemu numery z dwóch rejestrów się nie mylą (`plan.md:164`), ale nikt nie rozstrzygnął, że ma trafić do każdego wektora. (rozszerzenie, spojnosc)
- **Fix A ⭐ Recommended**: Zostawić identyfikator i dopisać go w tabeli założeń (`plan.md:162`).
  - Strength: rozróżnia dane sprzed i po odtworzeniu uszkodzonego pliku także wtedy, gdy wersja nie ma czasu.
  - Tradeoff: jedno pole więcej przy każdym wektorze. Zmienia tylko `plan.md`.
  - Confidence: HIGH — treść odczytana.
  - Blind spot: None significant
- **Fix B**: Zapisywać tylko numer i czas: usunąć identyfikator z `VersionMark`, z nowego brzmienia ADR i z roadmapy.
  - Strength: dokładnie to, co wybrał właściciel.
  - Tradeoff: dwa rejestry z wersją bez czasu miałyby to samo oznaczenie. Zmienia `plan.md`.
  - Confidence: MED — nie próbowano.
  - Blind spot: None significant
- **Decision**: FIXED (Fix A; właściciel, P45, 2026-12-24). Tabela założeń i punkt 10 ADR w kroku 4.

### F4 — ADR miałby twierdzić, że zapis nie dotyczy wartości wpisanej przez administratora, a w domu dotyczy wartości równej domyślnej

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 8, krok 3, punkt 12 ADR (`plan.md:842`)
- **Detail**: Plan: „Wartości, którą administrator sam wpisał w tym miejscu, to nie dotyczy.” Dom nie zapisuje wartości równej domyślnej: `if zone_id is None and value == definition.default: value = None` (`R/registry.py:713-714`, reguła N1). Próba: administrator wpisuje w domu 20 minut ochrony masy, rejestr zostaje pusty, a uczenie w dół zapisuje 20 jako wyuczone i je zgłasza. Zachowanie wynika z reguły N1, nieprawdziwe jest tylko zdanie. Test „wartość administratora na granicy, w domu” (`plan.md:823`) musi więc użyć granicy innej niż wartość domyślna, na przykład 30. (warunek-waznosci)
- **Fix**: Uzgodnić trzy miejsca. Kod się nie zmienia.
  - ADR, przed (`plan.md:842`): „Wartości, którą administrator sam wpisał w tym miejscu, to nie dotyczy.”
  - ADR, po: „Wartości, którą administrator sam wpisał w tym miejscu, to nie dotyczy, chyba że w domu jest równa domyślnej, bo takiej rejestr nie zapisuje.”
  - „Znane ograniczenie” (`plan.md:811`): po pierwszym zdaniu dopisać „Wartość równa domyślnej, wpisana w domu, nie jest zapisana, więc liczy się jak domyślna i zgłoszenie daje.”
  - Test (`plan.md:823`): „wartość administratora na granicy, w domu i własna w strefie: bez zmian” → „wartość administratora na granicy, w domu inna niż domyślna i własna w strefie: bez zmian”.
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Fakt się zgadza, ale pierwsza wersja poprawki nie obejmowała linii 811 i 823, a P42 nie mówi o tym przypadku. Wersja wyżej jest uzupełniona po kontroli.
- **Decision**: FIXED (Fix; właściciel, P46, 2026-12-24). Nowe brzmienie sprawdził świeży agent: zgodne z kodem.

### F5 — Tabela założeń nadal mówi, że do odtworzenia ustawień wystarczy sam numer wersji

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: „Założenia do akceptacji” (`plan.md:163`)
- **Detail**: Wiersz o historii: „Z numeru wersji rejestru i wersji integracji da się odtworzyć wartości z okresu objętego historią”. Sąsiedni wiersz, reguła N5 i decyzja właściciela mówią już, że sam numer może się powtórzyć (`plan.md:69, 162`, `pytania.md`, P41), a nowy punkt ADR, że ustawień utraconych po nieudanym zapisie odtworzyć się nie da (`plan.md:843`). (spojnosc)
- **Fix**: Uzgodnić wiersz z decyzją.
  - Przed: „Z numeru wersji rejestru i wersji integracji da się odtworzyć wartości z okresu objętego historią”
  - Po: „Z numeru wersji rejestru z czasem jej powstania i wersji integracji da się odtworzyć wartości z okresu objętego historią, z wyjątkiem zmian, których nie ma w pliku”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Czas wynika z P41, a warunek na końcu właściciel jeszcze nie widział. Pierwsza wersja warunku nie obejmowała kopii zapasowej; wersja wyżej jest poprawiona po kontroli.
- **Decision**: FIXED (Fix; właściciel, P46, 2026-12-24). Nowe brzmienie sprawdził świeży agent: zgodne.

### F6 — Ten sam numer może się powtórzyć także bez awarii zapisu przed restartem HA

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 8, krok 1 (`plan.md:769`)
- **Detail**: Plan: „luka powstaje tylko wtedy, gdy ostatni zapis przed ponownym startem się nie udał albo przerwał go zanik zasilania”. Są dwa inne przypadki. Przywrócenie kopii zapasowej wgrywa starszy plik po samych udanych zapisach (`HA/backup_restore.py:138-147`, kopia obejmuje `.storage`: `HA/components/backup/const.py:16`). Zmiana nastawy albo strefy przeładowuje integrację bez restartu HA i czyta plik od nowa (`R/__init__.py:283, 312-314`), więc po nieudanym zapisie „ponowny start” to także to przeładowanie. Numer z czasem rozróżnia zestawy w obu przypadkach, więc sposób poprawki się nie zmienia. Nie ustalono, czy po przywróceniu kopii zostaną zebrane dane z obu okresów, bo pełne przywrócenie cofa także je. (przeslanki)
- **Fix**: Poprawić opis przyczyny.
  - Przed: „luka powstaje tylko wtedy, gdy ostatni zapis przed ponownym startem się nie udał albo przerwał go zanik zasilania. Następny udany zapis w tym samym przebiegu zapisuje cały stan, więc niczego nie gubi;”
  - Po: „luka powstaje, gdy integracja startuje z pliku starszego niż ustawienia, które już obowiązywały: po nieudanym albo przerwanym zapisie, także przy przeładowaniu wpisu bez restartu HA, oraz po przywróceniu starszego pliku z kopii zapasowej. Następny udany zapis w tym samym przebiegu integracji zapisuje cały stan, więc po nieudanym zapisie niczego nie gubi;”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Fakty się zgadzają, ale to nowy opis przyczyny, a pierwsza wersja przeczyła sobie przy kopii zapasowej. Wersja wyżej jest poprawiona po kontroli.
- **Decision**: FIXED (Fix; właściciel, P46, 2026-12-24). Nowe brzmienie sprawdził świeży agent: zgodne. Tę samą przyczynę podaje teraz punkt 10 ADR, a dwa pozostałe miejsca poprawiła F10.

### F7 — Krok 2 nie każe poprawić opisu funkcji, której zachowanie zmienia

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 8, krok 2, „Contract”
- **Detail**: Krok 1 każe dostosować opis `record_skipped`, a krok 2 nie wspomina o opisie `change_learned`. Ten mówi o przesuwaniu wartości i o odmowach: „Return the state with a learned value moved toward the target” (`R/registry.py:838-845`). Po fazie funkcja zapisuje też wartość, która się nie ruszyła, i odłącza strefę od domu, więc czytelnik uznałby to za błąd. (spojnosc)
- **Fix**: Dopisać w kontrakcie kroku 2 punkt: „opis `change_learned` nie mówi dziś o zapisie wartości, która się nie rusza. Dopisuje się do niego zapis wartości leżącej na granicy i to, że strefa dostaje wtedy własną wartość;”
- **Kontrola oczywistej odpowiedzi**: nie potwierdzona. Uwaga jest słuszna, ale dokłada punkt pracy do kontraktu kroku.
- **Decision**: FIXED (Fix; właściciel, P46, 2026-12-24). Nowe brzmienie sprawdził świeży agent: zgodne.

### F8 — Reguła o sprzecznych wartościach nie wymienia fazy, która dodaje jej nowy przypadek

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: „Mapa zmiany”, reguła N8 (`plan.md:72`)
- **Detail**: Krok 2 powołuje się na regułę: „taki zapis jest odrzucany jak każda zmiana uczona (N8)” i żąda czterech testów sprzecznej pary (`plan.md:808, 824, 830`). Wiersz N8 kończy się na fazie 6, a w klasach danych nie ma uczenia od wartości na granicy, choć wiersze N4 i N5 plan uzupełnił. (mapa)
- **Fix**: Uzupełnić komórki N8, bez zmiany treści reguły.
  - Klasy danych: „…; wyjście ze sprzeczności jednym zapisem” → „…; wyjście ze sprzeczności jednym zapisem; uczenie poza granicę, na której wartość już leży, przy sprzeczności w domu, tylko w strefie i odziedziczonej z domu”.
  - Faza: „2, 4, 5, 6” → „2, 4, 5, 6, 8”.
  - Testy miejsc: „reguły rejestru → `tests/test_parameters.py` · Docker · faza 2” → „reguły rejestru → `tests/test_parameters.py` · Docker · fazy 2 i 8”.
- **Decision**: FIXED (Fix; poprawka automatyczna: oczywista odpowiedź; źródło `plan.md:808, 824, 830` i wymagany kształt mapy, potwierdził świeży agent)

## Uwagi z przeglądu poprawek

Świeży recenzent sprawdził różnicę planu po poprawkach F1 do F8 i przeczytał całą fazę 8.

### F9 — Zdanie do ADR o zablokowanym pulsie było nieprawdziwe przy domyślnej ochronie masy domu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 8, krok 4, „Konsekwencje” (`plan.md:868`)
- **Detail**: Zdanie pomijało warunek z kroku 2, że dom ma ochronę masy 30 minut. Przy domyślnych 20 minutach puls 25 jest odrzucany także po wyczyszczeniu pola strefy, wtedy z błędem domu (`R/registry.py:302-307, 478-508`). (spojnosc, przeslanki)
- **Fix**: Podać pełny przykład: dom 30 minut, strefa własne 20, puls 25.
- **Decision**: FIXED (Fix; doprecyzowanie zdania zleconego w P44; not re-reviewed)

### F10 — Przywrócenie kopii zapasowej jako przyczyna powtórki numeru nie dotarło do reguły N5 i do „Konsekwencji” ADR

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: reguła N5 (`plan.md:69`) i Phase 8, krok 4 (`plan.md:867`)
- **Detail**: Oba miejsca wymieniały tylko nieudany zapis, a krok 1 i punkt 10 ADR także starszy plik z kopii. (spojnosc)
- **Fix**: Dopisać drugą przyczynę w obu miejscach.
- **Decision**: FIXED (Fix; dokończenie F6 z P46; not re-reviewed)

### F11 — Mapa zmiany nie wymieniała testu tekstów ani nowych skutków zapisu uczonego

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: reguła N4 (`plan.md:68`) i operacja M7 (`plan.md:87`)
- **Detail**: Kryterium 8.5 powołuje się na N4, a wiersz N4 nie miał testu tekstów. M7 nie wymieniała reguł N1 i N8 ani fazy 8. (mapa)
- **Fix**: Uzupełnić komórki obu wierszy, bez zmiany treści reguł.
- **Decision**: FIXED (Fix; wymagany kształt mapy, wskazał świeży recenzent; not re-reviewed)

### F12 — „Też 20 minut” w zdaniu do roadmapy nie miało się do czego odnieść

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Phase 8, krok 4, S-18 (`plan.md:869`)
- **Detail**: Opis S-18 nie podaje, ile trwa ochrona masy, więc nowy czytelnik nie wie, co jest równe. (spojnosc)
- **Fix**: „(domyślnie też 20 minut)” → „(domyślnie oba trwają 20 minut)”.
- **Decision**: FIXED (Fix; doprecyzowanie zdania zleconego w P43; not re-reviewed)

### F13 — Kryteria fazy 8 nie uruchamiają całego zestawu testów, a po fazie nie ma bramek

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: Phase 8, „Automated Verification”, trzeci punkt, i wiersz 8.3 w `## Progress`
- **Detail**: Kryteria 8.1, 8.2 i 8.5 obejmują cztery pliki testów, a 8.3 lint, format i typy. Faza 7 kończyła się pełnym zestawem, „bo repo nie ma osobnych bramek” (kryterium 7.7, `plan.md:725`), i tak jest nadal. Ogólna zasada workflow każe zostawiać pełny przebieg bramkom, więc źródła się różnią. Ryzyko jest małe: próbny kod przeszedł 1013 testów.
- **Fix A ⭐ Recommended**: 8.3 w obu miejscach: „Lint, format, typy i pełny pytest przechodzą na końcu fazy, bo repo nie ma osobnych bramek: `docker compose -f docker-compose.yaml run --rm ha-test`”.
  - Strength: regresja w formularzach, migracji albo starcie wychodzi przed commitem.
  - Tradeoff: jeden dłuższy przebieg. Zmienia tylko `plan.md`.
  - Confidence: HIGH — tak kończyła się faza 7.
  - Blind spot: None significant
- **Fix B**: Zostawić kryteria.
  - Strength: zgodnie z ogólną zasadą workflow.
  - Tradeoff: całego zestawu nikt nie uruchomi, bo bramki są pominięte.
  - Confidence: HIGH — bez zmian.
  - Blind spot: None significant
- **Decision**: FIXED (Fix A; właściciel, P47, 2026-12-24)

## Triage

- Rozstrzygnięte przez właściciela 2026-12-24: F1 (P43), F2 (P44), F3 (P45), F4 do F7 (P46), F13 (P47).
- Poprawione automatycznie: F8. Doprecyzowane po przeglądzie poprawek w granicach decyzji P43, P44 i P46: F9, F10, F12. Kształt mapy: F11.
- Delta re-review: 5 new findings (F9–F13). Poprawek F9–F12 nikt już osobno nie czytał.
- Czekają na decyzję właściciela: brak.
- Werdykt końcowy: SOUND.
- Werdykty w tabeli wyżej opisują plan przed poprawkami. Numery linii w F1 do F8 dotyczą planu sprzed poprawek.
