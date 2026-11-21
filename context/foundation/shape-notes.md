---
project: "Predykcyjny Regulator Temperatury"
context_type: greenfield
created: 2026-11-21
updated: 2026-11-21
checkpoint:
  current_phase: 8
  phases_completed: [1, 2, 3, 4, 5, 6, 7]
  gray_areas_resolved:
    - topic: "rodzaj kontekstu"
      decision: "greenfield: kodu nie ma, repozytorium zawiera tylko specyfikację, zapis architektury i konfigurację narzędzi"
    - topic: "uwaga domownika a twarde granice i puls"
      decision: "uwaga nie rusza zaworem od razu (efekt po 1-2 h przez bezwładność wylewki) i nie zmienia twardych mierzalnych granic; służy do przeglądu i dostrojenia ochrony masy (częstotliwość, czasy) oraz kalibracji odczuwalnej. Zastępuje wcześniejszy puls mieszkańca w regule zaworu"
    - topic: "nazwa projektu"
      decision: "Predykcyjny Regulator Temperatury (robocza)"
    - topic: "persona i skala"
      decision: "najpierw własny dom; kod bez założeń o domu, publiczne wydanie później; skala: kilka instalacji"
    - topic: "uprawnienia"
      decision: "pierwsza wersja bez podziału uprawnień; podział to nice-to-have na przyszłość, implementacja ma go umożliwiać"
    - topic: "pierwsza wersja"
      decision: "podstawa steruje i zbiera dane; AI w kolejnych wersjach"
    - topic: "czas"
      decision: "uruchomienie w HA do 2026-12-05, potem iteracje przez sezon grzewczy; cięcie zakresu ustali roadmapa"
    - topic: "kryterium sukcesu"
      decision: "po 14 dniach: ±0,5 °C przez ≥90% czasu, zero przekroczeń górnej granicy bezpieczeństwa, wektory bez luk dłuższych niż cykl"
    - topic: "własny panel"
      decision: "panel regulatora, choćby w podstawowym zakresie, należy do pierwszej wersji (must-have); zakres podstawowy do ustalenia"
    - topic: "co regulator wystawia do HA"
      decision: "do HA nie wypływa nic, co HA może dać samo, ani wewnętrzne wartości regulatora (prognozy, wirtualne czujniki itp.); są częścią regulatora, widoczne tylko w nim i w jego panelu, jeśli tak zdecyduje"
    - topic: "granica regulator–HA"
      decision: "wejścia regulatora to wyłącznie rzeczywiste encje HA, które coś fizycznie mierzą lub sterują (termometry, higrometry, przełączniki zaworów) oraz encje prognozy pogody; cała reszta (wirtualne czujniki, prognozy, szacunki, zaufanie, głosy) to wewnętrzna logika regulatora i nie wypływa do HA"
    - topic: "sterowanie regulatorem"
      decision: "regulator daje własny interfejs (panel UI/UX i API): użytkownik zmienia nastawy, zgłasza uwagi, wyłącza regulator"
    - topic: "polecenia z automatyzacji HA"
      decision: "tak: regulator wystawia do HA metody (akcje) swojego interfejsu, z których korzystają proste automatyzacje (np. przycisk); impulsy różnymi kanałami, zawsze przez interfejs regulatora"
    - topic: "granice zakresu"
      decision: "tylko grzanie podłogowe; optymalizacja energii i kosztów w późniejszym etapie; harmonogramy nastaw nierozstrzygnięte"
    - topic: "tryb pracy"
      decision: "w wolnych chwilach, bez stałego przydziału czasu"
  frs_drafted: 35
  quality_check_status: warned
---

# Shape notes

> Notatki złożone z decyzji właściciela, które są wiążące. Luki są w pytaniach otwartych. Dokument nie zawiera danych konkretnej instalacji; przykłady są anonimowe.

## Vision & Problem Statement

Ogrzewanie podłogowe ma dużą bezwładność: zawór reaguje po kilku minutach, wylewka nagrzewa się 15–30 minut i oddaje ciepło jeszcze 30–90 minut po zamknięciu przepływu. Prosty termostat z histerezą reaguje na to, co już się stało, więc przy zyskach słonecznych, kominku, gotowaniu czy nagłym ochłodzeniu przegrzewa albo niedogrzewa pomieszczenia, a utrzymanie odczuwalnej temperatury w paśmie ±0,5 °C jest poza jego zasięgiem. Domownik odczuwa to jako zbyt ciepło po słonecznym popołudniu albo zimną podłogę przy poprawnej temperaturze powietrza.

