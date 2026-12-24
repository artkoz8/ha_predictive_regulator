# Test ręczny w panelu testowego HA: poprawki przed MR, iteracja 1 (faza 8 zmiany parameter-registry, krok 8.7)

- Data i godzina: 2026-12-24, ok. 15:49–15:51 CET (godziny z dziennika HA).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 8). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Interfejs po polsku.
- Zgłoszenia tylko odczytano (bez „Ignoruj”). WebSocket panelu służył tylko do odczytu. Pliki edytowano tylko przy zatrzymanym HA. Restarty: `stop -t 90` i `up -d` usługi `ha-dev`.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. kopia konfiguracji, rejestr zgłoszeń pusty | zaliczony |
| 8.7 (E7). cztery zgłoszenia o wartościach wyuczonych domu na granicach | zaliczony |
| Dziennik bez `Traceback` | zaliczony |
| Stan po przywróceniu | zaliczony |

## Krok 0

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p8-2026-12-24` (`diff -rq` bez różnic).
- W rejestrze zgłoszeń przed testem 0 pozycji.

## 8.7 (E7). Wartości wyuczone domu na granicach

Wpisane do `data.home` z `value_source` `learned`: `mass_protection_duration` 20 (zakres domyślny 20–30), `heating_time` 30 (domyślny 15–30), `veto_threshold` 0 (domyślny 0–0,5), `prediction_horizon` 180 z zakresem 60–180 (`range_source` `administrator`). Cztery zgłoszenia (ostrzeżenia):

> **"Length" reached the lower end of its range**
> "Length" of the home, tuned by the regulator, is 20 min, the lower end of its range from 20 min to 30 min, so it cannot go any lower. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then Protection of the thermal mass.

> **"Heating time" reached the upper end of its range**
> "Heating time" of the home, tuned by the regulator, is 30 min, the upper end of its range from 15 min to 30 min, so it cannot go any higher. Only you can widen the range: select Configure on the integration page, choose Parameters of the home, then Model and AI.

> **"Prediction horizon" reached its highest possible value**
> "Prediction horizon" of the home, tuned by the regulator, is 180 min. No higher value is allowed, so its range from 60 min to 180 min cannot be widened upwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then Model and AI.

> **"Veto threshold" reached its lowest possible value**
> "Veto threshold" of the home, tuned by the regulator, is 0 °C. No lower value is allowed, so its range from 0 °C to 0.5 °C cannot be widened downwards. To set another value yourself, select Configure on the integration page, choose Parameters of the home, then Model and AI.

W `home-assistant.log` i w `docker logs` z czasu testu nie ma `Traceback`.

## Odstępstwa i uwagi

Żadne kryterium nie zostało naruszone.

1. Zgłoszenie o długości ochrony masy nazywa parametr samym „Length”; z tytułu nie wynika, czego to długość (widać to dopiero po grupie w treści).
2. Teksty integracji są po angielsku przy polskim interfejsie.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p8-2026-12-24`. `config` przywrócony przez `cp -a` z `config.bak-p8-2026-12-24` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.
- Zrzutów ekranu nie zapisano w repo.
