<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Rejestr parametrów pracy

- **Plan**: context/changes/parameter-registry/plan.md
- **Scope**: Phase 4 of 6
- **Range**: 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c..7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c (kod fazy niezacommitowany, drzewo 13758899a561bec59526566fe7c6c474689bb4b3)
- **Date**: 2026-12-23
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 4 warnings, 13 observations (w tym F14–F17 z przeglądu delty)
- **Przebiegi**: A: poprawnosc, testy, reguly · B: operacje, cykl-zycia, bledy · niezmienniki: N7, N8, N9, N2 (skrótowo N1, N10, N11)
- **Przeniesione do przeglądu całości**: bezpieczenstwo
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0001 (repo, śledzona, częściowo), docs/adr/0002 (repo, śledzona), docs/adr/0003 (repo, śledzona), /Users/artkoz8/.claude/rules/testy.md (osobista, poza repo), /Users/artkoz8/.claude/CLAUDE.md (osobista, poza repo), /Users/artkoz8/Projects/HA/CLAUDE.md (nadrzędna, poza repo)
- **Zasady fazy niesprawdzone**: —

- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii dotyczą kodu sprzed poprawek z triage.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

W kodzie produkcyjnym nie znaleziono błędu, który gubi dane albo zapisuje niedozwoloną wartość. Wszystkie ostrzeżenia dotyczą brakujących testów.

Kryteria automatyczne przejęte z implementacji dla tego samego drzewa: lint, format i typy (18:27:16), testy obszaru (18:27:23), hassfest (18:27:39). Pełny zestaw powtórzony w przeglądzie: 819 zielonych. Kroki ręczne 4.5–4.8 są otwarte: zrobi je osobny tester.

Wcześniejsze świadome decyzje: dobry plik rejestru wgrany przy działającym HA jest odkładany jako uszkodzony (F8 z przeglądu fazy 3). Warunek potwierdzony: HA nadal czyta listę plików `.storage` tylko przy starcie (`homeassistant/helpers/storage.py` w obrazie 2026.12.2, bez zmiany wersji), a faza 4 nie dodaje przenoszenia ustawień między instalacjami.

## Findings

### F1 — Testy nie pilnują, że inna stara sprzeczność nie blokuje zmiany nastawy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/registry.py:389
- **Detail**: Nastawę może odrzucić tylko granica bezpieczeństwa. Po usunięciu tego warunku cały zestaw testów przechodzi, a stara sprzeczność „puls 25 min, ochrona masy 20 min” odrzuca nastawę 22,0 z tekstem o granicy bezpieczeństwa 20 °C (N8). Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Test: sprzeczna para ochrony masy, nastawa 22,0 zapisuje się.
- **Decision**: FIXED (auto: kod)

### F2 — Testy nie pilnują, że formularz bez jednego z pól jest odrzucany

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:135 i :97
- **Detail**: Wymagalność pola to jedyna ochrona przed cichym powrotem do wartości domyślnej. Po zamianie pola na opcjonalne wszystkie testy przechodzą, a brak pola zmienia granicę bezpieczeństwa z 24,0 na 26,5 °C i formularz pokazuje powodzenie. Pusty formularz nastawy zapisałby domyślne 23,5. Faza 5 potrzebuje pól opcjonalnych dla strefy, więc pomyłka jest realna. Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Test wysłania każdego formularza bez każdego z jego pól.
- **Decision**: FIXED (auto: kod)

### F3 — Testy nie pilnują komunikatu, który podaje liczbę 0

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:202
- **Detail**: Próg weta ma domyślnie 0. Podniesienie dolnej granicy jego zakresu do 0,1 daje błąd „zakres pomija wartość 0”. Gdyby 0 potraktować jak brak liczby, tekst nie dostałby swojej zmiennej, a testy nadal byłyby zielone. Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Przypadek progu weta w teście odrzuconych pól.
- **Decision**: FIXED (auto: kod)

