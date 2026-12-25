# ADR 0003: Rejestr parametrów pracy w osobnym magazynie

**Status:** Przyjęty.
**Data:** 2026-12-23.

## Kontekst

Regulator potrzebuje kilkudziesięciu wartości, które decydują o jego pracy: czasów zaworu, granicy bezpieczeństwa, histerezy, tolerancji, współczynników temperatury odczuwalnej, parametrów ochrony masy i innych. Listę z wartościami i rolami podaje PRD (sekcja „Parametry pracy”). Administrator ustawia je dla całego domu i osobno dla strefy. Część wartości regulator ma z czasem dostrajać sam, w zakresie, który ustawia administrator.

Zebrane dane mają mówić, przy jakich ustawieniach powstały. Każda zmiana parametru potrzebuje więc numeru wersji, czasu i pochodzenia.

Kilka faktów z HA 2026.12 ogranicza wybór:
- Zmiana opcji wpisu albo podwpisu przeładowuje wpis (ADR 0002, punkt 7). Przeładowanie zeruje stan regulatora w pamięci i przesuwa następny cykl.
- `Store` z HA zapisuje cały plik przy każdej zmianie. Zawartości pliku nie sprawdza, a błąd zapisu na dysk zwykle tylko loguje.
- Gdy treść pliku nie jest poprawnym JSON-em, HA odkłada plik pod nową nazwą, zgłasza to w Naprawach i oddaje pusty wynik. Przy poprawnym JSON-ie o złej budowie rzuca wyjątek.
- HA nie mówi integracji, który podwpis został usunięty.

## Decyzja

### Decyzje właściciela

1. **Zakres.** Rejestr obejmuje od razu wszystkie parametry pracy. Parametry bez ustalonej wartości mają wartości tymczasowe, które trzeba potwierdzić przed pierwszym ruchem prawdziwego zaworu.
2. **Formularz.** Każdą wartość administrator zmienia w formularzu „Konfiguruj”, dla domu i dla strefy. Wyjątkiem są parametry tylko dla domu: odstęp cyklu, bo regulator ma jeden cykl, oraz limit ciszy czujnika i progi jakości źródeł (ADR 0004).
3. **Sprzeczne wartości są odrzucane przy zapisie.** Granica bezpieczeństwa musi być wyższa niż nastawa główna. Ochrona masy nie może trwać krócej niż minimalny puls. Próg weta nie może być większy niż tolerancja. Komunikat podaje drugą wartość i strefę, której konflikt dotyczy. Zasada obowiązuje także przy zmianie nastawy, w formularzu i akcją.
4. **Zakres wartości uczonej ma granice skrajne.** Administrator rozszerza zakres, ale nie poza granice zapisane w kodzie.
5. **Bez działającej integracji nie ma zmian.** Gdy wpis nie jest załadowany, „Konfiguruj” pokazuje komunikat i niczego nie zapisuje, także nastawy.

### Wybory techniczne

Dopisek „(decyzja właściciela)” oznacza zdanie, które rozstrzygnął właściciel.

