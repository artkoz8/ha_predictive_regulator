# Test ręczny w panelu testowego HA: zgłoszenie o ciszy po poprawkach (faza 6 zmiany input-sources, krok 6.7)

- Data i godzina: 2026-12-26, ok. 20:30–20:55 CET (godziny z zegara przeglądarki i rejestru zgłoszeń, czas lokalny).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z drzewa roboczego (niezacommitowana faza 6). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna grupa kart, zamknięta po teście.
- Dowody: komenda panelu `repairs/list_issues`, panel Naprawy (zrzuty oglądane w trakcie), dziennik HA. Zegara nie zmieniano.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. kopia konfiguracji, start na nowym kodzie | zaliczony |
| 6.7.1. przez pierwsze 10 minut brak zgłoszenia | zaliczony |
| 6.7.2. po limicie 15 minut zgłoszenie z nowym tekstem | zaliczony |
| 6.7.3. limit 30 minut: zgłoszenie zostaje i podaje 30 min | zaliczony |
| 6.7.4. po powrocie liczby zgłoszenie znika w następnym cyklu | zaliczony |
| D1. wyłączona encja czujnika | zaliczony |
| D2. dziennik bez `Traceback` i `ERROR` | zaliczony |
| Stan po przywróceniu | zaliczony |

## Krok 0 i przygotowanie

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p6-input-sources-2026-12-26` (`diff -rq` bez różnic).
- Dwa pomocniki szablonu bez urządzenia: „Test p6 temp A” (21 °C, dostępność sterowana przełącznikiem pomocniczym „p6 a dostepny”) i „Test p6 temp B” (23 °C). Czujniki regulatora „P6 A” i „P6 B” dodane o 20:31:28. Pomocniki i czujniki dodano przepływami konfiguracji przez API zalogowanej strony panelu.
- W „Parameters of the home” zapisano w formularzach panelu limit ciszy 15 minut („Input sources”) i cykl 1 minutę („Basic control”).

## 6.7.1. Pierwsze 10 minut

- „P6 A” przeszedł w „niedostępny” o 20:35:06.
- Zgłoszenia o „P6 A” nie było o 20:35:19, 20:37:20, 20:40:22, 20:43:24, 20:46:20 i 20:49:20.

## 6.7.2. Po limicie 15 minut

- Zgłoszenie utworzone o 20:50:06, w pierwszym cyklu po upływie pełnych 15 minut.
- Tytuł: „Sensor "P6 A" gives no valid reading”. Treść: „The sensor "P6 A" gives no valid reading, or its entity is missing or disabled, so the regulator does not use it. Check its power, its connection and its entity. This issue disappears when the sensor gives a valid reading again. The silence limit is now 15 min. A sensor that reports less often than that needs a longer limit: select Configure on the integration page, choose Parameters of the home, then Input sources.”
- W treści nie ma „for longer than”.

## 6.7.3. Limit 30 minut

- Limit zapisany w formularzu ok. 20:52:30.
- O 20:53:53 zgłoszenie „P6 A” trwa z tym samym czasem utworzenia (20:50:06) i limitem „30 min”. Treść w panelu: „The silence limit is now 30 min.”.
- W tym samym czasie zniknęły zgłoszenia „Temp 1”, „Temp 2”, „Wilg 1” i „P6 B”. To szablony o stałej wartości, które mają liczbę, więc przy dłuższym limicie ich odczyt jest znów ważny.

## 6.7.4. Powrót liczby

- Przełącznik włączony o 20:54:05, encja ma wartość 21,0.
- O 20:54:07, po najbliższym cyklu, zgłoszenia nie ma. Panel: „Obecnie nie ma żadnych problemów do naprawy”.

## D1. Wyłączona encja

- Encję „Test p6 temp B” wyłączono w rejestrze o 20:32:15. Zgłoszenie „P6 B” powstało o 20:33:06, w najbliższym cyklu, bez czekania na limit.
- Tekst pasuje do przypadku: wymienia encję brakującą albo wyłączoną i każe ją sprawdzić. Dwa ostatnie zdania o limicie ciszy w tym przypadku nic nie wnoszą, ale nie wprowadzają w błąd.
- Encję włączono o 20:33:23. O 20:35:04 zgłoszenia już nie było (dokładnej chwili zniknięcia nie mierzono).

## D2. Dziennik

- `home-assistant.log` z przebiegu testu: 0 `Traceback`, 0 `ERROR`. Jedyny wpis o `predictive_regulator` to ostrzeżenie HA o niesprawdzonej integracji niestandardowej.

## Czego nie sprawdzano

- Przypadku, w którym inna encja tego samego urządzenia dawno milczy. Pomocniki szablonu mają po jednej encji. Ten przypadek obejmują testy automatyczne.
- „Ignoruj” na zgłoszeniu o ciszy.
- Encji usuniętej z rejestru.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p6-input-sources-2026-12-26`. `config` przywrócony przez `cp -a` z `config.bak-p6-input-sources-2026-12-26` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie (20:55): kontener działa, panel odpowiada 200, dziennik bez `Traceback` i `ERROR`.
