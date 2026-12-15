---
date: 2026-12-15T11:39:08+01:00
researcher: Claude
git_commit: 4aab90eaeb2d741ba4041ea95a1d7dbe970f2802
branch: main
repository: termostat
topic: "S-01 installation-config: opis instalacji konfiguracją (pomieszczenia, strefy, kondygnacje, łączenie, sąsiedztwo, zawory, czujniki, nastawa, offset)"
tags: [research, codebase, config-flow, config-subentries, selectors, entity-registry, area-registry, floor-registry, probatio]
status: complete
last_updated: 2026-12-15
last_updated_by: Claude
---

# Research: S-01 installation-config — opis instalacji konfiguracją

**Date**: 2026-12-15T11:39:08+01:00
**Researcher**: Claude
**Git Commit**: 4aab90eaeb2d741ba4041ea95a1d7dbe970f2802
**Branch**: main
**Repository**: termostat (bez zdalnego `origin`, więc bez linków do GitHuba)

## Research Question

Co jest potrzebne, żeby zaplanować kawałek S-01 z roadmapy: administrator opisuje instalację wyłącznie konfiguracją (pomieszczenia, strefy, kondygnacje, łączenie pomieszczeń, sąsiedztwo stref, zawory ze znaczeniem stanu „otwarty”, czujniki, główna nastawa i offset strefy z ograniczonego zakresu; PRD FR-001…FR-004). Jaki jest stan kodu, co daje API konfiguracji HA 2026.12.2 i co wymagania mówią, a czego nie mówią.

## Summary

1. **Kod:** integracja ma jeden pusty wpis konfiguracji (`data={}`, `VERSION = 1`, `single_config_entry: true`), cykl co 5 min i zero formularzy. Krok `user` celowo nie pokazuje formularza, bo formularz wniósłby typ `Any` spoza zamkniętej listy wyjątków mypy. S-01 to pierwsza zmiana, która musi tę listę świadomie rozszerzyć.
2. **API HA 2026.12.2:** podwpisy konfiguracji (config subentries) działają i pasują do list obiektów (pomieszczenia, strefy, kondygnacje). Mają cztery własności ważne dla planu:
   - dodanie, zmiana i usunięcie podwpisu nie przeładowuje wpisu, tylko woła słuchaczy zmian;
   - usuwanie podwpisu jest wbudowane w UI i integracja nie może go zablokować;
   - HA nie zna odwołań między podwpisami, więc ich spójność (np. pomieszczenie → usunięta strefa) jest w całości po stronie integracji;
   - `NumberSelector` sam odrzuca wartość spoza `min`/`max`, a `EntitySelector` po stronie serwera sprawdza tylko domenę, nie klasę urządzenia.
3. **Walidacja to probatio, nie voluptuous.** HA 2026.12 waliduje schematy biblioteką probatio i podstawia ją pod nazwę `voluptuous`. Typy HA mówią `probatio.Schema`, a wywołanie schematu zwraca `Any`.
4. **HA ma własne rejestry obszarów i kondygnacji** z polami, które pokrywają się z modelem instalacji: obszar ma kondygnację, encję temperatury i encję wilgotności, kondygnacja ma poziom (`level`). Integracja może je tylko czytać, bez tworzenia encji. Czy pomieszczenie i kondygnacja regulatora to obszar i kondygnacja HA, czy własne byty, to luka do decyzji właściciela.
5. **Wymagania opisują byty, ale nie relacje.** Żaden dokument nie definiuje relacji pomieszczenie–strefa, „łączenia pomieszczeń” ani „sąsiedztwa stref”. Są też sprzeczności: offset strefy a offset pokoju, `Store` a podwpisy jako miejsce konfiguracji, przypisanie krzywej w FR-002 a krzywe dopiero w S-10, nastawa domu jako konfiguracja a nastawa zmieniana przez użytkownika w S-16. Roadmapa podaje dla S-01 „Unknowns: —”, choć te luki istnieją.
6. **Testowe HA nie ma na czym testować:** nie ma żadnej encji `switch`, żadnego czujnika temperatury ani wilgotności i żadnej kondygnacji. Encje bez sprzętu da helper template (UI, bez restartu).

## Detailed Findings

### Stan kodu integracji

