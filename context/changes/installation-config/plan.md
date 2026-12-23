# Konfiguracja instalacji — plan implementacji

## Overview

Change type: feature

Administrator opisuje instalację ogrzewania podłogowego wyłącznie konfiguracją HA, według „Modelu instalacji” z PRD. Konfiguracja obejmuje:
- ustawienia regulatora: nastawę główną i offset, czyli granicę korekty odczucia;
- obiegi grzewcze, strefy i pomieszczenia;
- urządzenia regulatora, czyli mapę „urządzenie regulatora → encja HA” (przełączniki zaworów ze znaczeniem stanu „otwarty”, czujniki temperatury i wilgotności);
- sprzężenia cieplne między strefami.

Regulator składa z tego zamrożony model w pamięci. Pozycję z martwym odwołaniem pomija i zgłasza w Naprawach HA. Do HA niczego nie wystawia: nie tworzy encji, nie ujawnia wartości wewnętrznych. Odpowiada kawałkowi S-01 (`installation-config`) w `context/foundation/roadmap.md`, wymagania PRD FR-001…FR-004. Na tym modelu stoi każda późniejsza decyzja regulatora (S-02…S-18).

## Current State Analysis

- Integracja ma jeden pusty wpis tworzony bez formularza (`data={}`, `VERSION = 1`, `single_config_entry: true`), cykl co 5 min, który niczego nie czyta, i zero formularzy ([config_flow.py:19-25](custom_components/predictive_regulator/config_flow.py:19), [__init__.py:75-91](custom_components/predictive_regulator/__init__.py:75)).
- Każdy `# type: ignore` musi mieć postać `# type: ignore[misc]  # Any from HA API: <powód>` i dziś są 4 takie miejsca ([tests/test_package.py:277-286](tests/test_package.py:277)). mypy działa w trybie strict ze wszystkimi flagami `disallow_any_*`, także dla testów.
- Próba techniczna w kopii repo (scratchpad sesji planowania, 2026-12-15) potwierdziła na obrazie `ha-test` 2026.12.2:
  - podwpisy z formularzami, zmianą podwpisu, formularzem opcji i testami przechodzą ruff, mypy, pytest i hassfest bez żadnego nowego `# type: ignore`;
  - cały `Any` z API HA mieści się w jednym module granicznym, zawężany przez `cast(...)` do typów bez `Any`. mypy nie zgłasza `Any` w argumencie `cast`, tylko w typie wyniku;
  - kod musi importować `probatio` wprost. `voluptuous` w obrazie to osobny pakiet 0.16.0, a `vol.Schema` daje błąd typu tam, gdzie HA oczekuje `probatio.Schema`;
  - kroki `ConfigSubentryFlow` i `OptionsFlow` mogą zwracać własny typ wyniku, bo HA nie deklaruje ich w klasie bazowej. Główny `async_step_user` nie może, więc jego dotychczasowy wyjątek zostaje;
  - dekorator `@callback` na hookach `ConfigFlow` (`async_get_supported_subentry_types`, `async_get_options_flow`) łamie `disallow_any_decorated`. Bez dekoratora HA woła je poprawnie;
  - w testach wywołanie HA trzeba rzutować przed `await`: `await cast("Coroutine[object, object, T]", ...)`. Literał słownika przekazany do parametru `Mapping[str, Any]` daje `dict[Any, Any]`, a słownik w zmiennej z typem nie;
  - hassfest wymaga w tłumaczeniu każdego typu podwpisu kluczy `entry_type`, `initiate_flow.user` i `step`, ale nie porównuje tłumaczeń z kodem (przegląd planu: `script/hassfest/translations.py:243`, `:273-279`). Sekcja `options`, jeśli jest, wymaga `step`; sekcja `services` wymaga `name` i `description` akcji oraz `name` każdego pola (`:615-624`); `exceptions.<klucz>` wymaga `message` (`:371-376`). Powody przerwań nie są wymagane, ale bez tekstu interfejs pokazuje surowy klucz;
  - wartość spoza `min`/`max` `NumberSelector` kończy się wyjątkiem `InvalidData` w `async_configure`, zanim krok się wykona;
  - przy zarejestrowanym słuchaczu zmian `async_update_reload_and_abort` rzuca `ValueError` (`config_entries.py:4115`). Jeden słuchacz z `async_schedule_reload` przeładowuje wpis po dodaniu, zmianie i usunięciu podwpisu oraz po zmianie opcji.
- Fakty o HA 2026.12.2 z researchu, potwierdzone w obrazie:
  - dodanie, zmiana i usunięcie podwpisu wołają tylko słuchaczy zmian (`config_entries.py:2893-2933`);
  - HA nie zna odwołań między podwpisami i nie pozwala zablokować usunięcia (`components/config/config_entries.py:861-881`);
  - `unique_id` podwpisu jest unikalne w obrębie wpisu (`config_entries.py:2979`);
  - `EntitySelector` sprawdza po stronie serwera tylko domenę podaną wprost w konfiguracji. Domeny i klasy urządzenia z `filter`, którego używa formularz, nie sprawdza (`helpers/selector.py:1179-1195`), więc robi to integracja.
- `async_register_admin_service` sprawdza administratora tylko przy `context.user_id` (`helpers/service.py:1008-1013` w obrazie 2026.12.2). Wywołanie z automatyzacji przechodzi bez sprawdzenia.
- Testowe HA (`ha-dev`, `localhost:18123`) montuje `custom_components/predictive_regulator` tylko do odczytu. Nie ma żadnej encji `switch` ani czujnika temperatury czy wilgotności.
- PRD i roadmapa mają niezacommitowane poprawki z kroku frame: sekcję „Model instalacji”, przeredagowane FR-001…FR-006, FR-017, FR-018, FR-024, FR-033…FR-035, pytania otwarte 21–24 oraz S-01, S-10, S-11, S-13 i S-16 w roadmapie.

## Desired End State

Administrator w testowym HA, wyłącznie z panelu i bez restartu HA:
- ustawia w „Konfiguruj” nastawę główną (18,0–26,0 °C, krok 0,1, domyślnie 23,5) i offset: dolna granica od −1,5 do 0, górna od 0 do +1,5, domyślnie −1,0 / +1,0. Wartość spoza zakresu formularz odrzuca;
- może zmienić nastawę akcją `predictive_regulator.set_setpoint`. O wyniku decyduje użytkownik w wywołaniu: administrator przechodzi, także przez przycisk na pulpicie i skrypt, który sam uruchomił. Odrzucane są wywołania bez użytkownika (automatyzacja, także uruchomiona ręcznie przez „Uruchom akcje”, i skrypt uruchomiony z automatyzacji) oraz wywołania zwykłego użytkownika;
- dodaje, zmienia i usuwa obiegi, strefy (każda w jednym obiegu), urządzenia, pomieszczenia (każde w jednej strefie, z urządzeniami) i sprzężenia (para dwóch różnych stref).

Po każdej zmianie regulator przeładowuje się i ma w `runtime_data` zamrożony model zgodny z konfiguracją. Pozycja z martwym odwołaniem wypada z modelu i ma zgłoszenie w Naprawach, które znika po naprawie. Regulator nie tworzy żadnej encji.

### Wymagania PRD pokryte przez plan

- FR-001: opis instalacji według modelu (obiegi, strefy, pomieszczenia, sprzężenie stref) bez zmian w kodzie i bez reinstalacji — fazy 4, 5, 6.
- FR-002: pomieszczenie → strefa, strefa → obieg, pomieszczeniom przełączniki i czujniki; strefa może nie mieć przełącznika ani czujnika. Faza 1 dopisuje czujnik wilgotności — fazy 4, 5.
- FR-003: znaczenie stanu „otwarty” każdego przełącznika — faza 4.
- FR-004: nastawa główna i offset z odrzuceniem wartości spoza zakresu; nastawę zmienia tylko administrator — fazy 2, 3.

### Technical criteria (added by this plan)

- Cały `Any` z API HA w kodzie integracji jest w jednym module granicznym `schema.py`. Kod integracji nie dodaje żadnego nowego `# type: ignore`, a test pakietu pilnuje, że `cast(` w `custom_components/` występuje tylko w `schema.py`.
- Model instalacji to zamrożone dataclassy, budowane czystą funkcją bez dostępu do `hass`, z wejściem dającym się serializować (dane podwpisów, opcje, wycinek rejestru encji).
- Odwołania między pozycjami trzymają stały identyfikator podwpisu (`subentry_id`), więc zmiana nazwy niczego nie psuje. Urządzenie trzyma czytelny `entity_id` HA.
- Jeden słuchacz zmian wpisu przeładowuje wpis po każdej zmianie podwpisu i opcji. Kod nie używa `async_update_reload_and_abort` ani `OptionsFlowWithReload`.
- Integracja nie tworzy encji ani stanów także przy wpisie z pełną konfiguracją.
- Hassfest 2026.12.2 zgłasza „Invalid integrations: 0”. ruff, mypy i pytest przechodzą w `ha-test`.

### Key Discoveries:

- Wzorzec typowanego wyniku flow bez `Any` jest w [tests/test_config_flow.py:18-32](tests/test_config_flow.py:18): `FlowOutcome` jako TypedDict i `cast`.
- Wzorzec zgłoszenia w Naprawach z tłumaczeniem jest w [__init__.py:56-71](custom_components/predictive_regulator/__init__.py:56): `is_persistent=False`, `translation_key`, usuwanie po udanym starcie.
- Test [tests/test_init.py:82-102](tests/test_init.py:82) pilnuje braku encji i zgłoszeń, ale tylko przy pustym wpisie.
- Test [tests/test_package.py:158-173](tests/test_package.py:158) pilnuje tylko kluczy tłumaczeń z F-01. Tekst `config.step.user.description` („It has no settings yet.”) przestanie być prawdziwy.
- Wzorce core 2026.12.2: `bayesian` (podwpis z `EntitySelector`, reconfigure, słuchacz z przeładowaniem) i `switch_as_x` (`invert` jako znaczenie odwróconego stanu).

## Mapa zmiany

> Zbudowana przez agenta `plan-mapa` (2026-12-15) i uzupełniona w planowaniu. Bez listy plików gałęzi: bieżąca gałąź to `main`, czyli gałąź docelowa, a repo nie ma zdalnego. Cały nowy kod S-01 jest `wprowadzana`, kod F-01 jest `zastana`, chyba że wiersz mówi inaczej. Brak analizy biznesowej, więc źródłami reguł są PRD, `frame.md`, `research.md`, decyzje właściciela z 2026-12-15 i reguły repo. Lekcji i faktów projektu nie ma. Mapa zawiera tylko tabele i punkty, bez pól wyboru: stan pracy jest w `## Progress`.