6. **Katalog w kodzie.** Definicja parametru to jego rola, jednostka, wartość domyślna, dozwolony przedział, krok pola i grupa w formularzu. Parametr uczony i hybrydowy ma też zakres domyślny, granice skrajne i największą pojedynczą zmianę. Dopisanie parametru to jeden wpis w katalogu i jego tekst.
7. **Odstępstwa w `Store`.** Plik trzyma tylko wartości i zakresy inne niż domyślne, osobno dla domu i dla stref. Strefę wskazuje stały identyfikator podwpisu. Obowiązuje wartość strefy, potem domu, potem domyślna. Strefa zachowuje każdą wpisaną wartość, także równą domyślnej, bo bez niej wróciłaby do wartości domu. W domu wyjątkiem jest wartość uczona, która zostaje w pliku także wtedy, gdy jest równa domyślnej (decyzja właściciela). Długość ochrony masy i próg weta mają wartość domyślną na samej granicy zakresu, więc bez tego zapisu dojście uczenia do tej granicy nie byłoby zgłoszone.
8. **Offset należy do rejestru.** Przechodzi z opcji wpisu razem z zapisaną wartością. Z parametrów zostaje w opcjach tylko nastawa główna, a obok niej stoją listy źródeł temperatury zewnętrznej i nasłonecznienia (ADR 0004). Offset znika z opcji dopiero po sprawdzeniu, że rejestr zapisał się na dysku.
9. **Zapis parametru nie przeładowuje wpisu.** Regulator czyta bieżącą wartość z pamięci. Zmiana odstępu cyklu uruchamia nowy zegar cyklu.
10. **Jeden licznik wersji dla całego rejestru.** Numer rośnie o jeden przy każdym zapisie, który coś zmienia. Pominięcie uszkodzonych danych przy odczycie też tworzy nową wersję (decyzja właściciela). Jeden zestaw zapisanych wartości oznacza numer razem z czasem powstania wersji (decyzja właściciela). Sam numer może się powtórzyć. Dzieje się tak, gdy integracja startuje ze starszego pliku, na przykład po nieudanym zapisie albo po przywróceniu kopii zapasowej. Następna zmiana dostaje wtedy numer już użyty. Czas służy tylko do odróżniania wersji, nie do układania ich w kolejności, bo zegar może się cofnąć. Nie ma go wersja zerowa, czyli rejestr bez żadnej zmiany, ani wersja, której wpis w historii jest uszkodzony. Wartości domyślne pochodzą z kodu, więc wyznacza je wersja integracji. Kto opisuje zebrane dane ustawieniami, zapisuje identyfikator rejestru, numer, jego czas i wersję integracji (decyzja właściciela). Identyfikator jest stały i losowy, więc odróżnia rejestr założony od nowa od poprzedniego.
11. **Historia ostatnich 1000 zmian.** Wpis ma wersję, czas, parametr, miejsce, starą i nową wartość, stary i nowy zakres oraz pochodzenie. Wpis o uszkodzonych danych nie ma starej wartości, bo nie da się jej odczytać. Gdy uszkodzona jest cała strefa, wpis nie ma też nazwy parametru.
12. **Osobna droga dla wartości uczonej.** Zmiana jest przycinana do największego kroku i do zakresu. Wyjątkiem jest wartość, która już leży poza swoim zakresem, na przykład po uszkodzeniu danych albo po aktualizacji. Jej uczenie jest odrzucane, dopóki administrator nie poprawi wartości albo zakresu (decyzja właściciela). Uczona wartość domu nie wychodzi też poza własny zakres strefy, która ją dziedziczy (decyzja właściciela). Jeśli już jest poza nim, może się do niego tylko zbliżać (decyzja właściciela). Dojście wartości uczonej do granicy widać w Naprawach. Gdy uczenie od początku chce wyjść poza granicę, na której wartość już leży, wartość się nie zmienia, ale rejestr zapisuje ją jako uczoną i podnosi wersję. Dzięki temu zgłoszenie powstaje także wtedy. W strefie bez własnej wartości staje się ona jej własną, więc strefa nie idzie już za zmianami domu, dopóki administrator nie wyczyści pola (decyzja właściciela). Wartości, którą administrator sam wpisał w tym miejscu, to nie dotyczy, chyba że w domu jest równa domyślnej, bo takiej rejestr nie zapisuje. Nie dotyczy to też uczenia, które oddala dom od zakresu strefy nieobejmującego jego wartości, bo to zgłasza już osobny wpis w Naprawach. Administratora największy krok nie ogranicza.
13. **Zakres i wartość muszą do siebie pasować, w domu i w każdej strefie.** Zmiana domu, która nie mieści się w zakresie strefy, jest odrzucana z nazwą tej strefy. Naruszenie, które powstało wcześniej, nie blokuje innych parametrów i jest zgłoszone w Naprawach. Tak samo rejestr traktuje sprzeczne wartości z punktu 3. Taka sprzeczność dotyczy samych wartości, więc nie blokuje zmiany zakresu (decyzja właściciela). Nowy zakres przesuwa wartość uczoną, która z niego wypada, od razu na najbliższą granicę, także o więcej niż największy krok. Dzieje się tak również w parze, która była sprzeczna już wcześniej, nawet gdy to pogłębia sprzeczność (decyzja właściciela).
14. **Uszkodzone dane nie zatrzymują regulatora.** Błędna pozycja działa jak brak własnej wartości. Administrator widzi ją w Naprawach i przy polu, dopóki jej nie zatwierdzi. Nowe uszkodzenie znalezione przy odczycie pliku znów pokazuje zgłoszenie, które administrator zignorował, a zwykły restart HA bez nowego uszkodzenia go nie przywraca (decyzja właściciela). Gdy uszkodzone są dane całej strefy, przepada tylko ta strefa, a dom i pozostałe strefy zachowują swoje ustawienia (decyzja właściciela). Zgłoszenie o niej znika, gdy administrator zatwierdzi dowolną grupę parametrów tej strefy albo gdy strefa zostanie usunięta (decyzja właściciela). Plik o złej budowie jest odkładany pod nową nazwą, a regulator pracuje na wartościach domyślnych i to zgłasza. Zła budowa to także brak całej części domu albo całej części stref (decyzja właściciela). Błąd dysku przy odczycie pliku albo przy przenoszeniu offsetu wstrzymuje start, a HA ponawia go sam.
15. **Plik z nowszej wersji integracji zatrzymuje start.** Zostaje nietknięty, a administrator dostaje czytelny błąd. Zmiana budowy pliku wymaga nowej głównej wersji pliku. Przy nowszej wersji pobocznej starsza integracja otworzyłaby plik, HA oznaczyłby go starszą wersją, a pierwszy zapis integracji zgubiłby nowe pola.
16. **Usunięcie strefy usuwa jej wartości.** Czyszczenie działa przy starcie wpisu i patrzy na podwpisy, nie na model, bo model pomija strefę bez obiegu. Usunięcie wpisu usuwa plik rejestru.

