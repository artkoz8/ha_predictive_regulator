# Podmienialne źródła wejść — plan implementacji

## Overview

Change type: feature

Administrator ustawia dla podłogi, nasłonecznienia, temperatury zewnętrznej i temperatury wody w obiegu uporządkowaną listę źródeł. Regulator w każdym cyklu bierze pierwsze źródło ze świeżą i dobrą wartością, zapisuje zmianę źródła i zgłasza w Naprawach czujnik, który milczy albo ma baterię poniżej 5%. Odpowiada kawałkowi S-03 w `context/foundation/roadmap.md`, wymagania PRD FR-007 i FR-008.

## Current State Analysis

`R/` oznacza `custom_components/predictive_regulator/`, a `ha:` kod Home Assistant 2026.12.2 w obrazie `termostat/ha-test:2026.12.2`.

- List źródeł, typu wejścia i odczytu stanów nie ma. Cykl tylko liczy przebiegi (`R/__init__.py:316-319`).
- Urządzenie regulatora to przełącznik zaworu, czujnik temperatury albo wilgotności, a rodzaj dopuszcza jedną klasę encji (`R/models.py:79`, `R/installation.py:111-129`).
- Czujnik należy najwyżej do jednego pomieszczenia (`R/installation.py:303-328`). Czujnik spoza pomieszczeń nie trafia do żadnej strefy.
- Zapis strefy i obiegu nadpisuje całe dane pozycji (`R/installation.py:195-197`, `R/config_flow.py:668`). Nastawa nadpisuje całe opcje wpisu, w formularzu i w akcji (`R/installation.py:166-168`, `R/config_flow.py:387`, `R/__init__.py:205`).
- Zmiana opcji i podwpisu przeładowuje wpis, a zapis rejestru parametrów nie (ADR 0002 punkt 7, ADR 0003 punkt 9).
- Wyładowanie wpisu usuwa zgłoszenia pozycji i parametrów, więc wybór „Ignoruj” kończy się przy każdej zmianie konfiguracji (`R/__init__.py:305-311`).

Fakty z obrazu Home Assistant 2026.12.2:

- Powtórzona ta sama liczba z MQTT nie przesuwa żadnego czasu stanu, a restart daje starej liczbie nowy czas (`research.md`, punkt 1).
- Encje jednego urządzenia daje `ha:helpers/entity_registry.py:2797`. Urządzenie potomne ma `parent_device_id`, a jego lista encji nie zawiera encji rodzica (`ha:helpers/device_registry.py:911-914`).
- Zgłoszenie powiązane z wpisem i podwpisem Home Assistant sam usuwa razem z nimi i ukrywa przy wyłączonym wpisie (`ha:config_entries.py:2449, 2891`, `ha:helpers/issue_registry.py`, metody `async_clear_config_subentry` i `async_is_hidden`).
- Po restarcie zgłoszenie nietrwałe zostaje w rejestrze jako nieaktywne, z wyborem „Ignoruj”, a ponowne utworzenie je przywraca (`ha:helpers/issue_registry.py`, metody `_async_load` i `async_get_or_create`).
- Stan `hass.is_running` jest prawdziwy już w trakcie startu, pełny start to `CoreState.running` (`ha:core.py:431-516`).

## Desired End State

### Business criteria (from the analysis)

Z `context/changes/input-sources/analysis.md`, z tamtejszą numeracją i brzmieniem. „Confirmed” to wymaganie, „derived” wynika z dokumentów i nie ma osobnego potwierdzenia właściciela.

- K1 — Lista źródeł: Gdy administrator otwiera konfigurację wejścia logicznego, wtedy może ustawić uporządkowaną listę jego źródeł i zmienić ją bez zmian w kodzie. — confirmed
- K2 — Wybór źródła: Gdy wejście ma kilka źródeł, wtedy regulator bierze pierwsze z listy, które ma aktualną wartość o wystarczającej jakości. — confirmed
- K3 — Zawartość wejścia: Gdy regulator podaje wejście, wtedy zawsze są w nim wartość, jakość, czas odczytu i rodzaj źródła. — confirmed
- K4 — Świeżość z czasu raportu: Gdy czujnik kolejny raz zgłasza tę samą wartość, wtedy odczyt liczy się jako świeży od tego zgłoszenia. — confirmed
- K5 — Zdarzenie zmiany źródła: Gdy wejście zaczyna brać wartość z innego źródła, wtedy regulator zapisuje zmianę źródła jako zdarzenie, żeby skok wartości dało się później odróżnić od zmiany w domu. — confirmed
- K6 — Blokada tylko z pomiaru: Gdy wartość jest wirtualna, wtedy nigdy nie trafia do blokady. Poza blokadą logika sterowania nie rozpoznaje źródła. — confirmed
- K7 — Cztery wejścia, czynnik osobno w obiegu: Gdy dom ma kilka obiegów, wtedy każdy ma własne wejście temperatury czynnika z własną listą. Listy mają też podłoga, nasłonecznienie i temperatura zewnętrzna; ile ich jest w domu, mówi K24. Nasłonecznienie jest jedno dla całego domu, z jedną listą. — confirmed
- K8 — Progi są ustawialne: Gdy domyślny limit ciszy albo próg jakości nie pasuje do domu, wtedy administrator może go zmienić. Progu baterii 5% to nie obejmuje (założenie Z1). — confirmed
- K9 — Nic w Home Assistant: Gdy regulator wybiera źródło, wtedy nie tworzy encji i nie wystawia wartości wejścia, jakości ani źródła jako stanów Home Assistant. Zgłoszenia w Naprawach (K11, K15, K22) nie są stanami. — confirmed
- K10 — Brak źródła nie zatrzymuje pracy: Gdy żadne źródło nie ma dobrej wartości albo lista jest pusta, wtedy wejście mówi wprost „brak wartości” i nie podaje starej liczby, a regulator działa dalej. — confirmed
- K11 — Zepsute źródło: Gdy źródło wskazuje usuniętą albo wyłączoną encję, wtedy regulator je pomija, bierze następne, a administrator widzi zgłoszenie w Naprawach. — confirmed
- K12 — Usunięcie obiegu: Gdy administrator usuwa obieg, wtedy znika też lista źródeł temperatury czynnika tego obiegu. — derived, not yet confirmed
- K13 — Powrót od razu: Gdy lepsze źródło znów podaje poprawny odczyt albo jego jakość znów wystarcza, wtedy regulator wraca do niego sam w najbliższym cyklu, bez okresu próbnego. — confirmed
- K14 — Limit ciszy: Gdy czujnik nie odezwał się dłużej niż 2 godziny, wtedy jego odczyt jest nieważny i regulator bierze następne źródło. Dwie godziny to wartość domyślna, którą administrator może zmienić. Serwisu pogody ten limit nie dotyczy. — confirmed
- K15 — Alarm baterii: Gdy bateria czujnika używanego jako źródło ma mniej niż 5% naładowania, wtedy administrator widzi zgłoszenie w Naprawach. Po wymianie baterii zgłoszenie znika. Dokładnie 5% nie daje alarmu. — confirmed
- K16 — Których czujników dotyczy alarm: Gdy czujnik stoi na dowolnej liście źródeł, także jako rezerwa, albo jest czujnikiem temperatury lub wilgotności strefy, wtedy regulator pilnuje jego baterii. — confirmed
- K17 — Alarm nie miga: Gdy odczyt baterii waha się wokół 5%, wtedy zgłoszenie zostaje, dopóki poziom nie wzrośnie wyraźnie, jak po wymianie. — confirmed
- K18 — Brak odczytu baterii: Gdy czujnik nie ma odczytu baterii albo odczyt jest chwilowo niedostępny, wtedy regulator nie tworzy alarmu, nie usuwa istniejącego i normalnie używa czujnika. — confirmed
- K19 — Słaba bateria nie wyłącza czujnika: Gdy bateria ma mniej niż 5%, a czujnik nadal się odzywa, wtedy regulator dalej z niego korzysta. O odrzuceniu decyduje cisza (K14). — confirmed
- K20 — Czujniki strefy bez listy: Gdy strefa ma czujniki temperatury albo wilgotności, wtedy podlegają limitowi ciszy, zgłoszeniu o ciszy i alarmowi baterii, ale nie mają listy źródeł. Kilka czujników temperatury łączy średnia albo mediana w S-04. — derived, not yet confirmed
- K21 — Próg jakości: Gdy administrator ustawi próg jakości dla wielkości, wtedy źródło o niższej jakości odpada i regulator bierze następne. Domyślnie próg jest wyłączony i żadne źródło nie odpada za jakość. — confirmed
- K22 — Zgłoszenie o ciszy: Gdy czujnik milczy dłużej niż limit ciszy, wtedy administrator widzi w Naprawach zgłoszenie z nazwą tego czujnika. Dotyczy to też czujników temperatury i wilgotności strefy (założenie Z2). Zgłoszenie znika, gdy czujnik się odezwie. — confirmed
- K23 — Cisza rezerwy: Gdy milczy czujnik rezerwowy, z którego regulator teraz nie korzysta, wtedy zgłoszenie też się pojawia. — derived, not yet confirmed
- K24 — Poziom wejścia: Gdy dom ma kilka stref, wtedy każda ma własne wejście temperatury podłogi z własną listą, a nasłonecznienie i temperatura zewnętrzna są po jednym dla domu. — derived, not yet confirmed
- K26 — Brak liczby: Gdy czujnik podaje stan bez poprawnej liczby, np. „niedostępny”, wtedy źródło odpada od razu, bez czekania na limit ciszy. — confirmed
- K25 — Usunięcie czujnika: Gdy administrator usunie czujnik z konfiguracji regulatora, wtedy znikają też zgłoszenia o jego baterii i ciszy. — derived, not yet confirmed

Decyzje zapisane po analizie, które zmieniają czytanie kryteriów (`pytania.md`):

- K4, K14 i K22: czujnik „odezwał się”, gdy przyszedł dowolny odczyt z tego samego urządzenia Home Assistant, na przykład wilgotność [operator 2026-12-25, P9].
- K8 i K14: limit ciszy jest jeden dla całego domu [operator 2026-12-25, P10].
- K16: „wszystkie czujniki z konfiguracji regulatora” obejmuje także czujnik nieużyty w żadnym pomieszczeniu ani na liście [operator 2026-12-25, P7].
- K4 i K14: „to samo urządzenie” to własne urządzenie czujnika. Odczyt z urządzenia nadrzędnego nie jest znakiem życia [operator 2026-12-25, P13].
- K22: zgłoszenie znika dopiero po poprawnym, świeżym odczycie. Samo przejście milczącego czujnika na „niedostępny” go nie usuwa [operator 2026-12-25, P12].
- K6: encja czujnika liczy się jako pomiar także wtedy, gdy Home Assistant ją wylicza (pomocnik, serwis pogody), bo nie da się tego odróżnić. Pilnuje tego administrator [operator 2026-12-25, P14].
- K3: czas odczytu to ostatni odczyt z własnego urządzenia czujnika, ten sam, po którym oceniana jest świeżość [operator 2026-12-25, P15].
- K18: brak odczytu dowolnej z kilku encji baterii też nie usuwa trwającego alarmu [operator 2026-12-25, P15].

### Technical criteria (added by this plan)

- `inputs.py` nie importuje `homeassistant`, nie rzuca wyjątku na żadnych danych i nie ma `Any` na wejściu ani na wyjściu.
- `cast(` występuje w `custom_components/` tylko w `schema.py`. Kod nie dodaje `# type: ignore`.
- Wpis utworzony przed zmianą działa bez migracji: brak klucza listy to pusta lista, a `ENTRY_MINOR_VERSION` zostaje 2.
- Wynik oceny w `runtime_data` rozróżnia wybraną wartość i pomiar, więc S-04 nie musi znać list.
- ruff, mypy strict, pytest i hassfest przechodzą w kontenerach.

### Key Discoveries:

- Zapis nastawy kasuje dziś wszystkie inne opcje wpisu, więc listy domu przepadłyby przy pierwszej zmianie nastawy (`R/installation.py:166-168`).
- Home Assistant sam usuwa zgłoszenie powiązane z podwpisem i ukrywa je przy wyłączonym wpisie (`ha:config_entries.py:2449, 2891`).
- Tworzenie zgłoszenia powiązanego z podwpisem, którego już nie ma, rzuca wyjątek (`ha:helpers/issue_registry.py`, metoda `async_get_or_create`).
- Odczyty całego urządzenia w domu właściciela miały najdłuższą przerwę 35 minut, wobec limitu 120 (`pytania.md` P9).

## Mapa zmiany

> Zbudowana przez agenta `plan-mapa` (2026-12-25). Bez listy plików gałęzi: praca idzie wprost na gałęzi docelowej `main`, a diff jest pusty. `R/` to `custom_components/predictive_regulator/`, `T/` to `tests/`. `ha:` to kod Home Assistant w obrazie `termostat/ha-test:2026.12.2`; odwołania do niego sprawdziła sesja planu, agent go nie widział. Pliku lekcji nie ma (Glob `context/**/lessons.md`: brak). Tylko tabele i punkty, bez pól wyboru: stan pracy jest w `## Progress`.

