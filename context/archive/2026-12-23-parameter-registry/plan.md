# Rejestr parametrów pracy — plan implementacji

## Overview

Change type: feature

Administrator ustawia parametry pracy regulatora dla całego domu i osobno dla strefy. Każdy parametr ma wartość domyślną i rolę, a parametr uczony i hybrydowy ma też zakres. Rejestr zapisuje wersję, pochodzenie i maksymalny krok zmiany, a dojście wartości uczonej do granicy zakresu zgłasza administratorowi. Offset przechodzi z ustawień regulatora do rejestru i dostaje wartość dla strefy. Odpowiada kawałkowi S-02 (`parameter-registry`) w `context/foundation/roadmap.md`, wymagania PRD FR-005 i FR-028.

## Current State Analysis

- Rejestru nie ma. Odstęp cyklu jest stałą 5 min z komentarzem, że zastąpi ją rejestr ([const.py:16](custom_components/predictive_regulator/const.py:16)).
- Offset wspólny jest w opcjach wpisu razem z nastawą główną. Oba czyta `read_settings`, a uszkodzona wartość jednego zastępuje domyślnymi wszystkie ustawienia ([installation.py:180](custom_components/predictive_regulator/installation.py:180), [installation.py:666](custom_components/predictive_regulator/installation.py:666)).
- Akcja „ustaw nastawę” zapisuje opcje razem z offsetem i odmawia, gdy zapisana granica offsetu jest uszkodzona ([__init__.py](custom_components/predictive_regulator/__init__.py)).
- Formularz „Konfiguruj” ma jeden krok z trzema polami ([config_flow.py](custom_components/predictive_regulator/config_flow.py)).
- Każda zmiana opcji albo podwpisu przeładowuje wpis i zeruje stan w pamięci (ADR 0002).
- Strefa jest podwpisem ze stałym `subentry_id`, więc wartość dla strefy może się do niego odwołać (ADR 0002).
- `Store` na rejestr parametrów jest rozstrzygnięty w `context/foundation/tech-stack.md` i w `.claude/rules/integracja-ha.md`. ADR 0002 zostawia otwarte miejsce zapisu offsetu po przeniesieniu.
- PRD podaje wartości albo zakresy dla części parametrów. Dla pozostałych (pytanie otwarte 8) wartości nie ma.
- Wartość ustalona: opóźnienie zaworu, tolerancja, offset, minimalna długość pulsu (20 min, do potwierdzenia). Sam zakres, bez wartości początkowej: czas nagrzewania, czas stygnięcia, horyzont przewidywania. Odstęp cyklu ma 5 min w kodzie, a w PRD jest „do ustalenia”.
- Bez wartości: górna granica bezpieczeństwa, minimalne czasy pracy i limit zmian zaworu, próg weta, pochodna podstawy, współczynniki odczuwalnej, odstęp i długość ochrony masy. Dla pochodnej i współczynników nieustalony jest też kształt parametru, bo nie ma jeszcze wzoru.
- Histereza podstawy i dopuszczalny wiek odczytu występują w US-01 i US-03, ale nie ma ich w tabeli parametrów PRD ani w pytaniu otwartym 8.

Fakty z obrazu HA 2026.12.2 (ścieżki względem `homeassistant/`):

- Uszkodzony plik `Store`: HA zmienia mu nazwę na `.corrupt.<czas>`, zgłasza to w Naprawach, a `async_load` zwraca `None`, tak samo jak przy braku pliku (`helpers/storage.py:426-478`). Dotyczy to tylko treści, która nie jest JSON-em; JSON o złej budowie rzuca wyjątek (`:477-488`). Nowszy major to wyjątek, plik zostaje (`:489-493`). Błąd zapisu jest tylko logowany (`:641-644`), poza błędem utworzenia katalogu (`:274`).
- `Store` niesie `TypedDict`, nie dataclass. Danych z dysku nic nie sprawdza, więc sprawdza je integracja. Pod mypy przechodzi zapis `s: Store[TD] = Store(hass, 1, "k")`, a `Store[TD](...)` nie.
- Formularz opcji może mieć menu i kolejne kroki (`data_entry_flow.py:940-966`). Tytuł menu nie przyjmuje zmiennych tekstów. Zakończenie z opcjami równymi zapisanym nie woła słuchacza zmian (`config_entries.py:2867-2878`), więc zapis samego rejestru nie przeładowuje wpisu.
- Przepływ opcji otwiera tylko administrator, kontrola jest w warstwie HTTP (`components/config/config_entries.py:285-325`).
- `async_migrate_entry` działa przed `async_setup_entry` i dostaje zwykłe `hass`. Zapis do `Store` w migracji nie jest cofany przy błędzie; próby w teście nie było.
- `async_remove_entry` jest wołane także dla wpisu niezaładowanego (`config_entries.py:2425-2432`).
- Po usunięciu podwpisu słuchacz zmian widzi wpis już bez niego, ale nie wie, co usunięto. Usunięcia przy wpisie niezaładowanym nie zobaczy, więc osierocone wartości stref trzeba czyścić przy starcie wpisu.
- Zmiana odstępu cyklu wymaga anulowania timera i ponownej rejestracji (`helpers/event.py:1469-1537`).
- Kopia zapasowa rdzenia obejmuje `.storage` (`components/backup/const.py:16-33`). Kopia Supervisora: niesprawdzone.

## Desired End State

Administrator w „Konfiguruj” ustawia nastawę, parametry domu i parametry wybranej strefy. Zmiana działa od razu, bez przeładowania wpisu, i trwa po restarcie HA.

- E1 — Administrator zmienia dowolny parametr z tabeli wartości dla domu. Regulator używa nowej wartości od razu i po restarcie HA.
- E2 — Strefa może mieć własną wartość każdego parametru poza odstępem cyklu. Puste pole oznacza wartość domu i idzie za jej późniejszą zmianą.
- E3 — Wartość spoza dozwolonego przedziału, spoza zakresu albo poza krokiem pola nie zapisuje się.
- E4 — Wartości, które się wykluczają, nie zapisują się, a komunikat mówi, z czym się kłócą i w której strefie. Dotyczy to też zmiany nastawy w formularzu i akcją. Wyjątki: nowy zakres może przesunąć wartość uczoną w parze, która była sprzeczna już wcześniej, nawet gdy to pogłębia sprzeczność, a gdy dwa pola mają ten sam rodzaj błędu z inną liczbą albo strefą, drugie dostaje ogólny tekst, że też jest odrzucone, i powód widać po poprawieniu pierwszego [właściciel, czat, 2026-12-23].
- E5 — Offset zapisany przed aktualizacją ma tę samą wartość po niej, tylko w parametrach domu. Strefa może mieć własny offset.
- E6 — Każdy zapis, który coś zmienia, ma w rejestrze numer wersji, czas, pochodzenie oraz starą i nową wartość i zakres. Wyjątek: wpis o uszkodzonych danych nie ma starej wartości ani zakresu, bo nie da się ich odczytać, a wpis o strefie uszkodzonej w całości nie ma też nazwy parametru [właściciel, czat, 2026-12-24].
- E7 — Wartość uczona nie wychodzi poza zakres ani nie zmienia się o więcej niż największy krok. Jej dojście do granicy widać w Naprawach. Wyjątek: gdy administrator zawęża zakres, wartość przechodzi od razu na najbliższą granicę, także o więcej niż największy krok, na przykład z 80 na 70 minut przy nowym zakresie 60–70 i kroku 5 [właściciel, czat, 2026-12-24].
- E8 — Uszkodzony rejestr nie zatrzymuje regulatora. Wyjątki są dwa. Przy pliku z nowszej wersji integracji start kończy się czytelnym błędem, a plik zostaje nietknięty. Przy błędzie dysku w czasie odczytu pliku albo przenoszenia offsetu start jest wstrzymany, a HA ponawia go sam [właściciel, czat, 2026-12-24]. Uszkodzona pozycja działa jak brak własnej wartości, a administrator widzi zgłoszenie.
- E9 — Po usunięciu strefy znikają jej wartości. Usunięcie wpisu usuwa rejestr.
- E10 — Zmiana odstępu cyklu działa bez restartu HA.

### Technical criteria (added by this plan)

- Katalog i reguły rejestru nie importują `homeassistant`, nie rzucają wyjątku na żadnych danych i mają wejście oraz wynik bez `Any`.
- `cast(` występuje w `custom_components/` tylko w `schema.py`. Kod nie dodaje `# type: ignore`.
- Integracja nadal nie tworzy encji ani stanów.
- ruff, mypy strict, pytest i hassfest przechodzą w kontenerach.

## Mapa zmiany

> Zbudowana przez agenta `plan-mapa` (2026-12-23), bez listy plików gałęzi: praca idzie wprost na gałęzi docelowej `main`. Tylko tabele i punkty, bez pól wyboru: stan pracy jest w `## Progress`. `R/` oznacza `custom_components/predictive_regulator/`.

### Reguły

