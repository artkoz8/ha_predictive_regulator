# Test ręczny w panelu testowego HA: listy źródeł w formularzach i czujnik nasłonecznienia (faza 3 zmiany input-sources, kroki 3.5–3.9)

- Data i godzina: 2026-12-25, ok. 18:11–18:22 CET (godziny z dziennika HA i zapisu konfiguracji).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z drzewa roboczego (niezacommitowana faza 3). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własne karty, zamknięte po teście. Interfejs po polsku.
- Zapisany stan czytano z `.storage/core.config_entries` (tylko wpis `predictive_regulator`) i `.storage/repairs.issue_registry`, bez edycji. Restart: `docker compose -f docker-compose.yaml restart -t 90 ha-dev`.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. kopia konfiguracji, start na nowym kodzie | zaliczony |
| 3.5 (K1). kolejność listy podłogi po otwarciu, restarcie i ponownym wyborze | zaliczony |
| 3.6 (K7). różne listy wody dwóch obiegów, jedna lista zewnętrzna i jedna nasłonecznienia | zaliczony |
| 3.7 (K1). zmiana nastawy formularzem i akcją nie rusza list | zaliczony |
| 3.8 (K11). zgłoszenie po usunięciu czujnika i jego zniknięcie po zapisie listy | zaliczony |
| 3.9 (K20). jeden czujnik, jedna rola, z komunikatem | zaliczony |
| D1. stary formularz strefy nie kasuje listy zapisanej w drugiej karcie | zaliczony |
| D2. rodzaj „Solar irradiance sensor” oferuje tylko encje irradiance | zaliczony |
| D3. opis pod polem encji | zaliczony |
| Dziennik i konsola bez błędów | zaliczony |
| Stan po przywróceniu | zaliczony |

