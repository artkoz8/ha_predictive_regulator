---
project: "Predykcyjny Regulator Temperatury"
version: 1
status: draft
created: 2026-11-21
context_type: greenfield
product_type: other  # integracja Home Assistant instalowana przez HACS
target_scale:
  users: small  # kilka instalacji
  qps: null  # TODO: target_scale.qps — see Open Questions
  data_volume: null  # TODO: target_scale.data_volume — see Open Questions
timeline_budget:
  mvp_weeks: 2
  hard_deadline: 2026-12-05
  after_hours_only: true
---

# Predykcyjny Regulator Temperatury — PRD

> Dokument złożony z decyzji właściciela, które są wiążące. Luki są w pytaniach otwartych. Dokument nie zawiera danych konkretnej instalacji.

## Vision & Problem Statement

Ogrzewanie podłogowe ma dużą bezwładność: zawór reaguje po kilku minutach, wylewka nagrzewa się 15–30 minut i oddaje ciepło jeszcze 30–90 minut po zamknięciu przepływu. Prosty termostat z histerezą reaguje na to, co już się stało, więc przy zyskach słonecznych, kominku, gotowaniu czy nagłym ochłodzeniu przegrzewa albo niedogrzewa pomieszczenia, a utrzymanie odczuwalnej temperatury w paśmie ±0,5 °C jest poza jego zasięgiem. Domownik odczuwa to jako zbyt ciepło po słonecznym popołudniu albo zimną podłogę przy poprawnej temperaturze powietrza.

Wgląd: regulator, który sam zbiera dane z własnej pracy, uczy się na nich i przewiduje temperaturę na godzinę do półtorej naprzód, może zawczasu wstrzymać lub zacząć grzanie. Żeby było to bezpieczne od pierwszego dnia, bez historii i bez zaufania do modelu, sterowanie opiera się na prostej podstawie, która działa zawsze, a AI tylko głosuje w granicach zaufania, które zdobywa zmierzonymi wynikami. Regulator trzyma temperaturę odczuwalną (powietrze, wilgotność, podłoga), a nie samą temperaturę powietrza, i działa także bez czujników, których instalacja nie ma, korzystając z wartości wirtualnych.

## User & Persona

**Persona główna:** administrator domowego Home Assistant z ogrzewaniem podłogowym sterowanym zaworami otwórz/zamknij w strefach, bez integracji z kotłem. Konfiguruje integrację, zatwierdza zmiany parametrów i decyduje o uprawnieniach AI. W pierwszej wersji to właściciel jednej instalacji, na której regulator powstaje.

**Zakres pierwszej wersji:** najpierw własny dom. Kod od początku nie zawiera założeń o tym domu i ma dać się włączyć na około 90% instalacji Home Assistant, ale publiczne wydanie w HACS i dokumentacja dla obcych instalacji to późniejszy etap. Skala: kilka instalacji.

### Secondary persona

Domownik, który nie konfiguruje niczego, ale zgłasza odczucie („za zimno”, „za ciepło”, „zimno w stopy”).

## Success Criteria

### Primary
- Po 14 dniach pracy na instalacji właściciela: w każdej strefie z zaworem temperatura mieści się w ±0,5 °C od nastawy przez co najmniej 90% czasu.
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

Pierwsza wersja: podstawa steruje domem i zbiera dane. Konfiguracja, krzywe, wejścia wirtualne, podstawa z blokadą i ochroną masy, warstwa wykonawcza, tryb uczenia i zbieranie wektorów, uruchomione na instalacji właściciela zamiast dotychczasowych automatyzacji. Model predykcji, tryb cienia, nadzorca zaufania i uprawnienia AI to kolejne wersje.

### Model instalacji

Konfiguracja opisuje instalację tym modelem; kod nie zna innych bytów ani założeń o konkretnym domu.