### Reguły
| ID | Reguła | Zakres | Źródło | Miejsca, które jej pilnują | Klasy danych testowych | Faza | Największa wartość pośrednia | Odczyt z kilku źródeł | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|---|
| N1 | Strefa ma dokładnie jeden obieg, pomieszczenie dokładnie jedną strefę, a obieg pomieszczenia wynika ze strefy (pomieszczenie nie ma pola obiegu). Nazwy są unikalne w obrębie typu po normalizacji (wielkość liter, spacje na brzegach i wielokrotne). Unikalność sprawdzają kroki formularzy, porównując znormalizowane tytuły pozycji tego typu z pominięciem samej pozycji. Podwpisy z nazwą (obieg, strefa, urządzenie, pomieszczenie) nie mają `unique_id`, bo tytuł zmienia też polecenie HA z pominięciem formularza (M13), a `unique_id` z nazwy zostałby nieaktualny. Model nie zależy od unikalności nazw: duplikat zapisany poza formularzem nie wyklucza pozycji. Odwołania trzymają `subentry_id`. | wprowadzana | `prd.md` sekcja „Model instalacji”, FR-002; decyzje właściciela 2026-12-15; przegląd planu 2026-12-15 (właściciel: unikalność po tytułach) | nowe: schematy podwpisów obieg, strefa, pomieszczenie w `schema.py`; nowe: walidacja w krokach flow (istnienie rodzica, unikalność tytułu w typie); nowe: budowa modelu w `installation.py`; nowe: testy | nazwy „Parter” i „ parter ” w tym samym typie (duplikat); ta sama nazwa w dwóch typach, np. obieg „Parter” i strefa „Parter” (dozwolone, porównanie tylko w obrębie typu); edycja pozycji bez zmiany nazwy (sama pozycja nie jest duplikatem); tytuł strefy zmieniony poleceniem `config_entries/subentries/update` na nazwę innej strefy (model buduje obie, następna edycja którejkolwiek w formularzu żąda innej nazwy); dodanie strefy o dawnej nazwie strefy przemianowanej tym poleceniem (przyjęte, bez fałszywego duplikatu); strefa wskazująca nieistniejący obieg; pomieszczenie bez strefy; schemat pomieszczenia bez klucza obiegu; zmiana nazwy strefy, po której pomieszczenia nadal do niej należą; dodanie strefy bez żadnego obiegu, pomieszczenia bez żadnej strefy i sprzężenia przy jednej strefie (przerwanie z czytelnym powodem, nie formularz nie do zapisania); to samo przy edycji: strefa po usunięciu wszystkich obiegów, pomieszczenie po usunięciu wszystkich stref, sprzężenie po usunięciu jednej z dwóch stref; pomieszczenie bez urządzeń przy braku urządzeń (zapis się udaje) | 4, 5 | — | nie | Grep `subentr` w `custom_components/`: brak trafień. Unikalność `unique_id` wspólna dla wpisu i pomijająca `None`: `config_entries.py:2979-2987`. Zmiana tytułu bez kroków integracji i bez zmiany `unique_id`: `components/config/config_entries.py:820-856` |
| N2 | Pozycja z martwym odwołaniem wypada z modelu i dostaje zgłoszenie w Naprawach; reszta działa. Odwołanie wymagane do rodzica (strefa → obieg, pomieszczenie → strefa, sprzężenie → strefy) wyłącza pozycję, kaskadowo. Martwe odwołanie z listy (pomieszczenie → urządzenie) wyłącza tylko to odwołanie, a zgłoszenie dostaje pomieszczenie. Urządzenie, którego encji nie ma w rejestrze HA albo którego encja jest wyłączona w rejestrze (`disabled_by` ustawione, encja bez stanu), wypada. Zgłoszenie znika po naprawie i przy wyładowaniu wpisu. Formularze nie zapisują nowego martwego odwołania. | wprowadzana | decyzja właściciela 2026-12-15 („wyłączyć pozycję i zgłosić”); `research.md` (HA nie sprawdza odwołań i nie blokuje usunięcia) | nowe: `installation.py` (wyliczenie wykluczeń); nowe: `__init__.py` (tworzenie i usuwanie zgłoszeń per pozycja, `async_on_unload`); nowe: `translations/en.json` (`issues`); nowe: walidacja odwołań w krokach flow; nowe: testy | kaskada: obieg usunięty, więc strefa i jej pomieszczenia wypadają, a sprzężenie z tą strefą też; urządzenie usunięte i wskazane z dwóch pomieszczeń (oba zostają bez niego, dwa zgłoszenia); encja zmieniła `entity_id`; encja przywrócona, więc po przeładowaniu zgłoszenie znika; dwa przeładowania z rzędu dają jedno zgłoszenie na pozycję; pozycja ze zgłoszeniem usunięta, więc zgłoszenie znika; pusta konfiguracja bez zgłoszeń; zgłoszenie wersji HA nietknięte przez sprzątanie; encja urządzenia wyłączona w rejestrze po zapisie (urządzenie wypada ze zgłoszeniem „encja wyłączona”, po włączeniu i przeładowaniu zgłoszenie znika) | 6 | — | tak (podwpisy, opcje, rejestr encji) | Grep `entity_registry`, `add_update_listener`, `subentr` w `custom_components/`: brak trafień, mechanizm w całości nowy. Usunięcie bez blokady: `components/config/config_entries.py:861-881` |
| N3 | Sprzężenie to para dwóch różnych stref, nieuporządkowana, bez duplikatów. Zapis ma stabilny porządek stron (strony posortowane po `subentry_id`, pola `zone_a`, `zone_b`), żeby zmieściły się przyszłe dwa współczynniki A→B i B→A. | wprowadzana | `prd.md` „Model instalacji” (sprzężenie cieplne); decyzja właściciela 2026-12-15 (osobna lista par stref, wiele do wielu) | nowe: schemat podwpisu sprzężenia; nowe: `unique_id` pary z posortowanych identyfikatorów; nowe: walidacja w kroku flow; nowe: model; nowe: testy | (A,B) i (B,A) jako duplikat; (A,A) odrzucone; trójkąt A-B, B-C, A-C (bez duplikatów); strefa z pary usunięta, potem dodana nowa o tej samej nazwie (stare sprzężenie zostaje martwe, bo inny `subentry_id`); zmiana nazwy strefy z pary (sprzężenie żyje); para ze strefą niesterowaną (dozwolona) | 5 | — | nie | Grep `subentr` w `custom_components/`: brak trafień |
| N4 | Każdy przełącznik zaworu ma ustawione znaczenie stanu „otwarty”: `on` albo `off`, bez wartości domyślnej w formularzu. | wprowadzana | FR-003 | nowe: pole w schemacie urządzenia rodzaju „przełącznik zaworu”; nowe: model; nowe: testy | „otwarty” = `off` (implementacja z `if value:` gubi wartość fałszywą); brak pola przy przełączniku odrzucony; wartość spoza `on`/`off` odrzucona; pole przy czujniku nieobecne; zapis i odczyt przez `ConfigSubentry.data` zachowuje wartość | 4 | — | nie | Grep `subentr` w `custom_components/`: brak trafień |
| N5 | Urządzenie ma rodzaj, ustalany przy dodaniu i niezmienny: przełącznik zaworu, czujnik temperatury albo czujnik wilgotności. Wskazuje encję z rejestru HA zgodną z rodzajem: `switch`; `sensor` z klasą `temperature`; `sensor` z klasą `humidity`. Klasa pochodzi z rejestru (`device_class`, a gdy jej brak, `original_device_class`). Encja zapisana jako czytelny `entity_id`. Jedna encja HA to najwyżej jedno urządzenie regulatora. Encja wyłączona w rejestrze jest odrzucana, bo nigdy nie ma stanu. Encja ukryta i encja integracji, która się nie załadowała, są przyjmowane: brak ich stanu obsługuje kawałek, który czyta stan: dla czujnika S-06 (nieświeży czujnik), dla przełącznika S-05 (odczyt stanu zaworu przed decyzją). | wprowadzana | decyzje właściciela 2026-12-15 (mapa urządzeń, czytelny `entity_id`, wilgotność w S-01); przegląd planu 2026-12-15 (właściciel: wyłączona encja odrzucana); `prd.md` „Panel regulatora” (wejścia to rzeczywiste encje) | nowe: schemat urządzenia z `EntitySelector` w `schema.py`; nowe: walidacja w kroku flow (rejestr, domena, klasa, duplikat encji); nowe: normalizacja UUID z selektora do `entity_id`; nowe: testy | `sensor` z klasą `humidity` jako czujnik temperatury; `sensor` bez klasy; encja z klasą nadpisaną przez użytkownika na `temperature` (przyjęta); `valve.*`, `input_boolean.*`, `binary_sensor.*` jako przełącznik; encja spoza rejestru (odrzucona); UUID z rejestru zamiast `entity_id` (zapisany jako `entity_id`); ta sama encja w drugim urządzeniu (odrzucona); encja wyłączona w rejestrze (odrzucona); encja ukryta (przyjęta); encja z wpisem integracji, który się nie załadował (przyjęta) | 4, 6 | — | tak (podwpis i rejestr encji) | `EntitySelector` nie sprawdza klasy po stronie serwera: `helpers/selector.py:1179-1195`. Rejestr zwraca encje wyłączone i ukryte bez filtra: `helpers/entity_registry.py:1409-1416`; wyłączona encja nie dostaje stanu: `helpers/entity_platform.py:1199-1207` |
| N6 | Pomieszczenie odwołuje się do urządzeń regulatora, nie do encji HA. Przełącznik może należeć do kilku pomieszczeń, ale tylko jednej strefy. Czujnik należy najwyżej do jednego pomieszczenia. Pomieszczenie, którego strefa już nie istnieje jako podwpis, nie zajmuje przełącznika, ale zachowuje swój czujnik; strefa bez obiegu nadal istnieje i zajmuje przełącznik (właściciel, 2026-12-22). Przełączniki i czujniki strefy to suma urządzeń jej pomieszczeń. Strefa bez przełącznika jest niesterowana i może mieć czujniki. Strefa bez pomieszczeń jest dozwolona. | wprowadzana | `prd.md` „Model instalacji”, FR-002; decyzja właściciela 2026-12-15 (przełącznik w kilku pomieszczeniach jednej strefy) | nowe: pole listy urządzeń w podwpisie pomieszczenia; nowe: walidacja w kroku flow (także przy przeniesieniu pomieszczenia do innej strefy); nowe: złożenie urządzeń strefy w modelu; nowe: testy | jeden przełącznik w trzech pomieszczeniach tej samej strefy (strefa ma jeden przełącznik, nie trzy); ten sam przełącznik w pomieszczeniach dwóch stref (odrzucone); przeniesienie pomieszczenia ze wspólnym przełącznikiem do innej strefy (odrzucone); czujnik w dwóch pomieszczeniach (odrzucony); dwa przełączniki jednej strefy o przeciwnym znaczeniu „otwarty” (dozwolone, każdy niesie swoje); pomieszczenie bez urządzeń; strefa bez pomieszczeń | 5 | — | nie | Grep `subentr` w `custom_components/`: brak trafień |
| N7 | Nastawa główna ma domyślnie 23,5 °C i przyjmuje od 18,0 do 26,0 °C z krokiem 0,1. Wartość spoza zakresu jest odrzucana. Zmienia ją administrator w formularzu „Konfiguruj” albo akcją. Zmiana zapisuje opcje wpisu i przeładowuje go. | wprowadzana | FR-004, tabela parametrów, „Access Control”; decyzje właściciela 2026-12-15 (zakres, formularz i akcja) | nowe: `NumberSelector` w schemacie opcji; nowe: `OptionsFlow`; nowe: akcja (N9); nowe: odczyt opcji do modelu z wartością domyślną; nowe: testy | brak klucza w opcjach (wpis z F-01) daje 23,5; 18,0 i 26,0 przyjęte, 17,9 i 26,1 odrzucone (`InvalidData` z nazwą pola, nie błąd formularza); 23,3 przyjęte (przeciw implementacji sprawdzającej resztę z dzielenia: `23.3 % 0.1` nie daje 0); `18.1 + 0.1` = 18.200000000000003 przyjęte w formularzu i w akcji (przeciw implementacji bez tolerancji: iloczyn przez 10 nie jest całkowity, a żadna dziesiąta część zapisana wprost tego nie wymusza); 23,25 (spoza kroku) odrzucone błędem pola; `True` odrzucone w formularzu (selektor zamienia je na 1.0, czyli wartość spoza zakresu: `InvalidData` z nazwą pola) i w akcji; zapisana wartość spoza zakresu (uszkodzony plik) daje wartość domyślną i zgłoszenie | 2, 3 | — | nie | Grep `options` w `custom_components/`: brak trafień |
| N8 | Offset to granica korekty odczucia z dwiema granicami: dolna od −1,5 do 0, górna od 0 do +1,5, krok 0,1, domyślnie −1,0 i +1,0. Wartość spoza zakresu jest odrzucana. Offset jest globalny; nadpisanie dla strefy przyjdzie z rejestrem parametrów S-02. | wprowadzana | FR-004, tabela parametrów; decyzje właściciela 2026-12-15 (globalny w S-01, zakres ±1,5) | nowe: pola granic w schemacie opcji; nowe: walidacja; nowe: model; nowe: testy | dolna 0 i górna 0 (korekta wyłączona, przyjęte); górna `0.1 + 0.2` = 0.30000000000000004 przyjęta (tolerancja kroku); dolna +0,1 i górna −0,1 (odrzucone); asymetria −0,5 / +1,5 (implementacja z jedną wartością bezwzględną daje inny wynik); −1,5 i +1,5 przyjęte, −1,6 i +1,6 odrzucone; górna `True` w formularzu przyjęta i zapisana jako liczba 1.0 (selektor zamienia ją przed krokiem); brak kluczy daje −1,0 / +1,0 | 2 | — | nie | Zakres podał właściciel 2026-12-15; PRD go nie zapisuje (zmiana w fazie 1) |
| N9 | Akcja `set_setpoint` zmienia nastawę tylko na wywołanie użytkownika-administratora. Przycisk na pulpicie i skrypt uruchomiony przez użytkownika niosą tego użytkownika (`websocket_api/connection.py:126`, `script/services.py:39`), więc administrator przechodzi także tymi drogami. Wywołanie bez użytkownika (automatyzacja, także „Uruchom akcje”, bo `automation/entity.py:489` tworzy kontekst bez użytkownika; skrypt uruchomiony z automatyzacji) albo od nie-administratora jest odrzucane, a nastawa się nie zmienia. Konto systemowe HA (chmura HA, Supervisor) jest odrzucane mimo praw administratora, bo nie stoi za nim administrator. Akcja jest rejestrowana w `async_setup`. | wprowadzana | „Access Control” w PRD; `.claude/rules/integracja-ha.md` (akcje w `async_setup`, akcje konfiguracyjne są administracyjne); decyzja właściciela 2026-12-15 | nowe: handler w `__init__.py` z własnym sprawdzeniem użytkownika (nie `async_register_admin_service`); nowe: `services.yaml`; nowe: tłumaczenia akcji i błędów; nowe: testy | kontekst bez `user_id` (odrzucone; `async_register_admin_service` by przepuścił); użytkownik bez uprawnień administratora; konto systemowe w grupie administratorów (odrzucone); skrypt z tą akcją uruchomiony przez administratora (przyjęte) i przez zwykłego użytkownika (odrzucone); `user_id` nieistniejącego użytkownika; administrator z poprawną wartością (zapis i przeładowanie); administrator z wartością spoza zakresu; brak wpisu albo wpis niezaładowany; za stara wersja HA (akcja niezarejestrowana) | 3 | — | nie | `helpers/service.py:1008-1013` w obrazie 2026.12.2: sprawdzenie tylko przy `context.user_id` |
| N10 | Formularz zmiany nie gubi zapisanej wartości bez słowa: poprawną podpowiada, a za utraconą albo niepoprawną pokazuje błąd przy polu już przy otwarciu. | wprowadzana | decyzja właściciela 2026-12-23 (`pytania.md`, P12) | nowe: formularz pomieszczenia (lista urządzeń); nowe: formularz „Konfiguruj” (każda wartość osobno); nowe: testy | pomieszczenie: usunięte jedno z dwóch urządzeń (błąd, drugie zostaje, zapis przechodzi); usunięte urządzenie i strefa (oba błędy); urządzenie o uszkodzonym rodzaju (błąd); urządzenie z wyłączoną encją (bez błędu, zostaje); pomieszczenie bez urządzeń (bez błędu); lista z elementem, który nie jest tekstem, i brak listy (błąd, zapis przechodzi). Ustawienia: zapis 21,0 / −0,5 / 9,0 (21,0 i −0,5 zostają, górna 1,0 z błędem; zatwierdzenie bez zmian zapisuje 21,0 / −0,5 / 1,0 i usuwa zgłoszenie); uszkodzona sama nastawa; uszkodzone wszystkie trzy; brak klucza (domyślna bez błędu); NaN, tekst i `True` w nastawie; wartość z błędem zaokrąglenia (podpowiedziana zaokrąglona, bez błędu) | 7 | — | nie | `config_flow.py`: próby w `reviews/impl-review.md`, F1 i F6 |
| N11 | Tytuł sprzężenia, którego obie strefy istnieją, składa się z ich bieżących tytułów w kolejności pary z `read_coupling`. | wprowadzana | decyzja właściciela 2026-12-23 (`pytania.md`, P13) | nowe: odświeżenie w `async_setup_entry`; nowe: wspólna funkcja tytułu z formularzem; nowe: testy | zmiana nazwy strefy w formularzu i komendą `config_entries/subentries/update` (nowy tytuł po jednym przeładowaniu, `data` i `unique_id` bez zmian); zmiana nazwy strefy spoza pary (bez zmian); usunięta strefa (stary tytuł zostaje); strefa bez obiegu, ale istniejąca (odświeżony); uszkodzone dane sprzężenia (bez wyjątku i bez zmian); tytuł nadany ręcznie (nadpisany); tytuł już zgodny (bez zapisu); nieaktualny tytuł przy pierwszym starcie wpisu (poprawiony, jedno uruchomienie); strefa z pustą nazwą (tytuł z pustą częścią, bez wyjątku); sprzężenie strefy z nią samą (tytuł zostaje); duplikat pary (nowy tytuł) | 7 | — | nie | `config_entries.py:2933-2977` w obrazie 2026.12.2: zmiana tytułu woła słuchaczy, a brak zmiany nie |

