# Pytania: installation-config

### P1 — Jak prowadzić fazy od 3 do 6, skoro repo nie spełnia warunków orkiestratora

- **Status**: zamknięte
- **Krok**: start orkiestratora (żaden krok nie ruszył)
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana opisująca instalację konfiguracją ma gotowe fazy 1 i 2 z 6. Orkiestrator prowadzi zmianę do merge requestu i do tego potrzebuje pliku bramek `.dev/git/pre-push`, zdalnego repo i osobnej gałęzi. Sprawdzone: pliku bramek nie ma, `git remote` jest puste, a praca idzie wprost na `main`. Sam plik bramek nie wystarczy, bo próbny merge i samoprzegląd porównują gałąź ze zdalną gałęzią docelową. Jak prowadzić pozostałe fazy?
- **Opcje**:
  - A: Bez orkiestratora, faza po fazie na `main`, tak jak fazy 1 i 2. Najpierw decyzje o pięciu otwartych uwagach z przeglądu fazy 2, potem faza 3 (akcja „ustaw nastawę” tylko dla administratora). Zmienią się tylko pliki wynikające z planu i z tych uwag. Kontrole robią hook przed commitem i komendy z planu w kontenerze.
  - B: Najpierw przygotowanie repo pod orkiestratora. Właściciel zakłada zdalne repo i wypycha `main`, powstaje osobna gałąź zmiany i plik `.dev/git/pre-push` z kontrolami z planu (lint, typy, testy, hassfest). Potem orkiestrator prowadzi fazy od 3 do 6. Dochodzi praca spoza planu zmiany i publikacja kodu na zewnętrznym serwerze.
  - Rekomendacja: A, bo fazy 1 i 2 przeszły w tym trybie, a orkiestrator bez zdalnego repo nie dojdzie do końca. Przegrywa, gdy zdalne repo i tak ma powstać teraz. Przy A nie ma automatycznych bramek całej gałęzi ani samoprzeglądu przed MR, zostaje przegląd całej implementacji po fazie 6.
- **Odpowiedź**: Żadna z opcji: „orkiestrator ma prowadzić zmiany według 10x workflow”. Orkiestrator prowadzi fazy od 3 do 6 na lokalnej `main`; brak bramek i zdalnego repo wraca jako pytanie przed krokiem bramek.
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: orkiestrator.md: Historia

### P2 — Jak plan ma opisywać sprawdzenie, że integracja przeładowała się po zapisie ustawień

- **Status**: zamknięte
- **Krok**: phase-review p2
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Plan zmiany installation-config każe testerowi zobaczyć w dzienniku Home Assistant, że po zapisie ustawień integracja się przeładowała (`plan.md:349`, `:652`, `:710`). HA nie zapisuje tego w dzienniku: funkcja przeładowania w obrazie 2026.12.2 nic nie loguje. Tester potwierdził przeładowanie inaczej, śledząc stan integracji przez WebSocket: wyładowana, potem załadowana, bez błędów w dzienniku. Jak zapisać to w planie?
- **Opcje**:
  - A: Poprawić wymaganie w trzech miejscach `plan.md`: tester sprawdza stan integracji (wyładowana, potem załadowana) i brak błędów w dzienniku. Końcowy test całej zmiany będzie wykonalny.
  - B: Zostawić wymaganie i dopisać pod nim w jednym miejscu `plan.md`, jak je sprawdzono. Końcowy test całej zmiany nadal będzie kazał szukać wpisu, którego HA nie tworzy.
  - Rekomendacja: A, bo obecnego wymagania nie da się spełnić, a cel się nie zmienia. Przegrywa, gdy odhaczone wymagania mają zostać w pierwotnym brzmieniu. Kod się nie zmienia i testu nie trzeba powtarzać.
- **Odpowiedź**: A, poprawić wymaganie w planie w trzech miejscach
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: plan.md: kryterium ręczne fazy 2, jego wiersz Progress i krok 2 testów ręcznych całej zmiany