### F4 — Gdy dwa pola są błędne, formularz potrafi zaznaczyć tylko jedno

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: R/config_flow.py:206-209
- **Detail**: Administrator wpisuje czas nagrzewania 31 (zakres do 30) i czas stygnięcia 91 (zakres do 90). Formularz zaznacza tylko nagrzewanie, a stygnięcie wygląda na przyjęte. Odmowa stygnięcia wraca po następnym zatwierdzeniu. Zła wartość się nie zapisuje. Przyczyna: wszystkie teksty błędów formularza dzielą zmienne, więc jeden tekst nie może podać dwóch liczb. Plan wymaga błędu przy polu i nie zapisuje tego wyjątku (odstępstwo 1 wykonawcy). Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Drugie pole dostaje ogólny błąd bez liczby: „Ta wartość też jest odrzucona, powód zobaczysz po poprawieniu poprzedniej”.
  - Strength: Żadne odrzucone pole nie wygląda na przyjęte. Jeden nowy tekst. Formularz strefy z fazy 5 użyje tego samego kodu.
  - Tradeoff: Powód drugiego błędu nadal widać dopiero po drugim zatwierdzeniu.
  - Confidence: HIGH — sprawdzone na kopii, padają tylko testy, które przypinają dzisiejsze zachowanie.
  - Blind spot: Wygląd w panelu niesprawdzony.
- **Fix B**: Zostawić kod i dopisać wyjątek do planu.
  - Strength: Bez nowego tekstu i bez zmiany kodu.
  - Tradeoff: Administrator poprawia jedno pole i dopiero wtedy dowiaduje się o drugim.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Zaznaczać oba pola”)

### F5 — Po odrzuconym zatwierdzeniu znika oznaczenie uszkodzonej wartości

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: R/config_flow.py:362
- **Detail**: Zapisany czas nagrzewania jest uszkodzony, więc formularz pokazuje domyślne 20 minut i oznacza pole. Administrator wpisuje w innym polu 91 i dostaje odmowę. Formularz pokazuje już tylko błąd tego drugiego pola. Po poprawce zapis przyjmuje też 20 minut, bez ponownego ostrzeżenia. Reguła planu mówi, że uszkodzenie widać przy polu, dopóki administrator go nie zatwierdzi (N9, `plan.md:73`), a krok formularza mówi tylko o otwarciu (`plan.md:398`). Odtworzone w kontenerze. Klasa: regula (tryb cienia, więc pytanie do właściciela).
- **Propozycja automatu**: poprawka-a
- **Fix A ⭐ Recommended**: Po odmowie oznaczenia uszkodzonych pól zostają obok nowych błędów.
  - Strength: Zgodne z regułą planu. Kilka linii w tym samym miejscu.
  - Tradeoff: Oznaczenie zostaje też przy polu, w którym administrator wpisał już dobrą wartość, aż do zapisu.
  - Confidence: HIGH — sprawdzone na kopii.
  - Blind spot: Formularz nastawy zachowuje się tak samo jak dziś formularz domu, ale ma jedno pole, więc niczego nie ukrywa.
- **Fix B**: Zostawić, oznaczenie jest tylko przy otwarciu.
  - Strength: Kod bez zmian. Naprawy (faza 6) pokażą uszkodzenie do udanego zapisu.
  - Tradeoff: Po odmowie łatwo zatwierdzić wartość domyślną, nie wiedząc o tym.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Zostaje do zapisu”)

### F6 — Ustawienie zmienione w drugim oknie daje błąd niezgodny z tym, co widać w formularzu

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/config_flow.py:172 i :363
- **Detail**: Administrator ma otwarty formularz z zakresem 15–30. W drugim oknie ktoś zapisuje 10–18. Administrator zmienia dolną granicę na 19 i dostaje błąd „górna granica nie może być niższa niż 19” przy polu, które pokazuje 30. Ponowne wpisanie 30 nic nie daje, bo formularz nie widzi w nim zmiany. Pomaga inna liczba albo zamknięcie i ponowne otwarcie. Dane zostają poprawne. Odtworzone w kontenerze. Klasa: wlasciciel (dwie uprawnione opcje).
- **Fix A ⭐ Recommended**: Po odmowie pola, których administrator nie zmienił, pokazują bieżące wartości.
  - Strength: Błąd zgadza się z tym, co widać, i da się go poprawić w tym samym oknie. Cudza zmiana nadal nie ginie.
  - Tradeoff: Liczby w niezmienionych polach mogą się zmienić po odmowie bez osobnego wyjaśnienia.
  - Confidence: HIGH — sprawdzone na kopii; panel HA po odmowie buduje formularz od nowa z podpowiedzi (`_processStep` w paczce frontendu w obrazie 2026.12.2).
  - Blind spot: W panelu nie klikane.
