# input-sources: Analiza: podmienialne źródła wejść (S-03)

Status: zakończony (2026-12-25)
Źródło: opis od właściciela (`change.md`), pozycja S-03 roadmapy · Typ: funkcja · Status Jira: nie dotyczy, projekt nie ma Jiry
Aplikacja: nie dotyczy: projekt bez pliku środowiska
**DoD: spełnione**
Kryteria potwierdzone: K1, K2, K3, K4, K5, K6, K7, K8, K9, K10, K11, K13, K14, K15, K16, K17, K18, K19, K21, K22, K26 · wyprowadzone: K12, K20, K23, K24, K25
Następny krok: research

## Kontekst biznesowy

Administrator domowego Home Assistant opisuje instalację ogrzewania podłogowego, a regulator ma z niej sterować zaworami stref [prd.md:30]. Wielu wielkości dom nie mierzy. W domu właściciela nie ma dziś czujnika podłogi, nasłonecznienia, temperatury zewnętrznej ani temperatury wody w obiegu [docs/adr/0001, Kontekst]. Właściciel chce wystartować bez nich i dołożyć czujnik w dowolnej chwili [docs/adr/0001, Kontekst].

Gotowe są opis instalacji (S-01) i rejestr parametrów (S-02) [roadmap.md:40-41]. Urządzeniem regulatora może być dziś tylko przełącznik zaworu, czujnik temperatury albo czujnik wilgotności [docs/adr/0002, decyzja 3]. Czujnik należy najwyżej do jednego pomieszczenia [prd.md:108]. List źródeł jeszcze nie ma [roadmap.md:42].

## Dlaczego

- Jeden sposób podawania każdej wielkości pozwala dołożyć albo wymienić czujnik bez nowej wersji i bez zmian w logice sterowania [docs/adr/0001, Decyzja 4 i Konsekwencje].
- Podstawa sterowania czyta temperaturę przez ten kontrakt, a świeżość odczytu jest warunkiem zachowania awaryjnego, więc zmiana idzie przed sterowaniem [roadmap.md:140].
- Problem jest prawdziwy: dwa czujniki stref w domu właściciela milczały ponad dwa miesiące i ponad miesiąc, a Home Assistant dalej pokazywał stare odczyty [plik .dev/pm/smart-regulator-temperatury/PM-032_wynik.md:135], [plik .dev/pm/smart-regulator-temperatury/backlog/PM-036.md].

## Graf zadania

| Klucz | Relacja | Typ | Status | Co wnosi |
|---|---|---|---|---|
| S-01 installation-config | poprzednik | zmiana | done | urządzenia, obiegi, strefy; lista źródeł może wskazywać urządzenia regulatora [docs/adr/0002, Konsekwencje] |
| S-02 parameter-registry | równoległa | zmiana | done | dopuszczalny wiek odczytu celowo zostawiony dla S-03 [archive/2026-12-23-parameter-registry/plan.md:130, :200] |
| S-04 base-and-lockout | następnik | zmiana | proposed | czyta wejścia; łączy czujniki strefy, stosuje blokadę [roadmap.md:143-154] |
| S-06 stale-sensor-failsafe | następnik | zmiana | blocked | co robi strefa z nieświeżym czujnikiem [roadmap.md:184] |
| S-09 virtual-inputs-felt-temperature | następnik | zmiana | proposed | wirtualna podłoga, nasłonecznienie, temperatura zewnętrzna z pogody [roadmap.md:217] |
| S-10 heating-curves | następnik | zmiana | proposed | krzywa jako źródło temperatury czynnika [roadmap.md:236] |
| S-11, S-12 | następniki | zmiana | proposed | rodzaj źródła w wektorze, archiwum odstępstw [roadmap.md:241, :254] |

MR-y / commity: brak, projekt nie używa MR. Stan dostarczony: nic z zakresu S-03.

## Słownik

