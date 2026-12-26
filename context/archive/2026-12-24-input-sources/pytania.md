# Pytania: input-sources

### P1 — Po jakim czasie ciszy odczyt czujnika jest nieważny

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Regulator liczy decyzję co 5 minut z czujników. Czujnik na baterię może zamilknąć, a Home Assistant dalej pokazuje jego ostatnią wartość. W domu właściciela dwa czujniki stref milczały tak ponad miesiąc i ponad dwa miesiące (`.dev/pm/smart-regulator-temperatury/PM-032_wynik.md:135`). Po jakim czasie bez odezwania się czujnika regulator ma domyślnie uznać jego odczyt za nieważny? Po tym czasie bierze następne źródło z listy, a gdy go nie ma, uznaje, że wartości brak. Administrator może limit zmienić. Pytanie nie dotyczy serwisu pogody ani tego, co robi wtedy strefa. Sprawdzono historię z 7–13 listopada (`docs/analizy/2026-11-13-praca-obecnego-regulatora/dane/historia_ha.txt.gz`): czujniki temperatury miały około 20 przerw między zmianami wartości dłuższych niż 30 minut, jedną dłuższą niż godzina, a najdłuższa przerwa, w wilgotności, trwała 1 godzinę i 45 minut. Historia nie zapisuje raportów z tą samą wartością, więc prawdziwa cisza mogła być krótsza.
- **Opcje**:
  - A: 2 godziny. Fałszywych alarmów prawie nie ma, bo żadna przerwa w danych nie była tak długa. Po awarii regulator steruje do 2 godzin według starej wartości, zawór może w tym czasie zostać otwarty, a ochrona przed przegrzaniem widzi tę samą starą liczbę. Zmienia wartość domyślną w konfiguracji źródeł.
  - B: 30 minut. Awaria wychodzi po pół godzinie. Sprawny czujnik, który odzywa się rzadko, bywa uznawany za zepsuty, a rozważany czujnik podłogi odzywa się bez zmian co godzinę, więc wypadałby regularnie. Zmienia wartość domyślną w konfiguracji źródeł.
  - C: Bez wartości domyślnej. Administrator wpisuje limit przy każdym czujniku i bez tego czujnika nie da się użyć. Limit pasuje do urządzenia, ale konfiguracja jest dłuższa i trzeba wiedzieć, jak często czujnik się odzywa. Zmienia formularze konfiguracji.
  - Rekomendacja: A. Pasuje do zmierzonych przerw i do czujnika podłogi z raportem co godzinę. Przegrywa, gdy czujniki strefy raportują znacznie częściej: wtedy 2 godziny to zbyt długie sterowanie według starej wartości i warto limit skrócić w konfiguracji.
- **Odpowiedź**: A, 2 godziny. Dosłownie: „2h, alarm gdy naładanowanie bateri poniżej 5 minut”. Dopisek o alarmie baterii to nowe wymaganie, wyjaśnia je P2.
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P2 — Alarm słabej baterii czujnika

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Przy limicie ciszy czujnika (2 godziny) właściciel dopisał: „alarm gdy naładanowanie bateri poniżej 5 minut”. Odczytano to jako 5 procent naładowania. Takiego alarmu nie ma w PRD, w ADR ani w kodzie (przeszukano `context/foundation/`, `opis_wymagan_funkcjonalnych.md`, `docs/adr/`, `custom_components/`). Gdzie ma powstać? Obecne czujniki stref mają w Home Assistant osobne encje poziomu baterii (`docs/analizy/2026-11-13-praca-obecnego-regulatora/dane/encje.csv`), a regulator umie już zgłaszać problemy w Naprawach.
- **Opcje**:
  - A: W tej zmianie. Regulator pokazuje zgłoszenie w Naprawach, gdy bateria czujnika używanego jako źródło spadnie poniżej 5%, i usuwa je po wymianie baterii. Zmiana rośnie o odszukanie poziomu baterii czujnika, zgłoszenie i testy, a PRD dostaje nowe wymaganie.
  - B: Osobna pozycja roadmapy. Ta zmiana zostaje przy źródłach i limicie ciszy, a alarm powstaje później. Do tego czasu rozładowany czujnik wykrywa tylko limit 2 godzin. Zmienia roadmapę i PRD.
  - C: Poza regulatorem. Alarm robi zwykła automatyzacja Home Assistant, a regulator baterii nie zna. Nic nie zmienia w tym repo, ale każda instalacja musi ustawić alarm sama.
  - Rekomendacja: A. Alarm dotyczy tych samych czujników, a mechanizm zgłoszeń już jest. Przegrywa, gdy czujniki gasną, zanim pokażą 5%: wtedy alarm nie zadziała i zostaje limit ciszy. Tego nie sprawdzono.
- **Odpowiedź**: A, w tej zmianie, próg 5% naładowania.
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P3 — Czy niska jakość odrzuca źródło

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Każda wielkość, np. temperatura podłogi, ma listę źródeł od najlepszego, a regulator bierze pierwsze, które się nadaje. Czujnik, który milczy ponad 2 godziny albo nie podaje liczby, odpada zawsze. Źródła różnią się też wiarygodnością: czujnik mierzy, a wartość wyliczona jest szacunkiem. W domu właściciela nie ma czujnika podłogi (ADR 0001, Kontekst), więc jej temperatura będzie na początku szacunkiem o niskiej jakości (`context/foundation/prd.md:170`). Czy regulator ma odrzucać źródło także za niską jakość? PRD i ADR 0001 mówią o źródle „o wystarczającej jakości”, a skali jakości nikt nie zdefiniował. Wartości wyliczone powstają dopiero w późniejszej zmianie `virtual-inputs-felt-temperature`.
- **Opcje**:
  - A: Próg jakości, domyślnie wyłączony. Na starcie nic nie odpada za jakość, a administrator może podnieść próg dla wybranej wielkości i odciąć słabe szacunki. Zgodne z PRD i ADR. Dochodzi ustawienie w konfiguracji i skala jakości.
  - B: Bez progu. Odpada tylko źródło bez świeżej, poprawnej liczby, a jakość jest zapisywana i niczego nie odrzuca. Konfiguracja jest najprostsza, ale trzeba zmienić PRD, ADR 0001 i roadmapę.
  - C: Próg jakości, domyślnie odrzucający niską jakość. Niepewny szacunek nie wpływa na sterowanie, więc temperatura odczuwalna w domu właściciela powstaje bez podłogi, dopóki szacunek się nie poprawi albo nie dojdzie czujnik. Dochodzi ustawienie i skala jakości.
  - Rekomendacja: A. Trzyma się PRD i ADR i niczego nie odcina na starcie. Przegrywa, gdy właściciel nigdy progu nie ruszy: ustawienie jest wtedy zbędne, a do powstania wartości wyliczonych i tak nic nie robi.
- **Odpowiedź**: A, próg jakości dla wielkości, domyślnie wyłączony
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P4 — Kiedy regulator wraca do lepszego źródła

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Gdy czujnik zamilknie na ponad 2 godziny, regulator w najbliższym cyklu, czyli do 5 minut, przechodzi na następne źródło z listy. Kiedy ma wrócić do lepszego źródła, które znów zaczęło działać? Dwa źródła tej samej wielkości zwykle się różnią, więc każde przełączenie może dać skok, którego w domu nie było. Temperatura z serwisu pogody różniła się średnio o 0,9 °C od niezależnych danych pogodowych (`docs/analizy/2026-11-13-praca-obecnego-regulatora/README.md`, tabela, wiersz 10).
- **Opcje**:
  - A: Od razu, po pierwszym poprawnym odczycie. Po wymianie baterii czujnik wraca do pracy w kilka minut. Czujnik, który się rwie, powoduje przełączanie w tę i z powrotem: gdy odzywa się co 2,5 godziny, działa 2 godziny i odpada na pół. Bez dodatkowego ustawienia.
  - B: Po czasie pracy bez przerwy równym limitowi ciszy, domyślnie 2 godzinach. Czujnik, który się rwie, nie wraca, więc wartość nie skacze. Po każdej naprawie, także po zwykłej wymianie baterii, regulator jeszcze 2 godziny korzysta z gorszego źródła. Po restarcie Home Assistant i po zmianie konfiguracji i tak od razu bierze najwyższe dobre źródło, bo nie pamięta awarii.
  - Rekomendacja: A. Zwykły przypadek to wymiana baterii, a reguła „pierwsze dobre źródło” zostaje prosta i działa tak samo po restarcie. Przegrywa przy czujniku z przerywaną łącznością: wtedy wartość skacze, dopóki administrator nie wydłuży limitu ciszy albo nie zdejmie czujnika z listy.
