---
project: "Predykcyjny Regulator Temperatury"
version: 1
status: draft
created: 2026-11-29
updated: 2026-12-27
prd_version: 1
main_goal: other  # kanban bez terminu: kolejność wyznaczają zależności i bezpieczeństwo zaworów
top_blocker: decisions
---

# Roadmap: Predykcyjny Regulator Temperatury

> Derived from `context/foundation/prd.md` (v1) + auto-researched codebase baseline.
> Edit-in-place; archive when superseded.
> Slices below are listed in dependency order. The "At a glance" table is the index.

## Vision recap

Ogrzewanie podłogowe reaguje z opóźnieniem rzędu kilkudziesięciu minut, więc termostat z histerezą przegrzewa albo niedogrzewa pomieszczenia. Regulator ma trzymać temperaturę odczuwalną (powietrze, wilgotność, podłoga) w paśmie ±0,5 °C, najpierw prostą regułą, a w kolejnych wersjach z modelem, który przewiduje temperaturę naprzód. Pierwsza wersja nie zawiera AI: podstawa steruje domem i zbiera dane do późniejszego uczenia.

Pojęcia z PRD używane niżej:
- **Podstawa** to prosty termostat na temperaturze odczuwalnej, z histerezą i ostrożnością na szybką zmianę temperatury. Działa zawsze.
- **Blokada** zamyka zawór przy przekroczeniu twardych granic wartości zmierzonych albo przy awarii, ponad każdym głosem.
- **Warstwa wykonawcza** jako jedyna wydaje polecenia zaworom i pilnuje minimalnych czasów pracy oraz limitu zmian.
- **Ochrona masy** to okresowy puls ogrzewania po długim czasie bez przepływu.
- **Wektor** to trwały zapis stanu regulatora i otoczenia w danym cyklu, materiał do uczenia.

Roadmapa jest prowadzona kanbanem, bez terminu. PRD w nagłówku wciąż ma termin 2026-12-05 i dwa tygodnie na pierwszą wersję. Ta rozbieżność czeka na poprawkę w PRD (pytania otwarte niżej).

## North star

**S-04: Podstawa z blokadą steruje strefą w testowym HA.** Gwiazda przewodnia to najmniejszy kawałek, który od początku do końca dowodzi, że produkt działa. Dlatego stoi tak wcześnie, jak pozwalają zależności, bo reszta ma sens dopiero wtedy, gdy ten kawałek działa. Tutaj dowodzi, że reguła zaworu z PRD działa od konfiguracji do polecenia dla zaworu: podstawa otwiera zawór, gdy robi się chłodno, a blokada zamyka go mimo każdego głosu. Bez ryzyka dla domu, bo wszystko dzieje się na testowym HA.

## At a glance

| ID | Change ID | Outcome (user can …) | Prerequisites | PRD refs | Status |
|---|---|---|---|---|---|
| F-01 | integration-skeleton | (foundation) integracja ładuje się w testowym HA, sprawdza wersję HA, ma własny cykl i testy w kontenerze | obraz testowy HA 2026.12.2, minimum integracji 2026.12.0 | NFR: instalacja przez HACS; NFR: nie pogarsza HA | done |
| S-01 | installation-config | administrator opisuje instalację konfiguracją: obiegi, strefy, pomieszczenia, sprzężenie stref, przełączniki zaworów ze znaczeniem stanu, czujniki, nastawa i offset | F-01 | FR-001, FR-002, FR-003, FR-004 | done |
| S-02 | parameter-registry | administrator ustawia parametry pracy globalnie i dla strefy, z rolą, zakresem, wersją i pochodzeniem, i dostaje zgłoszenie dojścia wartości uczonej do granicy | S-01 | FR-005, FR-028 | done |
| S-03 | input-sources | administrator ustawia dla wejścia logicznego listę źródeł, a regulator bierze pierwsze świeże i dobre źródło, zapisuje zmianę źródła i zgłasza w Naprawach milczący czujnik i słabą baterię | S-01 | FR-007, FR-008, FR-037, FR-038 | done |
| S-04 | base-and-lockout | podstawa otwiera zawór strefy, gdy robi się chłodno, a blokada zamyka go po przekroczeniu górnej granicy bezpieczeństwa | S-02, S-03 | US-01, US-02, FR-011, FR-012, FR-013 | proposed |
| S-05 | restart-and-switch | administrator wyłącza i włącza regulator jedną akcją, a po restarcie HA regulator odczytuje stan zaworów przed pierwszą decyzją | S-04 | US-04, US-05, FR-014, FR-016 | proposed |
| S-06 | stale-sensor-failsafe | strefa z nieświeżym czujnikiem przechodzi w zachowanie awaryjne | S-04 | US-03, FR-014 | blocked |
| S-07 | mass-protection | regulator daje okresowy puls po czasie bez przepływu, z rotacją stref | S-04 | FR-015 | proposed |
| S-08 | runtime-metrics | regulator mierzy i trwale zapisuje czasy swojego działania i opóźnienie pętli zdarzeń HA | S-04 | FR-036 | proposed |
| S-09 | virtual-inputs-felt-temperature | regulator liczy wartości wirtualne (podłoga, nasłonecznienie, temperatura zewnętrzna) i szacuje temperaturę odczuwalną | S-03 | FR-009, FR-010 | proposed |
| S-10 | heating-curves | administrator definiuje krzywą grzewczą każdego obiegu | S-09 | FR-006 | proposed |
| S-11 | vector-collection | regulator zbiera trwałe wektory bez luk, także gdy brakuje opcjonalnego wejścia | S-04, S-10 | FR-018 | proposed |
| S-12 | deviation-archive | regulator zapisuje archiwum odstępstw z oknem wektorów przed zdarzeniem i po nim | S-11 | FR-019 | proposed |
| S-13 | learning-mode | regulator w trybie uczenia dokłada do podstawy małe, wolne zmiany temperatury sterowanej i długości cykli w granicach tolerancji | S-11 | FR-017 | blocked |
| S-14 | owner-launch | właściciel uruchamia regulator na swojej instalacji w miejsce dotychczasowych automatyzacji | S-05, S-06, S-07, S-08, S-12, S-13 | FR-001, US-04, US-05 | blocked |
| S-15 | local-report | administrator ogląda lokalny raport z miarami pracy i alarmem czasu poza tolerancją | S-08, S-12 | FR-031, FR-036 | proposed |
| S-16 | panel-and-actions | użytkownik steruje regulatorem przez panel w HA i akcje dla automatyzacji: uwaga, wyłącznik, stan | S-05 | FR-033, FR-034 | blocked |
| S-17 | occupant-remarks | domownik zgłasza uwagę „za zimno” lub „za ciepło”, a regulator zapisuje stan i kalibruje szacunek odczuwalnej | S-12, S-16 | FR-029 | proposed |
| S-18 | learned-mass-protection | regulator uczy się odstępu i długości ochrony masy z uwag domowników, a administrator widzi zmiany i może je wyzerować | S-07, S-17 | FR-030 | proposed |