- **Fix B**: Zostawić, wystarczy otworzyć formularz ponownie.
  - Strength: Kod bez zmian.
  - Tradeoff: Mylący komunikat w rzadkim przypadku dwóch okien.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: Częstość po włączeniu uczenia (S-18) nieznana.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Bieżące wartości”)

### F7 — Formularz otwarty przed uszkodzeniem pliku zatwierdza uszkodzenie, którego nie pokazał

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/config_flow.py:357
- **Detail**: Formularz pokazuje czas nagrzewania 25 bez błędu. W tym czasie plik się uszkadza, a integracja się przeładowuje i używa domyślnych 20. Administrator zatwierdza formularz bez zmian: zapis się udaje, obowiązuje 20, a uszkodzenie schodzi z listy, choć nikt go nie widział. Ślad zostaje w logu i w historii. Odtworzone w kontenerze. Przypadek wymaga uszkodzenia pliku przy działającym HA i otwartym formularzu. Klasa: wlasciciel.
- **Fix A**: Zatwierdzać tylko te uszkodzenia, które formularz pokazał przy otwarciu.
  - Strength: Uszkodzenie nigdy nie znika bez wiedzy administratora.
  - Tradeoff: Formularz pamięta dodatkową listę, a faza 5 musi ją powtórzyć dla strefy.
  - Confidence: MED — nie próbowane.
  - Blind spot: Zgłoszenie o odtworzonym pliku ma ten sam problem i wymagałoby tej samej zasady.
- **Fix B ⭐ Recommended**: Przyjąć świadomie i zostawić kod.
  - Strength: Bez dodatkowego stanu dla trzech zdarzeń naraz.
  - Tradeoff: W tym przypadku o uszkodzeniu mówi tylko dziennik i historia.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: ACCEPTED (Fix B, właściciel 2026-12-23: „Może, bez zmian”)

### F8 — Przy zepsutym zapisie ponawianie przeniesienia offsetu mnoży nazwy uszkodzonego pliku

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: R/parameter_store.py:371 (ponawianie z R/parameter_store.py:228-241)
- **Detail**: Plik ustawień ma złą budowę, a dysk nie przyjmuje nowego. Przeniesienie offsetu kończy się wtedy prośbą o ponowienie, a HA ponawia najrzadziej co 10 minut. Każda próba nadaje temu samemu plikowi kolejną nazwę i pisze błąd w dzienniku, czyli około 144 razy na dobę do naprawy dysku. Próba w kontenerze: 20 ponowień, 21 nazw. Miejsca na dane to nie zajmuje, bo nazwy wskazują jeden plik. Właściciel przyjął kolejną nazwę „przy każdym starcie” (P10); nowy fakt to ponawianie bez restartu. Dotyczy tylko wpisu sprzed tej wersji, a jedyny taki jest na testowym HA. Klasa: wlasciciel.
- **Fix A**: Przed nadaniem nazwy sprawdzić, czy ten sam plik już ma nazwę zapasową, i jej użyć.
  - Strength: Jedna nazwa niezależnie od liczby prób, także przy kolejnych startach.
  - Tradeoff: Dodatkowe przeszukanie katalogu i test dla dwóch awarii naraz.
  - Confidence: MED — nie próbowane.
  - Blind spot: None significant.