Wgląd: regulator, który sam zbiera dane z własnej pracy, uczy się na nich i przewiduje temperaturę na godzinę do półtorej naprzód, może zawczasu wstrzymać lub zacząć grzanie. Żeby było to bezpieczne od pierwszego dnia, bez historii i bez zaufania do modelu, sterowanie opiera się na prostej podstawie, która działa zawsze, a AI tylko głosuje w granicach zaufania, które zdobywa zmierzonymi wynikami. Regulator trzyma temperaturę odczuwalną (powietrze, wilgotność, podłoga), a nie samą temperaturę powietrza, i działa także bez czujników, których instalacja nie ma, korzystając z wartości wirtualnych.

Nazwa projektu: „Predykcyjny Regulator Temperatury” (nazwa robocza, do potwierdzenia przed wydaniem w HACS).

## User & Persona

- **Persona główna:** administrator domowego Home Assistant z ogrzewaniem podłogowym sterowanym zaworami otwórz/zamknij w strefach, bez integracji z kotłem. Konfiguruje integrację, zatwierdza zmiany parametrów i decyduje o uprawnieniach AI. W pierwszej wersji to właściciel jednej instalacji, na której regulator powstaje.
- **Zakres pierwszej wersji:** najpierw własny dom. Kod od początku nie zawiera założeń o tym domu i ma dać się włączyć na około 90% instalacji Home Assistant, ale publiczne wydanie w HACS i dokumentacja dla obcych instalacji to późniejszy etap. Skala: kilka instalacji.
- **Persona drugoplanowa:** domownik, który nie konfiguruje niczego, ale zgłasza odczucie („za zimno”, „za ciepło”, „zimno w stopy”).

## Access Control

Pierwsza wersja nie rozróżnia uprawnień w interfejsie regulatora. Podział uprawnień (kto zmienia nastawy, a kto konfigurację, parametry i uprawnienia AI) to wymaganie na przyszłość; implementacja ma pozwalać wprowadzić go później bez przebudowy.

Ustalone: zmiany parametrów z przeglądu pracy i nadanie AI uprawnień zatwierdza człowiek. Integracja nie przechowuje poświadczeń do modeli językowych w trybie przeglądu. Poświadczenia opcjonalnego serwera zdalnego są w konfiguracji użytkownika, nigdy w repozytorium.

## Pierwsza wersja i czas

Pierwsza wersja: podstawa steruje domem i zbiera dane. Konfiguracja, krzywe, wejścia wirtualne, podstawa z blokadą i ochroną masy, warstwa wykonawcza, tryb uczenia i zbieranie wektorów, uruchomione na instalacji właściciela zamiast dotychczasowych automatyzacji. Model predykcji, tryb cienia, nadzorca zaufania i uprawnienia AI to kolejne wersje.

Czas: uruchomienie w Home Assistant w ciągu 2 tygodni (do 2026-12-05), potem iteracyjne poprawki na podstawie danych z pracy przez cały sezon grzewczy. Cały zakres pierwszej wersji nie mieści się w 2 tygodniach, więc część trafia do iteracji (pytanie otwarte 11).

## Rama produktu

- Rodzaj produktu: integracja Home Assistant instalowana przez HACS (w schemacie PRD: `other`).
- Skala: kilka instalacji (`target_scale.users: small`). Ruch i wielkość danych: nieokreślone.
- Czas: uruchomienie w HA do 2026-12-05 (`mvp_weeks: 2`, `hard_deadline: 2026-12-05`), potem iteracje przez sezon grzewczy. Praca w wolnych chwilach, bez stałego przydziału czasu (`after_hours_only: true`).

## Success Criteria

### Primary
- Po 14 dniach pracy na instalacji właściciela: w każdej strefie z zaworem temperatura mieści się w ±0,5 °C od nastawy strefy przez co najmniej 90% czasu.
- W tym samym okresie zmierzona temperatura ani razu nie przekracza górnej granicy bezpieczeństwa, a wektory są zapisane bez luk dłuższych niż jeden cykl.

### Secondary
- Mniejsza liczba i stopień uwag domowników w porównywalnych warunkach w kolejnych tygodniach sezonu.
- W kolejnych wersjach: regulator z AI trzyma tolerancję lepiej niż sama podstawa w teście A/B.

### Guardrails
- Blokada zamyka zawór przy przekroczeniu twardych granic lub awarii, niezależnie od głosów.
- Brak taktowania źródła ciepła: minimalne czasy pracy i limit zmian zaworu obowiązują każde źródło decyzji.
- Regulator nie blokuje pracy Home Assistant.
- Dane nie opuszczają domu bez decyzji właściciela.

## User Stories

### US-01: Podstawa grzeje strefę, gdy robi się chłodno
- **Given** strefa z zaworem i czujnikiem temperatury, regulator włączony, zawór zamknięty dłużej niż minimalny czas
- **When** temperatura odczuwalna spada poniżej dolnej granicy histerezy podstawy
- **Then** warstwa wykonawcza otwiera zawór, a wektor zapisuje, że decyzja pochodzi od podstawy