| ID | Reguła | Zakres | Źródło | Miejsca, które jej pilnują | Klasy danych testowych | Faza | Największa wartość pośrednia | Odczyt z kilku źródeł | Dowód przesłanki | Testy miejsc |
|---|---|---|---|---|---|---|---|---|---|---|
| N1 | Obowiązuje wartość strefy, potem domu, potem domyślna. Zapisane są tylko odstępstwa. Strefa zachowuje każdą wpisaną wartość, także równą domyślnej. W domu jest jeden wyjątek: wartość uczona zostaje zapisana także wtedy, gdy jest równa domyślnej, bo bez niej nie widać dojścia do granicy, na której leży wartość domyślna. Puste pole strefy oznacza wartość domu. Odstęp cyklu nie ma wartości strefy. | wprowadzana | FR-005 (`context/foundation/prd.md:118`); decyzje właściciela z 2026-12-23 | nowe: reguły rejestru, formularz domu, formularz strefy | strefa równa domyślnej przy innej wartości domu; strefa równa domowi, potem zmiana domu; wartość 0 obok braku wartości; formularz strefy wysłany bez zmian nie zamraża dziedziczenia; formularz domu z domyślnymi nic nie zapisuje; dwie strefy, odstępstwo w jednej | 2, 4, 5 | — | tak | — | reguły rejestru → `tests/test_parameters.py` · Docker · faza 2; formularz domu → `tests/test_parameter_flow.py` · Docker · faza 4; formularz strefy → `tests/test_parameter_flow.py` · Docker · faza 5 |
| N2 | Wartość z formularza i z pliku jest liczbą (nie bool, nie NaN), w dozwolonym przedziale i na kroku swojego parametru. Zakres uczony leży w granicach skrajnych, dolna granica jest nie wyższa niż górna, a obowiązująca wartość leży w obowiązującym zakresie, w domu i w każdej strefie, także gdy strefa bierze jedno z domu, a drugie ma własne. Naruszenie obecne wcześniej nie blokuje innych parametrów i jest w Naprawach. | wprowadzana | FR-004, FR-005 (`prd.md:117-118`); wzorzec `R/installation.py:162-177` | nowe: katalog, odczyt pliku, kroki formularza; `R/installation.py:146-177` dostaje krok jako parametr i służy nastawie i parametrom | krok inny niż 0,1: 0,15 i 0,03; suma 0,1+0,2; NaN; `True`; granica przedziału i krok za nią; dolna powyżej górnej; 1,5 h przy kroku 0,5 h; zakres strefy 80–90 przy wartości 75 z domu; zmiana wartości domu poza zakres strefy; zawężenie zakresu domu, z którego wypada własna wartość strefy; uszkodzona wartość domu zostawia dwie strefy poza ich zakresami: zapis innego parametru i naprawa jednej strefy przechodzą; uczona zmiana domu przy węższym zakresie strefy | 2, 3, 4, 5, 6 | — | nie | krok 0,1 jest dziś stałą wspólną: `R/const.py:68-70` | katalog i reguły → `tests/test_parameters.py` · Docker · faza 2; odczyt pliku → `tests/test_parameter_store.py` · Docker · faza 3; formularze → `tests/test_parameter_flow.py` · Docker · fazy 4 i 5; zgłoszenie → `tests/test_repairs.py` · Docker · faza 6 |
| N3 | Wartość uczona zostaje w zakresie, a jedna zmiana nie przekracza największego kroku. Uczenie wartości, która już leży poza swoim zakresem, jest odrzucane, dopóki administrator nie poprawi wartości albo zakresu. Uczona wartość domu nie oddala się od własnego zakresu strefy, która ją dziedziczy i już jest poza nim. Parametr twardy nie przyjmuje zapisu uczonego. Krok nie ogranicza administratora. | wprowadzana | FR-005 (`prd.md:118`), `prd.md:205`; założenie o kroku; decyzje [właściciel, czat, 2026-12-23] | nowe: zapis uczony w regułach rejestru | krok dokładnie równy największemu i o jeden krok katalogu większy; strefa bez własnej wartości, krok liczony od odziedziczonej; parametr twardy; administrator zmienia o cały zakres; wartość poniżej i powyżej swojego zakresu; strefa poza własnym zakresem, ruch domu w jej stronę, w przeciwną i ponad cały jej zakres; dwie strefy z zakresami po przeciwnych stronach | 2 | wartość plus krok, rzędu 10^2, float; bez wzrostu w czasie | nie | — | zapis uczony → `tests/test_parameters.py` · Docker · faza 2 |
| N4 | Dojście wartości uczonej do granicy zakresu daje zgłoszenie w Naprawach. Przetrwa ono przeładowanie i restart, a znika, gdy warunek ustaje. Wartość administratora go nie wywołuje. Gdy uczenie od początku celuje poza granicę, na której wartość już leży, a miejsce nie ma własnej wartości, zapisuje ją jako własną, wyuczoną, więc zgłoszenie też powstaje. Strefa przestaje wtedy iść za domem do wyczyszczenia pola [właściciel, czat, 2026-12-24]. | wprowadzana | FR-028 (`prd.md:164`) | nowe: ocena granic przy starcie i po każdym zapisie; `R/__init__.py:299-312` nie może go usuwać | dolna i górna granica; suma kroków z błędem float; dom i dwie strefy naraz; odejście od granicy; przeładowanie i restart; usunięta strefa; administrator zmienia sam zakres wartości uczonej, potem drugie zawężenie; uczona wartość domu zatrzymana zakresem strefy; wartość na granicy skrajnej, także w zakresie rozszerzonym do skraju, w domu i w strefie; uczenie, które od początku celuje poza granicę, na której leży wartość, w domu i w strefie bez własnej wartości; cel równy granicy; strefa, która bierze wartość domyślną, wpisaną w domu albo wyuczoną w domu; tekst zgłoszenia o granicy podaje wartość i nie mówi, że regulator ją do niej doprowadził, dla czterech rodzajów granicy, w domu i w strefie | 6, 7, 8 | — | tak | sprzątanie obejmuje tylko przedrostek `item_`: `R/__init__.py:306-312` | ocena granic przy starcie i po zapisie → `tests/test_repairs.py` · Docker · fazy 6, 7 i 8; zapis uczony wartości na granicy → `tests/test_parameters.py` · Docker · faza 8; teksty zgłoszeń o granicy → `tests/test_package.py` · Docker · faza 8 |
| N5 | Każdy zapis, który coś zmienia, podnosi wersję o 1 i dopisuje historię z pochodzeniem. Zapis bez zmiany nie podnosi wersji. Pominięcie uszkodzonych pozycji przy odczycie, także całej strefy, tworzy jedną nową wersję z pochodzeniem `damaged`, a ta sama uszkodzona pozycja nie podnosi jej drugi raz. Identyfikator rejestru jest stały między startami. Jeden zestaw zapisanych wartości oznacza identyfikator, numer i czas powstania wersji razem. Sam numer może się powtórzyć, gdy integracja startuje ze starszego pliku, po nieudanym zapisie albo po przywróceniu kopii zapasowej. | wprowadzana | FR-005 (`prd.md:118`); założenia o wersji i historii; decyzje [właściciel, czat, 2026-12-23 i 2026-12-24] | nowe: reguły rejestru, zapis w `Store` | kilka uszkodzonych pozycji i cała strefa przy jednym odczycie; drugi start po uszkodzeniu; formularz bez zmian; jeden krok zmienia kilka parametrów, a wersja rośnie o 1; usunięcie wartości strefy; czyszczenie usuniętej strefy; migracja; restart zachowuje wersję i identyfikator, także gdy nic jeszcze nie zmieniono; zmiana samego zakresu; 1001. wpis historii; nieudany zapis, ponowny start i inna zmiana; kilka nieudanych zapisów z rzędu; dwie zmiany w tej samej chwili; cofnięty zegar; wersja 0; uszkodzony ostatni wpis historii | 2, 3, 8 | historia do 1000 wpisów, ok. 150 kB | nie | — | reguły rejestru → `tests/test_parameters.py` · Docker · fazy 2 i 8; zapis i odczyt pliku → `tests/test_parameter_store.py` · Docker · fazy 3 i 8 |
| N6 | Wartości ma tylko strefa, która istnieje jako podwpis, także gdy wypadła z modelu. Zapis dla usuniętej strefy jest odrzucany, a osierocone wartości usuwa start wpisu. | wprowadzana | ADR 0002 punkt 4; podejście | nowe: czyszczenie w `async_setup_entry`, krok strefy w formularzu | strefa bez obiegu zachowuje wartości; usunięta przy otwartym formularzu; usunięta przy niezaładowanym wpisie; brak stref | 3, 5 | — | tak | model pomija strefę bez obiegu, więc czyścić trzeba po podwpisach: `R/installation.py:703-717` | czyszczenie przy starcie → `tests/test_parameter_store.py` · Docker · faza 3; krok strefy → `tests/test_parameter_flow.py` · Docker · faza 5 |
| N7 | Offset ma jedno miejsce, rejestr. Zapisana wartość przechodzi bez zmiany, a opcje, model, formularz nastawy i akcja przestają go czytać i zapisywać. | zmieniana | S-02 (`context/foundation/roadmap.md:119`); PRD, pytanie otwarte 21 | nowe: `async_migrate_entry`; `R/const.py:38-63,130-135`, `R/installation.py:139-220,680-689`, `R/models.py:15-23`, `R/__init__.py:131-153`, `R/config_flow.py:110-144`, `R/schema.py:84-90` | brak opcji; offset inny niż domyślny i równy domyślnemu; jeden klucz; uszkodzony offset przy poprawnym drugim; uszkodzona nastawa przy poprawnym offsecie; migracja dwa razy; pierwszy zapis rejestru pada, a ponowienie przenosi offset; offset równy domyślnemu | 4 | — | nie | offset czytają tylko te pliki (Grep agenta w `R/`) | migracja → `tests/test_migration.py` · Docker · faza 4; formularz nastawy → `tests/test_options_flow.py` · Docker · faza 4; akcja → `tests/test_services.py` · Docker · faza 4; model → `tests/test_installation_model.py` · Docker · faza 4 |
| N8 | Zapis nie może wprowadzić ani zmienić sprzecznej pary, także na wartościach obowiązujących w strefie. Para porównuje same wartości, więc sprzeczność obecna wcześniej nie blokuje zmiany zakresu ani innych parametrów i jest w Naprawach. Wyjątek od zakazu zmiany pary: nowy zakres przesuwa wartość uczoną na granicę także w parze, która była sprzeczna już wcześniej, nawet gdy to pogłębia sprzeczność [właściciel, czat, 2026-12-23]. Pary: granica bezpieczeństwa wobec nastawy, długość ochrony masy wobec minimalnego pulsu, próg weta wobec tolerancji. | wprowadzana | próg weta: `prd.md:204`; pozostałe pary: decyzja [właściciel, czat, 2026-12-23] | nowe: reguły rejestru, formularze, akcja „ustaw nastawę” | granica 23,0 przy nastawie 23,5; granica równa nastawie; puls 60 min przy ochronie 20 min; próg 0,5 przy tolerancji 0,1; zmiana domu psuje parę tylko w strefie; zmiana tolerancji przy istniejącej sprzeczności pulsu i ochrony masy przechodzi; zmiana samego zakresu ochrony masy przy tej sprzeczności przechodzi, w domu i w strefie, także gdy przesuwa wartość uczoną bliżej zgody albo dalej od niej; zakres, który przesunięciem tworzy nową sprzeczność, jest odrzucany; wartość wpisana razem z zakresem jest odrzucana, gdy sprzeczność zostaje; wyjście ze sprzeczności jednym zapisem; uczenie poza granicę, na której wartość już leży, przy sprzeczności w domu, tylko w strefie i odziedziczonej z domu; wartość strefy zapisana przez uczenie blokuje minimalny puls domu, a po wyczyszczeniu pola już nie | 2, 4, 5, 6, 8 | — | tak | przedziały z tabeli wartości się krzyżują | reguły rejestru → `tests/test_parameters.py` · Docker · fazy 2 i 8; formularz domu → `tests/test_parameter_flow.py` · Docker · faza 4; formularz nastawy → `tests/test_options_flow.py` · Docker · faza 4; akcja → `tests/test_services.py` · Docker · faza 4; formularz strefy → `tests/test_parameter_flow.py` · Docker · faza 5; zgłoszenie → `tests/test_repairs.py` · Docker · faza 6 |
| N9 | Uszkodzona zapisana wartość działa jak brak własnej wartości. Administrator widzi ją w Naprawach i przy polu, dopóki sam nie zatwierdzi tego parametru. Strefa uszkodzona w całości przepada sama, a dom i pozostałe strefy zostają. Widać ją w Naprawach do zatwierdzenia dowolnej grupy parametrów tej strefy albo do usunięcia strefy. Brak całej sekcji domu albo stref to plik o złej budowie. Odtworzenie całego pliku o złej budowie widać w Naprawach, dopóki administrator nie zatwierdzi grupy parametrów domu. Uszkodzenie znalezione przy odczycie pliku odkrywa zgłoszenie, które administrator zignorował. Uszkodzenie, które jest już w pliku na liście albo w nazwie odłożonego pliku, go nie odkrywa. Dlatego przy pliku, którego nie da się zapisać, zignorowane zgłoszenie wraca po każdym uruchomieniu HA. Przyjęte ograniczenie: zanik zasilania w ciągu około 3 minut od startu może zostawić nowe uszkodzenie ukryte. | wprowadzana | FR-005; ADR 0002 punkt 6 (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:32`); decyzje [właściciel, czat, 2026-12-23 i 2026-12-24] | nowe: lista uszkodzonych w magazynie, formularz domu, formularz strefy, zgłoszenie, odczyt pliku, który kasuje zignorowane zgłoszenie | strefa uszkodzona w całości przy zmienionej granicy bezpieczeństwa domu i dobrej drugiej strefie; plik bez sekcji domu i plik bez sekcji stref; uszkodzona wartość i osierocona strefa przy tym samym starcie; zapis uczony innego parametru; zatwierdzenie pokazanej wartości bez zmiany; zatwierdzenie innej grupy; uszkodzona wartość strefy przy dobrej wartości domu; usunięta strefa z uszkodzoną wartością; parametr nieznany katalogowi i odstęp cyklu zapisany przy strefie nie trafiają na listę; plik o złej budowie, potem przeładowanie; plik o złej budowie wykryty w migracji; zignorowane zgłoszenie bez nowego uszkodzenia, z nową uszkodzoną wartością i z nowym plikiem o złej budowie, przy starcie i w migracji; strefa uszkodzona w całości przy zignorowanym zgłoszeniu; nowa uszkodzona wartość przy zignorowanym zgłoszeniu w pliku, którego nie da się zapisać; znak uszkodzenia przy polu ma inny tekst w strefie niż w domu, także po odrzuconym zapisie | 3, 4, 5, 6, 7 | — | tak | — | magazyn → `tests/test_parameter_store.py` · Docker · faza 3; formularze → `tests/test_parameter_flow.py` · Docker · fazy 4, 5 i 7; zgłoszenie → `tests/test_repairs.py` · Docker · faza 6; odczyt kasujący zignorowane zgłoszenie → `tests/test_repairs.py` · Docker · faza 7 |
| N10 | Administrator rozszerza zakres wartości uczonej najwyżej do granic skrajnych parametru, w domu i w strefie. | wprowadzana | decyzja [właściciel, czat, 2026-12-23]; `prd.md:205` | nowe: katalog, reguły rejestru, formularz domu, formularz strefy | granica skrajna równo i krok za nią, z obu stron; zakres strefy szerszy niż zakres domu, ale w granicach skrajnych; zakres z pliku poza granicami trafia na listę uszkodzonych | 2, 4, 5 | — | nie | — | reguły → `tests/test_parameters.py` · Docker · faza 2; formularze → `tests/test_parameter_flow.py` · Docker · fazy 4 i 5 |
| N11 | Gdy wpis nie jest załadowany, „Konfiguruj” kończy się komunikatem i niczego nie zapisuje. | wprowadzana | decyzja [właściciel, czat, 2026-12-23]; wzorzec akcji `R/__init__.py:134-138` | nowe: krok `init` i kroki zapisu w `R/config_flow.py` | wpis, który nie wystartował; wpis wyładowany; wpis wyładowany po otwarciu formularza, przed zapisem; wpis załadowany ponownie przy otwartym formularzu | 4, 5 | — | nie | — | `tests/test_options_flow.py` · Docker · faza 4 (nastawa); `tests/test_parameter_flow.py` · Docker · fazy 4 i 5 (parametry domu i strefy) |

### Operacje, które zmieniają dane reguł

| ID | Operacja | Zakres | Gdzie | Dotyczy | Przelicza | Rozstrzygnięcie | Warunek wyzwolenia wobec rodzeństwa | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|
| M1 | usunięcie strefy, wpis załadowany albo nie | zmieniana | przeładowanie `R/__init__.py:195-197,315-319` | N1, N4, N5, N6 | tak | faza 3: czyszczenie przy każdym starcie; faza 6: znika też zgłoszenie granicy | przy każdym starcie, jak zgłoszenia pozycji `R/__init__.py:187` | słuchacz działa tylko przy załadowanym wpisie: `R/__init__.py:197` |
| M2 | usunięcie obiegu strefy | zmieniana | `R/installation.py:703-717` | N6 | tak | faza 3: wartości strefy zostają | — | strefa nadal jest podwpisem |
| M3 | usunięcie wpisu i ponowne dodanie | wprowadzana | nowe: `async_remove_entry` | N1, N4, N5 | tak | faza 3: znika plik rejestru; faza 6: znikają zgłoszenia; nowy wpis zaczyna z nowym identyfikatorem rejestru | — | — |
| M4 | zapis parametrów strefy, także wyczyszczenie pola | wprowadzana | nowe: krok formularza | N1, N2, N4, N5, N8 | tak | faza 5 | bez przeładowania wpisu, inaczej niż nastawa | — |
| M5 | zmiana wartości albo zakresu domu przy strefach dziedziczących | wprowadzana | nowe: krok formularza | N1, N2, N4, N8 | tak | fazy 2 i 4: strefa czyta wartość domu na bieżąco, a zmiana domu, która nie mieści się w zakresie strefy, jest odrzucana z nazwą strefy; faza 5: test z własnym zakresem strefy; faza 6: ocena granic obejmuje wszystkie strefy po każdym zapisie | — | — |
| M6 | zawężenie zakresu tak, że istniejąca wartość z niego wypada | wprowadzana | nowe: krok formularza | N2, N3, N4 | tak | reguła w fazie 2, formularz domu w fazie 4, formularz strefy w fazie 5: wartość uczona przechodzi na najbliższą granicę, zostaje uczona i jest zgłoszona; gdy przesunięta wartość domu wypada poza własny zakres strefy, zapis jest odrzucany z nazwą strefy; wartość wpisana przez administratora w strefie blokuje zapis, a błąd nazywa strefę | — | — |
| M7 | zapis wartości uczonej, dziś tylko z testów | wprowadzana | nowe: reguły rejestru | N1, N2, N3, N4, N5, N8 | tak | faza 2: wartość domu nie wychodzi poza własny zakres strefy, która ją dziedziczy, a gdy już jest poza nim, nie oddala się od niego; dwie strefy z zakresami po przeciwnych stronach zatrzymują uczenie domu całkiem, co jest przyjętym skutkiem; zgłoszenie w fazie 6; faza 8: wartość na granicy zapisuje się jako własna, więc strefa przestaje iść za domem i może zablokować inne ustawienie domu | — | — |
| M8 | przeładowanie albo inny zapis przy otwartym formularzu | wprowadzana | `R/__init__.py:184-185` | N1, N5, N6 | tak | faza 4 i 5: zapis bierze bieżący rejestr i zmienia tylko pola, które administrator zmienił | — | `runtime_data` powstaje od nowa przy każdym starcie |
| M9 | uszkodzony albo częściowo błędny plik rejestru | wprowadzana | nowe: odczyt w `async_setup_entry` | N1, N2, N5, N9 | tak | faza 3: błędna pozycja i strefa uszkodzona w całości pomijają tylko siebie, a wszystko, co pominął jeden odczyt, daje jedną nową wersję; plik, którego treść nie jest JSON-em albo ma złą budowę, daje wartości domyślne i nowy identyfikator rejestru; faza 6: zgłoszenie | — | zły JSON: `helpers/storage.py:426-474`; zła koperta rzuca `KeyError`, `TypeError` albo `NotImplementedError`: `:477-513`; zawartości `data` HA nie sprawdza: `:484-488`, obraz 2026.12.2 |
| M10 | migracja offsetu | wprowadzana | nowe: `async_migrate_entry` | N5, N7 | tak | faza 4 | — | — |
| M11 | zmiana nastawy głównej w formularzu i akcją | zmieniana | `R/__init__.py:131-153`, `R/config_flow.py:116-131` | N7, N8 | nie | faza 4: formularz i akcja odrzucają nastawę, która nie jest niższa od granicy bezpieczeństwa domu albo strefy | — | czytają tylko opcje wpisu |
| M12 | aktualizacja zmienia wartość domyślną, przedział albo usuwa parametr | wprowadzana | nowe: katalog | N1, N2 | tak | faza 2: nowa domyślna obowiązuje tam, gdzie nie ma własnej wartości; wartość spoza nowego przedziału jest pomijana jak uszkodzona; usunięty parametr jest pomijany z wpisem w logu | — | — |

### Miejsca wpięcia i ścieżki błędu

| ID | Gdzie nowy kod wchodzi | Co dzieje się po nim | Skutek wyjątku | Rozstrzygnięcie | Kto tworzy, zmienia i usuwa rekord | Dowód przesłanki |
|---|---|---|---|---|---|---|
| P1 | `async_setup_entry` `R/__init__.py:172-208`, odczyt rejestru przed startem cyklu | model, zgłoszenia, słuchacz, timer | wpis nie startuje | faza 3: plik z nowszej wersji integracji zatrzymuje start z czytelnym błędem i zostaje nietknięty; błąd odczytu dysku ponawia start; uszkodzony plik nie zatrzymuje startu | — | `helpers/storage.py:475-493` |
| P2 | `async_step_init` `R/config_flow.py:116-144` staje się menu | nastawa zapisuje opcje, parametry zapisują rejestr i kończą z niezmienionymi opcjami | błąd zostaje w oknie formularza | faza 4: przy niezaładowanym wpisie całe „Konfiguruj” kończy się komunikatem, tak jak dziś akcja „ustaw nastawę” | — | — |
| P3 | nowe: `async_migrate_entry` przed `async_setup_entry` | podniesienie wersji wpisu, potem start | wpis nie startuje, stan błędu migracji | faza 4: offset znika z opcji dopiero po ponownym odczycie zapisanego pliku; przy niezgodności i błędzie dysku migracja rzuca `ConfigEntryNotReady`, opcje zostają, a HA ponawia start | — | błąd zapisu `Store` jest tylko logowany (`helpers/storage.py:641-644`), poza błędem utworzenia katalogu (`:274`); stan `MIGRATION_ERROR` nie pozwala na przeładowanie, a `ConfigEntryNotReady` daje ponowienie (`config_entries.py`, `async_setup`) |
| P4 | nowe: `async_remove_entry` | nic | HA tylko loguje wyjątek, wpis jest usunięty | faza 3: wystarcza log | — | `config_entries.py:1233-1242` |
| P5 | timer cyklu `R/__init__.py:199-208` | kolejne cykle | wpis bez cyklu | faza 3: nowy timer powstaje przed anulowaniem starego; następny cykl liczy się od zapisu | — | — |
| P6 | `build_model` i `read_settings` bez offsetu `R/installation.py:139-220,666-689` | model budowany raz na start | funkcje nie rzucają | faza 4 | — | — |
| P7 | akcja „ustaw nastawę” `R/__init__.py:131-153` | zapis opcji, przeładowanie | błąd trafia do wywołującego | faza 4: znika odmowa z powodu uszkodzonego offsetu | — | — |
| P8 | zgłoszenie granicy obok zgłoszeń pozycji `R/__init__.py:187-194,270-312` | start cyklu | wyjątek przerwałby start | faza 6: osobny przedrostek zgłoszeń | — | — |

### Wiedza do zastosowania

- Reguły bez `hass`, które na złych danych nie rzucają i zwracają błędne klucze, mają wzorzec w `R/installation.py:180-199`.
- Cały `Any` z API HA, także z `Store` i menu, przechodzi przez `R/schema.py` (ADR 0002 punkt 8).
- Formularz pokazuje uszkodzoną wartość już przy otwarciu: domyślna i błąd przy polu (`R/config_flow.py:132-144`).
- Pozycja usunięta przy otwartym formularzu: nie podpowiadać i nie zapisywać (`R/config_flow.py:153-169`).
- Zgłoszenia są nietrwałe, odtwarzane przy starcie i usuwane przy wyładowaniu (`R/__init__.py:189-194`).
- Test tłumaczeń wymaga dokładnych zbiorów kluczy, więc menu, kroki, błędy i zgłoszenia zmieniają `tests/test_package.py:214-261`.

### Luki rozstrzygnięte w planowaniu

Rozstrzygnięcia techniczne podjęte w planowaniu są w kolumnach „Rozstrzygnięcie” i w założeniach do akceptacji. Odpowiedzi właściciela:

- Które parametry obejmuje rejestr? — Wszystkie od razu (2026-12-23).
- Czy wartości z tabeli są przyjęte? — Tak, jako tymczasowe domyślne, zmieniane w formularzu (2026-12-23).
- Co zrobić ze sprzecznymi wartościami: granica bezpieczeństwa nie wyższa niż nastawa, ochrona masy krótsza niż minimalny puls, próg weta większy niż tolerancja? — Odrzucać zapis i podać, z czym wartość się kłóci, także przy zmianie nastawy i gdy zmiana domu psuje parę w strefie (2026-12-23).

## What We're NOT Doing

- Użycie parametrów w sterowaniu (podstawa, blokada, limity zaworu, ochrona masy, temperatura odczuwalna) · powód: robią to kawałki S-04, S-07 i S-09 roadmapy, tu z rejestru korzysta tylko odstęp cyklu · zamyka: brak wpływu nowych parametrów na zawór po tej zmianie · nie obejmuje: ostatecznego kształtu parametrów, dla których nie ma jeszcze wzoru · trasa: S-04, S-07, S-09
- Automatyczne uczenie wartości · powód: pierwsza wartość uczona powstaje w S-18 · zamyka: brak produkcyjnego wywołania zapisu uczonego · nie obejmuje: — · trasa: S-18
- Potwierdzenie wartości tymczasowych dla prawdziwej instalacji · powód: właściciel przyjął je jako tymczasowe [właściciel, czat, 2026-12-23] · zamyka: domyślne bez dowodu z prawdziwego domu · nie obejmuje: pierwszego ruchu prawdziwego zaworu, który nadal na nie czeka · trasa: S-14
- Okna cech i prognozy z tabeli PRD · powód: to definicja cech, nie parametr z rolą · zamyka: brak tych okien w formularzu · nie obejmuje: — · trasa: S-11
- Dopuszczalny wiek odczytu czujnika · powód: progi świeżości należą do list źródeł · zamyka: brak tego parametru w katalogu · nie obejmuje: — · trasa: S-03
- Podgląd historii zmian i cofanie do wcześniejszej wersji w panelu · powód: żadne wymaganie pierwszej wersji o to nie prosi, a zakres panelu jest nieustalony · zamyka: historia widoczna tylko w pliku rejestru · nie obejmuje: wyzerowania uczonej ochrony masy (FR-030, S-18) · trasa: S-16
- Akcja HA do zmiany parametrów · powód: administrator zmienia je w formularzu, a automatyzacja nie zmienia konfiguracji · zamyka: brak zmiany parametrów z automatyzacji · nie obejmuje: — · trasa: bez trasy: nie ma takiego wymagania
- Komunikat o nieudanym zapisie pliku przy zmianie w formularzu · powód: `Store` tylko loguje błąd zapisu (`homeassistant/helpers/storage.py:641-644` w 2026.12.2) · zamyka: po awarii dysku zmiana może zniknąć po restarcie, a formularz pokaże powodzenie · nie obejmuje: migracji offsetu, która sprawdza zapis · trasa: bez trasy: nastawę i podwpisy HA zapisuje tak samo, bez potwierdzenia
- Rada o minimalnym pulsie w zgłoszeniu o dolnej granicy długości ochrony masy · powód: właściciel odłożył ją do etapu, w którym ochrona masy zacznie się uczyć [właściciel, czat, 2026-12-24] · zamyka: po rozszerzeniu zakresu zgłoszenie znika, a uczenie poniżej minimalnego pulsu nadal jest odrzucane, i tekst o tym nie uprzedza · nie obejmuje: słów o dostrojeniu w tekstach domu, które poprawia faza 8 · trasa: S-18

## Implementation Approach

### Decyzje właściciela

- Rejestr obejmuje od razu wszystkie parametry pracy, także te bez wartości w PRD. Brakujące dostają wartości tymczasowe, do potwierdzenia przed pierwszym ruchem prawdziwego zaworu [właściciel, czat, 2026-12-23]. Skutek: katalog ma też parametry, których użyją dopiero dalsze kawałki, a ich kształt może się wtedy zmienić.

- Wartości z tabeli niżej są przyjęte jako tymczasowe domyślne, a administrator zmienia każdą w formularzu [właściciel, czat, 2026-12-23]. Skutek: formularz obejmuje wszystkie parametry z tabeli, dla domu i dla strefy; odstęp cyklu tylko dla domu.
- Sprzeczne wartości są odrzucane przy zapisie, także przy zmianie nastawy [właściciel, czat, 2026-12-23]. Skutek: reguła N8 w fazach 2, 4 i 5.
- Podział na 6 faz [właściciel, czat, 2026-12-23].
- Zakres wartości uczonej ma granice skrajne, których formularz nie przepuści; wartości granic to propozycja z tabeli założeń [właściciel, czat, 2026-12-23]. Skutek: reguła N10 w fazach 2, 4 i 5; PRD dostaje to zdanie obok „rozszerzenie zakresu to decyzja administratora”.
- „Konfiguruj” przy niezaładowanym wpisie kończy się komunikatem i niczego nie zapisuje, także nastawy [właściciel, czat, 2026-12-23]. Skutek: reguła N11 w fazach 4 i 5.

### Podejście

- Katalog parametrów (rola, jednostka, wartość domyślna, dozwolony przedział albo zakres, największy krok) i reguły rejestru to czysty kod bez dostępu do `hass`. Dopisanie parametru to jeden wpis katalogu i tekst w tłumaczeniu.
- Wartości trwają w `Store`. Zapisane są tylko odstępstwa od wartości domyślnych, osobno dla domu i dla strefy (po `subentry_id`). Kolejność odczytu: wartość strefy, wartość domu, wartość domyślna.
- „Konfiguruj” dostaje menu: nastawa główna, parametry domu, parametry strefy. Parametry są podzielone na grupy, każda z własnym krokiem. Puste pole w formularzu strefy oznacza wartość domu.
- Zapis parametru nie przeładowuje wpisu: rejestr w `runtime_data` podaje bieżącą wartość przy każdym odczycie. Zmiana odstępu cyklu rejestruje timer od nowa.
- Offset przechodzi z opcji wpisu do rejestru w migracji wpisu. Nastawa główna zostaje w opcjach.
- Zapis wartości uczonej to osobna droga w kodzie, bez formularza: pilnuje zakresu i największego kroku, zapisuje pochodzenie i zgłasza w Naprawach dojście do granicy. Pierwszy użytkownik powstanie z uczoną ochroną masy (S-18), więc tu sprawdzają ją testy.

### Założenia do akceptacji

Właściciel przyjmuje je razem z planem, przed fazą 1. Do tego czasu są źródłem reguł N3, N5 i N6 tylko warunkowo.

| Treść | Skutek | Kiedy przegrywa |
|---|---|---|
| Rejestr ma jeden licznik wersji dla całości, rosnący o 1 przy każdym zapisie, który coś zmienia | Wektor (S-11) zapisze identyfikator rejestru i numer wersji z czasem jej powstania, bo sam numer może się powtórzyć po nieudanym zapisie [właściciel, czat, 2026-12-24], i obok nich wersję integracji, która wyznacza wartości domyślne [właściciel, czat, 2026-12-23] | Gdy trzeba porównywać wersje pojedynczego parametru bez historii |
| Rejestr trzyma historię ostatnich 1000 zmian: wersja, czas, parametr, dom albo strefa, stara i nowa wartość, stary i nowy zakres, pochodzenie | Z numeru wersji rejestru z czasem jej powstania i wersji integracji da się odtworzyć wartości z okresu objętego historią, z wyjątkiem zmian, których nie ma w pliku | Gdy uczenie zmienia wartości częściej; wtedy historia przechodzi do SQLite razem z wektorami |
| Plik rejestru ma własny losowy identyfikator, nowy po uszkodzeniu pliku albo ponownym dodaniu wpisu | Numery wersji z dwóch różnych rejestrów się nie mylą | Nie znaleziono przypadku |
| Zakres uczony można ustawić także dla strefy, zawsze jako parę: dolna i górna granica | Strefa o innej bezwładności uczy się w innym zakresie | Gdy formularz strefy okaże się przez to za długi |
| Wartości granic skrajnych zakresu uczonego (samą zasadę przyjął właściciel): nagrzewanie 5–120 min, stygnięcie 10–240 min, horyzont 30–180 min, histereza 0,05–1,0 °C, wyprzedzenie 0–180 min, wilgotność 0–0,10, podłoga 0–0,80, odstęp ochrony masy 0,5–24 h, długość 5–60 min, próg weta 0–1,0 °C | Literówka nie ustawi odstępu na 100 godzin | Gdy instalacja jest nietypowa; wtedy zmiana jednego wpisu katalogu |
| Po uszkodzeniu pliku regulator działa na wartościach domyślnych i to zgłasza | Podstawa działa zawsze | Gdy własna granica bezpieczeństwa była niższa niż domyślna |
| Uszkodzony offset w migracji przechodzi jako domyślny z wpisem w logu | Migracja nie zatrzymuje startu | Gdyby offset był już używany na produkcji; dziś integracja działa tylko testowo |
| Największy krok ogranicza tylko wartości uczone, nie administratora | Administrator ustawia każdą dozwoloną wartość od razu | Gdy krok ma chronić także przed pomyłką człowieka |
| Zapis uczony, który przekracza największy krok albo zakres, jest przycinany, a nie odrzucany. Wyjątek: wartość, która już leży poza swoim zakresem, nie uczy się, dopóki administrator nie poprawi wartości albo zakresu [właściciel, czat, 2026-12-23] | Uczenie idzie w dobrą stronę małymi krokami | Gdy uczenie powinno się zatrzymać i zgłosić zbyt duży skok |

### Wartości parametrów

„Dozwolone” to dla twardej granicy przedział, z którego administrator może wybrać wartość, a dla parametru uczonego i hybrydowego domyślny zakres, który może zmienić. Krok to największa pojedyncza zmiana wartości uczonej.

| Parametr | Domyślnie | Dozwolone | Rola | Krok | Skąd wartość |
|---|---|---|---|---|---|
| Opóźnienie zaworu | 5 min | 0–15 min | twarda | — | PRD; przedział: propozycja |
| Czas nagrzewania | 20 min | 15–30 min | hybryda | 5 min | zakres PRD, start: propozycja |
| Czas stygnięcia | 60 min | 30–90 min | hybryda | 5 min | zakres PRD, start: środek zakresu |
| Horyzont przewidywania | 75 min | 60–90 min | uczony | 5 min | zakres PRD, start: środek zakresu |
| Tolerancja | 0,5 °C | 0,1–1,0 °C | twarda | — | PRD; przedział: propozycja |
| Offset, dolna i górna granica | −1,0 i +1,0 °C | −1,5–0 i 0–1,5 °C | twarda | — | PRD |
| Minimalna długość pulsu | 20 min | 5–60 min | twarda | — | PRD, do potwierdzenia; przedział: propozycja |
| Odstęp cyklu (tylko dom) | 5 min | 1–15 min | twarda | — | dzisiejsza stała w kodzie; przedział: propozycja |
| Górna granica bezpieczeństwa | 26,5 °C | 20,0–30,0 °C | twarda | — | propozycja: najwyższa nastawa 26,0 plus tolerancja 0,5 |
| Minimalny czas otwarcia | 20 min | 5–60 min | twarda | — | propozycja: jak minimalny puls i symulator projektu |
| Minimalny czas zamknięcia | 20 min | 5–60 min | twarda | — | jak wyżej |
| Limit zmian zaworu | 2 na godzinę | 1–6 | twarda | — | propozycja: jedno otwarcie i jedno zamknięcie |
| Histereza podstawy | 0,15 °C | 0,05–0,40 °C | hybryda | 0,05 °C | symulator projektu, dane syntetyczne |
| Wyprzedzenie podstawy (0 wyłącza) | 20 min | 0–90 min | hybryda | 15 min | symulator projektu, dane syntetyczne |
| Wpływ wilgotności na odczuwalną | 0,03 °C na punkt | 0–0,06 | hybryda | 0,01 | jedno stare badanie, 0,3 °C na 10 punktów |
| Wilgotność odniesienia | 45% | 30–60% | twarda | — | przykładowy wzór prototypu |
| Udział podłogi w odczuwalnej | 0,15 | 0–0,50 | hybryda | 0,05 | przykładowy wzór prototypu |
| Odstęp ochrony masy | 3 h | 1,5–6 h | hybryda | 0,5 h | propozycja między starymi 1,5 h i 3,5 h |
| Długość ochrony masy | 20 min | 20–30 min | hybryda | 5 min | minimalny puls i stare 30 min |
| Próg weta poniżej nastawy (0 wyłącza) | 0 °C | 0–0,5 °C | hybryda | 0,1 °C | zakres z PRD, start: bez AI |

Okna cech i prognozy z tabeli PRD nie są parametrem z rolą, tylko definicją cech, więc zostają dla zbierania wektorów. Dopuszczalny wiek odczytu należy do list źródeł (S-03).

Krok pola w formularzu: 0,1 dla temperatur, nastaw i progu weta, 0,05 dla histerezy i udziału podłogi, 0,01 dla wpływu wilgotności, 0,5 h dla odstępu ochrony masy, 1 dla pozostałych.

## Critical Implementation Details

- **Jedno źródło prawdy w pamięci:** reguły zwracają nowy, zamrożony stan rejestru, a obiekt w `runtime_data` podmienia go i zapisuje plik. Między odczytem bieżącego stanu a podmianą nie ma `await`, więc dwa zapisy naraz się nie gubią.
- **Migracja offsetu:** kolejność to zapis rejestru, odczyt pliku nową instancją `Store`, porównanie, a dopiero potem usunięcie offsetu z opcji i podniesienie `minor_version` w jednym `async_update_entry`. Odwrotna kolejność mogłaby zgubić wartość, bo błąd zapisu `Store` jest tylko logowany.
- **Zakończenie formularza parametrów:** przepływ kończy się zapisem opcji równych bieżącym w chwili zakończenia. HA nie woła wtedy słuchacza zmian i wpis się nie przeładowuje.
- **Czyszczenie stref:** porównuje się z podwpisami typu strefa, nie z `model.zones`, bo model pomija strefę bez obiegu.

## Phase 1: Dokumenty: decyzje o rejestrze

### Overview

Wymagania i decyzje są zapisane, zanim powstanie kod. Dokumenty nie odwołują się do plików spoza gita ani do identyfikatorów zmian.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. ADR o rejestrze

**File**: `docs/adr/0003-rejestr-parametrow-pracy.md`

**Intent**: zapisać, gdzie żyją parametry pracy i dlaczego nie w opcjach wpisu ani w podwpisach stref.

**Contract**: układ jak w ADR 0002. Decyzja obejmuje: katalog w kodzie, odstępstwa w `Store`, kolejność strefa, dom, domyślna, jeden licznik wersji z identyfikatorem rejestru, historię do 1000 zmian, brak przeładowania po zapisie, osobną drogę zapisu uczonego, odrzucanie sprzecznych wartości, zachowanie przy uszkodzonym i nowszym pliku. Decyzje właściciela są opisane jako decyzje, a pozostałe wybory techniczne z uzasadnieniem i warunkiem, kiedy przegrywają. Rozważone warianty: opcje wpisu (każda zmiana przeładowuje wpis), podwpis strefy (to samo i mieszanie opisu instalacji ze strojeniem), SQLite (za ciężkie na kilkadziesiąt wartości). Diagram w Mermaid.

#### 2. PRD

**File**: `context/foundation/prd.md`

**Intent**: uzupełnić tabelę parametrów o przyjęte wartości i zamknąć to, co rozstrzygnął właściciel.

**Contract**:
- tabela „Parametry pracy”: wszystkie parametry z planu z wartością, zakresem i rolą; wartości tymczasowe są oznaczone „tymczasowo, do potwierdzenia przed pierwszym ruchem prawdziwego zaworu”;
- FR-004: offset należy do rejestru, dla domu i strefy; FR-005: wyjątek odstępu cyklu (jeden cykl dla całego domu) i odrzucanie trzech sprzecznych par; w „Business Logic” granice skrajne zakresu uczonego;
- pytanie 8: rozstrzygnięte tymczasowo; pytanie 21: offset przeszedł do rejestru; pytanie 10 zostaje otwarte;
- nowe pytanie: jak liczyć kryterium „ani razu powyżej górnej granicy bezpieczeństwa”, gdy strefę ogrzewa inne źródło ciepła przy zamkniętym zaworze. Kto: właściciel, przed uruchomieniem.

#### 3. Roadmapa, stos i ADR 0002

**File**: `context/foundation/roadmap.md`, `context/foundation/tech-stack.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`

**Intent**: usunąć zdania sprzeczne z decyzjami.

**Contract**: w roadmapie niewiadoma S-02 o wartościach „do ustalenia” jest rozstrzygnięta tymczasowo, S-04 bierze wartości domyślne z rejestru, S-14 nadal czeka na ich potwierdzenie i na nowe pytanie z PRD, pytanie 8 ma ten sam stan co w PRD. W `tech-stack.md` w opcjach wpisu zostaje tylko nastawa. W ADR 0002 punkt 1 decyzji i „Do ustalenia” odsyłają offset do ADR 0003.

### Success Criteria:

#### Automated Verification:

- Nowe zdania nie odwołują się do `.dev/` ani do identyfikatorów zmian: `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|parameter-registry)'` nie zwraca trafień poza kolumną `Change ID` roadmapy, a `grep -nE '\.dev/|PM-[0-9]|parameter-registry' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic
- Każdy parametr z tabeli „Wartości parametrów” tego planu jest w tabeli PRD z tą samą wartością