- **Obieg grzewczy** ma własną krzywą grzewczą sterowaną pogodowo.
- **Strefa** to jedna wspólna kubatura: grupa pomieszczeń otwartych na siebie, bez fizycznych przegród. Strefa należy do dokładnie jednego obiegu i jest jednostką decyzji regulatora. Zamknięte pomieszczenie jest strefą z jednego pomieszczenia. Strefa bez przełącznika zaworu jest niesterowana; może mieć czujniki temperatury.
- **Pomieszczenie** należy do dokładnie jednej strefy i do dokładnie jednego obiegu, tego samego co jego strefa. Pomieszczenia jednej strefy z różnych obiegów to błąd instalacji, który konfiguracja odrzuca. Pomieszczenie jest własnym bytem regulatora, nie obszarem Home Assistant; obieg pomieszczenia wynika z jego strefy.
- **Pętla z zaworem** to fizyczna pętla z elektrozaworem, który steruje tylko nią; należy do jednego pomieszczenia i jednego obiegu. Pętli bez sterowania regulator nie zna. Pętli się nie konfiguruje: zostaje pojęciem fizycznym, a w konfiguracji reprezentuje ją przełącznik zaworu przypisany jej pomieszczeniu.
- **Urządzenie regulatora** to przełącznik zaworu, czujnik temperatury, czujnik wilgotności albo czujnik nasłonecznienia (W/m²). Każde wskazuje dokładnie jedną rzeczywistą encję Home Assistant, a jedna encja jest najwyżej jednym urządzeniem. Pomieszczenia odwołują się do urządzeń regulatora, nie do encji, więc zmiana encji w Home Assistant wymaga poprawienia tylko jednego urządzenia.
- **Przełącznik zaworu** to kanał w HA; może zasilać kilka elektrozaworów i kilka pomieszczeń, ale tylko jednej strefy. Wszystkie przełączniki strefy regulator traktuje jak jeden. Gdy strefa pomieszczenia zostanie usunięta, jego przełącznik jest wolny i może go wziąć pomieszczenie innej strefy.
- **Czujnik** (temperatury, wilgotności albo nasłonecznienia) ma jedną rolę: należy albo do jednego pomieszczenia, albo do list źródeł jednej wielkości (FR-007). Może stać na listach kilku stref albo obiegów tej samej wielkości. Pomieszczenie nie przyjmuje czujnika nasłonecznienia. Przełączniki i czujniki strefy to suma urządzeń jej pomieszczeń. **Czujniki temperatury** strefy regulator łączy statystycznie (średnia albo mediana) w jedną temperaturę strefy.
- **Sprzężenie cieplne** to wzajemny wpływ stref oddzielonych przegrodą, np. przez nieszczelne drzwi albo otwartą klatkę schodową. Regulator traktuje je jak zyski i straty ciepła, tak jak pogodę, nasłonecznienie i kominek. Konfiguracja zapisuje sprzężenia jako listę par dwóch różnych stref, bez kierunku i bez powtórzeń; jedna strefa może być sprzężona z wieloma. Zapis pary zostawia miejsce na osobną siłę wpływu w każdą stronę.
- **Nastawa główna** to cel, do którego dąży cały system; zmienia ją tylko administrator. **Temperatura sterowana** to droga do celu: przesuwają ją tryb uczenia i korekta odczucia z uwag domowników, nigdy nastawę.
- **Offset** to twarda granica korekty odczucia: o ile uwaga domownika może przesunąć temperaturę sterowaną względem nastawy (np. przy 23,5 °C odczuwane 22,5 albo 24,5 °C).

### Konfiguracja instalacji
- FR-001: Administrator can opisać instalację wyłącznie konfiguracją według modelu instalacji: obiegi grzewcze, strefy, pomieszczenia i sprzężenie cieplne między strefami, bez zmian w kodzie i bez reinstalacji. Priority: must-have
- FR-002: Administrator can przypisać pomieszczenie do strefy, strefę do obiegu, a pomieszczeniom strefy przełączniki zaworów oraz czujniki temperatury i wilgotności; przełącznik może zasilać kilka pomieszczeń tej samej strefy, a czujnik należy najwyżej do jednego pomieszczenia; strefa może nie mieć przełącznika ani czujnika. Priority: must-have
- FR-003: Administrator can ustawić dla każdego kanału zaworu, który stan oznacza zawór otwarty. Priority: must-have
- FR-004: Administrator can ustawić główną nastawę domu (domyślnie 23,5 °C, zakres od 18,0 do 26,0 °C, krok 0,1 °C) i offset, czyli granicę korekty odczucia (domyślnie od −1,0 do +1,0 °C; dolna granica od −1,5 do 0, górna od 0 do +1,5 °C, krok 0,1 °C); wartość spoza zakresu jest odrzucana. Offset jest parametrem pracy (FR-005), więc ustawia się go dla domu i osobno dla strefy. Nastawę zmienia tylko administrator: w ustawieniach regulatora albo akcją „ustaw nastawę”, która przyjmuje wyłącznie wywołanie użytkownika-administratora. Priority: must-have
- FR-005: Administrator can ustawić każdy parametr pracy globalnie i dla strefy; parametr ma wartość domyślną i rolę (twarda granica, uczony, hybryda), parametry uczone i hybrydowe mają zakres, a rejestr zapisuje wersję, pochodzenie i maksymalny krok zmiany. Tylko dla domu ustawia się odstęp cyklu, bo regulator ma jeden cykl, a także limit ciszy czujnika i progi jakości źródeł (FR-008). Zapis jest odrzucany, gdy wartości się wykluczają: granica bezpieczeństwa nie jest wyższa niż nastawa główna, ochrona masy trwa krócej niż minimalny puls albo próg weta jest większy niż tolerancja. Dotyczy to też zmiany nastawy. Priority: must-have
- FR-006: Administrator can zdefiniować krzywą grzewczą każdego obiegu grzewczego; regulator interpoluje temperaturę czynnika z temperatury zewnętrznej, z określonym zachowaniem poza zakresem punktów i bez temperatury zewnętrznej. Priority: must-have
- FR-007: Administrator can dla każdego wejścia logicznego ustawić uporządkowaną listę źródeł i zmienić ją bez zmian w kodzie. Wejścia to temperatura podłogi w każdej strefie, temperatura czynnika w każdym obiegu oraz jedno nasłonecznienie i jedna temperatura zewnętrzna dla domu. Priority: must-have