- **Fix B ⭐ Recommended**: Przyjąć świadomie i zostawić kod.
  - Strength: Dane nie giną, a przypadek kończy się razem z przeniesieniem jedynego starego wpisu.
  - Tradeoff: Przy dwóch awariach naraz w `.storage` przybywa nazw, które trzeba usunąć ręcznie.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: ACCEPTED (Fix B, właściciel 2026-12-23: „Zostawić bez zmian”)

### F9 — Gdy nowy zakres przesuwa wartość uczoną, błąd nie pasuje do pokazanej liczby

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: R/registry.py:503-528 (`_errors`)
- **Detail**: Strefa ma własny zakres horyzontu 70–80, a wartość domu, do której regulator doszedł sam, to 76. Administrator zmienia tylko dolną granicę domu na 82. Odmowa jest słuszna, bo wartość musiałaby przejść na 82, czyli poza zakres strefy. Błąd stoi jednak przy wartości, której nikt nie ruszał, i mówi, że leży ona poza zakresem do 80, choć pole pokazuje 76. Odtworzone w kontenerze. Wartości uczone powstaną dopiero w S-18, więc dziś nikt tego nie zobaczy. Klasa: wlasciciel.
- **Fix A**: Poprawić teraz: błąd przy zmienionym końcu zakresu, z wartością po przesunięciu.
  - Strength: Komunikat wskazuje pole, które administrator zmienił.
  - Tradeoff: Nowe teksty i zmiana reguły w `registry.py` dla przypadku, którego jeszcze nie ma.
  - Confidence: MED — nie próbowane.
  - Blind spot: Kształt uczenia z S-18.
- **Fix B ⭐ Recommended**: Odłożyć do pierwszego uczenia wartości (S-18) i zapisać w `follow-ups/review-fixes.md`.
  - Strength: Tekst powstanie, gdy będzie wiadomo, jak uczenie wygląda dla administratora.
  - Tradeoff: Trzeba o tym pamiętać w S-18.
  - Confidence: HIGH — produkcja nie tworzy dziś wartości uczonych.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Poprawić teraz”)

### F10 — Testy nie pilnują, że cudza zmiana przetrwa odrzucone zatwierdzenie

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/config_flow.py:341
- **Detail**: Istniejący test sprawdza tylko udany pierwszy zapis. Gdyby po odmowie zmienić samą zapamiętaną podstawę porównania, drugie zatwierdzenie cofnęłoby tolerancję 0,8 zapisaną w międzyczasie do 0,5, a testy byłyby zielone. Kod jest dziś poprawny. Klasa: kod.
- **Fix**: Test: otwarcie, zmiana tolerancji z boku, odmowa, poprawka, tolerancja nadal 0,8.
- **Decision**: FIXED (auto: kod)

### F11 — Krok, jednostka i opis limitów pola nie są w testach powiązane z katalogiem

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:113-124, R/translations/en.json (opisy pod polami)
- **Detail**: Błędy odsyłają administratora do limitów i kroku podanych pod polem. Wartości katalogu są tymczasowe, a po ich zmianie opis mógłby zostać stary, pole mogłoby dostać zły krok albo jednostkę i żaden test by nie padł. Dziś wszystkie 21 opisów zgadza się z katalogiem. Klasa: kod.
- **Fix**: Test pól wszystkich grup i test opisów wszystkich parametrów wobec katalogu.
- **Decision**: FIXED (auto: kod)

### F12 — Testy nie pilnują nazwy strefy bez tytułu w komunikacie

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/schema.py:315
- **Detail**: HA pozwala nadać strefie pusty tytuł. Kod pisze wtedy „no name”, tak jak zgłoszenia w Naprawach, ale bez tego warunku testy też przechodzą, a administrator widzi pusty cudzysłów. Klasa: kod.
- **Fix**: Test błędu strefy z pustym tytułem i z samymi spacjami.
- **Decision**: FIXED (auto: kod)