#### Manual Verification:

- Właściciel czyta ADR 0003 i zmienione miejsca PRD i roadmapy i potwierdza zgodność ze swoimi decyzjami

---

## Phase 2: Katalog parametrów i reguły rejestru

### Overview

Czysty kod bez `hass`: lista parametrów i wszystkie reguły odczytu oraz zmiany. Następne fazy tylko go podłączają.

Zasady fazy: brak
Przegląd fazy: zalecany — każda następna faza opiera się na kontrakcie rejestru

### Changes Required:

#### 1. Katalog

**File**: `custom_components/predictive_regulator/parameters.py`

**Intent**: jedno miejsce z definicją każdego parametru, żeby dopisanie nowego było jednym wpisem.

**Contract**: zamrożona definicja: klucz, grupa formularza, rola (`hard_limit`, `learned`, `hybrid`), jednostka, wartość domyślna, krok pola, dozwolony przedział; dla uczonego i hybrydowego także zakres domyślny, granice skrajne i największy krok; znacznik „tylko dom”. Offset to dwa parametry, więc katalog ma 21 pozycji z wartościami z tabeli planu. Grupy: komfort (tolerancja, offset, wilgotność, podłoga), podstawa (histereza, wyprzedzenie, odstęp cyklu), zawór i bezpieczeństwo (granica bezpieczeństwa, minimalne czasy, limit zmian, opóźnienie zaworu, minimalny puls), ochrona masy (odstęp, długość), model i AI (nagrzewanie, stygnięcie, horyzont, próg weta).

#### 2. Stan rejestru i reguły

**File**: `custom_components/predictive_regulator/registry.py`, `custom_components/predictive_regulator/installation.py`

**Intent**: policzyć obowiązującą wartość i każdą zmianę tak samo dla formularza, pliku i uczenia.

