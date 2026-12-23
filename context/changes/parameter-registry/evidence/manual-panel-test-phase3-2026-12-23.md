# Test ręczny w panelu testowego HA: start bez pliku rejestru i z uszkodzonym plikiem (faza 3 zmiany parameter-registry, krok 3.5)

- Data i godzina: 2026-12-23, od ok. 17:38 do ok. 17:43 CET.
- Środowisko: testowe HA, kontener `termostat-ha-dev`, panel http://localhost:18123, HA 2026.12.2, kod integracji z repo (niezacommitowana faza 3). Produkcyjnego HA nie dotykano.
- Przeglądarka: Claude in Chrome, własna karta, zamknięta po teście. Sesja konta testowego była już zalogowana.
- Stan odczytywany z WebSocket panelu (stan wpisu, podwpisy, `repairs/list_issues`), ze zrzutów ekranu, z pliku rejestru i z dziennika. Plik rejestru edytowany tylko przy zatrzymanym HA.
- Z dzienników poniżej pominięto jedną linię pomocniczej integracji `pm009_probe` (wynik próby bibliotek).

## Wyniki

| Przypadek | Wynik |
|---|---|
| A. start bez pliku i restart | zaliczony |
| B. niepoprawny JSON | zaliczony |
| C1. zawartość `{}` | zaliczony |
| C2. `data` jest listą | zaliczony |
| D. uszkodzony parametr i restart | zaliczony |
| E. plik nowszej wersji | zaliczony według planu (start zatrzymany czytelnym błędem, plik nietknięty); ślad błędu w dzienniku zapisuje HA |

Wiersz 3.5 w planie został odhaczony: kryterium 3.5 (`plan.md:632`) obejmuje start bez pliku i z uszkodzonym plikiem, a plik nowszej wersji ma według `plan.md:46`, `plan.md:344` i ADR 0003 punkt 15 zatrzymać start czytelnym błędem i zostać nietknięty, co test potwierdził. Ostrzejszy warunek o `Traceback` w E pochodził ze zlecenia testu, nie z planu.

## Odstępstwa od oczekiwań

1. **E: wyjątek w dzienniku ze ścieżkami integracji.** Komunikat i `Traceback` zapisuje rdzeń HA (`homeassistant.config_entries`, `logger.exception` dla każdego `ConfigEntryError`; sprawdzone w kodzie HA w kontenerze). Integracja rzuca `ConfigEntryError` celowo, z `from err`, więc ślad obejmuje `parameter_store.py`, `schema.py` i `__init__.py`. To nie jest awaria, ale warunek „brak `Traceback` ze ścieżką integracji” nie jest tu spełniony. Rozstrzygnięcie sesji głównej: przypadek E nie należy do kryterium 3.5, a warunek o `Traceback` pochodził ze zlecenia, nie z planu.
2. B do E: zgłoszenie HA o uszkodzonym pliku z przypadku B (`storage_corruption`, waga „Krytyczny błąd”) zostało w Naprawach przy następnych startach C1, C2, D i E, mimo odłożenia pliku `.corrupt.*`. To zachowanie HA. Zniknęło dopiero po przywróceniu kopii `config`.
3. D: linia ostrzeżenia dla parametru domu brzmi `... safety_limit of zone None: ...`. Napis „zone None” jest mylący dla czytającego (drobne).
4. E: komunikat w panelu i dzienniku jest po angielsku przy polskim interfejsie (tylko `en.json`).

## A. Start bez pliku: zaliczony

Przed startem pliku `.storage/predictive_regulator.parameters` nie było.

Pierwszy start:

```text
2026-12-23 17:38:59.699+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:38:59.699+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

Plik po starcie:

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "952370025cc94527b02d19392029b801",
    "version": 0,
    "home": {},
    "zones": {},
    "history": [],
    "skipped": [],
    "rebuilt_from": null
  }
}
```

Restart: ten sam `registry_id`, `version` 0, suma SHA-256 pliku bez zmian (`5e3549aa…a272`).