### F13 — Testy nie pilnują przeniesienia offsetu przy pliku o złej budowie i pełnym dysku

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: R/parameter_store.py:232-238
- **Detail**: Odczyt kontrolny trafia wtedy na plik, który nie jest plikiem HA. Kod prosi o ponowienie startu i zostawia offset w opcjach. Bez obsługi tych wyjątków przeniesienie kończy się na stałe błędem, a testy są zielone (N7, P3). Kod jest dziś poprawny. Kontrola klasy odrzuciła `kod`, bo pierwsza wersja testu obejmowała jeden z trzech rodzajów złej budowy. Klasa: wlasciciel.
- **Fix A ⭐ Recommended**: Dopisać w `tests/test_migration.py` jeden test z trzema treściami pliku: bez wersji, z wersją jako tekstem i z wersją 0.
  - Strength: Każdy z trzech wyjątków ma przypadek, który pada po jego usunięciu.
  - Tradeoff: Trzy dodatkowe przebiegi testu dla dwóch awarii naraz.
  - Confidence: HIGH — kontrola klasy uruchomiła tę wersję na kopii: na kodzie fazy przechodzi, a na każdym z trzech mutantów pada.
  - Blind spot: None significant.
- **Fix B**: Zostawić bez testu.
  - Strength: Mniej testów.
  - Tradeoff: Późniejsza zmiana może po cichu zamienić ponawianie w trwały błąd startu.
  - Confidence: HIGH — nic się nie zmienia.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A, właściciel 2026-12-23: „Dopisać test”)

### F14 — Żaden test nie pilnował, że wartość zepchnięta w dół daje błąd przy górnej granicy

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Origin**: delta
- **Location**: R/registry.py:518 (`_moving_end`)
- **Detail**: Gdy administrator zmienia obie granice zakresu, błąd ma stać przy tej, na której zatrzymałaby się wartość uczona. Testy sprawdzały tylko ruch w górę: po zamianie kierunku na stałe „w górę” przechodziły. Kod był poprawny.
- **Fix**: Test ruchu w górę i w dół przy obu zmienionych granicach.
- **Decision**: FIXED (w zakresie decyzji właściciela do F9)

### F15 — Opisy dwóch funkcji formularza mówiły nieprawdę po drugiej odmowie

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Origin**: delta
- **Location**: R/config_flow.py (`_edits`, `_refilled`)
- **Detail**: Opis nazywał podstawę porównania „tym, co formularz pokazał”. Po odmowie formularz pokazuje wpis administratora, a podstawą są wartości z rejestru. Kto w fazie 5 zastosowałby opis dosłownie, zgubiłby wpis przy następnym zatwierdzeniu.
- **Fix**: Oba opisy mówią o wartościach z rejestru, bez odrzuconych wpisów.
- **Decision**: FIXED (tylko opis, w zakresie decyzji właściciela do F6)

### F16 — Tekst o drugim odrzuconym polu obiecywał powód po poprawieniu jednego pola

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: R/translations/en.json, `refused_too`
- **Detail**: Przy trzech błędnych polach po poprawieniu pierwszego trzecie nadal nie ma powodu. Oznaczone bywają też pola uszkodzone, więc „drugie oznaczone pole” nie wskazywało jednego miejsca.
- **Fix**: „This value is refused too. Correct the other refused fields and submit to see the reason.”
- **Decision**: FIXED (brzmienie, w zakresie decyzji właściciela do F4)

### F17 — Dwie funkcje formularza domu wymagają zmiany, zanim użyje ich formularz strefy

- **Severity**: 👁️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Origin**: delta
- **Location**: R/config_flow.py (`_damage_marks`, `_error_key`)
- **Detail**: Strefa uszkodzona w całości jest na liście bez nazwy parametru, więc funkcja oznaczeń nie zaznacza dla niej żadnego pola. Zwykłe pomyłki w polu strefy (nie liczba, poza krokiem, odwrócony zakres) dostałyby klucze bez tekstu. Dziś bez skutku, bo formularza strefy nie ma.
- **Fix**: Obsłużyć oba przypadki w fazie 5, bez kopiowania funkcji.
- **Decision**: FOLLOW-UP