### Parametry pracy (wartości domyślne)

Każdy parametr ustawia się dla domu i osobno dla strefy (FR-005). Wyjątkiem są odstęp cyklu, limit ciszy czujnika i progi jakości źródeł, które ustawia się tylko dla domu. Dla twardej granicy zakres to przedział, z którego administrator wybiera wartość. Dla parametru uczonego i hybrydy to domyślny zakres, w którym regulator dostraja wartość, a administrator może go zmienić.

„Tymczasowo” znaczy, że właściciel przyjął wartość na start prac 2026-12-23, a przed pierwszym ruchem prawdziwego zaworu trzeba ją potwierdzić. Żadnej z nich nie sprawdzono na prawdziwym domu.

| Parametr | Domyślnie | Zakres | Rola | Status |
|---|---|---|---|---|
| Opóźnienie zaworu | 5 min | 0–15 min | twarda granica | wartość ustalona, przedział tymczasowo |
| Czas nagrzewania | 20 min | 15–30 min | hybryda | zakres ustalony, wartość początkowa tymczasowo |
| Czas stygnięcia | 60 min | 30–90 min | hybryda | zakres ustalony, wartość początkowa tymczasowo |
| Horyzont przewidywania | 75 min | 60–90 min | uczony | zakres ustalony, wartość początkowa tymczasowo |
| Tolerancja temperatury odczuwalnej | ±0,5 °C | 0,1–1,0 °C | twarda granica | wartość ustalona, przedział tymczasowo |
| Główna nastawa | 23,5 °C | 18,0–26,0 °C | nastawa, poza rejestrem parametrów | ustalone |
| Offset (granica korekty odczucia) | od −1,0 do +1,0 °C | dolna granica od −1,5 do 0, górna od 0 do +1,5 °C | twarda granica | ustalone |
| Minimalna długość pulsu (ochrona przed taktowaniem źródła ciepła) | 20 min | 5–60 min | twarda granica | do potwierdzenia, pytanie otwarte 10 |
| Odstęp cyklu, tylko dla domu | 5 min | 1–15 min | twarda granica | tymczasowo |
| Limit ciszy czujnika, tylko dla domu | 120 min | 15–2880 min | twarda granica | ustalone |
| Próg jakości źródeł temperatury podłogi (0 wyłącza), tylko dla domu | 0 | 0–1 | twarda granica | ustalone |
| Próg jakości źródeł temperatury czynnika (0 wyłącza), tylko dla domu | 0 | 0–1 | twarda granica | ustalone |
| Próg jakości źródeł nasłonecznienia (0 wyłącza), tylko dla domu | 0 | 0–1 | twarda granica | ustalone |
| Próg jakości źródeł temperatury zewnętrznej (0 wyłącza), tylko dla domu | 0 | 0–1 | twarda granica | ustalone |
| Górna granica bezpieczeństwa (temperatura zmierzona) | 26,5 °C | 20,0–30,0 °C | twarda granica | tymczasowo |
| Minimalny czas otwarcia zaworu | 20 min | 5–60 min | twarda granica | tymczasowo |
| Minimalny czas zamknięcia zaworu | 20 min | 5–60 min | twarda granica | tymczasowo |
| Limit zmian zaworu | 2 na godzinę | 1–6 na godzinę | twarda granica | tymczasowo |
| Histereza podstawy | 0,15 °C | 0,05–0,40 °C | hybryda | tymczasowo |
| Wyprzedzenie podstawy, czyli o ile minut naprzód przedłuża ona bieżący trend temperatury (0 wyłącza) | 20 min | 0–90 min | hybryda | tymczasowo |
| Wpływ wilgotności na temperaturę odczuwalną, na punkt procentowy | 0,03 °C | 0–0,06 °C | hybryda | tymczasowo |
| Wilgotność odniesienia | 45% | 30–60% | twarda granica | tymczasowo |
| Udział podłogi w temperaturze odczuwalnej | 0,15 | 0–0,50 | hybryda | tymczasowo |
| Odstęp ochrony masy | 3 h | 1,5–6 h | hybryda | tymczasowo |
| Długość ochrony masy | 20 min | 20–30 min | hybryda | tymczasowo |
| Próg weta poniżej nastawy (0 wyłącza) | 0 °C | 0–0,5 °C | hybryda | tymczasowo |
| Okna cech i prognozy | 10 min, 4 h, 2 h | bez zakresu | definicja cech, poza rejestrem parametrów | ustalone |