- **Właściciel**: właściciel projektu i pierwszy administrator regulatora. W znacznikach źródeł występuje jako „operator”.
- **PRD, ADR, DoD**: dokument wymagań (`context/foundation/prd.md`), zapis decyzji architektonicznej (`docs/adr/`), lista warunków końca analizy.
- **Obieg grzewczy**: część instalacji z własną krzywą grzewczą. Ma jedną albo więcej stref.
- **Strefa**: pomieszczenia otwarte na siebie, sterowane razem. Należy do jednego obiegu.
- **Krzywa grzewcza**: zależność temperatury wody od temperatury na dworze.
- **Temperatura odczuwalna**: szacunek z temperatury powietrza, wilgotności i podłogi strefy.
- **Jakość**: ocena, na ile można ufać wartości ze źródła. Skalę ustala research i plan.
- **Wektor**: trwały zapis stanu regulatora w danym cyklu, materiał do uczenia.
- **Wejście logiczne**: wielkość, której potrzebuje regulator, niezależnie od tego, skąd pochodzi (podłoga, nasłonecznienie, temperatura zewnętrzna, temperatura czynnika w obiegu).
- **Źródło**: jeden sposób uzyskania tej wielkości, np. czujnik, serwis pogody, krzywa grzewcza.
- **Czas raportu**: chwila, w której czujnik ostatnio się odezwał, także z tą samą wartością.
- **Limit ciszy** (dopuszczalny wiek odczytu): najdłuższy czas od ostatniego raportu, przy którym odczyt czujnika jest jeszcze ważny.
- **Świeży odczyt**: odczyt nie starszy niż limit ciszy.
- **Wartość wirtualna**: policzona albo oszacowana, nie zmierzona w domu. Należy do nich temperatura z serwisu pogody.
- **Czynnik**: woda płynąca w obiegu grzewczym.
- **Podstawa**: prosty termostat, który zawsze działa i decyduje o otwarciu zaworu.
- **Blokada**: twarde zamknięcie zaworu, ważniejsze niż każda inna decyzja regulatora.
- **Naprawy**: ekran Home Assistant ze zgłoszeniami dla administratora.

## Kryteria akceptacji

### Biznesowe