- Wpis tworzony bez formularza, z pustymi danymi i wersją 1 ([config_flow.py:19-25](custom_components/predictive_regulator/config_flow.py:19)).
- Manifest pozwala na jeden wpis (`"single_config_entry": true`, [manifest.json:12](custom_components/predictive_regulator/manifest.json:12)), nie deklaruje zależności (`"dependencies": []`, :6).
- Stan w `entry.runtime_data` z typem `PredictiveRegulatorConfigEntry` ([__init__.py:27-35](custom_components/predictive_regulator/__init__.py:27)); cykl `async_track_time_interval` rejestrowany przez `entry.async_on_unload` ([__init__.py:87-91](custom_components/predictive_regulator/__init__.py:87)).
- `CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)` z wyjątkiem `Any` ([__init__.py:24](custom_components/predictive_regulator/__init__.py:24)).
- Odstęp cyklu to stała, którą ma zastąpić rejestr parametrów ([const.py:12-13](custom_components/predictive_regulator/const.py:12)).
- Tłumaczenia mają tylko krok `user`, przerwanie `single_instance_allowed` i zgłoszenie wersji HA ([translations/en.json](custom_components/predictive_regulator/translations/en.json)); test pilnuje tych kluczy ([tests/test_package.py:158-173](tests/test_package.py:158)).
- Testy: fikstura pustego `MockConfigEntry` ([tests/conftest.py:16-22](tests/conftest.py:16)), test flow z przerwaniem drugiego wpisu ([tests/test_config_flow.py:35-61](tests/test_config_flow.py:35)), testy cyklu, przeładowania i wersji HA ([tests/test_init.py](tests/test_init.py)). Test pilnuje, że integracja nie tworzy encji ani stanów ([tests/test_init.py:82-102](tests/test_init.py:82)).

### Podwpisy konfiguracji (config subentries) w HA 2026.12.2

Ścieżki względem `/usr/src/homeassistant/homeassistant/` w obrazie `raspberrypi4-64-homeassistant:2026.12.2`.

- `ConfigSubentry` to zamrożona dataclass z polami `data`, `subentry_id`, `subentry_type`, `title`, `unique_id` (`config_entries.py:415`). `ConfigEntry.subentries` to `MappingProxyType[str, ConfigSubentry]`, pomocnik `get_subentries_of_type`.
- Typy podwpisów deklaruje `async_get_supported_subentry_types` klasy flow (`config_entries.py:3283`). Przycisk „zmień” w UI pojawia się, gdy flow podwpisu ma `async_step_reconfigure` (`config_entries.py:675-680`).
- Klasa `ConfigSubentryFlow` (`config_entries.py:3979`): `async_create_entry(title, data, unique_id)` tylko przy źródle `user`, zmiana przez `async_update_and_abort`, pomocniki `_get_entry()` i `_get_reconfigure_subentry()`.
- **Przeładowania nie ma.** Dodanie (`async_add_subentry`, :2911), usunięcie (`async_remove_subentry`, :2921) i zmiana (`async_update_subentry`, :2933) idą przez `_async_update_entry`, który kończy się `_async_save_and_notify` (:2893, :2976). Ta metoda woła słuchaczy zmian wpisu, planuje zapis i nic więcej (:2897-2908).
- `ConfigSubentryFlow.async_update_reload_and_abort` (:4081) przeładowuje tylko przy zmianie podwpisu i rzuca `ValueError`, gdy wpis ma słuchacza zmian (:4114-4115). Dodania ani usunięcia nie przeładowuje. Wzorzec core z przeładowaniem na każdą zmianę: słuchacz wołający `async_schedule_reload` (integracja `bayesian`, `__init__.py:12-22`, wg raportu subagenta).
- **Usuwanie** podwpisu: komenda WebSocket `config_entries/subentries/delete` dla administratora (`components/config/config_entries.py:861-881`). Przy usunięciu HA czyści powiązania podwpisu w rejestrze urządzeń, encji i zgłoszeń (`config_entries.py:2882-2891`). Integracja nie ma haka, który zablokuje usunięcie.
- `unique_id` podwpisu jest unikalne w obrębie wpisu; duplikat daje przerwanie `already_configured` (`_raise_if_subentry_unique_id_exists`, :2979). `None` się nie liczy.
- **Odwołania między podwpisami** HA nie wspiera ani nie sprawdza. Subagent nie znalazł w 48 integracjach core z podwpisami przypadku, w którym podwpis wskazuje inny podwpis (szukanie: `grep -rl ConfigSubentryFlow components/`).
- **Tłumaczenia** (hassfest 2026.12.2, `script/hassfest/translations.py:274-280, 508`): `config_subentries.<typ>` wymaga `entry_type` i `initiate_flow`. Przykład w dokumentacji (Context7) ma jeszcze `title` i nie ma tych kluczy; rozstrzyga hassfest.
- **Zapis:** wszystkie wpisy wszystkich integracji są w jednym pliku `.storage/core.config_entries`, zapis z opóźnieniem 1 s przepisuje cały plik (`config_entries.py:142`, `helpers/storage.py`, wg raportu subagenta). Limitu liczby podwpisów nie ma.
- 48 integracji core używa podwpisów. Wzorce wskazane przez subagenta: `bayesian` (podwpis z `EntitySelector`, reconfigure, kontrola duplikatów, słuchacz z przeładowaniem) i `energyid` (podwpis z identyfikatorem encji z rejestru, śledzenie rejestru).