## Streams

Navigation aid — groups items that share a Prerequisites chain. Canonical ordering still lives in the dependency graph below; this table is the proposed reading order across parallel tracks.

| Stream | Theme | Chain | Note |
|---|---|---|---|
| A | Bezpieczne sterowanie | `F-01` → `S-01` → `S-02` / `S-03` → `S-04` → `S-05` / `S-06` / `S-07` | Prowadzi do gwiazdy przewodniej i zabezpieczeń, bez których nie wolno ruszyć prawdziwego zaworu. |
| B | Wejścia, dane i uruchomienie | `S-09` → `S-10` → `S-11` → `S-12` → `S-13` → `S-14` | Startuje od `S-03` w strumieniu A, dołącza do niego w `S-11` (potrzebuje `S-04`) i kończy się uruchomieniem u właściciela. |
| C | Pomiary i raport | `S-08` → `S-15` | Startuje po `S-04`; raport potrzebuje też archiwum `S-12` ze strumienia B. |
| D | Panel i komfort | `S-16` → `S-17` → `S-18` | Startuje po `S-05`; uwagi domowników potrzebują archiwum `S-12`. |

## Baseline

What's already in place in the codebase as of 2026-11-29 (auto-researched + user-confirmed).
Foundations below assume these are present and do NOT re-scaffold them.

- **Frontend:** absent — panelu nie ma; stos (Lit, `panel_custom`) wybrany w `context/foundation/tech-stack.md`.
- **Backend / API:** absent — brak katalogu integracji `custom_components/`.
- **Data:** absent — brak magazynu; wybór (SQLite na wektory, `Store` na rejestr parametrów) w `tech-stack.md`.
- **Auth:** absent — zgodnie z PRD pierwsza wersja nie rozróżnia uprawnień.
- **Deploy / infra:** partial — w `docker-compose.yaml` testowe HA (`ha-dev`) i usługa testowa są na 2026.12.2, a usługi pomiarowe z obrazem Pi na 2026.10.4; repozytorium na GitHubie jest założone, CI nadal brak.
- **Observability:** absent — brak pomiarów czasu działania.
- Obok produktu: skrypty analizy obecnego sterowania (`tools/thermal_analysis/`) i decyzja o podmienialnych źródłach wejść (`docs/adr/0001-podmienialne-zrodla-wejsc.md`).

## Foundations

### F-01: Szkielet integracji z testami w kontenerze

- **Outcome:** (foundation) integracja ładuje się w testowym HA z pustego wpisu konfiguracji, sama sprawdza wersję HA przy starcie, uruchamia własny cykl niezależny od encji, a testy przechodzą w kontenerze z obrazem HA.
- **Change ID:** integration-skeleton
- **PRD refs:** NFR: instalacja przez HACS bez dodatków, kontenerów i kompilacji; NFR: regulator nie pogarsza zauważalnie czasu odpowiedzi HA
- **Unlocks:** S-01 i każdy kolejny kawałek; ścieżka weryfikacji (testy w kontenerze) wymagana przez wszystkie kawałki
- **Prerequisites:** obraz testowy HA 2026.12.2 w `docker-compose.yaml`; minimum integracji 2026.12.0
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Rozstrzygnięte 2026-12-14: testy na obrazie 2026.12.2, minimum integracji 2026.12.0, produkcja do aktualizacji przed instalacją (pytanie otwarte nr 22). — Owner: właściciel. Block: no.
- **Risk:** Stoi pierwszy, bo bez działającego szkieletu i testów w kontenerze nie da się zweryfikować żadnego kawałka. Zakres tylko tyle, ile potrzebuje `S-01`: bez konfiguracji, magazynu i panelu.
- **Status:** done

## Slices

### S-01: Konfiguracja instalacji

