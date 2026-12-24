# Test ręczny w panelu testowego HA: formularz strefy (faza 5 zmiany parameter-registry, kroki 5.5-5.7)

- Data i godzina: 2026-12-23, od ok. 23:46 do ok. 23:56 CET.
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 5). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana.
- Formularze wypełniano i zatwierdzano w panelu. WebSocket panelu służył tylko do odczytu (stan wpisu, podwpisy, `repairs/list_issues`, `config_entries/subscribe`). Pliki edytowano tylko przy zatrzymanym HA.

## Wyniki

| Przypadek | Wynik |
|---|---|
| Krok 0. wpis załadowany, 13 podwpisów, trzy pozycje w „Konfiguruj” | zaliczony |
| A (5.5). własna histereza strefy, zmiana domu, wyczyszczenie pola | zaliczony |
| B (5.6). własne korekty komfortu strefy po restarcie | zaliczony |
| C (5.7). usunięcie strefy i nowa strefa o tej samej nazwie | zaliczony |
| E1 (dodatkowy). jedna granica zakresu | zaliczony |
| E2 (dodatkowy). granica bezpieczeństwa strefy poniżej nastawy | zaliczony |
| E3 (dodatkowy). zmiana domu psująca parę w strefie | zaliczony po zmianie warunku początkowego, patrz niżej |
| E4 (dodatkowy). uszkodzony parametr strefy | zaliczony, z uwagą o treści ostrzeżenia |
| E5 (dodatkowy). wygląd | zaliczony, z drobnymi uwagami |

Zapisy parametrów strefy i domu nie przeładowały wpisu: w subskrypcji nie pojawiło się po nich żadne zdarzenie. Przeładowania (`unload_in_progress` i z powrotem `loaded`) przyszły tylko po dodaniu i usunięciu strefy. W żadnym zachowanym dzienniku nie ma `Traceback`.

## Odstępstwa i uwagi

1. E3 w krokach ze zlecenia nie daje nazwy strefy. Po ustawieniu strefie „Length” 20 i próbie ustawienia w domu „Shortest heating pulse” 25 panel pokazał: „The protection cannot be shorter than the shortest heating pulse. This conflicts with 20 min.” Domyślne „Length” domu to też 20, więc para psuje się już w samym domu. Dopiero po ustawieniu w domu „Length” 30 komunikat nazywa strefę.
2. E4: ostrzeżenie mówi „Check the value shown and submit.”, a pole strefy jest puste. Żadna wartość nie jest pokazana w polu, wartość domu stoi tylko w opisie pod polem.
3. Menu grup strefy („Parameters of the zone”) nie podaje nazwy strefy. Nazwę widać dopiero w opisie formularza grupy.
4. E1: komunikat stoi nad pustym polem „range to”, nie nad wypełnionym „range from”.
5. Teksty integracji są po angielsku, a interfejs po polsku (np. „Comfort” i „Zatwierdź”). Pola pokazują przecinek dziesiętny („-0,3”), a opisy i błędy kropkę („-0.5 °C”).
6. Formularze są długie i wymagają przewijania: „Model and AI” ma 12 pól, „Comfort” 10. W oknie 1512x800 widać naraz około 5 pól.

## Krok 0

- Kopia katalogu po zatrzymaniu HA: `.dev/ha-dev/config.bak-p5-2026-12-23` (`diff -rq` bez różnic).
- Stan przed testem: opcje `{'setpoint': 21.0}`, `minor_version` 2, plik ustawień `version` 1, `home.offset_lower` -0.5, `home.offset_upper` 1.5, puste `zones`.
- Po starcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń. Menu „Regulator settings”: „Setpoint”, „Parameters of the home”, „Parameters of a zone”. Wybór strefy: „Dzienna”, „Nocna”. Grupy: „Comfort”, „Basic control”, „Valve and safety”, „Protection of the thermal mass”, „Model and AI”.

## A (5.5). Własna histereza: zaliczony

Opis formularza: „Own values of the zone "Dzienna". An empty field takes the value of the home, named below the field. Submit keeps what you did not change and approves the whole group.”

1. „Basic control” strefy „Dzienna” ma sześć pól (histereza i wyprzedzenie, każde z zakresem). Odstępu cyklu nie ma. „Hysteresis” puste, pod polem: „Value of the home: 0.15 °C.”
2. Wpisano 0.25, „Opcje pomyślnie zapisane”.
3. W domu „Hysteresis” zmieniono z 0,15 na 0.2, zapisane.
4. „Dzienna” po ponownym otwarciu: 0,25, pod polem „Value of the home: 0.2 °C.” Plik (`version` 3): `zones.<Dzienna>.base_hysteresis` = 0.25, `home.base_hysteresis` = 0.2.
5. „Nocna”: wszystkie pola puste, pod „Hysteresis” „Value of the home: 0.2 °C.”
6. W „Dzienna” zaznaczono wartość i usunięto ją klawiszem Delete, zapisano. Po ponownym otwarciu pole puste, pod nim „Value of the home: 0.2 °C.”
7. Plik (`version` 4): `zones` = `{}`, ostatni wpis historii `base_hysteresis` strefy, `old_value` 0.25, `new_value` null, `source` `administrator`.

## B (5.6). Własne korekty komfortu: zaliczony