### Opcje i reconfigure wpisu głównego

- `OptionsFlow.config_entry` to właściwość bez settera; `OptionsFlowWithConfigEntry` jest wycofywana (`config_entries.py:4271-4281`, wg raportu subagenta).
- `OptionsFlowWithReload` istnieje (`config_entries.py:4306`): przeładowuje wpis po zmianie opcji i nie wolno jej używać ze słuchaczem zmian wpisu.
- Reconfigure wpisu głównego: `async_update_reload_and_abort` z `data`, `data_updates`, `options` (`config_entries.py:3774`).
- Kod HA nie wyznacza, co jest w `data`, a co w `options`. Wzorzec core (bayesian, generic_thermostat): ustawienia globalne w `options`, obiekty z listy jako podwpisy; generic_thermostat trzyma cały formularz w `options`, a `data={}`.

### Selektory i walidacja (probatio)

- `homeassistant/__init__.py:14-18` podstawia probatio pod nazwę `voluptuous` (`install_as_voluptuous()`). `async_show_form` przyjmuje `data_schema: probatio.Schema` (`data_entry_flow.py:766`).
- Schemat jest sprawdzany w menedżerze flow, zanim wykona się krok; błąd daje odpowiedź 400 z `errors` i krok w ogóle się nie wywołuje (`data_entry_flow.py:398-425`, `helpers/data_entry_flow.py:129-130`, wg raportu subagenta).
- `NumberSelector.__call__` odrzuca wartość mniejszą od `min` i większą od `max` (`helpers/selector.py:1540-1550`). Komunikat z własnym kluczem tłumaczenia wymaga walidacji w kroku i `errors={"pole": "klucz"}`.
- `EntitySelector` ma filtr `domain`, `device_class`, `integration`, `multiple`, `reorder`, `include_entities`, `exclude_entities`. Po stronie serwera `validate` sprawdza tylko domenę i listy włącz/wyklucz, nie `device_class` (`helpers/selector.py:1176-1199`). Przyjmuje `entity_id` albo identyfikator z rejestru (`cv.entity_id_or_uuid`).
- `AreaSelector`, `FloorSelector` (z `multiple`), `SelectSelector`, `ObjectSelector` z `fields`, sekcje formularza `data_entry_flow.section(...)` są dostępne (wg raportu subagenta, `helpers/selector.py:369, 1236`).
- probatio ma `py.typed`, ale `__call__` schematów zwraca `Any` (`probatio/_compile.py:197`, `probatio/_engine.py:213, 674`).

### Odwołania do encji i rejestry HA