### P3 — Zgoda na commit poprawek po przeglądzie ustawień regulatora

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Poprawki po przeglądzie formularza ustawień regulatora (zmiana installation-config) są gotowe i sprawdzone: lint, typy, 121 testów i hassfest przechodzą. Czy zacommitować je lokalnie na `main` z wiadomością niżej? Pliki: `custom_components/predictive_regulator/config_flow.py`, `custom_components/predictive_regulator/installation.py`, `tests/test_installation_model.py`, `tests/test_options_flow.py` oraz w `context/changes/installation-config/`: `change.md`, `plan.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-2.md`, `evidence/wyniki-weryfikacji.jsonl` i 8 logów `evidence/wynik-impl-review-p2-triage-*.log`. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  fix(installation-config): Apply review fixes to regulator settings

  - installation.py: is_on_step returns False for NaN, infinities and numbers too large to count steps
  - config_flow.py: comment names NaN as the exception to the selector range check
  - tests: form cases for true and NaN, step check cases for non-finite and huge numbers
  - context/changes/installation-config: review report, plan wording, orchestrator state and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki z tą wiadomością, bez pusha. Potem rusza akcja „ustaw nastawę”.
  - B: Nie commitować teraz i poprawić wiadomość albo listę plików według uwag właściciela. Następny krok czeka.
  - Rekomendacja: A, bo poprawki będą oddzielone od kodu nowej akcji i łatwe do cofnięcia. Przegrywa, gdy logi kontroli albo pliki orkiestratora nie mają trafić do gita.
- **Odpowiedź**: „comituj”
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: —

### P4 — Czy konta systemowe Home Assistant mogą zmieniać nastawę akcją „ustaw nastawę”

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Akcja „ustaw nastawę” ma działać tylko dla administratora. Home Assistant zakłada jednak własne konta techniczne z prawami administratora: dla chmury HA (Alexa, Asystent Google) i dla Supervisora, który obsługuje dodatki. Akcja je dziś przepuszcza (`custom_components/predictive_regulator/__init__.py:118`; w HA 2026.12.2 `components/cloud/prefs.py`, `components/hassio/__init__.py`). Jeśli więc ktoś udostępni skrypt z tą akcją asystentowi głosowemu, każdy domownik zmieni nastawę głosem. PRD i plan o tych kontach nie mówią. Droga przez dodatki jest prawdopodobna, ale niesprawdzona. Czy akcja ma je przyjmować?
- **Opcje**:
  - A: Odrzucać konta techniczne. Nastawę zmieni tylko prawdziwy użytkownik-administrator, a głos przez chmurę HA i dodatki nie zadziałają, także na polecenie administratora. Zmienią się `__init__.py`, `tests/test_services.py` i zdanie w regule w `plan.md`.
  - B: Przepuszczać konta techniczne i to opisać. Głos przez chmurę zadziała, ale nastawę zmieni każdy, kto ma dostęp do udostępnionego skryptu. Kod bez zmian, zmienią się `prd.md`, `plan.md` i opis akcji w `translations/en.json`.
  - Rekomendacja: A, bo zgadza się z zapisem w PRD, że nastawę zmienia tylko administrator, i wymaga jednego warunku oraz testu. Przegrywa, gdy nastawa ma być zmieniana głosem przez chmurę HA albo z dodatku.
- **Odpowiedź**: Właściciel: „to już było omawiane w przeszłości, w contextach już powinno być”. Wynika z decyzji z 2026-12-15 (`prd.md`: FR-004, „Access Control”, pytanie 23; `frame.md`: nastawę zmienia tylko administrator, domownik zgłasza odczucie): akcja przyjmuje wyłącznie użytkownika-administratora, więc konta techniczne są odrzucane.
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: plan.md: Mapa zmiany, reguła akcji `set_setpoint` (N9)

### P5 — Połączenie wtyczki Claude w Chrome do testu akcji „ustaw nastawę”

- **Status**: zamknięte
- **Krok**: implement p3
- **Rodzaj**: informacja
- **Pytanie**: Kod akcji „ustaw nastawę” jest gotowy, ale test w panelu testowego HA nie ruszył, bo wtyczka Claude w Chrome nie jest połączona z aplikacją (sprawdzone trzy razy, Chrome działa). Reguły właściciela dopuszczają do testów tylko tę wtyczkę. Trzeba kliknąć ikonę Claude w Chrome i zalogować się na to samo konto i organizację co w aplikacji, a gdy to nie pomoże, zrestartować Chrome i aplikację. Czy wtyczka jest już połączona?
- **Odpowiedź**: „połączone”
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: —