Pozostałe drobne: komentarz w `R/const.py:130` mówi, że każdy z wymienionych błędów może znaleźć w strefie zmiana domu, a błędu granicy bezpieczeństwa strefy zmiana domu nie da nigdy. Niepoprawione: kontrola klasy odrzuciła `kod`, bo można poprawić zdanie albo usunąć nieużywany dziś tekst. Trasa: faza 5, wpis w `follow-ups/review-fixes.md`.

## Odstępstwa zgłoszone przez wykonawcę

1. Drugi błąd z inną liczbą dopiero po następnym zatwierdzeniu: odstępstwo od planu, uwaga F4. Pole jest już zaznaczane, a plan opisuje, kiedy widać powód.
2. Błąd przy wszystkich trzech polach uszkodzonego parametru uczonego: zgodne z planem. Odczyt pomija całą pozycję, wartość razem z zakresem (`R/registry.py`, `_read_position`), więc wszystkie trzy pola pokazują wartości zastępcze.
3. Odrzucenie tej samej nastawy przy starej sprzeczności: zgodne z planem (faza 4, punkt 3, i M11). Formularz ma jedno pole, a błąd podaje granicę, więc niczego innego nie blokuje. Granica najniższa możliwa (20,0) zostawia miejsce na nastawę od 18,0.

## Świadome decyzje

- **F7 — Formularz otwarty przed uszkodzeniem pliku zatwierdza uszkodzenie, którego nie pokazał** · ACCEPTED · Why: właściciel wybrał „Może, bez zmian” (2026-12-23): muszą się zbiec trzy zdarzenia, a ślad zostaje w dzienniku i w historii · Evidence: wartość wczytuje na nowo tylko start wpisu (`async_load_registry` wołają `R/__init__.py`, `async_migrate_entry` i `async_setup_entry`; szukanie nazwy w `R/` nie daje innych miejsc), a pominięta pozycja trafia do dziennika i historii (`R/registry.py`, `_read_positions` i `record_skipped`) · Valid while: rejestr jest czytany z pliku tylko przy starcie wpisu, a pominięcie pozycji zapisuje się w historii
- **F8 — Przy zepsutym zapisie ponawianie przeniesienia offsetu mnoży nazwy uszkodzonego pliku** · ACCEPTED · Why: właściciel wybrał „Zostawić bez zmian” (2026-12-23): dane nie giną, a przypadek kończy się razem z przeniesieniem starego wpisu · Evidence: 20 ponowień dało 21 nazw jednego pliku, a wpis już przeniesiony startuje i daje 1 nazwę (próby w kontenerze); przeniesienie działa tylko dla wpisu starszego niż wersja 2 (`R/__init__.py:250`) · Valid while: wpisy sprzed tej wersji są tylko na testowym HA
- **F17 — Dwie funkcje formularza domu wymagają zmiany, zanim użyje ich formularz strefy** · FOLLOW-UP · Why: dziś nie mają wywołującego dla strefy, trasa to faza 5 (`follow-ups/review-fixes.md`) · Evidence: jedyne wywołania z miejscem „dom” (`R/config_flow.py`, `_async_home_group`; szukanie obu nazw w `R/` nie daje innych) · Valid while: formularz strefy nie istnieje

## Zastosowane automatycznie