#### Acceptance Criteria
- Zawór nie zmienia stanu częściej, niż pozwalają minimalne czasy pracy i limit zmian.
- Szybki wzrost temperatury wstrzymuje otwarcie wcześniej niż sama histereza (ogólna ostrożność pochodnej).

### US-02: Blokada chroni przed przegrzaniem
- **Given** strefa z otwartym zaworem
- **When** zmierzona temperatura przekracza górną granicę bezpieczeństwa
- **Then** zawór zamyka się niezależnie od głosów, a zdarzenie trafia do archiwum odstępstw

### US-03: Nieświeży czujnik nie zostawia strefy bez kontroli
- **Given** strefa, której czujnik nie raportuje dłużej niż dopuszczalny wiek odczytu
- **When** nadchodzi kolejny cykl
- **Then** regulator przechodzi w zachowanie awaryjne strefy

### US-04: Restart Home Assistant
- **Given** regulator po restarcie Home Assistant
- **When** startuje pierwszy cykl
- **Then** regulator odczytuje stan każdego zaworu przed pierwszą decyzją i nie zostawia zaworu w nieznanym stanie

### US-05: Administrator wyłącza regulator
- **Given** działający regulator
- **When** administrator wyłącza regulator w jego interfejsie
- **Then** regulator przestaje wydawać polecenia zaworom

## Functional Requirements

> Wszystkie wymagania wynikają z decyzji właściciela. `must-have` = pierwsza wersja (podstawa steruje i zbiera dane). `nice-to-have` = kolejne wersje (model, tryb cienia, nadzorca, uprawnienia AI, zdalne obliczenia, przegląd poza HA). Kolejność w ramach pierwszej wersji i cięcie do uruchomienia ustali roadmapa.
>
> Runda kontrargumentów: każde wymaganie pochodzi z decyzji właściciela, które są wiążące, więc nie było ponownie kwestionowane. Sprzeczność między źródłami (puls domownika a blokada) rozstrzygnął właściciel: uwagi nie są głosem w regule zaworu.

### Konfiguracja instalacji
- FR-001: Administrator can opisać instalację wyłącznie konfiguracją: pomieszczenia, strefy, kondygnacje, łączenie pomieszczeń i sąsiedztwo stref, bez zmian w kodzie i bez reinstalacji. Priority: must-have
- FR-002: Administrator can przypisać pomieszczeniu zawory, czujniki, kondygnację i krzywą grzewczą; pomieszczenie może nie mieć zaworu ani czujnika. Priority: must-have
- FR-003: Administrator can ustawić dla każdego kanału zaworu, który stan oznacza zawór otwarty. Priority: must-have
- FR-004: Administrator can ustawić główną nastawę domu i offset strefy z ograniczonego zakresu (domyślnie od −1,0 do +1,0 °C); wartość spoza zakresu jest odrzucana. Priority: must-have
- FR-005: Administrator can ustawić każdy parametr pracy globalnie i dla strefy; parametr ma wartość domyślną i rolę (twarda granica, uczony, hybryda), parametry uczone i hybrydowe mają zakres, a rejestr zapisuje wersję, pochodzenie i maksymalny krok zmiany. Priority: must-have
- FR-006: Administrator can zdefiniować dowolną liczbę krzywych grzewczych i przypisać je do kondygnacji lub pomieszczeń; regulator interpoluje temperaturę czynnika z temperatury zewnętrznej, z określonym zachowaniem poza zakresem punktów i bez temperatury zewnętrznej. Priority: must-have
- FR-007: Administrator can dla każdego wejścia logicznego (podłoga, nasłonecznienie, temperatura zewnętrzna, temperatura czynnika w każdym obiegu) ustawić uporządkowaną listę źródeł i zmienić ją bez zmian w kodzie. Priority: must-have

### Wejścia
- FR-008: Regulator can podawać każde wejście z wartością, jakością, czasem odczytu i rodzajem źródła, biorąc pierwsze źródło z aktualną wartością o wystarczającej jakości; świeżość liczy z czasu raportu, a zmianę źródła zapisuje jako zdarzenie. Priority: must-have
- FR-009: Regulator can liczyć wartości wirtualne: podłogę z historii zaworu i powietrza (na start z niską jakością), nasłonecznienie z położenia słońca i pogody (także w przód) oraz temperaturę zewnętrzną z serwisu pogody. Priority: must-have
- FR-010: Regulator can szacować temperaturę odczuwalną z powietrza, wilgotności i podłogi, ze współczynnikami w rejestrze parametrów kalibrowanymi uwagami domowników. Priority: must-have