- **Outcome:** administrator opisuje instalację wyłącznie konfiguracją według modelu instalacji z PRD: obiegi grzewcze, strefy (wspólne kubatury) z pomieszczeniami, sprzężenie cieplne między strefami, urządzenia regulatora wskazujące encje HA (przełączniki zaworów ze znaczeniem stanu „otwarty”, czujniki temperatury i wilgotności), główną nastawę (cel zmieniany tylko przez administratora) i offset jako granicę korekty odczucia. Pozycja z martwym odwołaniem wypada z modelu i jest zgłaszana w Naprawach HA.
- **Change ID:** installation-config
- **PRD refs:** FR-001, FR-002, FR-003, FR-004
- **Prerequisites:** F-01
- **Parallel with:** —
- **Blockers:** —
- **Unknowns:**
  - Rozstrzygnięte 2026-12-15: model instalacji (obieg, strefa jako wspólna kubatura, pomieszczenie, pętla z zaworem, przełączniki i czujniki strefy, sprzężenie cieplne, nastawa jako cel administratora, offset jako granica korekty odczucia); kondygnacja wypada z modelu. — Owner: właściciel. Block: no.
  - Rozstrzygnięte 2026-12-15: offset jest wspólny dla domu i należy do ustawień regulatora (zakres: dolna granica od −1,5 do 0, górna od 0 do +1,5 °C); offset dla strefy przejmuje `S-02`. — Owner: właściciel. Block: no.
  - Rozstrzygnięte 2026-12-15: pomieszczenie jest własnym bytem regulatora, nie obszarem HA. — Owner: właściciel. Block: no.
  - Rozstrzygnięte 2026-12-15: nastawę (zakres 18,0–26,0 °C) administrator zmienia w ustawieniach regulatora albo akcją, która przyjmuje tylko wywołanie użytkownika-administratora i odrzuca wywołanie z automatyzacji. Wybór średniej albo mediany czujników strefy i miejsce łączenia pomiarów przejmuje `S-04`; `S-01` tylko przypisuje czujniki pomieszczeniom. — Owner: właściciel. Block: no.
- **Risk:** Każda decyzja regulatora czyta strefę z konfiguracji, więc konfiguracja idzie przed sterowaniem. Ryzyko: założenia o konkretnym domu wcieknące do kodu.
- **Status:** done

### S-02: Rejestr parametrów pracy

- **Outcome:** administrator ustawia każdy parametr pracy globalnie i dla strefy; parametr ma wartość domyślną, rolę (twarda granica, uczony, hybryda) i zakres, rejestr zapisuje wersję, pochodzenie i maksymalny krok zmiany, a dojście wartości uczonej do granicy zakresu jest zgłaszane administratorowi. Offset (granica korekty odczucia) dostaje wartość dla strefy, a offset wspólny przechodzi z ustawień regulatora (`S-01`) do rejestru.
- **Change ID:** parameter-registry
- **PRD refs:** FR-005, FR-028
- **Prerequisites:** S-01
- **Parallel with:** S-03, S-09
- **Blockers:** —
- **Unknowns:**
  - Rozstrzygnięte tymczasowo 2026-12-23: rejestr obejmuje od razu wszystkie parametry pracy, a wartości domyślne podaje sekcja „Parametry pracy” w PRD. Potwierdzenie przed pierwszym ruchem prawdziwego zaworu należy do `S-14`. — Owner: właściciel. Block: no.
- **Risk:** Podstawa i blokada czytają granice i czasy z rejestru, więc rejestr idzie przed nimi. Ryzyko: kontrakt rejestru (role, zakresy, wersje) zmieniany później we wszystkich kawałkach.
- **Status:** done

### S-03: Podmienialne źródła wejść

- **Outcome:** administrator ustawia dla każdego wejścia logicznego uporządkowaną listę źródeł, a regulator podaje wejście z wartością, jakością, czasem odczytu i rodzajem źródła, bierze pierwsze źródło z aktualną wartością o wystarczającej jakości i zapisuje zmianę źródła jako zdarzenie. Administrator widzi w Naprawach czujnik, który milczy dłużej niż limit ciszy, i czujnik z baterią poniżej 5%.
- **Change ID:** input-sources
- **PRD refs:** FR-007, FR-008, FR-037, FR-038
- **Prerequisites:** S-01
- **Parallel with:** S-02
- **Blockers:** —
- **Unknowns:**
  - Rozstrzygnięte 2026-12-24 i 2026-12-25: limit ciszy (domyślnie 2 godziny) i próg jakości (domyślnie wyłączony) ustawia się dla domu, regulator wraca do lepszego źródła od razu, a zmierzona temperatura czynnika zasila blokadę. Reakcja modelu na zmianę źródła zostaje otwarta (pytanie otwarte nr 6). — Owner: właściciel. Block: no.
- **Risk:** Podstawa czyta temperaturę przez kontrakt wejścia, a świeżość odczytu jest warunkiem zachowania awaryjnego, więc wejścia idą przed sterowaniem.
- **Status:** done

### S-04: Podstawa z blokadą steruje strefą

- **Outcome:** w testowym HA podstawa głosuje za otwarciem zaworu strefy, gdy temperatura odczuwalna spada poniżej dolnej granicy histerezy, warstwa wykonawcza jako jedyna wydaje polecenie zaworowi z zachowaniem minimalnych czasów pracy i limitu zmian, a blokada zamyka zawór mimo każdego głosu po przekroczeniu górnej granicy bezpieczeństwa na wartości zmierzonej. Blokada zamyka też zawory stref obiegu, gdy zmierzona temperatura czynnika w tym obiegu przekroczy swoją granicę.
- **Change ID:** base-and-lockout
- **PRD refs:** US-01, US-02, FR-011, FR-012, FR-013
- **Prerequisites:** S-02, S-03
- **Parallel with:** S-09, S-10
- **Blockers:** —
- **Unknowns:**
  - Czy podstawa może startować z temperaturą odczuwalną równą zmierzonej temperaturze powietrza, zanim `S-09` doda szacunek z wilgotności i podłogi? — Owner: właściciel. Block: no.
  - Wartość granicy zmierzonej temperatury czynnika, po której blokada zamyka zawory stref obiegu. — Owner: właściciel. Block: no.
  - Wartości górnej granicy bezpieczeństwa, minimalnych czasów pracy, limitu zmian i odstępu cyklu. W testowym HA wystarczą wartości domyślne z rejestru, przyjęte tymczasowo 2026-12-23. Przed pierwszym prawdziwym zaworem trzeba je potwierdzić. — Owner: właściciel. Block: no.
  - Średnia czy mediana czujników temperatury strefy i miejsce łączenia pomiarów (strefa czy wejście logiczne z `S-03`). Konfiguracja z `S-01` tylko przypisuje czujniki pomieszczeniom, a czujniki strefy to suma czujników jej pomieszczeń. — Owner: plan. Block: no.
  - Przeładowanie wpisu po każdej zmianie konfiguracji i nastawy (`S-01`) zeruje stan regulatora w pamięci i przesuwa następny przebieg cyklu o pełny odstęp. Do ponownej oceny, gdy regulator będzie miał stan w pamięci. — Owner: plan. Block: no.
