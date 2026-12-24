# Pytania: parameter-registry

### P1 — Co przepada, gdy w pliku rejestru uszkodzone są dane jednej strefy

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), uwaga z przeglądu kodu. Regulator trzyma ustawienia domu i stref w jednym pliku. Sprawdzone uruchomieniem w kontenerze: administrator obniżył granicę bezpieczeństwa domu do 24,0 °C, a zapis jednej strefy w pliku jest uszkodzony w całości. Dziś kasuje to cały rejestr i granica wraca do domyślnych 26,5 °C (`registry.py:1041-1043`). Drugi przypadek: w pliku brakuje całej części domu. Granica też wraca do 26,5 °C, ale regulator uznaje plik za dobry i nikomu tego nie zgłasza (`registry.py:1028-1029`). Oba stany powstają tylko po ręcznej edycji pliku albo po błędzie zapisu. Decyzja jest potrzebna teraz, bo zapis pliku powstaje w następnej fazie. Co ma przepaść, gdy uszkodzone są dane jednej strefy?
- **Opcje**:
  - A: Przepada tylko uszkodzona strefa, a ustawienia domu i pozostałych stref zostają. Strefa trafia na listę uszkodzonych, którą administrator zobaczy w Naprawach, i schodzi z niej po zatwierdzeniu dowolnej grupy jej parametrów. Brak całej części domu albo stref liczy się jako uszkodzony plik i jest zgłaszany. Zmienia `registry.py`, `tests/test_parameters.py` oraz opis zapisu i zgłoszeń w `plan.md`.
  - B: Przepada cały rejestr, tak jak dziś: dom i wszystkie strefy wracają do wartości domyślnych, a stary plik jest odkładany i zgłaszany. Dochodzi tylko zgłaszanie braku całej części domu albo stref. Zmienia dwie linie w `registry.py` i testy.
  - Rekomendacja: opcja A, bo błąd w jednej strefie nie osłabia wtedy granicy bezpieczeństwa całego domu. Lista uszkodzonych dostaje drugi rodzaj wpisu, więc następna faza i zgłoszenia w Naprawach będą trochę większe. Przegrywa, gdy prostota kodu jest ważniejsza niż przypadek, który powstaje tylko po ręcznej edycji albo błędzie zapisu.
- **Odpowiedź**: „Tylko ta strefa” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: reguły mapy i fazy 2, 3, 6; docs/adr/0003 punkt 14

### P2 — Czy numer wersji ustawień ma zawsze oznaczać jeden zestaw wartości

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), uwaga z przeglądu kodu. Zbierane dane do uczenia mają zapisywać numer wersji ustawień, przy których powstały (`context/foundation/prd.md:183`), a przyjęte założenie planu mówi, że z numeru da się odtworzyć wartości. Dziś wartość może się zmienić bez zmiany numeru w dwóch przypadkach. Pierwszy: regulator pomija przy starcie uszkodzoną wartość i wraca do domyślnej (`registry.py:1049`). Drugi: aktualizacja integracji przynosi inną wartość domyślną. Przykład: horyzont przewidywania ustawiony na 85 minut wraca po uszkodzeniu do 75, a numer wersji nadal wynosi 12. Dane sprzed i po wyglądają wtedy na zebrane przy tych samych ustawieniach. Decyzja jest potrzebna przed zapisem pliku, który powstaje w następnej fazie. Czy numer wersji ma zawsze oznaczać jeden zestaw wartości?
- **Opcje**:
  - A: Tak. Pominięcie uszkodzonej wartości przy starcie tworzy jedną nową wersję z wpisem w historii, a zbieranie danych zapisze obok numeru ustawień także wersję integracji, bo ona wyznacza wartości domyślne. Zmienia `registry.py`, `tests/test_parameters.py`, opis następnej fazy w `plan.md` oraz wpis o zbieraniu danych w `roadmap.md`.
  - B: Nie. Kod zostaje bez zmian, a decyzja architektoniczna o rejestrze (`docs/adr/0003-rejestr-parametrow-pracy.md`) dostaje opis ograniczenia. Dane z okresu po uszkodzeniu albo po zmianie wartości domyślnej będą miały błędny opis ustawień.
  - Rekomendacja: opcja A, bo błędnie opisanych danych nie da się później poprawić, a dziś koszt jest mały: nowe pochodzenie wpisu w historii i jeden dodatkowy zapis przy starcie. Uszkodzona wartość trafia na osobną listę, więc numer rośnie raz, a nie przy każdym starcie. Przegrywa, gdy dokładne powiązanie danych z ustawieniami nie będzie potrzebne do uczenia.
- **Odpowiedź**: „Zawsze jeden zestaw” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: fazy 2 i 3; docs/adr/0003 punkty 10 i 11; roadmap.md: S-11

### P3 — Co robi uczenie, gdy wartość już leży poza swoim zakresem

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), uwaga z przeglądu kodu. Wartość uczona ma dwa ograniczenia: zostaje w zakresie i zmienia się najwyżej o jeden krok. Przyjęty plan mówi, że zmiana poza tymi granicami jest przycinana. Nie mówi, co zrobić, gdy wartość już leży poza zakresem. Przykład: czas nagrzewania ma 20 minut, zakres po aktualizacji to 40–60 minut, a krok 5 minut. Jednym ruchem nie da się wrócić do zakresu bez złamania kroku. Zapis przez regulator takiego stanu nie tworzy, powstaje on po uszkodzeniu danych albo gdy aktualizacja zmieni wartość lub zakres domyślny. Dziś kod odmawia uczenia tej wartości (`registry.py:759`), a zgłoszenie w Naprawach jest w planie ostatniej fazy. Co ma robić uczenie w takim stanie?
- **Opcje**:
  - A: Czeka. Uczenie tej jednej wartości stoi, dopóki administrator jej nie poprawi, a reszta działa normalnie. Kod zostaje bez zmian, a `plan.md` i `docs/adr/0003-rejestr-parametrow-pracy.md` dostają zdanie o tym wyjątku.
  - B: Wraca samo. Wartość idzie w stronę zakresu najwyżej o jeden krok na zapis, więc przez kilka zapisów leży jeszcze poza nim. Zmienia `registry.py`, `tests/test_parameters.py` i opis reguły w `plan.md`.
  - Rekomendacja: opcja A, bo taki stan oznacza uszkodzenie albo zmianę po aktualizacji i lepiej, żeby człowiek go zobaczył, a żaden kod produkcyjny jeszcze niczego nie uczy. Przegrywa, gdy aktualizacje będą często zmieniać zakresy, a nikt nie będzie zaglądał do Napraw: wtedy uczenie stoi niezauważone.
- **Odpowiedź**: „Czeka na administratora” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: założenia i faza 2; docs/adr/0003 punkt 12

### P4 — Czy uczenie wartości domu może oddalić strefę od jej własnego zakresu

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), uwaga z przeglądu kodu. Strefa może mieć własny zakres, a samą wartość brać z domu. Przykład odtworzony przez recenzenta: horyzont przewidywania w domu to 75 minut, a strefa ma własny zakres 85–90 minut, więc już jest poza nim (po uszkodzeniu danych albo aktualizacji). Uczenie przesuwa wartość domu na 70 minut i strefa oddala się od swojego zakresu jeszcze bardziej. Ten sam zapis wpisany przez administratora regulator odrzuca, podając nazwę strefy. Plan mówi, że uczona wartość domu jest przycinana do zakresów stref, i nie podaje wyjątku, a kod taką strefę pomija (`registry.py:771`). Czy uczenie domu może oddalić strefę od jej zakresu?
- **Opcje**:
  - A: Nie może. Uczenie domu przesuwa wartość tylko w stronę zakresu takiej strefy, a ruch w przeciwną stronę zatrzymuje się na bieżącej wartości. Zmienia `registry.py` i jeden test w `tests/test_parameters.py`.
  - B: Może. Strefa poza własnym zakresem nie ogranicza uczenia domu. Kod zostaje bez zmian, a `plan.md` i `docs/adr/0003-rejestr-parametrow-pracy.md` dostają opis tego wyjątku.
  - Rekomendacja: opcja A, bo uczenie nie powiększa wtedy błędu, którego nie wolno powiększyć także administratorowi, a przyjęta decyzja o rejestrze mówi już, że jedna strefa może zatrzymać uczenie domu. Przegrywa, gdy zapomniana strefa wstrzyma uczenie całego domu w jedną stronę, a dwie strefy z zakresami po przeciwnych stronach zatrzymają je całkiem.
- **Odpowiedź**: „Nie może oddalać” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: faza 2; docs/adr/0003 punkt 12

### P5 — Czy stara sprzeczność wartości ma blokować zmianę samego zakresu

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), uwaga z przeglądu kodu. Regulator odrzuca zapis, który tworzy sprzeczne wartości, na przykład ochronę masy krótszą niż minimalny puls. Sprzeczność może jednak już istnieć po uszkodzeniu danych: minimalny puls 40 minut, ochrona masy 20 minut. Administrator zmienia wtedy tylko zakres uczenia ochrony masy, bez ruszania jej wartości. Dziś zapis jest odrzucany, a błąd stoi przy polu wartości, którego nikt nie zmienił (`registry.py:424` i `455`). Taka sprzeczność w jednej strefie blokuje też zmianę zakresu dla domu. Plan mówi, że stara sprzeczność blokuje tylko pole, które się zmienia, i nie precyzuje, czy zakres jest takim polem. Czy stara sprzeczność wartości ma blokować zmianę samego zakresu?
- **Opcje**:
  - A: Nie blokuje. Zmiana samego zakresu przechodzi, a sprzeczność wartości zostaje i jest zgłoszona w Naprawach, dopóki ktoś jej nie poprawi. Zmienia `registry.py` i `tests/test_parameters.py`.
  - B: Blokuje, tak jak dziś. Administrator musi najpierw usunąć sprzeczność, żeby zmienić zakres. Zmienia zdanie w `plan.md`, a formularz z fazy 4 musi pokazać błąd we właściwym miejscu.
  - Rekomendacja: opcja A, bo sprzeczność dotyczy wartości, a nie zakresu, i błąd nie wskazuje wtedy pola, którego nikt nie ruszał. Przegrywa, gdy każda zmiana takiego parametru ma zmuszać administratora do usunięcia sprzeczności: przy tej opcji przypominają o niej tylko Naprawy.
- **Odpowiedź**: „Nie blokuje zakresu” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: faza 2; docs/adr/0003 punkt 13

### P6 — Czy zapisywać wartość uczoną, gdy jest równa domyślnej

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru), ostatnia uwaga z przeglądu kodu. Decyzja architektoniczna o rejestrze mówi, że plik trzyma tylko wartości inne niż domyślne (`docs/adr/0003-rejestr-parametrow-pracy.md`, punkt 7). Kod robi jeden wyjątek: gdy uczenie sprowadzi wartość domu do domyślnej, zapisuje ją jako uczoną (`registry.py:783`). Od tego zależy zgłoszenie, że uczenie doszło do granicy zakresu. Długość ochrony masy ma domyślnie 20 minut przy zakresie 20–30, a próg weta 0 przy zakresie 0–0,5 °C, więc ich wartość domyślna leży dokładnie na granicy. Czy zapisywać wartość uczoną, gdy jest równa domyślnej?
- **Opcje**:
  - A: Zapisywać, tak jak dziś. Zgłoszenie o dojściu do granicy działa dla wszystkich parametrów, ale nowa wartość domyślna z aktualizacji nie zastąpi tej uczonej. Kod zostaje bez zmian, a wyjątek trafia do ADR 0003, `plan.md` i nagłówka `registry.py`.
  - B: Nie zapisywać. Plik trzyma wyłącznie wartości inne niż domyślne i nowa wartość domyślna z aktualizacji dociera do domu, ale dla ochrony masy i progu weta ginie zgłoszenie o dolnej granicy. Zmienia `registry.py` i `tests/test_parameters.py`.
  - Rekomendacja: opcja A, bo zgłaszanie granicy jest wymaganiem produktu, a wartość, do której regulator doszedł sam, nie powinna znikać po aktualizacji. Przegrywa, gdy ważniejsze jest, żeby poprawiona wartość domyślna z aktualizacji zawsze docierała do domu.
- **Odpowiedź**: „Zapisywać” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: reguły mapy; docs/adr/0003 punkt 7