**Contract**:
- zamrożony stan: identyfikator rejestru, wersja, pozycje domu, pozycje stref po `subentry_id`, historia. Pozycja ma opcjonalną wartość i opcjonalny zakres (para), co najmniej jedno z nich, osobne pochodzenie wartości i zakresu oraz czas i wersję ostatniej zmiany;
- odczyt: `value(klucz, strefa)` i `value_range(klucz, strefa)` w kolejności strefa, dom, domyślna (N1);
- zmiana administratora: przyjmuje zbiór pól, zwraca nowy stan albo listę błędów z kluczem pola, powodem i strefą (N2, N8). Wartość równa domyślnej w domu usuwa pozycję, chyba że ma własny zakres. Wartość strefy równa wartości domu zostaje jako własna;
- zmiana uczona: jeden parametr, wynik przycięty do największego kroku i zakresu. Uczona wartość domu jest przycinana także do własnych zakresów stref, które ją dziedziczą, i wtedy zgłaszana jest granica tej strefy. Gdy wartość domu już leży poza zakresem takiej strefy, może się do niego tylko zbliżać, więc dwie strefy z zakresami po przeciwnych stronach zatrzymują ją całkiem. Odmowa dla twardej granicy, dla wartości psującej parę i dla wartości, która już leży poza swoim zakresem (N3, N8);
- obowiązująca wartość leży w obowiązującym zakresie, w domu i w każdej strefie (N2). Zapis jest odrzucany tylko za parametr i miejsce, które zmienia albo psuje, a błąd podaje strefę. Naruszenie obecne wcześniej, np. po uszkodzeniu wartości domu albo po zmianie wartości domyślnej, nie blokuje innych parametrów ani innych stref i jest osobno dostępne do zgłoszenia;
- zawężenie zakresu: wartość uczona przechodzi na najbliższą granicę i zostaje uczona, a `range_change` trafia tylko do historii; wartość administratora w strefie blokuje zapis (M6);
- usunięcie wartości stref spoza podanego zbioru (N6);
- sprzeczne pary liczone na wartościach domu i każdej podanej strefy. Zapis jest odrzucany tylko za parę, której wartość zmienia wprost albo którą psuje. Zmiana samego zakresu nie jest zmianą pary, także gdy przesuwa wartość uczoną w parze sprzecznej już wcześniej, ale nowa sprzeczność powstała przez takie przesunięcie odrzuca zapis; sprzeczność obecna wcześniej nie blokuje innych parametrów i jest osobno dostępna do zgłoszenia: granica bezpieczeństwa musi być wyższa niż nastawa, długość ochrony masy nie krótsza niż minimalny puls, próg weta nie większy niż tolerancja (N8). Nastawa jest argumentem branym z opcji wpisu, nie z modelu, bo model jest nieaktualny do przeładowania; rejestr jej nie trzyma;
- wersja rośnie o 1 na zapis, historia trzyma ostatnie 1000 zmian, każda ze starą i nową wartością i zakresem (N5). Pochodzenie: `administrator`, `learned`, `migration`, `range_change`, `zone_removed`, `damaged`;
- pominięte przy odczycie pozycje, także cała strefa, dają osobną czystą regułą (`record_skipped`) jedną nową wersję z wpisem `damaged` na każdą pozycję. Wpis nie ma starej wartości ani zakresu, bo nie da się ich odczytać, a wpis o całej strefie nie ma nazwy parametru. Bez pominiętych pozycji stan zostaje ten sam (N5);
- sprawdzenie liczby (bool, NaN, przepełnienie, krok) to jedna funkcja z krokiem jako parametrem, przeniesiona z `installation.py:146-177` i używana też dla nastawy;
- odczyt surowych danych zwraca stan i listę pominiętych pozycji, nigdy wyjątek. Strefa uszkodzona w całości trafia na tę listę bez nazwy parametru, a dom i pozostałe strefy zostają. Brak sekcji domu albo stref to zła budowa: wynik jest pustym rejestrem ze znacznikiem odtworzenia (N9). Pozycja, której katalog nie zna w tym miejscu (usunięty parametr, odstęp cyklu przy strefie), jest pomijana z wpisem w logu i nie trafia na listę, bo nie ma pola, które by ją zdjęło. Czas i nowy identyfikator podaje wywołujący.

#### 3. Testy reguł

**File**: `tests/test_parameters.py`, `tests/test_installation_model.py`, `tests/test_package.py`

**Intent**: przypiąć zachowania, zanim dojdzie HA.

**Contract**: klasy danych N1, N2, N3, N5, N8 i N10 z mapy. Osobny test porównuje katalog z tabelą wartości planu wpisaną w teście jako dane oczekiwane. Test w `tests/test_package.py` pilnuje, że oba nowe moduły nie importują `homeassistant`.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameters.py tests/test_installation_model.py tests/test_package.py`
- Reguły N1, N2, N3, N5, N8, N10 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

---

## Phase 3: Trwały zapis i cykl

### Overview

Rejestr żyje w `runtime_data`, przetrwa restart, a cykl bierze z niego odstęp.

Zasady fazy: brak
Przegląd fazy: zalecany — trwałość danych i zachowanie przy uszkodzonym pliku

### Changes Required:

#### 1. Magazyn rejestru

**File**: `custom_components/predictive_regulator/parameter_store.py`, `custom_components/predictive_regulator/schema.py`

**Intent**: połączyć czyste reguły z plikiem HA.

**Contract**: `Store` w wersji 1, klucz `predictive_regulator.parameters`, `atomic_writes=True`, dane jako `TypedDict` utworzone w `schema.py`. Obiekt rejestru ma bieżący stan, metody zmiany z fazy 2, zapis pliku po każdej zmianie i listę słuchaczy zmian w procesie. Brak pliku i plik uszkodzony dają pusty rejestr z nowym identyfikatorem, zapisany od razu z wersją 0, więc następny start ma ten sam identyfikator. Plik, który jest JSON-em o złej budowie, integracja rozpoznaje sama, bo HA rzuca wtedy wyjątek: przed zapisem nowego rejestru daje mu drugą nazwę `<plik>.corrupt.<czas>` twardym dowiązaniem, a pod dotychczasową nazwą plik zostaje, dopóki nie zastąpi go udany zapis nowego. Po nieudanym zapisie następny start znów widzi uszkodzenie i znów ustawia znacznik opisany niżej. Gdzie system plików nie ma twardych dowiązań, integracja zmienia plikowi nazwę, tak jak HA, więc po nieudanym zapisie znacznik tam przepada. Zła budowa to także poprawna koperta HA z `data`, które nie jest obiektem albo nie ma poprawnego identyfikatora, wersji, sekcji domu lub sekcji stref. Dlatego zapis zawsze zawiera obie sekcje, także puste. Nowy plik ma wtedy znacznik „odtworzony po uszkodzeniu” z nazwą odłożonego pliku, także gdy uszkodzenie wykryła migracja. Znacznik znika, gdy administrator zatwierdzi dowolną grupę parametrów domu. Pominięte pozycje zostają w pliku na osobnej liście (parametr, miejsce, surowa wartość) mimo kolejnych zapisów. Strefa uszkodzona w całości ma na niej jeden wpis bez nazwy parametru, więc nie wskazuje żadnego pola. Pozycja schodzi z listy, gdy administrator zatwierdzi grupę z tym parametrem w tym samym miejscu, także bez zmiany wartości, albo gdy znika jej strefa. Wpis o całej strefie schodzi po zatwierdzeniu dowolnej grupy parametrów tej strefy albo gdy strefa znika. Zdjęcie z listy nie podnosi wersji. Każdy odczyt pliku, także w migracji, który coś pominął, woła `record_skipped` tylko dla pozycji pominiętych w tym odczycie, przed czyszczeniem stref, i od razu zapisuje wynik jednym zapisem: nową wersję z historią, pozycje bez uszkodzonych i uzupełnioną listę. Następny start nie znajduje już tej pozycji wśród zapisanych, a pozycje z listy nie tworzą wersji, więc numer rośnie raz (N5).

#### 2. Start, wyładowanie i usunięcie wpisu

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: rejestr jest gotowy przed cyklem i sprząta po usuniętych strefach.

**Contract**: `RuntimeData` dostaje rejestr. `async_setup_entry` wczytuje go przed budową modelu i usuwa wartości stref, których nie ma wśród podwpisów (N6, M1). Plik z nowszej wersji daje `ConfigEntryError` z tłumaczonym komunikatem i zostaje nietknięty, błąd odczytu dysku daje `ConfigEntryNotReady` (P1). Nowe `async_remove_entry` usuwa plik (M3).

#### 3. Odstęp cyklu

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/const.py`

**Intent**: zastąpić stałą parametrem.

**Contract**: stała `CYCLE_INTERVAL` znika. Zmiana odstępu w rejestrze rejestruje nowy timer, a potem anuluje stary; zmiana innego parametru nie rusza timera. Wyładowanie anuluje zawsze bieżący timer (P5).

#### 4. Testy

**File**: `tests/test_parameter_store.py`, `tests/test_init.py`, `tests/test_package.py`, `tests/test_repairs.py`, `tests/test_subentry_flows.py`

**Intent**: sprawdzić trwałość przez publiczne API HA.

**Contract**: zapis, przeładowanie i ponowny start z tą samą wersją; brak pliku; uszkodzony JSON; jedna błędna pozycja obok dobrych; nowsza wersja pliku; strefa usunięta przy załadowanym i niezaładowanym wpisie; strefa bez obiegu zachowuje wartości; usunięcie i ponowne dodanie wpisu; zmiana odstępu daje jeden timer z nowym odstępem, także po wyładowaniu; dwa starty bez żadnej zmiany mają ten sam identyfikator; JSON bez klucza `version`, JSON będący listą, `data` będące listą, `data` bez identyfikatora, bez sekcji domu i bez sekcji stref; strefa uszkodzona w całości obok dobrego domu i dobrej drugiej strefy, a potem jej zejście z listy po zatwierdzeniu dowolnej grupy tej strefy i po usunięciu strefy; dwa starty po uszkodzeniu dają jedną nową wersję. Przypadki pliku idą przez prawdziwy plik w katalogu tymczasowym, bo fikstura `hass` podmienia zapis na atrapę w pamięci i rzuca inne wyjątki niż HA. Trwałość listy uszkodzonych po kolejnych zapisach (N9). `tests/test_repairs.py` i `tests/test_subentry_flows.py` używają dziś stałej `CYCLE_INTERVAL`, więc biorą odstęp z katalogu.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_store.py tests/test_init.py tests/test_package.py tests/test_repairs.py tests/test_subentry_flows.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N2, N5, N6, N9 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- E8 — W testowym HA integracja startuje bez pliku rejestru i z celowo uszkodzonym plikiem, a dziennik nie ma wyjątków `predictive_regulator`

---

## Phase 4: Formularz domu i przeniesienie offsetu

### Overview

„Konfiguruj” dostaje menu, administrator zmienia parametry domu, a offset przechodzi do rejestru razem z zapisaną wartością.

Zasady fazy: brak
Przegląd fazy: zalecany — migracja danych i zmiana istniejącego formularza oraz akcji

### Changes Required:

#### 1. Menu i formularze domu

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: dać administratorowi każdy parametr domu, w krótkich formularzach.

**Contract**:
- krok `init` to menu: nastawa główna, parametry domu, parametry strefy (ta pozycja dochodzi w fazie 5). Parametry domu to menu pięciu grup, każda grupa to jeden formularz;
- pole pokazuje obowiązującą wartość domu; parametr uczony i hybrydowy ma trzy pola: wartość, dolna i górna granica zakresu;
- zapis porównuje pola z tym, co formularz pokazał przy otwarciu, i zmienia tylko różnice na bieżącym rejestrze (M8);
- pole parametru z listy uszkodzonych pokazuje obowiązującą wartość z błędem już przy otwarciu (ADR 0002, punkt 6), a zatwierdzenie grupy zdejmuje go z listy. Błąd zostaje przy polu także po odrzuconym zapisie, obok nowych błędów, aż do udanego zapisu; własny błąd pola ma pierwszeństwo;
- po odrzuconym zapisie pola, których administrator nie zmienił, pokazują bieżące wartości rejestru, a następny zapis porównuje się z nimi (M8);
- błąd przy polu dla kroku, zakresu i sprzecznej pary; tekst pary podaje drugą wartość i, gdy konflikt jest w strefie, jej nazwę. Teksty formularza mają wspólne zmienne, więc drugie pole z tym samym rodzajem błędu, ale inną liczbą albo strefą, dostaje ogólny błąd, że też jest odrzucone, a powód pokazuje się po poprawieniu poprzedniego;
- gdy zapis jest odrzucony tylko dlatego, że nowy zakres przesunąłby wartość uczoną, błąd stoi przy zmienionej granicy zakresu i podaje wartość po przesunięciu. Reguły przyjmowania zapisu się nie zmieniają;
- niezaładowany wpis kończy przepływ komunikatem przy otwarciu i przy zapisie, także w kroku nastawy (N11, P2).

#### 2. Offset

**File**: `custom_components/predictive_regulator/__init__.py`, `const.py`, `installation.py`, `models.py`, `schema.py`, `config_flow.py`, `translations/en.json` w tym samym katalogu

**Intent**: offset ma jedno miejsce.

**Contract**: `async_migrate_entry` podnosi wpis do `minor_version` 2 w kolejności z „Critical Implementation Details”, z pochodzeniem `migration`. Poprawna granica przechodzi także wtedy, gdy druga albo nastawa jest uszkodzona; uszkodzona zostaje domyślna z ostrzeżeniem w logu. Klasa przepływu dostaje `MINOR_VERSION = 2`, bo bez tego HA nie woła migracji. Nieudany zapis, niezgodność po ponownym odczycie i błąd odczytu dysku dają `ConfigEntryNotReady`: opcje zostają, a HA ponawia start. Plik z nowszej wersji daje `ConfigEntryError`, bo ponawianie nic nie zmieni (`UnsupportedStorageVersionError` dziedziczy po `HomeAssistantError`, więc trzeba go złapać wcześniej). Powtórzona migracja nadpisuje offset tą samą wartością. `RegulatorSettings`, formularz nastawy i opcje mają tylko nastawę. Znika błąd akcji o uszkodzonym offsecie i jego tekst, a zgłoszenie o uszkodzonych ustawieniach mówi tylko o nastawie.

#### 3. Nastawa wobec granicy bezpieczeństwa

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/__init__.py`

**Intent**: nastawa nie może dojść do granicy bezpieczeństwa domu ani żadnej strefy (N8, M11).

**Contract**: formularz pokazuje błąd przy polu, a akcja `set_setpoint` rzuca `ServiceValidationError` z tłumaczonym tekstem, w obu wypadkach z granicą i nazwą strefy, gdy to jej granica. Zapis się nie wykonuje.

#### 4. Testy

**File**: `tests/test_parameter_flow.py`, `tests/test_migration.py`, `tests/test_options_flow.py`, `tests/test_services.py`, `tests/test_installation_model.py`, `tests/test_init.py`, `tests/test_package.py`, `tests/conftest.py`

**Intent**: sprawdzić formularz, migrację i brak regresji nastawy.

**Contract**: klasy danych N1, N2, N7, N8, N9, N10 i N11 dla domu; każda z pięciu grup zapisuje swoje parametry; zapis parametru nie przeładowuje wpisu; zmiana wartości między otwarciem i zapisem formularza nie ginie; test tłumaczeń wymaga tekstu dla każdego parametru katalogu. Fikstury otwierające „Konfiguruj” ładują najpierw wpis.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_migration.py tests/test_options_flow.py tests/test_services.py tests/test_installation_model.py tests/test_init.py tests/test_package.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N1, N2, N7, N8, N9, N10, N11 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- E5 — Offset ustawiony w testowym HA przed aktualizacją kodu na wartość inną niż domyślna ma po restarcie tę samą wartość w parametrach domu, a formularz nastawy już go nie pokazuje
- E1 — W każdej z pięciu grup zmiana jednego parametru zapisuje się, jest widoczna po ponownym otwarciu i po restarcie testowego HA
- E4 — Granica bezpieczeństwa 23,0 °C przy nastawie 23,5 °C jest odrzucona z komunikatem, a akcja i formularz odrzucają nastawę równą granicy
- E10 — Po zmianie odstępu cyklu na 1 minutę dziennik testowego HA pokazuje cykle co minutę bez restartu

---

## Phase 5: Formularz strefy

### Overview

Strefa dostaje własne wartości, a puste pole wraca do wartości domu.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Kroki strefy

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: użyć formularzy domu dla jednej strefy, z dziedziczeniem.

**Contract**:
- pozycja menu „parametry strefy”: wybór strefy, potem te same grupy bez odstępu cyklu. Bez żadnej strefy przepływ kończy się komunikatem;
- pole jest puste, gdy strefa nie ma własnej wartości, a opis pola podaje bieżącą wartość domu. Opis formularza podaje nazwę strefy;
- uszkodzona wartość strefy daje puste pole z błędem już przy otwarciu;
- wyczyszczenie pola usuwa własną wartość. Zakres uczony strefy to para: podanie jednej granicy jest błędem. Sam zakres bez własnej wartości jest dozwolony, gdy mieści się w nim wartość domu;
- pola strefy są opcjonalne i nie mają wartości domyślnej w schemacie, bo tylko wtedy wyczyszczone pole nie wysyła klucza;
- strefa usunięta przy otwartym formularzu i wpis wyładowany przed zapisem kończą przepływ komunikatem, bez zapisu (N6, N11).

#### 2. Testy

**File**: `tests/test_parameter_flow.py`, `tests/test_package.py`

**Intent**: przypiąć dziedziczenie i izolację stref.

**Contract**: klasy danych N1, N2, N6, N8, N9, N10 i N11 dla strefy; formularz wysłany bez zmian nie zapisuje niczego, więc późniejsza zmiana domu dociera do strefy; zmiana domu, która psuje parę w strefie, jest odrzucona z jej nazwą.

### Success Criteria:

#### Automated Verification:

- Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"`
- Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_package.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N1, N2, N6, N8, N9, N10, N11 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- E2 — Strefa z własną histerezą zachowuje ją po zmianie wartości domu, a po wyczyszczeniu pola pokazuje w opisie wartość domu
- E5 — Strefa ma własny offset, inny niż dom, także po restarcie testowego HA
- E9 — Po usunięciu strefy i dodaniu nowej o tej samej nazwie jej pola są puste

