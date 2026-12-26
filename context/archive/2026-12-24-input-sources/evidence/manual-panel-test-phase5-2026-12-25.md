# Test ręczny w panelu testowego HA: zgłoszenia o ciszy i baterii (faza 5 zmiany input-sources, kroki 5.4–5.7)

- Data i godzina: 2026-12-25, ok. 21:20–21:59 CET (godziny z dziennika HA i zapisanych plików przeliczone na czas lokalny).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z drzewa roboczego (niezacommitowana faza 5). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, jedna własna karta, zamknięta po teście.
- Dowody stanu zapisu czytano z `.storage/repairs.issue_registry`, `.storage/predictive_regulator.*` i z komendy panelu `repairs/list_issues`. Jedyny edytowany plik to historia zmian źródła (D1).

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. kopia konfiguracji, start na nowym kodzie | zaliczony |
| 5.4 (K22). zgłoszenie po limicie ciszy, zniknięcie po nowym odczycie | zaliczony |
| 5.5 (K15). bateria 4%, 5%, 100% | zaliczony |
| 5.6 (K17). 6% nie usuwa, „Ignoruj” po przeładowaniu i restarcie | zaliczony |
| 5.7 (K25). usunięcie czujnika usuwa oba jego zgłoszenia | zaliczony |
| D1. uszkodzony plik historii | zaliczony |
| D2. brak stanów i encji regulatora, brak wyjątków | zaliczony |
| D3. teksty zgłoszeń i podana w nich ścieżka | zaliczony, jedna uwaga |
| Stan po przywróceniu | zaliczony |