### P6 — Zgoda na commit akcji „ustaw nastawę”

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Akcja „ustaw nastawę” tylko dla administratora (zmiana installation-config) jest gotowa, przejrzana i sprawdzona w panelu testowego HA; lint, typy, 150 testów i hassfest przechodzą. Czy zacommitować ją lokalnie na `main` z wiadomością niżej? Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `const.py`, `installation.py`, `schema.py`, `services.yaml`, `translations/en.json`; w `tests/`: `test_services.py`, `test_init.py`, `test_package.py`; w `context/changes/installation-config/`: `plan.md`, `change.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-3.md`, `follow-ups/review-fixes.md` oraz w `evidence/`: raport testu, zrzuty `p3-*.jpg`, `wyniki-weryfikacji.jsonl` i logi `wynik-*p3*.log`. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  feat(installation-config): Add administrator-only set_setpoint action (p3)

  - __init__.py: register set_setpoint in async_setup; refuse calls without a user, from non-administrators and from system accounts
  - installation.py: replace only the setpoint, keep the stored offset bounds and refuse when a stored bound is invalid
  - schema.py, services.yaml, translations/en.json: action schema, description and error messages
  - tests: every outcome of the action, script runs, damaged settings, registration on old and supported HA versions
  - context/changes/installation-config: progress, review report, follow-ups, manual panel test and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki z tą wiadomością, bez pusha. Potem rusza dodawanie obiegów, stref i urządzeń.
  - B: Nie commitować teraz i poprawić wiadomość albo listę plików według uwag właściciela. Następny krok czeka.
  - Rekomendacja: A, bo akcja jest skończona i sprawdzona, a dalsza praca zmienia te same pliki. Przegrywa, gdy dwie drobne uwagi odłożone po przeglądzie mają wejść do tego samego commita.
- **Odpowiedź**: „tak comituj”
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: —

### P7 — Zgoda na commit formularzy obiegów, stref i urządzeń

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Formularze obiegów, stref i urządzeń regulatora (zmiana installation-config) są gotowe, przejrzane i sprawdzone w panelu testowego HA; lint, typy, 240 testów i hassfest przechodzą. Czy zacommitować je lokalnie na `main` z wiadomością niżej? Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `config_flow.py`, `const.py`, `installation.py`, `models.py`, `schema.py`, `translations/en.json`; w `tests/`: `test_subentry_flows.py`, `test_installation_model.py`, `test_package.py`; w `context/changes/installation-config/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-4.md` oraz w `evidence/`: raport testu, 36 zrzutów `p4-*.jpg`, `wyniki-weryfikacji.jsonl` i 20 logów `wynik-*p4*.log`. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  feat(installation-config): Add circuits, zones and devices as subentries (p4)

  - config_flow.py, schema.py: forms to add and change circuits, zones and devices; the open state of a valve switch must be chosen, nothing is preselected
  - installation.py, models.py: one set of rules for the forms and the model; invalid items are left out with a reason
  - __init__.py: read the entity registry for the entities of the devices at setup
  - translations/en.json: texts of the forms, errors and aborts
  - tests: subentry flows, model rules, required translation keys
  - context/changes/installation-config: progress, review report, manual panel test and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki z tą wiadomością, bez pusha. Potem ruszają pomieszczenia i sprzężenia między strefami.
  - B: Nie commitować teraz i poprawić wiadomość albo listę plików według uwag właściciela. Następny krok czeka.
  - Rekomendacja: A, bo całość jest sprawdzona, a pomieszczenia będą zmieniać te same pliki. Przegrywa, gdy właściciel chce najpierw obejrzeć formularze w testowym HA albo nie chce tylu zrzutów w gicie.
- **Odpowiedź**: „tak comituj”
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: —

### P8 — Edycja pomieszczenia, którego strefę usunięto