### Reguły
| ID | Reguła | Zakres | Źródło | Miejsca, które jej pilnują | Klasy danych testowych | Faza | Największa wartość pośrednia | Odczyt z kilku źródeł | Dowód przesłanki | Testy miejsc |
|---|---|---|---|---|---|---|---|---|---|---|
| N1 | Uporządkowana lista źródeł: podłoga w każdej strefie, woda w każdym obiegu, nasłonecznienie i temperatura zewnętrzna po jednej w domu | wprowadzana | K1, K7, K24 | nowe: dane strefy i obiegu, opcje wpisu, formularze, `R/installation.py:614-701` (model) | dwa obiegi i dwie strefy z różnymi listami; kolejność listy odwrotna do kolejności dodania czujników; pusta lista; dane sprzed zmiany bez klucza listy | 3 | — | — | `R/installation.py:195-197` i `R/config_flow.py:668-669`: strefa trzyma tylko obieg, obieg nic | model → `tests/test_installation_model.py` · jednostkowy · faza 3; formularze strefy i obiegu → `tests/test_subentry_flows.py` · integracyjny · faza 3; opcje domu → `tests/test_options_flow.py` · integracyjny · faza 3 |
| N2 | Wejście bierze pierwsze świeże i dostatecznie dobre źródło, wraca do lepszego w najbliższym cyklu, a bez źródła mówi „brak wartości” bez starej liczby | wprowadzana | K2, K10, K13 | nowe: `R/inputs.py`, ocena w `R/__init__.py:316-319` | pierwsze nieświeże, drugie świeże; pierwsze wraca po jednym odczycie; wszystkie złe po wcześniejszej dobrej wartości; pusta lista; martwa pozycja na pierwszym miejscu | 2, 4 | — | tak | Grep `hass.states`, `states.get`, `last_reported` w `custom_components`: brak trafień | wybór → `tests/test_inputs.py` · jednostkowy · faza 2; ocena w cyklu → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N3 | Wejście zawsze ma wartość, jakość, czas odczytu i rodzaj źródła | wprowadzana | K3, ADR 0001 pkt 2, decyzja [operator 2026-12-25, pytania.md P15] | nowe: typ w `R/inputs.py` | „brak wartości” (co stoi w pozostałych polach); czas raportu różny od czasu oceny; czujnik żywy dzięki wilgotności, a sama temperatura starsza niż limit (czasem odczytu jest odczyt wilgotności) | 2, 4 | — | tak | Grep jak w N2: brak typu odczytu | typ odczytu → `tests/test_inputs.py` · jednostkowy · faza 2; wynik w `runtime_data` → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N4 | Czujnik żyje, gdy w limicie ciszy przyszedł dowolny odczyt z jego własnego urządzenia i tego samego wpisu integracji; cisza dłuższa niż limit unieważnia odczyt | wprowadzana | K4, K14, decyzje [operator 2026-12-25, pytania.md P9 i P13] | nowe: `R/inputs.py`, odczyt stanów i rejestrów w `R/schema.py:344-360` (wzorzec) | wiek równo 2 h i 2 h 1 s; ta sama liczba (stary czas zmiany, nowy raport); stara temperatura i świeża wilgotność; świeża tylko encja innego wpisu integracji (nie liczy się); rodzeństwo „niedostępne” z nowym czasem; świeży odczyt tylko na urządzeniu nadrzędnym (nie liczy się, czujnik milczy); encja bez urządzenia | 2, 4 | najpóźniejszy czas z encji jednego urządzenia, typ datetime | tak | Grep `device_registry`, `async_entries_for_device` w `custom_components`: brak trafień; zachowanie czasów: `research.md` punkt 1, próby w kontenerze | ocena wieku → `tests/test_inputs.py` · jednostkowy · faza 2; odczyt urządzenia → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N5 | Stan bez poprawnej liczby w znanej jednostce i w granicach fizycznych odpada od razu; nasłonecznienie tylko w W/m² | wprowadzana | K26, decyzja [operator 2026-12-24, pytania.md P3] | nowe: `R/inputs.py`; wzorzec liczby `R/parameters.py:135-149` | „unavailable”, „unknown”, „nan”, „inf”, brak stanu; 77 °F i 298,15 K; brak jednostki; −127; 0 W/m² (poprawne); wartość równo na granicy; nasłonecznienie w innej jednostce niż W/m² | 2, 4 | — | — | Grep `TemperatureConverter`, `unit_of_measurement`, `illuminance`, `irradiance` w `custom_components`: tylko formularze liczb (`R/schema.py:87, 123`, `R/services.yaml:11`) | poprawna liczba i granice → `tests/test_inputs.py` · jednostkowy · faza 2; jednostki ze stanu → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N6 | Źródło o jakości poniżej progu swojej wielkości odpada; próg domyślnie wyłączony | wprowadzana | K21, K8 | nowe: `R/inputs.py`, katalog `R/parameters.py:152-360` | próg 0 przepuszcza jakość 0; jakość równa progowi przechodzi; próg 1 nie odrzuca czujnika; próg podłogi nie działa na wodę; źródło o niskiej jakości zbudowane w teście czystego modułu | 2, 4 | — | — | `R/parameters.py:152-360`: w katalogu nie ma parametru jakości | reguła progu → `tests/test_inputs.py` · jednostkowy · faza 2; próg z rejestru → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N7 | Limit ciszy (15 min do 48 h, krok 5 min) i cztery progi są ustawialne dla domu, bez przeładowania; grupa nie pojawia się w strefie | wprowadzana | K8, ADR 0003 pkt 2 i 9, decyzja [operator 2026-12-25, pytania.md P10] | `R/parameters.py:30-37, 232-241`, `R/config_flow.py:415, 470`, `T/test_package.py:253-298`, `T/test_parameters.py:268` | 15 i 2880 min przyjęte, 10 i 17 min odrzucone; zmiana działa w następnym cyklu; menu strefy bez nowej grupy | 4 | — | — | `R/config_flow.py:415, 470`: oba menu biorą każdą grupę z `ParameterGroup` | katalog → `tests/test_parameters.py` · jednostkowy · faza 4; formularz domu i menu strefy → `tests/test_parameter_flow.py` · integracyjny · faza 4; teksty → `tests/test_package.py` · jednostkowy · faza 4 |
| N8 | Każda zmiana źródła, także na „brak wartości”, jest zapisywana; po restarcie tylko przy różnicy | wprowadzana | K5, ADR 0001 pkt 6, decyzja [operator 2026-12-25, pytania.md P15] | nowe: osobny `Store`; wzorzec limitu `R/registry.py:64, 666` | A do B i z powrotem; do „brak” i z „brak”; dwa cykle bez zmiany; restart z tym samym i z innym źródłem; pierwszy start z pustymi listami; strefa chwilowo bez obiegu wraca z tym samym źródłem (bez wpisu); wpis 1001 | 4 | licznik obcięty do 1000; czujnik milczący co 2,5 h daje około 19 zmian na dobę, więc jedno takie wejście zapełnia historię w około 52 dni | tak | Grep `Store(` w `custom_components`: tylko `R/schema.py:434` (parametry) | reguła zmiany → `tests/test_source_history.py` · jednostkowy · faza 4; plik i restart → `tests/test_source_history.py` · integracyjny · faza 4 |
| N9 | Obok wybranej wartości wejście podaje pierwszy świeży pomiar; pomiarem jest tylko źródło rodzaju „czujnik”, także gdy jego encję wylicza Home Assistant; próg jakości go nie dotyczy | wprowadzana | K6, ADR 0001 pkt 5, decyzja [operator 2026-12-25, pytania.md P14] | nowe: `R/inputs.py` | wirtualne nad świeżym czujnikiem; pomiar poniżej progu nadal w polu pomiaru; tylko wirtualne (pomiar pusty); opis pola encji jest w obu krokach formularza czujnika | 2, 3, 4 | — | — | `R/models.py:79-84`: brak rodzajów źródeł, więc przypadki wirtualne tylko w teście czystego modułu | wybór pomiaru → `tests/test_inputs.py` · jednostkowy · faza 2; opis pola encji w kroku dodania i zmiany czujnika → `tests/test_package.py` · jednostkowy · faza 3; wynik w `runtime_data` → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N10 | Wybór źródła nie tworzy encji ani stanów | wprowadzana | K9, ADR 0002 | `T/test_subentry_flows.py:2550-2582`, `T/test_init.py:271-291`, `T/test_repairs.py:283-288` | instalacja z listami i stanami, po zmianie źródła i zgłoszeniach: ten sam zbiór stanów i encji | 4, 5 | — | — | `T/test_init.py:291`: test istnieje dla cyklu bez źródeł | cykl z listami → `tests/test_input_cycle.py` · integracyjny · faza 4; cykl ze zgłoszeniami → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N11 | Źródło z usuniętą albo wyłączoną encją jest pomijane, a administrator widzi zgłoszenie | wprowadzana | K11, ADR 0002 pkt 6 | `R/installation.py:233-237`, `R/issues.py:103-129`, `R/models.py:116-146`, nowe: `R/inputs.py` i odwołania z list | encja usunięta przed i po przeładowaniu; wyłączona; zła klasa; czujnik regulatora usunięty, a nadal na liście; martwa pozycja w liście domu | 3, 4, 5 | — | — | `R/__init__.py:295-299`: model widzi zmianę rejestru dopiero po przeładowaniu | martwa pozycja w modelu i jej zgłoszenie → `tests/test_repairs.py` · integracyjny · faza 3; pominięcie w cyklu → `tests/test_input_cycle.py` · integracyjny · faza 4; encja usunięta w trakcie → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N12 | Usunięcie obiegu usuwa listę źródeł jego wody | wprowadzana | K12 | dane podwpisu obiegu (znikają z podwpisem), `R/installation.py:653-664` | usunięty obieg ze strefami: brak wejścia wody, strefy wykluczone, ich listy podłogi nieoceniane, czujniki nadal pilnowane | 3 | — | — | `R/installation.py:639-643`: obiegi modelu powstają z podwpisów | model → `tests/test_installation_model.py` · jednostkowy · faza 3; usunięcie obiegu → `tests/test_subentry_flows.py` · integracyjny · faza 3 |
| N13 | Bateria poniżej 5% daje zgłoszenie, a czujnik nadal jest używany; stan „słaba” liczy się bez procentów | wprowadzana | K15, K19, decyzja [operator 2026-12-24, pytania.md P2] | nowe: `R/inputs.py`, `R/issues.py` | 5 i 4,9; 0; alarm przy świeżym czujniku; samo „słaba”; 50% i „słaba”; dwie encje 3% i 90% (alarm); bateria na urządzeniu nadrzędnym | 2, 5 | minimum z encji baterii urządzenia, float 0 do 100 | tak | Grep `battery` przez `async_entries_for_device`: brak odczytu rejestru urządzeń w `custom_components` | reguła → `tests/test_inputs.py` · jednostkowy · faza 2; zgłoszenie → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N14 | Zgłoszenie baterii znika dopiero, gdy wszystkie włączone encje baterii mają odczyt, a najniższy poziom to co najmniej 20% (bez encji z procentami: stan „w porządku”) | wprowadzana | K17, decyzja [operator 2026-12-25, pytania.md P7] | nowe: istnienie zgłoszenia jako pamięć alarmu w `R/issues.py` | z zgłoszeniem 19,9 zostaje, 20 znika; z zgłoszeniem i samym stanem tak/nie „w porządku” znika; z zgłoszeniem, druga encja 90%, a niema encja zostaje wyłączona: znika; bez zgłoszenia 6 nie tworzy; restart przy 6% ze zgłoszeniem nieaktywnym: znów widoczne; zignorowane 4, 6, 4 nadal zignorowane | 2, 5 | — | tak | `R/issues.py:116-127`: zgłoszenia są nietrwałe; po restarcie wpis zostaje w rejestrze jako nieaktywny i ponowne utworzenie go przywraca: `ha:helpers/issue_registry.py`, metody `_async_load` i `async_get_or_create` | reguła → `tests/test_inputs.py` · jednostkowy · faza 2; pamięć w zgłoszeniu → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N15 | Encja baterii bez odczytu sama nie tworzy zgłoszenia, nie pozwala usunąć trwającego i nie wyłącza czujnika; o powstaniu alarmu decydują encje, które mają odczyt | wprowadzana | K18, decyzja [operator 2026-12-25, pytania.md P15] | nowe: `R/inputs.py`, `R/issues.py` | brak encji; „unavailable”, „abc”, 101, −1; przy istniejącym zgłoszeniu także po restarcie; bez alarmu, 3% i druga encja niedostępna (alarm powstaje); bez alarmu, procenty niedostępne i stan „słaba” (alarm powstaje); bez alarmu, 90% i druga niedostępna (brak alarmu); trwa alarm, encja z 3% staje się niedostępna, a druga pokazuje 90% (alarm zostaje); trwa alarm, encja z procentami jest niedostępna, a stan tak/nie mówi „w porządku” (alarm zostaje); urządzenie straciło wszystkie encje baterii: zgłoszenie znika; trwa alarm przy 10%, a ocena czujnika rzuca wyjątek (alarm zostaje) | 2, 5 | — | tak | nowe (planowane) | reguła → `tests/test_inputs.py` · jednostkowy · faza 2; zgłoszenie → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N16 | Ciszy i baterii regulator pilnuje dla każdego swojego czujnika, także rezerwowego, strefowego i bez roli; przełącznika nie | wprowadzana | K16, K20, K23, decyzja [operator 2026-12-25, pytania.md P7] | nowe: ocena w cyklu; lista czujników z `R/installation.py:666-683` i podwpisów | nieużywana rezerwa; sama wilgotność strefy; strefa bez zaworu i strefa wykluczona; czujnik bez roli; czujnik nasłonecznienia; milczący przełącznik | 4, 5 | — | — | `R/installation.py:668-673`: model nie zawiera urządzeń wykluczonych | lista ocenianych czujników → `tests/test_input_cycle.py` · integracyjny · faza 4; zgłoszenia → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N17 | Czujnik, który milczy albo nie daje poprawnej liczby dłużej niż limit, ma zgłoszenie ze swoją nazwą. Zgłoszenie zostaje do poprawnego, świeżego odczytu. Czas bez poprawnej liczby biegnie od pierwszej oceny, która to zastała. Czujnik, którego encji nie ma w rejestrze albo jest wyłączona, ma zgłoszenie w najbliższym cyklu | wprowadzana | K22, K14, decyzje [operator 2026-12-25, pytania.md P9 i P12] | nowe: `R/inputs.py`, `R/input_monitor.py` (od kiedy brak liczby), `R/issues.py`; wzorzec nazwy `R/issues.py:63-65` | 2 h i 2 h 1 s; powrót; „niedostępny” od 1 minuty i ponad limit; trwające zgłoszenie i „niedostępny” od 1 minuty (zostaje); trwające zgłoszenie i świeży stan bez poprawnej liczby (zostaje); −127, potem −126 ponad limit (zgłoszenie); „niedostępny”, „nieznany”, „niedostępny” ponad limit (zgłoszenie); poprawna liczba w środku zeruje odliczanie; brak stanu; pusta nazwa; dwa czujniki jednego urządzenia; podwpis usunięty między przeładowaniami | 2, 4, 5 | — | tak | `R/issues.py:103-143`: dziś tylko zgłoszenia pozycji i parametrów | reguła zgłoszenia → `tests/test_inputs.py` · jednostkowy · faza 2; od kiedy brak liczby → `tests/test_input_cycle.py` · integracyjny · faza 4; zgłoszenie → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N18 | Usunięcie czujnika z regulatora usuwa zgłoszenia o jego ciszy i baterii | wprowadzana | K25 | nowe: powiązanie zgłoszenia z podwpisem; wzorzec porządków `R/issues.py:132-143` | czujnik z oboma zgłoszeniami, jedno zignorowane; drugi czujnik tego samego urządzenia zachowuje swoje; usunięcie wpisu | 5 | — | — | HA usuwa zgłoszenia powiązane z wpisem i podwpisem: `ha:config_entries.py:2449, 2891` | zgłoszenie → `tests/test_sensor_issues.py` · integracyjny · faza 5 |
| N19 | Odmowa: czujnik ma jedną rolę, pomieszczenie albo listy jednej wielkości; pomieszczenie nie przyjmuje czujnika nasłonecznienia | wprowadzana | wzorzec `R/installation.py:303-328` | `R/installation.py:303-328, 488-556`, `R/config_flow.py:827-838`, nowe: formularze list i model | z pomieszczenia na listę i odwrotnie; podłoga i woda; ta sama wielkość w dwóch strefach przyjęta; ponowny zapis edytowanej listy; pomieszczenie usuniętej strefy; zapisane dane z dwiema rolami | 3 | — | — | Grep `room_device_reason`: tylko pomieszczenia (`R/installation.py:523`, `R/config_flow.py:835`) | model → `tests/test_installation_model.py` · jednostkowy · faza 3; formularze → `tests/test_subentry_flows.py` · integracyjny · faza 3, `tests/test_options_flow.py` · integracyjny · faza 3 |
| N20 | Odmowa: lista przyjmuje tylko istniejące czujniki właściwego rodzaju, bez powtórzeń; czujnik nasłonecznienia to nowy rodzaj, tylko z klasą `irradiance` | wprowadzana | K1, wzorzec `R/installation.py:239-243` | `R/installation.py:111-129, 212-246`, `R/models.py:79-84`, `R/schema.py:247-273`, `T/test_package.py:533-538` | przełącznik i wilgotność na liście temperatury; to samo dwa razy; klasa `irradiance` przyjęta, `illuminance` (luksy) odrzucona; klasa tylko oryginalna; instalacja bez czujników (formularz strefy nadal zapisuje) | 3 | — | — | `R/installation.py:113-118`: wymaganie dopuszcza jedną klasę encji | model → `tests/test_installation_model.py` · jednostkowy · faza 3; formularze → `tests/test_subentry_flows.py` · integracyjny · faza 3; teksty → `tests/test_package.py` · jednostkowy · faza 3 |
| N21 | Warunek: wejścia i zgłoszenia są oceniane dopiero po pełnym starcie HA | wprowadzana | ADR 0002, wariant o stanach przy starcie (wiersz 57) | nowe: `R/__init__.py:316-337` | cykl w trakcie startu HA: zero zgłoszeń i zapisów historii; pierwszy cykl po pełnym starcie ocenia; przeładowanie przy działającym HA: ocena w następnym cyklu, nie wcześniej | 4 | — | — | Grep `async_at_started`, `CoreState`, `is_running` w `custom_components`: brak trafień | cykl → `tests/test_input_cycle.py` · integracyjny · faza 4 |
| N22 | Zapis nastawy zachowuje pozostałe opcje wpisu, a zapis list zachowuje nastawę | zmieniana | K1, wzorzec `R/__init__.py:269-276`, decyzja [operator 2026-12-25, pytania.md P15] | `R/installation.py:166-168`, `R/__init__.py:205-206`, `R/config_flow.py:387`, `T/test_parameter_flow.py:442` | akcja i formularz nastawy przy zapisanych listach domu; pozostały klucz offsetu (zostaje, akcja go nie czyta); akcja w trakcie otwartego formularza listy; uszkodzona nastawa obok list | 3 | — | — | Grep `settings_options`: zapis w `R/__init__.py:205` i `R/config_flow.py:387`, podpowiedź `R/config_flow.py:401` | akcja → `tests/test_services.py` · integracyjny · faza 3; formularz → `tests/test_options_flow.py` · integracyjny · faza 3 |
| N23 | Zapis formularza strefy albo obiegu nie gubi listy, a wyczyszczona lista jest pusta | zmieniana | K1, wzorzec `R/config_flow.py:814-825, 859-860, 878-883` | `R/installation.py:195-197`, `R/config_flow.py:668-669, 709-710`, `R/schema.py:588-611` | sama zmiana nazwy; zmiana obiegu strefy; usunięcie wszystkich pozycji (panel nie wysyła klucza); wyłączony czujnik zostaje na liście; usunięty daje błąd przy otwarciu | 3 | — | — | Grep `update_subentry`: zapis z formularzy tylko przez `R/config_flow.py:640`, który zastępuje całe dane | formularze → `tests/test_subentry_flows.py` · integracyjny · faza 3 |
| N24 | Zgłoszenia ciszy i baterii przetrwają przeładowanie razem z „Ignoruj” | wprowadzana | ADR 0003 pkt 14 (wybór przetrwa restart), K17, decyzja [operator 2026-12-25, pytania.md P12] | nowe: własny przedrostek w `R/const.py:29-46`; `R/__init__.py:305-311`, `R/issues.py:132-143`, `T/test_repairs.py:885-901, 940-955` | zignoruj i przeładuj; przeładuj, gdy czujnik ze zgłoszeniem o ciszy nie ma poprawnej liczby (zostaje, z „Ignoruj”); zgłoszenia pozycji nadal znikają przy wyładowaniu; przedrostek nie zaczyna się od `item_` ani `parameter_` | 5 | — | — | `R/__init__.py:306-307`: usuwane są tylko dwa przedrostki | zgłoszenie → `tests/test_sensor_issues.py` · integracyjny · faza 5; zgłoszenia pozycji i parametrów → `tests/test_repairs.py` · integracyjny · faza 5 |
| N25 | Uszkodzone dane list i pliku historii nie zatrzymują startu | wprowadzana | ADR 0002 pkt 5 i 6, ADR 0003 pkt 14 | `R/installation.py:1-6, 614-626`, `R/parameter_store.py:390-463` (wzorzec), nowe: odczyt historii | lista niebędąca listą; nieznany rodzaj źródła; pozycja bez identyfikatora; plik historii o złej budowie i z nowszej wersji; błąd dysku | 3, 4 | — | — | Grep `Store(`: jedyny dziś wzorzec odczytu to rejestr parametrów | listy → `tests/test_installation_model.py` · jednostkowy · faza 3; plik historii → `tests/test_source_history.py` · integracyjny · faza 4 |
| N26 | Zapis historii kończy się przed przeładowaniem, a usunięcie wpisu usuwa plik | wprowadzana | wzorzec `R/__init__.py:340-344, 354-362` | nowe: `R/__init__.py:340-362` | zmiana źródła i natychmiastowe przeładowanie; usunięcie wpisu z oczekującym zapisem (plik nie wraca) | 4 | — | — | usunięcie wpisu tworzy nowy obiekt `Store` (`R/__init__.py:344`), który nie czeka na zapis poprzedniego, więc chroni oczekiwanie na zapisy przy wyładowaniu: `R/__init__.py:354-362` | plik historii → `tests/test_source_history.py` · integracyjny · faza 4 |

