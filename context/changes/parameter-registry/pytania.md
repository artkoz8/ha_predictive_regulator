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