```mermaid
flowchart LR
    F["Formularz: dom i strefa"] --> R["Reguły rejestru"]
    U["Wartość uczona"] --> R
    K["Katalog: wartości domyślne, przedziały, role"] --> R
    N["Nastawa główna z opcji wpisu"] --> R
    R -->|zmiana przyjęta| P["Stan w pamięci: wersja, historia"]
    R -->|zmiana odrzucona| B["Błąd w formularzu"]
    P --> S["Plik Store"]
    P --> C["Cykl i sterowanie"]
    P --> Z["Zgłoszenia w Naprawach"]
```

## Rozważone warianty

| Wariant | Ocena |
|---|---|
| Parametry w opcjach wpisu | Każdy zapis przeładowuje wpis, także przyszły zapis wartości uczonej. Opcje nie mają wersji ani historii. Odrzucony |
| Parametry strefy w podwpisie strefy | Też przeładowuje wpis i miesza opis instalacji ze strojeniem. Parametry domu potrzebowałyby innego miejsca. Odrzucony |
| SQLite | Ma sens dla wektorów i archiwum. Dla kilkudziesięciu wartości wymaga własnego schematu i obsługi kopii zapasowej, a niczego nie upraszcza. Odrzucony, z warunkiem powrotu niżej |
| Pełna kopia wszystkich wartości w pliku | Zmiana wartości domyślnej w nowej wersji nie dotarłaby do instalacji, która jej nie zmieniała. Odrzucony |
| Zapis sprzecznych wartości z ostrzeżeniem | Regulator pracowałby na wartościach, które się wykluczają, dopóki ktoś nie zajrzy do Napraw. Odrzucony przez właściciela |
| Rejestr odstępstw w `Store` z regułami w czystym kodzie | Wybrany |