- **Status**: zamknięte
- **Krok**: phase-review p5
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Administrator usuwa strefę, a potem otwiera formularz jej pomieszczenia, np. żeby poprawić nazwę. Panel Home Assistant sam wpisuje wtedy pierwszą strefę z listy, bo pole jest wymagane (`custom_components/predictive_regulator/config_flow.py:427`; ten sam mechanizm zaznaczał „On” przy zaworze). Zapis przenosi pomieszczenie razem z zaworem do strefy, której nikt nie wybrał, bez ostrzeżenia. Tak samo jest ze sprzężeniem po usunięciu strefy i ze strefą po usunięciu obiegu. PRD, plan i ADR tego przypadku nie opisują. Co ma zrobić formularz?
- **Opcje**:
  - A: Wymagać wyboru. Tylko gdy dotychczasowa strefa albo obieg już nie istnieje, pole otwiera się puste z komunikatem, że trzeba wybrać, a zapis bez wyboru jest odrzucany. Zwykłe dodawanie i edycja zostają bez zmian. Zmienią się `schema.py`, `config_flow.py`, testy i zdanie w `plan.md`.
  - B: Tylko ostrzec. Formularz otwiera się z komunikatem, że strefa już nie istnieje, ale pierwsza strefa z listy nadal jest wpisana i da się ją zapisać bez zastanowienia. Zmienią się `config_flow.py` i testy.
  - Rekomendacja: A, bo pomyłka przenosi zawór do innej strefy, a to samo rozwiązanie działa już przy stanie „otwarty” zaworu. Przegrywa, gdy przy jednej strefie w domu dodatkowe kliknięcie ma być zbędne.
- **Odpowiedź**: „tak”: formularz wymaga wyboru nowej strefy albo obiegu, gdy poprzedni usunięto (A)
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: plan.md: faza 5, kontrakt formularzy

### P9 — Zawór pomieszczenia, którego strefę usunięto

- **Status**: zamknięte
- **Krok**: phase-review p5
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Dwa pomieszczenia jednej strefy mają wspólny zawór. Administrator usuwa tę strefę i chce przenieść oba pomieszczenia do innej. Formularz odmawia przy każdym z nich, bo zawór „obsługuje pomieszczenie innej strefy”, choć tej strefy już nie ma (`custom_components/predictive_regulator/installation.py`, `room_device_zones`). Trzeba zgadnąć obejście: odpiąć zawór od jednego pomieszczenia, przenieść oba i przypiąć go z powrotem. Zasada z PRD mówi, że zawór należy tylko do jednej strefy, ale nie opisuje strefy usuniętej. Kiedy taki zawór ma być wolny?
- **Opcje**:
  - A: Zwolnić zawór, gdy strefa już nie istnieje. Pomieszczenia przenosi się po kolei razem z zaworem. Zanim to nastąpi, zawór może wziąć pomieszczenie innej strefy, a wtedy stare pomieszczenie dostanie zwykły komunikat o zajętym zaworze. Zmienią się `installation.py`, `config_flow.py` i testy.
  - B: Trzymać zawór przy starych pomieszczeniach i dopisać w komunikacie, że trzeba go tam najpierw odpiąć. Nikt go nie przejmie, ale przeniesienie trzech pomieszczeń to pięć zapisów zamiast trzech. Zmienią się `translations/en.json` i testy.
  - Rekomendacja: A, bo usunięta strefa nie wróci, a dwie istniejące strefy i tak nie dostaną wspólnego zaworu. Przegrywa, gdy ważniejsze jest, żeby nikt nie przypisał zaworu gdzie indziej przed naprawą starych pomieszczeń.
- **Odpowiedź**: „tak”: zawór jest wolny, gdy strefa jego pomieszczeń już nie istnieje (A)
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: plan.md: Mapa zmiany, reguła urządzeń pomieszczenia (N6), i faza 5, kontrakt formularzy

### P10 — Zgoda na commit pomieszczeń i sprzężeń

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Formularze pomieszczeń i sprzężeń między strefami (zmiana installation-config) są gotowe, przejrzane i sprawdzone w panelu testowego HA; lint, typy, 330 testów i hassfest przechodzą. Czy zacommitować je lokalnie na `main` z wiadomością niżej? Pliki: w `custom_components/predictive_regulator/`: `config_flow.py`, `const.py`, `installation.py`, `models.py`, `schema.py`, `translations/en.json`; w `tests/`: `test_subentry_flows.py`, `test_installation_model.py`, `test_package.py`; w `context/changes/installation-config/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-5.md`, `follow-ups/review-fixes.md` oraz w `evidence/`: raport testu, 44 zrzuty `p5-*.jpg`, `wyniki-weryfikacji.jsonl` i 16 logów `wynik-*p5*.log`. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  feat(installation-config): Add rooms and thermal couplings as subentries (p5)

  - config_flow.py, schema.py: forms to add and change rooms and couplings; a removed zone or circuit must be replaced by a chosen one, nothing is preselected
  - installation.py, models.py: a zone takes the devices of its rooms; a valve switch serves one existing zone and a sensor one room; a coupling is an unordered pair of two zones
  - translations/en.json: texts of the forms, errors and aborts
  - tests: subentry flows, model rules, removed zones and circuits, required translation keys
  - context/changes/installation-config: progress, review report, follow-ups, manual panel test and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki z tą wiadomością, bez pusha. Potem rusza ostatnia część: zgłoszenia w Naprawach.
  - B: Nie commitować teraz i poprawić wiadomość albo listę plików według uwag właściciela. Następny krok czeka.
  - Rekomendacja: A, bo całość jest sprawdzona, a zgłoszenia w Naprawach zmienią te same pliki. Przegrywa, gdy właściciel chce najpierw obejrzeć formularze w testowym HA.