### Operacje, które zmieniają dane reguł
| ID | Operacja | Zakres | Gdzie | Dotyczy | Przelicza | Rozstrzygnięcie | Warunek wyzwolenia wobec rodzeństwa | Dowód przesłanki |
|---|---|---|---|---|---|---|---|---|
| M1 | usunięcie obiegu (podwpis, twarde) | wprowadzana | UI HA, komenda `config_entries/subentries/delete`; po stronie integracji słuchacz zmian i `async_setup_entry` | N1, N2, N3 | tak (słuchacz przeładowuje wpis, model budowany od nowa) | faza 6: strefy obiegu, ich pomieszczenia i sprzężenia wypadają ze zgłoszeniami | Słuchacz przeładowuje po każdej zmianie wpisu, także takiej, która nie dotyczy modelu (np. tytułu); rodzeństwa w repo brak. Przyjęte: zmiany konfiguracji są rzadkie | Wołanie słuchaczy przy usunięciu: `config_entries.py:2921`, `:2893-2908`; test na prawdziwej ścieżce `async_remove_subentry` |
| M2 | usunięcie strefy | wprowadzana | jak M1 | N1, N2, N3, N6, N11 | tak (jak M1) | faza 6: pomieszczenia strefy i sprzężenia z nią wypadają ze zgłoszeniami; faza 7: tytuł sprzężenia zostaje | jak M1 | jak M1 |
| M3 | usunięcie pomieszczenia | wprowadzana | jak M1 | N1, N6 | tak (jak M1) | faza 6: strefa traci urządzenia tego pomieszczenia; przełącznik wspólny z innym pomieszczeniem strefy zostaje | jak M1 | jak M1 |
| M4 | usunięcie urządzenia | wprowadzana | jak M1 | N2, N4, N5, N6, N10 | tak (jak M1) | faza 6: pomieszczenia tracą odwołanie i dostają zgłoszenie; faza 7: formularz pomieszczenia mówi o tym przy otwarciu; strefa może stać się niesterowana. Zachowanie zaworu takiej strefy należy do S-05 (niewiadoma S-05 w roadmapie, dopisywana w fazie 1) | jak M1 | jak M1 |
| M5 | usunięcie sprzężenia | wprowadzana | jak M1 | N3 | tak (jak M1) | faza 5 (model bez pary) | jak M1 | jak M1 |
| M6 | wyładowanie i usunięcie wpisu głównego | zmieniana | `async_unload_entry` w `__init__.py:94-97` (pusta) plus nowy wpis w `entry.async_on_unload` | N2 | tak po zmianie: zgłoszenia per pozycja usuwane przy wyładowaniu | faza 6 | — | `__init__.py:94-97`: ciało to sam docstring |
| M7 | usunięcie encji w HA, zmiana jej `entity_id` albo jej wyłączenie lub włączenie w rejestrze po załadowaniu wpisu | wprowadzana | rejestr encji HA (poza integracją) | N2, N5 | nie: model sprawdza rejestr tylko przy budowie | rozstrzygnięte w planowaniu: wystarczy przy następnym przeładowaniu (S-01 nie steruje). Natychmiastowa reakcja to zadanie S-05, dopisywane do niewiadomych S-05 w roadmapie w fazie 1 | — | Podejście nie śledzi rejestru encji; grep `entity_registry` w `custom_components/`: brak trafień |
| M8 | zmiana odwołań istniejącej pozycji (pomieszczenie do innej strefy, strefa do innego obiegu, zmiana urządzeń pomieszczenia, zmiana stron pary) | wprowadzana | nowe: `async_step_reconfigure` podwpisów | N1, N3, N6 | tak (słuchacz po `async_update_and_abort`) | fazy 4, 5: walidacja jak przy dodaniu, z wyłączeniem samej pozycji z porównań | jak M1 | Wzorzec reconfigure w próbie technicznej |
| M9 | zmiana nazwy pozycji | wprowadzana | jak M8; zmienia `title` | N1, N3, N11 | tak (jak M8); odwołania przeżywają, bo trzymają `subentry_id` | fazy 4, 5; faza 7: tytuły sprzężeń strefy | jak M1 | — |
| M10 | dodanie pozycji | wprowadzana | nowe: `async_step_user` podwpisów | N1, N3, N5, N6 | tak (słuchacz) | fazy 4, 5 | jak M1 | — |
| M11 | zapis formularza „Konfiguruj” | wprowadzana | nowe: `OptionsFlow` | N7, N8 | tak (słuchacz; przeładowanie zeruje `RuntimeData` i przesuwa następny przebieg cyklu o pełny odstęp) | faza 2; skutek przeładowania dla stanu w pamięci jako ryzyko S-04 i S-05 | jak M1 | `tests/test_init.py:139-148` (zerowanie licznika przy przeładowaniu) |
| M12 | akcja `set_setpoint` | wprowadzana | nowe: handler rejestrowany w `async_setup` | N7, N9 | tak (zapis opcji przez `async_update_entry`, potem słuchacz) | faza 3: odrzuca wywołanie bez administratora (decyzja właściciela) | jak M11 | `helpers/service.py:1008` |
| M13 | zmiana tytułu podwpisu poleceniem HA z pominięciem formularza | wprowadzana | komenda WebSocket `config_entries/subentries/update` (tylko administrator); omija kroki integracji, nie zmienia `unique_id` ani `data` | N1, N11 | tak (słuchacz, jak M1) | faza 7: tytuły sprzężeń strefy; fazy 4, 5: model przyjmuje nowy tytuł jako nazwę i nie wyklucza duplikatu; formularz przy następnej edycji wymaga unikalnej nazwy; brak `unique_id` z nazwy usuwa fałszywy duplikat | jak M1 | `components/config/config_entries.py:820-856`; interfejs HA woła ją z pozycji „Zmień nazwę” w menu podwpisu i nie wymaga niepustej nazwy (odczyt kodu frontendu w obrazie), a test idzie przez klienta WebSocket |

### Miejsca wpięcia i ścieżki błędu
| ID | Gdzie nowy kod wchodzi | Co dzieje się po nim | Skutek wyjątku | Rozstrzygnięcie | Kto tworzy, zmienia i usuwa rekord | Dowód przesłanki |
|---|---|---|---|---|---|---|
| P1 | `__init__.py:71-72` (`async_setup`, po usunięciu zgłoszenia wersji, przed `return True`): rejestracja akcji | Potem `return True`, HA ładuje wpisy. Przy za starej wersji `return False` kończy wcześniej i akcja się nie rejestruje | Wyjątek przy rejestracji zatrzymałby start domeny. Rejestracja nie ma źródła wyjątku poza błędem programisty. Wyjątek w handlerze wraca do wywołującego, a opcje pozostają niezapisane | faza 3: błędy przez `Unauthorized`, `ServiceValidationError` z kluczem tłumaczenia | — | Reguła repo `.claude/rules/integracja-ha.md` (akcje w `async_setup`) |
| P2 | `__init__.py:75-91` (`async_setup_entry`): poprawa tytułów sprzężeń (faza 7), odczyt wycinka rejestru encji, budowa modelu, zgłoszenia, zanim zarejestruje się timer | Potem `runtime_data`, słuchacz, timer. Cykl nie czyta modelu | Budowa modelu jest czystą funkcją, która nie rzuca na żadnych danych wejściowych: niepoprawna pozycja daje wykluczenie, nie wyjątek. Pilnuje tego test z uszkodzonymi danymi podwpisów | fazy 2, 6 | — | `__init__.py:75-91` bez `try` |
| P3 | nowe: `entry.add_update_listener` rejestrowany przez `entry.async_on_unload` | Słuchacz woła `hass.config_entries.async_schedule_reload(entry.entry_id)`; wyładowanie, potem nowe `async_setup_entry` | Słuchacz tylko planuje przeładowanie, więc nie ma źródła wyjątku | faza 2: test na prawdziwych ścieżkach dodania, zmiany i usunięcia podwpisu oraz zmiany opcji | — | Wynik próby technicznej: jeden słuchacz obejmuje wszystkie cztery ścieżki |
| P4 | `config_flow.py:13-25`: `async_get_supported_subentry_types` i `async_get_options_flow` bez `@callback`; `async_step_user` i `VERSION = 1` bez zmian | Krok `user` nadal tworzy wpis z `data={}`; ustawienia trafiają do `options` | Bez zmiany względem F-01 | fazy 2, 4: wersja wpisu bez migracji, bo brak opcji pokrywają wartości domyślne | — | `tests/test_config_flow.py:47` (`data == {}`) |
| P5 | nowe: kroki `user` i `reconfigure` podwpisów | Zapis (`async_create_entry` albo `async_update_and_abort`), potem słuchacz | Błąd walidacji zwraca formularz z `errors` bez zapisu. Duplikat nazwy to błąd pola. Przerwanie `already_configured` daje tylko `unique_id` pary sprzężenia, gdy dwie karty zapiszą tę samą parę. Rodzic usunięty między otwarciem formularza a zapisem daje błąd pola: krok czyta przy zapisie bieżące podwpisy, więc martwe odwołanie zostawia tylko usunięcie pozycji, a model je wykluczy (N2) | fazy 4, 5 | — | `config_entries.py:2979` |
| P6 | nowe: odczyt rejestru encji (`er.async_get(hass)`) w `async_setup_entry`, przekazany do budowy modelu jako wycinek: `entity_id` → domena, klasa i to, czy encja jest wyłączona | Brak encji w rejestrze albo encja wyłączona wyklucza urządzenie | Encje innych integracji są w rejestrze, zanim te integracje się załadują, więc sprawdzenie w rejestrze nie daje fałszywych braków przy starcie HA (sprawdzenie stanów by je dawało) | faza 6 | Encję tworzy i usuwa jej integracja albo użytkownik HA; zmiana `entity_id` przez użytkownika w rejestrze | Wybór rejestru zamiast stanów: rozstrzygnięcie w planowaniu |
| P7 | nowe: tworzenie i usuwanie zgłoszeń per pozycja | Zbiór aktualnych zgłoszeń wylicza się z modelu. Zgłoszenia domeny z prefiksem pozycji, których nie ma w zbiorze, są usuwane (źródłem jest rejestr zgłoszeń, bo `runtime_data` znika przy wyładowaniu) | Wywołania rejestru zgłoszeń nie rzucają dla poprawnych argumentów | faza 6: zgłoszenia nietrwałe (`is_persistent=False`), odtwarzane przy każdym starcie wpisu | — | Wzorzec `__init__.py:56-71` |