```text
2026-12-23 17:39:20.388+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:39:20.389+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

Panel po obu startach: wpis `loaded`, 13 podwpisów, 0 zgłoszeń.

## B. Niepoprawny JSON: zaliczony

Zawartość przed startem: `{"version": 1, ` (15 bajtów). Odłożony plik `predictive_regulator.parameters.corrupt.2026-12-23T16:39:41.822688+00:00` ma tę samą zawartość.

```text
2026-12-23 17:39:40.917+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:39:40.917+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:39:41.821+01:00 ERROR (SyncWorker_1) [homeassistant.util.json] Could not parse JSON content: /config/.storage/predictive_regulator.parameters
Traceback (most recent call last):
  File "/usr/src/homeassistant/homeassistant/util/json.py", line 72, in load_json
    return orjson.loads(fdesc.read())  # type: ignore[no-any-return]
           ~~~~~~~~~~~~^^^^^^^^^^^^^^
meteorjson.JSONDecodeError: unexpected end of data: line 1 column 16 (char 15)
2026-12-23 17:39:41.823+01:00 ERROR (MainThread) [homeassistant.helpers.storage] Unrecoverable error decoding storage predictive_regulator.parameters at /config/.storage/predictive_regulator.parameters; This may indicate an unclean shutdown, invalid syntax from manual edits, or disk corruption; The corrupt file has been saved as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-23T16:39:41.822688+00:00; It is recommended to restore from backup: Error while loading /config/.storage/predictive_regulator.parameters: unexpected end of data: line 1 column 16 (char 15)
```

Błędy i `Traceback` pochodzą z `homeassistant.util.json` i `homeassistant.helpers.storage`, bez ścieżek integracji.

Nowy plik:

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "f85aab7460304749a386c4681617471b",
    "version": 0,
    "home": {},
    "zones": {},
    "history": [],
    "skipped": [],
    "rebuilt_from": null
  }
}
```

Panel: wpis `loaded`, 13 podwpisów. Naprawy: „1 problem do naprawy”, „Storage corruption detected for predictive_regulator.parameters”, „Krytyczny błąd”, źródło „Home Assistant Core Integration”.

## C1. Zawartość `{}`: zaliczony

```text
2026-12-23 17:40:10.330+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:10.330+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:11.355+01:00 ERROR (SyncWorker_3) [custom_components.predictive_regulator.parameter_store] /config/.storage/predictive_regulator.parameters holds no parameter registry; the file is kept as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-23T16:40:11.354790+00:00 and every parameter has its default
```

Jedna linia „holds no parameter registry”. Odłożony plik zawiera `{}`. Nowy plik:

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "53d449cd1abb4411b3e69343ab77de4c",
    "version": 0,
    "home": {},
    "zones": {},
    "history": [],
    "skipped": [],
    "rebuilt_from": "predictive_regulator.parameters.corrupt.2026-12-23T16:40:11.354790+00:00"
  }
}
```

Panel: wpis `loaded`, 13 podwpisów; jedyne zgłoszenie to pozostałość z B.

## C2. `data` jest listą: zaliczony

```text
2026-12-23 17:40:30.780+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:30.780+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:31.729+01:00 ERROR (SyncWorker_5) [custom_components.predictive_regulator.parameter_store] /config/.storage/predictive_regulator.parameters holds no parameter registry; the file is kept as /config/.storage/predictive_regulator.parameters.corrupt.2026-12-23T16:40:31.727940+00:00 and every parameter has its default
```

Jedna linia „holds no parameter registry”. Odłożony plik zawiera podaną treść z `"data":[]`. Nowy plik:

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "3778b71663f34c0cb4293c6deb17068e",
    "version": 0,
    "home": {},
    "zones": {},
    "history": [],
    "skipped": [],
    "rebuilt_from": "predictive_regulator.parameters.corrupt.2026-12-23T16:40:31.727940+00:00"
  }
}
```

Panel: wpis `loaded`, 13 podwpisów; jedyne zgłoszenie to pozostałość z B.

## D. Uszkodzony parametr: zaliczony

Plik przed startem (wzorzec z A z dopisanym `safety_limit` = 99):

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "952370025cc94527b02d19392029b801",
    "version": 0,
    "home": {
      "safety_limit": {
        "value": 99,
        "range": null,
        "value_source": "administrator",
        "range_source": null,
        "changed_at": "2026-12-23T12:00:00+00:00",
        "changed_version": 1
      }
    },
    "zones": {},
    "history": [],
    "skipped": [],
    "rebuilt_from": null
  }
}
```

```text
2026-12-23 17:40:51.987+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:51.988+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:40:53.122+01:00 WARNING (MainThread) [custom_components.predictive_regulator.registry] Ignoring damaged parameter safety_limit of zone None: {'value': 99, 'range': None, 'value_source': 'administrator', 'range_source': None, 'changed_at': '2026-12-23T12:00:00+00:00', 'changed_version': 1}
```

Plik po starcie: `version` 0 → 1, wpis usunięty z `home`, pozycja w `skipped`, w historii `source: damaged`.

```json
{
  "version": 1,
  "minor_version": 1,
  "key": "predictive_regulator.parameters",
  "data": {
    "registry_id": "952370025cc94527b02d19392029b801",
    "version": 1,
    "home": {},
    "zones": {},
    "history": [
      {
        "version": 1,
        "time": "2026-12-23T16:40:53.122662+00:00",
        "key": "safety_limit",
        "zone_id": null,
        "old_value": null,
        "new_value": null,
        "old_range": null,
        "new_range": null,
        "source": "damaged"
      }
    ],
    "skipped": [
      {
        "key": "safety_limit",
        "zone_id": null,
        "raw": {
          "value": 99,
          "range": null,
          "value_source": "administrator",
          "range_source": null,
          "changed_at": "2026-12-23T12:00:00+00:00",
          "changed_version": 1
        }
      }
    ],
    "rebuilt_from": null
  }
}
```

Restart: `version` nadal 1, suma SHA-256 bez zmian (`ab31d2a1…40b9`), brak ostrzeżenia.

```text
2026-12-23 17:41:12.363+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:41:12.363+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