- **Odpowiedź**: „tak comituj”
- **Data**: 2026-12-22 zadano, 2026-12-22 odpowiedziano
- **Zapisano w**: —

### P11 — Zgoda na commit zgłoszeń w Naprawach

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zgłoszenia w Naprawach dla pozycji, które wypadły z konfiguracji regulatora (zmiana installation-config, ostatnia faza), są gotowe i sprawdzone w panelu testowego HA; lint, typy, 362 testy i hassfest przechodzą. Przegląd kodu tej fazy plan przewiduje razem z całością, po commicie. Czy zacommitować je lokalnie na `main` z wiadomością niżej? Pliki: w `custom_components/predictive_regulator/`: `__init__.py`, `const.py`, `installation.py`, `models.py`, `translations/en.json`; w `tests/`: `test_repairs.py`, `test_installation_model.py`, `test_subentry_flows.py`, `test_package.py`; w `context/changes/installation-config/`: `plan.md`, `change.md`, `orkiestrator.md`, `pytania.md` oraz w `evidence/`: raport testu, 39 zrzutów `p6-*.jpg`, `wyniki-weryfikacji.jsonl` i 8 logów `wynik-*p6*.log`. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  feat(installation-config): Report left-out items in Repairs (p6)

  - __init__.py: one repair issue per left-out item, dropped after a fix, on unload and on removal of the entry
  - installation.py, models.py: exclusions name what is missing and what holds it; a zone lists the devices it lost
  - translations/en.json: a text for every exclusion reason, also for removed items
  - tests: repair issues through Home Assistant, names in exclusions, required issue texts
  - context/changes/installation-config: progress, manual panel test and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki z tą wiadomością, bez pusha. Potem rusza przegląd całej zmiany.
  - B: Nie commitować teraz i poprawić wiadomość albo listę plików według uwag właściciela. Przegląd całości czeka.
  - Rekomendacja: A, bo przegląd całej zmiany porównuje zacommitowane fazy, a jego poprawki trafią do osobnego commita. Przegrywa, gdy kod ma wejść do gita dopiero po przeglądzie.
- **Odpowiedź**: „comituj”
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —

### P12 — Czy formularze mają pokazywać, co w zapisanych danych przepadło albo jest uszkodzone

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Przegląd całej zmiany installation-config znalazł dwa formularze, które po cichu gubią dane. Pierwszy: usunięto zawór pomieszczenia, a administrator otwiera to pomieszczenie, żeby poprawić nazwę. Zaworu nie ma już na liście, formularz o tym nie mówi, a zapis kasuje też zgłoszenie w Naprawach (`custom_components/predictive_regulator/config_flow.py:444`). Drugi: w zapisanych ustawieniach jedna wartość jest uszkodzona, np. 21,0 / −0,5 / 9,0. „Konfiguruj” pokazuje wtedy same wartości domyślne, a zatwierdzenie kasuje także dobre 21,0 i −0,5 (`config_flow.py:129`). Uszkodzenie powstaje tylko poza formularzem, np. przez ręczną edycję pliku. Plan i wymagania tych przypadków nie rozstrzygają. Czy formularze mają to pokazywać?
- **Opcje**:
  - A: Pokazywać. Pomieszczenie otwiera się z komunikatem przy liście urządzeń, że część usunięto, a ponowny zapis przechodzi. „Konfiguruj” zachowuje dobre wartości, a przy złej podaje domyślną z komunikatem. Zmienią się `config_flow.py`, `const.py`, `translations/en.json`, testy i zdanie w `plan.md`, potem krótki test w panelu.
  - B: Zostawić. Kod bez zmian. O usuniętym zaworze mówi tylko zgłoszenie w Naprawach, dopóki ktoś nie zapisze pomieszczenia, a „Konfiguruj” pokazuje wartości, na których regulator w tej chwili pracuje.
  - Rekomendacja: A, bo utrata zaworu albo dobrej nastawy nie powinna przejść bez słowa, a poprawki sprawdzono na kopii kodu. Przegrywa, gdy „Konfiguruj” ma zawsze pokazywać to, na czym regulator pracuje: przy uszkodzonym zapisie będzie widać 21,0, choć do zapisu działa 23,5.