- **Odpowiedź**: A, powrót od razu po pierwszym poprawnym odczycie
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P5 — Czy zbyt gorąca woda w obiegu zamyka zawory

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Blokada zamyka zawór mimo wszystkiego, gdy zmierzona temperatura strefy przekroczy granicę bezpieczeństwa, dziś 26,5 °C (`context/foundation/prd.md:139`). Czy zbyt gorąca woda w obiegu ma też sama zamykać zawory? Granicy dla wody nie ma. Czujnika wody w domu właściciela też jeszcze nie ma, a rozważany jest na baterię (ADR 0001, Kontekst; `.dev/pm/smart-regulator-temperatury/PM-033_wynik.md:140`). Zamknięcie zaworów nie wyłącza kotła, a pętle bez zaworów grzeją dalej.
- **Opcje**:
  - A: Nie. Pomiar wody służy tylko do obliczeń i zbierania danych. Zasady są prostsze, a awaria tego czujnika nie zatrzyma ogrzewania. Na zbyt gorącą wodę regulator reaguje dopiero, gdy wzrośnie zmierzona temperatura strefy. Zamyka pytanie w PRD i ADR.
  - B: Tak, jako dodatkowy warunek. Gdy woda przekroczy nową granicę, zamykają się zawory stref tego obiegu. Chroni podłogę wcześniej, ale błędny odczyt może zatrzymać ogrzewanie całego obiegu. Trzeba podać wartość granicy i dodać ją do rejestru parametrów. Sam warunek powstaje przy budowie blokady, w zmianie `base-and-lockout`.
  - C: Decyzja dopiero przy budowie blokady, w zmianie `base-and-lockout`. Ta zmiana i tak oznaczy, czy wartość jest zmierzona, więc jej kształt się nie zmienia. Pytanie zostaje otwarte.
  - Rekomendacja: A. Czujnika nie ma, a ochrona oparta na jednym czujniku na baterię byłaby słaba. Przegrywa, gdy mieszacz albo kocioł się zepsuje i puści za gorącą wodę: podłoga nagrzeje się, zanim zareaguje temperatura powietrza w strefie.
- **Odpowiedź**: B, dodatkowy warunek blokady. Dosłownie: „tak, dodatkowy warunek. ale to jest nie możliwe bo sam piec który pilnuje krzywych pogodowych do tego nie dopuści”. Warunek jest zabezpieczeniem na sytuację, której piec normalnie nie dopuści; warunek i wartość granicy powstają w base-and-lockout
- **Data**: 2026-12-24 zadano, 2026-12-24 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P6 — Czy administrator widzi, że czujnik zamilkł

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Ustalono, że czujnik, który milczy ponad 2 godziny, odpada, a regulator bierze następne źródło. Czy regulator ma wtedy pokazać zgłoszenie administratorowi? Alarm baterii poniżej 5% nie wykryje każdej awarii, bo czujnik może zgasnąć wcześniej. Sama zmiana źródła będzie zapisana, ale panelu regulatora jeszcze nie ma.
- **Opcje**:
  - A: Tak, w Naprawach Home Assistant. Zgłoszenie podaje, który czujnik milczy, i znika, gdy czujnik znów się odezwie. Czujnik, który się rwie, będzie dawał powtarzające się zgłoszenia. Dochodzi jeden rodzaj zgłoszenia i testy.
  - B: Nie, tylko wpis w dzienniku. Naprawy zostają czystsze, ale o milczącym czujniku administrator dowie się dopiero z dziennika albo po powstaniu panelu.
  - Rekomendacja: A. Czujniki w domu właściciela milczały ponad miesiąc bez żadnego sygnału, a to zgłoszenie taki przypadek pokazuje po 2 godzinach. Przegrywa przy czujniku z przerywaną łącznością, bo zgłoszenie pojawia się wtedy i znika.
- **Odpowiedź**: A, zgłoszenie w Naprawach, znika, gdy czujnik się odezwie
- **Data**: 2026-12-24 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P7 — Których czujników pilnuje alarm baterii

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Ustalono, że regulator pokazuje zgłoszenie w Naprawach, gdy bateria czujnika spadnie poniżej 5%, i usuwa je po wymianie baterii. Których czujników ma pilnować? W obu opcjach obejmuje czujniki temperatury i wilgotności stref, a szczegóły są takie same: wahania wokół 5% nie usuwają zgłoszenia, czujnik bez odczytu baterii działa normalnie, tylko bez alarmu, a słaba bateria sama nie wyłącza czujnika, robi to dopiero cisza dłuższa niż 2 godziny.
- **Opcje**:
  - A: Wszystkich czujników z konfiguracji regulatora, także rezerwowych na listach źródeł. O rozładowanej rezerwie administrator wie, zanim będzie potrzebna. Zgłoszeń może być więcej.
  - B: Tylko czujników używanych w danej chwili. Zgłoszeń jest mniej, ale o rozładowanej rezerwie administrator dowie się dopiero, gdy regulator po nią sięgnie.
  - Rekomendacja: A. Rezerwa jest po to, żeby działała, gdy zawiedzie główny czujnik. Przegrywa, gdy na listach stoją czujniki, na których administratorowi nie zależy: wtedy ich zgłoszenia przeszkadzają.
- **Odpowiedź**: A, wszystkie czujniki z konfiguracji regulatora, także rezerwowe; szczegóły przyjęte bez sprzeciwu
- **Data**: 2026-12-24 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P8 — Nasłonecznienie dla domu czy dla strefy

- **Status**: zamknięte
- **Krok**: analysis
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, analiza przed planem. Nasłonecznienie jest jedną z wielkości z listą źródeł (`context/foundation/prd.md:120`), a żaden dokument nie mówi, czy należy do domu, czy do strefy. Pierwsza wersja tylko zapisuje je do danych, z których regulator będzie się później uczył. Poda je wyliczenie z położenia słońca i pogody albo czujnik światła. Czujnika światła żadna strefa dziś nie ma. Czy nasłonecznienie ma być jedno dla domu, czy osobne dla stref?
- **Opcje**:
  - A: Jedno dla domu. Administrator ustawia jedną listę źródeł. Wyliczenie ze słońca i pogody pasuje wprost, bo dotyczy całej okolicy. Czujnik światła z jednego pokoju opisuje wtedy cały dom, także pokoje po drugiej stronie.
  - B: Osobne dla każdej strefy. Czujnik światła opisuje tylko swoją strefę, więc dane pokażą różnice między stronami domu. Każda strefa ma osobną listę, także gdy wszystkie korzystają z tego samego wyliczenia.
  - C: Jedno dla domu, a strefa może mieć własne. Strefa bez własnego czujnika bierze wartość domu. Konfiguracja jest krótka, a czujnik w pokoju nie zniekształca danych innych stref. Dochodzi dodatkowa reguła, więcej kodu i testów.
  - Rekomendacja: A. Czujników światła w strefach nie ma, wyliczenie i tak jest wspólne, a własną listę strefy da się dodać później bez zmiany tego, co już ustawione. Przegrywa, gdy właściciel niedługo postawi czujnik światła w pokoju: jego dane będą wtedy opisywać cały dom.
- **Odpowiedź**: A, jedno dla domu
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: analysis.md: Kryteria akceptacji

### P9 — Po czym poznać, że czujnik żyje