### Operacje, które zmieniają dane reguł
| ID | Operacja | Zakres | Gdzie | Dotyczy | Przelicza | Rozstrzygnięcie | Warunek wyzwolenia wobec rodzeństwa | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|
| M1 | usunięcie czujnika z regulatora (podwpis) | zastana | HA, potem `R/__init__.py:314, 347-351` | N11, N18, N8 | tak | faza 3: pozycja listy znika z modelu ze zgłoszeniem przy liście; faza 5: zgłoszenia czujnika usuwa HA razem z podwpisem; faza 4: pierwszy cykl zapisuje zmianę źródła | zgłoszenia pozycji: porządki po zbiorze zgłoszonych (`R/issues.py:129`); nowe: usuwane przez HA z podwpisem | Grep `async_remove_subentry` w `custom_components`: brak, integracja nie przechwytuje usunięcia |
| M2 | usunięcie strefy | zastana | HA; `R/__init__.py:288` (porządki parametrów) | N1, N8, N12, N19 | tak | faza 3: lista znika z danymi strefy; faza 4: przy starcie znika zapamiętane ostatnie źródło strefy, której podwpisu już nie ma, a historia zmian zostaje; strefa chwilowo wykluczona z modelu je zachowuje | — | `R/__init__.py:288`: porządki po strefach obejmują tylko parametry |
| M3 | usunięcie obiegu | zastana | HA; `R/installation.py:653-664` | N12, N8 | tak | faza 3: lista wody znika z danymi obiegu; faza 4: jak M2 | — | `R/installation.py:657-660`: strefy bez obiegu wypadają z modelu |
| M4 | usunięcie albo zmiana pomieszczenia | zastana | HA; `R/config_flow.py:840-886` | N19, N16 | tak | faza 3: czujnik zwolniony z pomieszczenia można dodać do listy | — | `R/__init__.py:314`: każda zmiana podwpisu przeładowuje wpis |
| M5 | usunięcie wpisu integracji | zmieniana | `R/__init__.py:340-344, 354-362` | N26, N18 | nie | faza 5: zgłoszenia usuwa HA razem z wpisem; faza 4: znika też plik historii | — | `R/__init__.py:344` usuwa tylko plik parametrów; Grep `Store(`: jeden magazyn |
| M6 | zmiana encji istniejącego czujnika (rekonfiguracja, ten sam identyfikator) | zastana | `R/config_flow.py:747-790` | N8, N14, N15, N17, N24 | nie | poza zmianą formularza urządzenia, który zostaje bez zmian; tożsamość źródła i zgłoszenia to urządzenie regulatora razem z encją, więc wymiana encji jest nową zmianą źródła (faza 4), a zgłoszenia i „Ignoruj” zaczynają od nowa (faza 5) | zmiana źródła porównuje rodzaj i identyfikator urządzenia, więc nie zapisze wymiany; zgłoszenie zostaje pod tym samym podwpisem | `R/config_flow.py:639-640`: aktualizacja tego samego podwpisu |
| M7 | usunięcie, wyłączenie, włączenie albo zmiana `entity_id` encji czujnika w HA | zastana | rejestr encji HA; model `R/installation.py:233-237` | N11, N16, N17 | nie | faza 4: źródło odpada w najbliższym cyklu; faza 5: zgłoszenie w najbliższym cyklu. Po przeładowaniu zostaje tylko zgłoszenie pozycji, a zgłoszenia czujnika wykluczonego z modelu są usuwane przy starcie. Natychmiastowa reakcja na zmianę rejestru: poza zakresem, S-05 | zgłoszenie pozycji dopiero po przeładowaniu (`R/issues.py:103-129`), zgłoszenie ciszy w najbliższym cyklu | Grep `entity_registry` w `custom_components`: tylko `R/schema.py:341, 348`, brak nasłuchu |
| M8 | usunięcie, wyłączenie albo przeniesienie encji baterii lub rodzeństwa; usunięcie urządzenia HA | zastana | rejestry HA | N4, N13, N15 | tak | faza 5: gdy czujnik nie ma już żadnej włączonej encji baterii, zgłoszenie znika; gdy któraś jest bez odczytu, zostaje | — | nowe (planowane): rejestry czytane w każdym cyklu |
| M9 | zapis nastawy (akcja i formularz) | zmieniana | `R/__init__.py:180-206`, `R/config_flow.py:367-409` | N22, N1 | tak | faza 3 | — | Grep `async_update_entry`: `R/__init__.py:206, 274`; formularz `R/config_flow.py:387` |
| M10 | zmiana nazwy lub obiegu strefy, nazwy obiegu | zmieniana | `R/config_flow.py:659-720` | N23, N1 | tak | faza 3 | — | `R/config_flow.py:668-669, 710`: dane budowane od nowa |
| M11 | zmiana limitu ciszy albo progu jakości | zmieniana | `R/parameter_store.py:255-281`, `R/__init__.py:321-337` | N6, N7, N17 | nie | fazy 4 i 5: nowa wartość działa od następnego cyklu, najpóźniej po 15 minutach | parametry: cykl i zgłoszenia parametrów reagują od razu przez słuchaczy (`R/__init__.py:330, 337`); ocena wejść dopiero w następnym cyklu | `R/__init__.py:316-319`: słuchacza oceny nie ma |
| M12 | restart HA, przeładowanie wpisu albo integracji MQTT/ZHA | zastana | `R/__init__.py:279-311` | N4, N8, N14, N17, N24 | tak | fazy 4 i 5: przeładowanie wpisu regulatora niczego nie gasi, a tylko zaczyna od nowa odliczanie braku liczby dla czujnika, który nie ma jeszcze zgłoszenia; po restarcie Home Assistant, a także po ponownym połączeniu z brokerem albo przeładowaniu integracji czujnika, martwy czujnik uchodzi za żywy do limitu ciszy, więc jego zgłoszenie znika i wraca jako nowe (przyjęte w P9, założenie w tabeli) | zgłoszenie ciszy znika, gdy czujnik wygląda na świeży, także po samym nowym czasie z pamięci | `R/__init__.py:300`: pamięć powstaje od nowa; nowy czas po restarcie: `research.md` punkt 1, próby w kontenerze |

### Miejsca wpięcia i ścieżki błędu
| ID | Gdzie nowy kod wchodzi | Co dzieje się po nim | Skutek wyjątku | Rozstrzygnięcie | Kto tworzy, zmienia i usuwa rekord | Dowód przesłanki |
|---|---|---|---|---|---|---|
| P1 | ocena wejść w cyklu `R/__init__.py:316-319` | licznik i czas cyklu są już zapisane, dalej nic (S-04 dopisze sterowanie) | wyjątek przy jednym elemencie nie dotyka pozostałych | ocena każdego czujnika i wejścia jest osobna: nieoczekiwany wyjątek trafia do dziennika jak w `R/parameter_store.py:276-280`, a element liczy się jak bez wartości (faza 4); HA planuje następny przebieg przed wywołaniem cyklu, więc wyjątek nie zatrzymuje zegara (`ha:helpers/event.py:1502-1508`) | encje i urządzenia tworzą, zmieniają i usuwają ich integracje i administrator w HA, także między przeładowaniami (ADR 0002 wiersze 65-66); nieznana encja pomija swoją pozycję; odtwarzane: stan tekstowy na liczbę, klasa z ustawienia albo oryginalna (`R/schema.py:357`) | `R/__init__.py:316-319`: brak przechwycenia wyjątków |
| P2 | pierwsza ocena po pełnym starcie w `async_setup_entry`, `R/__init__.py:321-337` | po niej zostają rejestracje zegara i słuchaczy | nie dotyczy | nie powstaje: ocena jest tylko w cyklu, a przebieg przed pełnym startem HA ją pomija (faza 4) | jak P1 | Grep `async_at_started`: brak trafień |
| P3 | odczyt pliku historii w `async_setup_entry` | musi stać przed `R/__init__.py:289` („No await from here on”), potem tytuły, model i zgłoszenia | start wpisu działa dalej | faza 4: odczyt stoi przed `R/__init__.py:289`. Zła budowa pliku: wpis w dzienniku i pusta historia. Plik z nowszej wersji albo błąd dysku: regulator pracuje, do końca tego uruchomienia nie zapisuje historii i nie rusza pliku | — | `R/__init__.py:289-290`: zmiana konfiguracji w trakcie await przed tą linią nie ma słuchacza |
| P4 | zapis i usunięcie historii w `async_unload_entry` i `async_remove_entry`, `R/__init__.py:340-362` | przy przeładowaniu nowy start czyta plik; przy usunięciu plik ma zniknąć | błąd zapisu tylko w dzienniku | faza 4: zapis jest zadaniem wpisu, a wyładowanie czeka na zapisy w toku, jak dla parametrów; usunięcie wpisu usuwa plik | — | `R/__init__.py:358-362`: czeka tylko na zapisy parametrów |
| P5 | czytanie list i reguła ról w `build_model`, `R/installation.py:614-701` | `R/__init__.py:300-303`: model do pamięci, zgłoszenia pozycji | wpis się nie uruchamia; funkcja nie może rzucać (ADR 0002 pkt 5) | faza 3 | — | `R/installation.py:3-5`: „No input makes these functions raise” |
| P6 | nowe zgłoszenia w `R/issues.py`, tworzone z cyklu i powiązane z podwpisem | dalsze czujniki i zapis historii | jak P1; brak tłumaczenia albo pola tekstu daje puste zgłoszenie (`T/test_package.py:438-450` wymaga dokładnego zbioru kluczy) | faza 5 | — | `R/issues.py:116-127`: dziś bez powiązania z wpisem |
| P7 | nowe pola i krok list: menu `R/config_flow.py:361-365`, formularze `R/config_flow.py:659-720`, rodzaj czujnika `R/schema.py:247-287` | zapis opcji albo podwpisu przeładowuje wpis | formularz pokazuje błąd i nic nie zapisuje | faza 3 | — | `R/__init__.py:312-314`: jeden słuchacz przeładowania |
| P8 | nowa grupa parametrów w katalogu i menu `R/config_flow.py:411-505` | zapis przez rejestr bez przeładowania | grupa trafia też do menu strefy, gdzie nie ma dla niej kroku ani pól | faza 4: menu strefy pokazuje tylko grupy, które mają w strefie jakieś pole; test tekstów liczy kroki strefy tak samo | — | `R/config_flow.py:470, 524-528`: menu bierze wszystkie grupy, pola `home_only` są w strefie odsiane |

### Wiedza do zastosowania
- ADR 0002 zapowiada ponowną ocenę przeładowania, gdy regulator będzie miał stan w pamięci, a ta zmiana go wprowadza (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:62`).
- Podwpisy nie mają wersji, więc kształt pozycji listy ustalony teraz zmienia się potem tylko migracją (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:69`); podniesienie wersji wpisu wymaga poprawienia warunku migracji offsetu (`R/__init__.py:254`).
- Formularz pomieszczenia zachowuje czujniki chwilowo wykluczone z modelu i pokazuje błąd dla usuniętych już przy otwarciu, co listy powinny powtórzyć (`R/config_flow.py:814-825, 878-883`).
- Panel zaznacza pierwszą opcję wymaganej listy i pomija pustą listę wielokrotnego wyboru (`R/schema.py:224-228`, `R/config_flow.py:859-860`), a lista bez opcji odrzuca każdą wartość (`R/config_flow.py:456-458`).
- Rejestr parametrów zapisuje jako zadanie wpisu, czeka na zapisy przy wyładowaniu i odkłada uszkodzony plik, co jest gotowym wzorcem dla historii (`R/parameter_store.py:199-253, 390-437`).
- Błąd słuchacza parametrów jest logowany i nie przerywa pozostałych, co jest wzorcem odizolowania jednego czujnika w cyklu (`R/parameter_store.py:276-280`).
- `cast` tylko w `schema.py` i bez `hass.data`, a test czystości modułów obejmuje dziś tylko `parameters` i `registry`, więc `inputs` trzeba do niego dopisać (`T/test_package.py:581-595, 617-618`).
- Istniejący test instalacji rejestruje czujniki bez żadnego stanu i wymaga zera zgłoszeń po cyklu (`T/test_repairs.py:282, 288`).
- Katalog ma test dokładnej liczby 21 parametrów i tabeli, a każda grupa musi dziś mieć teksty także dla strefy (`T/test_parameters.py:268`, `T/test_package.py:253-298`).
- Zgłoszenie bez nazwy elementu nie ma symbolu zastępczego `name`, a identyfikator `settings` jest już zajęty przez ustawienia, co dotyczy martwych pozycji list domu (`R/issues.py:79-81`, `R/models.py:149-150`).

### Luki rozstrzygnięte w planowaniu

Odpowiedzi właściciela:

- Gdzie ustawia się limit ciszy? — Jeden limit dla całego domu, jedno pole w „Konfiguruj” (2026-12-25, `pytania.md` P10).
- Na ile faz podzielić zmianę? — 5 faz, historia zmian źródła wchodzi do oceny w cyklu (2026-12-25, `pytania.md` P11).
- Kiedy znika zgłoszenie o ciszy? — Dopiero po poprawnym, świeżym odczycie. Czas bez poprawnej liczby biegnie od chwili, gdy regulator pierwszy raz to zauważył (2026-12-25, `pytania.md` P12).
- Czy odczyt z urządzenia nadrzędnego jest znakiem życia? — Nie. Poziom baterii nadal można stamtąd brać (2026-12-25, `pytania.md` P13).
- Czy encja wyliczona w Home Assistant może być czujnikiem? — Tak, i liczy się jako pomiar. Mówią o tym formularz, założenia i ADR 0004 (2026-12-25, `pytania.md` P14).
- Sześć poprawek technicznych z przeglądu planu? — Wszystkie: alarm baterii przy kilku encjach, czas odczytu, opis stosu, zapis nastawy, opis ukrytego odczytu, zapamiętane źródło strefy (2026-12-25, `pytania.md` P15).

Rozstrzygnięcia techniczne planu, do przyjęcia razem z założeniami (2026-12-25):