Klasę potwierdził świeży agent, który sam odtworzył mutanty. Zmieniły się tylko trzy pliki testów, kod produkcyjny nie. Każdy nowy test przechodzi na kodzie fazy i pada na mutancie, którego wcześniejsze 819 testów nie wykrywało. Po poprawkach (drzewo 73b2a4ff123efed02caf7b3989a52c7e56f03501): lint, format i typy zielone, testy obszaru 354 zielone, pełny pytest 856 zielonych, hassfest 0 błędnych integracji. Poprawki nie wprowadzają mechanizmu, więc nie weszły do przeglądu delty.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F1 — inna stara sprzeczność nie blokuje nastawy | kod | `R/registry.py:389` | brak testu → nowy test w `tests/test_parameter_flow.py` | test_broken_pair_from_before_does_not_refuse_the_setpoint: pada po usunięciu warunku | usuń ten test |
| F2 — formularz bez pola jest odrzucany | kod | `R/schema.py:96, 135` | brak testu → nowe testy w `tests/test_parameter_flow.py` i `tests/test_options_flow.py` | test_form_without_one_of_its_fields_is_refused (5 grup), test_form_without_the_setpoint_is_refused: padają na polach opcjonalnych | usuń oba testy |
| F3 — komunikat z liczbą 0 | kod | `R/config_flow.py:202` | brak przypadku → wiersz progu weta | test_refused_field_shows_why_and_nothing_is_saved: pada, gdy 0 znaczy „brak liczby” | usuń ten wiersz |
| F10 — cudza zmiana przetrwa odmowę | kod | `R/config_flow.py:341` | brak testu → nowy test | test_value_changed_while_the_form_was_open_survives_a_refusal: pada, gdy odmowa odświeża samą podstawę porównania | usuń ten test |
| F11 — krok, jednostka i opis pola wobec katalogu | kod | `R/schema.py:113-124`, `R/translations/en.json` | brak testów → nowe testy w `tests/test_parameter_flow.py` i `tests/test_package.py` | test_field_moves_by_the_step_and_names_the_unit_of_its_parameter (5 grup), test_text_below_a_field_names_the_limits_and_the_step_of_the_catalog (21 parametrów): padają na złym kroku, trybie, jednostce i limicie | usuń oba testy i importy `ParameterUnit`, `selector`, `Mapping`, `SchemaMarker` |
| F12 — nazwa strefy bez tytułu | kod | `R/schema.py:315` | brak testu → nowy test | test_zone_without_a_name_is_called_so_in_an_error (pusty tytuł, same spacje): pada bez warunku i bez `strip` | usuń ten test |

## Zastosowane po decyzjach właściciela

| Uwaga | Poprawka | Test |
|---|---|---|
| F4 | R/config_flow.py, `_field_errors`; R/const.py, `ERROR_REFUSED_TOO`; R/translations/en.json, `refused_too`: drugie pole było pomijane → dostaje ogólny błąd. Plan, faza 4, „Menu i formularze domu” | test_second_error_that_names_another_number_is_marked_without_it: czerwony przed, zielony po |
| F5 | R/config_flow.py, `_damage_marks` i `_async_home_group`: oznaczenie tylko przy otwarciu → do udanego zapisu, własny błąd pola ma pierwszeństwo. Plan, faza 4 | test_value_that_leaves_a_broken_pair_broken_is_refused: czerwony przed, zielony po; test_error_of_a_damaged_field_replaces_its_mark: pada, gdy oznaczenie wygrywa z błędem |
| F6 | R/config_flow.py, `_refilled` i `_async_home_group`: po odmowie same wpisy z okna → wpisy tylko w polach zmienionych, w pozostałych bieżące wartości, i to z nimi porównuje się następny zapis. Plan, faza 4 | test_refused_form_shows_what_was_changed_in_the_meantime: czerwony przed, zielony po |
| F4, F5, F6 razem | jak wyżej | test_refused_form_keeps_marks_entries_and_changes_of_others_together: uszkodzone pole, dwa błędy z różnymi liczbami i zmiana z drugiego okna w jednym zatwierdzeniu; czerwony przed, zielony po |
| F9 | R/registry.py, `FieldError.moved`, `_moving_end`, `_errors`; R/config_flow.py, `_error_key` i `_field_errors`; pięć tekstów `moved_…` w R/translations/en.json: błąd przy wartości → przy zmienionej granicy, z wartością po przesunięciu. Obejmuje też sprzeczne pary. Plan, faza 4 | test_range_that_moves_a_learned_value_out_of_a_zone_names_where_it_goes (przykład z uwagi) i pięć testów w `tests/test_parameters.py`: czerwone przed, zielone po |
| F13 | tylko test | test_broken_file_that_cannot_be_replaced_keeps_the_options (trzy treści): każda pada po usunięciu swojego wyjątku |
| F14 | tylko test | test_refused_move_by_a_new_range_is_shown_at_the_end_the_value_stops_at: pada na stałym kierunku w górę i w dół |