- **Status**: zamknięte
- **Krok**: plan
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przed planem. Ustalono limit ciszy 2 godziny i liczenie świeżości z czasu raportu. Badanie Home Assistant 2026.12.2 pokazało, że przy czujniku przez MQTT powtórzona ta sama liczba nie zostawia w Home Assistant żadnego śladu (`context/changes/input-sources/research.md`, punkt 1; sprawdzone w kodzie obrazu, `mqtt/entity.py:2165-2204`). Sprawny czujnik o stałej temperaturze wygląda więc na milczący. Po restarcie Home Assistant albo Zigbee2MQTT jest odwrotnie: martwy czujnik wygląda na żywy, bo stara liczba dostaje nowy czas. Po czym regulator ma poznać, że czujnik żyje? W danych z 7–13 listopada najdłuższa cisza samej temperatury trwała 70 minut, a całego urządzenia, czyli temperatury razem z wilgotnością, 35 minut.
- **Opcje**:
  - A: Po dowolnym odczycie z tego samego urządzenia, np. po zmianie wilgotności. Bez dodatkowych ustawień, fałszywych alarmów jest mniej niż przy samej temperaturze. Po restarcie martwy czujnik wygląda na żywy jeszcze do 2 godzin. Uszkodzona sonda temperatury w urządzeniu, które dalej podaje wilgotność, nie zostanie wykryta przez ciszę.
  - B: Jak A, a dodatkowo administrator może przy czujniku wskazać encję „ostatnio widziany” z Zigbee2MQTT. Wtedy liczy się prawdziwy czas z radia i restart niczego nie fałszuje. Wymaga włączenia tej opcji w Zigbee2MQTT, dodatkowego pola w formularzu, kodu i testów. Nie sprawdzono, jak Zigbee2MQTT pokazuje tę encję.
  - C: Tylko po odczycie samej mierzonej wielkości. Najprostsza reguła, ale sprawny czujnik o stałej temperaturze po 2 godzinach odpada i daje fałszywe zgłoszenie. Po restarcie jak w A.
  - Rekomendacja: A. Działa bez ustawień i na danych właściciela zostawia duży zapas do 2 godzin. Przegrywa, gdy system restartuje się częściej niż co 2 godziny albo urządzenie mierzy tylko jedną wielkość i ta długo się nie zmienia. Pole z opcji B da się dodać później.
- **Odpowiedź**: A, dowolny odczyt z tego samego urządzenia; pole „ostatnio widziany” odłożone
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md

### P10 — Gdzie ustawia się limit ciszy

- **Status**: zamknięte
- **Krok**: plan
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, plan. Czujnik, który milczy dłużej niż 2 godziny, jest nieważny, a ten limit da się zmienić. Gdzie ma się go zmieniać? Dziś każde ustawienie regulatora poza odstępem cyklu można nadać domowi i osobno strefie. W danych z 7–13 listopada najdłuższa cisza całego urządzenia trwała 35 minut. Rozważany czujnik podłogi odzywa się najrzadziej co godzinę (`.dev/pm/smart-regulator-temperatury/PM-032_wynik.md:135`).
- **Opcje**:
  - A: Jeden limit dla całego domu, jedno pole w „Konfiguruj”. Gdy jeden czujnik odzywa się rzadziej, trzeba wydłużyć limit wszystkim, także czujnikom chroniącym strefę przed przegrzaniem. To wyjątek od zasady „dom i strefa”, więc zmieni się zapis w PRD i ADR 0003.
  - B: Limit domu i własny limit wybranego czujnika. W formularzu czujnika dochodzi pole, które można zostawić puste. Rzadki czujnik dostaje dłuższy limit, a reszta zostaje przy 2 godzinach. Dwa miejsca ustawienia, zmienia się formularz i dane czujnika, więcej kodu i testów niż w A.
  - C: Limit domu i własny limit strefy, zgodnie z zasadą innych ustawień. Limit strefy obejmuje czujniki jej pomieszczeń i podłogi, a woda, dwór i nasłonecznienie biorą limit domu. Jeden rzadki czujnik wydłuża limit całej strefie. Więcej kodu i testów niż w A.
  - Rekomendacja: A. 2 godziny wystarczają obecnym czujnikom i rozważanemu czujnikowi podłogi, a pole z B da się dodać później bez przenoszenia danych. Przegrywa, gdy pojawi się czujnik odzywający się rzadziej niż co 2 godziny.
- **Odpowiedź**: A, jeden limit dla całego domu
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md

### P11 — Podział zmiany na fazy

- **Status**: zamknięte
- **Krok**: plan
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, plan. Na ile części podzielić pracę? Każda faza kończy się osobnym commitem za zgodą właściciela. Proponowane fazy: dokumenty (PRD, roadmapa, ADR); reguły oceny czujników i wyboru źródła; listy źródeł w formularzach i czujnik światła; ocena w cyklu z limitem ciszy i progami jakości; zgłoszenia o ciszy i baterii; historia zmian źródła.
- **Opcje**:
  - A: 6 faz, jak wyżej. Błąd w jednej części łatwiej znaleźć i cofnąć. Sześć zgód na commit.
  - B: 5 faz, z historią zmian źródła włączoną do oceny w cyklu. Jedna zgoda mniej, ale ta faza robi się największa, a właśnie z niej skorzysta sterowanie zaworem.
  - Rekomendacja: A. Ocena w cyklu jest podstawą sterowania zaworem, więc lepiej, żeby była mała i osobno sprawdzona. Przegrywa, gdy liczba zgód przeszkadza bardziej niż duża faza.
- **Odpowiedź**: B, 5 faz; historia zmian źródła wchodzi do fazy oceny w cyklu
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md

### P12 — Kiedy znika zgłoszenie o milczącym czujniku

- **Status**: zamknięte
- **Krok**: plan-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd planu (`context/changes/input-sources/reviews/plan-review.md`, uwaga F1). Ustalono, że czujnik milczący ponad 2 godziny ma zgłoszenie w Naprawach, które znika, gdy czujnik się odezwie. W planie jest luka: czujnik milczy 3 godziny i ma zgłoszenie, a potem Home Assistant oznacza go jako „niedostępny”. Plan liczy wtedy czas od nowa, więc zgłoszenie znika, choć czujnik nadal nie działa, i po 2 godzinach wraca jako nowe, także zignorowane. Plan nie mówi też, od kiedy liczyć czas czujnikowi, który podaje zmieniające się liczby niemożliwe, np. −127 °C. Kiedy zgłoszenie ma zniknąć?
- **Opcje**:
  - A: Dopiero po poprawnym, świeżym odczycie. Czas bez poprawnej liczby biegnie od chwili, gdy regulator pierwszy raz to zauważył. Zmiana konfiguracji zaczyna odliczanie nowego zgłoszenia od początku, a istniejące zostaje. Zmienia reguły i testy w fazach 2, 4 i 5.
  - B: Jak w planie. Mniej reguł, ale zgłoszenie potrafi zniknąć bez powodu, a czujnik z niemożliwymi liczbami może nigdy go nie dostać.
  - Rekomendacja: A. Spełnia dosłownie wcześniejszą decyzję, a alarm baterii działa już tak samo. Przegrywa, gdy konfiguracja zmienia się częściej niż co 2 godziny, bo nowe zgłoszenia się wtedy opóźniają.
- **Odpowiedź**: A, zgłoszenie zostaje do poprawnego, świeżego odczytu
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md, reviews/plan-review.md

### P13 — Czy czujnik żyje, gdy odzywa się tylko urządzenie nad nim

- **Status**: zamknięte
- **Krok**: plan-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd planu (uwaga F2). Ustalono, że czujnik żyje, gdy przyszedł dowolny odczyt z tego samego urządzenia. Plan dodał też urządzenie nadrzędne. Przykład: do płytki ESPHome podłączony jest czujnik widoczny w Home Assistant jako osobne urządzenie pod nią. Płytka żyje i podaje siłę sygnału, a czujnik jest martwy: regulator nigdy tego nie zauważy i dalej używa starej liczby. Czy odczyt z urządzenia nadrzędnego ma się liczyć? Nie sprawdzono, czy czujniki w domu właściciela mają urządzenie nadrzędne.
- **Opcje**:
  - A: Nie, liczy się tylko własne urządzenie czujnika. Poziom baterii nadal można brać z urządzenia nadrzędnego. Czujnik wydzielony jako część większego urządzenia, który długo podaje tę samą wartość, może po 2 godzinach fałszywie odpaść. Zmienia fazy 2 i 4 oraz założenia planu.
  - B: Tak, a plan i ADR 0004 opisują koszt. Fałszywych zgłoszeń jest mniej, ale martwy czujnik pod żywym urządzeniem nie wyjdzie na jaw nigdy.
  - Rekomendacja: A. Trzyma się wcześniejszej decyzji, a pomyłka idzie w bezpieczną stronę. Przegrywa przy urządzeniach podzielonych na części, z których jedna długo podaje tę samą wartość.