Granice skrajne, do których administrator może rozszerzyć zakres (tymczasowo):

| Parametr | Granice skrajne |
|---|---|
| Czas nagrzewania | 5–120 min |
| Czas stygnięcia | 10–240 min |
| Horyzont przewidywania | 30–180 min |
| Histereza podstawy | 0,05–1,0 °C |
| Wyprzedzenie podstawy | 0–180 min |
| Wpływ wilgotności | 0–0,10 °C |
| Udział podłogi | 0–0,80 |
| Odstęp ochrony masy | 0,5–24 h |
| Długość ochrony masy | 5–60 min |
| Próg weta | 0–1,0 °C |

### Wejścia
- FR-008: Regulator can podawać każde wejście z wartością, jakością, czasem odczytu i rodzajem źródła, biorąc pierwsze źródło z aktualną wartością o wystarczającej jakości. Wartość czujnika jest aktualna, gdy od ostatniego odczytu z jego własnego urządzenia nie minęło więcej niż limit ciszy (domyślnie 2 godziny, ustawialny). Czas tego ostatniego odczytu jest czasem odczytu wartości. Czujnik, który nie podaje poprawnej liczby, odpada od razu. Do lepszego źródła regulator wraca od razu, w najbliższym cyklu. Próg jakości jest domyślnie wyłączony. Gdy żadne źródło się nie nadaje, wejście mówi „brak wartości” i nie podaje starej liczby. Zmianę źródła regulator zapisuje jako zdarzenie. Priority: must-have
- FR-009: Regulator can liczyć wartości wirtualne: podłogę z historii zaworu i powietrza (na start z niską jakością), nasłonecznienie z położenia słońca i pogody (także w przód) oraz temperaturę zewnętrzną z serwisu pogody. Priority: must-have
- FR-010: Regulator can szacować temperaturę odczuwalną z powietrza, wilgotności i podłogi, ze współczynnikami w rejestrze parametrów kalibrowanymi uwagami domowników. Priority: must-have
- FR-037: Administrator can zobaczyć w Naprawach Home Assistant zgłoszenie z nazwą czujnika, który milczy albo nie podaje poprawnej liczby dłużej niż limit ciszy. Czujnik, którego encja zniknęła z Home Assistant albo jest wyłączona, ma zgłoszenie już w najbliższym cyklu. Zgłoszenie zostaje do poprawnego, świeżego odczytu. Dotyczy wszystkich czujników regulatora, także rezerwowych na listach, czujników stref i nieużywanych. Priority: must-have
- FR-038: Administrator can zobaczyć w Naprawach Home Assistant zgłoszenie o czujniku regulatora z baterią poniżej 5%. Próg jest stały, a dokładnie 5% nie daje zgłoszenia. Gdy urządzenie nie podaje procentów, zgłoszenie daje stan „bateria słaba”. Zgłoszenie znika, gdy wszystkie włączone encje baterii czujnika mają odczyt, a najniższy poziom wynosi co najmniej 20%. Gdy czujnik nie ma encji z procentami, zgłoszenie znika, gdy każda encja baterii podaje stan „w porządku”. Zgłoszenie znika też, gdy czujnik nie ma już włączonej encji baterii. Chwilowy brak odczytu baterii nie tworzy i nie usuwa zgłoszenia. Słaba bateria nie wyłącza czujnika. Dotyczy wszystkich czujników regulatora. Priority: must-have

### Sterowanie
- FR-011: Podstawa can głosować za otwarciem zaworu na podstawie temperatury odczuwalnej, z histerezą i pochodną temperatury jako ogólną ostrożnością, bez rozpoznawania zjawisk. Priority: must-have
- FR-012: Warstwa wykonawcza can jako jedyna wydawać polecenia zaworom, licząc regułę głosów i pilnując minimalnych czasów pracy oraz limitu zmian dla każdego źródła decyzji. Priority: must-have
- FR-013: Blokada can zamknąć zawór mimo każdego głosu przy przekroczeniu twardych granic lub awarii, korzystając wyłącznie z wartości zmierzonych. Jedną z granic jest temperatura czynnika: zmierzona temperatura wody w obiegu powyżej swojej granicy zamyka zawory stref tego obiegu. Wartość tej granicy jest do ustalenia przy budowie blokady. Priority: must-have
- FR-014: Regulator can przejść w zachowanie awaryjne przy nieświeżym czujniku lub braku danych, a po restarcie Home Assistant odczytać stan zaworu przed pierwszą decyzją. Priority: must-have
- FR-015: Regulator can wykonywać ochronę masy: okresowy puls po czasie bez przepływu, z rotacją stref, od pierwszego dnia. Priority: must-have
- FR-016: Administrator can wyłączyć i włączyć regulator jedną akcją w jego interfejsie (panel lub metoda dla automatyzacji HA). Priority: must-have
- FR-017: Regulator can w trybie uczenia dokładać do podstawy małe, wolne w skali godzin zmiany temperatury sterowanej (nigdy nastawy) i długości cykli w granicach tolerancji, przerywane przy wyjściu temperatury poza zakres, z niewielkim pobudzaniem także po nadaniu AI uprawnień. Priority: must-have