## Krok 0 i przygotowanie

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p5-input-sources-2026-12-25` (`diff -rq` bez różnic).
- Cztery pomocniki szablonu o stałej wartości: „Test p5 temp A” (21 °C) i „Test p5 bateria A” (5%) na urządzeniu Backup, „Test p5 temp B” (23 °C) i „Test p5 bateria B” (100%) na urządzeniu Sun. Czujniki regulatora „P5 A” i „P5 B”. Dodano je przepływami konfiguracji przez API zalogowanej strony panelu. Wartości zmieniano przez przepływ opcji pomocnika.
- W „Parameters of the home” zapisano w formularzach limit ciszy 15 minut („Input sources”) i cykl 1 minutę („Basic control”).

## 5.5. Bateria 4%, 5%, 100%

- 5% bez wcześniejszego alarmu: po cyklach 1 i 2 (21:23:29, 21:24:29) rejestr zgłoszeń bez wpisów o czujnikach.
- 4% ustawione o 21:24:51, zgłoszenie utworzone o 21:25:29. Panel Naprawy: „Sensor "P5 A" has a low battery”.
- Treść: „The battery of the sensor "P5 A" fell below 5% or was reported as low. Replace or charge it. The regulator uses the sensor as long as it gives valid readings. This issue disappears when every battery entity of the sensor has a reading and the lowest level is 20% or more. For a sensor whose battery entities give no level, it disappears when every one of them says that the battery is not low. It also disappears when the sensor has no enabled battery entity any more.”
- 100% ustawione o 21:26:21. O 21:27:31 brak wpisu w rejestrze, a panel pokazuje „Obecnie nie ma żadnych problemów do naprawy”.

## 5.6. 6%, „Ignoruj”, przeładowanie i restart

- 4% ustawione o 21:27:44, zgłoszenie utworzone o 21:28:29.
- 6% ustawione o 21:29:03. Po cyklach o 21:29:29 i 21:30:29 zgłoszenie trwa, z tym samym czasem utworzenia.
- Po 21:31 kliknięto „Ignoruj”. Rejestr: `dismissed_version` 2026.12.2, panel bez problemów.
- O 21:31:26 zmieniono nastawę w „Configure” z 21 na 21,5 (przepływ opcji przez API). Wpis przeładował się, co widać po numeracji cykli od 1. Po cyklach 21:32:26 i 21:33:26 zgłoszenie nadal ukryte.
- Restart o 21:33:46. Po kilku minutach `repairs/list_issues` zwraca to zgłoszenie jako aktywne z `ignored: true` i tym samym czasem utworzenia. Bateria nadal 6%. Panel pokazuje je dopiero po włączeniu „Pokaż ignorowane problemy”, z dopiskiem o zignorowaniu.

## 5.4. Cisza

- Ostatni odczyt „P5 B” po restarcie: 21:33:53. Limit 15 minut.
- Przed limitem zgłoszenia o ciszy nie było: rejestr o 21:48:05 (ostatni cykl 21:47:53) zawierał tylko dwa zgłoszenia o baterii.
- Utworzone o 21:49:53, w pierwszym cyklu po przekroczeniu limitu (cykl z 21:48:53 był tuż przed pełnymi 15 minutami).
- Panel: „Sensor "P5 B" gives no valid reading”. Treść: „The sensor "P5 B" has given no valid reading for longer than the silence limit of 15 min, or its entity is missing or disabled, so the regulator does not use it. Check its power, its connection and its entity. This issue disappears when the sensor gives a valid reading again. A sensor that reports less often than that needs a longer silence limit: select Configure on the integration page, choose Parameters of the home, then Input sources.”
- Nowy odczyt (wartość 24) o 21:50:54. Następny cykl 21:51:36. O 21:52:09 zgłoszenia o ciszy „P5 B” nie ma, a jego zgłoszenie o baterii zostało.
- W tym samym cyklu co „P5 B” zgłoszenia o ciszy dostały też „P5 A”, „Temp 1”, „Temp 2” i „Wilg 1”, bo to szablony o stałej wartości.

## 5.7. Usunięcie czujnika

- Przed usunięciem „P5 A” miał zgłoszenie o ciszy (aktywne) i o baterii (zignorowane). „P5 B” miał oba aktywne.
- „P5 A” usunięto z menu na stronie integracji ok. 21:50:35.
- O 21:50:46 w rejestrze nie ma żadnego zgłoszenia „P5 A”. Zostały oba zgłoszenia „P5 B” oraz o ciszy „Temp 1”, „Temp 2” i „Wilg 1” (w panelu 5 problemów).

## D1. Uszkodzony plik historii

- Plik powstał po zapisaniu listy podłogi strefy „Dzienna” z „P5 B” (jedna zmiana).
- Przy zatrzymanym HA w pozycji `changes` zmieniono `quantity` na `no_such_quantity`, kopię odłożono poza repo.
- Po starcie (21:53:50) integracja załadowana, dziennik (poziom WARNING): „/config/.storage/predictive_regulator.source_history holds no history of the sources (ValueError("'no_such_quantity' is not a valid Quantity")); the file is kept as /config/.storage/predictive_regulator.source_history.corrupt.2026-12-25T20:53:52.922007+00:00 and the history of the sources starts empty”.
- Suma SHA-256 kopii `.corrupt.…` równa sumie uszkodzonego pliku (`a481d737…`). Nowy plik jest poprawnym JSON z jedną zmianą (21:54:52).
- Po drugim restarcie (21:55:34) nadal jedna kopia `.corrupt.…`, plik historii bez nowych zmian.

## D2. Stany, rejestr i dziennik

- 28 stanów, żaden od regulatora. Rejestr encji: 27 pozycji, żadnej z platformy `predictive_regulator`.
- Dziennik z przebiegu testu (ostatnie 45 minut przed przywróceniem): 0 `Traceback`, 0 `ERROR`. Starsze wpisy w dzienniku kontenera pochodzą z 2026-12-23.

## D3. Teksty

- Oba teksty są zrozumiałe: mówią, co się stało, co zrobić i kiedy zgłoszenie zniknie.
- Ścieżka „Configure, Parameters of the home, Input sources” istnieje.
- Uwaga: panel po polsku nie ma przycisku z napisem „Configure”; wejściem jest ikona koła zębatego przy wpisie integracji. Teksty są tylko po angielsku.

## Czego nie sprawdzano

- Zgłoszenia o ciszy dla encji usuniętej albo wyłączonej.
- Baterii typu tak/nie.
- „Ignoruj” na zgłoszeniu o ciszy.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p5-input-sources-2026-12-25`. `config` przywrócony przez `cp -a` z `config.bak-p5-input-sources-2026-12-25` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: kontener działa, panel odpowiada 200, 13 podwpisów, opcje `setpoint` 21,0, brak pliku historii, dziennik bez `Traceback` i `ERROR`.