- **Odpowiedź**: A, liczy się tylko własne urządzenie czujnika
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md, reviews/plan-review.md

### P14 — Czy wartość wyliczona w Home Assistant może uchodzić za pomiar

- **Status**: zamknięte
- **Krok**: plan-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd planu (uwaga F4). Blokada, która zamyka zawór przy przegrzaniu, ma dostawać tylko wartości zmierzone. Home Assistant nie mówi jednak, czy czujnik mierzy, czy podaje wartość wyliczoną: temperatura z serwisu pogody i pomocniki, np. średnia z dwóch czujników, wyglądają tak samo jak prawdziwy czujnik. Co zrobić, gdy administrator wskaże taką encję jako czujnik regulatora?
- **Opcje**:
  - A: Przyjąć ją, a formularz czujnika, założenia planu i ADR 0004 mówią wprost, że będzie traktowana jak pomiar. Pilnuje tego administrator. Zmienia teksty i dokumenty w fazach 1 i 3.
  - B: Odrzucać encje znanych pomocników (szablon, średnia, pochodna, statystyka). Część pomyłek wychodzi w formularzu, ale temperatury z serwisu pogody to nie złapie, celowa średnia z czujników pokoju też odpada, a lista pomocników zostaje w kodzie na stałe. Zmienia formularz, testy i testy ręczne.
  - Rekomendacja: A. Pełnej kontroli i tak nie da się zrobić, a średnia z czujników pokoju bywa celowa. Przegrywa, gdy ktoś poda wyliczoną temperaturę i nie przeczyta opisu: blokada zadziała wtedy na szacunku.
- **Odpowiedź**: A, przyjąć encję, a opis w formularzu, założenia i ADR 0004 mówią, że będzie traktowana jak pomiar
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md, reviews/plan-review.md

### P15 — Sześć poprawek technicznych planu

- **Status**: zamknięte
- **Krok**: plan-review
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd planu. Czy nanieść sześć poprawek technicznych tak, jak rekomenduje przegląd? Pełny opis i drugi wariant każdej: `context/changes/input-sources/reviews/plan-review.md`. (1) Gdy urządzenie ma dwa odczyty baterii i ten słaby chwilowo milknie, alarm zostaje; wynika z ustalenia, że brak odczytu nie usuwa alarmu (F3). (2) Czas odczytu wartości to ostatni odczyt z całego urządzenia; wynika z ustalenia, po czym poznać żywy czujnik (F5). (3) Opis stosu technicznego dostaje zdanie o osobnym małym pliku na historię zmian źródła (F6). (4) Zapis nastawy zachowuje wszystkie inne ustawienia, a jeden istniejący test zmienia oczekiwanie (F7). (5) Opis ukrytego błędnego odczytu wskazuje czujniki przez MQTT jako przykład (F9). (6) Regulator zapomina ostatnie źródło strefy dopiero po jej usunięciu z konfiguracji, a nie przy chwilowym wyłączeniu (F10).
- **Opcje**:
  - A: Nanieść wszystkie sześć. Zmienia `plan.md` i `plan-brief.md`, potem pada pytanie o akceptację planu.
  - B: Omówić je po kolei. Każda dostaje osobne pytanie z dwoma wariantami, a plan czeka.
  - Rekomendacja: A. Dwie poprawki wynikają wprost z decyzji właściciela, a pozostałe cztery usuwają niejasności planu. Przegrywa, gdy właściciel chce przy którejś innego zachowania: najbardziej prawdopodobne jest to przy (1), bo odczyt baterii, który nigdy nie wróci, trzyma wtedy alarm do ręcznego wyłączenia.
- **Odpowiedź**: A, nanieść wszystkie sześć
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: plan.md, reviews/plan-review.md

### P16 — Akceptacja planu źródeł wejść

