# Test ręczny w panelu testowego HA: ocena w cyklu, limit ciszy, progi jakości i historia zmian źródła (faza 4 zmiany input-sources, kroki 4.5–4.7)

- Data i godzina: 2026-12-25, ok. 20:20–20:36 CET (godziny z dziennika HA i zapisanych plików).
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z drzewa roboczego (niezacommitowana faza 4). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własne karty, zamknięte po teście.
- Zapisane dane czytano z `.storage/core.config_entries`, `.storage/predictive_regulator.parameters` i `.storage/predictive_regulator.source_history`, bez edycji. Restart: `docker compose -f docker-compose.yaml restart -t 90 ha-dev`.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. kopia konfiguracji, start na nowym kodzie | zaliczony |
| 4.5 (K8). grupa tylko dla domu, zapis bez przeładowania, trwałość po restarcie, odrzucenie limitu 10 | zaliczony |
| 4.6 (K5). jedna zmiana na drugi czujnik i jedna z powrotem | zaliczony |
| 4.7 (K9). brak stanów i encji regulatora, brak wyjątków w dzienniku | zaliczony |
| D1. restart z tym samym źródłem nie dopisuje zmian | zaliczony |
| D2. inne parametry i listy bez zmian po zapisie grupy | zaliczony |
| Stan po przywróceniu | zaliczony |

## Krok 0 i przygotowanie

- Kopia katalogu przy zatrzymanym HA: `.dev/ha-dev/config.bak-p4-input-sources-2026-12-25` (`diff -rq` bez różnic).
- Dwa pomocniki szablonu w °C („Test p4 podloga A” 21, „Test p4 podloga B” 23) i dwa czujniki regulatora „P4 A” i „P4 B” dodano tymi samymi przepływami konfiguracji, wywołanymi przez API zalogowanej strony panelu, bez klikania formularzy. Szablon zależy od `now()`, więc czujnik odzywa się co minutę.
- Listę podłogi strefy „Dzienna” (P4 A, potem P4 B) zapisano w formularzu strefy.
- W „Parameters of the home”, „Basic control”, ustawiono cykl 1 minutę (najmniejsza wartość).
- Poziom dziennika integracji ustawiono na `debug`, żeby widzieć numery cykli.

## 4.5. Limit ciszy i progi

- Menu „Parameters of the home” ma pozycję „Input sources” z limitem ciszy i czterema progami. Menu parametrów strefy „Dzienna” jej nie ma (Comfort, Basic control, Valve and safety, Protection of the thermal mass, Model and AI).
- Limit 10 odrzucony, komunikat nad polem: „Value 10.0 is too small”. Formularz został otwarty.
- Limit 30 i próg podłogi 0,5 zapisane: „Opcje pomyślnie zapisane”.
- Brak przeładowania wpisu. Poznaję to po numerach cykli: cykl 1 o 20:23:15, cykl 2 o 20:24:15, zapis o 20:24:32 (`changed_at` w pliku parametrów), cykl 3 o 20:25:15. Licznik żyje w pamięci wpisu, więc po przeładowaniu zacząłby od 1. Wpis w `core.config_entries` też się nie zmienił.
- Po restarcie HA (20:25:56) formularz pokazał 30 i 0,5, pozostałe progi 0.

## D2. Reszta danych po zapisie grupy

- `offset_lower`, `offset_upper` i `cycle_interval` w pliku parametrów bez zmian, własnych wartości stref brak przed i po.
- Wpis konfiguracji (opcje, podwpisy, lista podłogi P4 A, P4 B) identyczny jak przed zapisem.

## D1. Restart z tym samym źródłem

- Przed restartem historia miała jedną zmianę (brak źródła na P4 A, 20:23:15).
- Po restarcie o 20:25:56 wykonały się cykle (cykl 3 o 20:29:03, więc cykl 1 ok. 20:27:03). Plik historii o 20:28 był bez nowych wpisów.
- Dwóch zmian („brak wartości” i z powrotem), które ADR 0004 dopuszcza przy wolno wstającej integracji czujnika, tu nie było. Pomocnik szablonu wstał przed pierwszym cyklem. Wolno wstającej integracji nie odtwarzano.

## 4.6. Historia zmian źródła

- Przed testem: jedna zmiana, źródło podłogi P4 A.
- 20:28:37: w opcjach pomocnika A ustawiono dostępność `{{ false }}`, stan `unavailable`.
- 20:31:26: dostępność usunięto, stan 21. Obie zmiany wykonano przez API przepływu opcji pomocnika.
- Między zmianami i po powrocie minęły po trzy cykle albo więcej (cykle 3–5 i 6–8).

Wszystkie wpisy `changes` po teście (czas UTC, wejście `floor_temperature`, strefa „Dzienna”):

| Czas | Stare | Nowe |
|---|---|---|
| 2026-12-25T19:23:15.600600+00:00 | brak | `sensor.test_p4_podloga_a` |
| 2026-12-25T19:29:03.252948+00:00 | `sensor.test_p4_podloga_a` | `sensor.test_p4_podloga_b` |
| 2026-12-25T19:32:03.263836+00:00 | `sensor.test_p4_podloga_b` | `sensor.test_p4_podloga_a` |

## 4.7. Stany, rejestr i dziennik

- Po cyklach 1–8 lista stanów (26 stanów) nie ma stanu regulatora. Filtr „regulator” w Narzędziach deweloperskich pokazał „Brak encji”.
- Rejestr encji (25 pozycji) nie ma platformy `predictive_regulator`. Platformy: sun, backup, person, shopping_list, google_translate, template.
- Dziennik z przebiegu testu bez `Traceback` i `ERROR`. Poza cyklami o integracji mówi tylko ostrzeżenie o integracji niestandardowej.

## Odstępstwa i uwagi

Żadne kryterium nie zostało naruszone.

1. Sprawdzono jeden próg (podłogi). Czujnik ma jakość 1, więc próg 0,5 niczego nie odrzuca.
2. Limitu ciszy jako powodu zmiany źródła w panelu nie sprawdzano.
3. Zrzutów ekranu nie zapisano w repo.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p4-input-sources-2026-12-25`. `config` przywrócony przez `cp -a` z `config.bak-p4-input-sources-2026-12-25` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie: kontener działa, panel odpowiada 200, 13 podwpisów, opcje `setpoint` 21,0, brak pliku historii, dziennik bez `Traceback` i `ERROR`.