- Rejestr encji: `async_validate_entity_id`, `async_resolve_entity_id`, `async_validate_entity_ids` przyjmują `entity_id` albo UUID i zwracają `entity_id` (`helpers/entity_registry.py:3146-3176`, wg raportu subagenta). `async_track_entity_registry_updated_event` dopasowuje także po starym `entity_id` (`helpers/event.py:409`).
- Jak core trzyma odwołania (wg raportu subagenta): `group` trzyma `entity_id` i nie śledzi zmiany nazwy; `generic_thermostat` trzyma `entity_id` w opcjach i po zmianie nazwy przepisuje opcje i przeładowuje wpis (`generic_thermostat/__init__.py:62-82`, `helpers/helper_integration.py`); `energyid` zapisuje w podwpisie UUID z rejestru i rozwiązuje go przy starcie.
- Rejestr obszarów: `AreaEntry` ma `aliases`, `floor_id`, `humidity_entity_id`, `icon`, `id`, `labels`, `picture`, `temperature_entity_id` (`helpers/area_registry.py:74-84`). Przy zapisie HA sprawdza, że encja temperatury i wilgotności to `sensor` z odpowiednią klasą urządzenia (wg raportu subagenta, :623-650). Zmiana `entity_id` czujnika przepisuje te pola, usunięcie encji zostawia nieaktualne odwołanie.
- Rejestr kondygnacji: `FloorEntry` ma `aliases`, `floor_id`, `icon`, `level: int | None`; kondygnacje są sortowane po `level` (wg raportu subagenta, `helpers/floor_registry.py:75-110`). Usunięcie kondygnacji zeruje `floor_id` w jej obszarach; usunięcie obszaru czyści `area_id` tylko w rejestrach urządzeń i encji, nie w cudzych wpisach konfiguracji.
- Zdarzenia: `area_registry_updated`, `floor_registry_updated` (create, remove, update, reorder).

### Zawory w domenach HA

- `switch` ma klasy `outlet` i `switch`; `valve` ma klasy `water` i `gas` oraz stany open/closed/opening/closing; żadna domena nie ma klasy „zawór ogrzewania” (wg raportu subagenta, `components/switch/const.py:19-23`, `components/valve/const.py:28-51`).
- Odwróconą logikę core nazywa `invert` (`switch_as_x`, `CONF_INVERT`): przy `invert` otwarcie wysyła `turn_off`. To jedyny wzorzec core dla „który stan znaczy otwarty”.

### Testy podwpisów w pytest-homeassistant 2026.12.2

- `MockConfigEntry(..., subentries_data=[ConfigSubentryData(...)], version, minor_version)`; z `subentry_id` w danych `ConfigSubentryDataWithId`; pomocnik `start_subentry_reconfigure_flow` (`pytest_homeassistant/common.py:1103-1228`, wg raportu subagenta).
- Przebieg: `hass.config_entries.subentries.async_init((entry_id, typ), context={"source": SOURCE_USER})`, potem `.subentries.async_configure(flow_id, dane)`. Wzorzec: `tests/components/bayesian/test_config_flow.py` na tagu 2026.12.2.
- Migracja: `VERSION`/`MINOR_VERSION` w klasie flow, `async_migrate_entry`; osobnej migracji podwpisów nie ma, robi się ją przez `async_update_subentry` (wg raportu subagenta, `config_entries.py:1300-1327`).

### Testowe HA (`ha-dev`, localhost:18123)

- `configuration.yaml` ma tylko `default_config:` i sondę pomiarową. Trzy obszary bez kondygnacji i bez encji temperatury; rejestr kondygnacji nie istnieje.
- 18 encji (sun, backup, person, todo, tts), w tym żadnej `switch`, `valve`, `climate`, `input_boolean`, `input_number`, żadnego czujnika temperatury ani wilgotności. Wpisu `predictive_regulator` nie ma (usunięty po teście F-01).
- Encje bez sprzętu: helper template (`switch`, `sensor` z klasą `temperature`/`humidity`) tworzony w UI bez restartu; `demo` wymaga wpisu w YAML i restartu oraz dokłada własne encje; `input_boolean`/`input_number` dają inne domeny niż `switch`/`sensor`.
- Poprzedni test ręczny (archiwum F-01) wykonał subagent w Chrome; zabrakło zrzutów ekranu, testu po restarcie HA z istniejącym wpisem i dowodu, że moduły pochodzą z aktualnego kodu.

### Wymagania: model domeny