- **K1. Lista źródeł:** Gdy administrator otwiera konfigurację wejścia logicznego, wtedy może ustawić uporządkowaną listę jego źródeł i zmienić ją bez zmian w kodzie. — potwierdzone [prd.md:120], [docs/adr/0001, Decyzja 3-4]
- **K2. Wybór źródła:** Gdy wejście ma kilka źródeł, wtedy regulator bierze pierwsze z listy, które ma aktualną wartość o wystarczającej jakości. — potwierdzone [prd.md:169]
- **K3. Zawartość wejścia:** Gdy regulator podaje wejście, wtedy zawsze są w nim wartość, jakość, czas odczytu i rodzaj źródła. — potwierdzone [prd.md:169], [docs/adr/0001, Decyzja 2]
- **K4. Świeżość z czasu raportu:** Gdy czujnik kolejny raz zgłasza tę samą wartość, wtedy odczyt liczy się jako świeży od tego zgłoszenia. — potwierdzone [docs/adr/0001, Konsekwencje], [change.md]
- **K5. Zdarzenie zmiany źródła:** Gdy wejście zaczyna brać wartość z innego źródła, wtedy regulator zapisuje zmianę źródła jako zdarzenie, żeby skok wartości dało się później odróżnić od zmiany w domu. — potwierdzone [prd.md:169]; miejsce i kształt zapisu ustala plan
- **K6. Blokada tylko z pomiaru:** Gdy wartość jest wirtualna, wtedy nigdy nie trafia do blokady. Poza blokadą logika sterowania nie rozpoznaje źródła. — potwierdzone [docs/adr/0001, Decyzja 5], [change.md]
- **K7. Cztery wejścia, czynnik osobno w obiegu:** Gdy dom ma kilka obiegów, wtedy każdy ma własne wejście temperatury czynnika z własną listą. Listy mają też podłoga, nasłonecznienie i temperatura zewnętrzna; ile ich jest w domu, mówi K24. Nasłonecznienie jest jedno dla całego domu, z jedną listą. — potwierdzone [prd.md:120], [operator 2026-12-25, pytania.md P8]
- **K8. Progi są ustawialne:** Gdy domyślny limit ciszy albo próg jakości nie pasuje do domu, wtedy administrator może go zmienić. Progu baterii 5% to nie obejmuje (założenie Z1). — potwierdzone [roadmap.md:139]
- **K9. Nic w Home Assistant:** Gdy regulator wybiera źródło, wtedy nie tworzy encji i nie wystawia wartości wejścia, jakości ani źródła jako stanów Home Assistant. Zgłoszenia w Naprawach (K11, K15, K22) nie są stanami. — potwierdzone [prd.md:203]
- **K10. Brak źródła nie zatrzymuje pracy:** Gdy żadne źródło nie ma dobrej wartości albo lista jest pusta, wtedy wejście mówi wprost „brak wartości” i nie podaje starej liczby, a regulator działa dalej. — potwierdzone [operator 2026-12-24, pytania.md P1: „gdy go nie ma, uznaje, że wartości brak”], [prd.md:183]
- **K11. Zepsute źródło:** Gdy źródło wskazuje usuniętą albo wyłączoną encję, wtedy regulator je pomija, bierze następne, a administrator widzi zgłoszenie w Naprawach. — potwierdzone [prd.md:169: pierwsze źródło z aktualną wartością], [docs/adr/0002, decyzja 6: martwe odwołanie jest zgłaszane w Naprawach]
- **K12. Usunięcie obiegu:** Gdy administrator usuwa obieg, wtedy znika też lista źródeł temperatury czynnika tego obiegu. — wyprowadzone, bez osobnego potwierdzenia: wejście czynnika istnieje tylko w obiegu [prd.md:120]
- **K13. Powrót od razu:** Gdy lepsze źródło znów podaje poprawny odczyt albo jego jakość znów wystarcza, wtedy regulator wraca do niego sam w najbliższym cyklu, bez okresu próbnego. — potwierdzone [operator 2026-12-24, pytania.md P4]
- **K14. Limit ciszy:** Gdy czujnik nie odezwał się dłużej niż 2 godziny, wtedy jego odczyt jest nieważny i regulator bierze następne źródło. Dwie godziny to wartość domyślna, którą administrator może zmienić. Serwisu pogody ten limit nie dotyczy. — potwierdzone [operator 2026-12-24, pytania.md P1]
- **K15. Alarm baterii:** Gdy bateria czujnika używanego jako źródło ma mniej niż 5% naładowania, wtedy administrator widzi zgłoszenie w Naprawach. Po wymianie baterii zgłoszenie znika. Dokładnie 5% nie daje alarmu. — potwierdzone [operator 2026-12-24, pytania.md P2]
- **K16. Których czujników dotyczy alarm:** Gdy czujnik stoi na dowolnej liście źródeł, także jako rezerwa, albo jest czujnikiem temperatury lub wilgotności strefy, wtedy regulator pilnuje jego baterii. — potwierdzone [operator 2026-12-25, pytania.md P7]
- **K17. Alarm nie miga:** Gdy odczyt baterii waha się wokół 5%, wtedy zgłoszenie zostaje, dopóki poziom nie wzrośnie wyraźnie, jak po wymianie. — potwierdzone [operator 2026-12-25, pytania.md P7]
- **K18. Brak odczytu baterii:** Gdy czujnik nie ma odczytu baterii albo odczyt jest chwilowo niedostępny, wtedy regulator nie tworzy alarmu, nie usuwa istniejącego i normalnie używa czujnika. — potwierdzone [operator 2026-12-25, pytania.md P7]
- **K19. Słaba bateria nie wyłącza czujnika:** Gdy bateria ma mniej niż 5%, a czujnik nadal się odzywa, wtedy regulator dalej z niego korzysta. O odrzuceniu decyduje cisza (K14). — potwierdzone [operator 2026-12-25, pytania.md P7]
- **K20. Czujniki strefy bez listy:** Gdy strefa ma czujniki temperatury albo wilgotności, wtedy podlegają limitowi ciszy, zgłoszeniu o ciszy i alarmowi baterii, ale nie mają listy źródeł. Kilka czujników temperatury łączy średnia albo mediana w S-04. — wyprowadzone, bez osobnego potwierdzenia [prd.md:108, :120], [change.md]
- **K21. Próg jakości:** Gdy administrator ustawi próg jakości dla wielkości, wtedy źródło o niższej jakości odpada i regulator bierze następne. Domyślnie próg jest wyłączony i żadne źródło nie odpada za jakość. — potwierdzone [operator 2026-12-24, pytania.md P3]
- **K22. Zgłoszenie o ciszy:** Gdy czujnik milczy dłużej niż limit ciszy, wtedy administrator widzi w Naprawach zgłoszenie z nazwą tego czujnika. Dotyczy to też czujników temperatury i wilgotności strefy (założenie Z2). Zgłoszenie znika, gdy czujnik się odezwie. — potwierdzone [operator 2026-12-25, pytania.md P6]
- **K23. Cisza rezerwy:** Gdy milczy czujnik rezerwowy, z którego regulator teraz nie korzysta, wtedy zgłoszenie też się pojawia. — wyprowadzone z zasady przyjętej dla baterii [pytania.md P7]
- **K24. Poziom wejścia:** Gdy dom ma kilka stref, wtedy każda ma własne wejście temperatury podłogi z własną listą, a nasłonecznienie i temperatura zewnętrzna są po jednym dla domu. — wyprowadzone dla podłogi i temperatury zewnętrznej, bez osobnego potwierdzenia: temperaturę odczuwalną liczy się dla strefy z jej podłogi [prd.md:170-171, :234]; dla nasłonecznienia potwierdza to K7
- **K26. Brak liczby:** Gdy czujnik podaje stan bez poprawnej liczby, np. „niedostępny”, wtedy źródło odpada od razu, bez czekania na limit ciszy. — potwierdzone [operator 2026-12-24, pytania.md P3: „nie podaje liczby, odpada zawsze”]
- **K25. Usunięcie czujnika:** Gdy administrator usunie czujnik z konfiguracji regulatora, wtedy znikają też zgłoszenia o jego baterii i ciszy. — wyprowadzone [docs/adr/0002, decyzja 6: zgłoszenia są odtwarzane z bieżącej konfiguracji]