---

## Phase 6: Zgłoszenia w Naprawach

### Overview

Administrator dowiaduje się, że wartość uczona doszła do granicy zakresu albo że zapisana wartość jest nie do użycia.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Zgłoszenia

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: spełnić wymaganie o zgłaszaniu granicy i nie ukrywać uszkodzonych danych.

**Contract**:
- własny przedrostek identyfikatorów, żeby nie usuwało ich sprzątanie zgłoszeń pozycji (P8); funkcja sprzątania dostaje przedrostek jako parametr zamiast drugiej kopii. Zgłoszenia są nietrwałe, liczone przy każdym starcie i po każdej zmianie rejestru, usuwane przy wyładowaniu;
- granica: jedno zgłoszenie na parametr i miejsce (dom albo strefa), tylko dla wartości uczonej. Tekst podaje parametr, wartość, granicę i to, że zakres rozszerza administrator (N4);
- uszkodzone pozycje: jedno zbiorcze zgłoszenie z listą parametrów i miejsc, dopóki lista uszkodzonych nie jest pusta. Przy strefie uszkodzonej w całości tekst podaje nazwę strefy zamiast parametru i mówi, że wszystkie jej własne wartości przepadły, a zgłoszenie zdejmuje zatwierdzenie dowolnej grupy jej parametrów. Zapis uczony i czyszczenie innych stref go nie usuwają, a wpisy usuniętej strefy znikają razem z nią (N9);
- sprzeczna para i obowiązująca wartość poza obowiązującym zakresem: osobne zgłoszenie liczone z bieżącego stanu, więc trwa, dopóki trwa naruszenie (N2, N8);
- o pliku, którego treść nie jest JSON-em, informuje już zgłoszenie HA. Plik o złej budowie ma zgłoszenie integracji, liczone ze znacznika „odtworzony po uszkodzeniu”, więc trwa po przeładowaniu i restarcie. Tekst mówi, że wszystkie parametry mają wartości domyślne, i podaje nazwę odłożonego pliku.

#### 2. Testy

**File**: `tests/test_repairs.py`, `tests/test_package.py`

**Intent**: przypiąć pojawianie się i znikanie zgłoszeń.

**Contract**: klasy danych N4 z mapy; wartość administratora na granicy nie daje zgłoszenia; usunięcie strefy i wpisu usuwa zgłoszenia; zawężenie zakresu, które przesunęło wartość uczoną, daje zgłoszenie. Klasy danych N2, N8 i N9: istniejące naruszenie zakresu i sprzeczna para są zgłoszone, dopóki trwają; zgłoszenie o odtworzonym pliku trwa po przeładowaniu; zgłoszenie o uszkodzonej wartości trwa po czyszczeniu innych stref i po zapisie uczonym, a znika po zatwierdzeniu wartości bez zmiany; zgłoszenie o strefie uszkodzonej w całości podaje jej nazwę i znika po zatwierdzeniu dowolnej grupy jej parametrów.

### Success Criteria:

#### Automated Verification:

- Pełny przebieg lintu, typów i testów przechodzi, bo to ostatnia faza: `docker compose -f docker-compose.yaml run --rm ha-test`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N2, N4, N8, N9 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- E8 — Jedna celowo uszkodzona wartość w pliku rejestru testowego HA daje zgłoszenie w Naprawach z nazwą parametru, a pozostałe wartości działają; po poprawnym zapisie w formularzu zgłoszenie znika

---

## Phase 7: Poprawki przed MR (iteracja 1)

### Overview

Faza zamyka uwagi z przeglądu całej zmiany (`reviews/impl-review.md`), które właściciel kazał poprawić [właściciel, czat, 2026-12-24]. Zakres to wyłącznie poniższa lista. `R/` oznacza `custom_components/predictive_regulator/`.

| Uwaga | Co poprawia | Trasa | Miejsce | Krok |
|---|---|---|---|---|
| F5 | brak testu, że start czyta konfigurację po ostatnim oczekiwaniu | `/10x:11x-implement` | `tests/test_init.py` | 1 |
| F11 | nieścisły komentarz o końcówce nazw błędów | `/10x:11x-implement` | `R/const.py:165` | 1 |
| F17 | kod zgłoszeń zajmuje prawie połowę pliku startu | `/10x:11x-implement` | `R/__init__.py:373-685` → `R/issues.py` | 2 |
| F1 | zignorowane zgłoszenie ukrywa nowe uszkodzenie | `/10x:11x-implement` | `R/parameter_store.py:387-427` | 3 |
| F13 | dwa nieprawdziwe teksty o uszkodzonych ustawieniach | `/10x:11x-implement` | `R/config_flow.py:225-249`, `R/translations/en.json` | 4 |
| F14 | rada, żeby rozszerzyć zakres, którego nie da się rozszerzyć | `/10x:11x-implement` | `R/__init__.py:559-571`, `R/translations/en.json` | 4 |
| F15 | nieprawdziwe zdanie o niedostrajaniu wartości strefy | `/10x:11x-implement` | `R/translations/en.json` | 4 |
| F16 | menu grup nie podaje nazwy strefy | `/10x:11x-implement` | `R/config_flow.py:329-335`, `R/schema.py:530-537` | 4 |
| F7 | testy, które powtarzają inne | `/10x:11x-implement` | `tests/test_parameter_flow.py`, `tests/test_parameters.py` | 5 |
| F12 | brakujące zdania w ADR, sprzeczny wpis w roadmapie i to samo pytanie w PRD (PRD dopisane do listy [właściciel, czat, 2026-12-24]) | `/10x:11x-implement` | `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/roadmap.md:291, 403`, `context/foundation/prd.md:286` | 6, 7 |
| F6 | kryteria ostrzejsze niż przyjęte zachowanie | poprawione przy pisaniu tej fazy | „Desired End State”, E4, E6, E7 i E8 | — |

Numery linii dotyczą drzewa sprzed fazy (commit 91ee002 i sześć przyjętych poprawek z przeglądu, które leżą niezacommitowane w `R/registry.py` i trzech plikach testów). Tych poprawek faza nie cofa.

Kolejność kroków jest wiążąca. Test startu powstaje przed przeniesieniem kodu, bo pilnuje kolejności linii, którą przeniesienie dotyka. Przeniesienie kończy się zielonym zestawem bez żadnej zmiany w istniejących testach i dopiero po nim zmienia się zachowanie. Usuwanie testów jest ostatnią zmianą w kodzie, na zielonym zestawie, więc nie zasłoni błędu z kroków 1 do 4.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Test zmiany nastawy w chwili startu i komentarz (F5, F11)

**File**: `tests/test_init.py`, `custom_components/predictive_regulator/const.py`

**Intent**: przypiąć, że zmiana konfiguracji zrobiona, gdy start na coś czeka, trafia do modelu. Dziś pilnuje tego sama kolejność linii.

**Contract**:
- jeden test z dwoma przypadkami: nastawa zmienia się na 22,0 °C w czasie odczytu nazw z tłumaczeń (`async_get_translations` w module startu) i w czasie czyszczenia usuniętych stref (`ParameterRegistry.async_remove_zones`). Po starcie model ma nastawę 22,0. Gotowa łatka jest w zleceniu tej iteracji, a ten opis wystarcza do jej odtworzenia;
- komentarz przy `ERROR_ZONE_SUFFIX` mówi, że z końcówką jest klucz błędu parametru, którego tekst nazywa strefę. Nie mówi już o samym formularzu domu;
- testu usunięcia wpisu faza nie dopisuje, a nieużywanej jednostki „na godzinę” nie usuwa.

#### 2. Przeniesienie zgłoszeń do osobnego modułu (F17)

**File**: `custom_components/predictive_regulator/issues.py` (nowy), `custom_components/predictive_regulator/__init__.py`

**Intent**: w pliku startu zostaje cykl życia wpisu, a oba rodzaje zgłoszeń mają własny moduł. Działanie się nie zmienia.

**Contract**:
- do `issues.py` przechodzi bez zmiany treści wszystko od `_issue_key` do `_async_report_parameters`: zgłoszenia pozycji, sprzątanie według przedrostka, teksty jednostek, pomocnik czytający nazwy z tłumaczeń formularzy i zgłoszenia parametrów;
- plik startu używa czterech nazw, więc tracą one podkreślnik na początku: `async_report_exclusions`, `async_report_parameters`, `async_delete_issues`, `FormNames`. Pozostałe zostają prywatne;
- w `__init__.py` zostają: zgłoszenie o zbyt starej wersji HA (to nie jest żaden z dwóch rodzajów), słuchacze i wywołanie `await async_get_translations(...)` w `async_setup_entry`. Dzięki temu oba oczekiwania startu widać w jednym miejscu, a test z kroku 1 nie zmienia ścieżki;
- `issues.py` importuje `ParameterRegistry` i typ wpisu tylko pod `TYPE_CHECKING`, więc nie ma cyklu importów, a `parameter_store.py` może korzystać ze stałych z `const.py`;
- ruff nie usuwa sam nieużywanych importów w `__init__.py` (traktuje je jak celowy eksport), więc trzeba je usunąć ręcznie.

Po tym kroku pełny pytest jest zielony, a w `tests/` nie ma innej zmiany niż test z kroku 1. Dopiero wtedy zaczyna się krok 3.

#### 3. Nowe uszkodzenie odkrywa zignorowane zgłoszenie (F1)

**File**: `custom_components/predictive_regulator/parameter_store.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/issues.py`, `tests/test_repairs.py`

**Intent**: administrator widzi nowe uszkodzenie, także gdy wcześniej zignorował zgłoszenie o starym. Świadomie zignorowane stare nie wraca przy zwykłym restarcie (N9). Przyjęte wyjątki opisują „Znane ograniczenia” niżej.

**Contract**:
- `_async_read` usuwa zgłoszenie z rejestru HA (`ir.async_delete_issue`) w chwili, gdy ten odczyt sam znalazł uszkodzenie: zgłoszenie o uszkodzonych ustawieniach, gdy odczyt pominął jakąś pozycję albo strefę, a zgłoszenie o odtworzonym pliku, gdy odłożył plik. Usunięcie stoi przed zapisem nowego pliku. Start wpisu tworzy potem zgłoszenie od nowa, już bez „Ignoruj”;
- odczyt, który niczego nowego nie znalazł, nie rusza żadnego zgłoszenia. Po udanym zapisie znane uszkodzenie jest w pliku na liście albo w nazwie odłożonego pliku, więc następny odczyt nie liczy go jako nowe;
- oba zgłoszenia są niezależne: nowa uszkodzona wartość nie odkrywa zignorowanego zgłoszenia o odtworzonym pliku;
- identyfikatory obu zgłoszeń przechodzą do `const.py`, bo używają ich teraz dwa moduły. Ich wartości się nie zmieniają (`parameter_damaged`, `parameter_rebuilt`);
- `__init__.py` nie wymaga zmiany. Przenoszenie offsetu i start wpisu czytają plik tą samą funkcją, więc uszkodzenie znalezione już w czasie przenoszenia jest objęte bez osobnego przypadku.

Dlaczego tak (obraz HA 2026.12.2, `homeassistant/helpers/issue_registry.py`): wybór „Ignoruj” to pole `dismissed_version` zapisane przy identyfikatorze zgłoszenia. `async_get_or_create` zmienia treść istniejącego zgłoszenia, ale tego pola nie rusza (linie 356 do 370), a `_async_load` odtwarza je po restarcie także dla zgłoszeń nietrwałych (linie 578 do 595). `async_delete` usuwa cały wpis razem z wyborem (linie 388 do 413), a zgłoszenie utworzone od nowa ma `dismissed_version=None` (linia 320). Tak samo integracja robi już ze zgłoszeniem o wersji HA (`R/__init__.py:178-179`). Odrzucone warianty: `async_ignore_issue(..., False)` rzuca błąd, gdy zgłoszenia nie ma, a znacznik „ten odczyt coś pominął” w obiekcie rejestru przepada między przenoszeniem offsetu a startem, bo każdy z tych kroków tworzy własny obiekt (`R/__init__.py:283, 309`).

Znane ograniczenia (kod ich nie obsługuje):
- uszkodzona pozycja strefy, której już nie ma, też raz odkrywa zignorowane zgłoszenie. Przy następnym starcie tej pozycji nie ma w pliku, więc się to nie powtarza [właściciel, czat, 2026-12-24];
- gdy pliku nie da się zapisać, uszkodzone dane zostają na miejscu i każdy start znajduje je od nowa. Zignorowane zgłoszenie wraca wtedy po każdym uruchomieniu HA, dopóki nowy plik się nie zapisze [właściciel, czat, 2026-12-24]. Na dysku bez twardych dowiązań plik o złej budowie nie zostaje na miejscu, więc zgłoszenie o nim przepada (krok 6, „Konsekwencje”);
- plik ustawień zapisuje się od razu, a HA zapisuje rejestr zgłoszeń dopiero około 3 minut od startu. Gdy w tym czasie zniknie zasilanie, uszkodzenie jest już w pliku jako znane, a w rejestrze HA zostaje stare „Ignoruj”. Zgłoszenie o nowym uszkodzeniu jest wtedy ukryte, a ślad zostaje w dzienniku i przy polu formularza, a przy odtworzonym pliku w dzienniku i w odłożonym pliku [właściciel, czat, 2026-12-24]. Zwykły restart tego nie powoduje, bo HA zapisuje rejestr przy zatrzymaniu.

Testy w `tests/test_repairs.py`, na prawdziwym pliku. Zgłoszenia zignorowane przed restartem test tworzy w rejestrze HA przed startem wpisu, bo przeładowanie wpisu usuwa je razem z wyborem:
- plik ze znaną wcześniej uszkodzoną pozycją i znanym odłożonym plikiem, bez nowego uszkodzenia: oba zgłoszenia zostają zignorowane;
- ten sam plik z nową uszkodzoną granicą bezpieczeństwa: zgłoszenie o ustawieniach jest widoczne i wymienia obie pozycje, a zgłoszenie o pliku zostaje zignorowane;
- plik o złej budowie: zgłoszenie o odtworzonym pliku jest widoczne i podaje nową nazwę;
- każdy z trzech przypadków wyżej biegnie dwa razy: przy starcie wpisu i przy przenoszeniu offsetu (wpis z `minor_version` 1);
- strefa uszkodzona w całości też odkrywa zgłoszenie, wystarczy przy starcie wpisu;
- nowa uszkodzona granica bezpieczeństwa w pliku, którego nie da się zapisać, też odkrywa zgłoszenie, tylko przy starcie wpisu, bo przenoszenie offsetu bez udanego zapisu nie kończy startu. Odmowę zapisu daje podmiana `atomicwrites.replace_atomic`, jak w `tests/test_parameter_store.py`.

#### 4. Pięć tekstów panelu (F13, F14, F15, F16)