- Co ma się stać po podmianie encji w tym samym urządzeniu regulatora? — Wymiana jest zmianą źródła, a zgłoszenia zaczynają od nowa (M6).
- Czy alarm baterii ma wisieć, gdy czujnik na stałe stracił odczyt baterii? — Nie. Znika, gdy urządzenie nie ma już żadnej encji baterii. Podstawa: „czujnik bez odczytu baterii działa normalnie, tylko bez alarmu” (`pytania.md` P7). Encja bez odczytu, choćby jedna z kilku, nie pozwala usunąć trwającego alarmu (M8).
- Co z „Ignoruj” po restarcie Home Assistant albo ponownym połączeniu z brokerem, gdy martwy czujnik chwilowo wygląda na żywy? — Zgłoszenie znika i po limicie ciszy wraca jako nowe. Wynika z kosztu przyjętego w P9 (M12).
- Jakie zgłoszenie dostaje martwa pozycja listy? — Zgłoszenie pozycji przy strefie albo obiegu, a dla list domu przy osobnym identyfikatorze każdej listy, bo `settings` jest zajęty (N11, faza 3).
- Która rola wygrywa przy zapisanych dwóch? — Pomieszczenie. Lista traci pozycję ze zgłoszeniem. Między listami różnych wielkości wygrywa kolejność: podłoga, woda, temperatura zewnętrzna, nasłonecznienie. Formularz liczy też listy stref chwilowo wykluczonych z modelu. Pomieszczenie nie przyjmuje czujnika nasłonecznienia (N19, faza 3).
- Co z ADR, które mówią dziś inaczej? — Faza 1 poprawia ADR 0001, 0002 i 0003 oraz dodaje ADR 0004.

## What We're NOT Doing