### Dane
- FR-018: Regulator can zbierać trwałe wektory (mikroklimat, kontekst zewnętrzny, pamięć cieplna i czas, zasilanie, pochodne i całki, głosy, weta, zaufanie, znacznik ruchu uczącego, wersja parametrów, rodzaj źródła wejść, stan zaworów), liczone tym samym kodem do uczenia i na żywo; brak opcjonalnego wejścia nie zatrzymuje zbierania. Priority: must-have
- FR-019: Regulator can trwale zapisywać archiwum odstępstw (uwaga domownika, wyjście poza tolerancję, duży błąd prognozy, szybka zmiana temperatury, działanie blokady, puls ochrony masy; lista wstępna, do potwierdzenia przy zbieraniu wektorów) z wektorami z okna czasu przed zdarzeniem i po nim. Priority: must-have

### Model i AI
- FR-020: Regulator can uczyć się na własnych wektorach i przewidywać temperaturę stref (powietrze, a podłogę, gdy jest mierzona) w uczonym horyzoncie, z uczonymi czasami nagrzewania i stygnięcia w zakresach, sprzężeniem stref sąsiednich i pętlami bez sterowania jako zaburzeniem; błąd prognozy mierzy na danych spoza uczenia i względem prostej prognozy. Priority: nice-to-have
- FR-021: Regulator can w trybie cienia wyliczać głosy „otwórz” i weta AI, które są tylko zapisywane. Priority: nice-to-have
- FR-022: Nadzorca can liczyć zaufanie od 0 do 1 osobno dla każdego źródła głosu AI (start od 0, spadek natychmiast, powrót wolno z histerezą), dopuszczać głosy AI i ustawiać próg weta nie niżej niż dolna granica tolerancji. Priority: nice-to-have
- FR-023: Administrator can nadawać AI uprawnienia strefa po strefie i porównywać regulator z samą podstawą w testach A/B z zamrożonymi parametrami. Priority: nice-to-have
- FR-024: Regulator can wyuczyć wcześniejszą reakcję na zyski i straty ciepła (słońce, gwałtowny wzrost temperatury, nagłe wychłodzenie, napływ ciepła ze stref sprzężonych), działającą przez głos i weto AI, bez ręcznych reguł i progów. Priority: nice-to-have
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
- FR-033: Użytkownik can sterować regulatorem przez jego własny interfejs (panel w HA oraz API), już w pierwszej wersji w podstawowym zakresie: sterować temperaturą odczuwalną przez uwagi („za zimno”, „za ciepło”, „zimna podłoga” i inne), wyłączać regulator i oglądać jego stan. Nastawy głównej użytkownik nie zmienia. Priority: must-have
- FR-034: Automatyzacja HA can wydawać regulatorowi polecenia przez metody (akcje) wystawione przez jego interfejs: zgłoś uwagę, wyłącz lub włącz regulator; impulsy mogą przychodzić różnymi kanałami (np. przycisk na ścianie), ale zawsze przez ten interfejs, a regulator nie wystawia przy tym swoich wartości wewnętrznych. Nastawy głównej automatyzacja nie zmienia: akcja „ustaw nastawę” odrzuca wywołanie z automatyzacji. Priority: must-have
- FR-035: Administrator can ograniczyć, kto w interfejsie regulatora zgłasza uwagi i wyłącza regulator, a kto zmienia konfigurację, parametry i uprawnienia AI; implementacja pierwszej wersji ma pozwalać dodać to bez przebudowy. Priority: nice-to-have

# TODO: podstawowy zakres panelu w pierwszej wersji — see Open Questions