### P7 — Co zrobić, gdy nowy zakres przesuwa wartość uczoną, a sprzeczność zostaje

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru). Właściciel ustalił, że stara sprzeczność wartości nie blokuje zmiany samego zakresu. Przegląd poprawek znalazł przypadek, którego to nie rozstrzyga, i odtworzyłem go w kontenerze. Minimalny puls to 40 minut, a uczona ochrona masy 25 minut, więc już się wykluczają. Administrator zmienia tylko zakres ochrony masy na 30–50 minut. Regulator musi wtedy przesunąć wartość uczoną do nowego zakresu, czyli na 30 minut. Wartość się zmieniła, a sprzeczność została, więc cały zapis jest odrzucany z błędem przy polu wartości, którego nikt nie ruszał (`registry.py`, funkcja `_rejected`). Zakres 20–50 przechodzi, bo niczego nie przesuwa. Co zrobić z zakresem, który przesuwa wartość uczoną, gdy sprzeczność istniała już wcześniej?
- **Opcje**:
  - A: Przepuścić. Zakres się zapisuje, wartość uczona przechodzi na jego granicę, a stara sprzeczność zostaje i jest zgłoszona w Naprawach. Zapis, który tworzy nową sprzeczność, nadal jest odrzucany. Zmienia `registry.py`, `tests/test_parameters.py` i opis reguły w `plan.md`.
  - B: Odrzucić, tak jak dziś. Administrator musi najpierw poprawić wartości albo podać zakres, który kończy sprzeczność, na przykład 40–50. Kod zostaje bez zmian, a wyjątek trafia do `plan.md` i `docs/adr/0003-rejestr-parametrow-pracy.md`.
  - Rekomendacja: opcja A, bo daje jedną prostą zasadę zgodną z wcześniejszą decyzją: zmiana samego zakresu przechodzi zawsze, gdy sprzeczność była już wcześniej. Przegrywa, gdy nowy zakres pogłębia sprzeczność, na przykład zakres 20–22 przesunie wartość z 25 na 22 minuty, a przypomną o tym tylko Naprawy.
- **Odpowiedź**: „Przepuścić zapis” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: reguły mapy i faza 2