## Założenia przyjęte bez słów właściciela

Plan ma je przepisać do swoich założeń i pokazać właścicielowi.

- **Z1.** Próg baterii 5% jest stały i administrator go nie zmienia. Właściciel podał samą wartość progu [pytania.md P2] (K8, K15).
- **Z2.** Zgłoszenie o ciszy obejmuje także czujniki temperatury i wilgotności stref. Pytanie P6 mówiło ogólnie o czujniku, który milczy [pytania.md P6] (K20, K22).

## Zakres / Poza zakresem

- W zakresie: listy źródeł, wybór źródła, świeżość i jakość, dopuszczalny wiek odczytu czujnika, zapis zmiany źródła [change.md], [roadmap.md:132].
- W zakresie, dopisane przez właściciela: zgłoszenie o milczącym czujniku [operator 2026-12-25, pytania.md P6] i alarm baterii czujnika poniżej 5% w Naprawach [operator 2026-12-24, pytania.md P2]. Obu wymagań nie ma w PRD ani w roadmapie (sekcja „Dokumenty do poprawy”).
- Na listach działają w tej zmianie tylko czujniki. Pogodę i wartości wirtualne dodaje S-09, krzywą S-10 [change.md], [roadmap.md:217, :236].
- Poza zakresem: sterowanie zaworem (S-04) i liczenie wartości wirtualnych (S-09) [change.md].
- Poza zakresem: warunek „zbyt gorąca woda w obiegu zamyka zawory stref tego obiegu” i wartość jego granicy. Powstają w S-04. Ta zmiana dostarcza temperaturę wody z rodzajem źródła, po którym widać, czy jest zmierzona [operator 2026-12-24, pytania.md P5].
- Poza zakresem z roadmapy: wzór krzywych (S-10), zachowanie awaryjne strefy (S-06), łączenie czujników strefy (S-04) [roadmap.md:154, :184, :229].
- Reakcja modelu na zmianę źródła: pierwsza wersja nie ma modelu [prd.md:255].

## Dokumenty do poprawy

Ta analiza ich nie zmienia. Poprawki wchodzą do planu zmiany.