Powiedziane wprost:
- Pomieszczenie ma zawory, czujniki, kondygnację i krzywą; może nie mieć zaworu ani czujnika (PRD:100). Administrator dodaje, edytuje i usuwa pomieszczenia, strefy i kondygnacje (FR-001, PRD:99).
- Strefa ma offset z ograniczonego zakresu (PRD:102) i parametry pracy „dla strefy” (PRD:103, S-02). Kryterium sukcesu mierzy temperaturę „od nastawy strefy” w strefie z zaworem (PRD:41); US-01 zakłada strefę z zaworem i czujnikiem (PRD:58).
- Kanał zaworu ma ustawiane znaczenie stanu „otwarty” (FR-003, PRD:101).
- Wejściami są tylko rzeczywiste encje HA: termometry, higrometry, przełączniki zaworów i encje pogody (PRD:156).
- Główna nastawa domyślnie 23,5 °C z rolą „nastawa”; zakres offsetu strefy od −1,0 do +1,0 °C jako twarda granica (PRD:116-117).

Tylko wynika:
- Nastawa strefy = główna nastawa + offset strefy (PRD:41 z PRD:102 i specyfikacją §3).
- Strefa grupuje pomieszczenia (urządzenia przypisane pomieszczeniu, offset strefie).
- Kondygnacje mają kolejność, bo specyfikacja §3 opisuje napływ ciepła z niższej kondygnacji (FR-024, PRD:145).
- Dwa byty spoza FR-001…FR-004: pętla grzewcza (pętle bez zaworu to zaburzenie, FR-020) i obieg (temperatura czynnika „w każdym obiegu”, FR-007).

Cechy instalacji, które konfiguracja musi umieć wyrazić bez wyjątków w kodzie (anonimowo, z mapy instalacji właściciela):
- strefa jako jedno pomieszczenie z jednym kanałem zaworu i jednym czujnikiem temperatury z wilgotnością;
- strefa otwartej przestrzeni z kilku funkcjonalnych pomieszczeń, z jednym zaworem i jednym czujnikiem;
- pomieszczenia z pętlą celowo bez sterowania (bez zaworu i czujnika);
- cała kondygnacja z ogrzewaniem bez zaworów i czujników, z planowaną rozbudową bez zmian w kodzie;
- dwie kondygnacje w kolejności, dwa obiegi z osobnymi krzywymi przypisanymi do kondygnacji;
- moduł dwukanałowy (każdy kanał to osobna encja przełącznika);
- przypisanie części pomieszczeń do kondygnacji jest niepewne, więc musi dać się zmienić.

## Fakty

