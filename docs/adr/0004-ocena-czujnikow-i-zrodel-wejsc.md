# ADR 0004: Ocena czujników i źródeł wejść

**Status:** Przyjęty.
**Data:** 2026-12-25.

## Kontekst

ADR 0001 ustalił, że każda wielkość wejściowa ma uporządkowaną listę źródeł, a regulator bierze pierwsze źródło z aktualną wartością o wystarczającej jakości. Wejścia to temperatura podłogi, temperatura czynnika, temperatura zewnętrzna i nasłonecznienie. Ten dokument mówi, po czym regulator poznaje, że czujnik żyje, gdzie stoją listy i co dostaje blokada, czyli zamknięcie zaworu mimo każdego głosu. Na listach stoją na razie tylko czujniki.

Kilka faktów z HA 2026.12 ogranicza wybór:
- HA nie mówi, kiedy czujnik się odezwał. Zna tylko czas ostatniego zapisu stanu. Dla czujnika przez MQTT w domyślnych ustawieniach powtórzona ta sama liczba nie przesuwa żadnego czasu, więc sprawny czujnik o stałej temperaturze wygląda na milczący.
- Restart HA, ponowne połączenie z brokerem MQTT i przeładowanie integracji czujnika potrafią nadać starej liczbie nowy czas bez żadnego pomiaru.
- HA nie mówi, czy encja coś mierzy, czy podaje wartość wyliczoną. Średnia z dwóch czujników i temperatura z serwisu pogody wyglądają jak czujnik.
- Bateria to osobna encja. Bywa ich kilka, bywa na urządzeniu nadrzędnym i bywa tylko stanem „bateria słaba” bez procentów.
- `Store` zapisuje cały plik przy każdej zmianie (ADR 0003).

## Decyzja

### Decyzje właściciela

1. **Jeden limit ciszy dla domu.** Czujnik, który nie odezwał się dłużej niż limit, ma nieważny odczyt i regulator bierze następne źródło. Limit wynosi domyślnie 2 godziny, a administrator może go zmienić.
2. **Znak życia z własnego urządzenia czujnika.** Czujnik żyje, gdy w limicie przyszedł dowolny odczyt z jego urządzenia w HA, na przykład wilgotność przy czujniku temperatury. Urządzenie nadrzędne się nie liczy, bo martwy czujnik pod żywym urządzeniem nigdy nie wyszedłby na jaw. Czasem odczytu wartości jest ten sam ostatni odczyt. Przykład: czujnik wysłał temperaturę o 10:00 i wilgotność o 10:40. Przy limicie 2 godzin temperatura jest ważna jeszcze o 12:40, a o 12:41 już nie. Jej czas odczytu to 10:40.
3. **Koszt takiego znaku życia.** Po restarcie HA, ponownym połączeniu z brokerem i przeładowaniu integracji czujnika martwy czujnik uchodzi za żywy do upływu limitu.
4. **Wybór źródła.** Regulator bierze pierwsze źródło z listy, które ma aktualną wartość o jakości nie niższej niż próg. Do lepszego źródła wraca w najbliższym cyklu. Próg jakości ustawia się dla wielkości i domyślnie jest wyłączony. Czujnik bez poprawnej liczby odpada od razu. Gdy żadne źródło się nie nadaje, wejście mówi „brak wartości”.
5. **Blokada i pomiar.** Blokada przyjmuje tylko wartości zmierzone. Zmierzona temperatura czynnika powyżej swojej granicy zamyka zawory stref tego obiegu, a wartość z krzywej nigdy do blokady nie trafia. Encja wskazana jako czujnik liczy się jako pomiar, także gdy HA ją wylicza, więc może uruchomić blokadę. Pilnuje tego administrator, a formularz czujnika mówi, żeby wybrać czujnik, który mierzy.
6. **Jedno nasłonecznienie dla domu**, z jedną listą.
7. **Zgłoszenia w Naprawach.** Czujnik, który milczy albo nie podaje poprawnej liczby dłużej niż limit, ma zgłoszenie, które zostaje do poprawnego, świeżego odczytu. Bateria poniżej 5% też daje zgłoszenie i nie wyłącza czujnika. Regulator pilnuje każdego swojego czujnika, także rezerwowego i nieużywanego.