- Własny limit ciszy wybranego czujnika albo strefy · powód: właściciel wybrał jeden limit dla domu [operator 2026-12-25, `pytania.md` P10] · zamyka: rzadko odzywający się czujnik wymaga dłuższego limitu dla wszystkich, także dla czujników chroniących strefę · nie obejmuje: — · trasa: osobne zadanie do założenia, gdy pojawi się czujnik odzywający się rzadziej niż co 2 godziny; pole przy czujniku nie wymaga przenoszenia danych
- Czujnik światła w luksach jako źródło nasłonecznienia · powód: Home Assistant nie przelicza luksów na W/m², a przelicznik zależy od rodzaju światła; źródło podaje 120 lx na 1 W/m² bez niepewności i samo cytuje wartości od 21 do 131 (https://ieee-dataport.org/open-access/conversion-guide-solar-irradiance-and-lux-illuminance); warunek ważności: żadna strefa nie ma dziś czujnika światła (`pytania.md` P8) · zamyka: formularz odrzuca czujnik w luksach, a lista nasłonecznienia przyjmuje tylko czujnik W/m² · nie obejmuje: samej listy nasłonecznienia, która powstaje teraz · trasa: S-09, razem z wyliczaniem nasłonecznienia
- Encja „ostatnio widziany” przy czujniku · powód: właściciel ją odłożył [operator 2026-12-25, `pytania.md` P9] · zamyka: po restarcie Home Assistant, ponownym połączeniu z brokerem MQTT i przeładowaniu integracji czujnika martwy czujnik uchodzi za żywy do limitu ciszy, a zepsuta sonda w działającym urządzeniu nie wychodzi przez ciszę · nie obejmuje: czujnika o stałej wartości, którego całe urządzenie milczy dłużej niż limit · trasa: osobne zadanie do założenia, gdy restarty albo fałszywe zgłoszenia okażą się częste
- Źródła inne niż czujnik: serwis pogody, wartości wyliczone, krzywa grzewcza, razem z ich własną świeżością i jakością · powód: zakres zmiany [`change.md`] · zamyka: na listach działają na razie tylko czujniki, a próg jakości niczego nie odrzuca · nie obejmuje: — · trasa: S-09, S-10
- Zamykanie zaworów po przekroczeniu granicy temperatury wody i wartość tej granicy · powód: warunek powstaje przy budowie blokady [operator 2026-12-24, `pytania.md` P5] · zamyka: ta zmiana daje tylko zmierzoną temperaturę wody · nie obejmuje: — · trasa: S-04
- Łączenie czujników strefy w jedną temperaturę i zachowanie strefy bez świeżego czujnika · powód: należą do sterowania [`context/foundation/roadmap.md`, S-04 i S-06] · zamyka: ta zmiana ocenia każdy czujnik strefy osobno · nie obejmuje: — · trasa: S-04, S-06
- Wykrycie uszkodzonego odczytu, który Home Assistant ukrywa · powód: czujnik z klasą urządzenia może po odczycie bez sensu zostawić poprzednią liczbę, więc regulator go nie zobaczy; tak robi na przykład czujnik MQTT (`ha:components/sensor/entity.py:673`, `ha:components/mqtt/models.py:549`), a czujnik szablonu przechodzi na „nieznany” i odpada od razu (`ha:components/template/sensor.py:231`); warunek ważności: to zachowanie obrazu 2026.12.2 · zamyka: czujnik, który zostawia poprzednią liczbę, odpada dopiero przez ciszę całego urządzenia · nie obejmuje: liczb niemożliwych fizycznie, które odpadają od razu · trasa: bez trasy: informacji nie ma w Home Assistant
- Rozpoznawanie, czy encja czujnika mierzy, czy podaje wartość wyliczoną · powód: Home Assistant tego nie mówi, a formularz sprawdza tylko domenę i klasę encji (`R/installation.py:238-243`) [operator 2026-12-25, `pytania.md` P14] · zamyka: encja pomocnika albo serwisu pogody wskazana jako czujnik jest podawana jako pomiar, także blokadzie · nie obejmuje: źródeł innych niż czujnik, które pomiarem nigdy nie są · trasa: bez trasy: informacji nie ma w Home Assistant, pilnuje administrator
- Znak życia z urządzenia nadrzędnego · powód: martwy czujnik pod żywym urządzeniem nigdy nie wyszedłby na jaw [operator 2026-12-25, `pytania.md` P13] · zamyka: czujnik wydzielony jako część większego urządzenia, o długo stałej wartości, po limicie ciszy odpada i ma zgłoszenie · nie obejmuje: poziomu baterii, który nadal jest brany także z urządzenia nadrzędnego · trasa: osobne zadanie do założenia, gdy takie zgłoszenia okażą się częste
- Natychmiastowa reakcja na usunięcie, wyłączenie albo zmianę identyfikatora encji · powód: regulator czyta rejestr przy starcie (`R/__init__.py:295-299`), a od fazy 4 także w cyklu · zamyka: źródło odpada w najbliższym cyklu, do 15 minut · nie obejmuje: przełączników zaworów · trasa: S-05
- Podgląd wejść i historii zmian źródła · powód: panelu jeszcze nie ma, a wartości wewnętrzne nie trafiają do stanów Home Assistant [`context/foundation/prd.md`, „Panel regulatora”] · zamyka: historię widać tylko w pliku · nie obejmuje: zgłoszeń w Naprawach · trasa: S-16
- Reakcja modelu na zmianę źródła · powód: pierwsza wersja nie ma modelu [`context/foundation/prd.md`, „Non-Goals”] · zamyka: zapis zmiany nie zmienia niczego w sterowaniu · nie obejmuje: — · trasa: osobne zadanie do założenia razem z modelem
- Cofnięcie zegara systemu przy odliczaniu ciszy · powód: przypadek jest bardzo rzadki i nie dotyka sterowania [operator 2026-12-26, `pytania.md` P29 i P33]; warunek ważności: czasy są w UTC, więc zmiana czasu letniego niczego nie przesuwa (`R/schema.py:476`, `ha:core.py:2542` i `:2550`, `ha:helpers/event.py:1508`) · zamyka: po cofnięciu zegara o kilka godzin zgłoszenie o ciszy przychodzi o tyle samo później, a trwające zgłoszenie może zniknąć razem z „Ignoruj” i wrócić jako nowe · nie obejmuje: wyboru źródła, w którym odczyt z czasem późniejszym niż zegar liczy się jako świeży (N4) · trasa: osobne zadanie do założenia, gdy zegar serwera okaże się cofany o godziny
- Czekanie na trwający zapis historii, gdy administrator usuwa wpis po nieudanym starcie · powód: potrzebne są naraz zapis rozpoczęty przy starcie, wyjątek w dalszej części startu i dysk wolniejszy niż 10 s, a przegląd wywołał to tylko sztucznym błędem [operator 2026-12-26, `pytania.md` P29 i P33]; warunek ważności: między startem zapisu a końcem startu wyjątek daje tylko przerwany start albo błąd dysku, i to przy uszkodzonym pliku historii oraz strefie usuwanej z pliku parametrów (`R/parameter_store.py:216-221`) · zamyka: po usunięciu wpisu może zostać plik z pustą historią · nie obejmuje: usunięcia działającego wpisu, które czeka na zapisy · trasa: bez trasy: przyjęte ryzyko

## Implementation Approach

### Podejście

- **Czyste reguły.** Nowy moduł `R/inputs.py` bez `hass`: wielkości z jednostką i granicami fizycznymi, typ odczytu (wartość, jakość, czas odczytu, rodzaj źródła), ocena czujnika, wybór źródła, reguła baterii. Dane wejściowe to zwykłe, zamrożone typy.
- **Granica typów.** Stany i rejestry encji oraz urządzeń czyta `R/schema.py`, jedyny moduł z `cast`.
- **Listy.** Lista podłogi jest w danych strefy, wody w danych obiegu, a nasłonecznienia i temperatury zewnętrznej w opcjach wpisu („Konfiguruj”, nowa pozycja menu). Pozycja listy to rodzaj źródła i identyfikator urządzenia regulatora. Zapis nastawy przestaje kasować resztę opcji.
- **Czujniki.** Podłoga, woda i dwór używają rodzaju „czujnik temperatury”, a nasłonecznienie nowego rodzaju „czujnik nasłonecznienia” (W/m²). Rolę nadaje lista.
- **Ocena w cyklu.** Każdy przebieg cyklu po pełnym starcie Home Assistant ocenia wszystkie czujniki i wejścia i trzyma wynik w `runtime_data`. Sterowanie (S-04) czyta go w tym samym przebiegu.
- **Limit ciszy i progi jakości** to parametry rejestru w nowej grupie „Źródła wejść”, wszystkie tylko dla domu. Zmiana działa bez przeładowania wpisu.
- **Zgłoszenia** o ciszy i baterii mają własny przedrostek i są powiązane z wpisem i podwpisem czujnika. Przeładowanie ich nie usuwa, więc „Ignoruj” trwa, a istnienie zgłoszenia mówi regule, że cisza albo słaba bateria już trwa.
- **Historia zmian źródła** to osobny plik `Store` z ostatnimi 1000 zmian i ostatnim źródłem każdego wejścia. Zapis idzie zadaniem wpisu, jak w rejestrze parametrów. Uszkodzony plik nie zatrzymuje regulatora.

### Założenia do akceptacji

Właściciel przyjmuje je razem z planem, przed fazą 1.

| Treść | Skutek | Kiedy przegrywa |
|---|---|---|
| Za odczyt z tego samego urządzenia liczy się czujnik albo czujnik dwustanowy własnego urządzenia czujnika, z tego samego wpisu integracji, z normalnym stanem. Urządzenie nadrzędne się nie liczy (`pytania.md` P13) | Pomocnik przypięty ręcznie do urządzenia (np. średnia) nie udaje znaku życia. Poziom baterii i siła sygnału liczą się jako odczyt | Gdy urządzenie podaje odczyty dwoma wpisami integracji: liczy się tylko ten, z którego jest pomiar. Gdy czujnik jest wydzieloną częścią większego urządzenia i długo podaje tę samą wartość: odpada po limicie ciszy |
| Czujnik bez liczby („niedostępny”, brak jednostki, liczba niemożliwa) odpada od razu, a zgłoszenie dostaje, gdy trwa to dłużej niż limit ciszy, licząc od pierwszej oceny, która to zastała. Czujnik, którego encja zniknęła, dostaje je od razu. Trwające zgłoszenie zostaje do poprawnego, świeżego odczytu (`pytania.md` P12) | Krótka przerwa w łączności nie zasypuje Napraw. Po zmianie konfiguracji odliczanie dla nowego zgłoszenia zaczyna się od nowa | Gdy administrator chce wiedzieć o każdej niedostępności albo zmienia konfigurację częściej niż co limit ciszy |
| Alarmem baterii i ciszy objęty jest każdy czujnik dodany do regulatora, także nieużyty w żadnym pomieszczeniu ani na liście, bo właściciel wybrał „wszystkie czujniki z konfiguracji” (`pytania.md` P7) | Zgłoszenie może dotyczyć czujnika, którego nic nie używa | Gdy w regulatorze zostają nieużywane czujniki; wtedy administrator je usuwa |
| Próg baterii 5% jest stały | Nie ma pola w formularzu | Gdy czujnik gaśnie powyżej 5% |
| Alarm baterii znika od 20% | Wahania wokół 5% nie usuwają zgłoszenia | Gdy ktoś włoży baterię naładowaną poniżej 20% |
| Gdy urządzenie nie podaje procentów, a podaje stan „bateria słaba”, ten stan daje to samo zgłoszenie, a „w porządku” je usuwa. Procenty mają pierwszeństwo, a z kilku liczy się najniższy. Trwający alarm nie znika, dopóki któraś encja baterii jest bez odczytu (`pytania.md` P15) | Czujniki bez procentów też są pilnowane, a alarm nie gaśnie, gdy słaby element zamilknie | Gdy producent ustawił „słaba” za wcześnie albo gdy odczyt baterii nigdy nie wróci: alarm wisi, dopóki administrator nie wyłączy tej encji |
| Skala jakości to liczba od 0 do 1. Czujnik ma 1. Próg 0 wyłącza odrzucanie | Osobny próg dla podłogi, wody, nasłonecznienia i temperatury zewnętrznej. Do powstania wartości wyliczonych nic nie odrzuca | Gdy liczba okaże się nieczytelna dla administratora; wtedy formularz pokaże nazwy poziomów |
| Progi jakości ustawia się tylko dla domu, po jednym na wielkość | Wyjątek od zasady, że każde ustawienie można nadać osobno strefie; PRD i ADR 0003 dostają ten wyjątek | Gdy wartość wyliczona podłogi okaże się dobra w jednej strefie, a zła w innej |
| Limit ciszy ma przedział od 15 minut do 48 godzin, krok 5 minut | Literówka nie ustawi limitu krótszego niż cykl | Gdy czujnik odzywa się rzadziej niż co 48 godzin |
| Czujnik ma jedną rolę: albo pomieszczenie, albo listy jednej wielkości. Może stać na listach kilku obiegów albo stref tej samej wielkości | Czujnik podłogi nie zepsuje temperatury strefy | Gdy jeden czujnik ma mierzyć dwie wielkości |
| Kolejność listy to kolejność wybierania. Zmienia się ją przez odznaczenie i ponowne wybranie | Bez przeciągania w formularzu | Gdy listy będą długie |
| Nasłonecznienie ma jednostkę W/m², a czujnik w luksach jest na razie odrzucany | Przeliczenie luksów nie jest potrzebne w tej zmianie: czujnika światła w domu nie ma, danych nikt jeszcze nie zbiera, a wzór nasłonecznienia i tak ustala S-09. Przelicznik ma słabe potwierdzenie, a błąd zniekształcałby po cichu dane do uczenia. Dane zapisane w konfiguracji nie zmienią się, gdy S-09 dopuści luksy | Gdy właściciel kupi czujnik światła przed S-09 |
| Liczba poza granicami fizycznymi nie jest poprawnym odczytem: temperatura od −60 do 120 °C, wilgotność od 0 do 100%, nasłonecznienie od 0 do 2000 W/m² | Uszkodzona sonda (np. −127 °C) odpada od razu. Granice są takie same dla powietrza, podłogi i wody | Gdy zepsuta sonda podaje liczbę niemożliwą w pokoju, ale mieszczącą się w granicach, np. 85 °C |
| Wejście podaje wybraną wartość i osobno pierwszy świeży pomiar z listy. Próg jakości pomiaru nie dotyczy. Pomiarem jest każda encja dodana jako czujnik, także pomocnik (średnia, szablon) i temperatura z serwisu pogody (`pytania.md` P14) | Blokada w S-04 dostaje tylko pomiar, także gdy wyżej stoi źródło innego rodzaju niż czujnik. Formularz czujnika mówi, żeby wybrać czujnik, który mierzy | Gdy administrator wskaże encję wyliczoną: blokada zadziała na szacunku |
| Czas odczytu to ostatni odczyt z własnego urządzenia czujnika, a nie chwila zapisu samej liczby (`pytania.md` P15) | Jedna definicja świeżości dla wyboru źródła i dla następnych zmian | Gdy uczenie będzie potrzebowało wieku samej liczby; wtedy dochodzi drugie pole |
| Zmiana źródła jest zapisywana w pliku z ostatnimi 1000 zmian. Przejście na „brak wartości” też jest zmianą. Po restarcie zapis powstaje tylko przy różnicy względem ostatniego źródła | Skok wartości da się rozpoznać także po restarcie. Na razie historii nie widać w panelu | Gdy zdarzenia mają żyć razem z archiwum odstępstw; wtedy przechodzą do SQLite w S-12 |
| Czujnik, który nie ma już żadnej włączonej encji baterii, traci alarm baterii | Alarm nie wisi bez końca po zmianie zasilania | Gdy integracja czujnika usuwa encję baterii właśnie przy słabej baterii |
| Wejścia są oceniane tylko w cyklu, nie od razu po starcie i po zmianie ustawień | Nowa lista, limit albo próg działa od następnego cyklu, do 15 minut | Gdy sterowanie w S-04 będzie potrzebowało wejść od razu po przeładowaniu |
| Zgłoszenia o ciszy i baterii nie znikają przy przeładowaniu | „Ignoruj” trwa, dopóki trwa przyczyna, inaczej niż przy pozostałych zgłoszeniach. Wyjątek: po restarcie Home Assistant, ponownym połączeniu z brokerem MQTT albo przeładowaniu integracji czujnika martwy czujnik chwilowo wygląda na żywy, więc zgłoszenie o ciszy znika i wraca po limicie jako nowe | Gdy administrator chce, żeby każda zmiana konfiguracji pokazywała je od nowa |

### Skutki, które warto znać przed akceptacją

- Po restarcie Home Assistant zgłoszenie o martwym czujniku znika, bo jego stara liczba dostaje nowy czas. Tak samo po ponownym połączeniu z brokerem MQTT i po przeładowaniu integracji czujnika. Po limicie ciszy zgłoszenie wraca jako nowe, także gdy było zignorowane.
- Poza tymi przypadkami zgłoszenie o ciszy znika tylko po poprawnym, świeżym odczycie albo wtedy, gdy administrator usunie czujnik, wymieni jego encję lub gdy czujnik wypadnie z modelu, bo wtedy ma już inne zgłoszenie. Gdy milczący czujnik przejdzie na „niedostępny”, zgłoszenie zostaje.
- Encję wyliczoną w Home Assistant, wskazaną jako czujnik, regulator traktuje jak pomiar. Może więc uruchomić blokadę. Pilnuje tego administrator.
- Martwy czujnik pod żywym urządzeniem nadrzędnym odpada po limicie ciszy. Ceną jest to, że sprawny czujnik wydzielony z większego urządzenia, o długo stałej wartości, też może odpaść.
- Alarm baterii znika też wtedy, gdy urządzenie nie ma już żadnej włączonej encji baterii, na przykład po zmianie zasilania na sieciowe. Gdy encja jest, a nie ma odczytu, alarm zostaje, nawet gdy druga encja baterii pokazuje dobry poziom. Odczyt, który nigdy nie wróci, trzyma alarm, dopóki administrator nie wyłączy tej encji. Kryterium K18 czytane dosłownie nie pozwala usunąć alarmu także w pierwszym przypadku.
- Gdy czujnik, na przykład przez MQTT, wyśle odczyt bez sensu, Home Assistant potrafi go ukryć i zostawić poprzednią liczbę. Regulator dowie się o tym dopiero, gdy zamilknie całe urządzenie.
- Kolejność źródeł na liście zmienia się przez odznaczenie i ponowne wybranie. Przeciągania nie ma.
- Nowa lista, limit ciszy i próg jakości działają od następnego cyklu, czyli przy domyślnym odstępie po najwyżej 5 minutach, a przy najdłuższym po 15.
- Gdy po restarcie integracja czujnika wstaje wolniej niż pierwszy cykl regulatora, historia dostaje dwie zmiany: na „brak wartości” i z powrotem.

## Critical Implementation Details

- **Kolejność przy starcie wpisu:** historię trzeba wczytać razem z rejestrem, przed miejscem, od którego `async_setup_entry` nie ma już `await` (`R/__init__.py:289`). Późniejszy `await` zgubiłby zmianę konfiguracji zrobioną w tej chwili.
- **Zgłoszenie po usunięciu czujnika:** między usunięciem podwpisu a przeładowaniem może wypaść cykl na starym modelu. Przed utworzeniem zgłoszenia trzeba sprawdzić, czy podwpis nadal jest we wpisie, bo Home Assistant rzuca wyjątek dla nieznanego podwpisu.
- **Pełny start:** `hass.is_running` jest prawdziwe już w trakcie startu. Ocena czeka na `CoreState.running`, inaczej powstaną fałszywe zgłoszenia i zmiany źródła.
- **Formularz bez wybranego czujnika:** panel nie wysyła pustej listy wielokrotnego wyboru, więc brak klucza przy zapisie oznacza wyczyszczoną listę, a nie „bez zmian”.

## Phase 1: Dokumenty: decyzje o źródłach wejść

### Overview

Wymagania i decyzje są zapisane, zanim powstanie kod. Dokumenty nie odwołują się do plików spoza gita ani do numerów kryteriów, pytań i zmian.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. PRD

**File**: `context/foundation/prd.md`

**Intent**: dopisać wymagania, które właściciel podał w tej zmianie, i zamknąć to, co rozstrzygnął.

**Contract**:
- „Urządzenie regulatora” i „Czujnik”: dochodzi czujnik nasłonecznienia (W/m²); czujnik należy albo do jednego pomieszczenia, albo do list jednej wielkości;
- FR-005 i wstęp „Parametry pracy”: limit ciszy i progi jakości ustawia się tylko dla domu, obok odstępu cyklu; tabela dostaje pięć wierszy: limit ciszy 120 min (15–2880 min), próg jakości podłogi, wody, nasłonecznienia i temperatury zewnętrznej 0 (0–1, 0 wyłącza);
- FR-007: podłoga ma listę w każdej strefie, woda w każdym obiegu, nasłonecznienie i temperatura zewnętrzna po jednej w domu;
- FR-008: świeżość liczy się od ostatniego odczytu z własnego urządzenia czujnika i ten czas jest czasem odczytu; powrót do lepszego źródła od razu; próg jakości domyślnie wyłączony; brak dobrego źródła to „brak wartości”;
- nowe FR-037 (zgłoszenie w Naprawach o czujniku, który milczy albo nie podaje poprawnej liczby dłużej niż limit; zostaje do poprawnego, świeżego odczytu) i FR-038 (zgłoszenie o baterii poniżej 5%), oba `must-have`, dla wszystkich czujników regulatora;
- FR-013 i „Business Logic”: zmierzona temperatura wody powyżej swojej granicy zamyka zawory stref tego obiegu; wartość granicy jest do ustalenia przy budowie blokady;
- pytanie otwarte 6: rozstrzygnięte poza reakcją modelu na zmianę źródła.

#### 2. Roadmapa

**File**: `context/foundation/roadmap.md`

**Intent**: pokazać nowy zakres i nową niewiadomą następnego kawałka.

**Contract**: S-03 (tabela i opis) dostaje zgłoszenie o ciszy, alarm baterii i nowe numery FR, a niewiadoma o progach jest rozstrzygnięta. S-04 dostaje warunek blokady z temperatury wody i niewiadomą o wartości granicy (rozstrzyga właściciel). S-09 dostaje czujnik światła w luksach i własną świeżość pogody. Pytanie otwarte 6 ma ten sam stan co w PRD.

#### 3. Istniejące ADR

**File**: `docs/adr/0001-podmienialne-zrodla-wejsc.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`, `docs/adr/0003-rejestr-parametrow-pracy.md`

**Intent**: usunąć zdania, które ta zmiana czyni nieprawdziwymi.

**Contract**:
- ADR 0001: „Do ustalenia” traci progi, regułę przełączania i powrotu; dochodzi, że pomiar wody może zasilać blokadę, a wartość z krzywej nie. Zdanie o świeżości: liczy się ostatni odczyt z całego własnego urządzenia czujnika, bo Home Assistant nie zapisuje powtórzonej tej samej liczby z MQTT. Przy punkcie 5: encja wskazana jako czujnik liczy się jako pomiar, także gdy Home Assistant ją wylicza. Szczegóły są w ADR 0004;
- ADR 0002: punkt 1 (w opcjach stoją też listy źródeł domu), punkt 3 (czujnik nasłonecznienia, jedna rola czujnika), punkt 6 i Konsekwencje (zgłoszenia o ciszy i baterii przetrwają przeładowanie);
- ADR 0003: punkt 2 (parametry tylko dla domu to odstęp cyklu, limit ciszy i progi jakości), punkt 8 (w opcjach obok nastawy stoją listy źródeł domu).

#### 4. Nowy ADR

**File**: `docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md`

**Intent**: zapisać, jak regulator rozpoznaje żywy czujnik, gdzie stoją listy i co dostaje blokada.

**Contract**: układ jak w ADR 0003, decyzje właściciela oddzielone od wyborów technicznych. Decyzja obejmuje: znak życia z własnego urządzenia czujnika, bez urządzenia nadrzędnego, i jego koszt po restarcie, ponownym połączeniu z brokerem i przeładowaniu integracji czujnika; czas odczytu równy temu znakowi życia; jeden limit dla domu; listy w danych strefy, obiegu i w opcjach; pozycję listy z rodzajem źródła; ocenę tylko w cyklu; wynik z wybraną wartością i osobnym pomiarem; że encja wyliczona w Home Assistant, wskazana jako czujnik, liczy się jako pomiar, także dla blokady, i że pilnuje tego administrator; skalę jakości od 0 do 1; zgłoszenia, które przetrwają przeładowanie i są pamięcią trwającej ciszy i słabej baterii, oraz warunki ich zniknięcia; historię 1000 zmian w `Store` z warunkiem przejścia do SQLite. Rozważone warianty: sam czas raportu wartości, encja „ostatnio widziany”, znak życia z urządzenia nadrzędnego, odrzucanie encji pomocników, limit przy czujniku i w strefie, osobny typ podwpisu dla list, dziennik zamiast pliku, SQLite na historię zmian źródła. Diagram w Mermaid.

#### 5. Opis stosu

**File**: `context/foundation/tech-stack.md`

**Intent**: opis stosu mówi dziś, że `Store` służy rejestrowi parametrów, a ta zmiana dodaje drugi plik.

**Contract**: sekcja „Dane”: `Store` służy też małej historii zmian źródła (ostatnie 1000 zmian), z odwołaniem do ADR 0004. Zdanie o tym, że `Store` nie nadaje się na wektory, i zapis o SQLite zostają.

### Success Criteria:

#### Automated Verification:

- Nowe zdania nie odwołują się do plików spoza gita ani do numerów ze zmiany: `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|pytania\.md)'` nie zwraca nic, a `grep -nE '\.dev/|PM-[0-9]|input-sources|\b[KPNM][0-9]+\b' docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md` też nie
- Każdy wiersz tabeli „Dokumenty do poprawy” z `analysis.md` ma swoją zmianę w `git diff -- context/foundation docs/adr`

#### Manual Verification:

- Właściciel czyta ADR 0004 i zmienione miejsca PRD, roadmapy, opisu stosu i ADR 0001–0003 i potwierdza zgodność ze swoimi decyzjami

---

## Phase 2: Reguły oceny czujników i wyboru źródła

### Overview

Czysty kod bez Home Assistant: co jest odczytem, kiedy czujnik żyje, które źródło wygrywa i kiedy bateria daje alarm. Następne fazy tylko go podłączają.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Typy i reguły

**File**: `custom_components/predictive_regulator/inputs.py`

**Intent**: jedno miejsce z regułami, które można sprawdzić bez uruchamiania Home Assistant.

**Contract**:
- wielkości: podłoga, woda, temperatura zewnętrzna, nasłonecznienie; wejście wskazuje wielkość i właściciela (strefa, obieg albo dom);
- rodzaj źródła: czujnik, serwis pogody, wartość wyliczona, krzywa grzewcza; pomiarem jest tylko czujnik, a każdy inny rodzaj, także dodany później, pomiarem nie jest (N9);
- tożsamość źródła: rodzaj, urządzenie regulatora i encja (M6);
- odczyt: wartość, jakość od 0 do 1, czas odczytu ze strefą czasową, tożsamość źródła. Czas odczytu to ostatni odczyt z własnego urządzenia czujnika. „Brak wartości” to brak odczytu, nie odczyt z pustymi polami (N3);
- migawka czujnika, którą wypełnia faza 4: wartość w jednostce wielkości albo jej brak, ostatni odczyt z własnego urządzenia albo jego brak, czy encja jest w rejestrze i włączona, poziomy baterii w procentach, stan „bateria słaba”, czy urządzenie ma encję baterii i czy któraś z nich jest bez odczytu;
- ocena czujnika: odczyt jest ważny, gdy jest poprawna liczba, a wiek ostatniego odczytu z urządzenia nie przekracza limitu; wiek równy limitowi i czas z przyszłości są świeże (N4);
- brak liczby: czas bez poprawnej liczby biegnie od pierwszej oceny, która to zastała, a poprawna liczba go zeruje. Dotychczasowa chwila jest argumentem reguły, a reguła zwraca nową. Czasów stanu z Home Assistant do tego nie używamy, bo przesuwa je każda zmiana, także z −127 na −126 (N17);
- zgłoszenie o ciszy: powstaje, gdy cisza albo brak liczby trwa dłużej niż limit, a przy encji spoza rejestru albo wyłączonej od razu. Trwające zgłoszenie zostaje, dopóki odczyt nie jest ważny. To, czy zgłoszenie trwa, jest argumentem reguły (N17, N24);
- poprawna liczba: skończona, w granicach z tabeli założeń (N5). Wzorzec odrzucania: `R/parameters.py:135-149`;
- wybór: pierwsza pozycja z ważnym odczytem i jakością nie niższą niż próg; obok pierwszy ważny pomiar, którego próg nie dotyczy (N2, N6, N9);
- bateria: najniższy z poprawnych procentów, a bez poprawnego odczytu procentów stan „słaba”. Alarm powstaje poniżej 5% albo przy stanie „słaba”, gdy nie ma poprawnego odczytu procentów. O jego powstaniu decydują encje, które mają odczyt. Trwający alarm znika dopiero, gdy wszystkie włączone encje baterii mają odczyt, a najniższy poziom to co najmniej 20% (bez encji z procentami: stan „w porządku”). Gdy żadna encja nie ma odczytu, nic się nie zmienia. Alarm znika też, gdy urządzenie nie ma włączonej encji baterii (N13, N14, N15). Dotychczasowy alarm jest argumentem reguły, nie pamięcią modułu.

#### 2. Testy

**File**: `tests/test_inputs.py`, `tests/test_package.py`

**Intent**: przypiąć zachowania i granice, zanim dojdzie Home Assistant.

**Contract**: klasy danych N2, N3, N4, N5, N6, N9, N13, N14, N15 i N17 na migawkach zbudowanych w teście; pomiar sprawdzony dla każdego rodzaju źródła. Test czystości modułów obejmuje `inputs`.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_inputs.py tests/test_package.py`
- Reguły N2, N3, N4, N5, N6, N9, N13, N14, N15, N17 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

---

## Phase 3: Listy źródeł w formularzach i czujnik nasłonecznienia

### Overview

Administrator dodaje czujnik nasłonecznienia i ustawia listy źródeł. Martwa pozycja listy jest zgłoszona, a czujnik ma jedną rolę.

Zasady fazy: brak
Przegląd fazy: zalecany — ustala kształt zapisanych danych i zmienia zapis nastawy

### Changes Required:

#### 1. Czujnik nasłonecznienia

**File**: `custom_components/predictive_regulator/models.py`, `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: dać liście nasłonecznienia źródło bez zmiany zasady „jedno urządzenie, jedna encja”.

**Contract**: rodzaj urządzenia `solar_sensor`, encja `sensor` klasy `irradiance`. Klasa `illuminance` jest odrzucana, a tekst błędu i zgłoszenia o niepasującej encji wymienia nowy rodzaj. Pomieszczenie go nie przyjmuje i nie podpowiada (N19, N20).

#### 2. Listy w modelu

**File**: `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/models.py`, `custom_components/predictive_regulator/installation.py`

**Intent**: model podaje każde wejście z listą, którą da się bezpiecznie użyć.

**Contract**:
- klucze: `floor_sources` w danych strefy, `water_sources` w danych obiegu, `outdoor_sources` i `solar_sources` w opcjach wpisu. Pozycja listy to `{"kind": "sensor", "device_id": "<subentry_id>"}`, bo S-09 i S-10 dodadzą rodzaje bez przenoszenia danych;
- model ma wejście podłogi dla każdej swojej strefy, wody dla każdego obiegu i po jednym dla domu, także z pustą listą (N1). Usunięty obieg zabiera swoje wejście (N12);
- pozycja wypada z listy ze zgłoszeniem, a reszta listy działa, gdy: czujnika nie ma w modelu albo go usunięto, ma zły rodzaj, należy do pomieszczenia, stoi na liście innej wielkości, ma nieznany rodzaj źródła albo uszkodzone dane (N11, N19, N20, N25). Powtórzenie jest pomijane bez zgłoszenia. Lista, która nie jest listą, jest pusta ze zgłoszeniem;
- przy zapisanych dwóch rolach wygrywa pomieszczenie, potem kolejność wielkości: podłoga, woda, temperatura zewnętrzna, nasłonecznienie;
- `settings_options` dostaje dotychczasowe opcje i zmienia tylko nastawę; tak samo zapis list zmienia tylko listy (N22);
- dane strefy i obiegu są budowane razem z listą (N23).

#### 3. Formularze

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: ustawić listę tam, gdzie administrator szuka danej wielkości.

**Contract**:
- formularz strefy ma pole źródeł podłogi, formularz obiegu pole źródeł wody, a „Konfiguruj” nową pozycję menu z polami temperatury zewnętrznej i nasłonecznienia. Niezaładowany wpis kończy przepływ komunikatem, jak pozostałe kroki;
- opis pola encji w formularzu czujnika (dodanie i zmiana) mówi, żeby wybrać czujnik, który mierzy, bo wartość wyliczoną, np. średnią, szablon albo temperaturę z serwisu pogody, regulator potraktuje jak pomiar, także przy blokadzie. Krok jest wspólny z przełącznikiem zaworu, więc tekst zaczyna się od wskazania, że dotyczy czujnika (N9);
- pole to wielokrotny wybór z czujników właściwego rodzaju, opcjonalny, w kolejności wybierania. Opis pola mówi, że pierwsze jest najważniejsze i jak zmienić kolejność;
- błąd przy polu: czujnik należy do pomieszczenia albo do listy innej wielkości. Formularz pomieszczenia ma odwrotny błąd dla czujnika z listy (N19). Liczą się wszystkie zapisane pomieszczenia i listy, także stref chwilowo wykluczonych, bez edytowanej pozycji;
- czujnik chwilowo wykluczony z modelu zostaje na liście, a usunięty daje błąd już przy otwarciu, jak w formularzu pomieszczenia (`R/config_flow.py:878-883`).

#### 4. Zapis nastawy i zgłoszenia

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/issues.py`

**Intent**: akcja „ustaw nastawę” nie kasuje list, a martwa pozycja jest widoczna.

**Contract**: akcja zapisuje nastawę na bieżących opcjach wpisu. Zgłoszenia o pozycjach list idą dotychczasową drogą zgłoszeń pozycji; strefa i obieg mają identyfikator podwpisu, a listy domu własne stałe identyfikatory, inne niż `settings`. Tekst nazywa listę i czujnik; dla usuniętego czujnika ma osobną wersję bez nazwy (N11).

Wskazówki: dzisiejsze teksty `missing_device`, `missing_device_removed` i `several_devices` w `translations/en.json` mówią o pomieszczeniu, a wariant dla kilku powodów istnieje tylko dla pomieszczenia (`R/issues.py:53`), więc listy potrzebują własnych tekstów i kluczy. Obieg i listy domu nie mają dziś rodzaju w wykluczeniach (`R/models.py:106-113`). Model dopuszcza jedno wykluczenie na pozycję (`R/models.py:188`), więc jedno zgłoszenie wymienia wszystkie martwe pozycje danej listy.

#### 5. Testy

**File**: `tests/test_installation_model.py`, `tests/test_subentry_flows.py`, `tests/test_options_flow.py`, `tests/test_services.py`, `tests/test_repairs.py`, `tests/test_package.py`, `tests/conftest.py`

**Intent**: sprawdzić zapis, odmowy i brak utraty danych.

**Contract**: klasy danych N1, N9 (opis pola encji), N11, N12, N19, N20, N22, N23 i N25 (część o listach). Istniejący test `test_offset_left_in_the_options_does_not_refuse_the_call` (`tests/test_services.py:290-302`) zmienia oczekiwanie: pozostały klucz offsetu zostaje w opcjach, a akcja nadal go nie czyta. To zamierzona zmiana, nie regresja (N22).

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_installation_model.py tests/test_subentry_flows.py tests/test_options_flow.py tests/test_services.py tests/test_repairs.py tests/test_package.py tests/test_init.py tests/test_migration.py tests/test_parameter_flow.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N1, N9, N11, N12, N19, N20, N22, N23, N25 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- K1 — W testowym HA lista podłogi strefy z dwoma czujnikami zachowuje kolejność wybierania po ponownym otwarciu i po restarcie, a odznaczenie i ponowne wybranie ją zmienia
- K7 — Dwa obiegi mają różne listy wody, a „Konfiguruj” ma jedną listę temperatury zewnętrznej i jedną nasłonecznienia
- K1 — Po zmianie nastawy w formularzu i akcją listy domu zostają bez zmian
- K11 — Po usunięciu czujnika z regulatora Naprawy pokazują zgłoszenie przy liście, która go używała, a po zapisaniu listy bez niego zgłoszenie znika
- K20 — Czujnika z pomieszczenia nie da się dodać do listy, a czujnika z listy do pomieszczenia; komunikat mówi dlaczego

---

## Phase 4: Ocena w cyklu, limit ciszy, progi jakości i historia zmian źródła

### Overview

Regulator w każdym cyklu ocenia czujniki, wybiera źródła, udostępnia wynik sterowaniu i zapisuje zmiany źródła. Administrator ustawia limit ciszy i progi jakości.

Zasady fazy: brak
Przegląd fazy: zalecany — największa faza, a jej wynik czyta sterowanie zaworem

### Changes Required:

#### 1. Limit ciszy i progi jakości

**File**: `custom_components/predictive_regulator/parameters.py`, `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: administrator zmienia je w „Konfiguruj”, w jednym formularzu dla domu.

**Contract**: nowa grupa katalogu „Źródła wejść”, pięć twardych granic `home_only`: limit ciszy 120 min (15–2880, krok 5) i cztery progi jakości 0 (0–1, krok 0,05). Katalog ma 26 pozycji. Menu strefy pokazuje tylko grupy, które mają w strefie jakieś pole, więc nowej grupy tam nie ma (N7, P8). Zapis nie przeładowuje wpisu.

#### 2. Odczyt z Home Assistant

**File**: `custom_components/predictive_regulator/schema.py`

**Intent**: zamienić stany i rejestry na migawkę z fazy 2, bez `Any`.

**Contract**:
- ostatni odczyt z urządzenia to najnowszy `last_reported` encji `sensor` i `binary_sensor` własnego urządzenia czujnika, z tego samego wpisu integracji co czujnik, włączonych, ze stanem innym niż `unavailable` i `unknown`. Encje urządzenia nadrzędnego się nie liczą. Encja bez urządzenia liczy tylko siebie. Gdy żadna encja nie ma normalnego stanu, ostatniego odczytu brak (N4);
- temperatura w °C, °F albo K jest przeliczana konwerterem HA, wilgotność tylko w %, nasłonecznienie tylko w W/m². Brak albo inna jednostka to brak liczby (N5);
- bateria: encje klasy `battery` urządzenia i urządzenia nadrzędnego, z dowolnej integracji, procenty i stan tak/nie, oraz czy któraś włączona encja baterii jest bez odczytu (N13, N15). Klasa to klasa użytkownika albo oryginalna, jak w `R/schema.py:357`;
- rejestry są czytane przy każdej ocenie, więc integracja nie nasłuchuje ich zmian (M8).

#### 3. Ocena w cyklu

**File**: `custom_components/predictive_regulator/input_monitor.py`, `custom_components/predictive_regulator/__init__.py`

**Intent**: jeden wynik na cykl, gotowy dla sterowania.

**Contract**:
- `runtime_data` ma wynik ostatniej oceny: stan każdego czujnika modelu, poza przełącznikami, i każde wejście z wybraną wartością i pomiarem; przed pierwszą oceną nie ma wyniku (N2, N3, N9, N16);
- ocena działa w `_async_run_cycle`, tylko przy pełnym starcie Home Assistant (N21). Limit i progi czyta z rejestru przy każdej ocenie (M11);
- chwila, od której czujnik nie ma poprawnej liczby, stoi w pamięci wpisu, osobno dla każdego czujnika i jego encji. Ustala ją pierwsza ocena, która to zastała, także dla czujnika bez żadnego stanu, a przeładowanie zaczyna od nowa (N17);
- wyjątek przy jednym czujniku albo wejściu trafia do dziennika, a element liczy się jak bez wartości; jego zgłoszenie o baterii zostaje wtedy bez zmian, jak przy braku odczytu; pozostałe są ocenione (P1, N15);
- integracja nie tworzy przy tym encji ani stanów (N10).

#### 4. Historia zmian źródła

**File**: `custom_components/predictive_regulator/source_history.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/__init__.py`

**Intent**: później odróżnić skok wartości po zmianie źródła od zmiany w domu.

**Contract**:
- osobny plik `Store` (`predictive_regulator.source_history`, wersja 1): ostatnie źródło każdego wejścia i najwyżej 1000 ostatnich zmian. Zmiana ma czas, wejście, stare i nowe źródło; brak źródła jest osobną wartością (N8);
- wpis powstaje tylko przy różnicy względem zapamiętanego ostatniego źródła, także po restarcie. Wejście, które nigdy nie miało źródła, nie daje wpisu;
- przy starcie znika zapamiętane źródło strefy albo obiegu, których już nie ma, a same zmiany zostają. Decydują zapisane podwpisy, nie model, jak w ADR 0003 punkt 16, bo model pomija strefę bez obiegu. Wejścia domu istnieją zawsze (N8, M2, M3);
- zapis jest zadaniem wpisu, a wyładowanie czeka na zapisy w toku, jak w `R/parameter_store.py:199-253`; usunięcie wpisu usuwa plik (N26, P4);
- plik o złej budowie daje wpis w dzienniku i pustą historię. Plik z nowszej wersji i błąd dysku dają wpis w dzienniku, a historia nie jest zapisywana do końca tego uruchomienia i plik zostaje nietknięty. Start nigdy się przez to nie zatrzymuje (N25, P3).

#### 5. Testy

**File**: `tests/test_input_cycle.py`, `tests/test_source_history.py`, `tests/test_parameters.py`, `tests/test_parameter_flow.py`, `tests/test_package.py`, `tests/test_init.py`, `tests/conftest.py`

**Intent**: sprawdzić ocenę na prawdziwych stanach i rejestrach oraz trwałość historii.

**Contract**: klasy danych N2, N3, N4, N5, N6, N7, N8, N9, N10, N11 (część o cyklu), N16, N17 (od kiedy brak liczby), N21, N25 (część o pliku) i N26. Testy sterują zegarem i stanami przez publiczne API Home Assistant i czytają wynik z `runtime_data`.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_input_cycle.py tests/test_source_history.py tests/test_parameters.py tests/test_parameter_flow.py tests/test_package.py tests/test_init.py tests/test_subentry_flows.py tests/test_repairs.py tests/test_parameter_store.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N2, N3, N4, N5, N6, N7, N8, N9, N10, N11, N16, N17, N21, N25, N26 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- K8 — „Konfiguruj” ma grupę źródeł wejść tylko dla domu; limit ciszy 30 minut i próg 0,5 zapisują się bez przeładowania i są widoczne po restarcie testowego HA, a limit 10 minut jest odrzucony
- K5 — Gdy pierwszy czujnik z listy staje się niedostępny, plik historii testowego HA dostaje jedną zmianę na drugi czujnik, a po powrocie pierwszego jedną zmianę z powrotem
- K9 — Po kilku cyklach lista stanów testowego HA nie ma żadnego stanu regulatora, a dziennik nie ma wyjątków `predictive_regulator`

---

## Phase 5: Zgłoszenia o ciszy i baterii

### Overview

Administrator widzi w Naprawach czujnik, który zamilkł, i czujnik ze słabą baterią.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Zgłoszenia

**File**: `custom_components/predictive_regulator/issues.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: spełnić dwa wymagania właściciela i nie gubić wyboru „Ignoruj”.

**Contract**:
- po każdej ocenie w cyklu dla każdego czujnika modelu, także rezerwowego i nieużytego: zgłoszenie o ciszy i zgłoszenie o baterii według reguł z fazy 2, które dostają też to, czy zgłoszenie już trwa (N13, N16, N17);
- własny przedrostek, inny niż `item_` i `parameter_`. Identyfikator zawiera podwpis czujnika i `entity_id`, więc wymiana encji zaczyna od nowa (M6). Zgłoszenie jest powiązane z wpisem i podwpisem, więc Home Assistant usuwa je razem z czujnikiem i wpisem (N18, M5);
- wyładowanie ich nie usuwa. Start usuwa tylko zgłoszenia o identyfikatorach spoza bieżącego modelu, także czujnika wykluczonego z modelu, który ma już zgłoszenie pozycji (N24, M7);
- pamięcią obu zgłoszeń jest ich obecność w rejestrze, także nieaktywna po restarcie; trwające zgłoszenie jest tworzone od nowa, co zachowuje „Ignoruj” (N14, N15, N17, N24);
- tekst o ciszy podaje nazwę czujnika i limit, a tekst o baterii nazwę czujnika bez poziomu, bo po restarcie poziomu może nie być. Pusta nazwa jest pokazana jak w pozostałych zgłoszeniach (`R/issues.py:63-65`);
- przed utworzeniem zgłoszenia sprawdzenie, że podwpis nadal jest we wpisie. Wyjątek przy jednym zgłoszeniu nie zatrzymuje pozostałych (P6).

#### 2. Testy

**File**: `tests/test_sensor_issues.py`, `tests/test_repairs.py`, `tests/test_package.py`

**Intent**: sprawdzić pojawianie się, znikanie i trwałość zgłoszeń.

**Contract**: klasy danych N10, N11 (encja usunięta w trakcie pracy), N13, N14, N15, N16, N17, N18 i N24. Restart jest odtworzony rejestrem zgłoszeń z wpisem nieaktywnym. Istniejące testy usuwania zgłoszeń pozycji i parametrów przechodzą bez zmian.

### Success Criteria:

#### Automated Verification:

- Pełny przebieg lintu, typów i testów przechodzi, bo to ostatnia faza: `docker compose -f docker-compose.yaml run --rm ha-test`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N10, N11, N13, N14, N15, N16, N17, N18, N24 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- K22 — Przy limicie 15 minut i cyklu co minutę czujnik testowy bez odczytów daje po limicie zgłoszenie ze swoją nazwą, a po nowym odczycie zgłoszenie znika w następnym cyklu
- K15 — Bateria testowa 4% przypisana do urządzenia czujnika daje zgłoszenie, 5% bez wcześniejszego alarmu go nie daje, a 100% je usuwa
- K17 — Przy trwającym zgłoszeniu bateria 6% go nie usuwa, a zignorowane zgłoszenie zostaje ukryte po zmianie konfiguracji i po restarcie testowego HA
- K25 — Usunięcie czujnika z regulatora usuwa oba jego zgłoszenia

---

## Phase 6: Poprawki przed MR (iteracja 1)

### Overview

Faza realizuje osiem uwag z przeglądu całości, które właściciel przeznaczył do poprawy (`petla-poprawek.md`, „Decyzje właściciela”; `pytania.md` P26–P33; opis uwag: `reviews/impl-review.md`). Działanie regulatora zmieniają tylko dwie z nich: reguła zgłoszenia o ciszy i jego tekst. Reszta to testy i dokumenty.

Zasady fazy: brak
Przegląd fazy: po całości

| Uwaga | Miejsce | Najmniejsza poprawka | Rozmiar: kod / testy |
|---|---|---|---|
| F1 — zgłoszenie o ciszy przychodzi od razu, gdy temperatura jest niedostępna, a inna encja urządzenia dawno milczy | `R/inputs.py:227-230`; ADR 0004, „Konsekwencje” | Bez liczby liczy się tylko czas bez liczby, a cisza urządzenia tylko wtedy, gdy liczba jest. Punkt w ADR o późniejszym zgłoszeniu | ≤50 w 1 pliku / ≤50 w 2 plikach |
| F4 — test dwóch zmian nastawy pada pod obciążeniem | `tests/test_services.py:389` | Test zatrzymuje przeładowanie i sprawdza odmowę, a po przeładowaniu ostatnią nastawę | 0 / ≤50 w 1 pliku |
| F7 — nieudany start zostawia zgłoszenia czujników | ADR 0004, „Konsekwencje”; `R/__init__.py:329, 335-338` | Punkt w ADR i jeden test | 0 / ≤50 w 1 pliku |
| F8 — skutki powrotu do starszej wersji | ADR 0004, ostatni punkt „Konsekwencji” | Trzy zdania | 0 / 0 |
| F9 — martwa pozycja listy i pierwszeństwo ról | ADR 0002 pkt 6, ADR 0004 pkt 10 | Jeden podpunkt i trzy zdania | 0 / 0 |
| F10 — warunki zniknięcia alarmu baterii | PRD FR-038 | Trzy zdania zamiast jednego | 0 / 0 |
| F11 — czujnik bez stanu w roadmapie | `context/foundation/roadmap.md`, S-06 | Zawężenie do zachowania strefy | 0 / 0 |
| F12 — nieprawdziwy czas w tekście zgłoszenia | `R/translations/en.json:813` | Tekst bez czasu trwania, limit w osobnym zdaniu | ≤50 w 1 pliku / ≤50 w 1 pliku |

F13 i F14 to przyjęte ryzyko, zapisane w „What We're NOT Doing”. Uwagi F2, F3, F5 i F6 są już w drzewie roboczym i ta faza ich nie rusza. Z „Pozostałych drobnych” raportu nic nie wchodzi.

Próba na kopii całej fazy bez dokumentów (2026-12-26): lint, typy i 1517 testów zielone. Dotychczasowy test nastawy pada w poleceniu z kryterium 6.3 w 50 przebiegach na 100, a nowy przeszedł 200 na 200. Zdania o powrocie do starszej wersji sprawdzono uruchomieniem kodu sprzed zmiany (5bf7d7c).

**Co z wcześniejszej części planu czyta się razem z F1.** Tamte miejsca zostają bez zmian, a przy rozjeździe obowiązuje kontrakt punktu 1 tej fazy.

- Reguła N17 w mapie: słowo „milczy” dotyczy czujnika, który ma poprawną liczbę. Dochodzi klasa danych: „niedostępny” albo „nieznany” od jednej oceny przy innej encji urządzenia, która milczy ponad limit (bez zgłoszenia do upływu limitu).
- Faza 2, punkt 1, zdanie „zgłoszenie o ciszy: powstaje, gdy cisza albo brak liczby trwa dłużej niż limit”: każdy z tych czasów liczy się w swoim przypadku, nigdy oba naraz.
- Tabela „Kryteria i testy”, wiersz K22: „klasy danych N17” obejmują też klasę z pierwszego punktu, a testy z punktu 2 tej fazy należą do tego wiersza.
- Bez zmian zostają: założenie o czujniku bez liczby (już dziś mówi o czasie od pierwszej oceny), K14, K26, N2, N4 i M12, bo ważność odczytu i wybór źródła się nie zmieniają. Bez zmian zostają też FR-037 oraz ADR 0004 pkt 7 i 17. Są ogólniejsze niż poprawiona reguła i nie nazywają skutku z następnego akapitu, więc opisuje go nowy punkt „Konsekwencji” ADR 0004 (punkt 6 tej fazy).

Skutek przyjęty przez właściciela (P26, zapis w ADR 0004: P31): czujnik, który milczał prawie cały limit i dopiero wtedy stał się niedostępny, dostaje zgłoszenie do jednego limitu później niż dotąd.

### Changes Required:

#### 1. Reguła zgłoszenia o ciszy (F1)

**File**: `custom_components/predictive_regulator/inputs.py`

**Intent**: krótka przerwa w łączności nie daje zgłoszenia tylko dlatego, że bateria tego samego urządzenia dawno się nie odzywała.

**Contract**: `silence_issue` zachowuje parametry i wynik. Gdy czujnik ma poprawną liczbę (`_correct_value`), z limitem porównywany jest `last_report`. Gdy jej nie ma, porównywany jest tylko `missing_since`. Brak porównywanej chwili nie daje zgłoszenia. Bez zmian zostają: ważny odczyt (brak zgłoszenia), trwające zgłoszenie i encja spoza rejestru albo wyłączona (zgłoszenie od razu) oraz granica „równo limit to jeszcze nie”. Opis funkcji mówi o obu przypadkach. `R/schema.py` i wybór źródła się nie zmieniają.

#### 2. Testy reguły i zgłoszenia (F1)

**File**: `tests/test_inputs.py`, `tests/test_sensor_issues.py`

**Intent**: przypiąć poprawkę na poziomie reguły i na poziomie zgłoszenia.

**Contract**:
- `tests/test_inputs.py`, `test_silence_of_the_device_does_not_count_without_a_number`: ostatni odczyt urządzenia sprzed kilku dni, czujnik bez liczby i z liczbą niemożliwą; brak liczby od minuty i równo limit nie daje zgłoszenia, limit i sekunda daje;
- `tests/test_sensor_issues.py`, `test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number`, dla „unavailable” i „unknown”: bateria odzywa się raz, temperatura co cykl przez 150 minut, potem traci liczbę. Zgłoszenia nie ma w najbliższym cyklu ani równo po limicie od tej oceny, a jest w następnym cyklu.

#### 3. Test dwóch zmian nastawy (F4)

**File**: `tests/test_services.py`

**Intent**: test mówi prawdę o działaniu akcji i nie zależy od szybkości komputera. Akcja zostaje bez zmian.

**Contract**: `test_last_of_two_calls_in_a_row_wins` ustępuje miejsca `test_call_during_a_reload_is_refused_and_wins_when_repeated_after_it`. Test podmienia `async_setup_entry` integracji funkcją, która czeka na `asyncio.Event`, a potem woła oryginał (wzorzec podmiany: `tests/conftest.py:84`, fikstura `setups`). Przebieg:
1. Pierwsza zmiana, 22,0. Test czeka na zdarzenie „przeładowanie doszło do startu”, z limitem czasu.
2. Druga zmiana, 24,0, w trakcie przeładowania: `ServiceValidationError` z kluczem `entry_not_loaded`, a w opcjach nadal stoi 22,0.
3. Zwolnienie startu. Po przeładowaniu model ma nastawę 22,0.
4. Powtórzona zmiana na 24,0 przechodzi i po przeładowaniu model ma 24,0.

#### 4. Test zgłoszeń po nieudanym starcie (F7)

**File**: `tests/test_sensor_issues.py`

**Intent**: przypiąć zachowanie, które opisuje nowy punkt ADR 0004. Kod się nie zmienia.

**Contract**: `test_issues_stay_after_a_failed_start_until_the_first_cycle_of_the_next`: czujnik ma oba zgłoszenia, a zgłoszenie o baterii jest zignorowane. Przeładowanie kończy się stanem `SETUP_ERROR`, bo plik parametrów pochodzi z nowszej wersji (wzorzec: `tests/test_options_flow.py:357`). Czujnik podaje potem 21 °C, a bateria 100%. Mimo upływu cyklu oba zgłoszenia i „Ignoruj” zostają. Po przywróceniu pliku i udanym starcie zgłoszenia nadal są, a znikają po pierwszym cyklu.

#### 5. Tekst zgłoszenia o ciszy (F12)

**File**: `custom_components/predictive_regulator/translations/en.json`, `tests/test_package.py`

**Intent**: tekst nie podaje, jak długo czujnik milczy, więc zmiana limitu nie czyni go nieprawdziwym.

**Contract**: `issues.sensor_silent.description` ma dosłownie brzmienie:

> The sensor "{name}" gives no valid reading, or its entity is missing or disabled, so the regulator does not use it. Check its power, its connection and its entity. This issue disappears when the sensor gives a valid reading again. The silence limit is now {limit}. A sensor that reports less often than that needs a longer limit: select Configure on the integration page, choose Parameters of the home, then Input sources.

W pliku JSON cudzysłowy przy `{name}` są poprzedzone ukośnikiem, jak dotąd. Tytuł, klucz i zbiór pól (`name`, `limit`) zostają. Test w `tests/test_package.py`, `test_issue_of_a_silent_sensor_claims_no_time_of_the_silence`: opis zawiera „gives no valid reading” i całe zdanie „The silence limit is now {limit}.”, a nie zawiera „for longer than”.

#### 6. ADR 0004 (F1, F7, F8, F9)

**File**: `docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md`

**Intent**: opisać cztery zachowania, które dziś stoją tylko w kodzie albo w planie.

**Contract**: brzmienia dosłowne.

Punkt 10, zaraz po zdaniu „Czujnik należy do pomieszczenia albo stoi na listach jednej wielkości.”:

> Gdy w zapisanych danych czujnik temperatury ma dwie role, pomieszczenie wygrywa z listami. Między listami wygrywa temperatura podłogi, potem temperatura czynnika, a na końcu temperatura zewnętrzna. Przegrana lista pomija ten czujnik, a administrator dostaje zgłoszenie.

Nasłonecznienia w tej kolejności nie ma, bo jego lista przyjmuje tylko osobny rodzaj czujnika, więc o czujnik temperatury nie konkuruje (`R/installation.py`, `source_device_reason`).

„Konsekwencje”, nowy punkt zaraz przed punktem „Przeładowanie wpisu zaczyna od nowa odliczanie…”:

> - Czujnik, który milczał krócej niż limit i dopiero wtedy stał się niedostępny, dostaje zgłoszenie do jednego limitu później. Bez poprawnej liczby liczy się tylko czas jej braku, a nie wcześniejsza cisza.

„Konsekwencje”, nowy punkt zaraz po punkcie „Przeładowanie wpisu zaczyna od nowa odliczanie…”:

> - Gdy regulator po przeładowaniu nie wystartuje, zgłoszenia o ciszy i baterii zostają w Naprawach w stanie sprzed błędu, także gdy czujnik już działa. Regulator ocenia je ponownie w pierwszym cyklu po udanym starcie. Usunięcie ich przy błędzie skasowałoby wybór „Ignoruj” i pamięć trwającego alarmu baterii.

„Konsekwencje”, ostatni punkt: obecne zdanie zostaje, a po nim dochodzą:

> Starsza wersja nie zna też limitu ciszy ani progów jakości, więc jej pierwszy zapis dowolnego parametru usuwa je z pliku. Po powrocie do nowszej wersji limit wynosi wtedy znowu 2 godziny, a progi są wyłączone. Wpis usunięty w starszej wersji zostawia plik historii zmian źródła.

#### 7. ADR 0002 (F9)

**File**: `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`

**Intent**: punkt 6 mówi dziś, że martwe odwołanie wyklucza pozycję, i nie wymienia list źródeł.

**Contract**: w punkcie 6 nowy podpunkt zaraz po podpunkcie o liście urządzeń pomieszczenia, dosłownie:

> - Martwe odwołanie z listy źródeł strefy, obiegu albo domu usuwa tylko to odwołanie. Strefa albo obieg zostaje w modelu, pozostałe źródła działają, a administrator dostaje zgłoszenie o tej liście.

#### 8. PRD (F10)

**File**: `context/foundation/prd.md`

**Intent**: FR-038 podaje jeden z trzech warunków zniknięcia alarmu.

**Contract**: w FR-038 zdanie „Zgłoszenie znika, gdy poziom wróci do co najmniej 20%.” zastępują dosłownie:

> Zgłoszenie znika, gdy wszystkie włączone encje baterii czujnika mają odczyt, a najniższy poziom wynosi co najmniej 20%. Gdy czujnik nie ma encji z procentami, zgłoszenie znika, gdy każda encja baterii podaje stan „w porządku”. Zgłoszenie znika też, gdy czujnik nie ma już włączonej encji baterii.

Pozostałe zdania FR-038 zostają.

#### 9. Roadmapa (F11)

**File**: `context/foundation/roadmap.md`

**Intent**: wykrycie i zgłoszenie czujnika bez stanu już działa, więc dla S-06 zostaje strefa.

**Contract**: w S-06, „Unknowns”, drugi punkt ma dosłownie brzmienie (końcówka „Owner” i „Block” w formacie całej roadmapy):

> - Czujnik, którego encja nie ma stanu albo jest niedostępna, na przykład dlatego, że jej integracja się nie załadowała: regulator traktuje go już jak czujnik bez odczytu, a po limicie ciszy zgłasza go w Naprawach. Dla tego kawałka zostaje tylko zachowanie strefy z takim czujnikiem. — Owner: plan. Block: no.

### Success Criteria:

#### Automated Verification:

- Pełny przebieg lintu, typów i testów przechodzi: `docker compose -f docker-compose.yaml run --rm ha-test`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Test nastawy przechodzi 100 razy na 100 przy ośmiu przebiegach naraz na czterech rdzeniach: `docker compose -f docker-compose.yaml run --rm ha-test sh -c 'seq 100 | xargs -P 8 -I{} pytest -q tests/test_services.py -k during_a_reload'` kończy się kodem 0 i 100 razy wypisuje „1 passed”
- Reguła N17 przypięta testami z kolumny „Testy miejsc” mapy, także dla milczącej innej encji urządzenia: nowe testy z punktu 2 padają na regule sprzed poprawki, a test tekstu z punktu 5 na tekście sprzed poprawki
- Test z punktu 4 pada, gdy wyładowanie wpisu usuwa zgłoszenia czujników (celowy błąd na kopii)
- Brzmienia z punktów 5–9 stoją w plikach dosłownie, a `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|pytania\.md|input-sources|\b[KNMPF][0-9]+\b)'` nie zwraca nic