- **Risk:** Gwiazda przewodnia: pierwszy pełny przebieg reguły zaworu. Zdarzenie blokady trafia tu do dziennika, a do archiwum odstępstw dopiero w `S-12`.
- **Status:** proposed

### S-05: Restart HA i wyłącznik regulatora

- **Outcome:** administrator wyłącza i włącza regulator jedną akcją (metoda dla automatyzacji HA), wyłączony regulator nie wydaje poleceń zaworom, a po restarcie HA regulator odczytuje stan każdego zaworu przed pierwszą decyzją.
- **Change ID:** restart-and-switch
- **PRD refs:** US-04, US-05, FR-014, FR-016
- **Prerequisites:** S-04
- **Parallel with:** S-06, S-07, S-08, S-09, S-10
- **Blockers:** —
- **Unknowns:**
  - Co robi zawór strefy, której przełączniki wypadły z modelu, bo wskazywały usunięte urządzenie albo encję. Lista wykluczonych urządzeń w modelu z `S-01` mówi, że strefa coś straciła, ale nie, czy zawór, czy czujnik; rozróżnienie ustala ten kawałek. — Owner: plan. Block: no.
  - Natychmiastowa reakcja na usunięcie encji, zmianę jej `entity_id` albo jej wyłączenie lub włączenie w rejestrze HA. Model z `S-01` widzi to dopiero przy następnym przeładowaniu wpisu. — Owner: plan. Block: no.
  - Przełącznik zaworu, którego encja nie ma stanu albo jest niedostępna, na przykład dlatego, że jej integracja się nie załadowała: `S-01` przyjmuje taką encję, a stan zaworu przed decyzją czyta ten kawałek. — Owner: plan. Block: no.
  - Przeładowanie wpisu po każdej zmianie konfiguracji i nastawy zeruje stan w pamięci i przesuwa następny przebieg cyklu o pełny odstęp (jak w `S-04`). — Owner: plan. Block: no.
- **Risk:** Wyłącznik i bezpieczny restart to warunek wycofania się przy uruchomieniu u właściciela. Ryzyko: zawór w nieznanym stanie po restarcie.
- **Status:** proposed

### S-06: Zachowanie awaryjne przy nieświeżym czujniku

- **Outcome:** strefa, której czujnik nie raportuje dłużej niż dopuszczalny wiek odczytu, przechodzi w kolejnym cyklu w zachowanie awaryjne, a brak danych nie zostawia jej bez kontroli.
- **Change ID:** stale-sensor-failsafe
- **PRD refs:** US-03, FR-014
- **Prerequisites:** S-04
- **Parallel with:** S-05, S-07, S-08, S-09, S-10
- **Blockers:** —
- **Unknowns:**
  - Co strefa robi przy złym lub nieświeżym czujniku i jak uniknąć wspólnego punktu awarii podstawy i AI? — Owner: właściciel. Block: yes.
  - Czujnik, którego encja nie ma stanu albo jest niedostępna, na przykład dlatego, że jej integracja się nie załadowała: regulator traktuje go już jak czujnik bez odczytu, a po limicie ciszy zgłasza go w Naprawach. Dla tego kawałka zostaje tylko zachowanie strefy z takim czujnikiem. — Owner: plan. Block: no.
- **Risk:** Bez tej decyzji nie da się zaplanować zachowania awaryjnego, a bez niego nie wolno uruchomić regulatora u właściciela.
- **Status:** blocked

### S-07: Ochrona masy

- **Outcome:** regulator daje okresowy puls ogrzewania po czasie bez przepływu, z rotacją stref, od pierwszego dnia pracy.
- **Change ID:** mass-protection
- **PRD refs:** FR-015
- **Prerequisites:** S-04
- **Parallel with:** S-05, S-06, S-08, S-09, S-10
- **Blockers:** —
- **Unknowns:**
  - Czy 20 min zostaje minimalną długością pulsu, żeby nie taktować źródła ciepła? Wartość jest konfigurowalna. — Owner: właściciel. Block: no.
- **Risk:** Ochrona masy to drugi prosty głos w regule zaworu, więc korzysta z warstwy wykonawczej `S-04`. Ryzyko: taktowanie źródła ciepła przy złym doborze pulsu.
- **Status:** proposed

### S-08: Pomiary czasu działania

- **Outcome:** regulator mierzy i trwale zapisuje czasy pełnego cyklu i innych swoich działań oraz opóźnienie pętli zdarzeń HA podczas cyklu, bez wystawiania ich jako encje i bez wysyłki danych.
- **Change ID:** runtime-metrics
- **PRD refs:** FR-036
- **Prerequisites:** S-04
- **Parallel with:** S-05, S-06, S-07, S-09, S-10
- **Blockers:** —
- **Unknowns:**
  - Liczbowy próg „zauważalnego” pogorszenia czasu odpowiedzi HA. Pomiar powstaje bez progu. — Owner: TBD. Block: no.
- **Risk:** Przed uruchomieniem u właściciela trzeba wiedzieć, czy regulator nie spowalnia HA. Podgląd pomiarów w raporcie i panelu dochodzi w `S-15` i `S-16`.
- **Status:** proposed

### S-09: Wartości wirtualne i temperatura odczuwalna

