# Test ręczny w panelu testowego HA: utracone urządzenie, nazwa sprzężenia, pusta nazwa (faza 7 zmiany installation-config)

- Data i godzina: 2026-12-23, od ok. 07:19 do ok. 07:26 CET (start HA 07:18:45, bez restartu w trakcie).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2. Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana (użytkownik „Tester”).
- Stan odczytywany z WebSocket panelu (podwpisy, `repairs/list_issues`, subskrypcja stanu wpisu), z `/config/.storage/core.config_entries` i z dziennika (tylko odczyt).

## Wyniki

| Punkt | Wynik |
|---|---|
| A. punkt wyjścia | zaliczony |
| B. krok 7.7 (utracone urządzenie) | zaliczony |
| C. krok 7.8 (nazwa sprzężenia) | zaliczony |
| D. „Konfiguruj” | zaliczony |
| E. pusta nazwa | zaliczony |
| F. stan końcowy | zaliczony |

## A. Punkt wyjścia: zaliczony

Wpis `01M9WZ95M9V1AQF6KQKKR6G6PA`: `loaded`, `reason: null`, 13 podwpisów, 0 zgłoszeń, sprzężenie „Dzienna - Nocna” (`p7-00`). Dziennik: 3 linie WARNING ze startu.

## B. Utracone urządzenie: zaliczony

Pomocnik `Test zawor 3` (stan `off`, `p7-01`), urządzenie „Zawor 3” z otwarciem przy off (`p7-02`, `p7-03`), pomieszczenie „Test pokoj” w strefie Dzienna z „Zawor 3” i „Zawor 1” (`p7-04`). Po usunięciu „Zawor 3” (`p7-05`) od razu jedno zgłoszenie (`p7-07`, `p7-08`), waga „Ostrzeżenie”:

- `Room "Test pokoj" is missing devices` / "The room "Test pokoj" refers to devices that were removed, and works without them (number of devices: 1). Select Reconfigure on the room, check its list of devices and submit."

Reconfigure (okno „Change room”) od razu po otwarciu pokazuje nad listą, na czerwonym tle (`p7-06`):

- "A device of this room was removed or has damaged data, so it is not in the list. Check the list and save."

Na liście został tylko „Zawor 1”. Zmiana samej nazwy na „Test pokoj 2” (`p7-09`) i „Zatwierdź”: "The room was changed." (`p7-10`), zgłoszeń 0, `device_ids` zawiera tylko „Zawor 1”, jedno przeładowanie. Ponowne otwarcie: bez komunikatu (`p7-11`).

## C. Nazwa sprzężenia: zaliczony

Zmiana „Nocna” na „Poddasze” formularzem Reconfigure (`p7-12`): "The zone was changed." (`p7-13`). Sprzężenie nazywa się „Dzienna - Poddasze” (`zone_a` = Dzienna, `zone_b` = dawna Nocna). Lista odświeżyła się sama, bez odświeżania strony (`p7-14`).

Zmiana z powrotem pozycją „Zmień nazwę” w menu strefy (`p7-15`): sprzężenie znów „Dzienna - Nocna”, lista odświeżyła się sama (`p7-16`).

Po każdej zmianie wpis `loaded`. W subskrypcji stanu wpisu jedno przeładowanie na zmianę, w obu przypadkach: jedno `unload_in_progress` → `not_loaded` → `setup_in_progress` → `loaded` (zdarzenia `setup_in_progress` i `loaded` bywają przesłane dwukrotnie; to nie drugi cykl).

`data` i `unique_id` sprzężenia bez zmian: `zone_a: 01MAFRN08NNR2Z21JPTKXNPGXA`, `zone_b: 01MAG05CMA3PWKT2G8TFTKXRB0`, `unique_id: …PGXA_…XRB0`.

## D. „Konfiguruj”: zaliczony

Okno „Regulator settings”: Setpoint `21`, Lowest comfort correction `-0,5`, Highest comfort correction `1,5`, opis "Main setpoint and bounds of the comfort correction. Every value is in steps of 0.1 °C." Żadnego komunikatu błędu (`p7-17`). Zamknięte bez zapisu.

## E. Pusta nazwa: zaliczony

Dodane „Obieg testowy” i strefa „Testowa” w nim (`p7-18`). Panel pozwala zapisać pustą nazwę przez „Zmień nazwę” (`p7-19`): tytuł podwpisu `""`, na liście wiersz strefy ma tylko napis „Zone”, bez nazwy (`p7-20`). Po usunięciu obiegu (`p7-21`) jedno zgłoszenie (`p7-22`, `p7-23`):

- `Zone "no name" has no heating circuit` / "The heating circuit of the zone "no name" was removed, so the regulator does not use the zone, its rooms or its thermal couplings. Select Reconfigure on the zone and choose a heating circuit. If there is none, add one first."

## F. Sprzątanie i stan końcowy: zaliczony

Usunięte: strefa bez nazwy (`p7-24`), „Test pokoj 2” (`p7-25`), pomocnik `Test zawor 3` (`p7-26`, `p7-27`); obieg testowy usunięty w punkcie E.

- Wpis `loaded`, 13 podwpisów identycznych jak w punkcie A (porównanie z zapisem sprzed testu), sprzężenie „Dzienna - Nocna” (`p7-29`).
- 0 zgłoszeń (`p7-28`).
- 0 encji, 0 urządzeń i 0 stanów integracji; `/config/predictive_regulator/` nie istnieje.
- Pięć pomocników szablonowych jak na początku.
- Dziennik: nadal 3 linie ze startu, **żadnych nowych linii**, 0 ERROR i Traceback. Konsola przeglądarki (ostatnie załadowanie strony) bez błędów.

## Uwagi dla administratora (nie są niezaliczeniem)

- Strefa z pustą nazwą wygląda na liście jak pusty wiersz z napisem „Zone”; „no name” pojawia się tylko w zgłoszeniu Napraw. Zgłoszenie mówi „Select Reconfigure on the zone”, a taką strefę trudno wskazać po nazwie.
- Okno usuwania strefy bez nazwy ma tytuł „Usunąć ?” (tekst frontendu HA).
- Okno usuwania każdego podwpisu mówi „Jego urządzenia i encje zostaną trwale usunięte.”, choć integracja ich nie ma, i nie ostrzega, co przestanie działać (tekst frontendu HA).
- `number of devices: 1` i komunikat w formularzu nie mówią, które urządzenie zniknęło.
- Komunikat w formularzu kończy się „save”, a przycisk nazywa się „Zatwierdź”; zgłoszenie Napraw mówi „submit”.
- Teksty integracji są po angielsku przy polskim interfejsie; w polach „Konfiguruj” liczby mają przecinek (`-0,5`), a w opisach kropkę (`-1.5`).