### Przegląd pracy
- FR-031: Administrator can oglądać lokalny raport z miarami pracy i alarmem czasu poza tolerancją, bez modelu i bez wysyłki danych. Priority: must-have
- FR-032: Administrator can na żądanie wygenerować pakiet danych (archiwum odstępstw, uwagi, bez tekstu z domu) dla zewnętrznego narzędzia i wczytać odpowiedź przez bramkę; zmiany zatwierdza człowiek, z wersją i możliwością cofnięcia; zapis cykliczny pakietu jest opcją domyślnie wyłączoną. Priority: nice-to-have
- FR-036: Regulator can mierzyć i trwale zapisywać czasy własnego działania (pełny cykl, porcje uczenia, inne działania regulatora) oraz opóźnienie pętli zdarzeń Home Assistant podczas cyklu i uczenia; administrator ogląda je w lokalnym raporcie i w panelu regulatora, bez wystawiania ich jako encje i bez wysyłki danych. Priority: must-have

## Non-Functional Requirements

- Temperatura odczuwalna strefy z zaworem mieści się w ±0,5 °C od nastawy przez co najmniej 90% czasu w okresie 14 dni.
- Regulator nie pogarsza zauważalnie czasu odpowiedzi Home Assistant.
- Podstawa, blokada i model lokalny działają bez internetu; brak usługi zewnętrznej obniża tylko zaufanie do AI.
- Żadne dane z domu nie opuszczają go bez włączenia przez właściciela; pakiet dla zewnętrznego narzędzia nie zawiera tekstu wpisanego przez domowników.
- Integracja instaluje się przez HACS na typowej instalacji Home Assistant (około 90% instalacji), bez dodatków, kontenerów i kompilacji.
- Restart Home Assistant nie zostawia zaworu w nieznanym stanie.
- Wartości zmierzone, nie szacunki, decydują o twardych granicach.

# TODO: liczbowy próg czasu odpowiedzi Home Assistant — see Open Questions

## Business Logic

Zawór strefy jest otwarty wtedy, gdy nie zabrania tego blokada, a za otwarciem głosuje AI z wystarczającym zaufaniem albo prosty głos (podstawa lub ochrona masy) niewstrzymany wetem AI.

- Blokada to wyłącznie twarde granice na wartościach zmierzonych (w tym górna granica bezpieczeństwa) i awaria; stoi ponad każdym głosem. Należy do niej granica temperatury czynnika: zmierzona temperatura wody w obiegu powyżej tej granicy zamyka zawory stref tego obiegu. Wartość granicy jest do ustalenia przy budowie blokady. Górna granica tolerancji dotyczy temperatury odczuwalnej, więc nie należy do blokady: zatrzymuje podstawę, ochronę masy i głos AI „otwórz”.
- Uwagi domowników nie są głosem i nie omijają blokady. Są sygnałem uczącym: kalibrują wzór odczuwalnej (powietrze, wilgotność, podłoga), dostrajają odstęp i długość ochrony masy w skonfigurowanych zakresach, są miarą wyniku (liczba i stopień uwag w porównywalnych warunkach, także w testach A/B) i trafiają do archiwum odstępstw z oknem wektorów z kilku godzin przed uwagą i po niej. Uwag będzie mało, a domownicy czują różnie, więc parametry zmieniają się powoli; brak uwagi nie oznacza komfortu.
- Korekta odczucia z uwag domowników przesuwa temperaturę sterowaną strefy najwyżej o offset; nastawy głównej nie zmienia.
- Wejścia: temperatura odczuwalna strefy i jej pochodna, główna nastawa, temperatura sterowana, prognoza temperatury w horyzoncie, zaufanie do każdego źródła głosu AI, czas bez przepływu, wartości zmierzone dla twardych granic; uwagi domowników wpływają na parametry, nie na bieżącą decyzję.
- Weto AI działa tylko przy wystarczającym zaufaniu i tylko do progu poniżej nastawy, nie niżej niż dolna granica tolerancji, i wygasa, jeśli AI nie odnowi go w kolejnym cyklu. Pod progiem decyduje podstawa.
- Zaufanie startuje od 0, więc na początku regulator działa jak sama podstawa. Wartości uczone zostają w skonfigurowanych zakresach; rozszerzenie zakresu to decyzja administratora, najwyżej do granic skrajnych z sekcji „Parametry pracy”.

## Access Control

Pierwsza wersja nie rozróżnia uprawnień w interfejsie regulatora, z jednym wyjątkiem: nastawę główną zmienia tylko administrator. Zmienia ją w ustawieniach regulatora albo akcją „ustaw nastawę”. O wyniku akcji decyduje użytkownik w wywołaniu: administrator przechodzi, także gdy woła akcję przyciskiem na pulpicie albo skryptem, który sam uruchomił. Akcja odrzuca wywołanie bez użytkownika (automatyzacja, także uruchomiona ręcznie, i skrypt uruchomiony z automatyzacji) oraz wywołanie użytkownika, który nie jest administratorem. Akcja odrzuca też konto systemowe Home Assistant (na przykład chmury albo Supervisora), choć ma ono prawa administratora. Dalszy podział uprawnień (kto zgłasza uwagi i wyłącza regulator, a kto zmienia konfigurację, parametry i uprawnienia AI) to wymaganie na przyszłość; implementacja ma pozwalać wprowadzić go później bez przebudowy.