### Sterowanie
- FR-011: Podstawa can głosować za otwarciem zaworu na podstawie temperatury odczuwalnej, z histerezą i pochodną temperatury jako ogólną ostrożnością, bez rozpoznawania zjawisk. Priority: must-have
- FR-012: Warstwa wykonawcza can jako jedyna wydawać polecenia zaworom, licząc regułę głosów i pilnując minimalnych czasów pracy oraz limitu zmian dla każdego źródła decyzji. Priority: must-have
- FR-013: Blokada can zamknąć zawór mimo każdego głosu przy przekroczeniu twardych granic lub awarii, korzystając wyłącznie z wartości zmierzonych. Priority: must-have
- FR-014: Regulator can przejść w zachowanie awaryjne przy nieświeżym czujniku lub braku danych, a po restarcie Home Assistant odczytać stan zaworu przed pierwszą decyzją. Priority: must-have
- FR-015: Regulator can wykonywać ochronę masy: okresowy puls po czasie bez przepływu, z rotacją stref, od pierwszego dnia. Priority: must-have
- FR-016: Administrator can wyłączyć i włączyć regulator jedną akcją w jego interfejsie (panel lub metoda dla automatyzacji HA). Priority: must-have
- FR-017: Regulator can w trybie uczenia dokładać do podstawy małe, wolne w skali godzin zmiany nastawy i długości cykli w granicach tolerancji, przerywane przy wyjściu temperatury poza zakres, z niewielkim pobudzaniem także po nadaniu AI uprawnień. Priority: must-have

### Dane
- FR-018: Regulator can zbierać trwałe wektory (mikroklimat, kontekst zewnętrzny, pamięć cieplna i czas, zasilanie, kondygnacje, pochodne i całki, głosy, weta, zaufanie, znacznik ruchu uczącego, wersja parametrów, rodzaj źródła wejść, stan zaworów), liczone tym samym kodem do uczenia i na żywo; brak opcjonalnego wejścia nie zatrzymuje zbierania. Priority: must-have
- FR-019: Regulator can trwale zapisywać archiwum odstępstw (uwaga domownika, wyjście poza tolerancję, duży błąd prognozy, szybka zmiana temperatury, działanie blokady, puls ochrony masy; lista wstępna, do potwierdzenia przy zbieraniu wektorów) z wektorami z okna czasu przed zdarzeniem i po nim. Priority: must-have

### Model i AI
- FR-020: Regulator can uczyć się na własnych wektorach i przewidywać temperaturę stref (powietrze, a podłogę, gdy jest mierzona) w uczonym horyzoncie, z uczonymi czasami nagrzewania i stygnięcia w zakresach, sprzężeniem stref sąsiednich i pętlami bez sterowania jako zaburzeniem; błąd prognozy mierzy na danych spoza uczenia i względem prostej prognozy. Priority: nice-to-have
- FR-021: Regulator can w trybie cienia wyliczać głosy „otwórz” i weta AI, które są tylko zapisywane. Priority: nice-to-have
- FR-022: Nadzorca can liczyć zaufanie od 0 do 1 osobno dla każdego źródła głosu AI (start od 0, spadek natychmiast, powrót wolno z histerezą), dopuszczać głosy AI i ustawiać próg weta nie niżej niż dolna granica tolerancji. Priority: nice-to-have
- FR-023: Administrator can nadawać AI uprawnienia strefa po strefie i porównywać regulator z samą podstawą w testach A/B z zamrożonymi parametrami. Priority: nice-to-have
- FR-024: Regulator can wyuczyć wcześniejszą reakcję na zyski i straty ciepła (słońce, gwałtowny wzrost temperatury, nagłe wychłodzenie, napływ ciepła z niższej kondygnacji), działającą przez głos i weto AI, bez ręcznych reguł i progów. Priority: nice-to-have
- FR-025: Regulator can brać głos AI z listy źródeł w kolejności: LLM zewnętrzny, model lokalny, sama podstawa; przejście między źródłami zapisuje jako zdarzenie. Priority: nice-to-have
- FR-026: Administrator can ustawić uczenie i predykcję jako zdalne, osobno, ze ścieżką awaryjną na model lokalny i samą podstawę. Priority: nice-to-have
- FR-027: Regulator can douczać model, zachowywać jego wersje, przyjmować nową po kontroli jakości z niskim zaufaniem albo przez tryb cienia i wracać do poprzedniej. Priority: nice-to-have
- FR-028: Regulator can zgłaszać administratorowi dojście wartości uczonej do granicy zakresu. Priority: must-have

### Komfort
- FR-029: Domownik can zgłosić uwagę „za zimno” lub „za ciepło” ze stopniem, rodzajem i miejscem; regulator zapisuje stan i swoją reakcję. Uwaga nie otwiera ani nie zamyka zaworu od razu i nigdy nie zmienia twardych, mierzalnych granic: przy bezwładności wylewki efekt ruchu zaworu byłby odczuwalny dopiero po 1–2 h. Uwaga jest sygnałem do przeglądu i dostrojenia utrzymania ciepła w podłodze (częstotliwość otwierania, długości pulsów ochrony masy) oraz kalibruje szacunek temperatury odczuwalnej. Priority: must-have
- FR-030: Regulator can uczyć się odstępu i długości ochrony masy z uwag domowników w skonfigurowanym zakresie; zmiany są widoczne i można je wyzerować. Priority: must-have