## Krok 0 i przygotowanie

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p3-input-sources-2026-12-25` (`diff -rq` bez różnic). Po starcie w dzienniku jest tylko zwykłe ostrzeżenie o integracji niestandardowej.
- Przed testem: 1 obieg (Parter), 2 strefy, 4 pomieszczenia, urządzenia Temp 1, Temp 2, Wilg 1 i dwa zawory.
- Dodano 7 pomocników szablonu: podłoga A i B, woda C i D, zewnętrzna E (°C), nasłonecznienie F (W/m², klasa irradiance), jasność G (lx, klasa illuminance).
- Urządzenie „Slonce F” dodano klikając formularz. Pomocniki, urządzenia Podloga A, Podloga B, Woda C, Woda D, Zewn E i drugi obieg „Pietro” dodano tymi samymi przepływami konfiguracji, wywołanymi przez API zalogowanej strony panelu, bez klikania formularzy.

## D2 i D3

- Po wyborze rodzaju „Solar irradiance sensor” lista encji miała jedną pozycję: „Test naslonecznienie F”. Czujnika jasności w luksach ani czujników temperatury nie było.
- Opis pod polem „Entity”:

> For a sensor: choose an entity that measures. A value Home Assistant computes, such as an average, a template or the temperature of a weather service, is treated as a measurement too, also by the safety lockout.

## D1. Ta sama strefa w dwóch kartach

1. Karta 1: formularz strefy „Dzienna” otwarty z pustą listą.
2. Karta 2: wybrano Podloga B, potem Podloga A, zapisano. Stan: `floor_sources` = B, A.
3. Karta 1 (nadal z pustą listą): nazwę zmieniono na „Dzienna parter”, zapisano.
4. Stan: nazwa „Dzienna parter”, `floor_sources` = B, A.

Sprawdzono na strefie. List domu w dwóch kartach nie sprawdzano.

## 3.5. Kolejność listy podłogi

- Po ponownym otwarciu formularza: Podloga B, Podloga A. Po restarcie HA (18:14): to samo w formularzu i w zapisie.
- Usunięto B z listy, wybrano ponownie, zapisano. Formularz po otwarciu i zapis: Podloga A, Podloga B. Po tej drugiej zmianie restartu nie powtarzano.

## 3.6. Listy obiegów i domu

- Zapis: Parter `water_sources` = Woda C, Pietro `water_sources` = Woda D.
- „Konfiguruj” ma pozycję „Sources of the home” z dwoma polami: „Outdoor temperature sources” i „Solar irradiance sources”. Lista nasłonecznienia oferowała tylko „Slonce F”.
- Zapis opcji wpisu: `outdoor_sources` = Zewn E, `solar_sources` = Slonce F.

## 3.7. Zmiana nastawy

- Formularz „Setpoint”: 21,0 na 21,5. Potem akcja `predictive_regulator.set_setpoint` w Narzędziach deweloperskich: 22,3.
- Po każdej z dwóch zmian zapis miał te same `outdoor_sources` (Zewn E) i `solar_sources` (Slonce F), a listy strefy i obiegów bez zmian.

## 3.9. Jedna rola czujnika

- Czujnik pomieszczenia (Temp 1 z Salonu) dodany do listy podłogi, zapis odrzucony:

> A chosen sensor belongs to a room. A sensor has one role: a room, or lists of sources.

- Czujnik z listy (Zewn E) dodany do pomieszczenia „Garderoba”, zapis odrzucony:

> A chosen sensor is on a list of sources. A sensor has one role: take it off that list first, in the zone, the heating circuit or Sources of the home.

- Dodatkowo czujnik z listy podłogi (Podloga A) na liście wody obiegu:

> A chosen sensor is on a list of sources of another quantity. A sensor can be on lists of one quantity only.

- Formularz pomieszczenia nie podpowiada czujnika nasłonecznienia.

## 3.8. Zgłoszenia po usunięciu czujnika

- Usunięto z regulatora urządzenia Podloga B (lista podłogi strefy) i Slonce F (lista nasłonecznienia). Naprawy pokazały dwa ostrzeżenia:

> **Zone "Dzienna parter" is missing floor temperature sources**
> The floor temperature sources of the zone "Dzienna parter" name a sensor that was removed, or their stored data is damaged. The regulator uses only the sources that are left, if any. Select Reconfigure on the zone, check its sources and submit.

> **Solar irradiance sources are missing**
> The solar irradiance sources name a sensor that was removed, or their stored data is damaged. The regulator uses only the sources that are left, if any. Select Configure on the integration page, choose Sources of the home, check the list and submit.

- Oba formularze po otwarciu pokazały błąd przy właściwym polu: „A sensor of this list was removed or has damaged data, so it is not in the list. Check the list and save.”
- Oba zapisano bez dotykania list. Zgłoszenie strefy zniknęło po zapisie strefy (zostało tylko o nasłonecznieniu), a drugie po zapisie list domu. Naprawy: „Obecnie nie ma żadnych problemów do naprawy”. Zapis: `floor_sources` = Podloga A, klucza `solar_sources` brak, `outdoor_sources` = Zewn E.

## Dziennik i konsola

- Dziennik HA (przed i po restarcie) bez `Traceback` i `ERROR`; jedyny wpis o `predictive_regulator` to ostrzeżenie o integracji niestandardowej.
- W konsoli karty nie było komunikatów pasujących do `predictive|Error|error` (odczyt obejmuje tylko czas od ostatniego załadowania strony).

## Odstępstwa i uwagi

Żadne kryterium nie zostało naruszone.

1. Listy wyboru źródeł pokazują też czujniki pomieszczeń i czujniki z list innych wielkości. O konflikcie administrator dowiaduje się dopiero po „Zatwierdź”.
2. Teksty integracji są po angielsku przy polskim interfejsie.
3. Zrzutów ekranu nie zapisano w repo.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p3-input-sources-2026-12-25`. `config` przywrócony przez `cp -a` z `config.bak-p3-input-sources-2026-12-25` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: kontener działa, panel odpowiada 200, 13 podwpisów, opcje `setpoint` 21,0, 0 zgłoszeń, dziennik bez `Traceback` i `ERROR`.