- **Status**: zamknięte
- **Krok**: akceptacja planu
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`. Plan przeszedł niezależny przegląd z werdyktem „dobry” (SOUND), a przegląd poprawił 15 miejsc, m.in. znikanie zgłoszeń, znak życia i alarm baterii. Plan: `context/changes/input-sources/plan.md`, streszczenie: `context/changes/input-sources/plan-brief.md`. Pięć faz: dokumenty; reguły oceny czujników; listy źródeł w formularzach; ocena w cyklu z historią zmian źródła; zgłoszenia o ciszy i baterii. Założenia, których właściciel nie wypowiedział sam: próg baterii 5% jest stały, a alarm znika od 20%; czujnik światła w luksach jest na razie odrzucany, przyjmowany tylko w W/m²; czujnik ma jedną rolę, pomieszczenie albo listę jednej wielkości; kolejność listy zmienia się przez odznaczenie i ponowne wybranie, bez przeciągania; historia trzyma ostatnie 1000 zmian i nie widać jej jeszcze w panelu. Znany koszt: po restarcie Home Assistant, ponownym połączeniu z brokerem MQTT i przeładowaniu integracji czujnika martwy czujnik uchodzi za żywy jeszcze do 2 godzin. Czy przyjmujesz plan razem z tymi założeniami?
- **Opcje**:
  - A: Akceptacja. Rusza implementacja od fazy 1, czyli dokumentów (PRD, roadmapa, opis stosu, ADR). Każda faza kończy się osobnym pytaniem o commit.
  - B: Poprawki. Treść poprawek wraca do planu, potem jest ponowny przegląd planu i to samo pytanie.
  - C: Powrót do analizy. Zmienia się cel albo zakres, a plan czeka.
  - Rekomendacja: A. Przegląd nie zostawił otwartych uwag. Przegrywa, gdy któreś z założeń nie pasuje właścicielowi, najprędzej odrzucanie czujnika w luksach, jeśli taki czujnik ma być wkrótce podłączony.
- **Odpowiedź**: akceptacja
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P17 — Commit dokumentów

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 1 z 5: dokumenty. Czy dokumenty zgadzają się z decyzjami właściciela i można je zacommitować? Wiadomość: „docs(input-sources): Record input source decisions in PRD, roadmap and ADR (p1)” z ośmioma punktami, po jednym na każdy zmieniony dokument i folder zmiany (pełna treść pokazana w sesji). Pliki (18): `context/foundation/` prd.md, roadmap.md, tech-stack.md; `docs/adr/` 0001, 0002, 0003, 0004; `context/changes/input-sources/` change.md, analysis.md, research.md, plan.md, plan-brief.md, reviews/plan-review.md i pięć plików z evidence.
- **Opcje**:
  - A: Commituj. Powstaje lokalny commit na `main`, bez push, i rusza kod reguł oceny czujników.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić w dokumentach, a commit czeka.
  - Rekomendacja: A. Zmiany w dokumentach zgadzają się z zapisanymi decyzjami. Przegrywa, gdy właściciel po lekturze ADR 0004 widzi zdanie, z którym się nie zgadza.
- **Odpowiedź**: A, commituj; dokumenty zgodne z decyzjami
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P18 — Commit reguł oceny czujników

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 2 z 5: reguły oceny czujników i wyboru źródła. Czy zacommitować? Sprawdzono w sesji: kod przeczytany, cały zestaw 1165 testów zielony. Wiadomość: „feat(input-sources): Add sensor evaluation and source selection rules (p2)” z sześcioma punktami (pełna treść pokazana w sesji). Pliki (7): `custom_components/predictive_regulator/inputs.py`, `tests/test_inputs.py`, `tests/test_package.py`, `context/changes/input-sources/plan.md` i trzy pliki z `context/changes/input-sources/evidence/`.
- **Opcje**:
  - A: Commituj. Lokalny commit na `main`, bez push, i rusza praca nad listami źródeł w formularzach.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić, a commit czeka.
  - Rekomendacja: A. Kod jest sprawdzony i nie jest jeszcze do niczego podłączony. Przegrywa, gdy właściciel chce przed commitem sam przejrzeć kod.
- **Odpowiedź**: A, commituj
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P19 — Lista źródeł zmieniona w tym czasie w innym oknie

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd fazy 3 z 5, listy źródeł w formularzach (`context/changes/input-sources/reviews/impl-review-phase-3.md`, uwaga F1). Formularz zapisuje całą listę tak, jak pokazał ją przy otwarciu. Przykład sprawdzony w kontenerze: ta sama strefa jest otwarta w dwóch oknach. W drugim zapisano dwa czujniki podłogi, w pierwszym zmieniono tylko nazwę strefy. Po zapisie pierwszego okna cała lista podłogi znika, bez błędu i bez zgłoszenia. Tak samo jest z listami domu. Czy formularz ma przed tym chronić?
- **Opcje**:
  - A: Chronić. Lista, której administrator nie ruszył, zostaje taka, jak jest teraz zapisana. Tak działa już formularz parametrów. Gdy dwie osoby zmienią tę samą listę, nadal wygrywa ostatni zapis. Zmienia `config_flow.py` i testy formularzy, potem krótki przegląd poprawki.
  - B: Zostawić jako przyjęte ryzyko. Bez nowego kodu, tak samo działają dziś pola obiegu w strefie i urządzeń w pomieszczeniu. Utrata listy zostaje niewidoczna.
  - Rekomendacja: A. Lista znika po cichu, a wzorzec ochrony już jest w kodzie. Przegrywa, gdy instalację konfiguruje jedna osoba w jednym oknie: wtedy to kod na przypadek, który nie wystąpi.
- **Odpowiedź**: A, chronić listę, której administrator nie ruszył
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-3.md: Findings

### P20 — Trzy drobne uwagi z przeglądu formularzy

- **Status**: zamknięte
- **Krok**: phase-review p3
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd fazy 3 z 5, listy źródeł w formularzach. Czy przyjąć rekomendacje do trzech drobnych uwag? Pełny opis i drugi wariant każdej: `context/changes/input-sources/reviews/impl-review-phase-3.md`. (1) Gdy uszkodzone dane przypisują czujnik i do pomieszczenia, i do listy, formularz pomieszczenia odmawia zapisu, nawet zmiany nazwy, dopóki czujnik nie zejdzie z listy: zostawić odmowę i dodać test (F5). (2) Zgłoszenie o pominiętym czujniku radzi otworzyć i zapisać formularz, a przy wyłączonej albo usuniętej encji to nic nie daje: dopisać, żeby naprawić zgłoszenie samego czujnika albo zdjąć go z listy (F6). (3) Dwa parametry w kodzie niczego dziś nie zmieniają, ale są zgodne z planem i sąsiednimi formularzami: zostawić (F12).
- **Opcje**:
  - A: Przyjąć wszystkie trzy. Zmienia testy i tekst jednego rodzaju zgłoszeń w `en.json`.
  - B: Omówić je po kolei. Każda dostaje osobne pytanie z dwoma wariantami.
  - Rekomendacja: A. Zachowanie zmienia się tylko w tekście zgłoszenia, na bardziej pomocny. Przegrywa, gdy właściciel woli, żeby przy podwójnie przypisanym czujniku dało się od razu zmienić nazwę pomieszczenia.
- **Odpowiedź**: A, przyjąć wszystkie trzy rekomendacje
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-3.md: Findings

### P21 — Commit list źródeł w formularzach

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 3 z 5: listy źródeł w formularzach i czujnik nasłonecznienia. Czy zacommitować? Sprawdzono: lint, typy i 1304 testy zielone, przegląd fazy bez otwartych uwag, test w panelu testowego HA zaliczony w całości (`context/changes/input-sources/evidence/manual-panel-test-phase3-2026-12-25.md`). Wiadomość: „feat(input-sources): Add source lists to the forms and a solar irradiance sensor (p3)” z siedmioma punktami (pełna treść w `orkiestrator.md`, „Proponowana wiadomość commita fazy 3”, i w sesji). Pliki (25): 8 z `custom_components/predictive_regulator/`, 6 z `tests/`, a z `context/changes/input-sources/`: `plan.md`, `change.md`, `reviews/impl-review-phase-3.md` i 8 plików z `evidence/`.
- **Opcje**:
  - A: Commituj. Lokalny commit na `main`, bez push, i rusza praca nad oceną czujników w cyklu regulatora.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić, a commit czeka.
  - Rekomendacja: A. Kod jest przejrzany i sprawdzony w panelu. Przegrywa, gdy właściciel chce, żeby listy wyboru od razu ukrywały czujniki zajęte gdzie indziej: dziś formularz mówi o tym dopiero przy zapisie.
- **Odpowiedź**: A, commituj
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P22 — Uszkodzony plik historii zmian źródła

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: tester-panelu-p4 klika w testowym HA ustawienia limitu ciszy i zwykły zapis historii; żadna opcja nie zmienia tych zachowań, bo dotyczą tylko pliku uszkodzonego, a poprawka rusza dopiero po jego powrocie
- **Pytanie**: Zmiana `input-sources`, faza 4 z 5, ocena czujników w cyklu. Regulator zapisuje w osobnym pliku ostatnie 1000 zmian źródła, czyli kiedy przeszedł z jednego czujnika na drugi. Co ma zrobić, gdy w tym pliku jest zły wpis? Dziś zaczyna od pustej historii, a pierwszy zapis kasuje stary plik bez kopii (`custom_components/predictive_regulator/source_history.py:247-256`). W próbie z 999 dobrymi wpisami i jednym złym został jeden wpis, i to o zmianie, której nie było. Regulator sam takiego pliku nie zapisze. Powstanie po ręcznej edycji albo po powrocie do starszej wersji integracji. Sterowania to nie dotyka. Plan i ADR 0004 mówią o pustej historii, a o losie starego pliku milczą (`context/changes/input-sources/reviews/impl-review-phase-4.md`, uwaga F1).
- **Opcje**:
  - A: Odłożyć kopię złego pliku pod nazwą z dopiskiem i czasem, podać ją w dzienniku i zacząć od pustej historii. Tak działa już plik parametrów. Fałszywy pierwszy wpis zostaje. Zmienia `source_history.py`, być może `parameter_store.py`, testy i zdanie w ADR 0004.
  - B: Pomijać tylko złe wpisy, a resztę historii zachować. Złe wpisy giną bez kopii, a kodu jest więcej. Zmienia `source_history.py`, testy, plan i ADR 0004.
  - C: Zostawić jak jest i dopisać utratę historii do ADR 0004. Bez nowego kodu.
  - Rekomendacja: A. Nic nie ginie, a wzorzec jest w sąsiednim pliku. Przegrywa, gdy historia ma trwać bez przerwy mimo złego wpisu (wtedy B) albo gdy nie jest warta dodatkowego kodu (wtedy C).
- **Odpowiedź**: A, odłożyć kopię pliku
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md: Decyzja, punkt 19; reviews/impl-review-phase-4.md: Findings

### P23 — Wspólny pomocnik testów, który wstrzymuje zapis na dysk

- **Status**: zamknięte
- **Krok**: phase-review p4
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 4 z 5, ocena czujników w cyklu. Testy zapisu na dysk używają pomocnika, który zatrzymuje zapis w połowie, żeby sprawdzić przeładowanie i usunięcie w tym momencie. Prawie taka sama klasa stoi dziś w dwóch plikach: `tests/test_source_history.py:173` i `tests/test_parameter_store.py:75`. Reguła repo każe trzymać wspólne fikstury w `tests/conftest.py`, ale cztery starsze pliki testów też mają własne kopie pomocników (`context/changes/input-sources/reviews/impl-review-phase-4.md`, uwaga F8). Czy przenieść tę klasę teraz? Działania regulatora to nie zmienia.
- **Opcje**:
  - A: Zostawić dwie kopie, a porządek zrobić osobno dla wszystkich plików testów. Teraz nic się nie zmienia.
  - B: Przenieść klasę teraz, razem z poprawką pliku historii. Zmienia `tests/conftest.py`, `tests/test_source_history.py` i `tests/test_parameter_store.py`.
  - Rekomendacja: A. Ta zmiana dotyczy czujników, a porządek w jednym miejscu nie usuwa pozostałych kopii. Przegrywa, gdy faza 5 potrzebuje trzeciej kopii tej klasy.
- **Odpowiedź**: A, zostawić dwie kopie
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: reviews/impl-review-phase-4.md: Findings

### P24 — Commit oceny czujników w cyklu

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 4 z 5: regulator w każdym cyklu ocenia czujniki i wybiera źródła, ma limit ciszy i progi jakości i zapisuje historię zmian źródła. Czy zacommitować? Sprawdzono: lint, typy i 1441 testów zielone, przegląd fazy i przegląd poprawki bez otwartych uwag, test w panelu testowego HA zaliczony (`context/changes/input-sources/evidence/manual-panel-test-phase4-2026-12-25.md`). Odłożenia uszkodzonego pliku historii nie sprawdzono jeszcze w działającym testowym HA, tylko w testach; dojdzie do testu fazy 5. Wiadomość: „feat(input-sources): Evaluate the inputs in the cycle and keep a history of source changes (p4)” z siedmioma punktami (pełna treść pokazana w sesji). Pliki (29): 9 z `custom_components/predictive_regulator/`, 7 z `tests/`, `docs/adr/0004-ocena-czujnikow-i-zrodel-wejsc.md`, a z `context/changes/input-sources/`: `plan.md`, `reviews/impl-review-phase-4.md` i 10 plików z `evidence/`.
- **Opcje**:
  - A: Commituj. Lokalny commit na `main`, bez push, i rusza praca nad zgłoszeniami o ciszy i baterii.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić, a commit czeka.
  - Rekomendacja: A. Kod jest przejrzany i sprawdzony w panelu, a następna faza na nim stoi. Przegrywa, gdy właściciel chce najpierw zobaczyć odłożenie uszkodzonego pliku w działającym testowym HA.
- **Odpowiedź**: A, commituj
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P25 — Commit zgłoszeń o ciszy i baterii

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, faza 5 z 5: Naprawy pokazują czujnik, który milczy dłużej niż limit, i czujnik z baterią poniżej 5%. Czy zacommitować? Sprawdzono: lint, typy i 1502 testy zielone, test w panelu testowego HA zaliczony razem z uszkodzonym plikiem historii (`context/changes/input-sources/evidence/manual-panel-test-phase5-2026-12-25.md`). Osobnego przeglądu tej fazy jeszcze nie było: plan przewiduje go po całości, więc ewentualne poprawki będą w osobnym commicie. Wiadomość: „feat(input-sources): Report silent sensors and low batteries as repair issues (p5)” z czterema punktami (pełna treść pokazana w sesji). Pliki (13): 4 z `custom_components/predictive_regulator/`, 4 z `tests/`, a z `context/changes/input-sources/`: `plan.md` i 4 pliki z `evidence/`.
- **Opcje**:
  - A: Commituj. Lokalny commit na `main`, bez push, i rusza przegląd całej zmiany.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić, a commit i przegląd czekają.
  - Rekomendacja: A. Zachowanie jest potwierdzone testami i w panelu, a przegląd całości ogląda gotowe commity. Przegrywa, gdy właściciel chce mieć poprawki z przeglądu w tym samym commicie co zgłoszenia.
- **Odpowiedź**: A, commituj
- **Data**: 2026-12-25 zadano, 2026-12-25 odpowiedziano
- **Zapisano w**: —

### P26 — Zgłoszenie o milczącym czujniku pojawia się za wcześnie

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, wszystkie pięć faz gotowe, przegląd całości (`context/changes/input-sources/reviews/impl-review.md`, uwaga F1). Regulator zgłasza w Naprawach czujnik, który nie daje odczytu dłużej niż limit ciszy, domyślnie 2 godziny. Przegląd znalazł przypadek, w którym zgłoszenie przychodzi od razu: temperatura przechodzi na „niedostępny”, a inna encja tego samego urządzenia, np. bateria, od godzin się nie odzywała. W próbie zgłoszenie „dłużej niż 120 min” powstało 5 minut po ostatnim dobrym odczycie. Wybór źródła działa dobrze, chodzi tylko o zgłoszenie. PRD (FR-037) i ADR 0004 każą liczyć limit od chwili, gdy zabrakło liczby. Czy poprawić regułę?
- **Opcje**:
  - A: Poprawić. Gdy czujnik nie ma liczby, liczy się tylko czas bez liczby. Zmienia `inputs.py`, `tests/test_inputs.py` i `tests/test_sensor_issues.py`.
  - B: Zostawić i opisać w ADR 0004 i PRD. Krótka przerwa w łączności może wtedy dać nieprawdziwe zgłoszenie, które zniknie po powrocie odczytu.
  - Rekomendacja: A. To zgodne z PRD i ADR, a próba na kopii usunęła błąd przy zielonym zestawie testów. Przegrywa, gdy czujnik milczał prawie cały limit i dopiero wtedy stał się niedostępny: zgłoszenie przyjdzie do 2 godzin później.
- **Odpowiedź**: A, liczyć czas od braku liczby
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P27 — Test dwóch zmian nastawy pod rząd

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd całości (`context/changes/input-sources/reviews/impl-review.md`, uwaga F4). Test „dwie zmiany nastawy pod rząd” (`tests/test_services.py:389`) czasem pada, gdy komputer jest obciążony: 8 razy na 60 i 4 razy na 100, a bez obciążenia ani razu na 100. Powód: każda zmiana nastawy przeładowuje regulator, a druga, wysłana w trakcie przeładowania, dostaje jawną odmowę „regulator nie jest załadowany”. Regulator działał tak już przed tą zmianą, a nowy odczyt pliku historii tylko wydłużył przeładowanie w teście. Co z tym zrobić?
- **Opcje**:
  - A: Poprawić test. Ma sprawdzać jawną odmowę w trakcie przeładowania i to, że po nim wygrywa ostatnia nastawa. Zmienia tylko `tests/test_services.py`. Odmowa w działaniu zostaje.
  - B: Zmienić działanie. Akcja czeka na koniec przeładowania i dopiero wtedy zapisuje nastawę. Zmienia `__init__.py` i testy, wychodzi poza zakres tej zmiany, a ryzyka zakleszczenia nie sprawdzono.
  - Rekomendacja: A. Test zacznie mówić prawdę o działaniu, a odmowa jest widoczna dla wywołującego. Przegrywa, gdy automatyzacje mają zmieniać nastawę dwa razy w ciągu sekundy i obie zmiany muszą przejść.
- **Odpowiedź**: A, poprawić tylko test nastawy
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P28 — Pięć uzupełnień dokumentów po przeglądzie całości

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd całości (`context/changes/input-sources/reviews/impl-review.md`). W pięciu miejscach dokumenty nie mówią tego, co regulator robi. Czy je uzupełnić? (1) ADR 0004: gdy regulator nie wystartuje, zgłoszenia czujników zostają do udanego startu, bo ich usunięcie skasowałoby „Ignoruj” (F7, z jednym testem). (2) ADR 0004: powrót do starszej wersji gubi też limit ciszy i progi jakości, a po usunięciu wpisu w starszej wersji zostaje plik historii (F8). (3) ADR 0002 i 0004: martwa pozycja listy wypada sama i nie wyklucza strefy ani obiegu, a przy dwóch rolach czujnika wygrywa pomieszczenie (F9). (4) PRD, FR-038: alarm baterii znika też, gdy czujnik bez procentów mówi „w porządku” i gdy nie ma już encji baterii (F10). (5) Roadmapa, S-06: wykrywanie czujnika bez stanu już działa, zostaje tylko zachowanie strefy (F11).
- **Opcje**:
  - A: Nanieść wszystkie pięć. Zmienia ADR 0002 i 0004, PRD, roadmapę i dodaje jeden test. Działanie bez zmian.
  - B: Omówić po kolei. Każde uzupełnienie dostaje osobne pytanie.
  - Rekomendacja: A. Każde opisuje zachowanie już przyjęte albo wynikające z przyjętych decyzji. Przegrywa, gdy właściciel chce, żeby zgłoszenia czujników znikały, kiedy regulator nie wystartuje.
- **Odpowiedź**: A, uzupełnić wszystkie pięć
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P29 — Trzy drobne zachowania po przeglądzie całości

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd całości (`context/changes/input-sources/reviews/impl-review.md`). Zostały trzy drobne zachowania. (1) Zgłoszenie o milczącym czujniku podaje bieżący limit ciszy. Gdy administrator wydłuży limit z 2 do 48 godzin, trwające zgłoszenie mówi „dłużej niż 2880 min”, choć czujnik milczy 2 godziny (F12). (2) Cofnięcie zegara systemu o kilka godzin opóźnia zgłoszenie o ciszy o tyle samo. Zmiana czasu na zimowy tego nie wywołuje (F13). (3) Usunięcie regulatora zaraz po nieudanym starcie, przy dysku wolniejszym niż 10 sekund, może zostawić plik z pustą historią. Przeglądowi udało się to wywołać tylko sztucznym błędem (F14). Które poprawić?
- **Opcje**:
  - A: Poprawić tekst zgłoszenia, a cofnięty zegar i pozostawiony plik przyjąć jako ryzyko. Zmienia `translations/en.json` i test tekstów.
  - B: Poprawić wszystkie trzy. Zmienia dodatkowo `inputs.py`, `__init__.py` i testy.
  - Rekomendacja: A. Nieprawdziwy tekst administrator zobaczy, a pozostałe dwa przypadki są bardzo rzadkie i nie dotykają sterowania. Przegrywa, gdy zegar serwera bywa cofany o godziny.
- **Odpowiedź**: A, tylko tekst zgłoszenia
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P30 — Zlecenie poprawek po przeglądzie całości

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, przegląd całości rozstrzygnięty. Czy zlecić poprawki w tym zakresie? Wchodzi osiem rzeczy: zgłoszenie o milczącym czujniku liczy czas od braku liczby (F1), test dwóch zmian nastawy (F4), pięć uzupełnień dokumentów z jednym testem (F7–F11) i tekst zgłoszenia o ciszy (F12). Przebieg: krótki plan poprawek, jego przegląd, implementacja i przegląd samych poprawek, każdy krok u innego wykonawcy, najwyżej trzy rundy. Pliki: `inputs.py`, `translations/en.json`, `tests/test_inputs.py`, `tests/test_sensor_issues.py`, `tests/test_services.py`, `tests/test_package.py`, ADR 0002 i 0004, PRD, roadmapa i `plan.md`. Na końcu jeden commit po osobnej zgodzie, razem z czterema poprawkami, które recenzent już naniósł.
- **Opcje**:
  - A: Zlecić poprawki w tym zakresie. Pytanie wróci tylko przy czymś spoza listy i przy commicie.
  - B: Zmienić zakres. Właściciel pisze, co dodać albo wyjąć.
  - Rekomendacja: A. Zakres to dokładnie podjęte decyzje. Przegrywa, gdy właściciel chce pominąć osobny plan poprawek i oddać go od razu do kodu: byłoby szybciej, ale bez sprawdzenia brzmień dokumentów przed zapisem.
- **Odpowiedź**: A, zlecić poprawki w tym zakresie
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P31 — Zapis w ADR o późniejszym zgłoszeniu milczącego czujnika

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, plan poprawek po przeglądzie całości (`context/changes/input-sources/reviews/plan-review.md`, uwaga F1). Zdecydowano, że zgłoszenie o milczącym czujniku liczy czas od chwili, gdy zabrakło liczby. Skutek uboczny: czujnik odezwał się ostatnio o 10:00, o 11:55 stał się niedostępny, a zgłoszenie przyjdzie około 14:00 zamiast tuż po 12:00. Plan twierdzi, że ADR 0004 i PRD już to opisują, a przegląd planu wykazał, że nie. Gdzie to zapisać?
- **Opcje**:
  - A: Jeden punkt w konsekwencjach ADR 0004: „Czujnik, który milczał krócej niż limit i dopiero wtedy stał się niedostępny, dostaje zgłoszenie do jednego limitu później. Bez poprawnej liczby liczy się tylko czas jej braku, a nie wcześniejsza cisza.” Zmienia plan i ADR 0004, PRD zostaje ogólniejsze.
  - B: Rozdzielić oba przypadki w ADR 0004 i w wymaganiu PRD (FR-037). Zmienia plan, ADR 0004 i zaakceptowane wymaganie.
  - C: Nie zapisywać. Po archiwizacji planu to działanie będzie wyglądało na błąd.
  - Rekomendacja: A. Skutek jest zapisany tam, gdzie stoją inne konsekwencje decyzji, a wymaganie się nie zmienia. Przegrywa, gdy PRD ma opisywać każdy przypadek dosłownie.
- **Odpowiedź**: A, punkt w ADR 0004
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P32 — Encja ukryta w nowym zdaniu roadmapy

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, plan poprawek po przeglądzie całości (`context/changes/input-sources/reviews/plan-review.md`, uwaga F2). Plan każe wpisać do roadmapy, przy kawałku o strefach (S-06), że czujnik z ukrytą encją regulator traktuje jak czujnik bez odczytu. To nieprawda: ukrycie encji w Home Assistant dotyczy tylko widoku, a jej stan jest normalny, więc taki czujnik działa. Bez odczytu jest dopiero czujnik, którego encja nie ma stanu albo jest niedostępna. Czy poprawić to zdanie?
- **Opcje**:
  - A: Poprawić. Zdanie mówi o encji bez stanu albo niedostępnej, na przykład dlatego, że jej integracja się nie załadowała. Zmienia plan, a potem roadmapę.
  - B: Zostawić wzmiankę o encji ukrytej, tak jak w ADR 0002 i w roadmapie przy S-05. Plan następnego kawałka wyjdzie wtedy od nieprawdziwego założenia.
  - Rekomendacja: A. Zdanie będzie zgodne z działaniem. Przegrywa, gdy ważniejsze jest to samo słownictwo w całej roadmapie: dwa starsze miejsca z tym samym błędem są poza tymi poprawkami i zostaną bez zmian.
- **Odpowiedź**: A, pisać o encji bez stanu
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P33 — Opisy dwóch przyjętych ryzyk w planie

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, plan poprawek po przeglądzie całości (`context/changes/input-sources/reviews/plan-review.md`, uwaga F3). Przyjęto jako ryzyko dwa rzadkie przypadki, a plan opisuje je niedokładnie. Pierwszy: cofnięcie zegara serwera o godziny nie tylko opóźnia zgłoszenie o milczącym czujniku. Może też usunąć trwające zgłoszenie razem z wyborem „Ignoruj”, a ono wróci później jako nowe. Drugi: pusty plik historii może zostać po usunięciu regulatora, gdy start się nie udał, a dysk jest bardzo wolny. Plan pisze, że nie jest znany błąd startu, który do tego prowadzi, a kod parametrów taki przerwany start przewiduje. Nadal potrzebne są naraz uszkodzony plik historii i strefa do usunięcia. Czy poprawić opisy, czy wrócić do decyzji?
- **Opcje**:
  - A: Poprawić oba opisy w planie, a ryzyko zostawić przyjęte. Zmienia tylko `plan.md`.
  - B: Zostawić opisy bez zmian. Późniejszy przegląd może zgłosić te skutki od nowa.
  - C: Wrócić do decyzji i zabezpieczyć kod przed cofniętym zegarem albo pozostawionym plikiem. Zmienia dodatkowo `inputs.py` albo `__init__.py` i testy.
  - Rekomendacja: A. Oba przypadki nadal są bardzo rzadkie i nie dotykają sterowania, a opis będzie prawdziwy. Przegrywa, gdy zniknięcie wyboru „Ignoruj” po cofnięciu zegara jest nie do przyjęcia: wtedy właściwa jest C.
- **Odpowiedź**: A, poprawić opisy ryzyk w planie
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P34 — Dwie drobne poprawki w teście zmiany nastawy

- **Status**: zamknięte
- **Krok**: fix-loop
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, poprawki po przeglądzie całości są gotowe i sprawdzone, także w panelu testowego HA. Przegląd poprawek znalazł dwie drobne rzeczy w nowym teście zmiany nastawy w trakcie przeładowania (`tests/test_services.py`, uwagi F15 i F16 w `context/changes/input-sources/reviews/impl-review.md`). Pierwsza: gdyby ktoś kiedyś zmienił akcję tak, żeby czekała na koniec przeładowania, test zawiśnie zamiast paść. Druga: komentarz przy sprzątaniu mówi nieprawdę, a po niepowodzeniu testu czasem pojawia się obok drugi, mylący błąd. Dziś test przechodzi. Poprawić to przed commitem?
- **Opcje**:
  - A: Poprawić teraz. Limit czasu obejmie też drugie wywołanie, a sprzątanie poczeka na koniec startu. Kilka linii w `tests/test_services.py`.
  - B: Zostawić na później. Obie rzeczy trafią na listę `follow-ups/review-fixes.md`, commit idzie od razu.
  - Rekomendacja: A. Poprawka jest mała, a zawieszony test długo się diagnozuje. Przegrywa, gdy ważniejszy jest szybki commit: na dzisiejszym kodzie żadna z tych rzeczy nie szkodzi.
- **Odpowiedź**: A, poprawić test teraz
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: petla-poprawek.md: Decyzje właściciela

### P35 — Commit poprawek po przeglądzie całości

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources`, poprawki po przeglądzie wszystkich pięciu faz. Czy zacommitować? Zgłoszenie o milczącym czujniku nie przychodzi już za wcześnie, jego tekst nie podaje nieprawdziwego czasu, a dokumenty opisują faktyczne działanie. Sprawdzono: lint, typy i 1517 testów zielone, przegląd poprawek bez otwartych uwag, test w panelu testowego HA zaliczony (`context/changes/input-sources/evidence/manual-panel-test-phase6-2026-12-26.md`). Wiadomość: „fix(input-sources): Apply the review fixes (p6)” z sześcioma punktami (pełna treść pokazana w sesji). Pliki (23): 4 z `custom_components/predictive_regulator/`, 5 z `tests/`, 2 z `docs/adr/`, 2 z `context/foundation/`, a z `context/changes/input-sources/`: `plan.md`, `plan-brief.md`, `change.md`, 2 z `reviews/` i 5 z `evidence/`.
- **Opcje**:
  - A: Commituj. Lokalny commit na `main`, bez push, i rusza samoprzegląd gałęzi.
  - B: Najpierw poprawki. Właściciel pisze, co zmienić, a commit czeka.
  - Rekomendacja: A. Zakres to dokładnie zatwierdzone poprawki. Przegrywa, gdy właściciel chce najpierw sam przeczytać nowe zdania w ADR i PRD.