### Wiedza do zastosowania
- `.claude/rules/integracja-ha.md`, sekcja wzorców: stan w `entry.runtime_data`, bez `hass.data`, którego pilnuje `tests/test_package.py:201-206`. Kontrakty między warstwami to typy (`dataclass(frozen=True)`).
- `.claude/rules/integracja-ha.md`: integracja nie tworzy encji. Test [tests/test_init.py:82-102](tests/test_init.py:82) działa na pustym wpisie, więc potrzebna jest jego wersja z fikstury z pełną konfiguracją.
- `.claude/rules/integracja-ha.md`: akcje w `async_setup`, błędy przez `ServiceValidationError` i `HomeAssistantError`. Rejestracja idzie po `ir.async_delete_issue`, żeby przy za starej wersji jej nie było (pilnuje tego `tests/test_init.py:163-205`).
- `tech-stack.md` wskazuje `Store` na konfigurację, ale reguła repo wskazuje podwpisy i opcje. S-01 używa podwpisów i opcji, a `Store` dostanie dopiero rejestr parametrów S-02. Faza 1 poprawia zdanie w `tech-stack.md`.
- `docs/adr/0001-podmienialne-zrodla-wejsc.md`: lista źródeł wejść (S-03) ma się dać podmieniać bez zmiany modelu. Mapa „urządzenie regulatora → encja HA” jest z tym zgodna, bo S-03 może wskazywać urządzenia regulatora.
- Wzorzec z próby technicznej: `unique_id = slugify(name)` koliduje między typami, a niepoprawna opcja cicho wraca do wartości domyślnej. Plan zamienia pierwsze na porównanie tytułów w obrębie typu bez `unique_id` z nazwy, a drugie na zgłoszenie (N7).

### Luki rozstrzygnięte w planowaniu
- Pomieszczenie: własny byt regulatora czy obszar HA? — Własny podwpis; regulator nie czyta rejestru obszarów i niczego nie wystawia do HA (właściciel, 2026-12-15).
- Offset: gdzie i z jakim zasięgiem? — Globalny w S-01 w ustawieniach regulatora; nadpisanie dla strefy przyjdzie z rejestrem parametrów S-02 (właściciel, 2026-12-15).
- Łączenie czujników strefy (średnia albo mediana)? — S-01 tylko przypisuje czujniki; statystykę wybiera i liczy S-04 (właściciel, 2026-12-15).
- Kanał zmiany nastawy? — Formularz „Konfiguruj” i akcja administracyjna (właściciel, 2026-12-15). Akcja wykracza poza FR-004: [operator 2026-12-15, za: rozmowa planowania S-01, właściciel].
- Odwołanie do encji HA? — Własna lista urządzeń regulatora z czytelnym `entity_id`. Po zmianie nazwy encji w HA poprawia się jeden wpis urządzenia, reszta zostaje (właściciel, 2026-12-15).
- Usunięcie pozycji, do której coś się odwołuje? — Pozycja z martwym odwołaniem wypada z modelu i dostaje zgłoszenie w Naprawach; reszta działa (właściciel, 2026-12-15).
- Zapis sprzężenia cieplnego? — Osobna lista par stref (relacja wiele do wielu), bez kierunku. W przyszłości współczynniki A→B i B→A (właściciel, 2026-12-15).
- N6: przełącznik w kilku pomieszczeniach? — Tak, ale tylko jednej strefy (właściciel, 2026-12-15).
- N5: czujnik wilgotności w S-01? — Tak, jako trzeci rodzaj urządzenia (właściciel, 2026-12-15).
- N9 / M12: akcja wołana przez automatyzację? — Odrzucana; nastawę zmienia tylko użytkownik-administrator (właściciel, 2026-12-15).
- N7, N8: zakresy? — Nastawa 18,0–26,0 °C; offset: dolna od −1,5 do 0, górna od 0 do +1,5; krok 0,1 (właściciel, 2026-12-15).
- N1, N3: klucz odwołań i nazwy między typami? — Odwołania przez `subentry_id`, nazwy unikalne w obrębie typu, sprawdzane po tytułach; podwpisy z nazwą bez `unique_id` (przegląd planu 2026-12-15, właściciel: tytuł zmienia też polecenie HA z pominięciem formularza). Sprzężenia usuniętej strefy nie odżywają po dodaniu nowej strefy o tej samej nazwie (rozstrzygnięcie planu, 2026-12-15: zmiana nazwy nie może łamać odwołań).
- N2: martwe odwołanie z listy (pomieszczenie → urządzenie)? — Wypada tylko odwołanie, pomieszczenie zostaje ze zgłoszeniem. Wyłączenie całego pomieszczenia z powodu usuniętego czujnika odebrałoby strefie przełączniki (rozstrzygnięcie planu, 2026-12-15).
- N2: strefa bez pomieszczeń? — Dozwolona, bez zgłoszenia; świeżo dodana strefa nie ma pomieszczeń (rozstrzygnięcie planu, 2026-12-15).
- N2: trwałość zgłoszeń? — Nietrwałe, odtwarzane przy każdym starcie wpisu z modelu, usuwane przy wyładowaniu (rozstrzygnięcie planu, 2026-12-15).
- N5, P6: źródło istnienia i klasy encji? — Rejestr encji HA; encje spoza rejestru są odrzucane w formularzu. Rejestr nie daje fałszywych braków przy starcie HA (rozstrzygnięcie planu, 2026-12-15).
- M4: strefa, której przełączniki wypadły? — W S-01 niesterowana w modelu, z listą wykluczonych urządzeń. Lista mówi, że strefa coś straciła, ale nie, czy zawór, czy czujnik; rozróżnienie ustala S-05. Zachowanie zaworu należy do S-05 (rozstrzygnięcie planu, 2026-12-15, doprecyzowane przez właściciela 2026-12-23; niewiadoma S-05 w roadmapie, faza 1).
- M7: reakcja na usunięcie encji? — Przy następnym przeładowaniu (rozstrzygnięcie planu, 2026-12-15).
- P4: migracja wpisu? — Bez migracji, `VERSION = 1` zostaje; brak opcji pokrywają wartości domyślne (rozstrzygnięcie planu, 2026-12-15).
- M11: przeładowanie przy zmianie nastawy? — Przyjęte w S-01, bo regulator nie ma jeszcze stanu w pamięci; ponowna ocena w S-04 i S-05 (rozstrzygnięcie planu, 2026-12-15).

## What We're NOT Doing

- Offset dla strefy i rejestr parametrów (rola, wersja, pochodzenie): S-02.
- Łączenie czujników strefy w jedną temperaturę (średnia albo mediana) i odczyt stanów encji: S-04.
- Listy źródeł wejść logicznych (podłoga, nasłonecznienie, temperatura zewnętrzna, czynnik): S-03.
- Krzywe grzewcze obiegów: S-10. Obieg w S-01 ma tylko nazwę.
- Współczynniki sprzężenia A→B i B→A: przyszła zmiana; S-01 zostawia na nie miejsce w zapisie pary.
- Sterowanie zaworami, zachowanie zaworu strefy z wykluczonymi przełącznikami, natychmiastowa reakcja na zmianę rejestru encji: S-04, S-05.
- Panel regulatora i akcje dla domowników: S-16.
- Śledzenie zmian nazw encji i automatyczne przepisywanie konfiguracji: odrzucone w planowaniu.
- Kondygnacje i rejestr obszarów HA: kondygnacja wypadła z modelu, a pomieszczenie jest własnym bytem.
- Pętle z zaworem jako pozycje konfiguracji: przełącznik przypisany pomieszczeniu reprezentuje jego pętle, a faza 1 zapisuje to w PRD (przegląd planu 2026-12-15, właściciel).
- Usuwanie dwóch zastanych `# type: ignore` w `tests/conftest.py` i `tests/test_config_flow.py`. Próba techniczna pokazała, że się da, ale to porządki spoza zakresu. Fikstura z podwpisami powstaje według nowego wzorca obok starej.
- Instalacja na produkcji: produkcja ma HA 2026.10.4, poniżej minimum integracji.
- Naprawa samym zatwierdzeniem formularza, gdy górna granica offsetu jest zapisana jako `true`: HA zapisuje opcje tylko przy różnicy, a `True` równa się 1,0, więc zgłoszenie zostaje do zapisu innej wartości. Taki zapis powstaje tylko przez ręczną edycję pliku HA, bo formularz i akcja zapisują liczby. Przyjęte ograniczenie z przeglądu fazy 7 (2026-12-23), do ponownej oceny, gdy opcje zacznie zapisywać inny kod.

## Implementation Approach

Kolejność: wymagania, potem warstwa danych, potem formularze od najprostszych, na końcu spójność.

Faza 1 domyka dokumenty, żeby kod powstawał według zapisanych wymagań. Faza 2 kładzie fundament, z którego korzysta reszta:
- moduł graniczny `schema.py`, jedyne miejsce z `Any` z HA;
- typy modelu `models.py`;
- czystą funkcję budowy modelu `installation.py`;
- słuchacza przeładowania;
- formularz „Konfiguruj”.

Faza 3 dodaje akcję. Fazy 4 i 5 dodają podwpisy w kolejności zależności: obieg, strefa i urządzenie, potem pomieszczenie i sprzężenie. Faza 6 domyka martwe odwołania i zgłoszenia w Naprawach. Do tej fazy model pomija niepoprawne pozycje bez zgłoszeń, a faza 6 dodaje zgłoszenia i ich sprzątanie.

Budowa modelu nie ma dostępu do `hass`. Dostaje:
- dane podwpisów (`subentry_id`, typ, tytuł, `data` jako `Mapping[str, object]`);
- opcje;
- wycinek rejestru encji (`entity_id` → domena, klasa urządzenia i to, czy encja jest wyłączona).

Zwraca model z listą wykluczeń i ich powodami. Dzięki temu reguły testuje się bez HA, a późniejsze warstwy dostają typowany kontrakt.

## Critical Implementation Details

- **Typy:** każdy wynik HA niosący `Any` (wynik `async_show_form`, `async_create_entry`, `async_update_and_abort`, `subentry.data`, `entry.options`, dane wejściowe kroku) przechodzi przez funkcję w `schema.py`, która rzutuje go na typ bez `Any`. Hooki `ConfigFlow` są bez `@callback`. Schematy budują się z `probatio`, a słowniki dla parametrów `Mapping[str, Any]` siedzą w zmiennych z typem, nie są literałami w wywołaniu.
- **Kolejność w `async_setup_entry`:** poprawa tytułów sprzężeń (przed rejestracją słuchacza, inaczej wpis przeładuje się drugi raz), odczyt podwpisów i rejestru, budowa modelu, `runtime_data`, zgłoszenia, słuchacz, timer. Słuchacz i sprzątanie zgłoszeń rejestruje się przez `entry.async_on_unload`, tak jak timer.
- **Akcja:** sprawdzenie użytkownika jest własne (`call.context.user_id`, `hass.auth.async_get_user`, `user.is_admin`, `user.system_generated`). `async_register_admin_service` przepuszcza wywołania bez użytkownika.