1. „Comfort” strefy „Dzienna”: oba pola puste, pod nimi wartości domu -0.5 °C i 1.5 °C.
2. Wpisano „Lowest comfort correction” -0.3 i „Highest comfort correction” 0.8, zapisane.
3. Restart HA (ok. 23:49). Plik ustawień przed i po restarcie identyczny (`diff` bez różnic), `version` 5.
4. Panel po restarcie: „Dzienna” -0,3 i 0,8. Dom -0,5 i 1,5. „Nocna”: wszystkie pola „Comfort” puste.
5. Plik: `zones.<Dzienna>` = `offset_lower` -0.3, `offset_upper` 0.8, `home` = `offset_lower` -0.5, `offset_upper` 1.5.

## C (5.7). Usunięcie i ponowne dodanie strefy: zaliczony

1. „Add zone”: „Testowa”, obieg „Parter” (podwpis `01MAJHJ1QY7MFJAWXEXVMNYVH5`).
2. Ustawiono „Hysteresis” 0.3 i korekty -0.2 i 0.6. W pliku (`version` 7) strefa miała `base_hysteresis` 0.3, `offset_lower` -0.2, `offset_upper` 0.6.
3. Usunięto strefę w panelu. W pliku (`version` 8) jej klucza w `zones` nie ma, `skipped` puste. W historii zostały wpisy, w tym trzy z `source: zone_removed` i `new_value: null`. Wartości „Dzienna” bez zmian.
4. Dodano ponownie „Testowa” w „Parter” (nowy podwpis `01MAJHMED694XGXBEDDGT38X8D`).
5. Wszystkie pola puste we wszystkich pięciu grupach: „Comfort” 10, „Basic control” 6, „Valve and safety” 6, „Protection of the thermal mass” 6, „Model and AI” 12. Plik bez wpisu dla nowej strefy.

## E1. Jedna granica zakresu: zaliczony

„Dzienna”, „Model and AI”, „Heating time: range from” 20, „range to” puste. Zapis odrzucony, komunikat nad „Heating time: range to”: „Enter both ends of the range, or leave both empty.” (kod `incomplete_range`).

## E2. Granica bezpieczeństwa: zaliczony

„Dzienna”, „Valve and safety”, „Safety limit” 20.5 przy nastawie 21. Zapis odrzucony, komunikat przy tym polu: „The safety limit of the zone "Dzienna" would not be higher than the setpoint of 21 °C.” (kod `safety_not_above_setpoint_zone`).

## E3. Zmiana domu psująca parę w strefie: zaliczony po zmianie warunku

1. „Dzienna”, „Protection of the thermal mass”, „Length” 20, zapisane.
2. Dom, „Shortest heating pulse” 25: odrzucone bez nazwy strefy (odstępstwo 1, kod `mass_shorter_than_pulse`).
3. Dom, „Length” 30, zapisane (dodatkowy krok).
4. Dom, „Shortest heating pulse” 25: odrzucone przy tym polu: „In the zone "Dzienna" the protection would be shorter than the shortest heating pulse. This conflicts with 20 min.” (kod `mass_shorter_than_pulse_zone`).

## E4. Uszkodzony parametr strefy: zaliczony

Przy zatrzymanym HA dodano do `zones.<Dzienna>`: `"valve_delay": {"value": 99, "range": null, "value_source": "administrator", "range_source": null, "changed_at": "2026-12-23T12:00:00+00:00", "changed_version": 1}`. Pozostałe wpisy strefy bez zmian.

```text
2026-12-23 23:54:36.215+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter valve_delay of zone 01MAFRN08NNR2Z21JPTKXNPGXA: {'value': 99, 'range': None, 'value_source': 'administrator', 'range_source': None, 'changed_at': '2026-12-23T12:00:00+00:00', 'changed_version': 1}
```

- Już przy otwarciu „Valve and safety” pole „Valve delay” jest puste, a nad nim stoi: „The stored value was invalid and is not used. Check the value shown and submit.” (kod `invalid_stored_value`).
- Zapis bez zmian: „Opcje pomyślnie zapisane”. Po ponownym otwarciu ostrzeżenia nie ma.
- Plik (`version` 11): `valve_delay` nie ma w strefie, `skipped` puste, ostatni wpis historii `valve_delay` z `source: damaged`.

## E5. Wygląd: zaliczony

- Nazwa strefy stoi w opisie każdego z oglądanych formularzy grup.
- W widzianych opisach i błędach liczby są wstawione, bez nawiasów klamrowych.
- Uwagi: odstępstwa 2-6.
- Zrzuty (katalog tymczasowy sesji, może zniknąć po restarcie Maca): `/private/tmp/claude-501/s/903289361791/scratchpad/p5-test/`, pliki `shot-*.jpg`. Tam też kopie pliku ustawień i dziennika po etapach.

## Stan końcowy

- Katalog z testu: `.dev/ha-dev/config.test-p5-2026-12-23`. `config` przywrócony przez `cp -a` z `config.bak-p5-2026-12-23` (`diff -rq` bez różnic przed startem), kopia zostaje.
- Po starcie (ok. 23:56): wpis `loaded`, 13 podwpisów, 0 zgłoszeń, strefy „Dzienna” i „Nocna”, opcje `{'setpoint': 21.0}`, `minor_version` 2, plik ustawień `version` 1, `home` z `offset_lower` -0.5 i `offset_upper` 1.5, puste `zones`.

## Czego nie sprawdzono

- Zapisu własnych zakresów strefy (obu granic naraz) i zakresu bez własnej wartości.
- Komunikatu przy braku jakiejkolwiek strefy, usunięcia strefy przy otwartym formularzu i wyładowania wpisu przed zapisem.
- Konsoli przeglądarki, jasnego motywu, wąskiego ekranu.