Przegląd delty (baza: drzewo 73b2a4ff123efed02caf7b3989a52c7e56f03501) zrobił świeży agent, który nie pisał poprawek. Porównał stare i nowe reguły na 1,25 mln losowych zapisów: przyjęcia, odmowy i stany wynikowe są identyczne, różni się tylko pole i treść błędu, więc decyzje P5 i P7 zostają bez zmian. 500 losowych przebiegów formularza (11 806 odmów, 3794 zapisy) nie zgubiło żadnej cudzej zmiany ani wpisu administratora. Zgłosił F14–F17. Po poprawkach potwierdził zamknięcie F14–F16 i nie miał nowych uwag, a F17 idzie do fazy 5. Końcowy stan: lint, format i typy zielone, testy obszaru 368 zielonych, pełny pytest 875 zielonych, hassfest 0 błędnych integracji, drzewo 602d45df756f01b2ecb3b8a0a82cfb968468527e.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N7 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: niezacommitowane zmiany (w drzewie: `custom_components/predictive_regulator/__init__.py:241`, `custom_components/predictive_regulator/config_flow.py:104`, `custom_components/predictive_regulator/installation.py:145`; test_offset_moves_to_the_parameters_of_the_home, test_failed_write_keeps_the_options_and_the_retry_moves_them, test_form_shows_the_setpoint_only, test_offset_left_in_the_options_does_not_refuse_the_call, test_offset_of_the_options_does_not_reach_the_model) |
| N8 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: uwaga F1 |
| N9 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: niezacommitowane zmiany (w drzewie: `custom_components/predictive_regulator/config_flow.py`, `_damage_marks` i `_async_home_group`, `custom_components/predictive_regulator/parameter_store.py:149`; test_damaged_value_is_marked_until_its_group_is_submitted, test_damaged_value_stays_on_the_list_without_its_approval, test_damaged_value_of_a_zone_is_not_marked_in_the_home, test_submitting_a_group_of_the_home_ends_the_report_of_a_replaced_file, test_refused_form_keeps_marks_entries_and_changes_of_others_together) |
| N2 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: uwaga F2, F3 |
| N1 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: nie sprawdzono: limit (tylko skrótowo, bez uwag) |
| N10 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: nie sprawdzono: limit (tylko skrótowo, bez uwag) |
| N11 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: nie sprawdzono: limit (tylko skrótowo, bez uwag) |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| E1 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: niezacommitowane zmiany (w drzewie `tests/test_parameter_flow.py`: test_each_group_saves_its_parameters_without_reloading_the_entry, test_saved_parameter_is_read_from_the_registry_at_once); pozycja ręczna 4.6 nieodhaczona | klasy danych N1 |
| E3 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: uwaga F2, F3 | klasy danych N2 |
| E4 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: uwaga F1; pozycja ręczna 4.7 nieodhaczona; formularz strefy: faza 5 | klasy danych N8 |
| E5 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: niezacommitowane zmiany (w drzewie `tests/test_migration.py`: test_offset_moves_to_the_parameters_of_the_home, test_stored_offset_is_the_one_in_force_afterwards, test_failed_write_keeps_the_options_and_the_retry_moves_them); pozycja ręczna 4.5 nieodhaczona; offset strefy: faza 5 | klasy danych N7 |
| E10 | faza 4 | 7de321ace5e1a2ae5ff4cc41f01f34ad3820bb6c | brak dowodu: test istniejący poza zakresem (`tests/test_init.py`, test_new_interval_replaces_the_timer_at_once); pozycja ręczna 4.8 nieodhaczona | brak dowodu: test istniejący poza zakresem (najmniejszy i największy odstęp, zmiana dwa razy z rzędu, zmiana innego parametru, wyładowanie po zmianie: `tests/test_init.py`) |