## Phase 1: Dokumenty: wymagania, roadmapa i ADR

### Overview

Wymagania i dokumenty fundamentu zgadzają się z decyzjami z planowania, zanim powstanie kod. Poprawki PRD i roadmapy z kroku frame wchodzą razem z tymi zmianami.

Przegląd fazy: po całości

### Changes Required:

#### 1. PRD

**File**: `context/foundation/prd.md`

**Intent**: zapisać w wymaganiach decyzje z planowania i zamknąć pytania otwarte, które rozstrzygnął plan.

**Contract**:
- FR-002: czujniki temperatury i wilgotności. Przełącznik może zasilać pomieszczenia jednej strefy, czujnik należy do jednego pomieszczenia.
- FR-004: zakresy (nastawa 18,0–26,0 °C; offset: dolna od −1,5 do 0, górna od 0 do +1,5). Offset globalny, dla strefy z rejestrem parametrów.
- „Model instalacji”: urządzenie regulatora jako mapa na encję HA; sprzężenie jako lista par stref; pętli z zaworem się nie konfiguruje, a przełącznik zaworu przypisany pomieszczeniu reprezentuje jego pętle (pętla zostaje pojęciem fizycznym, nie pozycją konfiguracji).
- „Access Control” i FR-034 (albo nowe zdanie przy FR-004): akcja „ustaw nastawę” tylko dla użytkownika-administratora, odrzucana z automatyzacji.
- Pytania otwarte 21–24: rozstrzygnięte, z treścią rozstrzygnięcia. Pytanie 24 przechodzi do S-04.

Dokument trwały: bez numerów zmian i odwołań do `.dev/`.

#### 2. Roadmapa

**File**: `context/foundation/roadmap.md`

**Intent**: S-01 z rozstrzygniętymi niewiadomymi. S-04 przejmuje wybór średniej albo mediany czujników strefy. S-02 przejmuje offset dla strefy i przeniesienie offsetu globalnego z ustawień wpisu do rejestru. S-04, S-05 i S-06 dostają sprawy, które ta zmiana oddaje dalej:
- S-05: co robi zawór strefy, której przełączniki wypadły z modelu (lista wykluczonych urządzeń mówi, że strefa coś straciła, ale nie, czy zawór, czy czujnik; rozróżnienie ustala S-05);
- S-05: natychmiastowa reakcja na usunięcie encji, zmianę jej `entity_id` albo jej wyłączenie lub włączenie w rejestrze HA (dziś model widzi to dopiero przy następnym przeładowaniu);
- S-05 i S-06: urządzenie z encją przyjętą bez stanu (encja ukryta albo z integracji, która się nie załadowała); przełącznik bez stanu należy do S-05, czujnik bez stanu do S-06;
- S-04 i S-05: przeładowanie wpisu po każdej zmianie konfiguracji i nastawy zeruje stan w pamięci i przesuwa następny przebieg cyklu o pełny odstęp; do ponownej oceny, gdy regulator będzie miał stan.

**Contract**: sekcje S-01, S-02, S-04, S-05 i S-06 (Outcome albo Unknowns). Statusu kawałka nie zmieniamy, bo robi to archiwizacja.

#### 3. Stos

**File**: `context/foundation/tech-stack.md`

**Intent**: usunąć sprzeczność „`Store` na konfigurację” wobec podwpisów i opcji.

**Contract**: sekcja „Dane”: `Store` na rejestr parametrów. Konfiguracja instalacji w podwpisach i opcjach wpisu.

#### 4. ADR

**File**: `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md` (nowy)

**Intent**: utrwalić decyzję architektoniczną, którą będą czytać kolejne kawałki.

**Contract**: kontekst, decyzja, rozważane warianty, konsekwencje. Decyzja obejmuje:
- podwpisy na obiegi, strefy, pomieszczenia, urządzenia i sprzężenia, a opcje wpisu na ustawienia regulatora;
- urządzenia regulatora jako mapę na encje HA;
- odwołania przez stały identyfikator pozycji;
- izolację martwych odwołań ze zgłoszeniem;
- przeładowanie po każdej zmianie;
- jeden moduł graniczny dla typów HA.

Wariant odrzucony: pomieszczenie jako obszar HA i powód. Konsekwencje: przeładowanie zeruje stan w pamięci, a HA nie blokuje usunięcia. Format jak w ADR 0001. Bez numerów zadań i odwołań spoza gita. Diagram, jeśli jest, w Mermaid.

### Success Criteria:

#### Automated Verification:

- W `prd.md`, `roadmap.md`, `tech-stack.md` i nowym ADR nie ma odwołań do `.dev/` ani identyfikatorów zmian: `grep -nE "\.dev/|installation-config|PM-[0-9]" context/foundation/prd.md context/foundation/roadmap.md context/foundation/tech-stack.md docs/adr/0002-*.md` nie zwraca nowych trafień względem stanu przed fazą

#### Manual Verification:

- Właściciel czyta zmienione FR-002, FR-004, „Model instalacji”, „Access Control”, pytania 21–24, sekcje S-01, S-02, S-04, S-05, S-06 i ADR 0002 i potwierdza zgodność z decyzjami

**Implementation Note**: Faza zmienia tylko dokumenty. Po potwierdzeniu właściciela idzie faza 2.

---

## Phase 2: Ustawienia regulatora, model i przeładowanie

### Overview

Administrator ustawia nastawę i offset w formularzu „Konfiguruj”. Każda zmiana konfiguracji przeładowuje wpis, a model w `runtime_data` odpowiada konfiguracji. Powstaje fundament dla faz 3–6: moduł graniczny, typy modelu i czysta budowa modelu.

Przegląd fazy: zalecany — kolejne fazy budują na module granicznym, typach modelu i słuchaczu przeładowania

### Changes Required:

#### 1. Moduł graniczny

**File**: `custom_components/predictive_regulator/schema.py` (nowy)

**Intent**: jedyne miejsce, w którym wartości z API HA niosące `Any` są zawężane do typów bez `Any`. Tu powstają też schematy formularzy.

**Contract**:
- typ wyniku kroku (`FlowStep`, TypedDict z `data: Mapping[str, object]`);
- funkcje pokazania formularza, zapisu podwpisu, zmiany podwpisu i zapisu opcji;
- odczyt `subentry.data` i `entry.options` jako `Mapping[str, object]`;
- schemat opcji z `NumberSelector` (nastawa i dwie granice, zakresy i krok z `const.py`);
- schematy z `probatio`.

#### 2. Typy modelu

**File**: `custom_components/predictive_regulator/models.py` (nowy)

**Intent**: typowany kontrakt konfiguracji dla wszystkich późniejszych warstw.

**Contract**: zamrożone dataclassy:
- `RegulatorSettings` (nastawa, dolna i górna granica offsetu);
- `InstallationModel` (ustawienia; w tej fazie puste krotki obiegów, stref, pomieszczeń, urządzeń i sprzężeń; krotka wykluczeń);
- `Exclusion` (`subentry_id`, typ pozycji, powód jako `StrEnum`).

Fazy 4 i 5 dokładają typy pozycji.

#### 3. Budowa modelu

**File**: `custom_components/predictive_regulator/installation.py` (nowy)

**Intent**: czysta funkcja `build_model(subentries, options, registry_view) -> InstallationModel` bez dostępu do `hass`, która nie rzuca na żadnych danych wejściowych.

**Contract**:
- brak klucza w opcjach daje wartość domyślną;
- zapisana wartość spoza zakresu (uszkodzone dane) daje wartości domyślne i wykluczenie z powodem `invalid_settings`, które faza 6 zamieni w zgłoszenie;
- wejście daje się serializować.