Ustalone: zmiany parametrów z przeglądu pracy i nadanie AI uprawnień zatwierdza człowiek. Integracja nie przechowuje poświadczeń do modeli językowych w trybie przeglądu. Poświadczenia opcjonalnego serwera zdalnego są w konfiguracji użytkownika, nigdy w repozytorium.

## Non-Goals

- Brak ręcznych reguł i progów rozpoznających konkretne zjawiska (kominek, słońce, nagłe wychłodzenie, np. wietrzenie); reakcje są wyuczone. Wyjątek: ogólna ostrożność pochodnej w podstawie, która reaguje na szybki wzrost lub spadek temperatury bez rozpoznawania zjawiska.
- Integracja nie uruchamia sama modelu językowego do przeglądu pracy i nie wprowadza zmian automatycznie.
- Brak integracji z kotłem lub pompą ciepła; temperatura czynnika pochodzi z krzywej albo czujnika.
- Brak sterowania pętlami bez zaworu; regulator ich nie zna, a ich wpływ widzi jako zaburzenie.
- Brak przejęcia zaworów przez AI w jednym kroku; AI dostaje uprawnienia stopniowo.
- Regulator nie zawiera założeń o konkretnym domu.
- Brak trybu wyjazdu i obniżeń nastawy przy nieobecności: poza zakresem, właściciel tego nie planuje.
- Tylko grzanie podłogowe: bez chłodzenia podłogą i bez innych odbiorników ciepła (grzejniki, klimatyzacja).
- Optymalizacja energii i kosztów nie jest celem pierwszej wersji: jest istotna, ale należy do późniejszego etapu.
- Pierwsza wersja nie zawiera AI: model predykcji, tryb cienia, nadzorca zaufania i uprawnienia AI (wymagania `nice-to-have`) to kolejne wersje; w pierwszej podstawa steruje i zbiera dane.
- Publiczne wydanie w HACS i dokumentacja dla obcych instalacji nie należą do pierwszej wersji: najpierw własny dom.

## Open Questions

Decyzje otwarte (nie blokują PRD; architektura albo właściciel, jak przy pytaniu):