#### Manual Verification:

- K22 — W testowym HA (`localhost:18123`), po restarcie `ha-dev`, przy limicie 15 minut i cyklu co minutę: czujnik testowy przełączony na „niedostępny” nie ma zgłoszenia przez pierwsze 10 minut, a po limicie ma je z nowym tekstem i zdaniem „The silence limit is now 15 min.”. Po zmianie limitu na 30 minut zgłoszenie zostaje i w następnym cyklu podaje 30 min. Po powrocie liczby znika w następnym cyklu

Krok ręczny wykonuje osobny tester. Nie odtwarza on samej przyczyny F1: pomocnik szablonu jest osobnym wpisem integracji, więc inne encje jego urządzenia nie liczą się jako znak życia („Manual Testing Steps”, punkt 3). Ten przypadek sprawdzają testy z punktu 2.

---

## Testing Strategy

### Poziomy testów

Źródło listy poziomów: `CLAUDE.md`, sekcja „Granice”, oraz `.claude/rules/integracja-ha.md`, sekcja „Testy”.

| Poziom | Decyzja | Faza |
|---|---|---|
| Testy w Dockerze (pytest-homeassistant w `ha-test`, z ruff, mypy i hassfest) | robimy: reguły bez Home Assistant (`tests/test_inputs.py`), model i formularze list (`tests/test_installation_model.py`, `tests/test_subentry_flows.py`, `tests/test_options_flow.py`), akcja (`tests/test_services.py`), ocena w cyklu (`tests/test_input_cycle.py`), historia (`tests/test_source_history.py`), ustawienia (`tests/test_parameters.py`, `tests/test_parameter_flow.py`), zgłoszenia (`tests/test_repairs.py`, `tests/test_sensor_issues.py`), teksty i układ pakietu (`tests/test_package.py`) | 2, 3, 4, 5 |
| Test manualny | robimy: `Manual Verification` faz; dokumenty czyta właściciel, panel testowego HA na `localhost:18123` sprawdza subagent-tester w Chrome | 1, 3, 4, 5 |