- **Odpowiedź**: „tak”: formularze pokazują utracone i uszkodzone dane (A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: plan.md: kontrakty formularzy ustawień i pomieszczenia

### P13 — Czy nazwa sprzężenia ma się zmieniać razem z nazwą strefy

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Sprzężenie cieplne nie ma własnej nazwy, tylko złożoną z nazw stref w chwili zapisu, np. „Dzienna - Nocna” (`custom_components/predictive_regulator/config_flow.py:490`). Po zmianie nazwy „Nocna” na „Poddasze” nadal nazywa się „Dzienna - Nocna” na liście integracji i w zgłoszeniach w Naprawach (`__init__.py:166`). Gdy inna strefa dostanie potem nazwę „Nocna”, dwa sprzężenia mogą wyglądać tak samo. Plan i ADR o tym nie mówią. Czy nazwa ma się odświeżać?
- **Opcje**:
  - A: Odświeżać. Po każdej zmianie konfiguracji integracja poprawia nazwy sprzężeń, których obie strefy istnieją. Własna nazwa nadana sprzężeniu w menu HA zostanie nadpisana. Zmienią się `__init__.py`, `schema.py`, testy i ADR 0002.
  - B: Zostawić i zapisać to w ADR 0002. Kod bez zmian, stara nazwa zostaje do ponownego zapisu sprzężenia.
  - Rekomendacja: A, bo zgłoszenie w Naprawach ma wskazywać właściwą pozycję, a próba na kopii kodu nie dała dodatkowego przeładowania. Przegrywa, gdy właściciel chce nadawać sprzężeniom własne nazwy.
- **Odpowiedź**: „tak”: nazwa sprzężenia zmienia się razem z nazwą strefy (A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md

### P14 — Poprawa nieaktualnych zdań w dokumentach, w tym w CLAUDE.md

- **Status**: zamknięte
- **Krok**: impl-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Przegląd całej zmiany installation-config znalazł zdania niezgodne z gotowym kodem i decyzjami z 2026-12-15. `CLAUDE.md:15` wymienia kondygnacje, które wypadły z modelu. `.claude/rules/integracja-ha.md:28` i `context/foundation/roadmap.md:77` mówią, że konfiguracja leży w magazynie `Store`, a leży w podwpisach i opcjach HA. `roadmap.md:168` i `plan.md:141`, `:217` obiecują, że model odróżnia strefę, która straciła zawór, od strefy bez zaworu z założenia. Model pamięta tylko, że jakieś urządzenie wypadło, a po jego usunięciu nie wie, czy był to zawór, czy czujnik. Nikt jeszcze tej informacji nie używa; będzie potrzebna przy sterowaniu zaworami (S-05). Co zrobić?
- **Opcje**:
  - A: Poprawić zdania. W `CLAUDE.md` „kondygnacje” na „obiegi”, w regule HA i roadmapie bez konfiguracji w `Store`, a w roadmapie i planie zapis, że rozróżnienie strefy, która straciła zawór, ustala część o sterowaniu zaworami. Kod bez zmian.
  - B: Poprawić zdania o kondygnacjach i `Store`, a rodzaj urządzenia zacząć zapisywać już teraz przy pomieszczeniu. Zmieni się kształt zapisu pomieszczenia, `config_flow.py`, `installation.py`, `models.py`, testy i ADR 0002, a pomieszczenia w testowym HA trzeba zapisać ponownie.
  - Rekomendacja: A, bo nikt jeszcze nie czyta tej informacji, a integracji nie ma na produkcji. Przegrywa, gdy integracja trafi na prawdziwe HA przed częścią o sterowaniu zaworami, bo zmiana zapisu będzie wtedy wymagała migracji.
- **Odpowiedź**: „tak, tylko popraw zdania” (A)
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: CLAUDE.md, .claude/rules/integracja-ha.md, context/foundation/roadmap.md, plan.md

### P15 — Zgoda na commit poprawek po przeglądzie całej zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Poprawki po przeglądzie całej zmiany installation-config są gotowe, przejrzane i sprawdzone w panelu testowego HA; lint, typy, 400 testów i hassfest przechodzą. Czy zacommitować je lokalnie na `main` jednym commitem z wiadomością niżej? Pliki: `CLAUDE.md` i `.claude/rules/integracja-ha.md` (po jednym zdaniu, decyzja P14); `context/foundation/prd.md`, `context/foundation/roadmap.md`, `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md`; w `custom_components/predictive_regulator/`: `__init__.py`, `config_flow.py`, `const.py`, `installation.py`, `models.py`, `translations/en.json`; w `tests/`: `conftest.py`, `test_installation_model.py`, `test_options_flow.py`, `test_repairs.py`, `test_services.py`, `test_subentry_flows.py`; w `context/changes/installation-config/`: `plan.md`, `orkiestrator.md`, `pytania.md`, `petla-poprawek.md`, `reviews/impl-review.md`, `reviews/plan-review.md`, `follow-ups/review-fixes.md` oraz w `evidence/`: raport testu, 30 zrzutów `p7-*.jpg`, `wyniki-weryfikacji.jsonl` i 12 logów kontroli. Poza commitem zostają `docs/analizy/` i `tools/`.

  ```
  fix(installation-config): Apply full review fixes to forms, titles and documents (p7)

  - config_flow.py: a room form says that a device is gone; Configure keeps valid settings and marks the invalid ones
  - __init__.py, installation.py: coupling titles follow the names of their zones; an item with an empty name is shown as "no name" in Repairs
  - translations/en.json: repair texts name every step that clears the issue
  - tests: lost devices, damaged settings, coupling titles, repairs, system accounts
  - prd.md, roadmap.md, ADR 0002, CLAUDE.md, HA rule: record owner decisions and correct outdated sentences
  - context/changes/installation-config: full review, fix loop, plan phase, manual panel test and check logs
  ```
- **Opcje**:
  - A: Zacommitować dokładnie te pliki jednym commitem, bez pusha. Potem zostaje decyzja o bramkach i samoprzeglądzie bez zdalnego repo.
  - B: Nie commitować teraz i poprawić wiadomość, listę plików albo podział na commity według uwag właściciela.
  - Rekomendacja: A, bo poprawki zmieniają te same pliki i dzielenie ich na dwa commity wymaga cięcia wewnątrz plików. Przegrywa, gdy zmiana `CLAUDE.md` i reguły HA ma mieć własny commit.
- **Odpowiedź**: „tak comituj”
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —

### P16 — Zgoda na końcowy commit dokumentów zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Kod zmiany installation-config jest skończony i zacommitowany (`e16a852`). Zostały same dokumenty w `context/changes/installation-config/`: `plan.md` (numery commitów przy krokach ostatniej fazy), `reviews/impl-review.md` (zakres przeglądu do ostatniego commita), `reviews/pre-mr.md` (samoprzegląd pominięty, bo praca idzie wprost na `main`), `orkiestrator.md` i `pytania.md`. Bez tego commita archiwizacja się zatrzyma. Czy zacommitować je lokalnie z wiadomością niżej?

  ```
  docs(installation-config): Record skipped self-review and close phase 7 traces

  - plan.md: commit of phase 7 in progress
  - reviews: full review range up to the last commit, skipped self-review with its reason
  - orkiestrator.md, pytania.md: final state of the orchestrator
  ```
- **Opcje**:
  - A: Zacommitować tych pięć plików z tą wiadomością, bez pusha. Potem właściciel uruchamia archiwizację.
  - B: Nie commitować i zostawić zmianę otwartą. Archiwizacja odmówi, dopóki pliki są niezacommitowane.
  - Rekomendacja: A, bo to ostatni krok przed archiwizacją i nie dotyka kodu. Przegrywa, gdy właściciel chce jeszcze coś dołożyć do tej zmiany.
- **Odpowiedź**: „tak comituj”
- **Data**: 2026-12-23 zadano, 2026-12-23 odpowiedziano
- **Zapisano w**: —