### P8 — Commit katalogu parametrów i reguł rejestru

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 2 z 6 (katalog parametrów i reguły rejestru) jest gotowa i przejrzana. Lint, format, typy i pełny zestaw 638 testów są zielone, sprawdzone w tej sesji. Czy zacommitować ją na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `feat(parameter-registry): Add parameter catalog and registry rules (p2)`
  (pusta linia)
  `- Add the catalog of 21 working parameters with roles, defaults, limits and steps`
  `- Add registry rules for zone, home and default values, ranges and contradicting pairs`
  `- Add learned writes held by the largest step, the range and the ranges of inheriting zones`
  `- Let a changed range pass when the pair contradicted itself before the write`
  `- Record every change as one version with history, including data skipped as damaged`
  `- Read stored data without raising and lose only the damaged position or zone`
  `- Share the number check between the main setpoint and the parameters`
  `- Record the phase 2 review decisions in the plan, ADR 0003 and the roadmap`
  Pliki: `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/parameters.py`, `custom_components/predictive_regulator/registry.py`, `tests/test_installation_model.py`, `tests/test_package.py`, `tests/test_parameters.py`, `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/roadmap.md`, a w `context/changes/parameter-registry/`: `change.md`, `plan.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-2.md`, `evidence/wyniki-weryfikacji.jsonl` i 15 logów `evidence/wynik-*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do zapisu rejestru na dysku.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo wszystkie uwagi z przeglądu są zamknięte, a następna faza zmienia te same pliki i osobny commit ułatwia cofnięcie. Przegrywa, gdy właściciel chce najpierw sam przeczytać kod albo zmianę w ADR 0003.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —

### P9 — Co zrobić, gdy integracja przeładuje się w trakcie zapisu ustawień

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 3 z 6 (trwały zapis ustawień i odstęp cyklu), pierwsza z czterech uwag z przeglądu kodu. Zmiana nastawy albo strefy przeładowuje integrację, a przeładowanie nie czeka na zapis pliku, który jeszcze trwa (`custom_components/predictive_regulator/__init__.py:389`). Przykład: administrator obniża granicę bezpieczeństwa do 24,0 °C i w tej samej chwili integracja się przeładowuje. Wczytuje jeszcze stary plik z 26,5 °C, a następna zmiana ustawień kasuje 24,0 bez żadnego błędu. Recenzent odtworzył to w próbie, w której zapis i przeładowanie ruszały razem: zginęło 29 zmian na 30. Dziś nikt tego nie zobaczy, bo formularz zmiany parametrów powstaje dopiero w następnej fazie. Co ma się dziać, gdy integracja przeładuje się w trakcie zapisu?
- **Opcje**:
  - A: Przeładowanie czeka na koniec zapisu, a zerwane połączenie z przeglądarką zapisu nie przerywa. Nie dochodzą żadne dodatkowe zapisy na dysk. Zapis, który się nie udał, nie jest ponawiany. Zmienia `parameter_store.py`, `__init__.py` i testy.
  - B: Przed każdym przeładowaniem plik zapisuje się jeszcze raz. To jedna linia kodu, która ponawia też zapis nieudany wcześniej, ale każde przeładowanie pisze na dysk, a po zerwanym połączeniu dwa zapisy mogą iść równolegle i starszy może wygrać. Zmienia `__init__.py` i testy.
  - Rekomendacja: opcja A, bo usuwa przyczynę zamiast ją przykrywać, a według raportu przeglądu przeszła na kopii wszystkie próby: przeładowanie, usunięcie integracji i zerwane połączenie. Przeładowanie trwa wtedy dłużej o czas trwającego zapisu. Przegrywa, gdy ważniejsze jest ponowienie zapisu, który wcześniej się nie udał.
- **Odpowiedź**: „Czeka na koniec zapisu” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: parameter_store.py i __init__.py (kod fazy 3); reviews/impl-review-phase-3.md

### P10 — Czy ostrzegać o powrocie do wartości domyślnych także przy pełnym dysku

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: (Wersja druga, pierwsza była niejasna.) Zmiana `parameter-registry`, faza 3 z 6: zapis ustawień regulatora na dysku. Gdy plik z ustawieniami się uszkodzi, regulator wraca do wartości domyślnych i ma o tym ostrzec w panelu. Jest jeden rzadki wyjątek: plik jest uszkodzony, a dysk jednocześnie pełny. Po ponownym uruchomieniu HA regulator nadal używa wartości domyślnych, ale ostrzeżenia w panelu już nie będzie (`custom_components/predictive_regulator/parameter_store.py:281-283`). Przykład: ustawiona granica bezpieczeństwa 24,0 °C zmienia się w 26,5 °C i nikt o tym nie wie. Czy dopilnować ostrzeżenia także w tym przypadku?
- **Opcje**:
  - A: Tak, dopilnować. Ostrzeżenie wraca po każdym uruchomieniu HA, dopóki nowy plik się nie zapisze. Uszkodzony plik zostaje do tego czasu na swoim miejscu. Zmienia `parameter_store.py`, testy i jedno zdanie w `plan.md`.
  - B: Nie, zostawić jak jest. W tym jednym przypadku ślad zostaje tylko w dzienniku HA, a ograniczenie trafia do `docs/adr/0003-rejestr-parametrow-pracy.md`. Kod się nie zmienia.
  - Rekomendacja: opcja A, bo poprawka jest mała, a bez niej ochrona domu słabnie po cichu. Przegrywa, gdy nie warto dokładać kodu dla dwóch awarii naraz; przy dysku pełnym na stałe każdy start dokłada też kolejną nazwę uszkodzonego pliku.
- **Odpowiedź**: „Tak, ostrzegać” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 doprecyzowano (właściciel: pytanie i odpowiedzi niejasne), 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: faza 3, magazyn rejestru; reviews/impl-review-phase-3.md

### P11 — Co pokazać po zapisie ustawienia, gdy zawiedzie coś obok

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 3 z 6: zapis ustawień regulatora na dysku. Po każdej zmianie ustawienia regulator powiadamia swoje inne części, na przykład zegar cyklu, a w przyszłości zgłoszenia w Naprawach. Dziś błąd programu w takiej części przerywa zapis: nowe ustawienie działa do restartu HA, a potem znika (`custom_components/predictive_regulator/parameter_store.py:203-205`). To poprawiamy w obu opcjach, ustawienie zapisze się zawsze. Do ustalenia zostaje, co zobaczy administrator w formularzu, gdy ustawienie się zapisało, a zawiodła inna część. Realnego błędu tego rodzaju dziś nie ma, recenzent wywołał go sztucznie. Co pokazać?
- **Opcje**:
  - A: Pokazać, że zapis się udał. Błąd trafia do dziennika HA, a pozostałe części dostają nową wartość. Zmienia `parameter_store.py` i testy.
  - B: Pokazać błąd. Administrator od razu widzi, że coś zawiodło, ale formularz wygląda na nieudany, choć ustawienie jest zapisane, a części powiadamiane później nie dostają nowej wartości. Zmienia `parameter_store.py` i testy.
  - Rekomendacja: opcja A, bo formularz mówi wtedy prawdę o zapisie, a awaria jednej części nie psuje pozostałych; HA robi tak samo we własnym kodzie. Przegrywa, gdy administrator ma od razu wiedzieć o każdym błędzie, bez zaglądania do dziennika.
- **Odpowiedź**: „Zapis udany” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: parameter_store.py (kod fazy 3); reviews/impl-review-phase-3.md

### P12 — Czy obsługiwać plik ustawień wgrany przy działającym HA

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 3 z 6: zapis ustawień regulatora na dysku, ostatnia uwaga z przeglądu kodu. Ktoś przywraca plik ustawień regulatora z kopii: wgrywa go ręcznie do katalogu HA, gdy HA działa, i dopiero potem dodaje integrację. HA sprawdza, jakie pliki istnieją, tylko przy swoim starcie, więc nie widzi wgranego pliku. Integracja uznaje wtedy dobry plik za uszkodzony, odkłada go pod inną nazwą i startuje z wartościami domyślnymi (`custom_components/predictive_regulator/parameter_store.py:273-281`). Plik nie ginie, a ostrzeżenie w panelu powstanie w ostatniej fazie. Przy zatrzymanym HA wgranie działa poprawnie. Czy obsługiwać też wgranie przy działającym HA?
- **Opcje**:
  - A: Nie obsługiwać. Plik wgrywa się przy zatrzymanym HA, a kod zostaje bez zmian. Decyzja trafia do raportu przeglądu jako świadoma.
  - B: Obsłużyć. Integracja przed odłożeniem pliku sama czyta go z dysku, więc wgrany plik zadziała od razu. Zmienia `parameter_store.py` i testy, powtarza część odczytu, który robi HA, i nikt tej poprawki jeszcze nie próbował.
  - Rekomendacja: opcja A, bo przypadek wymaga ręcznego wgrania pliku w złej chwili, a dane da się odzyskać z odłożonego pliku. Przegrywa, gdy ręczne przenoszenie ustawień między instalacjami ma być zwykłą czynnością.
- **Odpowiedź**: „Nie obsługiwać” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-3.md: Świadome decyzje

### P13 — Commit trwałego zapisu ustawień i odstępu cyklu

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 3 z 6 (trwały zapis ustawień regulatora na dysku i odstęp cyklu brany z ustawień) jest gotowa i przejrzana. Lint, format, typy, 717 testów i kontrola integracji narzędziem HA są zielone dla tego samego kodu. Test ręczny w testowym HA potwierdził, że integracja startuje bez pliku ustawień i z uszkodzonym plikiem, a plik z nowszej wersji integracji zatrzymuje start z czytelnym komunikatem i zostaje nietknięty. Trzy rzeczy do wiadomości. Wykonawca dodał jedną zmianę spoza opisu poprawek: przerwany start integracji też czeka na koniec zapisu. Na dysku, który nie obsługuje twardych dowiązań, ostrzeżenie o uszkodzonym pliku nadal ginie, gdy nie uda się zapisać nowego pliku, a na Raspberry Pi nikt tego nie sprawdził. Ostrzeżenie w dzienniku o uszkodzonym ustawieniu domu ma mylący dopisek „of zone None” (`custom_components/predictive_regulator/registry.py:983`), do poprawy w następnej fazie. Czy zacommitować tę pracę na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `feat(parameter-registry): Persist the parameter registry and run the cycle from it (p3)`
  (pusta linia)
  `- Keep the registry in its own storage file and save it after every change`
  `- Start with defaults when the file is missing or damaged and keep the damaged file`
  `- Report a damaged file again at every start until a new one is written`
  `- List damaged positions until the administrator approves them`
  `- Stop the setup on a file of a newer version and retry it on a disk error`
  `- Finish a write when the request is dropped and wait for writes before unload and removal`
  `- Log a failing listener without losing the change or skipping the others`
  `- Drop the values of removed zones at setup and the file with the entry`
  `- Take the cycle interval from the registry and replace the timer when it changes`
  `- Record the phase 3 review, its decisions and the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `const.py`, `parameter_store.py`, `parameters.py`, `schema.py`, `translations/en.json`; w `tests/`: `test_init.py`, `test_package.py`, `test_parameter_store.py`, `test_repairs.py`, `test_subentry_flows.py`; w `context/changes/parameter-registry/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-3.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase3-2026-12-23.md` i 19 logów `evidence/wynik-*-p3-*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do formularza, w którym administrator zmienia ustawienia domu.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo uwagi z przeglądu są zamknięte, a następna faza zmienia te same pliki i osobny commit ułatwia cofnięcie. Przegrywa, gdy właściciel chce najpierw sam przeczytać kod albo sprawdzić dowiązania na Raspberry Pi.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —

### P14 — Czy ostrzeżenie o uszkodzonym ustawieniu ma zostać po odmowie zapisu

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu), pierwsza z siedmiu drobnych uwag z przeglądu kodu. Gdy zapisane ustawienie się uszkodzi, formularz pokazuje wartość domyślną z ostrzeżeniem przy polu. Ostrzeżenie widać jednak tylko przy otwarciu formularza (`custom_components/predictive_regulator/config_flow.py:343-347`). Przykład: czas nagrzewania był ustawiony na 28 minut i się uszkodził, więc formularz pokazuje domyślne 20 minut z ostrzeżeniem. Administrator myli się w innym polu i dostaje odmowę, a ostrzeżenia już nie ma. Poprawia tamto pole, zapisuje i razem z nim zatwierdza 20 minut, bez przypomnienia, że to nie jego wartość. Czy ostrzeżenie ma zostać po odmowie?
- **Opcje**:
  - A: Zostaje przy polu aż do udanego zapisu. Zmienia `config_flow.py` i testy.
  - B: Znika po pierwszym zatwierdzeniu, tak jak dziś. Kod się nie zmienia, a wyjątek trafia do raportu przeglądu jako świadoma decyzja. Uszkodzenie pokażą też Naprawy, które powstaną w ostatniej fazie, ale tylko do zapisu formularza.
  - Rekomendacja: opcja A, bo reguła przyjętego planu mówi, że administrator widzi uszkodzoną wartość przy polu, dopóki sam jej nie zatwierdzi (`plan.md:73`; opis samego formularza w `plan.md:398` mówi tylko o otwarciu), a poprawka na kopii działa. Przegrywa, gdy ma przeszkadzać, że po odmowie ostrzeżenie stoi także przy polu, które administrator już poprawił.
- **Odpowiedź**: „Zostaje do zapisu” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Zastosowane po decyzjach właściciela; plan.md: faza 4, menu i formularze domu

### P15 — Czy zaznaczać drugie błędne pole, gdy formularz nie umie podać jego powodu

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu), druga z siedmiu drobnych uwag z przeglądu kodu. Gdy dwa pola mają ten sam rodzaj błędu z różnymi liczbami, formularz zaznacza tylko pierwsze (`custom_components/predictive_regulator/config_flow.py:206-209`). Przykład: administrator wpisuje czas nagrzewania 31 minut, a dozwolone jest do 30, i czas stygnięcia 91 minut, a dozwolone jest do 90. Zaznaczone jest tylko nagrzewanie, a stygnięcie wygląda na przyjęte. Zła wartość się nie zapisuje, ale administrator dowie się o niej dopiero po następnym zatwierdzeniu. Powód techniczny: teksty błędów w formularzu HA dzielą jeden zestaw liczb. Czy zaznaczać też drugie pole?
- **Opcje**:
  - A: Zaznaczać. Drugie pole dostaje ogólny tekst, że ta wartość też jest odrzucona, a powód będzie widać po poprawieniu poprzedniej. Zmienia `config_flow.py`, `const.py`, `translations/en.json` i testy.
  - B: Nie zaznaczać, tak jak dziś. Kod się nie zmienia, a wyjątek trafia do `plan.md`.
  - Rekomendacja: opcja A, bo żadne odrzucone pole nie wygląda wtedy na przyjęte, a formularz strefy z następnej fazy skorzysta z tego samego kodu. Według raportu przeglądu poprawka działa na kopii. Przegrywa, gdy nie warto dokładać tekstu dla dwóch pomyłek naraz.
- **Odpowiedź**: „Zaznaczać oba pola” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Zastosowane po decyzjach właściciela; plan.md: faza 4, menu i formularze domu

### P16 — Co pokazać po odmowie, gdy ktoś zmienił ustawienie w drugim oknie

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu), trzecia z siedmiu drobnych uwag z przeglądu kodu. Dotyczy dwóch okien otwartych naraz. Przykład: formularz pokazuje dozwolony zakres czasu nagrzewania od 15 do 30 minut, a w drugim oknie ktoś zapisał zakres od 10 do 18. Administrator zmienia w swoim oknie dolną granicę na 19 i dostaje błąd, że górna granica nie może być niższa niż 19, przy polu, które nadal pokazuje 30. Ponowne wpisanie 30 nic nie daje, bo formularz nie widzi w tym zmiany (`custom_components/predictive_regulator/config_flow.py:363`). Pomaga dopiero inna liczba albo ponowne otwarcie formularza. Zapisane dane są cały czas poprawne. Co formularz ma pokazać po takiej odmowie?
- **Opcje**:
  - A: Bieżące wartości w polach, których administrator nie ruszył. W przykładzie górna granica zmieni się na 18 i błąd będzie zrozumiały. Zmienia `config_flow.py` i testy.
  - B: Stare wartości, tak jak dziś. Kod się nie zmienia, a administrator musi otworzyć formularz ponownie.
  - Rekomendacja: opcja A, bo błąd zgadza się wtedy z tym, co widać, i da się go poprawić w tym samym oknie. Według raportu przeglądu poprawka działa na kopii, ale nikt nie klikał jej w panelu. Przegrywa, gdy ustawienia zmienia jedna osoba w jednym oknie albo gdy liczby zmieniające się po odmowie bez wyjaśnienia mają mylić bardziej niż sam błąd.
- **Odpowiedź**: „Bieżące wartości” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Zastosowane po decyzjach właściciela; plan.md: faza 4, menu i formularze domu

### P17 — Czy zapis formularza może zatwierdzić uszkodzenie, którego formularz nie pokazał

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu), czwarta z siedmiu drobnych uwag z przeglądu kodu. Zapis formularza zatwierdza wszystkie jego ustawienia, więc zdejmuje też ostrzeżenia o uszkodzonych (`custom_components/predictive_regulator/config_flow.py:357`). Przykład: administrator ma otwarty formularz z czasem nagrzewania 25 minut. W tym czasie plik ustawień się uszkadza, a integracja się przeładowuje i używa domyślnych 20 minut. Administrator zapisuje formularz bez zmian. Obowiązuje 20 minut, a uszkodzenie znika z listy, choć nikt go nie widział. Ślad zostaje w dzienniku HA i w historii zmian w pliku ustawień. Muszą się zbiec trzy zdarzenia: otwarty formularz, uszkodzenie pliku przy działającym HA i przeładowanie integracji. Czy zapis może zatwierdzić uszkodzenie, którego formularz nie pokazał?
- **Opcje**:
  - A: Nie może. Formularz pamięta, które uszkodzenia pokazał, i zatwierdza tylko te. Zmienia `config_flow.py` i testy, a formularz strefy z następnej fazy musi robić to samo. Poprawki nikt jeszcze nie próbował.
  - B: Może, tak jak dziś. Kod się nie zmienia, a decyzja trafia do raportu przeglądu jako świadoma.
  - Rekomendacja: opcja B, bo przypadek wymaga trzech zdarzeń naraz, a dodatkowa pamięć formularza doszłaby w dwóch miejscach. Przegrywa, gdy żadne uszkodzenie nie może zniknąć bez wiedzy administratora, także w tak rzadkim przypadku.
- **Odpowiedź**: „Może, bez zmian” (opcja B)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Świadome decyzje

### P18 — Czy ograniczyć liczbę nazw uszkodzonego pliku, gdy dysk nie przyjmuje zapisu

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz ustawień domu i przeniesienie granic korekty komfortu do pliku ustawień), piąta z siedmiu drobnych uwag z przeglądu kodu. Dotyczy aktualizacji ze starszej wersji, gdy naraz plik ustawień jest uszkodzony, a dysk nie przyjmuje nowego, na przykład jest pełny. Przeniesienie granic korekty się wtedy nie udaje i HA ponawia je samo, najrzadziej co 10 minut. Każda próba nadaje temu samemu uszkodzonemu plikowi kolejną nazwę zapasową i pisze błąd w dzienniku (`custom_components/predictive_regulator/parameter_store.py:371`). To około 144 nazwy na dobę, dopóki ktoś nie naprawi dysku. Dane nie giną, a nazwy nie zajmują dodatkowego miejsca na dane, bo wskazują jeden plik. Właściciel zgodził się wcześniej na kolejną nazwę przy każdym starcie HA. Nowe jest to, że nazwy przybywają także bez restartu. Czy to ograniczyć?
- **Opcje**:
  - A: Ograniczyć. Integracja sprawdza, czy uszkodzony plik ma już nazwę zapasową, i jej używa. Zmienia `parameter_store.py` i testy. Poprawki nikt jeszcze nie próbował.
  - B: Zostawić. Kod się nie zmienia, a decyzja trafia do raportu przeglądu jako świadoma. Po takiej awarii zbędne nazwy trzeba usunąć ręcznie.
  - Rekomendacja: opcja B, bo dotyczy tylko instalacji sprzed tej wersji, a jedyna znana to testowe HA, w którym przeniesienie wykona się raz. Przegrywa, gdy starsza wersja integracji trafi wcześniej na więcej instalacji.
- **Odpowiedź**: „Zostawić bez zmian” (opcja B)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Świadome decyzje

### P19 — Kiedy poprawić mylący błąd przy zakresie, który przesuwa wartość wyuczoną przez regulator

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu), szósta z siedmiu drobnych uwag z przeglądu kodu. Regulator ma kiedyś sam uczyć się niektórych wartości w zakresie podanym przez administratora. Przykład: wyuczony horyzont przewidywania domu to 76 minut, a jedna strefa ma własny zakres od 70 do 80. Administrator zmienia dolną granicę zakresu domu na 82. Wartość musiałaby przejść na 82, czyli poza zakres strefy, więc odmowa jest słuszna. Błąd stoi jednak przy wartości, której nikt nie ruszał, i mówi, że leży ona poza zakresem do 80, choć pole pokazuje 76 (`custom_components/predictive_regulator/registry.py:503-528`). Dziś nikt tego nie zobaczy, bo żaden kod produkcyjny jeszcze niczego nie uczy. Uczenie wartości to osobna, późniejsza zmiana z roadmapy (S-18). Kiedy to poprawić?
- **Opcje**:
  - A: Teraz. Błąd stanie przy granicy, którą administrator zmienił, i poda wartość po przesunięciu. Zmienia `registry.py`, `translations/en.json` i testy. Poprawki nikt jeszcze nie próbował.
  - B: Razem z uczeniem wartości. Kod się teraz nie zmienia, a uwaga trafia do `follow-ups/review-fixes.md` w folderze zmiany, z odesłaniem do uczenia (S-18).
  - Rekomendacja: opcja B, bo tekst da się dobrze napisać dopiero wtedy, gdy będzie wiadomo, jak uczenie wygląda dla administratora. Przegrywa, gdy zapisana uwaga może zostać zapomniana przed zmianą o uczeniu.
- **Odpowiedź**: „Poprawić teraz” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Zastosowane po decyzjach właściciela; plan.md: faza 4, menu i formularze domu

### P20 — Czy dopisać test przeniesienia granic korekty przy uszkodzonym pliku i pełnym dysku

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz ustawień domu i przeniesienie granic korekty komfortu do pliku ustawień), ostatnia z siedmiu drobnych uwag z przeglądu kodu. Dotyczy aktualizacji ze starszej wersji, gdy plik ustawień ma złą budowę, a dysk nie przyjmuje nowego. Kod działa dziś dobrze: granice korekty zostają na starym miejscu, a HA ponawia start, aż dysk zacznie działać (`custom_components/predictive_regulator/parameter_store.py:232-238`). Nie pilnuje tego jednak żaden test. Późniejsza zmiana kodu mogłaby po cichu zamienić ponawianie w trwały błąd startu, a testy byłyby zielone. Czy dopisać taki test?
- **Opcje**:
  - A: Dopisać jeden test z trzema rodzajami złego pliku: bez wersji, z wersją zapisaną jako tekst i z wersją 0. Zmienia tylko `tests/test_migration.py`.
  - B: Nie dopisywać. Kod i testy się nie zmieniają, a brak testu trafia do raportu przeglądu jako świadoma decyzja.
  - Rekomendacja: opcja A, bo koszt to jeden test, a według raportu przeglądu na kopii przechodzi on na dzisiejszym kodzie i pada po każdym z trzech celowych błędów. Przegrywa, gdy nie warto testować dwóch awarii naraz.
- **Odpowiedź**: „Dopisać test” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Zastosowane po decyzjach właściciela; tests/test_migration.py

### P21 — Commit formularza ustawień domu i przeniesienia granic korekty

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 4 z 6 (formularz, w którym administrator zmienia ustawienia domu, i przeniesienie granic korekty komfortu do pliku ustawień) jest gotowa i przejrzana. Lint, format, typy, 875 testów i kontrola integracji narzędziem HA są zielone dla tego samego kodu. Test ręczny w panelu testowego HA potwierdził cztery kryteria: granice korekty −0,5 i +1,5 przeszły do ustawień domu, zmiana w każdej z pięciu grup przetrwała restart, sprzeczna nastawa i granica bezpieczeństwa są odrzucane, a odstęp cyklu 1 minuta działa bez restartu. Dwie rzeczy do wiadomości. Teksty integracji są tylko po angielsku, więc w polskim panelu stoją obok polskich przycisków. Poprawka komunikatu o wartości wyuczonej objęła też wartości, które się wykluczają, więc doszło pięć tekstów, a nie jeden. Czy zacommitować tę pracę na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `feat(parameter-registry): Add the home parameter forms and move the offset to the registry (p4)`
  (pusta linia)
  `- Turn Configure into a menu with the setpoint and five groups of home parameters`
  `- Write only the changed fields and keep the entry running`
  `- Keep the warning of a damaged value until its group is stored`
  `- Mark every refused field and show current values in the untouched ones`
  `- Name the changed end of a range that would move a tuned value out of bounds`
  `- Refuse a setpoint that is not below every safety limit, in the form and the action`
  `- End Configure with a message when the entry is not loaded`
  `- Move the offset to the registry and drop it from the options after reading the file back`
  `- Name the home in the log warnings about stored parameters`
  `- Record the phase 4 review, its decisions and the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `config_flow.py`, `const.py`, `installation.py`, `models.py`, `parameter_store.py`, `registry.py`, `schema.py`, `translations/en.json`; w `tests/`: `conftest.py`, `test_init.py`, `test_installation_model.py`, `test_migration.py`, `test_options_flow.py`, `test_package.py`, `test_parameter_flow.py`, `test_parameters.py`, `test_services.py`; w `context/changes/parameter-registry/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `follow-ups/review-fixes.md`, `reviews/impl-review-phase-4.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase4-2026-12-23.md` i 19 logów `evidence/wynik-*-p4-*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do formularza, w którym strefa dostaje własne ustawienia.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo wszystkie uwagi z przeglądu są zamknięte, a formularz strefy zmienia te same pliki i osobny commit ułatwia cofnięcie. Przegrywa, gdy właściciel chce najpierw sam obejrzeć formularz w testowym HA albo przeczytać kod.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —

### P22 — Commit formularza ustawień strefy

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 5 z 6 (formularz, w którym strefa dostaje własne ustawienia, a puste pole oznacza wartość domu) jest gotowa. Lint, format, typy, 978 testów i kontrola integracji narzędziem HA są zielone dla tego samego kodu. Test ręczny w panelu testowego HA potwierdził trzy kryteria: własna histereza strefy zostaje po zmianie domu i znika po wyczyszczeniu pola, własne granice korekty strefy przetrwały restart, a strefa dodana ponownie pod tą samą nazwą ma puste pola. Plan nie przewiduje osobnego przeglądu kodu tej fazy, obejmie ją przegląd całości. Do tego przeglądu trafiają trzy drobne uwagi o tekstach z testu: ostrzeżenie o uszkodzonym ustawieniu strefy każe sprawdzić pokazaną wartość, choć pole jest puste; menu grup strefy nie podaje jej nazwy; błąd zakresu z jedną granicą stoi przy pustym polu, a nie przy wypełnionym. Czy zacommitować tę pracę na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `feat(parameter-registry): Add the zone parameter forms (p5)`
  (pusta linia)
  `- Add the choice of a zone and five groups of its parameters to Configure`
  `- Show only the own values of a zone and name the values of the home below the fields`
  `- Remove an own value with a cleared field and keep the rest following the home`
  `- Mark every field of a zone whose stored data was damaged as a whole`
  `- Use the plain texts for mistakes in a number of a zone and add one for a range with one end`
  `- End Configure with a message when there is no zone or the chosen one is gone`
  `- Record the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `config_flow.py`, `const.py`, `schema.py`, `translations/en.json`; w `tests/`: `conftest.py`, `test_options_flow.py`, `test_package.py`, `test_parameter_flow.py`; w `context/changes/parameter-registry/`: `change.md`, `plan.md`, `orkiestrator.md`, `pytania.md`, `follow-ups/review-fixes.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase5-2026-12-23.md` i 8 logów `evidence/wynik-implement-p5-*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do ostatniej fazy: zgłoszeń w Naprawach.
  - B: Nie commitować jeszcze, najpierw poprawić teksty, wiadomość, listę plików albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo kryteria są potwierdzone, a uwagi o tekstach są drobne i przegląd całości i tak wróci do tego formularza. Przegrywa, gdy właściciel chce mieć poprawione teksty już w tym commicie.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A)