- **Odpowiedź**: A, commituj
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: —

### P36 — Czujniki do całodziennej obserwacji testowego HA

- **Status**: zamknięte
- **Krok**: pre-mr
- **Rodzaj**: decyzja
- **Praca w toku**: samoprzeglad zapisuje raport samoprzeglądu i dowody w raporcie przeglądu; żadna opcja tego nie zmienia, bo dotyczą tylko konfiguracji testowego HA poza gitem
- **Pytanie**: Właściciel chce, żeby testowe HA (`termostat-ha-dev`, `http://localhost:18123`) działało cały dzień i obserwowało regulator z nowym kodem zmiany `input-sources`. Działa od 2026-12-26 20:54, ale po testach ma przywróconą starą konfigurację: żadna strefa, obieg ani dom nie ma listy źródeł, a pliku historii zmian źródła nie ma. Regulator nie ma więc czego przełączać. Czy dodać na czas obserwacji czujniki, które się zmieniają i czasem milkną?
- **Opcje**:
  - A: Dodać czujniki testowe. Tester zakłada w panelu kilka zmiennych czujników, w tym jeden, który co jakiś czas staje się niedostępny, i wpisuje je na listy źródeł. Wymaga krótkiego zatrzymania testowego HA na kopię konfiguracji. Zmienia tylko `.dev/ha-dev/config`, poza gitem.
  - B: Zostawić bez zmian. Obserwacja pokaże stabilność cyklu i dziennika oraz zgłoszenia o czujnikach, ale nie wybór źródeł ani historię.
  - Rekomendacja: A. Bez list źródeł dzień obserwacji nie dotknie najważniejszej części tej zmiany. Przegrywa, gdy właściciel chce sprawdzić tylko, czy regulator działa długo bez błędów.