1. **Rodzaj modelu predykcji** w granicach bibliotek dostępnych w HA. — Kto: nie wskazano (architektura albo właściciel). Block: no.
2. **Kontrakt zdalnych obliczeń:** dane wysyłane poza dom, poświadczenia, ścieżka awaryjna. — Kto: nie wskazano. Block: no.
3. **Ruchy uczące:** jak podstawa z zaplanowanymi zmianami zbiera dane w tolerancji ±0,5 °C. — Kto: nie wskazano. Block: no.
4. **Zachowanie awaryjne przy złym czujniku** i wspólny punkt awarii podstawy i AI. — Kto: nie wskazano. Block: no.
5. **Polityka usuwania archiwum odstępstw.** — Kto: nie wskazano. Block: no.
6. **Progi jakości i świeżości źródeł**, reguła przełączania i powrotu, reakcja modelu na zmianę źródła; czy pomiar czynnika może zasilać blokadę. Rozstrzygnięte 2026-12-24 i 2026-12-25, poza reakcją modelu: limit ciszy czujnika wynosi domyślnie 2 godziny i liczy się od ostatniego odczytu z jego własnego urządzenia, próg jakości jest domyślnie wyłączony, regulator wraca do lepszego źródła od razu, a zmierzona temperatura czynnika zasila blokadę (FR-008, FR-013). Otwarta zostaje reakcja modelu na zmianę źródła. — Kto: właściciel, reakcja modelu: nie wskazano. Block: no.
7. **Czy lokalny LLM w integracji wchodzi do listy źródeł głosu AI.** — Kto: nie wskazano. Block: no.
8. **Wartości parametrów „do ustalenia”:** odstęp cyklu, górna granica bezpieczeństwa, minimalne czasy pracy i limit zmian zaworu, próg i zakres weta, pochodna podstawy, współczynniki odczuwalnej, odstęp i długość ochrony masy. Rozstrzygnięte tymczasowo 2026-12-23: wartości są w sekcji „Parametry pracy”. Przed pierwszym ruchem prawdziwego zaworu właściciel je potwierdza. — Kto: właściciel. Block: no.
9. **Długość okresów testów A/B i akceptowalny błąd prognozy.** — Kto: nie wskazano. Block: no.
10. **Czy 20 min zostaje minimalną długością pulsu ochrony masy**, żeby nie taktować źródła ciepła (wartość wcześniej dotyczyła pulsu domownika, którego już nie ma). — Kto: nie wskazano. Block: no.
11. **Zakres uruchomienia do 2026-12-05:** które kawałki wchodzą do pierwszego uruchomienia, a które do iteracji w sezonie. Właściciel nie rozstrzygnął; ustali roadmapa. Luka z kontroli jakości notatek: termin uruchomienia jest ustalony, ale zakres pierwszej wersji go przekracza, więc bez cięcia zakresu PRD ma termin, ale nie mówi, co w nim wchodzi. Właściciel przyjął notatki z tą luką 2026-11-21. — Kto: roadmapa. By: 2026-12-05. Block: no.
12. **Raporty analiz z danych jednej instalacji w publicznym repozytorium:** czy zostają poza gitem. — Kto: właściciel. Block: no.
13. **Podstawowy zakres panelu regulatora w pierwszej wersji:** co pokazuje i co pozwala zrobić. — Kto: właściciel; do ustalenia przed planem panelu. Block: no.
14. **Sposób, w jaki uczenie traktuje polecenia przychodzące przez interfejs z automatyzacji HA** względem uwag zgłaszanych przez domowników w panelu. — Kto: architektura. Block: no.
15. **Czy reakcja podstawy na szybki spadek temperatury (np. wietrzenie) ma sens** przy dużej bezwładności podłogi i kroku czujników 0,3–0,7 °C, ile daje fałszywych reakcji i czy wyłączać ją dla części stref, np. otwartej strefy dziennej. Do sprawdzenia na zebranych danych. — Kto: nie wskazano. Block: no.
16. **Harmonogramy nastaw i obniżenia nocne w samym regulatorze:** w zakresie czy poza nim. Właściciel nie rozstrzygnął. — Kto: właściciel. Block: no.
17. **Liczbowy próg „zauważalnego” pogorszenia czasu odpowiedzi Home Assistant** (wymaganie niefunkcjonalne bez wartości). Pomiar daje FR-036; próg decyduje też o powrocie do obliczeń modelu w osobnym procesie. — Kto: nie wskazano. Block: no.
18. **Skala ruchu i wielkość danych** (`target_scale.qps`, `target_scale.data_volume`): w notatkach nieokreślone. — Kto: nie wskazano. Block: no.
19. **Ostateczna lista zdarzeń archiwum odstępstw:** lista w wymaganiu o archiwum jest wstępna, do potwierdzenia przy zbieraniu wektorów. — Kto: nie wskazano. Block: no.
20. **Nazwa projektu:** „Predykcyjny Regulator Temperatury” jest robocza, do potwierdzenia przed wydaniem w HACS. — Kto: właściciel. By: przed wydaniem w HACS. Block: no.
21. **Offset wspólny czy dla strefy**, i czy granicę korekty odczucia konfiguruje opis instalacji, czy rejestr parametrów. Rozstrzygnięte 2026-12-15: w pierwszym kroku offset jest wspólny dla całego domu i należy do ustawień regulatora; offset dla strefy i przeniesienie offsetu wspólnego do rejestru parametrów przyjdą z rejestrem parametrów (FR-005). Uzupełnione 2026-12-23: offset należy do rejestru parametrów, dla domu i dla strefy. — Kto: właściciel. Block: no.
22. **Pomieszczenie jako własny byt regulatora czy obszar Home Assistant.** Rozstrzygnięte 2026-12-15: pomieszczenie jest własnym bytem regulatora; regulator nie czyta rejestru obszarów Home Assistant. — Kto: właściciel. Block: no.
23. **Kanał, którym administrator zmienia nastawę główną** (formularz konfiguracji albo panel i akcja tylko dla administratora). Rozstrzygnięte 2026-12-15: formularz ustawień regulatora i akcja „ustaw nastawę”, która przyjmuje wyłącznie wywołanie użytkownika-administratora (sekcja „Access Control”). — Kto: właściciel. Block: no.
24. **Średnia czy mediana czujników strefy** i czy łączenie pomiarów należy do konfiguracji strefy, czy do wejść logicznych. Częściowo rozstrzygnięte 2026-12-15: konfiguracja tylko przypisuje czujniki pomieszczeniom; wybór statystyki i miejsce łączenia pomiarów należą do kawałka podstawy z blokadą (S-04 w roadmapie). — Kto: plan podstawy z blokadą. Block: no.
25. **Jak liczyć kryterium „zmierzona temperatura ani razu nie przekracza górnej granicy bezpieczeństwa”**, gdy strefę ogrzewa inne źródło ciepła, np. kominek albo słońce, a zawór jest zamknięty. Regulator nie może wtedy obniżyć temperatury. — Kto: właściciel. Block: no. Nie blokuje uruchomienia na jego instalacji (decyzja właściciela z 2026-12-24).