| Dokument | Co dopisać |
|---|---|
| `context/foundation/prd.md`, sekcja „Wejścia” | limit ciszy czujnika 2 godziny, ustawialny; zgłoszenie o milczącym czujniku; alarm baterii poniżej 5%; próg jakości domyślnie wyłączony; powrót do lepszego źródła od razu |
| `context/foundation/prd.md`, FR-007 | poziom każdego wejścia: podłoga w strefie, nasłonecznienie i temperatura zewnętrzna w domu, temperatura wody w obiegu |
| `context/foundation/prd.md`, FR-013 i sekcja „Business Logic” | zmierzona temperatura wody powyżej granicy zamyka zawory stref tego obiegu |
| `context/foundation/prd.md`, pytanie otwarte 6 | rozstrzygnięte, poza reakcją modelu na zmianę źródła, która zostaje otwarta |
| `context/foundation/roadmap.md`, S-03 i pytanie otwarte 6 | zgłoszenie o ciszy i alarm baterii w wyniku zmiany; niewiadoma o progach zamknięta |
| `context/foundation/roadmap.md`, S-04 | dodatkowy warunek blokady z temperatury wody; nowa niewiadoma: wartość granicy, rozstrzyga właściciel |
| `docs/adr/0001-podmienialne-zrodla-wejsc.md`, „Do ustalenia” | progi, reguła przełączania i powrotu rozstrzygnięte; pomiar wody może zasilać blokadę, wartość z krzywej nie |

## Fakty, na których oparto decyzje

### Jak często odzywają się źródła

Odstępy między zapisami w historii, 7–13 listopada 2026, przeliczone z `docs/analizy/2026-11-13-praca-obecnego-regulatora/dane/historia_ha.txt.gz`. Historia nie zapisuje raportów z tą samą wartością, więc prawdziwe raporty mogły być częstsze [docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md:57].

| Źródło | Odstępów | dłuższych niż 30 min | niż 60 min | niż 120 min | Najdłuższy |
|---|---|---|---|---|---|
| Temperatura, gabinet | 980 | 17 | 1 | 0 | 70 min |
| Temperatura, strefa dzienna | 1266 | 4 | 0 | 0 | 40 min |
| Wilgotność, gabinet | 1342 | 9 | 2 | 0 | 105 min |
| Wilgotność, strefa dzienna | 1267 | 6 | 0 | 0 | 50 min |
| Serwis pogody (cały stan encji) | 157 | 157 | 0 | 0 | 60 min |

- Rozważany czujnik podłogi i czynnika (Sonoff SNZB-02LD, niekupiony) odzywa się przy zmianie o 0,2 °C, a bez zmiany najpóźniej co godzinę. Autor badania zaproponował limit co najmniej 2 godzin, jako hipotezę [plik .dev/pm/smart-regulator-temperatury/PM-032_wynik.md:115-135].
- Dla czynnika drugie badanie proponuje skrócić raport do 5 minut, żeby odróżnić awarię od ciszy, także jako hipotezę [plik .dev/pm/smart-regulator-temperatury/PM-033_wynik.md:88].
- Regulator liczy decyzję co 5 minut [prd.md:138]. Przy kominku strefa dzienna grzała się do 3,6 °C na godzinę [docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md, tabela, wiersz 3].

### Jakość

- Żaden dokument nie definiuje skali jakości. Jedyny zapis: wirtualna podłoga startuje „z niską jakością” [prd.md:170].
- Skutek decyzji: przy wyłączonym progu wirtualna podłoga wpływa na temperaturę odczuwalną od razu, gdy powstanie w S-09, choć może się mylić [wniosek z prd.md:170, roadmap.md:224].
- Poranne skoki o 0,6–1,1 °C w strefie dziennej to prawdopodobnie słońce padające na czujnik. Zmierzona wartość też bywa więc zła [docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md, tabela, wiersz 2].

### Przełączanie

- Dwa źródła tej samej wielkości różnią się wartością. Temperatura z serwisu pogody była średnio o 0,9 °C inna niż w niezależnych danych pogodowych [docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md, tabela, wiersz 10]. Każde przełączenie może więc dać skok, którego w domu nie było.
- Zmiana konfiguracji przeładowuje integrację i zeruje jej pamięć [docs/adr/0002, Konsekwencje]. Reguła powrotu od razu nie potrzebuje pamięci, więc po restarcie działa tak samo.