- **Outcome:** regulator liczy wirtualną podłogę z historii zaworu i powietrza (na start z niską jakością), nasłonecznienie z położenia słońca i pogody, także w przód, oraz temperaturę zewnętrzną z serwisu pogody, i szacuje temperaturę odczuwalną z powietrza, wilgotności i podłogi ze współczynnikami w rejestrze.
- **Change ID:** virtual-inputs-felt-temperature
- **PRD refs:** FR-009, FR-010
- **Prerequisites:** S-03
- **Parallel with:** S-02, S-04, S-05, S-06, S-07, S-08
- **Blockers:** —
- **Unknowns:**
  - Czujnik światła w luksach jako źródło nasłonecznienia. `S-03` przyjmuje tylko czujnik w W/m², bo HA nie przelicza luksów, a przelicznik zależy od rodzaju światła. — Owner: plan. Block: no.
  - Świeżość i jakość serwisu pogody. Limit ciszy z `S-03` dotyczy czujników, więc serwis pogody potrzebuje własnej reguły świeżości. — Owner: plan. Block: no.
- **Risk:** Wartości wirtualne są źródłami na listach z `S-03`, więc nie zmieniają logiki podstawy. Ryzyko: niska jakość wirtualnej podłogi zawyża lub zaniża odczuwalną.
- **Status:** proposed

### S-10: Krzywe grzewcze

- **Outcome:** administrator definiuje krzywą grzewczą każdego obiegu grzewczego, a regulator interpoluje z nich temperaturę czynnika z temperatury zewnętrznej, z określonym zachowaniem poza zakresem punktów i bez temperatury zewnętrznej.
- **Change ID:** heating-curves
- **PRD refs:** FR-006
- **Prerequisites:** S-09
- **Parallel with:** S-04, S-05, S-06, S-07, S-08
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Krzywa jest źródłem temperatury czynnika i korzysta z temperatury zewnętrznej z `S-09`. Wektory potrzebują temperatury czynnika, więc krzywe idą przed nimi.
- **Status:** proposed

### S-11: Zbieranie wektorów

- **Outcome:** regulator zbiera w każdym cyklu trwałe wektory (mikroklimat, kontekst zewnętrzny, pamięć cieplna i czas, pochodne i całki, głosy, weta, zaufanie, znacznik ruchu uczącego, oznaczenie wersji parametrów, czyli identyfikator rejestru, numer i czas powstania wersji, bo sam numer może się powtórzyć po nieudanym zapisie, i obok niego wersja integracji, która wyznacza ich wartości domyślne, rodzaj źródła wejść, stan zaworów), liczone tym samym kodem do uczenia i na żywo, bez luk po restarcie i przy braku opcjonalnego wejścia.
- **Change ID:** vector-collection
- **PRD refs:** FR-018
- **Prerequisites:** S-04, S-10
- **Parallel with:** S-05, S-06, S-07, S-08
- **Blockers:** —
- **Unknowns:**
  - Skala danych (liczba stref, długość przechowywania), która decyduje o wielkości magazynu. — Owner: TBD. Block: no.
- **Risk:** Główne kryterium sukcesu wymaga wektorów bez luk dłuższych niż jeden cykl, więc tu idzie głębsza inwestycja w trwałość zapisu i spójność kopii zapasowej.
- **Status:** proposed

### S-12: Archiwum odstępstw

- **Outcome:** regulator trwale zapisuje zdarzenia (wyjście poza tolerancję, szybka zmiana temperatury, działanie blokady, puls ochrony masy, później uwagi domowników i duży błąd prognozy) z wektorami z okna czasu przed zdarzeniem i po nim.
- **Change ID:** deviation-archive
- **PRD refs:** FR-019
- **Prerequisites:** S-11
- **Parallel with:** S-13
- **Blockers:** —
- **Unknowns:**
  - Ostateczna lista zdarzeń archiwum; lista w PRD jest wstępna. — Owner: TBD. Block: no.
  - Polityka usuwania archiwum. — Owner: TBD. Block: no.
- **Risk:** Archiwum potrzebuje wektorów z okna przed zdarzeniem, więc idzie po `S-11`. Domyka zapis zdarzenia blokady z historyjki o przegrzaniu.
- **Status:** proposed

### S-13: Tryb uczenia

- **Outcome:** regulator w trybie uczenia dokłada do podstawy małe, wolne w skali godzin zmiany temperatury sterowanej (nigdy nastawy) i długości cykli w granicach tolerancji, przerywane przy wyjściu temperatury poza zakres, a wektor oznacza ruch uczący.
- **Change ID:** learning-mode
- **PRD refs:** FR-017
- **Prerequisites:** S-11
- **Parallel with:** S-12
- **Blockers:** —
- **Unknowns:**
  - Jak podstawa z zaplanowanymi zmianami zbiera dane w tolerancji ±0,5 °C (kształt ruchów uczących). — Owner: TBD. Block: yes.
- **Risk:** Regulator rusza zaworami już podczas uczenia, więc tryb uczenia musi być gotowy przed uruchomieniem u właściciela, żeby dane z pierwszych tygodni nadawały się do uczenia.
- **Status:** blocked

### S-14: Uruchomienie u właściciela

- **Outcome:** właściciel uruchamia regulator na swojej instalacji samą konfiguracją, bez zmian w kodzie, w miejsce dotychczasowych automatyzacji zaworów, z kopią zapasową, ścieżką wycofania i wyłącznikiem.
- **Change ID:** owner-launch
- **PRD refs:** FR-001, US-04, US-05; Kryteria sukcesu (główne): ±0,5 °C przez 90% czasu w 14 dni, brak przekroczenia górnej granicy, wektory bez luk
- **Prerequisites:** S-05, S-06, S-07, S-08, S-12, S-13; test w Dockerze i test ręczny w panelu testowego HA; świeże dane czujników instalacji
- **Parallel with:** S-15, S-16, S-17
- **Blockers:**
  - Każda operacja na produkcyjnym HA (instalacja, konfiguracja, wyłączenie starych automatyzacji, pierwszy ruch zaworu) wymaga zgody właściciela na konkretną operację.
  - HA ≥ 2026.12.0: aktualizacja produkcyjnego HA, operacja właściciela.