### Panel regulatora
- Wejściami regulatora są wyłącznie rzeczywiste encje Home Assistant, które coś fizycznie mierzą lub sterują (termometry, higrometry, przełączniki zaworów), oraz encje prognozy pogody. Wszystko inne regulator liczy sam w sobie.
- Regulator nie wystawia do Home Assistant niczego, co HA może dać samo, ani swoich wartości wewnętrznych (prognozy, wirtualne czujniki, szacunki i podobne). Należą do regulatora i są widoczne tylko w nim oraz w jego panelu, jeśli regulator tak zdecyduje.
- FR-033: Użytkownik can sterować regulatorem przez jego własny interfejs (panel w HA oraz API), już w pierwszej wersji w podstawowym zakresie: zmieniać nastawy, zgłaszać uwagi („za zimno”, „za ciepło”, „zimna podłoga” i inne), wyłączać regulator i oglądać jego stan. Priority: must-have
- FR-034: Automatyzacja HA can wydawać regulatorowi polecenia przez metody (akcje) wystawione przez jego interfejs: ustaw nastawę, zgłoś uwagę, wyłącz lub włącz regulator; impulsy mogą przychodzić różnymi kanałami (np. przycisk na ścianie), ale zawsze przez ten interfejs, a regulator nie wystawia przy tym swoich wartości wewnętrznych. Priority: must-have

- FR-035: Administrator can ograniczyć, kto w interfejsie regulatora zmienia nastawy, a kto konfigurację, parametry i uprawnienia AI; implementacja pierwszej wersji ma pozwalać dodać to bez przebudowy. Priority: nice-to-have

### Przegląd pracy
- FR-031: Administrator can oglądać lokalny raport z miarami pracy i alarmem czasu poza tolerancją, bez modelu i bez wysyłki danych. Priority: must-have
- FR-032: Administrator can na żądanie wygenerować pakiet danych (archiwum odstępstw, uwagi, bez tekstu z domu) dla zewnętrznego narzędzia i wczytać odpowiedź przez bramkę; zmiany zatwierdza człowiek, z wersją i możliwością cofnięcia; zapis cykliczny pakietu jest opcją domyślnie wyłączoną. Priority: nice-to-have

## Business Logic

Zawór strefy jest otwarty wtedy, gdy nie zabrania tego blokada, a za otwarciem głosuje AI z wystarczającym zaufaniem albo prosty głos (podstawa lub ochrona masy) niewstrzymany wetem AI.

- Blokada to wyłącznie twarde granice na wartościach zmierzonych (w tym górna granica bezpieczeństwa) i awaria; stoi ponad każdym głosem. Górna granica tolerancji dotyczy temperatury odczuwalnej, więc nie należy do blokady: zatrzymuje podstawę, ochronę masy i głos AI „otwórz”.
- Uwagi domowników nie są głosem i nie omijają blokady. Są sygnałem uczącym: kalibrują wzór odczuwalnej (powietrze, wilgotność, podłoga), dostrajają odstęp i długość ochrony masy w skonfigurowanych zakresach, są miarą wyniku (liczba i stopień uwag w porównywalnych warunkach, także w testach A/B) i trafiają do archiwum odstępstw z oknem wektorów z kilku godzin przed uwagą i po niej. Uwag będzie mało, a domownicy czują różnie, więc parametry zmieniają się powoli; brak uwagi nie oznacza komfortu.
- Wejścia: temperatura odczuwalna strefy i jej pochodna, główna nastawa i offset, prognoza temperatury w horyzoncie, zaufanie do każdego źródła głosu AI, czas bez przepływu, wartości zmierzone dla twardych granic; uwagi domowników wpływają na parametry, nie na bieżącą decyzję.
- Weto AI działa tylko przy wystarczającym zaufaniu i tylko do progu poniżej nastawy, nie niżej niż dolna granica tolerancji, i wygasa, jeśli AI nie odnowi go w kolejnym cyklu. Pod progiem decyduje podstawa.
- Zaufanie startuje od 0, więc na początku regulator działa jak sama podstawa. Wartości uczone zostają w skonfigurowanych zakresach; rozszerzenie zakresu to decyzja administratora.

## Non-Functional Requirements

- Temperatura odczuwalna strefy z zaworem mieści się w ±0,5 °C od nastawy przez co najmniej 90% czasu w okresie 14 dni.
- Regulator nie pogarsza zauważalnie czasu odpowiedzi Home Assistant (**otwarte:** liczbowy próg).
- Podstawa, blokada i model lokalny działają bez internetu; brak usługi zewnętrznej obniża tylko zaufanie do AI.
- Żadne dane z domu nie opuszczają go bez włączenia przez właściciela; pakiet dla zewnętrznego narzędzia nie zawiera tekstu wpisanego przez domowników.
- Integracja instaluje się przez HACS na typowej instalacji Home Assistant (około 90% instalacji), bez dodatków, kontenerów i kompilacji.
- Restart Home Assistant nie zostawia zaworu w nieznanym stanie.
- Wartości zmierzone, nie szacunki, decydują o twardych granicach.