- **Data**: 2026-12-23 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P23 — Commit zgłoszeń o ustawieniach w Naprawach

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry`, faza 6 z 6 (zgłoszenia w Naprawach o uszkodzonych ustawieniach regulatora, wartościach, które się wykluczają albo leżą poza zakresem, i wartości wyuczonej na granicy zakresu) jest gotowa. To ostatnia faza planu. Lint, format, typy, 1007 testów i kontrola integracji narzędziem HA są zielone dla tego samego kodu. Test ręczny w panelu testowego HA potwierdził kryterium: jedna uszkodzona wartość daje zgłoszenie z nazwą parametru, pozostałe działają, a po zapisie w formularzu zgłoszenie znika i nie wraca po restarcie. Kodu fazy 5 i 6 nikt jeszcze osobno nie przeglądał, obejmie je przegląd całości, który plan przewiduje po tym commicie. Jedna uwaga z testu trafia do tego przeglądu: teksty zgłoszeń są po angielsku i każą wybrać „Configure”, a w polskim panelu to ikona koła zębatego z etykietą „Konfiguruj”. Czy zacommitować tę pracę na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `feat(parameter-registry): Report parameter problems in Repairs (p6)`
  (pusta linia)
  `- Report a learned value on a bound of its range, for the home and for each zone`
  `- Report stored values outside their range and contradicting pairs while they last`
  `- List damaged positions in one issue and name a zone lost as a whole`
  `- Report a rebuilt parameter file with the name of the kept one`
  `- Take the names in the issues from the translations of the forms`
  `- Give the parameter issues their own prefix and remove them at the unload`
  `- Record the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `const.py`, `registry.py`, `translations/en.json`; w `tests/`: `test_package.py`, `test_repairs.py`; w `context/changes/parameter-registry/`: `change.md`, `plan.md`, `orkiestrator.md`, `pytania.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase6-2026-12-24.md` i 4 logi `evidence/wynik-implement-p6-*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do przeglądu całej zmiany.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików, teksty albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo kryteria ostatniej fazy są potwierdzone, a przegląd całości porówna wtedy zamknięte commity. Przegrywa, gdy właściciel chce mieć poprawki z przeglądu w tym samym commicie, a nie w osobnym.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P24 — Czy nowe uszkodzenie ma odkryć zgłoszenie, które administrator zignorował

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), pierwsza z sześciu decyzji po przeglądzie całej zmiany, jedyna o błędzie w działaniu. HA pozwala zignorować zgłoszenie w Naprawach i pamięta to po restarcie. Wszystkie uszkodzone ustawienia mają jedno wspólne zgłoszenie (`custom_components/predictive_regulator/__init__.py:645`), więc „Ignoruj” obejmuje też późniejsze uszkodzenia. Przykład: administrator ignoruje zgłoszenie o uszkodzonej wilgotności odniesienia. Po następnym starcie uszkodzona jest także granica bezpieczeństwa i zamiast ustawionych 23,0 °C działa domyślne 26,5 °C. Zgłoszenie ma nową treść, ale zostaje ukryte. Ślad jest tylko w dzienniku HA i przy polu w formularzu. Czy nowe uszkodzenie ma odkryć takie zgłoszenie?
- **Opcje**:
  - A: Tak. Gdy przy starcie pojawi się nowe uszkodzenie, zgłoszenie znów jest widoczne, a świadomie zignorowane stare nie wraca przy każdym restarcie. Zmienia `parameter_store.py`, `__init__.py` i `tests/test_repairs.py`.
  - B: Nie. Kod się nie zmienia, a `docs/adr/0003-rejestr-parametrow-pracy.md` dostaje zdanie, że „Ignoruj” obejmuje też późniejsze uszkodzenia.
  - Rekomendacja: opcja A, bo inaczej granica bezpieczeństwa może wrócić do domyślnej bez widocznego ostrzeżenia. Dokładnie tej wersji nikt jeszcze nie próbował, a uproszczona przeszła testy na kopii. Przegrywa, gdy nie warto dokładać kodu dla przypadku, w którym administrator wcześniej zignorował zgłoszenie, a potem uszkodziło się coś jeszcze.
- **Odpowiedź**: „Odkryć zgłoszenie” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P25 — Czy poprawić teksty panelu, które mylą administratora

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga z sześciu decyzji po przeglądzie całej zmiany. Przegląd i testy w panelu znalazły pięć miejsc, w których tekst mówi nieprawdę albo czegoś nie mówi. Pierwsze: przy uszkodzonym ustawieniu strefy błąd każe sprawdzić pokazaną wartość, a pole jest puste. Drugie: zgłoszenie o odtworzonym pliku ustawień mówi, że wszystko ma wartości domyślne, także gdy granica korekty −0,5 została przeniesiona ze starszej wersji. Trzecie: zgłoszenie o wartości wyuczonej na granicy każe rozszerzyć zakres, choć formularz tego nie przyjmie, gdy granica jest już skrajna, na przykład 0 przy progu weta. Czwarte: zgłoszenie o strefie poza zakresem mówi, że regulator nie dostraja wartości, a uczenie wartości domu może ją przesunąć. Piąte: menu grup strefy nie podaje jej nazwy (`custom_components/predictive_regulator/config_flow.py:455`). Czy je poprawić?
- **Opcje**:
  - A: Poprawić wszystkie pięć. Zmienia `translations/en.json`, `config_flow.py`, `schema.py`, `const.py`, `__init__.py` i testy.
  - B: Zostawić wszystkie. Kod się nie zmienia, a uwagi trafiają do raportu przeglądu jako świadoma decyzja.
  - Rekomendacja: opcja A, bo cztery z tych tekstów mówią nieprawdę, a administrator nie ma innego źródła. Dwóch innych uwag o tekstach nie obejmuje: błąd zakresu z jedną granicą stoi tam, gdzie brakuje liczby, a słowo „Configure” w zgłoszeniach rozwiąże dopiero polskie tłumaczenie. Przegrywa, gdy teksty i tak powstaną od nowa z polskim tłumaczeniem albo z uczeniem wartości.
- **Odpowiedź**: „Poprawić teksty” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P26 — Czy dopisać przyjęte wyjątki do planu i decyzji architektonicznej o ustawieniach

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), trzecia decyzja po przeglądzie całej zmiany. Właściciel przyjął w trakcie pracy kilka wyjątków, których nie ma w dokumentach. Przykład: kryterium w planie mówi, że wartość wyuczona nie zmienia się o więcej niż jeden krok, a zawężenie zakresu do 60–70 minut przesuwa ją z 80 od razu na 70. Kto odbierze zmianę po samym kryterium, uzna przyjęte zachowanie za błąd. W `plan.md` dotyczy to czterech kryteriów (E4, E6, E7, E8, linie 42–46). W `docs/adr/0003-rejestr-parametrow-pracy.md` brakuje czterech zdań: nowy zakres przesuwa wartość wyuczoną, błąd dysku wstrzymuje start i HA go ponawia, zmiana formatu pliku wymaga nowej głównej wersji, a na dysku bez twardych dowiązań ostrzeżenie o uszkodzonym pliku może zginąć. ADR nie oznacza też, które punkty rozstrzygnął właściciel. Czy to dopisać?
- **Opcje**:
  - A: Dopisać. Zmienia `plan.md` i ADR 0003, a w `context/foundation/roadmap.md` przy uruchomieniu na instalacji właściciela dochodzi sprawdzenie dowiązań na docelowym sprzęcie. Kod się nie zmienia.
  - B: Nie dopisywać. Wyjątki zostają tylko w `pytania.md` i raportach przeglądów, które trafią do archiwum razem ze zmianą.
  - Rekomendacja: opcja A, bo ADR zostaje po archiwizacji i to z niego skorzysta następna osoba, która zmieni format pliku albo zacznie uczyć wartości. Przegrywa, gdy dokumenty mają opisywać tylko główne zasady, a wyjątki mają zostać w kodzie i testach.
- **Odpowiedź**: „Dopisać wyjątki” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P27 — Czy pytanie o przegrzanie przez inne źródło ciepła ma blokować uruchomienie regulatora

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), czwarta decyzja po przeglądzie całej zmiany. Dotyczy zapisu w roadmapie, nie kodu. Jednym z kryteriów sukcesu uruchomienia na instalacji właściciela jest to, że temperatura ani razu nie przekroczy górnej granicy bezpieczeństwa. Nie wiadomo jeszcze, jak to liczyć, gdy strefę przegrzeje kominek albo słońce przy zamkniętym zaworze. Roadmapa sama sobie przeczy: na liście pytań otwartych mówi, że trzeba to rozstrzygnąć przed uruchomieniem (`context/foundation/roadmap.md:403`), a przy samym uruchomieniu (S-14) stoi, że to pytanie go nie blokuje (`context/foundation/roadmap.md:291`). Które ma obowiązywać?
- **Opcje**:
  - A: Blokuje. Uruchomienie czeka, aż właściciel ustali sposób liczenia. Zmienia jeden wpis przy S-14 w `roadmap.md`.
  - B: Nie blokuje. Regulator można uruchomić bez tego ustalenia, a spór o wynik rozstrzyga się później. Zmienia wpis na liście pytań otwartych w `roadmap.md`.
  - Rekomendacja: opcja A, bo bez ustalenia jeden słoneczny dzień może przekreślić wynik 14-dniowej próby i nie będzie wiadomo, czy zawinił regulator. Decyzja jest krótka, a uruchomienie i tak czeka na inne kawałki. Przegrywa, gdy właściciel woli najpierw zobaczyć dane z pierwszych dni i dopiero wtedy ustalić regułę.
- **Odpowiedź**: „Nie blokuje” (opcja B)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P28 — Czy dopisać test zmiany nastawy w chwili startu integracji

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), piąta decyzja po przeglądzie całej zmiany. Start integracji ma kilka kroków, a na dwóch z nich czeka (odczyt nazw i czyszczenie usuniętych stref). Jeśli administrator w tej chwili zmieni nastawę na 22 °C, regulator ma pracować już na nowej. Dziś tak działa, ale tylko dzięki kolejności linii, której pilnuje sam komentarz (`custom_components/predictive_regulator/__init__.py:309-316`). Gdyby ktoś później przestawił te kroki, regulator pracowałby na starej nastawie do następnego przeładowania, a wszystkie testy byłyby zielone. Czy dopisać test, który tego pilnuje?
- **Opcje**:
  - A: Dopisać jeden test z dwoma przypadkami, około 30 linii. Zmienia `tests/test_init.py`. Przy okazji poprawiony zostaje nieścisły komentarz w `const.py:165`.
  - B: Nie dopisywać. Zostaje sam komentarz, a brak testu trafia do raportu przeglądu jako świadoma decyzja. Komentarz w `const.py` i tak zostanie poprawiony.
  - Rekomendacja: opcja A, bo skutek błędu byłby niewidoczny, a test jest gotowy: według raportu na kopii przechodzi na dzisiejszym kodzie i pada przy każdym z dwóch przestawień. Przegrywa, gdy objętość testów jest ważniejsza niż ten rzadki przypadek.
- **Odpowiedź**: „Dopisać test” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P29 — Czy usunąć testy, które powtarzają inne

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), szósta decyzja po przeglądzie całej zmiany. Zmiana ma 3207 linii kodu i 8499 linii testów, czyli 2,65 raza więcej testów niż kodu. Przegląd znalazł około 280 linii testów, które niczego dodatkowo nie pilnują (lista w `reviews/impl-review.md`, „Powtórzone testy”). Na kopii bez tych testów 83 celowe błędy dały ten sam wynik co z nimi. Reszta objętości bierze się głównie stąd, że plan żąda osobnych testów dla domu i dla strefy. Czy usunąć powtórzenia?
- **Opcje**:
  - A: Usunąć około 218 linii. Zostają trzy testy formularza strefy, których plan żąda wprost. Zmienia `tests/test_parameter_flow.py` i `tests/test_parameters.py`. Stosunek testów do kodu spadnie tylko do około 2,6.
  - B: Zostawić wszystkie testy. Nic się nie zmienia, a uwaga trafia do raportu jako świadoma decyzja.
  - Rekomendacja: opcja A, bo przy późniejszej zmianie formularza jest mniej testów do poprawiania, a wykrywanie błędów na próbie się nie pogorszyło. Przegrywa, gdy ważniejsze jest, żeby test wskazywał dokładną przyczynę: część usuwanych testów robi to lepiej niż zbiorcze. Próba nie obejmowała też wszystkich możliwych błędów.
- **Odpowiedź**: „Usunąć powtórzenia” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P30 — Czy przenieść kod zgłoszeń w Naprawach do osobnego pliku

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), ostatnia z siedmiu decyzji po przeglądzie całej zmiany. Plik, który uruchamia integrację (`custom_components/predictive_regulator/__init__.py`), urósł z 325 do 703 linii. Około 310 z nich to zgłoszenia w Naprawach: starsze o pozycjach instalacji i nowe o ustawieniach. Kod jest zgodny z planem i działa poprawnie, a żadna reguła repo tego nie zabrania. Inne tematy, na przykład ustawienia i model instalacji, mają własne pliki. Czy przenieść zgłoszenia do osobnego pliku?
- **Opcje**:
  - A: Przenieść oba rodzaje zgłoszeń do nowego `issues.py`, bez zmiany działania. Plik startu wraca do około 390 linii. Zmienia `__init__.py`, nowy `issues.py`, zdanie w `plan.md` i być może ścieżki w testach.
  - B: Zostawić. Kod się nie zmienia, a przeniesienie czeka na następną zmianę, która doda zgłoszenia.
  - Rekomendacja: opcja A, bo w pliku startu zostaje wtedy samo uruchamianie i zatrzymywanie integracji, a następne części regulatora i tak dodadzą kolejne zgłoszenia. Przeniesienia nikt jeszcze nie próbował, a testy zgłoszeń sprawdzają działanie przez HA, więc powinny je wyłapać. Przegrywa, gdy ta zmiana nie ma już rosnąć o przesunięty kod, który utrudni czytanie różnicy.
- **Odpowiedź**: „Przenieść zgłoszenia” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P31 — Zgoda na zlecenie poprawek po przeglądzie całej zmiany

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref). Przegląd całej zmiany jest skończony, a właściciel rozstrzygnął wszystkie uwagi. Do poprawy jest osiem rzeczy: nowe uszkodzenie odkrywa zignorowane zgłoszenie; pięć mylących tekstów panelu; wyjątki w kryteriach planu; brakujące zdania w `docs/adr/0003-rejestr-parametrow-pracy.md`; dwa wpisy w `context/foundation/roadmap.md` (sprawdzenie twardych dowiązań przy uruchomieniu i pytanie o inne źródło ciepła, które go nie blokuje); test zmiany nastawy w chwili startu z poprawką komentarza; usunięcie około 218 linii powtórzonych testów; przeniesienie zgłoszeń do `issues.py`. Poprawki robią osobni wykonawcy po kolei: plan poprawek jako nowa faza w `plan.md`, przegląd tego planu, wdrożenie, przegląd samej różnicy. Najwyżej trzy takie rundy. Po wdrożeniu osobny tester sprawdza w panelu testowego HA zmienione teksty i odkrywanie zgłoszenia. Czy uruchomić poprawki w tym zakresie?
- **Opcje**:
  - A: Uruchomić. Wykonawcy zmieniają pliki w `custom_components/predictive_regulator/`, `tests/`, `plan.md`, ADR 0003 i roadmapę bez kolejnych pytań w tym zakresie. Każdy commit wymaga osobnej zgody na wiadomość i listę plików, a push nie jest objęty. Sprawa spoza listy wraca jako pytanie.
  - B: Nie uruchamiać jeszcze, najpierw zmienić listę albo sposób pracy według uwag właściciela.
  - Rekomendacja: opcja A, bo lista zawiera wyłącznie rzeczy już rozstrzygnięte, a plan i dwa przeglądy pilnują, żeby przeniesienie kodu i zmiana zgłoszeń niczego nie zepsuły. Przegrywa, gdy właściciel woli krótszą drogę bez planu poprawek, kosztem słabszej kontroli.
- **Odpowiedź**: „Uruchom poprawki” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Zgoda na blok zlecenia

### P32 — Czy zignorowane zgłoszenie może wracać, gdy pliku ustawień nie da się zapisać

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), plan poprawek po przeglądzie, pierwsza z trzech decyzji po sprawdzeniu tego planu. Właściciel ustalił, że nowe uszkodzenie ustawień odkrywa zignorowane zgłoszenie w Naprawach, a stare zignorowane nie wraca przy każdym restarcie. Sprawdzenie planu znalazło wyjątek: dysk, który nie przyjmuje zapisu. Przykład: administrator ignoruje zgłoszenie o uszkodzonej wilgotności odniesienia. Integracja nie może zapisać na dysku, że już o tym uszkodzeniu wie, więc przy każdym restarcie znajduje je od nowa i zgłoszenie znów się pokazuje. Na kopii wróciło trzy razy z rzędu (`context/changes/parameter-registry/reviews/plan-review.md`, uwaga F1). Dzieje się tak tylko do naprawy dysku. Czy zgłoszenie może wtedy wracać?
- **Opcje**:
  - A: Może wracać. Kod powstaje tak, jak zaplanowano, a wyjątek zostaje opisany w `plan.md`.
  - B: Nie może. „Ignoruj” kasuje się dopiero po udanym zapisie pliku. Przy takim dysku ukryte zostaje wtedy także nowe uszkodzenie, na przykład granicy bezpieczeństwa. Zmienia `plan.md`, a potem `parameter_store.py` i `tests/test_repairs.py`. Nikt tego nie próbował.
  - Rekomendacja: opcja A, bo przy zepsutym dysku ważniejsze jest, żeby nowe uszkodzenie było widać, a powracające zgłoszenie samo wskazuje na niezałatwiony problem. Przegrywa, gdy powracające zgłoszenie przeszkadza bardziej niż ryzyko, że nowe uszkodzenie zostanie ukryte.
- **Odpowiedź**: „Może wracać” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: plan.md: faza 7, krok 3

### P33 — Czy zabezpieczyć zgłoszenie na wypadek zaniku zasilania tuż po starcie HA

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), plan poprawek po przeglądzie, druga z trzech decyzji po sprawdzeniu tego planu. Właściciel ustalił, że nowe uszkodzenie ustawień odkrywa zignorowane zgłoszenie w Naprawach. Sama integracja zapisuje swój plik od razu, ale HA zapisuje listę zgłoszeń dopiero około 3 minut po uruchomieniu. Przykład: administrator zignorował wcześniejsze zgłoszenie. Po starcie HA uszkodzona okazuje się granica bezpieczeństwa i zgłoszenie znów się pokazuje. W ciągu tych 3 minut znika prąd. Po powrocie zasilania zgłoszenie jest znów ukryte, choć granica działa na wartości domyślnej. Odtworzono to na kopii (`context/changes/parameter-registry/reviews/plan-review.md`, uwaga F2). Zwykły restart tego nie powoduje. Ślad zostaje w dzienniku HA i przy polu w formularzu. Czy to zabezpieczyć?
- **Opcje**:
  - A: Nie zabezpieczać. Kod powstaje tak, jak zaplanowano, a przypadek zostaje opisany w `plan.md` jako znane ograniczenie.
  - B: Zabezpieczyć. Każde nowe uszkodzenie dostaje zgłoszenie z nowym identyfikatorem, więc stare „Ignoruj” go nie obejmuje. Dochodzi pole w pliku ustawień i zmienia się zaplanowane rozwiązanie. Zmienia `plan.md`, a potem `parameter_store.py`, `schema.py`, `issues.py`, `const.py` i testy. Nikt tego nie próbował.
  - Rekomendacja: opcja A, bo muszą się zbiec trzy rzadkie rzeczy: wcześniejsze „Ignoruj”, nowe uszkodzenie i zanik prądu w ciągu 3 minut od startu. Przegrywa, gdy na docelowym sprzęcie prąd często zanika, bo wtedy uszkodzenia plików i szybkie ponowne starty zdarzają się razem.
- **Odpowiedź**: „Nie zabezpieczać” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: plan.md: faza 7, krok 3

### P34 — Czy poprawić cztery nieścisłe opisy w planie poprawek

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), plan poprawek po przeglądzie, ostatnia z trzech decyzji po sprawdzeniu tego planu. Sprawdzenie znalazło cztery nieścisłe opisy; żaden nie zmienia działania kodu (`context/changes/parameter-registry/reviews/plan-review.md`, uwagi F3–F6). Pierwszy: planowane zdanie w ADR 0003 mówi, że HA zgubi nowe pola przy otwarciu nowszego pliku przez starszą integrację, a na próbie zgubił je dopiero pierwszy zapis integracji. Drugi: planowane zdanie w ADR mówi, że na dysku bez twardych dowiązań zgłoszenie o uszkodzonym pliku przepada od razu, a przepada przy następnym starcie, i ślad zostaje też w odłożonym pliku. Trzeci: tekst zgłoszenia o skrajnej granicy w strefie nie ma w planie pełnego brzmienia i mógłby powiedzieć, że regulator dostroił strefę, choć dostroił dom. Czwarty: tabele reguł i testów w planie nie wymieniają nowego zachowania zignorowanych zgłoszeń, więc przegląd różnicy może je pominąć. Czy poprawić te opisy przed wdrożeniem?
- **Opcje**:
  - A: Poprawić wszystkie cztery według brzmień z raportu. Zmienia `plan.md`, a przez niego treść ADR 0003 i jeden tekst panelu.
  - B: Zostawić. Wdrożenie rusza od razu, ale ADR dostanie dwa niedokładne zdania, a brzmienie tekstu w panelu ustali wykonawca.
  - Rekomendacja: opcja A, bo to poprawki samego opisu, sprawdzone na próbie, a ADR zostaje na lata. Przegrywa tylko wtedy, gdy ADR ma podawać same zasady, bez wyjaśnienia przyczyn.
- **Odpowiedź**: „Poprawić opisy” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: plan.md: faza 7, kroki 4 i 6, reguły mapy i pokrycie kryteriów

### P35 — Czy zignorowane zgłoszenie może raz wrócić po usunięciu strefy

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), plan poprawek po przeglądzie, pierwsza z dwóch spraw, które wyszły przy ponownym czytaniu planu. Właściciel ustalił, że nowe uszkodzenie ustawień odkrywa zignorowane zgłoszenie w Naprawach. Jest przypadek, w którym zgłoszenie wróci bez nowej treści. Przykład: administrator zignorował zgłoszenie o uszkodzonej wilgotności odniesienia. Potem usunął strefę, gdy integracja nie działała, a zapisana wartość tej strefy w pliku jest uszkodzona. Przy następnym starcie integracja znajduje to uszkodzenie i zgłoszenie znów się pokazuje, ale wymienia tylko wilgotność, bo usuniętych stref nie pokazuje. Dzieje się to raz, potem wartości usuniętej strefy znikają z pliku (`context/changes/parameter-registry/plan.md`, faza 7, krok 3). Czy tak może zostać?
- **Opcje**:
  - A: Może wrócić raz. Kod powstaje tak, jak zaplanowano, a w `plan.md` dochodzi źródło tej decyzji.
  - B: Nie może. Uszkodzenia usuniętych stref nie odkrywają zgłoszenia. Dochodzi jeden warunek i jeden test. Zmienia `plan.md`, a potem `parameter_store.py` i `tests/test_repairs.py`. Nikt tego nie próbował.
  - Rekomendacja: opcja A, bo przypadek jest rzadki, zdarza się raz i kończy się tylko ponownym kliknięciem „Ignoruj”. Przegrywa, gdy zignorowane zgłoszenie nigdy nie ma wracać bez nowej treści.
- **Odpowiedź**: „Może wrócić raz” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: plan.md: faza 7, krok 3

### P36 — Czy poprawić w PRD zdanie o innym źródle ciepła

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), plan poprawek po przeglądzie, ostatnia sprawa przed wdrożeniem. Właściciel ustalił, że pytanie, jak liczyć przekroczenie górnej granicy bezpieczeństwa, gdy strefę grzeje kominek albo słońce, nie blokuje uruchomienia regulatora. Poprawki obejmują już wpis w roadmapie. To samo pytanie stoi też w wymaganiach produktu i nadal mówi „przed uruchomieniem na jego instalacji”, a zaraz potem, że nie blokuje (`context/foundation/prd.md:286`). PRD nie było na zatwierdzonej liście poprawek. Czy poprawić też to zdanie?
- **Opcje**:
  - A: Poprawić. Słowa „przed uruchomieniem na jego instalacji” znikają, a zostaje, że pytanie nie blokuje uruchomienia. Dochodzi jeden wpis w `plan.md` i jedno zdanie w `context/foundation/prd.md`.
  - B: Zostawić. PRD bez zmian, a oba dokumenty mówią o tym innymi słowami.
  - Rekomendacja: opcja A, bo to jedno zdanie, a ta sama niezgodność w roadmapie właśnie wymagała decyzji właściciela. Wykonawca przeglądu planu radził zostawić, bo PRD ma już dopisek, że pytanie nie blokuje. Opcja A przegrywa, gdy lista poprawek ma pozostać dokładnie taka, jak zatwierdzona.
- **Odpowiedź**: „Poprawić PRD” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: plan.md: faza 7, krok 7

### P37 — Czy opisać w ADR, że nowe uszkodzenie znów pokazuje zignorowane zgłoszenie

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: tester-p7: sprawdza poprawki w panelu testowego HA; odpowiedź zmienia najwyżej treść ADR 0003, a nie kod ani teksty, które sprawdza tester
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), poprawki po przeglądzie, jedyna uwaga z przeglądu samej różnicy. Właściciel ustalił, że nowe uszkodzenie ustawień znów pokazuje zgłoszenie, które administrator zignorował. Kod już tak działa. Decyzja architektoniczna o ustawieniach nic o tym nie mówi (`docs/adr/0003-rejestr-parametrow-pracy.md`, punkt 14), a wcześniejsza, o konfiguracji instalacji, mówi, że zignorowanie trwa do następnego przeładowania (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:64`). Przykład skutku: dysk nie przyjmuje zapisu, więc zignorowane zgłoszenie wraca po każdym uruchomieniu HA. Kto sprawdzi to w ADR, uzna przyjęte zachowanie za błąd. Czy to dopisać?
- **Opcje**:
  - A: Dopisać w ADR 0003 zachowanie i trzy przyjęte ograniczenia: dysk bez zapisu, zanik zasilania tuż po starcie i usuniętą strefę. To trzy albo cztery zdania w jednym pliku.
  - B: Nie dopisywać. Po archiwizacji zmiany decyzję widać tylko w planie, w opisie funkcji w kodzie i w testach.
  - Rekomendacja: opcja A, bo to decyzja właściciela ze skutkami, które administrator zobaczy. Przegrywa, gdy ADR ma zawierać tylko główne zasady.