W mapie „jednostkowy” to test w Dockerze na czystych regułach, a „integracyjny” test w Dockerze z uruchomionym Home Assistant.

#### Przypadki zewnętrzne

Brak.

### Kryteria i testy

| Kryterium | Zachowanie (reguła biznesowa) | Skutek braku testu | Przypadki brzegowe z dziedziny | Poziom | Faza | Test |
|---|---|---|---|---|---|---|
| K1 | Administrator ustawia i zmienia kolejność źródeł, a inny zapis jej nie gubi | Zmiana nastawy albo nazwy strefy po cichu kasuje listę | klasy danych N1, N22, N23 | Testy w Dockerze, Test manualny | 3 | `tests/test_subentry_flows.py` testy zapisu list strefy i obiegu; `tests/test_options_flow.py` test list domu; `tests/test_services.py` test akcji przy zapisanych listach; Manual: K1 — kolejność i zmiana nastawy |
| K2 | Wygrywa pierwsze świeże i dość dobre źródło | Regulator steruje według gorszego albo martwego źródła | klasy danych N2 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy wyboru; `tests/test_input_cycle.py` test wyboru na stanach HA |
| K3 | Wejście ma wartość, jakość, czas i rodzaj źródła | Sterowanie i dane do uczenia dostają liczbę bez pochodzenia | klasy danych N3 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` test odczytu; `tests/test_input_cycle.py` test wyniku cyklu |
| K4 | Odczyt z urządzenia odświeża czujnik o stałej wartości | Sprawny czujnik wypada przy stałej temperaturze | klasy danych N4 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy wieku; `tests/test_input_cycle.py` test świeżej wilgotności przy starej temperaturze |
| K5 | Każda zmiana źródła jest zapisana i trwa po restarcie | Skoku wartości nie da się odróżnić od zmiany w domu | klasy danych N8 | Testy w Dockerze, Test manualny | 4 | `tests/test_source_history.py` testy zmian, restartu i limitu; Manual: K5 — przejście na drugi czujnik i powrót |
| K6 | Źródło innego rodzaju niż czujnik nigdy nie jest podane jako pomiar | Blokada zamyka albo zostawia zawór na podstawie szacunku | klasy danych N9 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` test pomiaru dla każdego rodzaju źródła; `tests/test_input_cycle.py` test pomiaru w wyniku cyklu |
| K7 | Każdy obieg ma własną listę wody, a nasłonecznienie jest jedno | Jeden obieg dostaje temperaturę wody drugiego | klasy danych N1 | Testy w Dockerze, Test manualny | 3 | `tests/test_installation_model.py` test wejść dwóch obiegów; Manual: K7 — listy dwóch obiegów i domu |
| K8 | Limit ciszy i próg jakości działają po zmianie bez przeładowania | Administrator zmienia limit, a regulator używa starego | klasy danych N7 | Testy w Dockerze, Test manualny | 4 | `tests/test_parameter_flow.py` test zapisu grupy; `tests/test_input_cycle.py` test nowego limitu w następnym cyklu; Manual: K8 — grupa źródeł wejść |
| K9 | Regulator nie dodaje niczego do stanów Home Assistant | Wartości wewnętrzne wyciekają do HA i rejestratora | klasy danych N10 | Testy w Dockerze, Test manualny | 4, 5 | `tests/test_input_cycle.py` i `tests/test_sensor_issues.py` testy zbioru stanów; Manual: K9 — lista stanów |
| K10 | Bez dobrego źródła wejście mówi „brak wartości”, a cykl działa | Regulator steruje według starej liczby | klasy danych N2 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy pustej listy i samych złych źródeł; `tests/test_input_cycle.py` test cyklu bez źródeł |
| K11 | Zepsute źródło jest pomijane i zgłoszone | Administrator nie wie, że lista ma martwą pozycję | klasy danych N11 | Testy w Dockerze, Test manualny | 3, 4, 5 | `tests/test_repairs.py` test pozycji listy; `tests/test_input_cycle.py` test pominięcia; `tests/test_sensor_issues.py` test encji usuniętej w trakcie; Manual: K11 — usunięty czujnik |
| K13 | Lepsze źródło wraca w najbliższym cyklu | Po wymianie baterii regulator zostaje przy gorszym źródle | klasy danych N2 | Testy w Dockerze | 2, 4 | `tests/test_input_cycle.py` test powrotu po jednym odczycie |
| K14 | Cisza dłuższa niż limit unieważnia odczyt | Zawór pracuje według temperatury sprzed wielu godzin | klasy danych N4 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy granicy limitu; `tests/test_input_cycle.py` test przejścia na drugie źródło po limicie |
| K15 | Bateria poniżej 5% daje zgłoszenie, wymiana je usuwa | Czujnik gaśnie bez ostrzeżenia | klasy danych N13 | Testy w Dockerze, Test manualny | 2, 5 | `tests/test_inputs.py` testy progu; `tests/test_sensor_issues.py` test zgłoszenia; Manual: K15 — 4%, 5% i 100% |
| K16 | Alarm obejmuje każdy czujnik regulatora, także rezerwę | Rozładowana rezerwa wychodzi na jaw dopiero, gdy jest potrzebna | klasy danych N16 | Testy w Dockerze | 4, 5 | `tests/test_sensor_issues.py` test rezerwy, czujnika strefy i czujnika bez roli |
| K17 | Wahania wokół 5% nie gaszą i nie zapalają alarmu na zmianę | Naprawy migają, więc administrator przestaje je czytać | klasy danych N14 | Testy w Dockerze, Test manualny | 2, 5 | `tests/test_inputs.py` test progu 20%; `tests/test_sensor_issues.py` test po restarcie i z „Ignoruj”; Manual: K17 — 6% i restart |
| K18 | Chwilowy brak odczytu baterii niczego nie zmienia | Alarm znika akurat wtedy, gdy czujnik gaśnie | klasy danych N15 | Testy w Dockerze | 2, 5 | `tests/test_inputs.py` i `tests/test_sensor_issues.py` testy braku odczytu i braku encji |
| K19 | Słaba bateria nie wyłącza czujnika | Regulator porzuca dobry pomiar za wcześnie | klasy danych N13 | Testy w Dockerze | 4, 5 | `tests/test_sensor_issues.py` test wybranego czujnika z baterią 3% |
| K21 | Źródło poniżej progu odpada, a próg 0 niczego nie odrzuca | Słaby szacunek steruje mimo ustawionego progu | klasy danych N6 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy progu; `tests/test_input_cycle.py` test progu z rejestru |
| K22 | Milczący czujnik ma zgłoszenie z nazwą do poprawnego, świeżego odczytu | Czujnik milczy miesiącami bez śladu | klasy danych N17 | Testy w Dockerze, Test manualny | 2, 4, 5 | `tests/test_inputs.py` testy reguły zgłoszenia; `tests/test_input_cycle.py` test czasu bez poprawnej liczby; `tests/test_sensor_issues.py` testy pojawienia się, trwania mimo „niedostępny” i zniknięcia; Manual: K22 — limit 15 minut |
| K26 | Stan bez poprawnej liczby odpada od razu | „Niedostępny” albo −127 °C trafia do sterowania | klasy danych N5 | Testy w Dockerze | 2, 4 | `tests/test_inputs.py` testy liczb i granic; `tests/test_input_cycle.py` testy jednostek i stanów HA |