Panel po obu startach: wpis `loaded`, 13 podwpisów; jedyne zgłoszenie to pozostałość z B. Sama integracja nie tworzy zgłoszenia o uszkodzonym parametrze.

## E. Plik nowszej wersji: zaliczony według planu (start zatrzymany czytelnym błędem, plik nietknięty); ślad błędu w dzienniku zapisuje HA

Wzorzec z A z `"version": 2` w nagłówku. SHA-256 przed startem i po nim: `010314ca2674cfcf05bd23dc732f5afd1828f2e299a528fe425f61e9611d6c56`. Żaden plik `.corrupt.*` nie powstał.

```text
2026-12-23 17:41:32.577+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:41:32.578+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:41:33.439+01:00 ERROR (MainThread) [homeassistant.config_entries] Error setting up entry Predictive Regulator for predictive_regulator: The parameter file /config/.storage/predictive_regulator.parameters has format version 2, but this version of Predictive Regulator reads version 1. Update the integration. The file was not changed
Traceback (most recent call last):
  File "/config/custom_components/predictive_regulator/parameter_store.py", line 372, in async_load_registry
    return await _async_read(hass, entry, path)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/config/custom_components/predictive_regulator/parameter_store.py", line 325, in _async_read
    raw = await schema.async_load_stored(store)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/config/custom_components/predictive_regulator/schema.py", line 374, in async_load_stored
    return await store.async_load()
           ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/src/homeassistant/homeassistant/helpers/storage.py", line 384, in async_load
    result = await self._async_load()
             ^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/src/homeassistant/homeassistant/helpers/storage.py", line 404, in _async_load
    return await self._async_load_data()
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/src/homeassistant/homeassistant/helpers/storage.py", line 491, in _async_load_data
    raise UnsupportedStorageVersionError(
        self.key, data["version"], self._max_readable_version
    )
homeassistant.exceptions.UnsupportedStorageVersionError: Storage file predictive_regulator.parameters has version 2 which is newer than the max supported version 1; upgrade Home Assistant or restore from a backup

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  File "/usr/src/homeassistant/homeassistant/config_entries.py", line 1017, in __async_setup_with_context
    setup_result: bool | None = await component.async_setup_entry(
                                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
        hass, self
        ^^^^^^^^^^
    )  # type: ignore[func-returns-value]
    ^
  File "/config/custom_components/predictive_regulator/__init__.py", line 226, in async_setup_entry
    parameters = await async_load_registry(hass, entry)
                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/config/custom_components/predictive_regulator/parameter_store.py", line 375, in async_load_registry
    raise ConfigEntryError(
    ...<7 lines>...
    ) from err
homeassistant.exceptions.ConfigEntryError: The parameter file /config/.storage/predictive_regulator.parameters has format version 2, but this version of Predictive Regulator reads version 1. Update the integration. The file was not changed
```

Panel: wpis `setup_error`, klucz `newer_parameter_file`, `found` 2, `supported` 1. Na stronie integracji sekcja „Wymaga uwagi”, „Błąd konfiguracji: The parameter file /config/.storage/predictive_regulator.parameters has format version 2, but this version of Predictive Regulator reads version 1. Update the integration. The file was not changed.” Przyciski dodawania są nieaktywne, 13 podwpisów widocznych.

## Stan końcowy

`config` przywrócony z kopii (`diff -rq` bez różnic przed startem). Po starcie: wpis `loaded`, 13 podwpisów, 0 zgłoszeń, nowy domyślny plik rejestru (`version` 0, `registry_id` `e78752b82cd040aa9ddd03ad5bbf175a`, puste `home`, `zones`, `history`, `skipped`, `rebuilt_from: null`).

```text
2026-12-23 17:42:04.159+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration pm009_probe which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
2026-12-23 17:42:04.160+01:00 WARNING (SyncWorker_0) [homeassistant.loader] We found a custom integration predictive_regulator which has not been tested by Home Assistant. This component might cause stability problems, be sure to disable it if you experience issues with Home Assistant
```

- Kopia sprzed testu: `.dev/ha-dev/config.bak-p3-2026-12-23`.
- Katalog `config` z testu (stan po E): `.dev/ha-dev/config.test-p3-2026-12-23`.

## Czego nie sprawdzono

- Działania cyklu regulatora (linie cyklu są na poziomie DEBUG, którego dziennik testowy nie zapisuje).
- Konsoli przeglądarki.