- **Odpowiedź**: wycofane bez odpowiedzi: pytanie padło w części rozmowy, którą właściciel cofnął. Wraca, gdy właściciel wróci do obserwacji testowego HA
- **Data**: 2026-12-26 zadano
- **Zapisano w**: —

### P37 — Commit końcowych dokumentów zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources` (podmienialne źródła wejść): cały kod jest zacommitowany lokalnie na `main`, ostatni commit f647714. Zostało sześć plików z zapisem zmiany w `context/changes/input-sources/`: `plan.md`, `orkiestrator.md`, `petla-poprawek.md`, `pytania.md`, `reviews/impl-review.md` i `reviews/pre-mr.md`. Bez tego commita archiwizacja zmiany się zatrzyma. Czy zacommitować je lokalnie z wiadomością „docs(input-sources): Record the skipped self-review and the final state” i pięcioma punktami (pełna treść pokazana w sesji)?
- **Opcje**:
  - A: Zacommitować te sześć plików, bez push. Potem właściciel dostaje komendę push z całą zmianą.
  - B: Nie commitować. Kod można wypchnąć od razu, ale przed archiwizacją ten commit i tak będzie potrzebny.
  - Rekomendacja: A. Jeden push obejmie wtedy całą zmianę, a commit nie dotyka kodu. Przegrywa, gdy właściciel chce jeszcze coś dołożyć do tej zmiany.