- **Unknowns:**
  - Wartości tymczasowe z sekcji „Parametry pracy” w PRD (m.in. górna granica bezpieczeństwa, minimalne czasy pracy, limit zmian zaworu, odstęp cyklu) muszą być potwierdzone przed pierwszym ruchem prawdziwego zaworu. — Owner: właściciel. Block: yes.
  - Jak liczyć kryterium „ani razu powyżej górnej granicy bezpieczeństwa”, gdy strefę ogrzewa inne źródło ciepła przy zamkniętym zaworze (pytanie otwarte nr 24). — Owner: właściciel. Block: no.
  - Czy dysk docelowego sprzętu obsługuje twarde dowiązania? Bez nich zgłoszenie o uszkodzonym pliku ustawień przepada przy następnym starcie, gdy do tego czasu nie uda się zapisać nowego. Sprawdza się to na tym sprzęcie przy uruchomieniu. — Owner: właściciel. Block: no.
  - Czy lista kawałków wymaganych przed uruchomieniem (wyżej w Prerequisites) jest kompletna i nie za szeroka? — Owner: właściciel. Block: no.
- **Risk:** Jedyny kawałek, który dotyka prawdziwych zaworów. Stoi po wszystkich zabezpieczeniach; stare automatyzacje działają do tego momentu i nigdy nie sterują zaworami równocześnie z regulatorem.
- **Status:** blocked

### S-15: Lokalny raport pracy

- **Outcome:** administrator ogląda lokalny raport z miarami pracy, czasami działania regulatora i alarmem czasu poza tolerancją, bez modelu i bez wysyłki danych.
- **Change ID:** local-report
- **PRD refs:** FR-031, FR-036
- **Prerequisites:** S-08, S-12
- **Parallel with:** S-13, S-14, S-16, S-17
- **Blockers:** —
- **Unknowns:** —
- **Risk:** Raport mierzy główne kryterium sukcesu, ale nie jest warunkiem uruchomienia, bo dane są w wektorach od pierwszego dnia.
- **Status:** proposed

### S-16: Panel regulatora i akcje dla automatyzacji

- **Outcome:** użytkownik steruje regulatorem przez jego panel w HA i API w podstawowym zakresie: steruje temperaturą odczuwalną przez uwagi, wyłącza regulator i ogląda jego stan, a automatyzacja HA wydaje polecenia przez akcje (zgłoś uwagę, wyłącz lub włącz), bez wystawiania wartości wewnętrznych jako encje.
- **Change ID:** panel-and-actions
- **PRD refs:** FR-033, FR-034
- **Prerequisites:** S-05
- **Parallel with:** S-06, S-07, S-08, S-09, S-10, S-11, S-12, S-13, S-14, S-15
- **Blockers:** —
- **Unknowns:**
  - Podstawowy zakres panelu w pierwszej wersji: co pokazuje i co pozwala zrobić. — Owner: właściciel. Block: yes.
- **Risk:** Panel nie jest warunkiem uruchomienia, bo wyłącznik działa przez akcję z `S-05`. Ryzyko: rozrost panelu przed ustaleniem zakresu.
- **Status:** blocked

### S-17: Uwagi domowników

- **Outcome:** domownik zgłasza uwagę „za zimno”, „za ciepło” lub „zimna podłoga” ze stopniem, rodzajem i miejscem; regulator zapisuje stan i swoją reakcję w archiwum odstępstw i kalibruje szacunek temperatury odczuwalnej, a uwaga nigdy nie rusza zaworem od razu ani nie zmienia twardych granic.
- **Change ID:** occupant-remarks
- **PRD refs:** FR-029
- **Prerequisites:** S-12, S-16
- **Parallel with:** S-13, S-14, S-15
- **Blockers:** —
- **Unknowns:**
  - Jak uczenie traktuje polecenia z automatyzacji HA względem uwag zgłaszanych w panelu. — Owner: TBD. Block: no.
- **Risk:** Uwagi trafiają do archiwum z oknem wektorów, więc potrzebują `S-12`. Ryzyko: zbyt szybka kalibracja przy małej liczbie uwag.
- **Status:** proposed

### S-18: Ochrona masy z uczonymi parametrami

- **Outcome:** regulator uczy się odstępu i długości ochrony masy z uwag domowników w skonfigurowanym zakresie, a administrator widzi zmiany i może je wyzerować.
- **Change ID:** learned-mass-protection
- **PRD refs:** FR-030
- **Prerequisites:** S-07, S-17
- **Parallel with:** S-13, S-14, S-15
- **Blockers:** —
- **Unknowns:**
  - Co ma mówić zgłoszenie, gdy administrator ustawi zakres z jedną wartością (np. od 75 do 75 minut). Dziś zgłoszenie mówi o dolnym końcu także wtedy, gdy uczenie chce w górę. Strefa przestaje przy tym iść za domem. — Owner: TBD. Block: no.
- **Risk:** Ostatni, bo potrzebuje i ochrony masy, i uwag. Wartości uczone zostają w zakresie z rejestru, a dojście do granicy zgłasza `S-02`. Zgłoszenie o dolnej granicy długości ochrony masy radzi tylko rozszerzyć zakres, a ochrona nie może być krótsza niż minimalny puls (domyślnie oba trwają 20 minut), więc tekst zgłoszenia ma tu powiedzieć także o minimalnym pulsie.
- **Status:** proposed

## Backlog Handoff