## Non-Goals

- Brak ręcznych reguł i progów rozpoznających konkretne zjawiska (kominek, słońce, nagłe wychłodzenie, np. wietrzenie); reakcje są wyuczone. Wyjątek: ogólna ostrożność pochodnej w podstawie, która reaguje na szybki wzrost lub spadek temperatury bez rozpoznawania zjawiska.
- Integracja nie uruchamia sama modelu językowego do przeglądu pracy i nie wprowadza zmian automatycznie.
- Brak integracji z kotłem lub pompą ciepła; temperatura czynnika pochodzi z krzywej albo czujnika.
- Brak sterowania pętlami bez zaworu; są dla modelu zaburzeniem.
- Brak przejęcia zaworów przez AI w jednym kroku; AI dostaje uprawnienia stopniowo.
- Regulator nie zawiera założeń o konkretnym domu.
- Brak trybu wyjazdu i obniżeń nastawy przy nieobecności: poza zakresem, właściciel tego nie planuje.
- Tylko grzanie podłogowe: bez chłodzenia podłogą i bez innych odbiorników ciepła (grzejniki, klimatyzacja).
- Optymalizacja energii i kosztów nie jest celem pierwszej wersji: jest istotna, ale należy do późniejszego etapu.

## Open Questions

Decyzje otwarte (nie blokują PRD; architektura albo właściciel, jak przy pytaniu):
1. Rodzaj modelu predykcji w granicach bibliotek dostępnych w HA.
2. Kontrakt zdalnych obliczeń: dane wysyłane poza dom, poświadczenia, ścieżka awaryjna.
3. Ruchy uczące: jak podstawa z zaplanowanymi zmianami zbiera dane w tolerancji ±0,5 °C.
4. Zachowanie awaryjne przy złym czujniku i wspólny punkt awarii podstawy i AI.
5. Polityka usuwania archiwum odstępstw.
6. Progi jakości i świeżości źródeł, reguła przełączania i powrotu, reakcja modelu na zmianę źródła; czy pomiar czynnika może zasilać blokadę.
7. Czy lokalny LLM w integracji wchodzi do listy źródeł głosu AI.
8. Wartości parametrów „do ustalenia”: odstęp cyklu, górna granica bezpieczeństwa, minimalne czasy pracy i limit zmian zaworu, próg i zakres weta, pochodna podstawy, współczynniki odczuwalnej, odstęp i długość ochrony masy.
9. Długość okresów testów A/B i akceptowalny błąd prognozy.
10. Czy 20 min zostaje minimalną długością pulsu ochrony masy, żeby nie taktować źródła ciepła.
11. Zakres uruchomienia do 2026-12-05: które kawałki wchodzą do pierwszego uruchomienia, a które do iteracji w sezonie. Właściciel nie rozstrzygnął; ustali roadmapa.
12. Raporty analiz z danych jednej instalacji w publicznym repozytorium: czy zostają poza gitem. Właściciel.
13. Podstawowy zakres panelu regulatora w pierwszej wersji: co pokazuje i co pozwala zrobić. Właściciel; do ustalenia przed planem panelu.
14. Sposób, w jaki uczenie traktuje polecenia przychodzące przez interfejs z automatyzacji HA względem uwag zgłaszanych przez domowników w panelu. Architektura.
15. Czy reakcja podstawy na szybki spadek temperatury (np. wietrzenie) ma sens przy dużej bezwładności podłogi i kroku czujników 0,3–0,7 °C, ile daje fałszywych reakcji i czy wyłączać ją dla części stref, np. otwartej strefy dziennej. Do sprawdzenia na zebranych danych.
16. Harmonogramy nastaw i obniżenia nocne w samym regulatorze: w zakresie czy poza nim. Właściciel nie rozstrzygnął.

## Parametry pracy (z decyzji, do PRD jako wartości domyślne)

| Parametr | Domyślnie | Rola |
|---|---|---|
| Opóźnienie zaworu | 5 min | twarda granica |
| Czas nagrzewania | zakres 15–30 min | hybryda |
| Czas stygnięcia | zakres 30–90 min | hybryda |
| Horyzont przewidywania | zakres 60–90 min | uczony |
| Tolerancja temperatury odczuwalnej | ±0,5 °C | twarda granica |
| Główna nastawa | 23,5 °C | nastawa |
| Zakres offsetu strefy | od −1,0 do +1,0 °C | twarda granica |
| Minimalna długość pulsu (ochrona przed taktowaniem źródła ciepła) | 20 min | twarda granica — **do potwierdzenia:** wcześniej dotyczyła pulsu domownika, którego już nie ma |
| Okna cech i prognozy | 10 min, 4 h, 2 h | definicja cech |
| Pozostałe | do ustalenia | jak w pytaniu otwartym 8 |