Kryteria wyprowadzone (K12, K20, K23, K24, K25) nie wymagają wiersza. Pilnują ich reguły N1, N12, N16, N18 i N19 z mapy.

### Manual Testing Steps:

1. Przed fazą 3 kopia `.dev/ha-dev/config`. Po każdej zmianie kodu restart `ha-dev`, bo montuje katalog integracji tylko do odczytu.
2. Czujniki testowe to pomocniki szablonu dodane w panelu. Czujnik i jego bateria są przypisane do tego samego urządzenia (pole „Urządzenie” w formularzu pomocnika). Pomocnik szablonu sam nie tworzy urządzenia, więc trzeba wskazać istniejące. Testowy HA ma dziś trzy: Sun, Backup i Google Translate. Wartość zmienia się w formularzu pomocnika albo w Narzędziach deweloperskich.
3. Każdy pomocnik jest osobnym wpisem integracji, więc znakiem życia jest tylko on sam. Znaku życia z wilgotności tego samego urządzenia nie da się tak odtworzyć i sprawdzają go testy w Dockerze.
4. Kroki z `Manual Verification` faz, każdy ze zrzutem ekranu i wyciągiem z dziennika. Tester nie dotyka produkcyjnego Home Assistant ani prawdziwych zaworów.

## Performance Considerations

Ocena działa w pętli zdarzeń raz na cykl, domyślnie co 5 minut. Czyta tylko pamięć Home Assistant: dla każdego czujnika encje jego urządzenia i urządzenia nadrzędnego oraz ich stany. Liczba odczytów rośnie z liczbą czujników, a nie z czasem pracy. Szacunkowo przy 10 czujnikach i 10 encjach na urządzenie to około 100 odczytów stanu na cykl, bez dostępu do dysku. Czasu nie zmierzono; pomiar cyklu dodaje S-08.

Plik historii zapisuje się w całości, ale tylko przy zmianie źródła. Ma najwyżej 1000 zmian, szacunkowo do 300 kB, i ponad to nie rośnie. Czujnik odzywający się co 2,5 godziny daje około 19 zmian na dobę, więc sam zapełnia historię w około 52 dni i wypiera starsze zmiany.

## Migration Notes

Dane się nie przenoszą. Brak klucza listy to pusta lista, a nowe parametry mają wartości domyślne. Powrót do starszej wersji integracji gubi listę strefy albo obiegu przy pierwszym zapisie jej formularza, listy domu przy pierwszej zmianie nastawy, a czujnik nasłonecznienia wypada z modelu jako uszkodzone dane.

### Kroki wdrożeniowe

Brak. Zmiana nie wymaga działań poza kodem, a integracja działa na razie tylko na testowym HA.

## References

- Analiza: `context/changes/input-sources/analysis.md`
- Research: `context/changes/input-sources/research.md`
- Decyzje właściciela: `context/changes/input-sources/pytania.md` (P1 do P15)
- PRD: `context/foundation/prd.md` (FR-005, FR-007, FR-008, FR-013, pytanie 6)
- Roadmapa: `context/foundation/roadmap.md` (S-03, S-04, S-09)
- ADR: `docs/adr/0001-podmienialne-zrodla-wejsc.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`, `docs/adr/0003-rejestr-parametrow-pracy.md`
- Reguły: `.claude/rules/integracja-ha.md`
- Poprzedni plan: `context/archive/2026-12-23-parameter-registry/plan.md`
- Przelicznik luksów: https://ieee-dataport.org/open-access/conversion-guide-solar-irradiance-and-lux-illuminance

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Dokumenty: decyzje o źródłach wejść

#### Automated

- [x] 1.1 Nowe zdania nie odwołują się do plików spoza gita ani do numerów ze zmiany: `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|pytania\.md)'` nie zwraca nic, a `grep -nE '\.dev/|PM-[0-9]|input-sources|\b[KPNM][0-9]+\b' docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md` też nie — 47494e6
- [x] 1.2 Każdy wiersz tabeli „Dokumenty do poprawy” z `analysis.md` ma swoją zmianę w `git diff -- context/foundation docs/adr` — 47494e6

#### Manual

- [x] 1.3 Właściciel czyta ADR 0004 i zmienione miejsca PRD, roadmapy, opisu stosu i ADR 0001–0003 i potwierdza zgodność ze swoimi decyzjami — 47494e6

### Phase 2: Reguły oceny czujników i wyboru źródła

#### Automated

- [x] 2.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 99461c4
- [x] 2.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_inputs.py tests/test_package.py` — 99461c4
- [x] 2.3 Reguły N2, N3, N4, N5, N6, N9, N13, N14, N15, N17 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 99461c4

### Phase 3: Listy źródeł w formularzach i czujnik nasłonecznienia

#### Automated

- [x] 3.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — ff5885a
- [x] 3.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_installation_model.py tests/test_subentry_flows.py tests/test_options_flow.py tests/test_services.py tests/test_repairs.py tests/test_package.py tests/test_init.py tests/test_migration.py tests/test_parameter_flow.py` — ff5885a
- [x] 3.3 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — ff5885a
- [x] 3.4 Reguły N1, N9, N11, N12, N19, N20, N22, N23, N25 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — ff5885a

#### Manual

- [x] 3.5 K1 — W testowym HA lista podłogi strefy z dwoma czujnikami zachowuje kolejność wybierania po ponownym otwarciu i po restarcie, a odznaczenie i ponowne wybranie ją zmienia — ff5885a
- [x] 3.6 K7 — Dwa obiegi mają różne listy wody, a „Konfiguruj” ma jedną listę temperatury zewnętrznej i jedną nasłonecznienia — ff5885a
- [x] 3.7 K1 — Po zmianie nastawy w formularzu i akcją listy domu zostają bez zmian — ff5885a
- [x] 3.8 K11 — Po usunięciu czujnika z regulatora Naprawy pokazują zgłoszenie przy liście, która go używała, a po zapisaniu listy bez niego zgłoszenie znika — ff5885a
- [x] 3.9 K20 — Czujnika z pomieszczenia nie da się dodać do listy, a czujnika z listy do pomieszczenia; komunikat mówi dlaczego — ff5885a

### Phase 4: Ocena w cyklu, limit ciszy, progi jakości i historia zmian źródła

#### Automated

- [x] 4.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 8d255b2
- [x] 4.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_input_cycle.py tests/test_source_history.py tests/test_parameters.py tests/test_parameter_flow.py tests/test_package.py tests/test_init.py tests/test_subentry_flows.py tests/test_repairs.py tests/test_parameter_store.py` — 8d255b2
- [x] 4.3 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 8d255b2
- [x] 4.4 Reguły N2, N3, N4, N5, N6, N7, N8, N9, N10, N11, N16, N17, N21, N25, N26 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 8d255b2

#### Manual

- [x] 4.5 K8 — „Konfiguruj” ma grupę źródeł wejść tylko dla domu; limit ciszy 30 minut i próg 0,5 zapisują się bez przeładowania i są widoczne po restarcie testowego HA, a limit 10 minut jest odrzucony — 8d255b2
- [x] 4.6 K5 — Gdy pierwszy czujnik z listy staje się niedostępny, plik historii testowego HA dostaje jedną zmianę na drugi czujnik, a po powrocie pierwszego jedną zmianę z powrotem — 8d255b2
- [x] 4.7 K9 — Po kilku cyklach lista stanów testowego HA nie ma żadnego stanu regulatora, a dziennik nie ma wyjątków `predictive_regulator` — 8d255b2

### Phase 5: Zgłoszenia o ciszy i baterii

#### Automated

- [x] 5.1 Pełny przebieg lintu, typów i testów przechodzi, bo to ostatnia faza: `docker compose -f docker-compose.yaml run --rm ha-test` — c00d83f
- [x] 5.2 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — c00d83f
- [x] 5.3 Reguły N10, N11, N13, N14, N15, N16, N17, N18, N24 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — c00d83f

#### Manual

- [x] 5.4 K22 — Przy limicie 15 minut i cyklu co minutę czujnik testowy bez odczytów daje po limicie zgłoszenie ze swoją nazwą, a po nowym odczycie zgłoszenie znika w następnym cyklu — c00d83f
- [x] 5.5 K15 — Bateria testowa 4% przypisana do urządzenia czujnika daje zgłoszenie, 5% bez wcześniejszego alarmu go nie daje, a 100% je usuwa — c00d83f
- [x] 5.6 K17 — Przy trwającym zgłoszeniu bateria 6% go nie usuwa, a zignorowane zgłoszenie zostaje ukryte po zmianie konfiguracji i po restarcie testowego HA — c00d83f
- [x] 5.7 K25 — Usunięcie czujnika z regulatora usuwa oba jego zgłoszenia — c00d83f

### Phase 6: Poprawki przed MR (iteracja 1)

#### Automated

- [x] 6.1 Pełny przebieg lintu, typów i testów przechodzi: `docker compose -f docker-compose.yaml run --rm ha-test` — f647714
- [x] 6.2 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — f647714
- [x] 6.3 Test nastawy przechodzi 100 razy na 100 przy ośmiu przebiegach naraz na czterech rdzeniach: `docker compose -f docker-compose.yaml run --rm ha-test sh -c 'seq 100 | xargs -P 8 -I{} pytest -q tests/test_services.py -k during_a_reload'` kończy się kodem 0 i 100 razy wypisuje „1 passed” — f647714
- [x] 6.4 Reguła N17 przypięta testami z kolumny „Testy miejsc” mapy, także dla milczącej innej encji urządzenia: nowe testy z punktu 2 padają na regule sprzed poprawki, a test tekstu z punktu 5 na tekście sprzed poprawki — f647714
- [x] 6.5 Test z punktu 4 pada, gdy wyładowanie wpisu usuwa zgłoszenia czujników (celowy błąd na kopii) — f647714
- [x] 6.6 Brzmienia z punktów 5–9 stoją w plikach dosłownie, a `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|pytania\.md|input-sources|\b[KNMPF][0-9]+\b)'` nie zwraca nic — f647714

#### Manual

- [x] 6.7 K22 — W testowym HA (`localhost:18123`), po restarcie `ha-dev`, przy limicie 15 minut i cyklu co minutę: czujnik testowy przełączony na „niedostępny” nie ma zgłoszenia przez pierwsze 10 minut, a po limicie ma je z nowym tekstem i zdaniem „The silence limit is now 15 min.”. Po zmianie limitu na 30 minut zgłoszenie zostaje i w następnym cyklu podaje 30 min. Po powrocie liczby znika w następnym cyklu — f647714