**File**: `custom_components/predictive_regulator/translations/en.json`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/issues.py`, `tests/test_parameter_flow.py`, `tests/test_repairs.py`, `tests/test_package.py`

**Intent**: tekst mówi administratorowi prawdę i to, co może zrobić. Miejsce błędu przy jednej granicy zakresu i słowo „Configure” zostają bez zmian.

**Contract**:

| Miejsce | Klucz | Nowy tekst |
|---|---|---|
| błąd przy polu uszkodzonego ustawienia strefy | nowy `invalid_stored_zone_value` | The stored value of the zone was invalid and is not used. An empty field takes the value of the home. Enter an own value or leave the field empty, then submit. |
| zgłoszenie o odtworzonym pliku, pierwsze zdanie | `rebuilt_registry` | The file of the parameters could not be used, so every parameter of the home and of the zones went back to its default value, also the safety limits. |
| wartość wyuczona na skrajnej granicy, tytuł | nowe `reached_lowest`, `reached_highest` | "{parameter}" reached its lowest possible value (highest) |
| to samo, opis | te same | The regulator tuned "{parameter}" of the home to {value}. No lower value is allowed, so its range from {lower} to {upper} cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then {group}. (higher, upwards) |
| to samo dla strefy, dolna granica, tytuł | nowy `reached_lowest_zone` | "{parameter}" reached its lowest possible value in the zone "{zone}" |
| to samo dla strefy, dolna granica, opis | ten sam | "{parameter}" of the zone "{zone}", tuned by the regulator, is {value}. No lower value is allowed, so its range from {lower} to {upper} cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of a zone, the zone "{zone}", then {group}. |
| to samo dla strefy, górna granica, tytuł | nowy `reached_highest_zone` | "{parameter}" reached its highest possible value in the zone "{zone}" |
| to samo dla strefy, górna granica, opis | ten sam | "{parameter}" of the zone "{zone}", tuned by the regulator, is {value}. No higher value is allowed, so its range from {lower} to {upper} cannot be widened upwards. To set another value yourself, select Configure on the integration page, choose Parameters of a zone, the zone "{zone}", then {group}. |
| wartość strefy poza zakresem | `out_of_range_zone` | znika zdanie „The regulator does not tune it until the value lies in the range.”; w wersji dla domu (`out_of_range`) zostaje, bo tam jest prawdziwe |
| menu grup strefy, opis | nowy `options.step.zone_groups.description` | Own values of the zone "{zone_name}". |

- błąd uszkodzonego ustawienia w formularzu domu i w formularzu nastawy zostaje bez zmian, bo tam pole pokazuje wartość. W strefie nowy klucz mają wszystkie pola uszkodzonego parametru i wszystkie pola strefy uszkodzonej w całości, także po odrzuconym zapisie. Klucz nie kończy się na `_zone`, bo ta końcówka oznacza tekst, który nazywa strefę;
- granica jest skrajna, gdy wartość na dolnej granicy zakresu równa się dolnej granicy skrajnej z katalogu, a na górnej górnej. Porównanie równością jest bezpieczne, bo odczyt zaokrągla wartości i granice do kroku. Dotyczy to też zakresu, który administrator sam rozszerzył do skraju. Dolna granica domyślna jest skrajna przy pięciu parametrach: wpływ wilgotności, udział podłogi, histereza, wyprzedzenie i próg weta;
- `show_options_menu` dostaje opcjonalne zmienne tekstu i przekazuje je jako `description_placeholders`. Tytuł menu ich nie przyjmuje, a opis tak. Menu główne i menu domu nie mają opisu. Strefa bez nazwy ma „no name”, jak w formularzach;
- tekst zgłoszenia o pliku zastępuje w tym zakresie zdanie z fazy 6, że tekst mówi o wartościach domyślnych wszystkich parametrów. Teraz opisuje zdarzenie, bo po przeniesieniu offsetu dom może mieć własną wartość.

Testy:
- `tests/test_parameter_flow.py`: znaki uszkodzenia w strefie mają nowy klucz, a w domu stary; menu grup podaje nazwę strefy, także pustej;
- `tests/test_repairs.py`: wartość wyuczona na dolnej i na górnej granicy skrajnej, w domu i w strefie, daje nowy klucz; zakres rozszerzony do skraju też; granica zakresu, która nie jest skrajna, daje dotychczasowy (istniejące testy bez zmian);
- `tests/test_package.py`: nowe klucze mają teksty, opis menu nazywa tylko `zone_name`, nowy błąd nie nazywa żadnej zmiennej, a zdanie o niedostrajaniu jest w wersji dla domu i nie ma go w wersji dla strefy.

#### 5. Usunięcie powtórzonych testów (F7)

**File**: `tests/test_parameter_flow.py`, `tests/test_parameters.py`

**Intent**: mniej testów do utrzymania przy tym samym wykrywaniu błędów. Krok tylko usuwa i niczego w testach nie dopisuje.

**Contract**: znika 12 testów i 2 przypadki, razem 218 linii z pustymi liniami. Przed fazą w pliku stoją pod innymi numerami niż w przeglądzie, więc obowiązują nazwy.

| Usuwany test | Co pilnuje tego samego |
|---|---|
| `test_parameter_flow.py` test_change_of_the_home_is_refused_by_what_was_set_for_a_zone | testy zmiany domu, która psuje strefę albo parę w strefie |
| `test_parameter_flow.py` test_second_error_that_names_another_number_is_marked_without_it | test_refused_form_keeps_marks_entries_and_changes_of_others_together |
| `test_parameter_flow.py` test_value_changed_while_the_form_was_open_survives_a_refusal | ten sam test zbiorczy |
| `test_parameter_flow.py` test_zero_is_a_value_of_its_own | test_each_group_saves_its_parameters_without_reloading_the_entry |
| `test_parameter_flow.py` test_saved_parameter_is_read_from_the_registry_at_once | ten sam test zapisu grup |
| `test_parameter_flow.py` test_submitting_a_group_of_the_home_ends_the_report_of_a_replaced_file | `test_repairs.py` test_rebuilt_file_is_reported_with_its_name_until_the_home_is_approved |
| `test_parameter_flow.py` test_refused_field_of_a_zone_shows_why_and_nothing_is_saved, tylko przypadki „Two mistakes at once” i „Two errors of one kind” | testy domu, wspólny kod błędów pól |
| `test_parameters.py` test_broken_pair_of_the_home_is_reported_once | test_safety_limit_must_be_above_the_setpoint |
| `test_parameters.py` test_safety_limit_of_a_zone_names_the_zone | inne testy par strefy i formularz strefy |
| `test_parameters.py` test_learned_value_on_a_bound_is_reported_for_each_place | testy granicy w `tests/test_repairs.py` |
| `test_parameters.py` test_value_of_the_administrator_on_a_bound_is_not_reported | test o tej samej nazwie w `tests/test_repairs.py` (zostaje) |
| `test_parameters.py` test_change_of_a_range_alone_is_a_version | test_narrowed_home_range_records_the_moved_value_of_a_zone |
| `test_parameters.py` test_learned_write_is_recorded_as_learned | `test_parameter_store.py` test_values_ranges_history_and_version_survive_a_reload |

Trzy testy formularza strefy oznaczone w przeglądzie gwiazdką (cudza zmiana, przeładowanie i koniec zakresu w strefie) zostają. Pozostałe przypadki testu odrzuconych pól strefy też zostają.

#### 6. ADR 0003 (F12)

**File**: `docs/adr/0003-rejestr-parametrow-pracy.md`

**Intent**: ADR mówi o czterech przyjętych zachowaniach i odróżnia decyzje właściciela od wyborów technicznych. Numery punktów się nie zmieniają.

**Contract**: dochodzą cztery treści, prostym językiem i bez odesłań do zadań, pytań, uwag i plików spoza gita:
- punkt 13: nowy zakres przesuwa wartość uczoną, która z niego wypada, od razu na najbliższą granicę, także o więcej niż największy krok. Dzieje się tak również w parze, która była sprzeczna już wcześniej, nawet gdy to pogłębia sprzeczność;
- punkt 14: błąd dysku przy odczycie pliku albo przy przenoszeniu offsetu wstrzymuje start, a HA ponawia go sam;
- punkt 15: zmiana budowy pliku wymaga nowej głównej wersji pliku. Przy nowszej wersji pobocznej starsza integracja otworzyłaby plik, HA oznaczyłby go starszą wersją, a pierwszy zapis integracji zgubiłby nowe pola;
- „Konsekwencje”: na dysku bez twardych dowiązań zgłoszenie o uszkodzonym pliku przepada przy następnym starcie, gdy do tego czasu nie uda się zapisać nowego. Regulator pracuje wtedy na wartościach domyślnych, a ślad zostaje w dzienniku i w odłożonym pliku.

Pod nagłówkiem „Wybory techniczne” staje jedno zdanie: dopisek „(decyzja właściciela)” oznacza zdanie, które rozstrzygnął właściciel. Dopisek dostają zdania o tym, że:
- punkt 7: uczona wartość domu zostaje w pliku także wtedy, gdy jest równa domyślnej;
- punkt 10: numer oznacza zawsze jeden zestaw wartości, a obok niego zapisuje się wersję integracji;
- punkt 12: uczenie wartości spoza zakresu czeka na administratora, a uczenie domu nie oddala strefy od jej zakresu;
- punkt 13: stara sprzeczność nie blokuje zmiany zakresu, a nowy zakres przesuwa wartość uczoną także w takiej parze;
- punkt 14: uszkodzona strefa przepada sama, zgłoszenie o niej znika po zatwierdzeniu dowolnej grupy jej parametrów, a brak całej części domu albo stref to plik o złej budowie.

#### 7. Roadmapa i PRD (F12)

**File**: `context/foundation/roadmap.md`, `context/foundation/prd.md`

**Intent**: sprawdzić dysk docelowego sprzętu przy uruchomieniu i usunąć sprzeczność o pytaniu, które go nie blokuje.

**Contract**:
- S-14, „Unknowns”: nowy wpis, czy dysk docelowego sprzętu obsługuje twarde dowiązania, ze skutkiem ich braku (jak w ADR 0003) i sprawdzeniem na tym sprzęcie przy uruchomieniu. Właściciel, `Block: no`;
- S-14, wpis o kryterium górnej granicy przy innym źródle ciepła: bez zmian, zostaje `Block: no`;
- pytanie otwarte nr 24: zamiast „Block: —, do rozstrzygnięcia przed `S-14`” stoi `Block: no` i zdanie, że nie blokuje `S-14` (decyzja właściciela z 2026-12-24);
- PRD, pytanie otwarte nr 25 (`context/foundation/prd.md:286`): znika „przed uruchomieniem na jego instalacji”. Koniec wpisu brzmi: „Kto: właściciel. Block: no. Nie blokuje uruchomienia na jego instalacji (decyzja właściciela z 2026-12-24).” Reszta wpisu bez zmian;
- pole `updated` w nagłówku roadmapy. PRD nie ma pola z datą aktualizacji.

### Success Criteria:

#### Automated Verification:

- Test startu przechodzi na kodzie sprzed przeniesienia, a na kopii poza repo każdy z dwóch przypadków pada na swoim przestawieniu (odczyt nazw albo czyszczenie stref za budową modelu): `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_init.py`
- Po samym przeniesieniu zgłoszeń, przed krokiem 3, lint, typy i pełny pytest są zielone (`docker compose -f docker-compose.yaml run --rm ha-test`), jedyną zmianą w `tests/` od początku fazy jest test startu, a przeniesione funkcje różnią się od dawnych tylko czterema nazwami
- F1 przypięte testami: zgłoszenie zignorowane przed restartem wraca po nowym uszkodzeniu i nie wraca bez niego, gdy plik da się zapisać, przy starcie wpisu i przy przenoszeniu offsetu. Na kopii testy padają po usunięciu kasowania i po kasowaniu przy każdym starcie: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_repairs.py tests/test_parameter_store.py tests/test_migration.py`
- Pięć tekstów przypiętych testami, a na kopii testy padają, gdy strefa dostaje błąd domu, gdy granica skrajna daje dawny tekst i gdy menu nie dostaje nazwy strefy: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_repairs.py tests/test_package.py`
- Usunięcie powtórzeń rusza na zielonym pełnym pytest, w `tests/test_parameter_flow.py` i `tests/test_parameters.py` tylko usuwa linie (218), a testy z prawej kolumny tabeli zostają. Po usunięciu, na kopii, `tests/test_repairs.py` nadal pada, gdy zgłoszenie granicy obejmuje wartość administratora, gdy pomija strefę i gdy zatwierdzenie domu nie zdejmuje zgłoszenia o odtworzonym pliku
- ADR nie odsyła do zadań, pytań, uwag ani plików spoza gita: `grep -nE '\.dev/|PM-[0-9]|parameter-registry|\b[PFND][0-9]+\b' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic, a `grep -n 'do rozstrzygnięcia przed `S-14`' context/foundation/roadmap.md` i `grep -n 'przed uruchomieniem na jego instalacji' context/foundation/prd.md` też nie
- Lint, format, typy i pełny pytest przechodzą na końcu fazy, bo repo nie ma osobnych bramek: `docker compose -f docker-compose.yaml run --rm ha-test`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`

#### Manual Verification:

Kroki wykonuje osobny tester w panelu testowego HA w Chrome. Przed nimi kopia `.dev/ha-dev/config`, po nich jej przywrócenie. Plik rejestru zmienia się tylko przy zatrzymanym HA, a restart to restart całego HA. Przeładowanie samej integracji nie wystarcza, bo usuwa zgłoszenia razem z wyborem „Ignoruj”.

- E8 — Zgłoszenie o uszkodzonej wilgotności odniesienia, zignorowane w Naprawach, po zwykłym restarcie HA zostaje ukryte. Po następnym restarcie z dodatkowo uszkodzoną granicą bezpieczeństwa domu jest znów widoczne i wymienia obie wartości
- E8 — Zgłoszenie o odtworzonym pliku, zignorowane w Naprawach, po zwykłym restarcie HA zostaje ukryte. Po następnym restarcie z plikiem bez części domu jest znów widoczne i podaje nową nazwę odłożonego pliku
- E7 — Wartość wyuczona wpisana do pliku na skrajnej granicy (próg weta 0 °C) daje zgłoszenie, które nie każe rozszerzać zakresu, a na zwykłej granicy (czas nagrzewania 30 minut przy zakresie 15–30) daje dotychczasowy tekst
- Uszkodzone ustawienie strefy ma przy pustym polu tekst o wartości domu, zgłoszenie o odtworzonym pliku mówi, że wartości wróciły do domyślnych, a zgłoszenie o strefie poza zakresem nie mówi o niedostrajaniu
- Menu grup strefy pokazuje pod tytułem jej nazwę, a menu domu nie ma opisu

**Implementation Note**: czerwony test po kroku 2 oznacza błąd przeniesienia. Trzeba go naprawić w `issues.py` albo `__init__.py`, nie w teście. Żaden krok nie dotyka produkcyjnego HA.

---

## Phase 8: Poprawki przed MR (iteracja 1)

### Overview

Faza zamyka dwie luki znalezione po fazie 7, które właściciel kazał poprawić teraz [właściciel, czat, 2026-12-24], i dwie uwagi z przeglądu tego planu, o które właściciel rozszerzył listę [właściciel, czat, 2026-12-24]. Zakres to wyłącznie poniższa lista. `R/` oznacza `custom_components/predictive_regulator/`, a numery linii dotyczą commita eab79b6.

| Uwaga | Co poprawia | Trasa | Miejsce | Krok |
|---|---|---|---|---|
| G2 | dwa różne zestawy ustawień z tym samym numerem wersji, gdy zapis pliku się nie udał, a HA ruszył od nowa | `/10x:11x-implement` | `R/registry.py:613, 634, 1188`, `R/parameter_store.py:273-281` | 1 |
| G1 | brak zgłoszenia, gdy uczenie od początku opiera się o granicę zakresu, w domu i w strefie | `/10x:11x-implement` | `R/registry.py:885-886` | 2 |
| przegląd planu, F2 | brak opisu, że własna wartość strefy zapisana przez uczenie może zablokować zmianę innego ustawienia domu | `/10x:11x-implement` | `docs/adr/0003-rejestr-parametrow-pracy.md`, „Konsekwencje” | 2 (test), 4 (opis) |
| przegląd planu, F1 | zgłoszenie dla domu mówi, że regulator dostroił wartość, także gdy ta się nie ruszyła | `/10x:11x-implement` | `R/translations/en.json:631, 639, 647, 655` | 3 (teksty), 4 (roadmapa) |

Sposoby poprawek rozstrzygnął właściciel [właściciel, czat, 2026-12-24]: jeden zestaw ustawień oznacza numer wersji razem z czasem jej powstania, a strefa, której uczenie od początku opiera się o granicę, zapisuje swoją wartość jako własną i zgłasza to.

Obie luki są odtworzone, a obie poprawki sprawdzone w kontenerze na kopii kodu (2026-12-24). Kolejność: najpierw testy, które padają na obecnym kodzie, potem poprawka.

Zasady fazy: brak
Przegląd fazy: po całości

### Changes Required:

#### 1. Numer wersji po nieudanym zapisie (G2)

**File**: `custom_components/predictive_regulator/registry.py`, `tests/test_parameter_store.py`, `tests/test_parameters.py`

**Intent**: dane zebrane przy dwóch różnych zestawach ustawień nigdy nie mają tego samego oznaczenia ustawień.

**Contract**:
- przyczyna: zmiana obowiązuje w pamięci z numerem o jeden wyższym, zanim plik się zapisze (`R/parameter_store.py:273-281`). HA błąd zapisu tylko loguje (`homeassistant/helpers/storage.py:641-644`, obraz 2026.12.2). Po ponownym starcie wraca stary plik ze starym numerem i tym samym identyfikatorem rejestru, więc następna zmiana dostaje numer już użyty. Na kopii tolerancja 0,6 °C przed restartem i 0,7 °C po nim miały ten sam identyfikator i numer 1;
- luka powstaje, gdy integracja startuje z pliku starszego niż ustawienia, które już obowiązywały: po nieudanym albo przerwanym zapisie, także przy przeładowaniu wpisu bez restartu HA, oraz po przywróceniu starszego pliku z kopii zapasowej. Następny udany zapis w tym samym przebiegu integracji zapisuje cały stan, więc po nieudanym zapisie niczego nie gubi;
- oznaczenie zestawu ustawień to nowy zamrożony typ `VersionMark` w `registry.py`: `registry_id: str`, `number: int`, `time: datetime | None`. Podaje je własność `RegistryState.version_mark`. Jest jednym obiektem, żeby kod zbierający dane nie wziął samego numeru. Pole `RegistryState.version` zostaje i dalej rośnie o 1;
- czas pochodzi z ostatniego wpisu historii, gdy wpis ma numer bieżącej wersji. Każda zmiana, także pominięcie uszkodzonych danych i usunięcie strefy, dopisuje taki wpis. Zapis do pliku i odczyt nie zmieniają czasu, więc oznaczenie jest takie samo po ponownym starcie;
- wersja 0 nie ma czasu (`None`): oznacza pusty rejestr, a jego identyfikator jest losowy. Czasu nie ma też wersja odczytana z pliku, w którym ostatni wpis historii jest uszkodzony albo historii brak. Następna zmiana ma już czas;
- oznaczenia porównuje się tylko równością. Czas nie wyznacza kolejności, bo zegar może się cofnąć. Cofnięty zegar nie psuje oznaczenia, bo czas nadal jest inny. Dwie zmiany w tej samej chwili w jednym przebiegu różni numer;
- jeden zestaw może mieć dwa oznaczenia, na przykład gdy uszkodzona pozycja jest pomijana przy każdym starcie z pliku, którego nie da się zapisać. To nie szkodzi: dwa zestawy nie mają wspólnego;
- opis `record_skipped` mówi dziś, że jedna wersja nie może oznaczać dwóch zestawów wartości. Dostosowuje się go do nowej zasady;
- budowa pliku i jego wersja 1 zostają, nie dochodzi magazyn ani ponawianie zapisu, a zniknięcie zmiany po awarii dysku nadal jest przyjęte.

Znane ograniczenia: wartości utraconych przy awarii dysku nie da się odtworzyć z oznaczenia, da się je tylko odróżnić. Powtórka wymagałaby tego samego numeru i czasu równego co do mikrosekundy po cofnięciu zegara, kod tego nie obsługuje.

Testy w `tests/test_parameters.py`:
- nowy rejestr ma numer 0 i brak czasu, a po zmianie numer 1 i czas tej zmiany;
- dwie zmiany z tym samym czasem, jedna po drugiej: różne oznaczenia;
- z jednego stanu dwie różne zmiany, druga z czasem wcześniejszym (cofnięty zegar): ten sam numer, różne oznaczenia;
- odczyt danych bez historii, z historią, która nie jest listą, i z uszkodzonym ostatnim wpisem: brak czasu, bez wyjątku, a następna zmiana ma czas.

Testy w `tests/test_parameter_store.py`, na prawdziwym pliku, z dyskiem, który odmawia zapisu (istniejąca fikstura `disk`):
- pierwszy test: nieudany zapis, ponowny start, inna zmiana. Najpierw porównuje parę identyfikator i numer, żeby pokazać błąd na obecnym kodzie. Po poprawce porównuje `version_mark` i sprawdza też, że sam numer się powtórzył;
- trzy nieudane zmiany z rzędu, ponowny start i trzy inne zmiany: żadne oznaczenie się nie powtarza;
- następną zmianą po ponownym starcie jest wartość uczona albo usunięcie strefy, a nie zapis administratora: tak samo;
- nieudany zapis, po nim udany w tym samym przebiegu, potem ponowny start: cały stan jest taki jak przed startem. Oznaczenie wynika ze stanu, więc osobno się go nie sprawdza [właściciel, czat, 2026-12-24];
- nieudany zapis i ponowny start bez nowej zmiany: wraca cały stary stan, oznaczenia też nie sprawdza się osobno [właściciel, czat, 2026-12-24];
- uszkodzona pozycja w pliku, którego nie da się zapisać: drugi start daje ten sam zestaw wartości, a następna zmiana nie dostaje oznaczenia użytego wcześniej dla innego zestawu.

#### 2. Uczenie, które od początku opiera się o granicę (G1)

**File**: `custom_components/predictive_regulator/registry.py`, `tests/test_parameters.py`, `tests/test_repairs.py`

**Intent**: administrator dowiaduje się, że zakres ogranicza uczenie, także gdy wartość startuje z samej granicy (N4, FR-028).

**Contract**:
- dom: gdy obowiązuje wartość domyślna, a uczenie celuje poza granicę, na której ona leży, `change_learned` zapisuje tę samą wartość jako uczoną. Powstaje jedna nowa wersja z wpisem historii: stara wartość pusta, nowa równa domyślnej, pochodzenie `learned`. Zgłoszenie wylicza się wtedy z istniejących reguł i przetrwa restart. Sposób wynika z decyzji właściciela, że wartość uczona domu zostaje w pliku także wtedy, gdy jest równa domyślnej, właśnie po to, żeby dojście do tej granicy było zgłoszone (ADR 0003, punkt 7);
- granicą jest też własny zakres strefy, która czyta wartość domu i zatrzymuje jej uczenie. Zgłoszenie dotyczy wtedy tej strefy, jak dziś;
- strefa bez własnej wartości, której uczenie celuje poza granicę jej obowiązującego zakresu: obecna wartość zapisuje się jako jej własna, wyuczona, z jedną nową wersją i zgłoszeniem dla tej strefy. Nie ma znaczenia, czy strefa bierze wartość domyślną, czy zapisaną w domu. Strefa przestaje iść za domem, dopóki administrator nie wyczyści pola [właściciel, czat, 2026-12-24]. Pozostałe strefy dalej idą za domem;
- warunek jest więc wspólny: miejsce (dom albo strefa) nie ma własnej wartości. Wartość, którą miejsce już ma, zostaje bez zmian;
- cel jest poza granicą, gdy po zaokrągleniu do kroku parametru różni się od obecnej wartości, a granica leży po tej stronie, w którą celuje uczenie. Cel równy granicy niczego nie zapisuje. Cel trzeba przyciąć przed działaniem na liczbach zmiennoprzecinkowych, bo zbyt duża liczba całkowita rzuca `OverflowError` (wyszło w próbie na kopii). Przycina się go do obecnej wartości plus i minus największy krok, nigdy do dozwolonego przedziału parametru: przy progu weta 0 cel −1 zrównałby się wtedy z wartością i zapis by nie powstał;
- powtórzona próba niczego nie zmienia i nie podnosi wersji;
- w parze sprzecznej już wcześniej w miejscu, które się uczy, taki zapis jest odrzucany jak każda zmiana uczona (N8), a sprzeczność jest już w Naprawach. Dziś ta próba kończy się bez błędu i bez zmiany;
- opis `change_learned` nie mówi dziś o zapisie wartości, która się nie rusza. Dopisuje się do niego zapis wartości leżącej na granicy i to, że strefa dostaje wtedy własną wartość. Opis wymienia też wyjątek: nie dotyczy to uczenia, które oddala dom od zakresu strefy nieobejmującego jego wartości, bo to zgłasza już osobny wpis w Naprawach [właściciel, czat, 2026-12-24];
- zapisana wartość strefy działa jak każda jej własna wartość, więc może zablokować zmianę innego ustawienia domu (N8). Przykład: strefa ma zapisane 20 minut ochrony masy, a administrator podnosi w domu ochronę do 30 minut, a potem minimalny puls do 25. Drugi zapis jest odrzucany z nazwą strefy, dopóki administrator nie wyczyści albo nie podniesie jej pola. Skutek jest przyjęty [właściciel, czat, 2026-12-24].

Znane ograniczenie: wartość, którą administrator sam wpisał na granicy w tym samym miejscu, nadal nie daje zgłoszenia, gdy uczenie chce ją przekroczyć. Wartość równa domyślnej, wpisana w domu, nie jest zapisana (N1), więc liczy się jak domyślna i zgłoszenie daje. Reguła N4 mówi, że wartość administratora go nie wywołuje, a lista uwag tej fazy tego przypadku nie obejmuje.

Odrzucone sposoby: zgłaszanie każdej wartości domyślnej, która leży na granicy, dałoby fałszywe zgłoszenia zaraz po instalacji. Osobna lista zatrzymanych parametrów w pliku zmienia jego budowę, a więc wymaga nowej głównej wersji.

Testy w `tests/test_parameters.py`:
- długość ochrony masy (20 przy 20–30) z celem 10 i próg weta (0 przy 0–0,5) z celem poniżej zera: wartość bez zmian, źródło uczone, jedna wersja, jeden wpis historii, zgłoszona dolna granica. Test pada na obecnym kodzie;
- granica górna: zakres domu ustawiony przez administratora tak, że wartość domyślna jest jego górnym końcem;
- druga taka sama próba zwraca ten sam stan;
- cel równy granicy i cel, który zaokrągla się do granicy (19,6 przy kroku 1): bez zmian. Cel 19,4: zapis;
- cel tak duży, że nie mieści się w liczbie zmiennoprzecinkowej: zapis, bez wyjątku;
- wartość domu zatrzymana własnym zakresem strefy: zgłoszona jest granica strefy;
- wartość domu poza zakresem strefy i uczenie w stronę przeciwną: bez zmian, także gdy wartość leży przy tym na drugim końcu zakresu domu;
- wartość administratora na granicy, w domu inna niż domyślna i własna w strefie: bez zmian;
- sprzeczna para w domu: odmowa. Ta sama sprzeczność tylko w strefie nie blokuje domu;
- po zapisie uczenie w głąb zakresu działa, a zgłoszenie znika;
- strefa z wartością domyślną, z wartością wpisaną w domu i z wartością wyuczoną w domu: strefa dostaje własną wartość uczoną, zgłoszona jest jej granica, wartość i źródło domu się nie zmieniają;
- strefa z samym własnym zakresem: zakres zostaje, dochodzi wartość;
- po zapisie w jednej strefie zmiana wartości domu nie dociera do niej, a do drugiej strefy dociera. Wyczyszczenie pola przywraca wartość domu i kończy zgłoszenie;
- strefa z celem równym granicy: bez zmian i dalej idzie za domem;
- sprzeczna para w strefie, także odziedziczona z domu: odmowa, strefa nie dostaje własnej wartości;
- strefa z zapisanymi 20 minutami ochrony masy i dom podniesiony do 30: minimalny puls domu 25 jest odrzucany z błędem przy tym polu, z tą strefą i liczbą 20. Po wyczyszczeniu pola strefy ten sam zapis przechodzi. Bez poprawki przechodzi od razu, więc test pada na obecnym kodzie.

Testy w `tests/test_repairs.py`: zgłoszenie dla długości ochrony masy (`reached_lower`) i progu weta (`reached_lowest`) po jednej próbie uczenia od wartości startowej, w domu i w strefie (`_zone`), także po przeładowaniu. W strefie zgłoszenie znika po wyczyszczeniu pola w formularzu i po usunięciu strefy. Istniejące testy uczenia zostają bez zmian.

#### 3. Cztery teksty zgłoszeń domu (przegląd planu, F1)

**File**: `custom_components/predictive_regulator/translations/en.json`, `tests/test_package.py`

**Intent**: zgłoszenie dla domu mówi, ile wartość wynosi, a nie że regulator ją do tej liczby doprowadził. Teksty stref mówią tak już dziś.

**Contract**: w opisach czterech zgłoszeń domu zmienia się tylko początek pierwszego zdania. Tytuły, klucze, reszta opisów i teksty stref zostają.

| Klucz | Nowy opis |
|---|---|
| `reached_lower` | "{parameter}" of the home, tuned by the regulator, is {value}, the lower end of its range from {lower} to {upper}, so it cannot go any lower. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then {group}. |
| `reached_upper` | "{parameter}" of the home, tuned by the regulator, is {value}, the upper end of its range from {lower} to {upper}, so it cannot go any higher. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then {group}. |
| `reached_lowest` | "{parameter}" of the home, tuned by the regulator, is {value}. No lower value is allowed, so its range from {lower} to {upper} cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then {group}. |
| `reached_highest` | "{parameter}" of the home, tuned by the regulator, is {value}. No higher value is allowed, so its range from {lower} to {upper} cannot be widened upwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then {group}. |

Rada o rozszerzeniu zakresu nie wystarcza przy długości ochrony masy, bo ta nie może być krótsza niż minimalny puls. Tego teksty na razie nie mówią (wpis w „What We're NOT Doing”).

Test w `tests/test_package.py`: opisy wszystkich ośmiu zgłoszeń o granicy, czterech domu i czterech stref, zaczynają się od miejsca, słów „tuned by the regulator” i wartości. Dla czterech tekstów domu pada na obecnym pliku. Dzisiejsze testy sprawdzają tylko klucze i pola do podstawienia, więc samej treści nie pilnują.

#### 4. ADR 0003 i roadmapa

**File**: `docs/adr/0003-rejestr-parametrow-pracy.md`, `context/foundation/roadmap.md`

**Intent**: dokumenty opisują zachowanie po poprawkach, prostym językiem i bez odesłań do uwag, pytań i plików spoza gita. Numery punktów ADR się nie zmieniają.

**Contract**:
- ADR, punkt 10, nowe brzmienie: „**Jeden licznik wersji dla całego rejestru.** Numer rośnie o jeden przy każdym zapisie, który coś zmienia. Pominięcie uszkodzonych danych przy odczycie też tworzy nową wersję (decyzja właściciela). Jeden zestaw zapisanych wartości oznacza numer razem z czasem powstania wersji (decyzja właściciela). Sam numer może się powtórzyć. Dzieje się tak, gdy integracja startuje ze starszego pliku, na przykład po nieudanym zapisie albo po przywróceniu kopii zapasowej. Następna zmiana dostaje wtedy numer już użyty. Czas służy tylko do odróżniania wersji, nie do układania ich w kolejności, bo zegar może się cofnąć. Nie ma go wersja zerowa, czyli rejestr bez żadnej zmiany, ani wersja, której wpis w historii jest uszkodzony. Wartości domyślne pochodzą z kodu, więc wyznacza je wersja integracji. Kto opisuje zebrane dane ustawieniami, zapisuje identyfikator rejestru, numer, jego czas i wersję integracji (decyzja właściciela). Identyfikator jest stały i losowy, więc odróżnia rejestr założony od nowa od poprzedniego.” Ostatnie zdanie: [właściciel, czat, 2026-12-24];
- ADR, punkt 12, nowe zdania po zdaniach o zakresie strefy: „Dojście wartości uczonej do granicy widać w Naprawach. Gdy uczenie od początku chce wyjść poza granicę, na której wartość już leży, wartość się nie zmienia, ale rejestr zapisuje ją jako uczoną i podnosi wersję. Dzięki temu zgłoszenie powstaje także wtedy. W strefie bez własnej wartości staje się ona jej własną, więc strefa nie idzie już za zmianami domu, dopóki administrator nie wyczyści pola (decyzja właściciela). Wartości, którą administrator sam wpisał w tym miejscu, to nie dotyczy, chyba że w domu jest równa domyślnej, bo takiej rejestr nie zapisuje. Nie dotyczy to też uczenia, które oddala dom od zakresu strefy nieobejmującego jego wartości, bo to zgłasza już osobny wpis w Naprawach.” Dawne zdanie „Dojście do granicy widać w Naprawach.” pod koniec punktu znika. Układ zdań o Naprawach i ostatni wyjątek: [właściciel, czat, 2026-12-24];
- ADR, „Konsekwencje”, nowy punkt: „Ustawień, których nie ma w pliku, bo zapis się nie udał albo wrócił starszy plik z kopii zapasowej, nie da się odtworzyć z numeru i czasu wersji. Dane zebrane w tym okresie da się tylko odróżnić od pozostałych.”;
- ADR, „Konsekwencje”, nowy punkt po punkcie o własnym zakresie strefy: „Własna wartość strefy, także zapisana przez uczenie, może zablokować zmianę innego ustawienia domu. Przykład: dom ma ochronę masy 30 minut, a strefa własne 20 minut. Minimalnego pulsu domu nie da się wtedy podnieść do 25 minut, dopóki administrator nie wyczyści albo nie podniesie pola ochrony masy w tej strefie.”;
- roadmapa, S-18, „Risk”, nowe zdanie na końcu: „Zgłoszenie o dolnej granicy długości ochrony masy radzi tylko rozszerzyć zakres, a ochrona nie może być krótsza niż minimalny puls (domyślnie oba trwają 20 minut), więc tekst zgłoszenia ma tu powiedzieć także o minimalnym pulsie.”;
- roadmapa, S-18, „Unknowns”: nowa pozycja o zakresie z jedną wartością, na przykład od 75 do 75 minut. Pytanie brzmi, co ma wtedy mówić zgłoszenie, bo dziś mówi o dolnym końcu zakresu także wtedy, gdy uczenie chce w górę. Kod się nie zmienia [właściciel, czat, 2026-12-24];
- roadmapa, S-11, „Outcome”: zamiast „wersja parametrów i obok niej wersja integracji, która wyznacza ich wartości domyślne” stoi „oznaczenie wersji parametrów, czyli identyfikator rejestru, numer i czas powstania wersji, bo sam numer może się powtórzyć po nieudanym zapisie, i obok niego wersja integracji, która wyznacza ich wartości domyślne”. Pole `updated` w nagłówku ma datę zmiany.

### Success Criteria:

#### Automated Verification:

- G2 (N5): pierwszy test z kroku 1 pada na kodzie sprzed poprawki (dwa różne zestawy mają ten sam identyfikator i numer), a po poprawce przechodzi razem z przypadkami brzegowymi. Na kopii testy padają, gdy oznaczenie nie ma czasu i gdy czas pochodzi z wpisu innej wersji: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_store.py tests/test_parameters.py`
- G1 (N4, N8): nowe testy zapisu na granicy w domu i w strefie, także test zablokowanego minimalnego pulsu domu, padają na kodzie sprzed poprawki, a po niej przechodzą. Na kopii testy padają też, gdy zapis obejmuje cel równy granicy, gdy obejmuje własną wartość administratora, gdy pomija kierunek celu i gdy pomija strefę, która bierze wartość zapisaną w domu: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameters.py tests/test_repairs.py`
- Lint, format, typy i pełny pytest przechodzą na końcu fazy, bo repo nie ma osobnych bramek: `docker compose -f docker-compose.yaml run --rm ha-test`
- ADR nie odsyła do zadań, pytań, uwag ani plików spoza gita: `grep -nE '\.dev/|PM-[0-9]|parameter-registry|\b[PFNDG][0-9]+\b' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic
- Teksty zgłoszeń o granicy (N4): nowy test pada na czterech dzisiejszych tekstach domu, a po poprawce przechodzi dla domu i stref: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_package.py tests/test_repairs.py`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`

