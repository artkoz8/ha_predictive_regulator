# Test ręczny w panelu testowego HA: pomieszczenia i sprzężenia (faza 5 zmiany installation-config)

- Data i godzina: 2026-12-22, od ok. 23:18 CET (start HA 23:17:48).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2. Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana (użytkownik „Tester”).

## Wyniki

| Punkt | Wynik |
|---|---|
| A. punkt wyjścia | zaliczony |
| B. krok 5.6 | zaliczony |
| C. krok 5.7 (6 odmów) | zaliczony |
| D. zmiana nazwy | zaliczony |
| E. usunięta strefa i obieg | zaliczony |
| F. krok 5.8 | zaliczony |

## A. Punkt wyjścia: zaliczony

- Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`: `loaded`, `reason: null`, włączony, 6 podwpisów: obieg „Parter”, strefa „Dzienna”, urządzenia „Zawor 1”, „Zawor 2”, „Temp 1”, „Wilg 1” (`p5-00`).
- Dziennik: 3 linie, wszystkie WARNING ze startu.
- „Add thermal coupling” przy jednej strefie: „A thermal coupling joins two zones. Add at least two zones first.” (`p5-01`).

## B. Krok 5.6: zaliczony

- Strefa „Nocna” w obiegu „Parter” i czujnik „Temp 2” (`Test temperatura 2`) dodane (`p5-02`, `p5-03`).
- Formularz pomieszczenia: pole „Devices of the room” jest puste, nic nie jest zaznaczone z góry (`p5-04`). Lista pokazuje pięć urządzeń po samych nazwach: Zawor 1, Temp 1, Wilg 1, Zawor 2, Temp 2 (`p5-05`). Strefa jest za to wybrana z góry („Dzienna”), choć stref jest dwie.
- „Salon” (Dzienna; Zawor 1, Temp 1), „Kuchnia” (Dzienna; Zawor 1, wspólny zawór), „Sypialnia” (Nocna; Zawor 2, Temp 2), „Schowek” (Nocna; bez urządzeń) zapisane (`p5-06` do `p5-13`). Komunikat: „Utworzono konfigurację dla <nazwa>.”
- Sprzężenie: karta „Dzienna - Nocna” (`p5-16`, `p5-17`).

## C. Krok 5.7: zaliczony

Po odmowach lista podwpisów w `core.config_entries` była bez zmian (13 pozycji).

| nr | próba | dokładny tekst | zrzut |
|---|---|---|---|
| 1 | „Zawor 1” w „Sypialnia” | „A chosen valve switch serves a room of another zone. A valve switch can serve rooms of one zone only.” | `p5-18` |
| 2 | „Kuchnia” do Nocnej z „Zawor 1” | ten sam tekst co w 1 | `p5-19` |
| 3 | „Temp 1” w „Kuchnia” | „A chosen sensor belongs to another room. A sensor can belong to one room only.” | `p5-20` |
| 4 | sprzężenie Dzienna i Dzienna | „Choose two different zones.” | `p5-15` |
| 5 | sprzężenie Nocna, Dzienna | „These two zones are coupled already.” | `p5-21`, `p5-22` |
| 6 | pomieszczenie „salon” | „Another room has this name already.” | `p5-23` |

Po otwarciu formularza sprzężenia w obu polach („First zone”, „Second zone”) jest już wybrana „Dzienna” (`p5-14`).

## D. Zmiana nazwy: zaliczony

„Schowek” na „Garderoba”: „The room was changed.” (`p5-24`, `p5-25`). Stany wpisu z subskrypcji: `loaded` → `unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded`.

## E. Usunięta strefa i obieg: zaliczony

1. Dodano strefę „Tymczasowa”, pomocnika `Test zawor 3` (szablon, stan `off`, utworzony przez REST flow, nie klikaniem), urządzenie „Zawor 3” (otwarty = off), pomieszczenia „T1” i „T2” i sprzężenie (karta „Nocna - Tymczasowa”) (`p5-26` do `p5-29`).
2. Usunięcie strefy z menu: okno „Usunąć Tymczasowa?”, „Jego urządzenia i encje zostaną trwale usunięte.” (`p5-30`, `p5-31`). Wpis `loaded`.
3. Reconfigure „T1”: pole „Zone” puste, przy nim „This zone does not exist any more. Choose another one.” (`p5-32`). Zapis bez wyboru: ten sam błąd, pole puste, zapisane `zone_id` bez zmiany (`p5-33`).
4. „T1” do Dziennej z „Zawor 3”: „The room was changed.” (`p5-34`, `p5-35`). „T2” tak samo (`p5-36`, `p5-37`). Pierwszy zapis udał się, gdy „T2” nadal wskazywał usuniętą strefę.
5. Sprzężenie po usuniętej strefie: „First zone” zachowuje „Nocna”, „Second zone” jest puste z błędem „This zone does not exist any more. Choose another one.” (`p5-38`). Nie zapisano.
6. Obieg „Obieg testowy” i strefa „Testowa”; po usunięciu obiegu (`p5-39`) Reconfigure strefy: pole „Heating circuit” puste, „This heating circuit does not exist any more. Choose another one.” (`p5-40`). Zapis bez wyboru odrzucony tym samym tekstem (`p5-41`), zapisane `circuit_id` bez zmiany.
7. Usunięto „T1”, „T2”, sprzężenie „Nocna - Tymczasowa”, strefę „Testowa”, urządzenie „Zawor 3” i pomocnika `Test zawor 3` (pomocnika przez REST `DELETE` jego wpisu).

## F. Krok 5.8: zaliczony

- Odczyt WebSocket: 0 encji, 0 stanów, 0 urządzeń, 0 zgłoszeń w Naprawach; strona Naprawy pusta (`p5-42`). Katalog `/config/predictive_regulator/` nie istnieje.
- `/config/home-assistant.log`: 3 linie od startu, po nich żadnych nowych; 0 linii z „error” lub „traceback”, także w `docker logs` z ostatnich 15 minut.
  1. 23:17:48.718 WARNING: integracja niestandardowa `pm009_probe` nie była testowana przez HA.
  2. 23:17:48.721 WARNING: to samo dla `predictive_regulator`.
  3. 23:17:51.606 WARNING: `pm009_probe result: ...` (wynik sondy bibliotek).

Końcowe podwpisy z `/config/.storage/core.config_entries` (zgodne z wpisanymi):

| typ | tytuł | dane | unique_id |
|---|---|---|---|
| circuit | Parter | `{}` | brak |
| zone | Dzienna (`…PGXA`) | obieg Parter | brak |
| zone | Nocna (`…DMHR`) | obieg Parter | brak |
| device | Zawor 1 (`…9FY0`) | `switch.test_zawor_1`, `valve_switch`, `off` | brak |
| device | Temp 1 (`…3CPM`) | `sensor.test_temperatura_1`, `temperature_sensor` | brak |
| device | Wilg 1 | `sensor.test_wilgotnosc_1`, `humidity_sensor` | brak |
| device | Zawor 2 (`…QPKW`) | `switch.test_zawor_2`, `valve_switch`, `off` | brak |
| device | Temp 2 (`…X8DE`) | `sensor.test_temperatura_2`, `temperature_sensor` | brak |
| room | Salon | Dzienna; Zawor 1, Temp 1 | brak |
| room | Kuchnia | Dzienna; Zawor 1 | brak |
| room | Sypialnia | Nocna; Zawor 2, Temp 2 | brak |
| room | Garderoba | Nocna; `device_ids: []` | brak |
| coupling | Dzienna - Nocna | `zone_a` = Dzienna `01MAFRN08NNR2Z21JPTKXNPGXA`, `zone_b` = Nocna `01MAFXBS83WK08QW3QT2K9DMHR` (`zone_a` < `zone_b`) | `<zone_a>_<zone_b>` |

## Stan końcowy

Wpis `loaded`, 13 podwpisów jak w tabeli. Pięć pomocników szablonowych, bez `Test zawor 3`.

## Uwagi dla administratora (nie są niezaliczeniem)

- Odmowy 1 do 3 nie mówią, który zawór lub czujnik i które pomieszczenie przeszkadza.
- Formularz sprzężenia domyślnie wybiera dwa razy tę samą strefę, więc „Zatwierdź” bez zmian zawsze daje błąd. Formularz pomieszczenia wybiera z góry pierwszą strefę, więc łatwo zapisać pomieszczenie w złej.
- Po poprawieniu pola błąd zostaje na ekranie do ponownego zatwierdzenia (standard HA).
- Lista urządzeń pomieszczenia nie pokazuje rodzaju urządzenia, a przycisk dodawania nazywa się „Utwórz” (tekst HA), choć tylko wybiera istniejące.
- Po usunięciu strefy HA nie ostrzega o pomieszczeniach i sprzężeniach, które na nią wskazują; na liście wyglądają jak zdrowe, a karta sprzężenia nadal nosi nazwę usuniętej strefy. Okno usuwania mówi „Jego urządzenia i encje zostaną trwale usunięte.” (tekst HA).
- Lista pozycji jest posortowana po nazwie i miesza typy.
- Teksty integracji są po angielsku przy polskim interfejsie.

## Ograniczenia testu

- Menu „Zmień nazwę” z HA nie sprawdzano.
- Jedno kliknięcie „Add zone” nie otworzyło okna i wpisywany tekst poszedł w skróty klawiszowe HA (otworzył się Asystent i karta my.home-assistant.io, od razu zamknięta). Nic nie zostało zapisane; to błąd prowadzenia testu, nie integracji.