- **Odpowiedź**: A, commituj dokumenty
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: —

### P38 — Gotowe do wystawienia: input-sources

- **Status**: zamknięte
- **Krok**: gotowe
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Werdykt push: TAK dla repo `/Users/artkoz8/Projects/HA/termostat`, gałąź `main`. Zmiana `input-sources` (podmienialne źródła wejść regulatora) jest zacommitowana w całości: siedem commitów od 47494e6 do 284ff76. Na `origin/main` nie ma commitów, których brakuje lokalnie, według zapisu w lokalnym repo (ostatni `git fetch` 2026-12-23 08:40). Bramki: pominięte (repo nie ma pliku pre-push). Samoprzegląd pominięty: praca wprost na gałęzi docelowej main. Komenda dla właściciela: `git push origin main:main`. Czy zmiana jest wypchnięta?
- **Opcje**:
  - A: Wypchnięte. Koniec pracy orkiestratora. Następny krok to archiwizacja: `/10x:11x-archive input-sources`.
  - B: Zmiana w kodzie. Właściciel mówi, co poprawić, a orkiestrator wraca do kroków. Pliki zależą od poprawki.
  - Rekomendacja: A. Wszystkie fazy są zrobione, przejrzane i sprawdzone w testowym HA. Po wypchnięciu historię zmienia się tylko nowym commitem. Przegrywa, gdy właściciel chce najpierw sam przeczytać kod albo poobserwować regulator dłużej w testowym HA.
- **Odpowiedź**: A, wypchnięte: właściciel wykonał `git push origin main:main`, 5bf7d7c..284ff76
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: —

### P39 — Commit raportu i archiwizacja zmiany

- **Status**: zamknięte
- **Krok**: commit
- **Rodzaj**: decyzja
- **Praca w toku**: nikt nie pracuje
- **Pytanie**: Zmiana `input-sources` jest wypchnięta. Archiwizacja wymaga czystego folderu zmiany i raportu przeglądu dla commita z poprawkami f647714. Raport już jest, bez uwag (`reviews/impl-review-phase-6.md`). Czy zrobić dwa lokalne commity na `main`? Pierwszy: „docs(input-sources): Record the review of the fixes and the final state”, 4 pliki z `context/changes/input-sources/`: `orkiestrator.md`, `pytania.md`, `reviews/impl-review-phase-6.md`, `evidence/wyniki-weryfikacji.jsonl`. Drugi: „chore(archive): close input-sources”, czyli przeniesienie folderu do `context/archive/2026-12-24-input-sources/`, status `archived` i pozycja S-03 roadmapy oznaczona jako zrobiona.
- **Opcje**:
  - A: Zrobić oba commity, bez push. Potem właściciel dostaje komendę push.
  - B: Nie archiwizować jeszcze. Folder zostaje w aktywnych zmianach, a pliki niezacommitowane.
  - Rekomendacja: A. Kod jest wypchnięty i przejrzany, a oba commity nie dotykają kodu. Przegrywa, gdy właściciel chce jeszcze coś dołożyć do tej zmiany, bo zarchiwizowanego folderu już się nie edytuje.
- **Odpowiedź**: A, commituj i archiwizuj
- **Data**: 2026-12-26 zadano, 2026-12-26 odpowiedziano
- **Zapisano w**: —