### Wybory techniczne

Dopisek „(decyzja właściciela)” oznacza zdanie, które rozstrzygnął właściciel.

8. **Listy stoją przy tym, czego dotyczą.** Lista podłogi jest w danych strefy, lista czynnika w danych obiegu, a listy temperatury zewnętrznej i nasłonecznienia w opcjach wpisu. Usunięcie strefy albo obiegu zabiera jego listę. Brak listy w zapisanych danych to pusta lista, więc wpis sprzed tej decyzji nie wymaga migracji.
9. **Pozycja listy** to rodzaj źródła i identyfikator urządzenia regulatora, a nie encja. Rodzaj pozwala dodać serwis pogody, wartości wyliczone i krzywą bez przenoszenia danych. Kolejność listy to kolejność wybierania.
10. **Jedna rola czujnika.** Czujnik należy do pomieszczenia albo stoi na listach jednej wielkości. Gdy w zapisanych danych czujnik temperatury ma dwie role, pomieszczenie wygrywa z listami. Między listami wygrywa temperatura podłogi, potem temperatura czynnika, a na końcu temperatura zewnętrzna. Przegrana lista pomija ten czujnik, a administrator dostaje zgłoszenie. Nasłonecznienie ma osobny rodzaj czujnika, w W/m². Czujnik światła w luksach jest na razie odrzucany, bo HA nie przelicza luksów na W/m², a przelicznik zależy od rodzaju światła.
11. **Znak życia** pochodzi z encji `sensor` i `binary_sensor` urządzenia czujnika, z tego samego wpisu integracji co czujnik, włączonych i z normalnym stanem. Pomocnik przypięty ręcznie do urządzenia nie udaje więc znaku życia. Encja bez urządzenia liczy tylko siebie.
12. **Poprawna liczba** jest skończona, w znanej jednostce i w granicach fizycznych: temperatura od −60 do 120 °C, wilgotność od 0 do 100%, nasłonecznienie od 0 do 2000 W/m². Temperaturę w °F i K regulator przelicza.
13. **Skala jakości** to liczba od 0 do 1. Czujnik ma jakość 1, a próg 0 niczego nie odrzuca. Progi ustawia się tylko dla domu, po jednym na wielkość.
14. **Ocena tylko w cyklu**, po pełnym starcie HA. Nowa lista, limit albo próg działa od następnego cyklu. Rejestry encji i urządzeń są czytane przy każdej ocenie.
15. **Wynik wejścia** to wybrana wartość i osobno pierwszy świeży pomiar z listy. Pomiarem jest tylko źródło rodzaju „czujnik”, a próg jakości go nie dotyczy. Blokada dostaje dzięki temu pomiar także wtedy, gdy wyżej na liście stoi źródło innego rodzaju, i nie musi znać list.
16. **Zgłoszenia o ciszy i baterii przetrwają przeładowanie** razem z wyborem „Ignoruj” i są pamięcią trwającej ciszy i słabej baterii. Są przypięte do podwpisu czujnika, więc znikają razem z nim.
17. **Cisza.** Czas bez poprawnej liczby biegnie od pierwszej oceny, która to zastała. Czujnik, którego encja zniknęła z rejestru albo jest wyłączona, ma zgłoszenie w najbliższym cyklu. Samo przejście milczącego czujnika na „niedostępny” nie usuwa zgłoszenia (decyzja właściciela). Poza poprawnym, świeżym odczytem zgłoszenie o ciszy znika po usunięciu czujnika, po wymianie jego encji i gdy czujnik wypadnie z modelu, bo ma wtedy zgłoszenie o martwym odwołaniu (ADR 0002).
18. **Bateria.** Encje baterii pochodzą z urządzenia czujnika i z urządzenia nadrzędnego. Alarm powstaje poniżej 5% albo przy stanie „bateria słaba”, gdy nie ma poprawnego odczytu w procentach. Z kilku poziomów liczy się najniższy. Próg 5% jest stały. Alarm znika, gdy wszystkie włączone encje baterii mają odczyt, a najniższy poziom to co najmniej 20%. Bez encji z procentami wystarcza stan „w porządku”. Alarm znika też, gdy czujnik nie ma już włączonej encji baterii. Encja bez odczytu nie tworzy alarmu i nie pozwala usunąć trwającego.
19. **Historia zmian źródła** jest w osobnym pliku `Store`: ostatnie 1000 zmian i ostatnie źródło każdego wejścia. Przejście na „brak wartości” też jest zmianą. Po restarcie zapis powstaje tylko przy różnicy względem ostatniego źródła. Uszkodzony plik nie zatrzymuje regulatora. Regulator odkłada go pod nazwą z dopiskiem `.corrupt.` i czasem, podaje tę nazwę w dzienniku i zaczyna od pustej historii. Gdy dysk nie pozwala odłożyć pliku, plik zostaje, a historia nie jest zapisywana do następnego startu. Plik z nowszej wersji integracji zostaje nietknięty, a historia nie jest wtedy zapisywana. Usunięcie wpisu usuwa plik, a odłożone kopie zostają.