#### 4. Formularz „Konfiguruj” i słuchacz

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/const.py`

**Intent**: `OptionsFlow` z krokiem `init`. Zakres (a więc i znak granic offsetu) wymusza `NumberSelector` przez `min`/`max`: wartość spoza zakresu kończy się `InvalidData` z nazwą pola w `async_configure`, zanim krok się wykona (`data_entry_flow.py:406-425`). Krok 0,1 sprawdza sam krok formularza, bo selektor go pomija (`helpers/selector.py:1521-1522`): z tolerancją na błąd zaokrągleń (np. porównanie `round(x * 10)` z `x * 10` z dopuszczalnym odchyleniem), z kluczem błędu pola. `async_setup_entry` buduje model i zapisuje go w `RuntimeData`. Słuchacz zmian planuje przeładowanie.

**Contract**:
- `async_get_options_flow` bez `@callback`;
- `RuntimeData` dostaje pole `model: InstallationModel`;
- słuchacz rejestrowany przez `entry.async_on_unload(entry.add_update_listener(...))`;
- w `const.py` stałe zakresów, kroku i wartości domyślnych;
- `VERSION = 1` bez migracji.

#### 5. Tłumaczenia i testy

**File**: `custom_components/predictive_regulator/translations/en.json`, `tests/conftest.py`, `tests/test_options_flow.py` (nowy), `tests/test_installation_model.py` (nowy), `tests/test_init.py`, `tests/test_package.py`

**Intent**: teksty formularza opcji i błędów. `config.step.user.description` bez „It has no settings yet”. Testy reguł N7 i N8 z klasami danych z mapy. Test przeładowania na prawdziwych ścieżkach HA. Nowy test pakietu: `cast(` w `custom_components/` tylko w `schema.py`.

**Contract**:
- fikstura wpisu z opcjami (słowniki w zmiennych z typem);
- test przeładowania po zmianie opcji przez `OptionsFlow` (stary `RuntimeData` zastąpiony nowym z nowym modelem);
- testy budowy modelu bez `hass`;
- `test_translations_have_required_keys` rozszerzony o klucze opcji: `options.step.init` z `title` i `data` każdego pola oraz `options.error` dla każdego klucza błędu z `const.py`.

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Kod integracji nie dodaje żadnego `# type: ignore`, a `cast(` występuje w `custom_components/` tylko w `schema.py` (pilnuje test pakietu)
- Reguły N7, N8 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- W testowym HA formularz „Konfiguruj” pokazuje nastawę 23,5 i offset −1,0 / +1,0; zapis 21,0 / −0,5 / +1,5 się udaje, a po ponownym otwarciu formularz pokazuje zapisane wartości
- Wartości 26,1 i dolna granica +0,2 są odrzucone z komunikatem, bez zapisu
- Po zapisie subskrypcja stanu wpisu pokazuje wyładowanie i ponowne załadowanie, dziennik nie ma błędów `predictive_regulator`, a lista encji nie ma żadnej encji `predictive_regulator`

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome (Claude in Chrome), wyłącznie na testowym HA `localhost:18123`, i oddaje raport. Po zmianie kodu `ha-dev` wymaga restartu kontenera, bo montuje katalog integracji tylko do odczytu.

---

## Phase 3: Akcja „ustaw nastawę” tylko dla administratora

### Overview

Administrator zmienia nastawę akcją `predictive_regulator.set_setpoint`. Wywołanie bez użytkownika-administratora jest odrzucane, a nastawa się nie zmienia.

Przegląd fazy: zalecany — sprawdzenie uprawnień; błędna implementacja daje zmianę nastawy z automatyzacji

### Changes Required:

#### 1. Rejestracja i obsługa akcji

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/const.py`

**Intent**: akcja rejestrowana w `async_setup` po sprawdzeniu wersji HA. Handler:
1. odrzuca kontekst bez `user_id`, nieznanego użytkownika, nie-administratora i konto systemowe HA (`Unauthorized`);
2. odrzuca brak załadowanego wpisu (`ServiceValidationError` z kluczem tłumaczenia);
3. waliduje wartość tymi samymi zakresami i tą samą tolerancją kroku co formularz. Schemat akcji HA sprawdza przed handlerem (`core.py:3000`), więc wartość spoza zakresu daje błąd walidacji niezależnie od użytkownika, a testy odmowy uprawnień używają poprawnej wartości;
4. zapisuje opcje przez `hass.config_entries.async_update_entry(entry, options=...)`, z zachowaniem granic offsetu. Podmienia tylko nastawę, także uszkodzoną, a przy uszkodzonej zapisanej granicy offsetu odmawia bez zapisu (`ServiceValidationError` z osobnym kluczem, odsyła do „Konfiguruj”); brak klucza w opcjach nie jest uszkodzeniem.

**Contract**: akcja `set_setpoint` z polem `setpoint` (liczba; `bool` odrzucony; zakres 18,0–26,0 w schemacie akcji, więc wartość spoza zakresu daje surowe `probatio.Invalid` z `hass.services.async_call`, `core.py:2998-3008`). Krok 0,1 z tolerancją sprawdza handler i odrzuca `ServiceValidationError` z kluczem tłumaczenia. Schemat akcji z `probatio` w `schema.py`. Bez `async_register_admin_service` (patrz Critical Implementation Details).

#### 2. Opis akcji i teksty

**File**: `custom_components/predictive_regulator/services.yaml` (nowy), `custom_components/predictive_regulator/translations/en.json`

**Intent**: opis akcji i pola wymagany przez HA i hassfest. Teksty błędów (`exceptions`).

**Contract**: `services.yaml` z polem `setpoint` i selektorem liczby w zakresie nastawy. Sekcje `services.set_setpoint` (`name`, `description`, `fields.setpoint.name`) i `exceptions` (`message` każdego klucza błędu z `const.py`) w tłumaczeniach; `test_translations_have_required_keys` sprawdza te klucze.

#### 3. Testy

**File**: `tests/test_services.py` (nowy), `tests/test_init.py`

**Intent**: reguła N9 z klasami danych z mapy oraz zapis i przeładowanie po poprawnym wywołaniu.

**Contract**:
- wywołania przez `hass.services.async_call` z `Context(user_id=...)`, gdzie administratora i zwykłego użytkownika dają fikstury `hass_admin_user` i `hass_read_only_user` pakietu testowego;
- skrypt z akcją uruchomiony przez `script.turn_on` z kontekstem administratora (nastawa zmieniona) i zwykłego użytkownika (odrzucone), żeby test przechodził przez przekazanie kontekstu w HA, a nie przez ręcznie zbudowany kontekst;
- przy za starej wersji akcji nie ma (rozszerzenie testu w `tests/test_init.py`).

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Test każdego wyniku akcji: `predictive_regulator.set_setpoint` (zapis przez administratora; odrzucenie bez użytkownika; odrzucenie nie-administratora; odrzucenie nieznanego użytkownika; odrzucenie wartości spoza zakresu przez `probatio.Invalid`; odrzucenie wartości spoza kroku przez `ServiceValidationError` z kluczem; przyjęcie wartości z błędem zaokrąglenia, np. `18.1 + 0.1` = 18.200000000000003, której iloczyn przez 10 nie jest całkowity; odrzucenie bez załadowanego wpisu) sprawdza nazwany typ błędu i niezmienioną nastawę
- Jeden test przez produkcyjne podpięcie: `predictive_regulator.set_setpoint` wołana przez `hass.services` na wpisie ustawionym przez `hass.config_entries`, z przeładowaniem i nowym modelem
- Reguła N9 przypięta testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- W testowym HA (Narzędzia deweloperskie → Akcje) administrator wywołuje `predictive_regulator.set_setpoint` z 22,0; formularz „Konfiguruj” pokazuje potem 22,0
- Automatyzacja testowa wołająca tę akcję kończy się błędem w śladzie automatyzacji, a nastawa się nie zmienia; po teście automatyzacja jest usunięta

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome, wyłącznie na testowym HA. Automatyzacja testowa powstaje i znika w trakcie testu.

---

## Phase 4: Obiegi, strefy i urządzenia

### Overview

Administrator dodaje, zmienia i usuwa obiegi, strefy (każda w jednym obiegu) i urządzenia regulatora. Urządzenie to przełącznik zaworu ze znaczeniem stanu „otwarty”, czujnik temperatury albo czujnik wilgotności i wskazuje encję HA z rejestru. Model w `runtime_data` je zawiera.

Przegląd fazy: zalecany — kształt zapisu podwpisów i odwołań przez `subentry_id` wiąże fazy 5 i 6 oraz przyszłe migracje

### Changes Required:

#### 1. Typy podwpisów i formularze

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/const.py`

**Intent**: trzy typy podwpisów, każdy z krokiem `user` i `reconfigure`.

**Contract**:
- funkcje pokazania formularza podwpisu, zapisu podwpisu i zmiany podwpisu w `schema.py`. Kontrakt modułu granicznego w fazie 2 je wymienia, ale powstają dopiero tu, bo wcześniej nie mają wywołującego;
- `async_get_supported_subentry_types` bez `@callback`;
- podwpisy bez `unique_id`; duplikat znormalizowanego tytułu wśród pozycji tego typu, z pominięciem samej pozycji, daje błąd pola;
- strefa wybiera obieg z istniejących (`SelectSelector` z `subentry_id` i tytułami). Gdy nie ma żadnego obiegu, krok `user` i `reconfigure` strefy od razu kończy się przerwaniem `no_circuits` z tekstem „najpierw dodaj obieg”, bo lista wyboru bez opcji odrzuca każdy zapis (`helpers/selector.py:2016-2024`);
- urządzenie jest dwuetapowe: najpierw rodzaj (niezmienny w reconfigure), potem encja (`EntitySelector` filtrowany domeną i klasą) i, tylko dla przełącznika, znaczenie stanu „otwarty” (`on`/`off`, bez wartości domyślnej). Pole stanu „otwarty” jest w schemacie opcjonalne, a brak wyboru odrzuca krok formularza, bo panel HA w polu wymaganym z listą z góry zaznacza pierwszą opcję (`on`);
- walidacja w kroku: encja w rejestrze i niewyłączona, zgodna domena i klasa (rejestr, `device_class` albo `original_device_class`), encja niewskazana przez inne urządzenie, UUID z selektora zamieniony na `entity_id`.

#### 2. Model

**File**: `custom_components/predictive_regulator/models.py`, `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/__init__.py`

**Intent**: model zawiera obiegi, strefy i urządzenia. `async_setup_entry` przekazuje do budowy wycinek rejestru encji dla `entity_id` urządzeń.

**Contract**:
- `Circuit` (`subentry_id`, nazwa);
- `Zone` (`subentry_id`, nazwa, `circuit_id`);
- `Device` (`subentry_id`, nazwa, rodzaj jako `StrEnum`, `entity_id`, znaczenie stanu „otwarty” albo `None` dla czujnika).

Pozycja niepoprawna wypada z wykluczeniem; zgłoszenie doda faza 6.

#### 3. Tłumaczenia i testy

**File**: `custom_components/predictive_regulator/translations/en.json`, `tests/test_subentry_flows.py` (nowy), `tests/test_installation_model.py`, `tests/test_package.py`

**Intent**: teksty trzech typów podwpisów (`entry_type`, `initiate_flow.user`, `initiate_flow.reconfigure`, `step` z krokami `user` i `reconfigure`, błędy, opcje selektorów, `abort` z `reconfigure_successful` i powodami przerwań przy braku rodzica). Testy reguł N1 (obieg i strefa), N4, N5 z klasami danych z mapy, przez `hass.config_entries.subentries`, z encjami dodanymi do rejestru w teście.

**Contract**:
- `test_translations_have_required_keys` sprawdza `entry_type`, `initiate_flow`, `step` i `abort.reconfigure_successful` każdego typu podwpisu z `const.py`;
- test „brak encji i stanów” na wpisie z obiegiem, strefą i urządzeniami;
- test zmiany tytułu strefy komendą `config_entries/subentries/update` przez klienta WebSocket (`hass_ws_client`): model po przeładowaniu ma nowy tytuł, dodanie strefy o dawnej nazwie się udaje, a edycja strefy o zduplikowanym tytule w formularzu daje błąd pola (N1).
- test przerwania `no_circuits` przy dodaniu strefy bez obiegów i przy edycji strefy po usunięciu wszystkich obiegów, z tekstem w `config_subentries.<typ>.abort`.

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Integracja nie tworzy encji ani stanów przy wpisie z obiegiem, strefą i urządzeniami (test)
- Reguły N1, N4, N5 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- W testowym HA są encje pomocnicze z interfejsu: dwa przełączniki szablonowe, dwa czujniki szablonowe z klasą temperatury i jeden z klasą wilgotności (przygotowanie testu, nie krok wdrożeniowy)
- Na stronie integracji da się dodać obieg „Parter”, strefę „Dzienna” w tym obiegu, przełącznik z „otwarty = off”, czujnik temperatury i czujnik wilgotności; zmiana nazwy strefy działa
- Formularz urządzenia odrzuca czujnik wilgotności jako czujnik temperatury i drugą rejestrację tej samej encji, z komunikatem
- Lista encji nie ma żadnej encji `predictive_regulator`, a dziennik nie ma błędów

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome, wyłącznie na testowym HA. Encje pomocnicze zostają do faz 5 i 6.

---

## Phase 5: Pomieszczenia i sprzężenia

### Overview

Administrator dodaje, zmienia i usuwa pomieszczenia (każde w jednej strefie, z urządzeniami regulatora) i sprzężenia (para dwóch różnych stref). Model składa urządzenia strefy z urządzeń jej pomieszczeń.

Przegląd fazy: zalecany — reguły przynależności przełącznika do jednej strefy i unikalności pary to dane, na których S-04 i S-05 podejmą decyzje o zaworach

### Changes Required:

#### 1. Typy podwpisów i formularze

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/schema.py`, `custom_components/predictive_regulator/const.py`

**Intent**: pomieszczenie i sprzężenie z krokami `user` i `reconfigure`.

**Contract**:
- pomieszczenie wybiera strefę i listę urządzeń (`SelectSelector` z `multiple`). Gdy nie ma żadnej strefy, krok kończy się przerwaniem `no_zones` („najpierw dodaj strefę”); pusta lista urządzeń nie blokuje zapisu, bo pomieszczenie bez urządzeń jest dozwolone;
- walidacja pomieszczenia: przełącznik nie może należeć do pomieszczenia innej strefy, także przy przeniesieniu pomieszczenia do innej strefy; czujnik nie może należeć do innego pomieszczenia;
- sprzężenie wybiera dwie strefy; walidacja: różne strefy, para jeszcze niezapisana. Przy mniej niż dwóch strefach krok kończy się przerwaniem `not_enough_zones` („potrzebne są co najmniej dwie strefy”);
- pomieszczenie bez `unique_id`, unikalność nazwy po tytułach jak w fazie 4 (obiegi, strefy i urządzenia);
- `unique_id` sprzężenia z posortowanych `subentry_id`, a zapis pól `zone_a` < `zone_b`;
- reconfigure wyłącza samą pozycję z porównań;
- gdy strefa pomieszczenia, strona sprzężenia albo obieg strefy (formularz strefy z fazy 4) już nie istnieje, także usunięte przy otwartym formularzu, pole tego odwołania jest puste i nieobowiązkowe w schemacie, ma od razu błąd `missing_zone` albo `missing_circuit`, a zapis bez wyboru jest odrzucany tym samym błędem; w pozostałych przypadkach pole jest wymagane (właściciel, 2026-12-22).

#### 2. Model

**File**: `custom_components/predictive_regulator/models.py`, `custom_components/predictive_regulator/installation.py`

**Intent**: model zawiera pomieszczenia i sprzężenia. Strefa dostaje przełączniki i czujniki jako sumę urządzeń swoich pomieszczeń, bez powtórzeń.

**Contract**:
- `Room` (`subentry_id`, nazwa, `zone_id`, `device_ids`);
- `Coupling` (`subentry_id`, `zone_a`, `zone_b`);
- `Zone` rozszerzona o krotki `switch_ids`, `temperature_sensor_ids`, `humidity_sensor_ids` i własność „sterowana” (ma przełącznik).

Para naruszająca reguły (np. zapisana poza formularzem) wypada z wykluczeniem.

#### 3. Tłumaczenia i testy

**File**: `custom_components/predictive_regulator/translations/en.json`, `tests/test_subentry_flows.py`, `tests/test_installation_model.py`, `tests/test_package.py`

**Intent**: teksty dwóch typów podwpisów, w tym `abort.already_configured` sprzężenia (jedyny typ z `unique_id`). Testy reguł N1 (pomieszczenie), N3, N6 z klasami danych z mapy.

**Contract**:
- `test_translations_have_required_keys` obejmuje pięć typów podwpisów;
- testy przerwań `no_zones` (dodanie pomieszczenia bez stref i edycja pomieszczenia po usunięciu wszystkich stref) i `not_enough_zones` (dodanie sprzężenia przy jednej strefie i edycja sprzężenia po usunięciu jednej z dwóch stref), z tekstami w `config_subentries.<typ>.abort`.

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N1, N3, N6 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- W testowym HA da się dodać dwie strefy, trzy pomieszczenia (dwa w jednej strefie ze wspólnym przełącznikiem) i sprzężenie między strefami
- Formularze odrzucają z komunikatem: przełącznik przypisany pomieszczeniu innej strefy, sprzężenie strefy z nią samą i drugie sprzężenie tej samej pary w odwrotnej kolejności
- Dziennik nie ma błędów, a lista encji nie ma żadnej encji `predictive_regulator`

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome, wyłącznie na testowym HA.

---

## Phase 6: Martwe odwołania i zgłoszenia w Naprawach

### Overview

Pozycja z martwym odwołaniem wypada z modelu i ma zgłoszenie w Naprawach z nazwą pozycji i brakującym elementem. Reszta działa. Zgłoszenie znika po naprawie i przy wyładowaniu wpisu.

Przegląd fazy: po całości

### Changes Required:

#### 1. Wykluczenia

**File**: `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/models.py`

**Intent**: pełna reguła N2.
- Kaskada odwołań wymaganych: obieg, strefa, pomieszczenie, sprzężenie.
- Martwe odwołanie z listy pomieszczenia wypada samo, a pomieszczenie dostaje wykluczenie częściowe.
- Urządzenie bez encji w rejestrze, z encją wyłączoną w rejestrze, o złej domenie albo złej klasie wypada. Tak samo wypada urządzenie z encją, którą ma już inne urządzenie (N5).
- Strefa zapamiętuje urządzenia wykluczone ze swoich pomieszczeń.

**Contract**: `Exclusion` z powodem (`missing_circuit`, `missing_zone`, `missing_device`, `missing_entity`, `entity_disabled`, `entity_mismatch`, `duplicate_entity`, `switch_in_other_zone`, `sensor_in_other_room`, `same_zone`, `duplicate_coupling`, `invalid_settings`, `invalid_data`) i nazwą brakującego elementu. `Zone` dostaje krotkę `excluded_device_ids`.

#### 2. Zgłoszenia

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: po budowie modelu powstaje jedno zgłoszenie na pozycję z wykluczeniem, a zgłoszenia domeny z prefiksem pozycji spoza bieżącego zbioru są usuwane. Przy wyładowaniu wpisu usuwane są wszystkie zgłoszenia pozycji. Zgłoszenie wersji HA zostaje nietknięte.

**Contract**:
- identyfikator zgłoszenia: prefiks i `subentry_id` (dla ustawień: stały identyfikator);
- `is_persistent=False`, `is_fixable=False`, `severity=WARNING`;
- `translation_key` = powód, `translation_placeholders` z nazwą pozycji i brakującego elementu. Usunięta strefa i usunięte urządzenie nie mają już nazwy, więc ich zgłoszenia mają osobne klucze bez niej (`missing_zone_removed`, `missing_device_removed`), a pomieszczenie, które straciło urządzenia z różnych powodów, ma jeden wspólny klucz (`several_devices`);
- sprzątanie zarejestrowane przez `entry.async_on_unload`.

#### 3. Testy

**File**: `tests/test_repairs.py` (nowy), `tests/test_installation_model.py`, `tests/test_init.py`, `tests/test_package.py`

**Intent**: reguła N2 z klasami danych z mapy, na prawdziwych ścieżkach: `hass.config_entries.async_remove_subentry`, zmiana `entity_id` i usunięcie encji w rejestrze, a potem przeładowanie.

**Contract**:
- test „brak encji i zgłoszeń po cyklu” zostaje dla pustego wpisu;
- nowy wariant dla pełnej, spójnej konfiguracji;
- klucze tłumaczeń zgłoszeń sprawdzane z listy powodów w `models.py` (`ExclusionReason`).

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Spójna pełna konfiguracja nie daje żadnego zgłoszenia ani encji (test)
- Reguła N2 przypięta testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)

#### Manual Verification:

- W testowym HA usunięcie strefy z pomieszczeniem daje w Naprawach zgłoszenie z nazwą pomieszczenia; pozostała konfiguracja działa, a dziennik nie ma błędów
- Usunięcie encji pomocniczej wskazanej przez urządzenie i przeładowanie integracji daje zgłoszenie z nazwą urządzenia; przywrócenie encji i przeładowanie usuwa zgłoszenie
- Restart testowego HA ze spójną konfiguracją: wpis załadowany, model zbudowany, brak zgłoszeń integracji

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome, wyłącznie na testowym HA. Po teście konfiguracja testowego HA może zostać; encji `predictive_regulator` nie ma z założenia.

---

## Phase 7: Poprawki po przeglądzie całości (iteracja 1)

### Overview

Poprawki pięciu uwag z `reviews/impl-review.md` według decyzji właściciela z 2026-12-23 (`pytania.md`, P12, P13, P14). Formularze nie gubią zapisanych danych bez słowa (F1, F6), nazwa sprzężenia idzie za nazwami stref (F7), a dokumenty nie obiecują tego, czego model nie ma (F3, F14). Kształt zapisu się nie zmienia.

Zasady fazy: `.claude/rules/integracja-ha.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`
Przegląd fazy: po całości (przegląd delty w pętli poprawek)

### Changes Required:

#### 1. Formularz pomieszczenia pokazuje utracone urządzenie (F1)

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: Administrator, który otwiera pomieszczenie po usunięciu jego urządzenia, dowiaduje się o tym z formularza, a nie traci odwołania bez słowa.

**Contract**: przy otwarciu zmiany (bez danych od użytkownika), gdy zapisana lista zawiera urządzenie, którego formularz nie oferuje (usunięte albo o uszkodzonym rodzaju), albo gdy zapisanej listy nie da się odczytać (`stored_device_ids` zwraca `None`), pole listy ma błąd `missing_device`. Jego tekst w formularzu pomieszczenia brzmi teraz: „A device of this room was removed or has damaged data, so it is not in the list. Check the list and save.” Pozostałe urządzenia są podpowiedziane jak dotąd. Zapis listy bez tego urządzenia przechodzi. Błąd stoi obok błędu usuniętej strefy, gdy brakuje obu. Urządzenie zapisane, ale tylko wykluczone z modelu (np. wyłączona encja), nie daje błędu i zostaje na liście.

#### 2. „Konfiguruj” zachowuje poprawne wartości (F6)

**File**: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/const.py`, `custom_components/predictive_regulator/translations/en.json`

**Intent**: Jedna uszkodzona zapisana wartość nie kasuje pozostałych przy zatwierdzeniu formularza.

**Contract**: formularz przy otwarciu podpowiada każdą poprawną zapisaną wartość, zaokrągloną do kroku, a za każdą niepoprawną jej wartość domyślną z błędem przy tym polu (nowy klucz w `OPTIONS_ERRORS`; tekst mówi, że zapisana wartość była niepoprawna, w polu jest domyślna i trzeba ją sprawdzić i zatwierdzić). O poprawności decyduje ta sama reguła co w modelu (`read_settings`), bez drugiej kopii. Brak klucza nadal znaczy wartość domyślną bez błędu. Model bez zmian: do zapisu pracuje na komplecie wartości domyślnych.

#### 3. Nazwa sprzężenia idzie za nazwami stref (F7)

**File**: `custom_components/predictive_regulator/__init__.py`, `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/installation.py`, `custom_components/predictive_regulator/schema.py`

**Intent**: Lista integracji i Naprawy pokazują sprzężenie pod bieżącymi nazwami stref.

**Contract**: `async_setup_entry` przed odczytem podwpisów do modelu i przed rejestracją słuchacza poprawia tytuł każdego sprzężenia, którego obie strefy istnieją jako podwpisy, gdy różni się od złożonego z ich bieżących tytułów (`async_update_subentry` z samym `title`). Kolejność i kształt tytułu daje jedna funkcja, wspólna z formularzem. O poprawie decyduje `read_coupling` z identyfikatorami wszystkich zapisanych stref (także bez obiegu) i bez zajętych par: sprzężenie z usuniętą strefą, z uszkodzonymi danymi albo strefy z nią samą zachowuje tytuł, a duplikat pary dostaje nowy. Poprawa nie uruchamia dodatkowego przeładowania i nie zmienia `data` ani `unique_id`. Tytuł nadany ręcznie zostaje nadpisany.

#### 4. Dokumenty (F3, F14)

**File**: `CLAUDE.md`, `.claude/rules/integracja-ha.md`, `context/foundation/roadmap.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`, `context/changes/installation-config/plan.md`

**Intent**: Zdania zgodne z kodem i decyzjami, bez zmiany zakresu.

**Contract**:
- `CLAUDE.md`, „Granice”: „kondygnacje” → „obiegi”;
- reguła HA: dane dla `Store` to rejestr parametrów, bez konfiguracji;
- `roadmap.md`, wiersz „Data”: `Store` na rejestr parametrów; niewiadoma S-05 i w tym planie sekcje „Luki rozstrzygnięte w planowaniu” (M4) oraz faza 1 (S-05): lista wykluczonych urządzeń mówi, że strefa coś straciła, ale nie, czy zawór, czy czujnik; rozróżnienie ustala S-05;
- ADR 0002: nazwa sprzężenia powstaje z bieżących nazw stref i jest odświeżana przy starcie wpisu; formularze pokazują utracone urządzenie i uszkodzone ustawienie. Bez identyfikatorów zmian i odwołań do `.dev/`.

#### 5. Testy

**File**: `tests/test_options_flow.py`, `tests/test_subentry_flows.py`, `tests/test_init.py`, `tests/test_repairs.py`, `tests/test_installation_model.py`, `tests/test_package.py` (według potrzeby)

**Intent**: Reguły N10 i N11 z klasami danych z mapy, przez prawdziwe formularze i przeładowanie. Test, który utrwala dzisiejsze podstawianie kompletu wartości domyślnych w formularzu, zmienia się razem z zachowaniem.

**Contract**: test przeładowania sprawdza liczbę uruchomień wpisu po zmianie nazwy strefy (jedno), a test Napraw nazwę zgłoszenia sprzężenia po zmianie nazwy strefy. Oczekiwane zmiany zastanych testów: `test_conflict_or_damage_is_reported_with_what_it_is_about` (nowy tytuł sprzężenia) i `test_change_of_a_room_after_its_zone_or_device_was_removed` (błąd przy liście urządzeń).

### Success Criteria:

#### Automated Verification:

- Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"`
- Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests`
- Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest`
- Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest`
- Reguły N10, N11 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji)
- `CLAUDE.md`, reguła HA, roadmapa i ADR 0002 nie mają nieaktualnych zdań z punktu 4: `grep -n "kondygnacje" CLAUDE.md`, `grep -n "konfiguracja, rejestr" .claude/rules/integracja-ha.md` i `grep -n "na konfigurację)\|odróżnia ją od strefy" context/foundation/roadmap.md` nic nie zwracają, a `grep -n "bieżących nazw stref" docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md` zwraca zdanie o nazwie sprzężenia

#### Manual Verification:

- W testowym HA po usunięciu urządzenia formularz jego pomieszczenia otwiera się z komunikatem przy liście urządzeń, a zapis przechodzi
- Zmiana nazwy strefy zmienia nazwę jej sprzężenia na stronie integracji, a wpis jest załadowany bez błędów w dzienniku

**Implementation Note**: Test ręczny wykonuje subagent-tester w Chrome, wyłącznie na testowym HA. Uszkodzonych ustawień nie da się zapisać z panelu, a plików testowego HA test nie edytuje, więc punkt 2 potwierdzają testy automatyczne.

---

## Testing Strategy

### Poziomy testów

Źródło listy poziomów: `CLAUDE.md`, sekcja „Granice” („test w Dockerze” i „test manualny w panelu testowego HA”), oraz `.claude/rules/integracja-ha.md`, sekcja „Testy”.

| Poziom | Decyzja | Faza |
|---|---|---|
| Testy w Dockerze (pytest-homeassistant w `ha-test`, z ruff, mypy i hassfest) | robimy: czysta budowa modelu bez `hass` (`tests/test_installation_model.py`); formularze opcji i podwpisów przez `hass.config_entries` (`tests/test_options_flow.py`, `tests/test_subentry_flows.py`); akcja przez `hass.services` (`tests/test_services.py`); przeładowanie i zgłoszenia (`tests/test_init.py`, `tests/test_repairs.py`); reguły pakietu (`tests/test_package.py`) | 2, 3, 4, 5, 6, 7 |
| Test manualny w panelu testowego HA | robimy: `Manual Verification` faz, wykonuje subagent-tester w Chrome na `localhost:18123` | 1, 2, 3, 4, 5, 6, 7 |

#### Przypadki zewnętrzne

Brak.

### Unit Tests:

- `build_model` bez HA: klasy danych reguł N1–N8 z mapy, uszkodzone dane podwpisów i opcji (bez wyjątku), kaskada wykluczeń, wycinek rejestru z brakującą encją, encją wyłączoną i złą klasą.
- Normalizacja nazw i kanoniczny porządek pary sprzężenia.

### Integration Tests:

- Formularze podwpisów i opcji przez `hass.config_entries.subentries` i `hass.config_entries.options`, z encjami dodanymi do rejestru w teście.
- Przeładowanie po dodaniu, zmianie i usunięciu podwpisu oraz po zmianie opcji.
- Akcja `set_setpoint` z kontekstem administratora, zwykłego użytkownika, bez użytkownika i z nieznanym użytkownikiem.
- Zgłoszenia po usunięciu pozycji i encji, ich znikanie po naprawie i wyładowaniu.
- Brak encji i stanów przy pełnej konfiguracji.

### Manual Testing Steps:

1. Restart `ha-dev` po zmianie kodu, potem sprawdzenie, że moduły w kontenerze odpowiadają drzewu roboczemu (sumy kontrolne).
2. Ustawienia regulatora w „Konfiguruj”: zapis, odrzucenie wartości spoza zakresu, wyładowanie i ponowne załadowanie wpisu w subskrypcji jego stanu, dziennik bez błędów `predictive_regulator`.
3. Akcja w narzędziach deweloperskich jako administrator; automatyzacja testowa z akcją kończy się błędem.
4. Encje pomocnicze, potem obieg, strefy, urządzenia, pomieszczenia i sprzężenie; odrzucenia formularzy.
5. Usunięcie strefy i encji, a potem zgłoszenia w Naprawach; przywrócenie i zniknięcie zgłoszenia; restart HA.
6. Każdy krok raportu ze zrzutem ekranu i wyciągiem z dziennika (brak zrzutów był luką testu F-01).

## Performance Considerations

Plan nie dodaje ścieżki cyklicznej ani wołanej przy każdym żądaniu. Cykl co 5 minut nie czyta modelu. Budowa modelu biegnie raz na start i przeładowanie wpisu. Jest liniowa względem liczby pozycji (instalacja właściciela ma kilkadziesiąt) i robi jeden odczyt rejestru encji na urządzenie, z pamięci HA, bez operacji dyskowych. Zapis konfiguracji robi HA, opóźnionym zapisem całego pliku wpisów (`.storage/core.config_entries`), tylko przy zmianie przez administratora.

## Migration Notes

Wpisy z F-01 mają `data={}` i nie mają opcji ani podwpisów. Wartości domyślne pokrywają brak opcji, więc wersja wpisu zostaje `VERSION = 1` bez migracji. Podwpisy nie mają własnej wersji. Przyszła zmiana ich kształtu będzie wymagała migracji przez `async_update_subentry` w `async_migrate_entry` (ADR 0002, konsekwencje).

### Kroki wdrożeniowe

Brak. Integracja nie jest instalowana na produkcji (minimum HA 2026.12.0, produkcja ma 2026.10.4), a encje pomocnicze w testowym HA to przygotowanie testu ręcznego, nie krok wdrożeniowy.

## References

- Frame: `context/changes/installation-config/frame.md`
- Research: `context/changes/installation-config/research.md`
- PRD: `context/foundation/prd.md` (sekcja „Model instalacji”, FR-001…FR-004, „Access Control”, pytania 21–24)
- Roadmapa: `context/foundation/roadmap.md` (S-01)
- Reguły: `.claude/rules/integracja-ha.md`; ADR: `docs/adr/0001-podmienialne-zrodla-wejsc.md`
- Poprzedni plan i odstępstwa: `context/archive/2026-12-14-integration-skeleton/plan.md`, `change.md`
- Kod HA 2026.12.2 w obrazie: `homeassistant/config_entries.py:2893-2979, 3283, 3979-4115, 4306`; `homeassistant/helpers/service.py:996-1050`; `homeassistant/helpers/selector.py:1179-1199, 1540-1550`
- Wzorce core: `homeassistant/components/bayesian/` (podwpisy, reconfigure, słuchacz), `homeassistant/components/switch_as_x/` (`invert`)

## Progress

> Convention: `- [ ]` pending, `- [x]` done. Append ` — <commit sha>` when a step lands. Do not rename step titles. See `references/progress-format.md`.

### Phase 1: Dokumenty: wymagania, roadmapa i ADR

#### Automated

- [x] 1.1 W `prd.md`, `roadmap.md`, `tech-stack.md` i nowym ADR nie ma odwołań do `.dev/` ani identyfikatorów zmian: `grep -nE "\.dev/|installation-config|PM-[0-9]" context/foundation/prd.md context/foundation/roadmap.md context/foundation/tech-stack.md docs/adr/0002-*.md` nie zwraca nowych trafień względem stanu przed fazą — 923d0d4

#### Manual

- [x] 1.2 Właściciel czyta zmienione FR-002, FR-004, „Model instalacji”, „Access Control”, pytania 21–24, sekcje S-01, S-02, S-04, S-05, S-06 i ADR 0002 i potwierdza zgodność z decyzjami — 923d0d4

### Phase 2: Ustawienia regulatora, model i przeładowanie

#### Automated

- [x] 2.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — b928fdc
- [x] 2.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — b928fdc
- [x] 2.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — b928fdc
- [x] 2.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — b928fdc
- [x] 2.5 Kod integracji nie dodaje żadnego `# type: ignore`, a `cast(` występuje w `custom_components/` tylko w `schema.py` (pilnuje test pakietu) — b928fdc
- [x] 2.6 Reguły N7, N8 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — b928fdc

#### Manual

- [x] 2.7 W testowym HA formularz „Konfiguruj” pokazuje nastawę 23,5 i offset −1,0 / +1,0; zapis 21,0 / −0,5 / +1,5 się udaje, a po ponownym otwarciu formularz pokazuje zapisane wartości — b928fdc
- [x] 2.8 Wartości 26,1 i dolna granica +0,2 są odrzucone z komunikatem, bez zapisu — b928fdc
- [x] 2.9 Po zapisie subskrypcja stanu wpisu pokazuje wyładowanie i ponowne załadowanie, dziennik nie ma błędów `predictive_regulator`, a lista encji nie ma żadnej encji `predictive_regulator` — b928fdc

### Phase 3: Akcja „ustaw nastawę” tylko dla administratora

#### Automated

- [x] 3.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — ab394f9
- [x] 3.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — ab394f9
- [x] 3.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — ab394f9
- [x] 3.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — ab394f9
- [x] 3.5 Test każdego wyniku akcji: `predictive_regulator.set_setpoint` (zapis przez administratora; odrzucenie bez użytkownika; odrzucenie nie-administratora; odrzucenie nieznanego użytkownika; odrzucenie wartości spoza zakresu przez `probatio.Invalid`; odrzucenie wartości spoza kroku przez `ServiceValidationError` z kluczem; przyjęcie wartości z błędem zaokrąglenia, np. `18.1 + 0.1` = 18.200000000000003, której iloczyn przez 10 nie jest całkowity; odrzucenie bez załadowanego wpisu) sprawdza nazwany typ błędu i niezmienioną nastawę — ab394f9
- [x] 3.6 Jeden test przez produkcyjne podpięcie: `predictive_regulator.set_setpoint` wołana przez `hass.services` na wpisie ustawionym przez `hass.config_entries`, z przeładowaniem i nowym modelem — ab394f9
- [x] 3.7 Reguła N9 przypięta testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — ab394f9

#### Manual

- [x] 3.8 W testowym HA (Narzędzia deweloperskie → Akcje) administrator wywołuje `predictive_regulator.set_setpoint` z 22,0; formularz „Konfiguruj” pokazuje potem 22,0 — ab394f9
- [x] 3.9 Automatyzacja testowa wołająca tę akcję kończy się błędem w śladzie automatyzacji, a nastawa się nie zmienia; po teście automatyzacja jest usunięta — ab394f9

### Phase 4: Obiegi, strefy i urządzenia

#### Automated

- [x] 4.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — 1d970ce
- [x] 4.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — 1d970ce
- [x] 4.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — 1d970ce
- [x] 4.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 1d970ce
- [x] 4.5 Integracja nie tworzy encji ani stanów przy wpisie z obiegiem, strefą i urządzeniami (test) — 1d970ce
- [x] 4.6 Reguły N1, N4, N5 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — 1d970ce

#### Manual

- [x] 4.7 W testowym HA są encje pomocnicze z interfejsu: dwa przełączniki szablonowe, dwa czujniki szablonowe z klasą temperatury i jeden z klasą wilgotności (przygotowanie testu, nie krok wdrożeniowy) — 1d970ce
- [x] 4.8 Na stronie integracji da się dodać obieg „Parter”, strefę „Dzienna” w tym obiegu, przełącznik z „otwarty = off”, czujnik temperatury i czujnik wilgotności; zmiana nazwy strefy działa — 1d970ce
- [x] 4.9 Formularz urządzenia odrzuca czujnik wilgotności jako czujnik temperatury i drugą rejestrację tej samej encji, z komunikatem — 1d970ce
- [x] 4.10 Lista encji nie ma żadnej encji `predictive_regulator`, a dziennik nie ma błędów — 1d970ce

### Phase 5: Pomieszczenia i sprzężenia

#### Automated

- [x] 5.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — b67653f
- [x] 5.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — b67653f
- [x] 5.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — b67653f
- [x] 5.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — b67653f
- [x] 5.5 Reguły N1, N3, N6 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — b67653f

#### Manual

- [x] 5.6 W testowym HA da się dodać dwie strefy, trzy pomieszczenia (dwa w jednej strefie ze wspólnym przełącznikiem) i sprzężenie między strefami — b67653f
- [x] 5.7 Formularze odrzucają z komunikatem: przełącznik przypisany pomieszczeniu innej strefy, sprzężenie strefy z nią samą i drugie sprzężenie tej samej pary w odwrotnej kolejności — b67653f
- [x] 5.8 Dziennik nie ma błędów, a lista encji nie ma żadnej encji `predictive_regulator` — b67653f

### Phase 6: Martwe odwołania i zgłoszenia w Naprawach

#### Automated

- [x] 6.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — 14c8b4d
- [x] 6.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — 14c8b4d
- [x] 6.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — 14c8b4d
- [x] 6.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — 14c8b4d
- [x] 6.5 Spójna pełna konfiguracja nie daje żadnego zgłoszenia ani encji (test) — 14c8b4d
- [x] 6.6 Reguła N2 przypięta testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — 14c8b4d

#### Manual

- [x] 6.7 W testowym HA usunięcie strefy z pomieszczeniem daje w Naprawach zgłoszenie z nazwą pomieszczenia; pozostała konfiguracja działa, a dziennik nie ma błędów — 14c8b4d
- [x] 6.8 Usunięcie encji pomocniczej wskazanej przez urządzenie i przeładowanie integracji daje zgłoszenie z nazwą urządzenia; przywrócenie encji i przeładowanie usuwa zgłoszenie — 14c8b4d
- [x] 6.9 Restart testowego HA ze spójną konfiguracją: wpis załadowany, model zbudowany, brak zgłoszeń integracji — 14c8b4d

### Phase 7: Poprawki po przeglądzie całości (iteracja 1)

#### Automated

- [x] 7.1 Lint i format przechodzą: `docker compose -f docker-compose.yaml run --rm ha-test sh -c "ruff check custom_components tests && ruff format --check custom_components tests"` — e16a852
- [x] 7.2 Typy przechodzą w trybie strict: `docker compose -f docker-compose.yaml run --rm ha-test mypy custom_components tests` — e16a852
- [x] 7.3 Testy przechodzą w kontenerze: `docker compose -f docker-compose.yaml run --rm ha-test pytest` — e16a852
- [x] 7.4 Hassfest zgłasza 0 błędnych integracji: `docker compose -f docker-compose.yaml run --rm hassfest` — e16a852
- [x] 7.5 Reguły N10, N11 przypięte testami z klasami danych z mapy (test pada na najprostszej błędnej implementacji) — e16a852
- [x] 7.6 `CLAUDE.md`, reguła HA, roadmapa i ADR 0002 nie mają nieaktualnych zdań z punktu 4: `grep -n "kondygnacje" CLAUDE.md`, `grep -n "konfiguracja, rejestr" .claude/rules/integracja-ha.md` i `grep -n "na konfigurację)\|odróżnia ją od strefy" context/foundation/roadmap.md` nic nie zwracają, a `grep -n "bieżących nazw stref" docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md` zwraca zdanie o nazwie sprzężenia — e16a852

#### Manual

- [x] 7.7 W testowym HA po usunięciu urządzenia formularz jego pomieszczenia otwiera się z komunikatem przy liście urządzeń, a zapis przechodzi — e16a852
- [x] 7.8 Zmiana nazwy strefy zmienia nazwę jej sprzężenia na stronie integracji, a wpis jest załadowany bez błędów w dzienniku — e16a852