- Limit ciszy 2 godziny sprawia, że jeden raport czyni czujnik świeżym na 2 godziny. Czujnik, który odzywa się co 2,5 godziny, byłby na zmianę świeży przez 2 godziny i nieważny przez pół. Regulator przełączałby wtedy źródła w tę i z powrotem, a zgłoszenie pojawiałoby się i znikało. Właściciel przyjął ten skutek razem z powrotem od razu [pytania.md P4, P6].

### Alarm baterii

- Oba czujniki stref mają w Home Assistant osobne encje baterii w procentach [docs/analizy/2026-11-13-praca-obecnego-regulatora/dane/encje.csv:6-7]. Urządzenie regulatora wskazuje jednak tylko jedną encję, tę z pomiarem [docs/adr/0002, decyzja 3].
- Home Assistant zna też baterię jako stan tak/nie, gdzie „tak” znaczy słabą baterię, bez procentów [Context7, home-assistant/developers.home-assistant, docs/core/entity/binary-sensor.md].
- Alarm nie zastępuje limitu ciszy. Czujnik może zgasnąć, zanim pokaże 5%, a po zgaśnięciu Home Assistant może dalej pokazywać ostatni poziom baterii. Niesprawdzone.

### Pomiar czynnika a blokada

- Decyzja: zbyt gorąca woda jest dodatkowym warunkiem blokady. Właściciel zaznaczył, że piec pilnuje krzywych pogodowych i do takiej sytuacji nie dopuści, więc to zabezpieczenie na wypadek awarii [operator 2026-12-24, pytania.md P5].
- Decyzja jest zgodna z ADR 0001, bo pomiar wody jest wartością zmierzoną. Woda policzona z krzywej blokady nie uruchamia (K6).
- Jedyna granica bezpieczeństwa w rejestrze to 26,5 °C dla zmierzonej temperatury strefy [prd.md:139]. Dla wody w obiegu granicy nie ma. Jej wartość to pytanie do właściciela przy S-04.
- Czujnika czynnika dziś nie ma [docs/adr/0001, Kontekst]. Byłby na baterię. Badanie odradza go jako jedyną ochronę, jako hipotezę [plik .dev/pm/smart-regulator-temperatury/PM-033_wynik.md:140].
- Zamknięcie zaworu strefy nie wyłącza kotła. Pętle bez zaworu grzeją dalej [prd.md:248-249], [plik .dev/pm/smart-regulator-temperatury/project_memory.md, Stan instalacji].

## Sprzeczności i ryzyka