```mermaid
flowchart LR
    E["Encje urządzenia czujnika"] --> O["Ocena czujnika w cyklu"]
    L["Limit ciszy"] --> O
    O --> Z["Zgłoszenia o ciszy i baterii"]
    O --> W["Wybór z listy źródeł"]
    S["Listy: strefa, obieg, dom"] --> W
    Q["Progi jakości"] --> W
    W --> V["Wybrana wartość"]
    W --> M["Pierwszy świeży pomiar"]
    V --> R["Sterowanie"]
    M --> B["Blokada"]
    W --> H["Historia zmian źródła"]
```

## Rozważone warianty

| Wariant | Ocena |
|---|---|
| Świeżość z czasu raportu samej mierzonej wielkości | Najprostsze. Powtórzona ta sama liczba z MQTT nie przesuwa czasu, więc sprawny czujnik o stałej temperaturze odpadałby i dawał fałszywe zgłoszenie. Odrzucony |
| Encja „ostatnio widziany” przy czujniku | Czas z radia, którego restart nie fałszuje. Wymaga włączenia tej opcji w Zigbee2MQTT i drugiego pola w formularzu. Odłożony przez właściciela |
| Znak życia także z urządzenia nadrzędnego | Mniej fałszywych zgłoszeń, ale martwy czujnik pod żywym urządzeniem nie wyszedłby na jaw nigdy. Odrzucony przez właściciela |
| Odrzucanie encji pomocników (szablon, średnia, pochodna, statystyka) | Łapie część pomyłek, ale nie temperaturę z serwisu pogody. Odrzuca też celową średnią z czujników pokoju, a lista pomocników zostaje w kodzie. Odrzucony przez właściciela |
| Limit ciszy przy czujniku albo w strefie | Rzadko odzywający się czujnik nie wydłużałby limitu innym. Dwa miejsca ustawienia i więcej kodu. Odrzucony przez właściciela |
| Listy w osobnym typie podwpisu | Usunięcie obiegu zostawiałoby listę bez obiegu, którą trzeba by sprzątać. Odrzucony |
| Zmiany źródła tylko w dzienniku HA | Bez nowego pliku, ale przy domyślnych ustawieniach dziennik gubi wpisy informacyjne, a ostrzeżenia mieszają się z błędami. Po restarcie regulator nie znałby ostatniego źródła. Odrzucony |
| Historia zmian źródła w SQLite | Pasuje do archiwum odstępstw. Dziś byłaby pierwszą bazą w projekcie, z własnym schematem i obsługą kopii zapasowej, dla najwyżej 1000 wpisów. Odrzucony, z warunkiem powrotu niżej |
| Znak życia z własnego urządzenia, listy przy strefie, obiegu i w opcjach, historia w `Store` | Wybrany |