| Roadmap ID | Change ID | Suggested issue title | Ready for `/10x-plan` | Notes |
|---|---|---|---|---|
| F-01 | integration-skeleton | Integration skeleton with container tests | no | Wersja HA rozstrzygnięta 2026-12-14: testy na 2026.12.2, minimum integracji 2026.12.0 |
| S-01 | installation-config | Describe the installation by configuration | yes | Po F-01 (zrobione) |
| S-02 | parameter-registry | Parameter registry with roles, ranges and versions | no | Po S-01 |
| S-03 | input-sources | Swappable input sources with quality and freshness | no | Po S-01 |
| S-04 | base-and-lockout | Base thermostat and lockout drive a zone | no | Gwiazda przewodnia; po S-02 i S-03 |
| S-05 | restart-and-switch | Safe restart and on/off switch | no | Po S-04 |
| S-06 | stale-sensor-failsafe | Failsafe for a stale sensor | no | Czeka na decyzję o zachowaniu awaryjnym |
| S-07 | mass-protection | Floor mass protection pulses with zone rotation | no | Po S-04 |
| S-08 | runtime-metrics | Runtime and event loop delay metrics | no | Po S-04 |
| S-09 | virtual-inputs-felt-temperature | Virtual inputs and felt temperature estimate | no | Po S-03 |
| S-10 | heating-curves | Heating curves with assignment and interpolation | no | Po S-09 |
| S-11 | vector-collection | Durable vector collection without gaps | no | Po S-04 i S-10 |
| S-12 | deviation-archive | Deviation archive with vector windows | no | Po S-11 |
| S-13 | learning-mode | Learning mode with slow planned changes | no | Czeka na decyzję o ruchach uczących |
| S-14 | owner-launch | Launch on the owner's installation | no | Czeka na potwierdzenie wartości parametrów; operacje na produkcji za zgodą właściciela |
| S-15 | local-report | Local work report with out-of-tolerance alarm | no | Po S-08 i S-12 |
| S-16 | panel-and-actions | Regulator panel and automation actions | no | Czeka na decyzję o zakresie panelu |
| S-17 | occupant-remarks | Occupant remarks and felt temperature calibration | no | Po S-12 i S-16 |
| S-18 | learned-mass-protection | Learned mass protection from remarks | no | Po S-07 i S-17 |

## Open Roadmap Questions

Z PRD (otwarte pytania, przepisane):

1. **Rodzaj modelu predykcji** w granicach bibliotek dostępnych w HA. — Owner: nie wskazano. Block: kolejne wersje (model).
2. **Kontrakt zdalnych obliczeń:** dane wysyłane poza dom, poświadczenia, ścieżka awaryjna. — Owner: nie wskazano. Block: kolejne wersje.
3. **Ruchy uczące:** jak podstawa z zaplanowanymi zmianami zbiera dane w tolerancji ±0,5 °C. — Owner: nie wskazano. Block: S-13.
4. **Zachowanie awaryjne przy złym czujniku** i wspólny punkt awarii podstawy i AI. — Owner: nie wskazano. Block: S-06.
5. **Polityka usuwania archiwum odstępstw.** — Owner: nie wskazano. Block: —.
6. **Progi jakości i świeżości źródeł**, reguła przełączania i powrotu, reakcja modelu na zmianę źródła; czy pomiar czynnika może zasilać blokadę. Rozstrzygnięte 2026-12-24 i 2026-12-25, poza reakcją modelu: limit ciszy czujnika wynosi domyślnie 2 godziny i liczy się od ostatniego odczytu z jego własnego urządzenia, próg jakości jest domyślnie wyłączony, regulator wraca do lepszego źródła od razu, a zmierzona temperatura czynnika zasila blokadę. Otwarta zostaje reakcja modelu na zmianę źródła. — Owner: właściciel, reakcja modelu: nie wskazano. Block: —.
7. **Czy lokalny LLM w integracji wchodzi do listy źródeł głosu AI.** — Owner: nie wskazano. Block: kolejne wersje.
8. **Wartości parametrów „do ustalenia”:** odstęp cyklu, górna granica bezpieczeństwa, minimalne czasy pracy i limit zmian zaworu, próg i zakres weta, pochodna podstawy, współczynniki odczuwalnej, odstęp i długość ochrony masy. Rozstrzygnięte tymczasowo 2026-12-23: wartości są w PRD, a przed `S-14` właściciel je potwierdza. — Owner: właściciel. Block: S-14.
9. **Długość okresów testów A/B i akceptowalny błąd prognozy.** — Owner: nie wskazano. Block: kolejne wersje.
10. **Czy 20 min zostaje minimalną długością pulsu ochrony masy**, żeby nie taktować źródła ciepła. — Owner: nie wskazano. Block: —.
11. **Zakres uruchomienia do 2026-12-05.** Właściciel zdecydował przy tej roadmapie, że projekt idzie kanbanem bez terminu, więc pytanie jest nieaktualne; zakres uruchomienia wyznaczają zależności `S-14`. — Owner: właściciel. Block: —.
12. **Raporty analiz z danych jednej instalacji w publicznym repozytorium:** czy zostają poza gitem. — Owner: właściciel. Block: —.
13. **Podstawowy zakres panelu regulatora w pierwszej wersji.** — Owner: właściciel. Block: S-16.
14. **Sposób, w jaki uczenie traktuje polecenia z automatyzacji HA** względem uwag domowników zgłaszanych w panelu. — Owner: architektura. Block: —.
15. **Czy reakcja podstawy na szybki spadek temperatury ma sens** przy dużej bezwładności podłogi i kroku czujników 0,3–0,7 °C; do sprawdzenia na zebranych danych. — Owner: nie wskazano. Block: —.
16. **Harmonogramy nastaw i obniżenia nocne w samym regulatorze:** w zakresie czy poza nim. — Owner: właściciel. Block: —.
17. **Liczbowy próg „zauważalnego” pogorszenia czasu odpowiedzi HA.** — Owner: nie wskazano. Block: —.
18. **Skala ruchu i wielkość danych.** — Owner: nie wskazano. Block: —.
19. **Ostateczna lista zdarzeń archiwum odstępstw.** — Owner: nie wskazano. Block: —.
20. **Nazwa projektu** do potwierdzenia przed wydaniem w HACS. — Owner: właściciel. Block: wydanie publiczne.