#### Manual Verification:

Krok wykonuje osobny tester w Chrome, wyłącznie w panelu testowego HA. Przed nim kopia `.dev/ha-dev/config`, po nim jej przywrócenie. Plik rejestru zmienia się tylko przy zatrzymanym HA. Krok jest potrzebny, bo zmienia się tekst widoczny w panelu, a zgłoszenia o zwykłej dolnej granicy nikt tam jeszcze nie widział.

- E7 — Wartości wyuczone domu wpisane do pliku na granicach (długość ochrony masy 20 minut przy zakresie 20–30, czas nagrzewania 30 minut przy 15–30, próg weta 0 °C, horyzont przewidywania 180 minut przy zakresie 60–180) dają cztery zgłoszenia, a opis każdego zaczyna się od słów „"nazwa" of the home, tuned by the regulator, is wartość”

Uczenia nic jeszcze nie uruchamia, a oznaczenia wersji panel nie pokazuje, więc poza tekstami nie ma czego sprawdzać ręcznie.

---

## Testing Strategy

### Poziomy testów

Źródło listy poziomów: `CLAUDE.md`, sekcja „Granice”, oraz `.claude/rules/integracja-ha.md`, sekcja „Testy”.

| Poziom | Decyzja | Faza |
|---|---|---|
| Testy w Dockerze (pytest-homeassistant w `ha-test`, z ruff, mypy i hassfest) | robimy: reguły bez `hass` (`tests/test_parameters.py`), trwałość i start (`tests/test_parameter_store.py`, `tests/test_init.py`), migracja (`tests/test_migration.py`), formularze (`tests/test_parameter_flow.py`, `tests/test_options_flow.py`), akcja (`tests/test_services.py`), zgłoszenia (`tests/test_repairs.py`), teksty i układ pakietu (`tests/test_package.py`) | 2, 3, 4, 5, 6, 7, 8 |
| Test manualny | robimy: `Manual Verification` faz; dokumenty czyta właściciel, panel testowego HA na `localhost:18123` sprawdza subagent-tester w Chrome | 1, 3, 4, 5, 6, 7, 8 |