- PRD wymienia cztery wejścia z listą źródeł, bez temperatury i wilgotności powietrza [prd.md:120], a roadmapa mówi, że podstawa czyta temperaturę przez kontrakt wejścia [roadmap.md:140]. Wiek odczytu z US-03 dotyczy właśnie czujnika strefy [prd.md:74]. ADR mówi „co najmniej” te cztery [docs/adr/0001, Decyzja 1]. — rozstrzygnięcie: listę mają cztery wejścia z PRD, a czujniki strefy tylko limit ciszy i alarm baterii (K20)
- Odczyt stanów czujników strefy przypisano do S-04 [archive/2026-12-15-installation-config/plan.md:151], a dopuszczalny wiek odczytu do S-03. — rozstrzygnięcie: ocena świeżości i baterii w S-03, łączenie czujników w S-04; podział kodu ustala plan
- Parametry pracy ustawia się dla domu i strefy [prd.md:118], a progi świeżości przypisano listom źródeł [archive/2026-12-23-parameter-registry/plan.md:130]. Obieg i temperatura zewnętrzna nie należą do strefy. — nowsza decyzja: lista źródeł; poziom ustawienia otwarty, pytanie 8 (K8)
- Lista ma działać w S-03, a źródła poza czujnikami powstają dopiero w S-09 i S-10. Do tego czasu na liście zadziałają same czujniki. — rozstrzygnięcie: wynika z zakresu w `change.md`; S-03 daje listę, na której kolejne zmiany dodają swoje rodzaje źródeł (K1)
- Ryzyko: jeden krótki limit dla wszystkich źródeł wyłączyłby serwis pogody, bo historia ma jego zapisy co 60 minut (tabela wyżej). Limit ciszy z K14 go nie dotyczy; własny limit dostanie w S-09.
- Alarmu baterii, zgłoszenia o ciszy i warunku z temperatury wody nie ma w PRD ani w roadmapie. — rozstrzygnięcie: [operator 2026-12-24 i 2026-12-25, pytania.md P2, P5, P6], poprawki w sekcji „Dokumenty do poprawy”
- PRD nie mówi, czy nasłonecznienie jest jedno dla domu, czy osobne dla strefy [prd.md:120, :170]. Dawne notatki wskazują strefę z czujnikiem światła, ale nie są wiążące [plik .dev/pm/smart-regulator-temperatury/backlog/PM-008.md, AC-2], [plik .dev/pm/smart-regulator-temperatury/PM-001_wynik.md:65]. — rozstrzygnięcie: jedno dla domu [operator 2026-12-25, pytania.md P8] (K7, K24)
- Właściciel napisał „poniżej 5 minut”. Odczytano to jako 5% i tak pokazano w następnym pytaniu, na które odpowiedział wyborem „w tej zmianie” [pytania.md P2].
- Ryzyko: przy limicie 2 godzin blokada i podstawa mogą do 2 godzin widzieć starą temperaturę. Przyjęte przez właściciela razem z limitem [pytania.md P1]; dotyczy S-04 i S-06.
- Ryzyko: martwy czujnik może po restarcie Home Assistant wyglądać na świeży, jeśli zapamiętana wartość dostanie nowy czas raportu. Niesprawdzone. Znany przypadek: odłączony czujnik światła pokazuje 0 z pamięci sieci Zigbee [plik .dev/pm/smart-regulator-temperatury/project_memory.md, Stan instalacji].
- Lekcje: projekt nie ma pliku lekcji, zestawienie kryteriów z lekcjami nie dotyczy.
- Dla researchu: Home Assistant ma osobny czas raportu `State.last_reported` i zdarzenie `state_reported`, którego nie wolno słuchać dla wszystkich encji naraz [Context7, home-assistant/developers.home-assistant, blog 2024-03-20]. Sprawdzić w obrazie 2026.12.2, także zachowanie po restarcie i przy wartości zapamiętanej w MQTT.
- Dla researchu: jak znaleźć encję baterii czujnika (to samo urządzenie w rejestrze HA, klasa `battery`) i co zrobić, gdy urządzenie ma ich kilka albo encja nie należy do żadnego urządzenia.
- Dla researchu: jak traktować baterię podawaną jako stan tak/nie. Próg procentowy jej nie dotyczy, bo o „słabej” decyduje producent.
- Dla researchu: od jakiego poziomu uznać baterię za wymienioną, żeby zgłoszenie nie migało wokół 5%, i skąd to wiedzieć po restarcie, gdy pamięć jest pusta, a odczyt wynosi np. 6%.
- Dla researchu: stany `unavailable` i `unknown` oraz wartości spoza 0–100% nie są poziomem baterii.
- Dla researchu: jaka skala jakości wystarczy, jaką jakość dostaje czujnik i jak zapisać próg, który domyślnie jest wyłączony.
- Dla researchu: co jest poprawną liczbą, np. wartość niefizyczna z uszkodzonej sondy albo temperatura w innej jednostce.
- Dla researchu: czy limit ciszy ustawia się dla źródła czy dla wejścia i czy start po restarcie zapisuje się jako zmiana źródła.
- Dla researchu: co widzi blokada, gdy wyżej na liście stoi wartość wirtualna, a niżej działa czujnik wody. S-04 potrzebuje zmierzonej temperatury wody, a wejście podaje tylko jedno, wybrane źródło.
- Dla researchu: los zgłoszenia zignorowanego przez administratora i zgłoszenia o czujniku usuniętym z konfiguracji. Zgłoszenia o konfiguracji są dziś odtwarzane przy starcie [docs/adr/0002, decyzja 6].
- Dla researchu: jak lista wskaże czujnik obiegu, podłogi, dworu i nasłonecznienia, skoro czujnik należy dziś do pomieszczenia, a rodzaju „nasłonecznienie” nie ma.
- Dla researchu: czy zmiana listy źródeł musi przeładować całą integrację, co zeruje jej pamięć.