## Konsekwencje

- Sterowanie czyta gotowe wejścia z jednego miejsca. Reguły oceny da się sprawdzić bez uruchamiania HA.
- Po restarcie HA, ponownym połączeniu z brokerem i przeładowaniu integracji czujnika zgłoszenie o martwym czujniku znika i po limicie ciszy wraca jako nowe, także gdy było zignorowane.
- Sprawny czujnik wydzielony z większego urządzenia, o długo stałej wartości, może odpaść po limicie ciszy i dostać zgłoszenie.
- Zepsuta sonda w urządzeniu, które dalej wysyła inne odczyty, nie wyjdzie na jaw przez ciszę.
- HA potrafi ukryć odczyt bez sensu i zostawić poprzednią liczbę, tak robi na przykład czujnik MQTT. Regulator zauważy to dopiero, gdy zamilknie całe urządzenie.
- Encja wyliczona, wskazana jako czujnik, może uruchomić blokadę na szacunku.
- Jeden rzadko odzywający się czujnik wymusza dłuższy limit dla wszystkich, także dla czujników chroniących strefę.
- Do powstania wartości wyliczonych próg jakości niczego nie odrzuca.
- Odczyt baterii, który nigdy nie wróci, trzyma alarm, dopóki administrator nie wyłączy tej encji.
- Czujnik, który milczał krócej niż limit i dopiero wtedy stał się niedostępny, dostaje zgłoszenie do jednego limitu później. Bez poprawnej liczby liczy się tylko czas jej braku, a nie wcześniejsza cisza.
- Przeładowanie wpisu zaczyna od nowa odliczanie dla czujnika bez poprawnej liczby, który nie ma jeszcze zgłoszenia.
- Gdy regulator po przeładowaniu nie wystartuje, zgłoszenia o ciszy i baterii zostają w Naprawach w stanie sprzed błędu, także gdy czujnik już działa. Regulator ocenia je ponownie w pierwszym cyklu po udanym starcie. Usunięcie ich przy błędzie skasowałoby wybór „Ignoruj” i pamięć trwającego alarmu baterii.
- Usunięcie, wyłączenie albo zmiana identyfikatora encji działa na wybór źródła od najbliższego cyklu, a na model instalacji dopiero po przeładowaniu wpisu (ADR 0002).
- Gdy po restarcie integracja czujnika wstaje wolniej niż pierwszy cykl, historia dostaje dwie zmiany: na „brak wartości” i z powrotem.
- Historii zmian źródła nie widać na razie w panelu.
- Po odłożeniu uszkodzonego pliku historii pierwszy wpis każdego wejścia opisuje przejście z „brak wartości”, także gdy regulator brał wcześniej ten sam czujnik.
- Po powrocie do starszej wersji integracji czujnik nasłonecznienia wypada jako błędne dane, a zapis strefy, obiegu albo nastawy usuwa listy zapisane w tym samym miejscu. Starsza wersja nie zna też limitu ciszy ani progów jakości, więc jej pierwszy zapis dowolnego parametru usuwa je z pliku. Po powrocie do nowszej wersji limit wynosi wtedy znowu 2 godziny, a progi są wyłączone. Wpis usunięty w starszej wersji zostawia plik historii zmian źródła.

## Kiedy wrócić do decyzji

- Gdy pojawi się czujnik odzywający się rzadziej niż co 2 godziny. Limit przy czujniku można wtedy dodać bez przenoszenia danych.
- Gdy restarty albo fałszywe zgłoszenia o ciszy okażą się częste. Wtedy wraca encja „ostatnio widziany”.
- Gdy częste okażą się zgłoszenia o czujnikach wydzielonych z większych urządzeń.
- Gdy zmiany źródła mają żyć razem z archiwum odstępstw. Wtedy historia przechodzi do SQLite.
- Gdy nasłonecznienie ma pochodzić także z czujnika światła w luksach.