- Integracja ma dziś jeden pusty wpis: krok `user` tworzy go bez formularza z `data={}` i `VERSION = 1`. — dowód: [config_flow.py:19-25](custom_components/predictive_regulator/config_flow.py:19).
- Manifest pozwala na jeden wpis integracji. — dowód: [manifest.json:12](custom_components/predictive_regulator/manifest.json:12) `"single_config_entry": true`.
- Każdy `# type: ignore` w repo musi mieć postać `# type: ignore[misc]  # Any from HA API: <powód>`; pilnuje tego test. Dziś są 4 takie miejsca. — dowód: [tests/test_package.py:277-286](tests/test_package.py:277); szukanie `grep -rn "type: ignore" custom_components tests`: 4 trafienia, wszystkie z tym znacznikiem.
- mypy działa ze `strict` i wszystkimi flagami `disallow_any_*`, także dla testów. — dowód: `pyproject.toml` sekcja `[tool.mypy]` (`disallow_any_expr = true`, `files = ["custom_components", "tests"]`); pilnuje tego [tests/test_package.py:209-214](tests/test_package.py:209).
- Formularz w kroku flow wnosi `Any` spoza dzisiejszej listy wyjątków, dlatego F-01 go pominął. — dowód: `context/archive/2026-12-14-integration-skeleton/change.md`, sekcja „Odstępstwa implementacji od planu” („Formularz potwierdzenia wniósłby wyniki `async_show_form`/`async_configure` spoza zamkniętej listy wyjątków `Any`”).
- Wywołanie schematu probatio zwraca `Any`. — dowód: `probatio/_compile.py:197`, `probatio/_engine.py:674` (`def __call__(self, data: Any) -> Any`) w obrazie HA 2026.12.2.
- HA 2026.12.2 podstawia probatio pod nazwę `voluptuous`, a `async_show_form` typuje schemat jako `probatio.Schema`. — dowód: `homeassistant/__init__.py:14-18` (`install_as_voluptuous()`), `homeassistant/data_entry_flow.py:766`.
- Dodanie, usunięcie i zmiana podwpisu nie przeładowują wpisu; wołają tylko słuchaczy zmian i planują zapis. — dowód: `homeassistant/config_entries.py:2911-2928` (add/remove przez `_async_update_entry`), :2893 i :2976 (`_async_save_and_notify`), :2897-2908 (treść: pętla po `entry.update_listeners`, `_async_schedule_save`, wyczyszczenie pamięci podręcznej, `_async_dispatch(UPDATED)`).
- `async_update_reload_and_abort` podwpisu rzuca `ValueError`, gdy wpis ma słuchacza zmian. — dowód: `homeassistant/config_entries.py:4113-4115`.
- `OptionsFlowWithReload` nie może być używana razem ze słuchaczem zmian wpisu. — dowód: `homeassistant/config_entries.py:4306-4315` (docstring: „It's not allowed to use this class if the integration uses config entry update listeners”).
- `NumberSelector` odrzuca wartość spoza `min`/`max`. — dowód: `homeassistant/helpers/selector.py:1544-1548`.
- `EntitySelector` po stronie serwera sprawdza domenę i listy włącz/wyklucz, nie `device_class`. — dowód: `homeassistant/helpers/selector.py:1179-1195` (funkcja `validate` nie czyta `device_class`).
- Unikalność `unique_id` podwpisu sprawdza HA w obrębie wpisu. — dowód: `homeassistant/config_entries.py:2979` (`_raise_if_subentry_unique_id_exists`, `None` pomijane).
- Przy usunięciu podwpisu HA czyści jego powiązania w rejestrach urządzeń, encji i zgłoszeń. — dowód: `homeassistant/config_entries.py:2882-2891`.
- hassfest wymaga w tłumaczeniu typu podwpisu kluczy `entry_type` i `initiate_flow`. — dowód: `script/hassfest/translations.py:274-275` w obrazie `hassfest:2026.12.2`.
- Obszar HA ma pola `floor_id`, `temperature_entity_id`, `humidity_entity_id`. — dowód: `homeassistant/helpers/area_registry.py:74-84`.
- Reguły repo i stos wskazują podwpisy dla pomieszczeń i stref, a jednocześnie `Store` „na konfigurację”. — dowód: [.claude/rules/integracja-ha.md:23](.claude/rules/integracja-ha.md:23) i :28; [tech-stack.md:58](context/foundation/tech-stack.md:58) i :71.
- Konwencje kodu: kod, komentarze i commity po angielsku; pierwsza linia commita `typ(installation-config): tytuł`. — dowód: [CLAUDE.md](CLAUDE.md) sekcja „Granice” („Kod i commity powstają po angielsku”, przykład `feat(integration-skeleton): …`).
- Testy działają tylko w kontenerze `ha-test` (ruff, format, mypy, pytest) i walidatorze `hassfest`. — dowód: `docker-compose.yaml` usługi `ha-test` (komenda: `ruff check … && ruff format --check … && mypy … && pytest`) i `hassfest`.

## Do sprawdzenia

- Ile nowych wyjątków `# type: ignore[misc]  # Any from HA API:` wniosą formularze, selektory i flow podwpisów, i czy da się je zamknąć w jednym module (np. cienka warstwa schematów). — nie uruchamiano mypy na próbnym flow; rozstrzygnie szkic flow podwpisu sprawdzony w `ha-test`.
- Czy mypy strict przyjmie `voluptuous.Schema` tam, gdzie HA typuje `probatio.Schema`, czy kod musi importować probatio wprost. — nie uruchamiano mypy; rozstrzygnie próba w `ha-test`.
- Jak UI pokazuje odrzucenie wartości przez `NumberSelector` (odpowiedź 400 bez kroku) w porównaniu z błędem pola z kroku. — nie sprawdzano w przeglądarce; rozstrzygnie test ręczny w `ha-dev`.
- Czy przerwanie `already_configured` przy duplikacie `unique_id` podwpisu dociera do UI jak zwykłe przerwanie flow. — subagent nie prześledził obsługi w `FlowManager`.
- Czy frontend zawsze pokazuje przycisk usuwania podwpisu. — sprawdzono tylko, że komenda WebSocket nie ma warunku.
- Czy helper template `switch` bez akcji działa optymistycznie i nadaje się na zawór testowy. — nie sprawdzano; rozstrzygnie przygotowanie `ha-dev`.
- Wzorce `bayesian`, `energyid` i `generic_thermostat` podane z numerami linii przez subagenta; główna sesja potwierdziła tylko API w `config_entries.py`, `selector.py`, `area_registry.py`, `data_entry_flow.py` i hassfest.

## Code References

- `custom_components/predictive_regulator/config_flow.py:13-25` — jedyny flow: wpis bez formularza, `VERSION = 1`.
- `custom_components/predictive_regulator/__init__.py:24` — `CONFIG_SCHEMA` z wyjątkiem `Any`.
- `custom_components/predictive_regulator/__init__.py:27-35` — `RuntimeData` i typowany `ConfigEntry`.
- `custom_components/predictive_regulator/__init__.py:75-91` — `async_setup_entry`, cykl rejestrowany do wyładowania.
- `custom_components/predictive_regulator/const.py:12-13` — odstęp cyklu jako stała do zastąpienia przez rejestr parametrów.
- `custom_components/predictive_regulator/manifest.json:6,12` — brak zależności, jeden wpis.
- `custom_components/predictive_regulator/translations/en.json` — tłumaczenia flow i zgłoszenia.
- `tests/conftest.py:16-22` — fikstura pustego wpisu.
- `tests/test_config_flow.py:18-32` — typowany wynik flow (`FlowOutcome`) bez `Any`; wzór dla testów nowych kroków.
- `tests/test_init.py:82-102` — test „brak encji i stanów”.
- `tests/test_package.py:158-173` — wymagane klucze tłumaczeń.
- `tests/test_package.py:277-286` — zamknięta lista wyjątków `type: ignore`.
- Obraz HA 2026.12.2: `homeassistant/config_entries.py:415, 2893-2933, 2979, 3283, 3774, 3979, 4081-4115, 4306`; `homeassistant/helpers/selector.py:1147-1199, 1510-1550`; `homeassistant/helpers/area_registry.py:74-84`; `homeassistant/data_entry_flow.py:766`; `homeassistant/__init__.py:14-18`; hassfest `script/hassfest/translations.py:274-280, 508`.

## Architecture Insights

- **Jeden wpis + podwpisy** to kształt, który reguły repo już wskazują dla pomieszczeń i stref. HA nie da integracji spójności odwołań między podwpisami ani blokady usunięcia, więc integracja musi sama rozstrzygnąć, co robi z pomieszczeniem, którego strefa zniknęła (odrzucić przy starcie, pominąć, zgłosić w naprawach).
- **Przeładowanie po zmianie konfiguracji** wymaga decyzji: słuchacz zmian z `async_schedule_reload` obejmuje dodanie, zmianę i usunięcie podwpisu, ale wyklucza `OptionsFlowWithReload` i `async_update_reload_and_abort`. Przeładowanie restartuje cykl, a od S-04 także stan regulatora w pamięci; S-05 wymaga odczytu stanu zaworów przed pierwszą decyzją po starcie.
- **Odwołania do encji:** do wyboru `entity_id` (prostsze, nieaktualne po zmianie nazwy) albo UUID z rejestru (trwałe, rozwiązywane przy starcie). Wzorzec core obsługi zmiany nazwy istnieje (`generic_thermostat`).
- **Rejestry obszarów i kondygnacji HA** pokrywają część modelu (pomieszczenie z kondygnacją i czujnikami, kolejność kondygnacji). Nie pokrywają strefy, łączenia pomieszczeń, sąsiedztwa ani znaczenia stanu zaworu.
- **Walidacja:** granice liczbowe sprawdza selektor przed krokiem; reguły między polami i między podwpisami (np. pomieszczenie wskazuje istniejącą strefę) wymagają walidacji w kroku z własnymi kluczami błędów.
- **Brak encji w maszynie stanów** (test `test_no_entities_and_no_issue_after_cycle`) zostaje w mocy: konfiguracja nie tworzy encji, ale zgłoszenia w naprawach (issue registry) są już używane.

## Historical Context (from prior changes)

- `context/archive/2026-12-14-integration-skeleton/plan.md` — format planu (mapa zmiany z regułami, operacjami i miejscami wpięcia; „What We're NOT Doing”; kryteria automatyczne i ręczne; postęp z SHA).
- `context/archive/2026-12-14-integration-skeleton/change.md` — odstępstwa od planu: zamknięta lista wyjątków `Any`, krok `user` bez formularza, `data_schema` typu `probatio.Schema`, przyjęte luki recenzji mutacyjnej.
- `context/archive/2026-12-14-integration-skeleton/evidence/manual-panel-test-2026-12-15.md` — przebieg testu ręcznego w `ha-dev` (subagent w Chrome, WebSocket, logi) i jego braki.
- `context/archive/2026-12-14-integration-skeleton/reviews/impl-review.md` — uwagi o pełnych zmianach w dokumentach fundamentu i o wpisywaniu odstępstw do `change.md`.

## Related Research

Brak wcześniejszych dokumentów `research.md` w `context/changes/` i `context/archive/`.

## Open Questions

Luki w wymaganiach, których nie rozstrzyga żaden dokument ani decyzja; rozstrzyga właściciel przed planem albo w nim:

1. **Relacja pomieszczenie–strefa.** Czy strefa to grupa pomieszczeń (pomieszczenie w dokładnie jednej strefie, w co najwyżej jednej, czy w kilku)? PRD daje offset strefie (PRD:102, :117), a specyfikacja §3 i tabela parametrów z decyzji — pokojowi.
2. **„Łączenie pomieszczeń”.** Czy to grupa pomieszczeń tworząca strefę (otwarta przestrzeń), wspólne powietrze, czy synonim sąsiedztwa?
3. **„Sąsiedztwo stref”.** Czy relacja jest symetryczna, tylko pozioma (pion wynika z kondygnacji), i czy obejmuje pomieszczenia bez zaworu? Jedynym odbiorcą jest model z FR-020 (nice-to-have, poza pierwszą wersją).
4. **Własne byty czy rejestry HA.** Czy pomieszczenie i kondygnacja regulatora to obszar i kondygnacja z rejestrów HA, czy własne podwpisy?
5. **Krzywa w FR-002.** Przypisanie krzywej pomieszczeniu (FR-002) przechodzi do S-10, skoro krzywe powstają dopiero tam, a opis S-01 w roadmapie krzywej nie wymienia? Fizycznie krzywa należy do obiegu.
6. **Nastawa domu.** Czy to konfiguracja administratora (FR-004), czy wartość zmieniana przez użytkownika, panel, akcje i tryb uczenia (FR-033, FR-034, FR-017), z innym uprawnieniem (FR-035)? Od tego zależy, czy zmiana nastawy przeładowuje wpis.
7. **Zakres offsetu a rejestr parametrów (S-02).** Zakres offsetu to twarda granica z tabeli parametrów. Czy S-01 trzyma go jako stałą domyślną, a S-02 przejmuje, czy S-01 już daje go ustawić?
8. **Czujniki: S-01 czy S-03.** Czy czujnik temperatury i wilgotności pomieszczenia konfiguruje S-01 (prosta encja), czy już lista źródeł z S-03? Jak łączyć kilka czujników w strefie?
9. **Zawory.** Zawór przypinany do pomieszczenia czy do strefy (jeden zawór dla otwartej przestrzeni z kilku pomieszczeń)? Tylko domena `switch`, czy też `valve`?
10. **Pętla bez sterowania.** Czy konfiguracja odróżnia pomieszczenie z pętlą bez zaworu od pomieszczenia bez ogrzewania podłogowego?
11. **Trwałe identyfikatory i usuwanie.** Co dzieje się z danymi strefy (parametry S-02, wektory S-11, uwagi) po usunięciu albo zmianie nazwy strefy lub pomieszczenia?
12. **„Bez reinstalacji”.** Czy zmiana konfiguracji może przeładować wpis (restart cyklu), czy ma działać bez przeładowania?
13. **Roadmapa:** S-01 ma „Unknowns: —”; po rozstrzygnięciu luk 1–12 wymaga uzupełnienia.

Techniczne do sprawdzenia przy planie: lista w sekcji „Do sprawdzenia”.