## Otwarte pytania

Numery są stałe. Pełna treść pytań do właściciela stoi w `pytania.md`.

1. Limit ciszy czujnika. — rozstrzygnięte [operator 2026-12-24, pytania.md P1]: 2 godziny, ustawialny (K14)
2. Próg jakości. — rozstrzygnięte [operator 2026-12-24, pytania.md P3]: istnieje, domyślnie wyłączony (K21)
3. Powrót do lepszego źródła. — rozstrzygnięte [operator 2026-12-24, pytania.md P4]: od razu (K13)
4. Pomiar wody a blokada. — rozstrzygnięte [operator 2026-12-24, pytania.md P5]: tak, dodatkowy warunek w S-04
5. Czy czujniki strefy mają listę źródeł? — rozstrzygnięte z dokumentów: nie (K20)
6. Zgłoszenie o milczącym czujniku. — rozstrzygnięte [operator 2026-12-25, pytania.md P6]: tak, w Naprawach (K22)
7. Rodzaje źródeł przed S-09 i S-10 oraz limit wieku pogody. — rozstrzygnięte z zakresu: tylko czujniki, pogoda i jej limit w S-09
8. Poziom ustawiania limitu ciszy i zapis zmiany źródła po restarcie. — adresat: research i plan · blokuje: nie
9. Szczegóły alarmu baterii. — rozstrzygnięte [operator 2026-12-25, pytania.md P7] (K16–K19)
10. Poziom nasłonecznienia. — rozstrzygnięte [operator 2026-12-25, pytania.md P8]: jedno dla całego domu, z jedną listą (K7, K24)

## Definition of Done

| # | Punkt | Ocena | Dowód / czego brakuje |
|---|---|---|---|
| 1 | Kontekst i cel | spełniony | sekcje „Kontekst biznesowy” i „Dlaczego” |
| 2 | Kryteria oznaczone | spełniony | K1–K26 ze znacznikami |
| 3 | Brak blokujących pytań | spełniony | pytania 1–7, 9 i 10 rozstrzygnięte; pytanie 8 dla researchu i planu nie blokuje |
| 4 | Żywa aplikacja | n/d | nie dotyczy: projekt bez pliku środowiska |
| 5 | Ścieżki klikania | n/d | zachowania jeszcze nie ma, projekt bez pliku środowiska |
| 6 | Zakres | spełniony | granice z S-04, S-06, S-09, S-10; brzeg z S-04 opisuje K20 |
| 7 | Spójność źródeł | spełniony | sprzeczności mają decyzję właściciela albo wynikają z zakresu |
| 8 | Dane testowe | n/d | niczego nie zmieniano |
| 9 | Czytelność | spełniony | recenzja zimnego czytelnika 2026-12-25, forma poprawiona |
| 10 | Sygnał złożoności | spełniony | sekcja „Rekomendacja następnego kroku”: research |
| 11 | Cykl życia danych | spełniony | usunięcie: K11, K12, K25; powrót i restart: K13; poprawka po fakcie: nie dotyczy, wejście podaje tylko stan bieżący |
| 11a | Skala i granice | n/d | zmiana niczego nie agreguje |
| 11b | Dane opuszczające instancję | n/d | zmiana niczego nie wysyła |
| 12 | Zgodność z lekcjami | n/d | lista zasad bez lekcji |

## Rekomendacja następnego kroku

research. Sygnały:
- Kryteria są jasne, a pytań blokujących nie ma.
- Plan zależy od faktów z Home Assistant 2026.12.2, których nikt nie sprawdził: czasu raportu po restarcie i sposobu odnalezienia encji baterii.
- Zmiana dotyka modelu urządzeń, formularzy, cyklu i zgłoszeń. Czujnik należy dziś do pomieszczenia, a źródła potrzebują czujników obiegu i domu.
- Ram (frame) nie trzeba, bo analiza nie podważa celu zmiany. Sam plan byłby za wcześnie, bo dwanaście punktów „Dla researchu” czeka na odpowiedź.