## Konsekwencje

- Sterowanie czyta parametry z jednego miejsca. Reguły da się sprawdzić bez uruchamiania HA.
- Po uszkodzeniu całego pliku wraca domyślna granica bezpieczeństwa. Jeśli administrator ustawił niższą, chroni go słabiej, dopóki jej nie poprawi.
- Na dysku bez twardych dowiązań zgłoszenie o uszkodzonym pliku przepada przy następnym starcie, gdy do tego czasu nie uda się zapisać nowego. Regulator pracuje wtedy na wartościach domyślnych, a ślad zostaje w dzienniku i w odłożonym pliku.
- Gdy pliku nie da się zapisać, uszkodzone dane w nim zostają, więc zignorowane zgłoszenie wraca po każdym uruchomieniu HA, dopóki nowy plik się nie zapisze. Wyjątkiem jest plik o złej budowie na dysku bez twardych dowiązań: zgłoszenie o nim przepada, jak wyżej.
- Zanik zasilania w ciągu około 3 minut od startu HA może zostawić nowe uszkodzenie ukryte pod wcześniejszym wyborem „Ignoruj”. Ślad zostaje wtedy w dzienniku i przy polu formularza, a przy odtworzonym pliku w dzienniku i w odłożonym pliku.
- Uszkodzona wartość usuniętej strefy też raz przywraca zignorowane zgłoszenie, choć nie ma w nim nic nowego.
- Kolejność zmian ma znaczenie. Żeby podnieść nastawę ponad granicę bezpieczeństwa, trzeba najpierw podnieść granicę.
- Własny zakres strefy ogranicza dom. Jedna strefa może zatrzymać zmianę albo uczenie wartości domu, którą dziedziczy. Gdy wartość domu leży między zakresami dwóch stref i poza oboma, jej uczenie stoi całkiem, dopóki administrator nie zmieni jednego z tych zakresów albo wartości domu.
- Własna wartość strefy, także zapisana przez uczenie, może zablokować zmianę innego ustawienia domu. Przykład: dom ma ochronę masy 30 minut, a strefa własne 20 minut. Minimalnego pulsu domu nie da się wtedy podnieść do 25 minut, dopóki administrator nie wyczyści albo nie podniesie pola ochrony masy w tej strefie.
- Nowa wartość domyślna z aktualizacji nie zastąpi uczonej wartości domu, także wtedy, gdy uczona była równa poprzedniej domyślnej.
- Granice skrajne nie były sprawdzone na prawdziwej instalacji. Nietypowa instalacja może wymagać zmiany w katalogu.
- Historii nie widać na razie w panelu.
- Ustawień, których nie ma w pliku, bo zapis się nie udał albo wrócił starszy plik z kopii zapasowej, nie da się odtworzyć z numeru i czasu wersji. Dane zebrane w tym okresie da się tylko odróżnić od pozostałych.
- Błąd zapisu pliku przy zmianie w formularzu trafia tylko do logu. Tak samo HA zapisuje opcje i podwpisy.
- Powrót do starszej wersji integracji po przeniesieniu offsetu daje offset domyślny.
- Kształt parametrów, dla których nie ma jeszcze wzoru (reakcja na szybką zmianę temperatury, temperatura odczuwalna), może się zmienić razem z kodem, który ich użyje.

## Kiedy wrócić do decyzji

- Gdy uczenie zmienia wartości tak często, że 1000 wpisów historii nie obejmuje okresu zebranych danych. Wtedy historia przechodzi do SQLite razem z wektorami.
- Gdy trzeba porównywać wersje pojedynczego parametru, a nie całego rejestru.
- Gdy uczenie ma się zatrzymywać po zbyt dużym skoku, zamiast go przycinać.