Nowe, z tej roadmapy:

21. **Termin w PRD:** nagłówek PRD ma termin 2026-12-05 i dwa tygodnie na pierwszą wersję, a projekt idzie kanbanem bez terminu. PRD wymaga poprawki. — Owner: właściciel. Block: —.
22. **Wersja HA w testach i na produkcji:** oficjalny pakiet testowy HA wymaga obrazu co najmniej 2026.11, a obrazy testowe i produkcja są na 2026.10.4. Decyzja ustala minimalną wersję HA integracji i to, czy przed `S-14` trzeba zaktualizować produkcję. Rozstrzygnięte 2026-12-14: testy na obrazie 2026.12.2, minimum integracji 2026.12.0, produkcja zostaje zaktualizowana przed `S-14`. — Owner: właściciel. Block: —.
23. **Repozytorium na GitHubie i CI:** bez nich nie ma walidacji HACS i hassfest w CI ani wpisu do katalogu HACS. Pierwsza wersja instaluje się ręcznie na instalacji właściciela. — Owner: właściciel. Block: wydanie publiczne.

Z PRD, dopisane 2026-12-23:

24. **Kryterium górnej granicy bezpieczeństwa przy innym źródle ciepła:** jak liczyć „ani razu powyżej granicy”, gdy strefę ogrzewa kominek albo słońce przy zamkniętym zaworze. — Owner: właściciel. Block: no. Nie blokuje `S-14` (decyzja właściciela z 2026-12-24).

## Parked

- **Model predykcji, tryb cienia, nadzorca zaufania, uprawnienia AI i testy A/B, wyuczone reakcje na zaburzenia, lista źródeł głosu AI, zdalne obliczenia, douczanie i wersje modelu** (FR-020–FR-027) — Why parked: PRD, Poza zakresem: pierwsza wersja nie zawiera AI.
- **Przegląd poza HA: pakiet danych i bramka** (FR-032) — Why parked: wymaganie kolejnej wersji w PRD.
- **Podział uprawnień w interfejsie** (FR-035) — Why parked: PRD, Kontrola dostępu: pierwsza wersja nie rozróżnia uprawnień; implementacja ma pozwalać dodać podział bez przebudowy.
- **Publiczne wydanie w HACS i dokumentacja dla obcych instalacji** — Why parked: PRD, Poza zakresem: najpierw własny dom.
- **Ręczne reguły rozpoznające zjawiska (kominek, słońce, wietrzenie)** — Why parked: PRD, Poza zakresem: reakcje są wyuczone; wyjątek to ogólna ostrożność pochodnej w podstawie.
- **Integracja z kotłem lub pompą ciepła, sterowanie pętlami bez zaworu, chłodzenie i inne odbiorniki ciepła** — Why parked: PRD, Poza zakresem.
- **Tryb wyjazdu i obniżenia przy nieobecności** — Why parked: PRD, Poza zakresem: właściciel tego nie planuje.
- **Optymalizacja energii i kosztów** — Why parked: PRD, Poza zakresem: późniejszy etap.
- **Praca obok produktu: cykliczne zbieranie historii obecnego sterowania i wykrywanie niedostępności urządzeń Zigbee ogrzewania** — Why parked: to narzędzia i prace po stronie instalacji, nie funkcje integracji, więc nie są kawałkami tej roadmapy.

## Done

(Empty on first generation. `/10x-archive` appends an entry here — and flips that item's `Status` to `done` — when a change whose `Change ID` matches the item is archived.)

- **F-01: (foundation) integracja ładuje się w testowym HA z pustego wpisu konfiguracji, sama sprawdza wersję HA przy starcie, uruchamia własny cykl niezależny od encji, a testy przechodzą w kontenerze z obrazem HA.** — Archived 2026-12-15 → `context/archive/2026-12-14-integration-skeleton/`. Lesson: —.
- **S-01: administrator opisuje instalację wyłącznie konfiguracją według modelu instalacji z PRD: obiegi grzewcze, strefy (wspólne kubatury) z pomieszczeniami, sprzężenie cieplne między strefami, urządzenia regulatora wskazujące encje HA (przełączniki zaworów ze znaczeniem stanu „otwarty”, czujniki temperatury i wilgotności), główną nastawę (cel zmieniany tylko przez administratora) i offset jako granicę korekty odczucia. Pozycja z martwym odwołaniem wypada z modelu i jest zgłaszana w Naprawach HA.** — Archived 2026-12-23 → `context/archive/2026-12-15-installation-config/`. Lesson: —.
- **S-02: administrator ustawia każdy parametr pracy globalnie i dla strefy; parametr ma wartość domyślną, rolę (twarda granica, uczony, hybryda) i zakres, rejestr zapisuje wersję, pochodzenie i maksymalny krok zmiany, a dojście wartości uczonej do granicy zakresu jest zgłaszane administratorowi. Offset (granica korekty odczucia) dostaje wartość dla strefy, a offset wspólny przechodzi z ustawień regulatora (`S-01`) do rejestru.** — Archived 2026-12-24 → `context/archive/2026-12-23-parameter-registry/`. Lesson: —.
- **S-03: administrator ustawia dla każdego wejścia logicznego uporządkowaną listę źródeł, a regulator podaje wejście z wartością, jakością, czasem odczytu i rodzajem źródła, bierze pierwsze źródło z aktualną wartością o wystarczającej jakości i zapisuje zmianę źródła jako zdarzenie. Administrator widzi w Naprawach czujnik, który milczy dłużej niż limit ciszy, i czujnik z baterią poniżej 5%.** — Archived 2026-12-26 → `context/archive/2026-12-24-input-sources/`. Lesson: —.