## Przykład konfiguracji (anonimowy)

Dom z parterem i piętrem. Parter: dwie strefy z zaworem i czujnikiem temperatury i wilgotności, z czego jedna to otwarta przestrzeń dzienna; dwa pomieszczenia z pętlami celowo bez sterowania. Piętro: pętle bez zaworów i czujników. Dwa obiegi grzewcze z osobnymi krzywymi. Brak czujnika podłogi, nasłonecznienia, temperatury zewnętrznej i czynnika; wszystkie te wejścia startują jako wirtualne.

## Forward: tech-stack

Stos jest przesądzony i nie podlega wyborowi:
- Integracja Home Assistant w Pythonie, instalowana przez HACS, bez dodatków i kontenerów.
- Lokalnie tylko biblioteki, które Home Assistant sam instaluje z PyPI na podstawie manifestu; bez własnych paczek pod konkretną architekturę. W środowisku HA (Python z musl, bez kompilatora) instalują się numpy, scipy, pandas, highspy i river; nie instalują się m.in. scikit-learn, lightgbm, xgboost, statsmodels, osqp, cvxpy, casadi, onnxruntime, torch.
- Uczenie działa w wątku HA w krótkich porcjach. Kod liczony w procesie HA współdzieli z nim blokadę interpretera: zmierzona przerwa pętli zdarzeń sięgnęła 287 ms w jednym przebiegu.
- Cięższe obliczenia mogą być skonfigurowane jako zdalne (serwer przez VPN), domyślnie wszystko lokalnie, zawsze ze ścieżką awaryjną.
- Zmierzony koszt na Raspberry Pi 4: pełny cykl z modelem fizycznym 19 ms dla 2 stref i 53 ms dla 8 stref, 68 MB pamięci. Solver MILP nie skaluje się (2 strefy średnio 1,4 s, 8 stref do limitu 30 s). Raspberry Pi 4 to dolna granica wydajności.
- Testy działają w kontenerach z obrazem HA, nie bezpośrednio na komputerze dewelopera; przed instalacją produkcyjną test w kontenerze i test manualny w panelu testowego HA.
- Kod i commity po angielsku.

## Forward: technical-roadmap

Materiał do roadmapy, nie gotowy podział. Kolejność i cięcie do uruchomienia (do 2026-12-05) ustali roadmapa.

### Kawałki pracy i zależności

| Kawałek | Zakres | Zależy od |
|---|---|---|
| Szkielet integracji | manifest, config flow, koordynator z pustym cyklem, walidacja HACS i hassfest, kontrakt plikowy pakietu przeglądu, kontrola bibliotek na aarch64, x86 i HA Core | rozstrzygnięcia architektury potrzebne do struktury |
| Konfiguracja instalacji | pomieszczenia, strefy, kondygnacje, łączenie, encje, nastawa, offsety, znaczenie stanu zaworu, rejestr parametrów z rolami, zakresami, wersją i pochodzeniem | szkielet |
| Krzywe grzewcze | N krzywych, przypisanie, interpolacja, zachowanie poza zakresem i bez temperatury zewnętrznej, krzywa wyuczona jako korekta w zakresie | szkielet |
| Podmienialne źródła wejść | wejście logiczne z listą źródeł, jakość, świeżość z czasu raportu, wirtualna podłoga, nasłonecznienie i temperatura zewnętrzna, zdarzenie zmiany źródła | konfiguracja |
| Podstawa i warstwa wykonawcza | termostat na odczuwalnej z histerezą i pochodną, reguła głosów, blokada, minimalne czasy i limit zmian, zachowanie awaryjne, restart, ochrona masy z rotacją, wyłącznik | konfiguracja, źródła wejść |
| Zbieranie wektorów | cechy, pochodne, całki, głosy, weta, zaufanie, wersja parametrów, rodzaj źródeł, archiwum odstępstw, trwałość po restarcie, pomiar kroku raportów czujników | konfiguracja, krzywe, źródła wejść |
| Tryb uczenia | podstawa z zaplanowanymi, wolnymi zmianami w tolerancji, przerwanie poza zakresem | podstawa |
| Uruchomienie na instalacji właściciela | kopia zapasowa i wycofanie, konfiguracja bez zmian w kodzie, świeże dane czujników, wyłączenie dotychczasowych automatyzacji przed pierwszym ruchem zaworu, każda operacja za zgodą właściciela | zbieranie wektorów, tryb uczenia |
| Przygotowanie danych | kontrola jakości, podział bez mieszania czasu, powtarzalność, dane przykładowe do testów | zbieranie wektorów |
| Uczenie algorytmu | powtarzalne uczenie, miary jakości, czas i pamięć na docelowym sprzęcie, praca w porcjach | architektura modelu, przygotowanie danych |
| Model predykcji | uczenie na wektorach z instalacji, błąd poza uczeniem i wobec prostej prognozy | uruchomienie, uczenie |
| Nadzorca zaufania | miary, zaufanie per źródło głosu AI, próg weta | model predykcji |
| Tryb cienia | głosy i weta AI tylko zapisywane, raport trafności | model predykcji |
| Uprawnienia AI i testy A/B | strefa po strefie, wobec samej podstawy, parametry zamrożone | tryb cienia, nadzorca |
| Wyuczone reakcje na zaburzenia | słońce, gwałtowny wzrost, nagłe wychłodzenie, prewencja wyższych kondygnacji | uprawnienia AI (prewencja: także reakcja na gwałtowny wzrost) |
| Uwagi domowników | stopień, rodzaj, miejsce, zapis stanu, kalibracja odczuwalnej | konfiguracja, zbieranie wektorów (pierwsza wersja: uwagi są sygnałem uczącym) |
| Ochrona masy z uczonymi parametrami | odstęp i długość z uwag, widoczne i resetowalne | uwagi domowników |
| Douczanie i wydanie | cykliczne douczanie, wersje modelu, wydanie HACS | uprawnienia AI |
| Przegląd lokalny | raport, alarm czasu poza tolerancją, liczba fałszywych alarmów | zbieranie wektorów |
| Przegląd poza HA | pakiet na żądanie, bramka, zatwierdza człowiek | przegląd lokalny |
| Obliczenia zdalne | wybór lokalne/zdalne, ścieżka awaryjna, symulacja awarii serwera | architektura, uczenie |
| Spike: lokalny LLM jako źródło głosu AI | wykonalność, pamięć, czas odpowiedzi, dystrybucja | — |