#### Przypadki zewnętrzne

Brak.

### Kryteria i testy

| Kryterium | Zachowanie (reguła biznesowa) | Skutek braku testu | Przypadki brzegowe z dziedziny | Poziom | Faza | Test |
|---|---|---|---|---|---|---|
| E1 | Zmieniona wartość domu obowiązuje od razu i po restarcie | Administrator widzi nową wartość, a regulator używa starej | klasy danych N1 | Testy w Dockerze, Test manualny | 2, 3, 4 | `tests/test_parameter_flow.py` test zapisu każdej grupy domu; `tests/test_parameter_store.py` test ponownego startu; Manual: E1 — zmiana w pięciu grupach |
| E2 | Strefa bez własnej wartości idzie za domem, z własną nie | Zmiana domu nie dociera do stref albo nadpisuje ich ustawienia | klasy danych N1 | Testy w Dockerze, Test manualny | 2, 5 | `tests/test_parameter_flow.py` test dziedziczenia i wyczyszczenia pola; Manual: E2 — własna histereza strefy |
| E3 | Wartość niedozwolona się nie zapisuje | Regulator pracuje na wartości, której nikt nie dopuścił | klasy danych N2 | Testy w Dockerze | 2, 4, 5 | `tests/test_parameters.py` testy granic i kroku; `tests/test_parameter_flow.py` test odrzucenia pola |
| E4 | Wykluczające się wartości są odrzucane z wyjaśnieniem | Zawór zostaje zamknięty mimo chłodu, bo granica leży poniżej nastawy | klasy danych N8 | Testy w Dockerze, Test manualny | 2, 4, 5, 8 | `tests/test_parameters.py` testy par; `tests/test_services.py` test nastawy wobec granicy; Manual: E4 — granica 23,0 przy nastawie 23,5 |
| E5 | Offset po aktualizacji ma tę samą wartość, a strefa może mieć własny | Aktualizacja po cichu zmienia granicę korekty odczucia | klasy danych N7 | Testy w Dockerze, Test manualny | 4, 5 | `tests/test_migration.py` testy przeniesienia i nieudanego zapisu; Manual: E5 — offset sprzed aktualizacji i offset strefy |
| E6 | Każda zmiana ma wersję, czas i pochodzenie | Zebranych danych nie da się powiązać z ustawieniami, przy których powstały | klasy danych N5 | Testy w Dockerze | 2, 3, 8 | `tests/test_parameters.py` testy wersji, historii i oznaczenia wersji; `tests/test_parameter_store.py` test wersji po restarcie i testy oznaczenia po nieudanym zapisie |
| E7 | Wartość uczona trzyma się zakresu i kroku, a granicę widać w Naprawach | Regulator uczy się w ścianę i nikt o tym nie wie | klasy danych N3, N4 | Testy w Dockerze, Test manualny | 2, 6, 7, 8 | `tests/test_parameters.py` testy zapisu uczonego, także od wartości na granicy; `tests/test_repairs.py` testy zgłoszenia granicy, także od wartości na granicy; `tests/test_package.py` test tekstów zgłoszeń o granicy; Manual: E7 — skrajna granica i cztery teksty domu |
| E8 | Uszkodzony rejestr nie zatrzymuje regulatora i jest zgłoszony | Dom zostaje bez regulatora albo działa na innych wartościach bez wiedzy administratora | brak pliku; zły JSON; JSON o złej budowie, także bez sekcji domu albo stref; jedna zła pozycja obok dobrych; strefa uszkodzona w całości; plik z nowszej wersji | Testy w Dockerze, Test manualny | 3, 6, 7 | `tests/test_parameter_store.py` testy uszkodzonego pliku; `tests/test_repairs.py` test zgłoszenia; Manual: E8 — uszkodzony plik i uszkodzona wartość, zignorowane zgłoszenie |
| E9 | Usunięta strefa nie zostawia wartości | Nowa strefa albo ochrona masy dostaje cudze ustawienia | klasy danych N6 | Testy w Dockerze, Test manualny | 3, 5 | `tests/test_parameter_store.py` testy usunięcia strefy i wpisu; Manual: E9 — strefa o tej samej nazwie |
| E10 | Nowy odstęp cyklu działa bez restartu | Regulator liczy decyzje w starym rytmie albo ma dwa cykle naraz | najmniejszy i największy odstęp; zmiana dwa razy z rzędu; zmiana innego parametru; wyładowanie po zmianie | Testy w Dockerze, Test manualny | 3, 4 | `tests/test_init.py` testy timera; Manual: E10 — cykl co minutę |

### Manual Testing Steps:

1. Przed wdrożeniem kodu fazy 4 na testowe HA: ustawić offset inny niż domyślny w obecnym formularzu.
2. Po każdej zmianie kodu restart `ha-dev`, bo montuje katalog integracji tylko do odczytu, i kopia `.dev/ha-dev/config` przed celowym uszkodzeniem pliku.
3. Kroki z `Manual Verification` faz, każdy ze zrzutem ekranu i wyciągiem z dziennika.

## Performance Considerations

Cykl nie czyta dysku: odstęp i wartości są w pamięci. Plik rejestru zapisuje się tylko przy zmianie, w całości. Odstępstw jest najwyżej 21 na dom i 20 na strefę, a historia ma limit 1000 wpisów, czyli szacunkowo 150 kB. Po wielu okresach plik nie rośnie ponad ten limit. Tempo zapisów uczonych jest nieznane do S-18; wtedy trzeba ocenić, czy zapis całego pliku nadal wystarcza.

## Migration Notes

Wpis przechodzi z `minor_version` 1 na 2, a offset z opcji do rejestru (faza 4). Wpis bez zapisanych opcji tylko podnosi wersję. Powrót do starszego kodu po migracji daje offset domyślny, bo stary kod czyta opcje. Integracja działa dziś tylko na testowym HA.

### Kroki wdrożeniowe

Brak. Migracja wykonuje się sama przy starcie wpisu, a integracja nie jest zainstalowana na produkcji.

## References

- PRD: `context/foundation/prd.md` (FR-004, FR-005, FR-028, „Parametry pracy”, pytania 8, 10 i 21)
- Roadmapa: `context/foundation/roadmap.md` (S-02)
- ADR: `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`
- Reguły: `.claude/rules/integracja-ha.md`
- Poprzedni plan: `context/archive/2026-12-15-installation-config/plan.md`
- Dane o obecnym sterowaniu: `docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md`
- Kod HA 2026.12.2 w obrazie: `homeassistant/helpers/storage.py:292-674`, `homeassistant/config_entries.py:990-1018, 2867-2929, 4192-4214`, `homeassistant/data_entry_flow.py:940-966`

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Dokumenty: decyzje o rejestrze

#### Automated

- [x] 1.1 Nowe zdania nie odwołują się do `.dev/` ani do identyfikatorów zmian: `git diff -U0 -- context/foundation docs/adr | grep -nE '^\+.*(\.dev/|PM-[0-9]|parameter-registry)'` nie zwraca trafień poza kolumną `Change ID` roadmapy, a `grep -nE '\.dev/|PM-[0-9]|parameter-registry' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic — 9fb907e
- [x] 1.2 Każdy parametr z tabeli „Wartości parametrów” tego planu jest w tabeli PRD z tą samą wartością — 9fb907e

#### Manual

- [x] 1.3 Właściciel czyta ADR 0003 i zmienione miejsca PRD i roadmapy i potwierdza zgodność ze swoimi decyzjami — 9fb907e

### Phase 2: Katalog parametrów i reguły rejestru

#### Automated

- [x] 2.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 4d24e9f
- [x] 2.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameters.py tests/test_installation_model.py tests/test_package.py` — 4d24e9f
- [x] 2.3 Reguły N1, N2, N3, N5, N8, N10 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 4d24e9f

### Phase 3: Trwały zapis i cykl

#### Automated

- [x] 3.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 7de321a
- [x] 3.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_store.py tests/test_init.py tests/test_package.py tests/test_repairs.py tests/test_subentry_flows.py` — 7de321a
- [x] 3.3 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 7de321a
- [x] 3.4 Reguły N2, N5, N6, N9 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 7de321a

#### Manual

- [x] 3.5 E8 — W testowym HA integracja startuje bez pliku rejestru i z celowo uszkodzonym plikiem, a dziennik nie ma wyjątków `predictive_regulator` — 7de321a

### Phase 4: Formularz domu i przeniesienie offsetu

#### Automated

- [x] 4.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 24e64fd
- [x] 4.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_migration.py tests/test_options_flow.py tests/test_services.py tests/test_installation_model.py tests/test_init.py tests/test_package.py` — 24e64fd
- [x] 4.3 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 24e64fd
- [x] 4.4 Reguły N1, N2, N7, N8, N9, N10, N11 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 24e64fd

#### Manual

- [x] 4.5 E5 — Offset ustawiony w testowym HA przed aktualizacją kodu na wartość inną niż domyślna ma po restarcie tę samą wartość w parametrach domu, a formularz nastawy już go nie pokazuje — 24e64fd
- [x] 4.6 E1 — W każdej z pięciu grup zmiana jednego parametru zapisuje się, jest widoczna po ponownym otwarciu i po restarcie testowego HA — 24e64fd
- [x] 4.7 E4 — Granica bezpieczeństwa 23,0 °C przy nastawie 23,5 °C jest odrzucona z komunikatem, a akcja i formularz odrzucają nastawę równą granicy — 24e64fd
- [x] 4.8 E10 — Po zmianie odstępu cyklu na 1 minutę dziennik testowego HA pokazuje cykle co minutę bez restartu — 24e64fd

### Phase 5: Formularz strefy

#### Automated

- [x] 5.1 Lint, format i typy przechodzą dla `custom_components` i `tests`: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests && mypy custom_components tests"` — 99fcaad
- [x] 5.2 Testy obszaru przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_package.py` — 99fcaad
- [x] 5.3 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 99fcaad
- [x] 5.4 Reguły N1, N2, N6, N8, N9, N10, N11 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 99fcaad

#### Manual

- [x] 5.5 E2 — Strefa z własną histerezą zachowuje ją po zmianie wartości domu, a po wyczyszczeniu pola pokazuje w opisie wartość domu — 99fcaad
- [x] 5.6 E5 — Strefa ma własny offset, inny niż dom, także po restarcie testowego HA — 99fcaad
- [x] 5.7 E9 — Po usunięciu strefy i dodaniu nowej o tej samej nazwie jej pola są puste — 99fcaad

### Phase 6: Zgłoszenia w Naprawach

#### Automated

- [x] 6.1 Pełny przebieg lintu, typów i testów przechodzi, bo to ostatnia faza: `docker compose -f docker-compose.yaml run --rm ha-test` — 91ee002
- [x] 6.2 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 91ee002
- [x] 6.3 Reguły N2, N4, N8, N9 przypięte testami z kolumny „Testy miejsc” mapy (każde miejsce swoim testem na podanym poziomie, z klasami danych z mapy; test pada na najprostszej błędnej implementacji) — 91ee002

#### Manual

- [x] 6.4 E8 — Jedna celowo uszkodzona wartość w pliku rejestru testowego HA daje zgłoszenie w Naprawach z nazwą parametru, a pozostałe wartości działają; po poprawnym zapisie w formularzu zgłoszenie znika — 91ee002

### Phase 7: Poprawki przed MR (iteracja 1)

#### Automated

- [x] 7.1 Test startu przechodzi na kodzie sprzed przeniesienia, a na kopii poza repo każdy z dwóch przypadków pada na swoim przestawieniu (odczyt nazw albo czyszczenie stref za budową modelu): `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_init.py`
- [x] 7.2 Po samym przeniesieniu zgłoszeń, przed krokiem 3, lint, typy i pełny pytest są zielone (`docker compose -f docker-compose.yaml run --rm ha-test`), jedyną zmianą w `tests/` od początku fazy jest test startu, a przeniesione funkcje różnią się od dawnych tylko czterema nazwami
- [x] 7.3 F1 przypięte testami: zgłoszenie zignorowane przed restartem wraca po nowym uszkodzeniu i nie wraca bez niego, gdy plik da się zapisać, przy starcie wpisu i przy przenoszeniu offsetu. Na kopii testy padają po usunięciu kasowania i po kasowaniu przy każdym starcie: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_repairs.py tests/test_parameter_store.py tests/test_migration.py`
- [x] 7.4 Pięć tekstów przypiętych testami, a na kopii testy padają, gdy strefa dostaje błąd domu, gdy granica skrajna daje dawny tekst i gdy menu nie dostaje nazwy strefy: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_flow.py tests/test_repairs.py tests/test_package.py`
- [x] 7.5 Usunięcie powtórzeń rusza na zielonym pełnym pytest, w `tests/test_parameter_flow.py` i `tests/test_parameters.py` tylko usuwa linie (218), a testy z prawej kolumny tabeli zostają. Po usunięciu, na kopii, `tests/test_repairs.py` nadal pada, gdy zgłoszenie granicy obejmuje wartość administratora, gdy pomija strefę i gdy zatwierdzenie domu nie zdejmuje zgłoszenia o odtworzonym pliku
- [x] 7.6 ADR nie odsyła do zadań, pytań, uwag ani plików spoza gita: `grep -nE '\.dev/|PM-[0-9]|parameter-registry|\b[PFND][0-9]+\b' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic, a `grep -n 'do rozstrzygnięcia przed `S-14`' context/foundation/roadmap.md` i `grep -n 'przed uruchomieniem na jego instalacji' context/foundation/prd.md` też nie
- [x] 7.7 Lint, format, typy i pełny pytest przechodzą na końcu fazy, bo repo nie ma osobnych bramek: `docker compose -f docker-compose.yaml run --rm ha-test`
- [x] 7.8 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`

#### Manual

- [x] 7.9 E8 — Zgłoszenie o uszkodzonej wilgotności odniesienia, zignorowane w Naprawach, po zwykłym restarcie HA zostaje ukryte. Po następnym restarcie z dodatkowo uszkodzoną granicą bezpieczeństwa domu jest znów widoczne i wymienia obie wartości
- [x] 7.10 E8 — Zgłoszenie o odtworzonym pliku, zignorowane w Naprawach, po zwykłym restarcie HA zostaje ukryte. Po następnym restarcie z plikiem bez części domu jest znów widoczne i podaje nową nazwę odłożonego pliku
- [x] 7.11 E7 — Wartość wyuczona wpisana do pliku na skrajnej granicy (próg weta 0 °C) daje zgłoszenie, które nie każe rozszerzać zakresu, a na zwykłej granicy (czas nagrzewania 30 minut przy zakresie 15–30) daje dotychczasowy tekst
- [x] 7.12 Uszkodzone ustawienie strefy ma przy pustym polu tekst o wartości domu, zgłoszenie o odtworzonym pliku mówi, że wartości wróciły do domyślnych, a zgłoszenie o strefie poza zakresem nie mówi o niedostrajaniu
- [x] 7.13 Menu grup strefy pokazuje pod tytułem jej nazwę, a menu domu nie ma opisu

### Phase 8: Poprawki przed MR (iteracja 1)

#### Automated

- [x] 8.1 G2 (N5): pierwszy test z kroku 1 pada na kodzie sprzed poprawki (dwa różne zestawy mają ten sam identyfikator i numer), a po poprawce przechodzi razem z przypadkami brzegowymi. Na kopii testy padają, gdy oznaczenie nie ma czasu i gdy czas pochodzi z wpisu innej wersji: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameter_store.py tests/test_parameters.py`
- [x] 8.2 G1 (N4, N8): nowe testy zapisu na granicy w domu i w strefie, także test zablokowanego minimalnego pulsu domu, padają na kodzie sprzed poprawki, a po niej przechodzą. Na kopii testy padają też, gdy zapis obejmuje cel równy granicy, gdy obejmuje własną wartość administratora, gdy pomija kierunek celu i gdy pomija strefę, która bierze wartość zapisaną w domu: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_parameters.py tests/test_repairs.py`
- [x] 8.3 Lint, format, typy i pełny pytest przechodzą na końcu fazy, bo repo nie ma osobnych bramek: `docker compose -f docker-compose.yaml run --rm ha-test`
- [x] 8.4 ADR nie odsyła do zadań, pytań, uwag ani plików spoza gita: `grep -nE '\.dev/|PM-[0-9]|parameter-registry|\b[PFNDG][0-9]+\b' docs/adr/0003-rejestr-parametrow-pracy.md` nie zwraca nic
- [x] 8.5 Teksty zgłoszeń o granicy (N4): nowy test pada na czterech dzisiejszych tekstach domu, a po poprawce przechodzi dla domu i stref: `docker compose -f docker-compose.yaml run --rm ha-test pytest tests/test_package.py tests/test_repairs.py`
- [x] 8.6 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`

#### Manual

- [x] 8.7 E7 — Wartości wyuczone domu wpisane do pliku na granicach (długość ochrony masy 20 minut przy zakresie 20–30, czas nagrzewania 30 minut przy 15–30, próg weta 0 °C, horyzont przewidywania 180 minut przy zakresie 60–180) dają cztery zgłoszenia, a opis każdego zaczyna się od słów „"nazwa" of the home, tuned by the regulator, is wartość”