- **Odpowiedź**: „Dopisać do ADR” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: docs/adr/0003-rejestr-parametrow-pracy.md: punkt 14 i Konsekwencje

### P38 — Commit poprawek po przeglądzie całej zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), poprawki po przeglądzie całej zmiany są gotowe. Osobny przegląd różnicy nie zostawił otwartych uwag. Lint, format, typy i 1013 testów są zielone dla tych samych plików. Test w panelu testowego HA potwierdził pięć kryteriów: zignorowane zgłoszenie o uszkodzonym ustawieniu i o odtworzonym pliku zostaje ukryte po zwykłym restarcie i wraca po nowym uszkodzeniu, nowe teksty stoją we właściwych miejscach, a menu strefy podaje jej nazwę. W panelu nie sprawdzano dysku, który nie przyjmuje zapisu; pilnują tego tylko testy. Commit obejmuje też sześć drobnych poprawek, które wgrał sam przegląd. Czy zacommitować to na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `fix(parameter-registry): Fix the findings of the review of the whole change (p7)`
  (pusta linia)
  `- Show an ignored issue of the parameters again when a start finds new damage`
  `- Give a value on an outermost limit a text that does not ask to widen the range`
  `- Correct the texts of a damaged value of a zone, of a replaced file and of a zone out of range`
  `- Name the zone in the menu of its groups`
  `- Move the repair issues from the setup module to issues.py`
  `- Quote the text of a damaged file in the log, so that it starts no line of its own`
  `- Add tests of a setpoint changed during the start, of the list of zones and of zone values`
  `- Remove tests that repeat others`
  `- Record the accepted behaviour in ADR 0003 and settle the open question in the roadmap and the PRD`
  `- Record the review of the whole change, its decisions and the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `config_flow.py`, `const.py`, `issues.py` (nowy), `parameter_store.py`, `registry.py`, `schema.py`, `translations/en.json`; w `tests/`: `test_init.py`, `test_package.py`, `test_parameter_flow.py`, `test_parameters.py`, `test_repairs.py`; `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/prd.md`, `context/foundation/roadmap.md`; w `context/changes/parameter-registry/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `petla-poprawek.md`, `reviews/impl-review.md`, `reviews/plan-review.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase7-2026-12-24.md`, 4 logi `evidence/wynik-impl-review-*20261224*.log` i 9 logów `evidence/wynik-implement-p7*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do samoprzeglądu całej gałęzi, ostatniego kroku przed wypchnięciem.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików, teksty albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo poprawki są sprawdzone, a samoprzegląd ocenia zamknięte commity. Przegrywa, gdy właściciel chce najpierw sam obejrzeć teksty w testowym HA albo przeczytać kod.
- **Odpowiedź**: „Zacommituj lokalnie” (opcja A), zaraz potem „stop”: zgoda wycofana przed commitem, zapytać od nowa
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P39 — Commit poprawek po przeglądzie całej zmiany, ponowne pytanie

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), poprawki po przeglądzie całej zmiany są gotowe, ale niezacommitowane. Pierwszą zgodę na ten commit właściciel wycofał słowem „stop”, więc pytanie pada od nowa. Wznowienie sprawdziło, że kod, testy i dokumenty są dokładnie w stanie z tamtej chwili, a commita nie ma. Lint, format, typy i 1013 testów były zielone; po nich zmienił się tylko opis w ADR 0003. Pięć kryteriów potwierdził test w panelu testowego HA. W panelu nie sprawdzano dysku, który nie przyjmuje zapisu; pilnują tego tylko testy. Czy zacommitować poprawki na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `fix(parameter-registry): Fix the findings of the review of the whole change (p7)`
  (pusta linia)
  `- Show an ignored issue of the parameters again when a start finds new damage`
  `- Give a value on an outermost limit a text that does not ask to widen the range`
  `- Correct the texts of a damaged value of a zone, of a replaced file and of a zone out of range`
  `- Name the zone in the menu of its groups`
  `- Move the repair issues from the setup module to issues.py`
  `- Quote the text of a damaged file in the log, so that it starts no line of its own`
  `- Add tests of a setpoint changed during the start, of the list of zones and of zone values`
  `- Remove tests that repeat others`
  `- Record the accepted behaviour in ADR 0003 and settle the open question in the roadmap and the PRD`
  `- Record the review of the whole change, its decisions and the manual test`
  Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `config_flow.py`, `const.py`, `issues.py` (nowy), `parameter_store.py`, `registry.py`, `schema.py`, `translations/en.json`; w `tests/`: `test_init.py`, `test_package.py`, `test_parameter_flow.py`, `test_parameters.py`, `test_repairs.py`; `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/prd.md`, `context/foundation/roadmap.md`; w `context/changes/parameter-registry/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `petla-poprawek.md`, `reviews/impl-review.md`, `reviews/plan-review.md`, `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase7-2026-12-24.md`, 4 logi `evidence/wynik-impl-review-*20261224*.log` i 9 logów `evidence/wynik-implement-p7*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push, i przejść do samoprzeglądu całej gałęzi, ostatniego kroku przed wypchnięciem.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików, teksty albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo poprawki są sprawdzone, a samoprzegląd ocenia zamknięte commity. Commit jest lokalny, więc da się go jeszcze poprawić przed wypchnięciem. Przegrywa, gdy „stop” wynikał z zastrzeżeń do treści albo kodu.
- **Odpowiedź**: „zacommituj lokalnie na main” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P40 — Co zrobić z dwiema drobnymi lukami, które ujawnią się dopiero w następnych etapach

- **Status**: zamknięte
- **Krok**: pre-mr
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref) jest zacommitowana lokalnie. Dodatkowe sprawdzenie reguł uczenia, historii wersji i przeniesienia offsetu znalazło dwie drobne luki. Dziś nie mają skutku, bo żaden działający kod jeszcze nie uczy wartości ani nie zbiera wektorów. Pierwsza: długość ochrony masy startuje od 20 minut, czyli od dolnej granicy zakresu 20–30. Gdy regulator od początku będzie chciał zejść niżej, administrator nie dostanie zgłoszenia, że zakres go ogranicza (`registry.py:885-886`). Tak samo zadziała próg weta, który startuje od 0. Druga: gdy zapis pliku ustawień się nie uda, a potem HA się zrestartuje, następna zmiana dostanie numer wersji użyty już przed restartem (`registry.py:634`, `parameter_store.py:273-281`). Wektory z obu okresów miałyby więc ten sam numer przy różnych ustawieniach. Pierwsza luka jest odtworzona w kontenerze, druga wynika z odczytu kodu. Co z nimi zrobić?
- **Opcje**:
  - A: Zapisać obie luki w roadmapie jako sprawy do rozstrzygnięcia: pierwszą przy ochronie masy z uczonymi parametrami (S-18), drugą przy zbieraniu wektorów (S-11). Kod zostaje bez zmian. Zmienia tylko `context/foundation/roadmap.md`.
  - B: Poprawić obie luki w kodzie teraz, w tej zmianie. Dochodzi runda poprawek z planem, testami, przeglądem i kolejnym commitem. Zmienia `registry.py`, `parameter_store.py`, testy, `plan.md` i ADR 0003.
  - Rekomendacja: opcja A, bo obie luki zaczną działać dopiero z kodem tych etapów i dopiero tam da się sprawdzić poprawkę w działaniu. W tej zmianie nic się nie zmieni ani nie zepsuje. Przegrywa, gdy właściciel chce mieć rejestr domknięty przed dalszą pracą, bo wtedy późniejszy etap musi wrócić do jego kodu.
- **Odpowiedź**: „Popraw teraz” (opcja B)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P41 — Jak odróżnić dwa zestawy ustawień po nieudanym zapisie i restarcie

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, plan fazy 8. Każda zmiana ustawień dostaje kolejny numer wersji. Dane, które regulator zacznie zbierać w późniejszym etapie (S-11), zapiszą ten numer, żeby było wiadomo, przy jakich ustawieniach powstały. Gdy dysk nie przyjmie zapisu, a potem HA się zrestartuje, ten sam numer mogą dostać dwa różne zestawy. Przykład: przed restartem numer 13 oznacza tolerancję 0,6 °C, a po nim 0,7 °C. Błąd jest odtworzony w kontenerze (`parameter_store.py:273-281`). Jak odróżniać takie zestawy?
- **Opcje**:
  - A: Numer razem z czasem powstania wersji. Rejestr podaje oba, a zbieranie danych zapisze oba. Sam numer nadal może się powtórzyć, ale para numer i czas już nie. W panelu i w pliku nic się nie zmienia. Zmienia `registry.py`, dwa pliki testów, ADR 0003 (punkt 10), roadmapę przy S-11 i `plan.md`.
  - B: Numer brany z zegara zamiast kolejnego. Zbieranie danych zapisuje jak dotąd jeden numer. Numery są długie i nie rosną o 1, a po cofnięciu zegara powtórka nadal jest możliwa. Zmienia `registry.py`, ADR 0003 (punkt 10), `plan.md` i około 50 przypadków testowych w 4 plikach.
  - C: Zmiana obowiązuje dopiero po zapisaniu na dysk. Administrator widzi błąd w formularzu, a numer się nie powtarza. Przy zepsutym dysku nie da się jednak zmienić żadnego ustawienia, także obniżyć granicy bezpieczeństwa. Zmienia `parameter_store.py`, `config_flow.py`, teksty panelu, testy, ADR 0003 i `plan.md`.
  - Rekomendacja: opcja A, bo jest najmniejsza i nie zmienia działania regulatora. Próba na kopii kodu dała sześć różnych oznaczeń dla sześciu zestawów, trzech przed restartem i trzech po nim. Nic się nie psuje, ale decyzja „jeden numer to jeden zestaw” zmienia się na „numer z czasem to jeden zestaw”. Przegrywa, gdy ktoś później zapisze przy danych sam numer, bez czasu.
- **Odpowiedź**: „Numer z czasem” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P42 — Strefa bez własnej wartości, której uczenie od początku ogranicza zakres

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, plan fazy 8. Strefa bez własnej wartości bierze ją z domu. Długość ochrony masy to domyślnie 20 minut, czyli dolna granica zakresu 20–30. Gdy regulator chce w jednej strefie zejść niżej, administrator ma się dowiedzieć, że zakres go ogranicza. Dziś się nie dowie (`registry.py:885-886`). Dla domu sposób poprawki wynika z wcześniejszej decyzji: rejestr zapisuje 20 minut jako wartość wyuczoną i pokazuje zgłoszenie. W strefie taki zapis ma dodatkowy skutek: 20 minut staje się jej własną wartością, więc strefa przestaje iść za zmianami domu. Co zrobić w strefie?
- **Opcje**:
  - A: Zapisać i zgłosić. W polu strefy pojawia się 20, a zgłoszenie trwa także po restarcie. Późniejsza zmiana wartości domu nie dotrze do tej strefy, dopóki administrator nie wyczyści pola. Zmienia `registry.py`, `tests/test_parameters.py`, `tests/test_repairs.py`, ADR 0003 (punkt 12) i `plan.md`.
  - B: Nie zapisywać i nie zgłaszać. Strefa dalej idzie za domem, ale administrator nie wie, że zakres ją ogranicza. Zmienia te same pliki, a wyjątek trafia do ADR 0003.
  - C: Zgłosić bez zapisu. Strefa dalej idzie za domem, ale zgłoszenie znika po restarcie i wraca dopiero przy następnej próbie uczenia. Dochodzi nowy mechanizm w pamięci. Zmienia też `parameter_store.py` i `issues.py`.
  - Rekomendacja: opcja A, bo każda wyuczona zmiana w strefie i tak daje jej własną wartość, a zgłaszanie granicy jest wymaganiem produktu. Psuje się tylko to, że strefa odłącza się od domu, choć jej wartość się nie zmieniła. Przegrywa, gdy administrator chce po starcie uczenia nadal sterować strefami przez wartość domu.
- **Odpowiedź**: „Zapisz i zgłoś” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P43 — Czy poprawić teraz tekst zgłoszenia, które mówi nieprawdę o wartości na granicy

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, uwaga z przeglądu planu fazy 8 (`reviews/plan-review.md`, F1). Długość ochrony masy startuje od 20 minut, czyli od dolnej granicy zakresu 20–30. Po poprawce administrator dostanie zgłoszenie, gdy regulator będzie chciał zejść niżej. Tekst dla domu powie jednak, że regulator dostroił wartość do 20 minut, choć ona się nie ruszyła (`translations/en.json:631, 639, 647, 655`). Teksty dla stref są już ścisłe. Jest też drugi brak: zgłoszenie radzi rozszerzyć zakres, ale ochrona masy nie może być krótsza niż minimalny puls, który też ma 20 minut. Po rozszerzeniu zakresu zgłoszenie zniknie, a uczenie nadal będzie stało. Co zrobić z tymi tekstami?
- **Opcje**:
  - A: Poprawić teraz cztery teksty domu na wzór tekstów stref, a radę o minimalnym pulsie zapisać w roadmapie przy etapie uczonej ochrony masy (S-18). Rozszerza pierwotną listę dwóch poprawek. Zmienia `plan.md`, `translations/en.json` i `roadmap.md`.
  - B: Zostawić teksty, a oba braki zapisać w wyłączeniach planu i w roadmapie przy S-18. Nieścisły tekst zostaje do tamtego etapu. Zmienia `plan.md` i `roadmap.md`.
  - Rekomendacja: opcja A, bo zmiana jest mała, a zgłoszenie od początku mówi prawdę. Na kopii kodu testy zgłoszeń i pakietu przeszły z nowymi tekstami bez zmian. Nic się nie psuje. Przegrywa, gdy teksty i tak powstaną od nowa razem z uczeniem.
- **Odpowiedź**: „Popraw teksty teraz” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P44 — Czy opisać, że zapisana wartość strefy może zablokować zmianę innego ustawienia domu

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, uwaga z przeglądu planu fazy 8 (`reviews/plan-review.md`, F2). Ustalone jest, że strefa, której uczenie od początku ogranicza zakres, zapisuje wartość jako własną i przestaje iść za domem (P42). Przegląd znalazł drugi skutek. Przykład: strefa ma zapisane 20 minut ochrony masy, a administrator podnosi w domu ochronę do 30 minut, a potem minimalny puls do 25. Drugi zapis zostanie odrzucony z nazwą strefy, bo ochrona masy nie może być krótsza niż minimalny puls. Przejdzie dopiero, gdy administrator wyczyści albo podniesie pole strefy. Tak samo działa dziś każda własna wartość strefy. Czy opisać ten skutek w decyzji architektonicznej o rejestrze?
- **Opcje**:
  - A: Przyjąć skutek i opisać go. Dochodzi jedno zdanie w „Konsekwencjach” ADR 0003 i jeden test. Zmienia `plan.md`, a w fazie 8 ADR 0003 i `tests/test_parameters.py`.
  - B: Przyjąć skutek bez opisu. Nic się nie zmienia, a ADR 0003 mówi tylko o tym, że strefa przestaje iść za domem.
  - Rekomendacja: opcja A, bo błąd w formularzu nazywa strefę, a ADR powie, że to zamierzone. Działanie się nie zmienia i nic się nie psuje. Przegrywa, gdy ADR ma zawierać tylko główne zasady. Gdy sam skutek jest nie do przyjęcia, trzeba wrócić do decyzji o zapisie w strefie (P42).
- **Odpowiedź**: „Opisz w ADR” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P45 — Czy przy zebranych danych zapisywać też identyfikator pliku ustawień

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, uwaga z przeglądu planu fazy 8 (`reviews/plan-review.md`, F3). Ustalone jest, że zebrane dane zapiszą numer wersji ustawień i czas jej powstania (P41). Plan dodał do tego trzecie pole: stały, losowy identyfikator pliku ustawień. Identyfikator już jest w pliku. Gdy plik ulegnie uszkodzeniu i regulator założy nowy, numery liczą się od zera, a identyfikator jest inny. Zwykle wystarczy do odróżnienia sam czas, ale wersja zerowa i wersja z uszkodzonym wpisem w historii czasu nie mają. Czy zapisywać identyfikator razem z numerem i czasem?
- **Opcje**:
  - A: Zapisywać numer, czas i identyfikator pliku. Dane sprzed odtworzenia pliku i po nim zawsze da się odróżnić, a każdy zapis ma jedno pole więcej. Teraz zmienia tylko `plan.md` (dopisek w tabeli założeń).
  - B: Zapisywać tylko numer i czas. Zapis jest mniejszy, ale dwa pliki z wersją bez czasu mają to samo oznaczenie. Teraz zmienia tylko `plan.md`: identyfikator wypada z oznaczenia wersji oraz z planowanych zdań ADR 0003 i roadmapy.
  - Rekomendacja: opcja A, bo ADR 0003 już dziś mówi, że dzięki identyfikatorowi numery z dwóch plików się nie mylą, a koszt to jedno pole. Nic się nie psuje. Przegrywa, gdy zapis danych ma być jak najmniejszy.
- **Odpowiedź**: „Zapisuj identyfikator” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P46 — Czy poprawić cztery nieścisłe opisy w planie poprawek

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, ostatnia sprawa z przeglądu planu fazy 8 (`reviews/plan-review.md`, F4–F7). Przegląd porównał plan z kodem i znalazł cztery zdania, które nie oddają działania. Pierwsze: plan mówi, że zapis na granicy nie dotyczy wartości wpisanej przez administratora. W domu dotyczy, gdy administrator wpisał liczbę równą domyślnej, bo takiej rejestr nie zapisuje (`registry.py:713-714`), więc zgłoszenie powstanie także wtedy. Drugie: do odtworzenia ustawień potrzebny jest numer z czasem, nie sam numer, a zmian, których nie ma w pliku, odtworzyć się nie da. Trzecie: numer może się powtórzyć nie tylko po nieudanym zapisie i restarcie, ale też po przywróceniu kopii zapasowej i po przeładowaniu integracji. Czwarte: opis funkcji uczenia w kodzie ma wspomnieć o zapisie wartości, która się nie rusza. Czy poprawić te cztery opisy?
- **Opcje**:
  - A: Poprawić wszystkie cztery według brzmień z raportu przeglądu. Działanie kodu się nie zmienia. Zmienia `plan.md`, a w fazie 8 jedno zdanie ADR 0003 i opis funkcji w `registry.py`.
  - B: Zostawić opisy bez zmian. ADR 0003 dostanie wtedy nieprawdziwe zdanie o wartości wpisanej przez administratora.
  - Rekomendacja: opcja A, bo dokumenty będą zgodne z działaniem, a nic się nie psuje. Przegrywa, gdy wartość wpisana w domu ma być zapamiętana także wtedy, gdy jest równa domyślnej. To byłaby zmiana zasady, że dom zapisuje tylko odstępstwa od wartości domyślnych, i osobna decyzja.
- **Odpowiedź**: „Popraw opisy” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P47 — Akceptacja planu poprawek (faza 8)

- **Status**: zamknięte
- **Krok**: akceptacja planu
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek. Plan fazy 8 jest gotowy (`plan.md`, „Phase 8”, streszczenie w `plan-brief.md`), a przegląd planu dał werdykt SOUND po poprawkach (`reviews/plan-review.md`). Faza robi cztery rzeczy. Pierwsza: zebrane dane dostaną oznaczenie ustawień złożone z numeru wersji, czasu jej powstania i identyfikatora pliku, więc dwóch zestawów nie da się pomylić. Druga: gdy zakres od początku ogranicza uczenie, administrator dostanie zgłoszenie w Naprawach, a strefa zapisze wtedy wartość jako własną. Trzecia: cztery teksty zgłoszeń domu przestaną mówić, że regulator dostroił wartość, która się nie ruszyła. Czwarta: ADR 0003 i roadmapa opiszą nowe działanie. Zostało jedno zalecenie przeglądu: na końcu fazy uruchomić cały zestaw testów, a nie tylko cztery zmienione pliki, bo repo nie ma osobnych bramek. Obejmuje je opcja A. Czy zacząć pisać kod według tego planu?
- **Opcje**:
  - A: Zaakceptować plan razem z przebiegiem całego zestawu testów na końcu. Rusza kod z testami, potem przegląd różnicy przez innego wykonawcę i sprawdzenie tekstów w panelu testowego HA. Commit dopiero po osobnej zgodzie. Zmienia `registry.py`, `translations/en.json`, cztery pliki testów, ADR 0003, `roadmap.md` i `plan.md`.
  - B: Najpierw poprawić plan według uwag właściciela. Po poprawkach plan znów przejdzie przegląd. Zmienia `plan.md`.
  - Rekomendacja: opcja A, bo obie poprawki działały już w próbie na kopii kodu, a uwagi z przeglądu są wpisane. Budowa pliku ustawień się nie zmienia. Zmieni się to, że strefa zatrzymana na granicy przestanie iść za domem, co właściciel przyjął. Przegrywa, gdy właściciel chce jeszcze zmienić teksty zgłoszeń albo brzmienie ADR, bo po kodzie wymaga to nowego przeglądu.
- **Odpowiedź**: „Akceptuję plan” (opcja A, akceptacja)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P48 — Czy wgrać przed commitem drobne porządki z przeglądu poprawek

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: tester: sprawdza w panelu testowego HA cztery nowe teksty zgłoszeń domu (krok 8.7); żadna opcja nie zmienia tych tekstów ani działania kodu, więc jego zlecenie zostaje aktualne
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), druga pętla poprawek, faza 8 z 8. Kod jest gotowy, a przegląd różnicy nie znalazł nic blokującego ani ważnego (`reviews/impl-review.md`, „Przegląd delty, druga pętla, iteracja 1”). Zostało pięć drobnych spraw i żadna nie zmienia działania regulatora. Trzy to nieścisłe opisy w ADR 0003 i w komentarzu `registry.py:870-872`: zdanie o zgłoszeniu w Naprawach stoi dwa razy i brzmi jak zaprzeczenie wyjątku, opis identyfikatora pliku pomija kopię zapasową, a wyjątek dla strefy z innym zakresem nie jest wymieniony. Czwarta: jeden test i dwa sprawdzenia, razem około 13 linii, powtarzają inne. Piąta: gdy administrator ustawi zakres z jedną wartością, na przykład od 75 do 75 minut, zgłoszenie mówi o dolnym końcu także wtedy, gdy regulator chce w górę. Tego nikt nie zobaczy, dopóki regulator nie zacznie się uczyć. Czy wgrać te porządki przed commitem?
- **Opcje**:
  - A: Wgrać teraz. Trzy opisy zostaną poprawione według brzmień z raportu, powtórzone testy usunięte, a zakres z jedną wartością zapisany w roadmapie przy uczonej ochronie masy (S-18). Zmienia ADR 0003, komentarz w `registry.py`, `tests/test_parameters.py`, `tests/test_parameter_store.py`, `roadmap.md` i `plan.md`. Dochodzi ponowny przebieg testów i krótki przegląd tej różnicy.
  - B: Zostawić. Commit od razu po teście w panelu, a pięć spraw zostaje na liście na później (`follow-ups/review-fixes.md`).
  - Rekomendacja: opcja A, bo ADR ma być zgodny z działaniem, a zmiany są małe i niczego nie psują. Przegrywa, gdy ważniejsze jest szybkie zamknięcie zmiany.
- **Odpowiedź**: „Wgraj porządki” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: petla-poprawek.md: druga pętla, Decyzje właściciela

### P49 — Commit poprawek dwóch luk w rejestrze ustawień (faza 8)

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref), faza 8 z 8: poprawki dwóch luk, czterech tekstów zgłoszeń i drobne porządki są gotowe. Przegląd różnicy nie zostawił otwartych uwag. Lint, format, typy, 1064 testy i hassfest są zielone dla tych samych plików. Test w panelu testowego HA potwierdził cztery nowe teksty. Samego zgłoszenia po próbie uczenia w panelu nie sprawdzano, bo nic jeszcze nie uruchamia uczenia; pilnują tego testy. Czy zacommitować to na lokalnej gałęzi `main`, bez wypychania, z wiadomością i plikami podanymi niżej?
  Wiadomość:
  `fix(parameter-registry): Tell settings apart after a failed save and report learning held at a bound (p8)`
  (pusta linia)
  `- Name a set of settings by the registry, the version number and the time of the version`
  `- Store a learned value held by a bound from the start, in the home and in a zone, so that Repairs reports it`
  `- Say in the home issues about a bound what the value is, not that the regulator moved it`
  `- Record both rules in ADR 0003 and update the roadmap items S-11 and S-18`
  `- Record the fix plan, its reviews, the owner decisions, the manual test and the verification logs`
  Pliki (34): w `custom_components/predictive_regulator/`: `registry.py`, `translations/en.json`; w `tests/`: `test_package.py`, `test_parameter_store.py`, `test_parameters.py`, `test_repairs.py`; `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/roadmap.md`; w `context/changes/parameter-registry/`: `plan.md`, `plan-brief.md`, `orkiestrator.md`, `pytania.md`, `petla-poprawek.md`, `follow-ups/review-fixes.md`, `reviews/impl-review.md`, `reviews/plan-review.md`, `reviews/pre-mr.md` (nowy), `evidence/wyniki-weryfikacji.jsonl`, `evidence/manual-panel-test-phase8-2026-12-24.md` (nowy) i 15 nowych logów `evidence/wynik-implement-p8-20261224T*.log`.
- **Opcje**:
  - A: Zacommitować tę treść i te pliki na lokalnej gałęzi `main`, bez push. Potem kontrola przed wypchnięciem i komenda push dla właściciela.
  - B: Nie commitować jeszcze, najpierw poprawić wiadomość, listę plików albo kod według uwag właściciela.
  - Rekomendacja: opcja A, bo poprawki są sprawdzone testami, przeglądem i w panelu. Commit jest lokalny, więc da się go poprawić przed wypchnięciem. Przegrywa, gdy właściciel chce najpierw sam przeczytać kod albo brzmienia ADR 0003.
- **Odpowiedź**: „zacommituj lokalnie na main” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P50 — Commit końcowych dokumentów zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref): cały kod jest zacommitowany lokalnie na `main` (ostatni commit e87ca5b). Zostały cztery pliki z zapisem zmiany w `context/changes/parameter-registry/`: `orkiestrator.md` i `pytania.md` (stan końcowy), `reviews/pre-mr.md` (samoprzegląd pominięty, bo praca idzie wprost na `main`) i `change.md` (status zmiany: wdrożona i przejrzana). Bez tego commita archiwizacja się zatrzyma. Czy zacommitować je lokalnie z wiadomością niżej?
  Wiadomość:
  `docs(parameter-registry): Record the skipped self-review and the final state`
  (pusta linia)
  `- reviews: skipped self-review with its reason, for the last commit`
  `- change.md: the change is implemented and reviewed`
  `- orkiestrator.md, pytania.md: final state and the last owner decisions`
- **Opcje**:
  - A: Zacommitować te cztery pliki, bez push. Potem właściciel dostaje komendę push na `origin/main` z całą zmianą.
  - B: Nie commitować. Kod można wypchnąć od razu, ale przed archiwizacją zmiany i tak potrzebny jest ten commit.
  - Rekomendacja: opcja A, bo jeden push obejmie wtedy całą zmianę, a commit nie dotyka kodu. Przegrywa, gdy właściciel chce jeszcze coś dołożyć do tej zmiany.
- **Odpowiedź**: „Zacommituj dokumenty” (opcja A)
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: —

### P51 — Gotowe do wystawienia: parameter-registry

- **Status**: czeka
- **Krok**: gotowe
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Werdykt push: TAK dla repo `/Users/artkoz8/Projects/HA/termostat`, gałąź `main`. Zmiana `parameter-registry` (ustawienia pracy regulatora dla domu i stref) jest zacommitowana w całości: osiem commitów kodu i dokumentów (od 9fb907e do e87ca5b) i końcowy commit dokumentów. Na `origin/main` nie ma commitów, których brakuje lokalnie, według stanu pobranego 2026-12-23 08:40. Bramki: pominięte (repo nie ma pliku pre-push). Samoprzegląd pominięty: praca wprost na gałęzi docelowej main. Komenda dla właściciela: `git push origin main:main`. Czy zmiana jest wypchnięta?
- **Opcje**:
  - A: Wypchnięte. Koniec pracy orkiestratora. Następny krok właściciela to archiwizacja: `/10x:11x-archive parameter-registry`.
  - B: Zmiana w kodzie. Właściciel mówi, co poprawić, a orkiestrator wraca do kroków. Pliki zależą od poprawki.
  - Rekomendacja: opcja A, bo wszystkie fazy są zrobione, sprawdzone testami i w panelu testowego HA. Po wypchnięciu historia trafia do zdalnego repo i zmienia się ją tylko nowym commitem. Przegrywa, gdy właściciel chce najpierw sam przeczytać kod.
- **Odpowiedź**: —
- **Data**: 2026-12-24 zadano
- **Zapisano w**: —