### Praca pomostowa poza produktem

- **Cykliczne zbieranie danych z dotychczasowych automatyzacji ogrzewania** (prośba właściciela): regularnie, zanim recorder HA usunie dane (dziś ok. 10 dni), zbierać historię temperatur, wilgotności, stanów zaworów, nastaw, pogody i kontekstu pracy obecnego sterowania, powtarzać analizę na nowych danych i łączyć okresy. Cel: dokładniejsze parametry startowe regulatora (bezwładność, czasy nagrzewania i stygnięcia) zanim regulator zbierze własne wektory. To narzędzie projektu, nie funkcja integracji; dane i raporty dotyczą jednej instalacji, więc nie trafiają do publicznej części repozytorium.
- Wykrywanie niedostępności urządzeń Zigbee ogrzewania z powiadomieniem: praca po stronie instalacji, z której regulator korzysta przy zachowaniu awaryjnym.

### Rozstrzygnięcia architektury do zrobienia w zmianach

Kontrakt warstw, podział na komponenty, kontrakt zdalnych obliczeń, rodzaj modelu, ruchy uczące, bezpieczeństwo (zły czujnik, restart, awaria Zigbee, krótkie cykle, wyłączenie), magazyn wektorów i trwałość modelu, długość okresów A/B, wymagania jakości (błąd prognozy, miary zaufania, czas cyklu, limity zaworów), strategia testów, kontrakt plikowy przeglądu, kontrakt LLM jako głosu AI, progi jakości źródeł, kontrakt rejestru parametrów.

### Zamknięte bez realizacji

| Zadanie | Powód |
|---|---|
| Naprawa dotychczasowego sterowania zaworami | Zaworami rusza sam regulator; starych automatyzacji się nie naprawia (utrzymywane tylko do uruchomienia regulatora) |
| Długa historia w HA do uczenia | Wektory zbiera sam regulator; historia HA nie pokazuje reakcji stref na zawór |
| Osobna kampania identyfikacyjna cykli zaworu | Ruchy zaworu daje tryb uczenia; ocena danych przechodzi do modelu predykcji |

### Zamknięte z wynikiem (tło)

Mapa instalacji, analiza zasady regulatora, test Raspberry Pi i bibliotek, spike doradcy AI, research czujników podłogi i czynnika, konfiguracja narzędzi w repo. Wyniki zostają poza repozytorium jako materiał tła; ich decyzje są wpisane treścią w tym dokumencie.

## Quality cross-check

| Element | Stan |
|---|---|
| Access Control | jest: pierwsza wersja bez podziału uprawnień, podział jako wymaganie na przyszłość |
| Business Logic | jest: jedno zdanie reguły zaworu |
| Notatki z checkpointem | są |
| Czas a zakres | **luka:** termin uruchomienia 2026-12-05, ale zakres pierwszej wersji go przekracza; bez cięcia zakresu (pytanie otwarte 11) PRD ma termin, ale nie mówi, co w nim wchodzi. Ustali roadmapa |
| Non-Goals | są |

Właściciel przyjął notatki z tą luką 2026-11-21.
