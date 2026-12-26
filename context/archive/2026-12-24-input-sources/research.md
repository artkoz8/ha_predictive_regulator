---
date: 2026-12-25T07:25:20+0100
researcher: Claude Code
git_commit: 5bf7d7c700466aae87717c4d171b493da0e5ef7f
branch: main
repository: termostat
topic: "Co w kodzie integracji i w Home Assistant 2026.12.2 wyznacza kształt podmienialnych źródeł wejść?"
tags: [research, codebase, input-sources, freshness, repairs, config-flow]
status: complete
last_updated: 2026-12-25
last_updated_by: Claude Code
---

# Research: podmienialne źródła wejść (S-03)

**Date**: 2026-12-25T07:25:20+0100
**Researcher**: Claude Code
**Git Commit**: 5bf7d7c700466aae87717c4d171b493da0e5ef7f
**Branch**: main
**Repository**: termostat

## Research Question

Co w obecnym kodzie integracji i w Home Assistant 2026.12.2 wyznacza kształt podmienialnych źródeł wejść? Zakres to dwanaście punktów „Dla researchu” z `analysis.md`, sprawdzonych wobec kryteriów K1 do K26, założeń Z1 i Z2 oraz decyzji z `pytania.md`. Warianty są opisane ze skutkami, bez wyboru.

## Summary

Cztery ustalenia zmieniają to, co plan może przyjąć.

1. **Home Assistant nie mówi, kiedy czujnik się odezwał.** `last_reported` to chwila ostatniego zapisu stanu. Dla czujnika przez MQTT powtórzona ta sama liczba nie przesuwa żadnego czasu. Restart, ponowne połączenie z brokerem i zapamiętana wartość przesuwają go bez żadnego pomiaru. Kryteria „ta sama wartość liczy się jako świeża” (K4) nie da się więc spełnić samym `last_reported` dla czujników z Zigbee2MQTT w domyślnej konfiguracji.
2. **Martwy czujnik wygląda na świeży po restarcie.** Tak już było w domu właściciela: oba martwe czujniki stref miały `last_reported` z restartu Zigbee2MQTT i ze startu Home Assistant (`/Users/artkoz8/Projects/HA/audit/diag_temperatura_20261105.md:37`).
3. **Ustawienia na poziomie domu nie mogą po prostu trafić do opcji wpisu.** Zmiana nastawy zapisuje opcje od nowa i zostawia w nich tylko nastawę. Formularze obiegu i strefy tak samo nadpisują całe dane pozycji.
4. **Obecne zgłoszenia i cykl nie wystarczą bez zmian.** Cykl tylko liczy przebiegi, pierwszy przebieg jest po pełnym odstępie, a przeładowanie usuwa zgłoszenia razem z wyborem „Ignoruj”.

Reszta wpina się w istniejące wzorce: podwpisy, czysty moduł reguł, zgłoszenia z własnym przedrostkiem i katalog parametrów.

## Detailed Findings

Ścieżki `custom_components/predictive_regulator/` są niżej skrócone do nazwy pliku. Ścieżki `ha:` to `/usr/src/homeassistant/homeassistant/` w obrazie `termostat/ha-test:2026.12.2`.

### 1. Czas raportu, restart i wartość z pamięci

**Trzy czasy stanu** (`ha:core.py:2527-2550`, próba):

| Zapis stanu | `last_changed` | `last_updated` | `last_reported` |
|---|---|---|---|
| ten sam stan i atrybuty | bez zmian | bez zmian | nowy |
| inne atrybuty | bez zmian | nowy | nowy |
| inny stan albo `force_update` | nowy | nowy | nowy |

Zdarzenia `state_reported` nie wolno słuchać bez filtra encji (`ha:core.py:1805`). Do tego służy `async_track_state_report_event` (`ha:helpers/event.py:276-300`).

**Czujnik MQTT** (`ha:components/mqtt/entity.py`, metody `_attrs_have_changed` i `_message_callback`, próba uruchomiona ponownie przez autora researchu):

| Zdarzenie (domyślnie `force_update: false`) | Co się przesuwa |
|---|---|
| ta sama liczba z żywego urządzenia | nic, także `last_reported` |
| te same atrybuty z `json_attributes_topic` | nic |
| zmienione atrybuty | `last_updated`, `last_reported` |
| rozłączenie i połączenie z brokerem bez żadnej wiadomości | `last_reported` |
| ta sama zapamiętana wiadomość (retained) po ponownym połączeniu | nic |
| przeładowanie integracji MQTT i ponowne dostarczenie retained | wszystkie trzy |
| sam komunikat dostępności `online` po `offline` | wszystkie trzy, a liczba wraca z pamięci |
| zmiana nazwy, ikony albo `customize` | `last_updated`, `last_reported` |

Przy `force_update: true` każda żywa wiadomość przesuwa wszystkie trzy czasy.

**Zigbee2MQTT.** Według źródła wersji 2.14.3 (`lib/extension/homeassistant.ts`, odczyt przez WebFetch) discovery czujnika nie ustawia `force_update` ani `json_attributes_topic`. Po komunikacie „online” od Home Assistant Zigbee2MQTT po 30 s wysyła ponownie zapamiętane stany wszystkich urządzeń. Dokumentacja podaje też, że domyślnie wysyła je przy swoim starcie (`cache_state_send_on_startup: true`).

**Restart Home Assistant.** Maszyna stanów powstaje od nowa. Encje z rejestru bez stanu dostają przy starcie `unavailable` z atrybutem `restored: true` i bieżącym czasem (`ha:helpers/entity_registry.py:500-520, 3029-3039`, próba). Sensor szablonowy przywrócił w próbie liczbę sprzed dwóch dni z wiekiem 0 s i bez żadnego oznaczenia. MQTT z `expire_after` przywraca liczbę, gdy `last_changed + expire_after` jest jeszcze w przyszłości (`ha:components/mqtt/sensor.py:209-240`). Odbiorca stanu nie odróżni takiej liczby od pomiaru: nie ma flagi ani kontekstu.

**Powrót z `unavailable`** do tej samej liczby przesuwa wszystkie trzy czasy (próba).

**ZHA** (tylko z kodu, bez próby): powtórzona wartość nie jest zapisywana, a po starcie wartości pochodzą z pamięci biblioteki i dostają nowy czas.

**Czy martwy czujnik może wyglądać na świeży: tak.** Po limicie ciszy odpada dopiero 2 godziny po ostatnim zapisie, a każdy restart zaczyna te 2 godziny od nowa.

Co można z tym zrobić:

| Wariant | Skutek | Koszt i luki |
|---|---|---|
| A. Wiek z `last_reported`, bez dodatków | Proste, bez pamięci. Martwy czujnik jest świeży do 2 h po każdym restarcie i ponownym połączeniu. Żywy czujnik MQTT o stałej liczbie zostaje po 2 h uznany za milczący | Sprzeczne z K4 dla MQTT bez `force_update` |
| B. Wymaganie ustawienia po stronie Zigbee2MQTT: `force_update` w nadpisaniu discovery | Żywe powtórki są widoczne, więc K4 działa | Konfiguracja użytkownika, więcej wpisów w historii. Wartości z pamięci dalej udają świeże |
| C. Włączona dostępność urządzeń w Zigbee2MQTT | Martwy czujnik przechodzi w `unavailable` i odpada od razu (K26) | Konfiguracja użytkownika. Domyślny próg dla urządzeń na baterii to 25 h (dokumentacja Zigbee2MQTT), trzeba go skrócić |
| D. Opcjonalna encja „ostatnio widziany” przy czujniku (`advanced.last_seen`) | Czas z radia, odporny na restarty | Domyślnie wyłączone w Zigbee2MQTT. Nowe pole w konfiguracji i druga encja do śledzenia. Nie sprawdzono, jak discovery ją wystawia |
| E. Po starcie, ponownym połączeniu i powrocie z `unavailable` liczba jest niepotwierdzona, dopóki się nie zmieni | Odcina wartości z pamięci bez konfiguracji | Stabilna temperatura długo nie będzie uznana. Ponownego połączenia z brokerem integracja nie widzi wprost |

Warianty B, C i D można łączyć z A. Żadnego z nich nie widać w kryteriach, więc wybór należy do właściciela.

### 2. Encja baterii czujnika

Droga: rejestr encji dla `entity_id`, potem `device_id`, potem `er.async_entries_for_device`. Klasa to `device_class or original_device_class`, jak już robi `schema.py:357`. Encje wyłączone są domyślnie pomijane (`ha:helpers/entity_registry.py:2797`) i nie mają stanu.

- **Kilka encji baterii.** Home Assistant nie ma funkcji „bateria urządzenia”. Frontend bierze pierwszą encję klasy `battery` po posortowaniu (sensor przed binary_sensor), HomeKit bierze jedną z nich przypadkowo względem kolejności słownika (`ha:components/homekit/__init__.py:669-676`). Warianty: (a) pierwsza w ustalonej kolejności, przewidywalna, ale może pominąć drugą słabą baterię, (b) alarm, gdy którakolwiek jest słaba, ostrożniejsze, ale bateria innego elementu urządzenia da alarm przy czujniku, (c) wskazanie encji baterii w formularzu, dokładne, ale wymaga pracy przy każdym czujniku.
- **Urządzenie potomne.** ZHA i MQTT mogą dawać czujnikowi urządzenie potomne, a baterię zostawić na rodzicu (`ha:helpers/device_registry.py:911, 2965`). Lista encji dziecka nie zawiera encji rodzica (próba), więc trzeba zajrzeć też do rodzica.
- **Encja bez urządzenia** nie ma `device_id`, więc baterii nie da się znaleźć. K18 mówi wtedy: bez alarmu, czujnik działa.
- **Kiedy szukać.** Wyszukanie przy każdym przebiegu cyklu nie wymaga nasłuchiwania rejestrów i łapie baterię dodaną później. Alternatywa to zdarzenia rejestrów encji i urządzeń.

Oba czujniki stref w domu właściciela mają osobne encje baterii (`docs/analizy/2026-11-13-praca-obecnego-regulatora/dane/encje.csv:6-7`).

### 3. Bateria jako stan tak/nie

`BinarySensorDeviceClass.BATTERY`: `on` znaczy słabą baterię (`ha:components/binary_sensor/const.py:14-15`). Próg 5% (Z1) jej nie dotyczy. Warianty: (a) `on` tworzy to samo zgłoszenie, `off` je usuwa, więc czujniki bez procentów też są pilnowane, ale o progu decyduje producent, (b) tylko procenty, zgodne z literą K15, ale sprzeczne z K16 dla czujników, które mają wyłącznie stan tak/nie. Gdy urządzenie ma obie encje, wariant (a) potrzebuje reguły pierwszeństwa procentów.

### 4. Kiedy uznać baterię za wymienioną

K17 nie podaje liczby. Warianty:

| Wariant | Skutek |
|---|---|
| Kasowanie od ustalonego poziomu, np. 10% albo 20% | Proste. Niższy próg toleruje mniejsze wahania, wyższy może trzymać zgłoszenie po włożeniu częściowo zużytej baterii |
| Kasowanie po skoku o ustaloną liczbę punktów | Wymaga pamięci ostatniego poziomu, która ginie przy przeładowaniu |
| Kasowanie dopiero przy poziomie bliskim pełnemu | Nie miga, ale akumulator albo zużyta bateria zostawi zgłoszenie na stałe |

**Po restarcie** przy poziomie np. 6% pamięć jest pusta. Rejestr zgłoszeń Home Assistant przechowuje identyfikatory także zgłoszeń nietrwałych (`ha:helpers/issue_registry.py:81-104, 549-590`). Istnienie zgłoszenia o baterii może więc służyć za pamięć progu, pod warunkiem że integracja nie usuwa go przy wyładowaniu i starcie. Dziś usuwa (`__init__.py:305-311`). Inne warianty: trwały zapis stanu alarmu albo zgoda, że po restarcie 6% nie daje zgłoszenia.

W domu właściciela poziom 1 i 2% czujników ruchu pochodził z pamięci i miał się zmienić dopiero przy następnym, rzadkim raporcie baterii (`/Users/artkoz8/Projects/HA/audit/diag_temperatura_20261105.md`, punkt 1.4, hipoteza w źródle). Po wymianie baterii zgłoszenie może więc wisieć do następnego raportu (K15).

### 5. Stany i wartości, które nie są poziomem baterii

`unavailable`, `unknown`, napis niebędący liczbą, `nan`, `inf` i liczba spoza 0 do 100 to brak odczytu. Zgodnie z K18 nie tworzą i nie usuwają zgłoszenia. Do reguły liczb można użyć wzorca z `parameters.py:133-147` (`read_number` odrzuca `nan`, `inf`, wartości logiczne i liczby spoza przedziału), ale stan encji jest napisem i najpierw trzeba go zamienić na liczbę.

### 6. Skala jakości i próg

W repo nie ma żadnej skali. Jedyny zapis to „na start z niską jakością” (`context/foundation/prd.md`, FR-009). W S-03 na listach stoją tylko czujniki, więc próg niczego jeszcze nie odrzuci.

| Skala | Jakość czujnika | Próg wyłączony | Skutek |
|---|---|---|---|
| Kilka poziomów (np. niska, średnia, wysoka) | najwyższa | osobna opcja „brak” | Czytelna w formularzu. S-09 nie odda stopniowej poprawy szacunku wewnątrz poziomu |
| Liczba od 0 do 1 | 1 | 0 | Pasuje do zaufania 0 do 1 z FR-022 i do istniejącego zapisu „0 wyłącza” (próg weta, wyprzedzenie). Administrator nie wie, co znaczy 0,6, dopóki nic tego nie pokazuje |

Gdzie zapisać próg „dla wielkości” (K21):

- **Katalog parametrów** (`parameters.py`). Rejestr trzyma tylko liczby, więc poziomy trzeba by zakodować liczbą. Formularz „Konfiguruj” powstaje z katalogu, więc dochodzi wpis i tłumaczenia. Zapis nie przeładowuje wpisu i ma historię. Parametr domowy to `home_only=True`. Parametr ze strefami pojawi się we wszystkich strefach, a obiegów rejestr nie zna.
- **Razem z listą źródeł** (podwpis albo opcje). Próg czynnika osobno w każdym obiegu. Zapis przeładowuje wpis.

### 7. Co jest poprawną liczbą

- Sensor z klasą urządzenia albo jednostką odrzuca `nan` i `inf` i **zostawia poprzednią liczbę ze starym czasem** (`ha:components/sensor/entity.py:645-685`, próba). Uszkodzony odczyt nie daje więc „natychmiastowego odpadnięcia” z K26, tylko wygląda jak cisza. Sensor bez tych cech i `hass.states.async_set` przepuszczają `nan`, więc integracja musi sama sprawdzać `math.isfinite`.
- **Temperatura może być w °C, °F albo K** (`ha:components/sensor/entity.py:482-500, 682-687`, próba). Trzeba czytać `unit_of_measurement` i przeliczać przez `TemperatureConverter` (`ha:util/unit_conversion.py:783`). Dzisiejszy model sprawdza tylko domenę i klasę (`installation.py:212-246`).
- **Nasłonecznienie.** Czujnik światła daje `lx`, wyliczenie ze słońca zwykle `W/m²`, a Home Assistant nie przelicza jednego na drugie (`ha:components/sensor/const.py:694-695`). Skoro lista ma łączyć oba (K7), jedno wejście mogłoby raz podawać luksy, a raz waty. To trzeba rozstrzygnąć najpóźniej w S-09, a jeśli S-03 przyjmuje czujnik światła, to już teraz.
- **Wartości niefizyczne.** Nigdzie nie ma granic. Warianty: granice w kodzie dla każdej wielkości (łapie np. wartość z uszkodzonej sondy, ale to stała dla wszystkich domów) albo brak granic (blokada w S-04 zobaczy każdą liczbę). Odłączony czujnik światła pokazuje `0` z pamięci i żadne granice tego nie złapią (`.dev/pm/smart-regulator-temperatury/project_memory.md:120`).

### 8. Gdzie ustawić limit ciszy i czy restart to zmiana źródła

Limit obejmuje też czujniki stref, które nie mają listy (K14, K20). Nie może więc żyć tylko na liście.

| Poziom | Skutek |
|---|---|
| Jeden parametr domu w katalogu (`home_only=True`) | Najmniej pracy, bez przeładowania. Czujnik rzadko raportujący wymusza długi limit dla wszystkich |
| Pole przy urządzeniu czujnika | Pasuje do sprzętu i obejmuje strefy, obiegi i dom. Zmiana przeładowuje wpis. Nowe pole w formularzu urządzenia |
| Parametr domu i strefy w rejestrze | Działa dla stref, nie obejmuje obiegów ani czujników domu |
| Parametr domu z nadpisaniem przy urządzeniu | Elastyczne, dwa miejsca ustawienia |
| Limit przy pozycji na liście | Nie obejmuje czujników strefy bez listy, więc potrzebuje drugiego mechanizmu |

Serwis pogody dostanie własny limit w S-09, więc limit z S-03 powinien dotyczyć rodzaju „czujnik”.

**Start po restarcie.** Poprzednie źródło jest tylko w pamięci, której po przeładowaniu i restarcie nie ma. Warianty: (a) pierwszy wybór po starcie zapisywany jako zdarzenie „start”, pełniejsza historia i wpisy przy każdej zmianie konfiguracji, (b) pierwszy wybór nie jest zdarzeniem, czysto, ale zmiana źródła na granicy restartu znika (K5), (c) trwałe zapamiętanie ostatniego źródła każdego wejścia i zapis tylko przy różnicy, spełnia K5, wymaga małego pliku. Przy każdym wariancie ocena od razu po starcie widzi brak stanów innych integracji, więc pierwszą ocenę trzeba opóźnić do pełnego startu Home Assistant, inaczej powstaną fałszywe zmiany i zgłoszenia.

### 9. Kontrakt dla blokady (S-04), gdy wyżej stoi wartość wirtualna

Kontrakt z ADR 0001 i K3 to jedna wybrana wartość z jakością, czasem i rodzajem źródła. Gdy krzywa stoi nad czujnikiem wody, sam wybrany wynik ukrywa pomiar. W S-03 to się jeszcze nie zdarzy, bo na listach są same czujniki, ale kształt typu powstaje teraz.

| Wariant | Skutek |
|---|---|
| A. Wynik wejścia ma dwa pola: wybrane źródło i najlepszy świeży pomiar | S-04 bierze drugie pole i nie zna list. Typ od początku przewiduje brak pomiaru. Trzeba ustalić, czy próg jakości dotyczy tego pola |
| B. Ta sama funkcja wyboru z filtrem „tylko mierzone” | Kontrakt zostaje prosty. S-04 musi pamiętać o filtrze, więc regułę z ADR pilnuje wywołujący |
| C. Obieg ma osobne pole „czujnik wody dla blokady” poza listą | Jednoznaczne. Ten sam czujnik ustawia się dwa razy i można zapomnieć o jednym |
| D. Konfiguracja wymaga, żeby czujniki stały nad wartościami wirtualnymi | Bez zmian w kontrakcie. Zabiera administratorowi kolejność i sprzeciwia się K1 |

### 10. Zgłoszenie zignorowane i zgłoszenie o usuniętym czujniku

- Ponowne `async_create_issue` istniejącego zgłoszenia zachowuje „Ignoruj”. Usunięcie i utworzenie od nowa je gubi (`ha:helpers/issue_registry.py:356-413`, próba).
- Dziś wyładowanie wpisu usuwa zgłoszenia pozycji i parametrów (`__init__.py:305-311`), więc „Ignoruj” kończy się przy każdej zmianie konfiguracji (`docs/adr/0002`, Konsekwencje). Po przeładowaniu zgłoszenie o ciszy wróciłoby jako nowe.
- Przy restarcie Home Assistant wpis nie jest wyładowywany przez ten mechanizm, a wybór „Ignoruj” przetrwa, jeśli zgłoszenie powstanie znowu. Gdy po restarcie czujnik wygląda na świeży (punkt 1) i porządki usuną zgłoszenie, wybór przepada.
- **Usunięty czujnik (K25).** Wzorzec `async_delete_issues(przedrostek, keep=...)` (`issues.py:132-143`) usuwa wszystko spoza bieżącej konfiguracji. Nowe zgłoszenia potrzebują własnych przedrostków, żeby nie kasowały się z istniejącymi.
- Warianty dla nowych zgłoszeń: (a) wzorzec jak dziś, spójny, „Ignoruj” do przeładowania, a zgłoszenia znikają do następnej oceny, (b) porządki przy starcie usuwają tylko zgłoszenia o czujnikach spoza konfiguracji, a resztę zmienia ocena, „Ignoruj” przetrwa, ale wyładowanie przed usunięciem wpisu musi je usunąć osobno.

### 11. Jak lista wskaże czujnik obiegu, podłogi, dworu i nasłonecznienia

Dziś urządzenie to przełącznik, czujnik temperatury albo wilgotności (`models.py:79-84`, `installation.py:121-129`). Rodzaju nie da się zmienić (`config_flow.py`, `async_step_reconfigure` urządzenia). Czujniki stref wynikają z pomieszczeń (`installation.py:585-611`), a czujnik należy najwyżej do jednego pomieszczenia (`installation.py:303-328`). Urządzenie spoza pomieszczeń nie trafia do żadnej strefy, więc czujnik podłogi, wody albo dworu nie zepsuje temperatury strefy, o ile nikt go do pomieszczenia nie doda.

Rodzaje:

| Wariant | Skutek |
|---|---|
| Podłoga, woda i dwór używają istniejącego rodzaju „temperatura”, dochodzi rodzaj „światło” | Mało nowych rodzajów. Rolę nadaje lista. Trzeba zakazać, by czujnik z listy był jednocześnie w pomieszczeniu, i odwrotnie |
| Nowe rodzaje: temperatura podłogi, wody, zewnętrzna, światło | Formularz sam nie pozwoli dodać sondy do pomieszczenia, ale reguła `room_device_reason` musi poznać nowe rodzaje. Rodzaj jest na stałe, więc pomyłka to usunięcie i dodanie |

Czujnik światła ma klasę `illuminance` albo `irradiance`, a `DEVICE_ENTITIES` pozwala dziś na jedną klasę na rodzaj (`installation.py:111-129`).

Gdzie trzymać listy:

| Wielkość | Naturalne miejsce | Uwaga |
|---|---|---|
| Podłoga (strefa) | dane podwpisu strefy | `zone_data` zwraca dziś tylko obieg (`installation.py:195-197`) i zmiana strefy nadpisuje całe dane |
| Woda (obieg) | dane podwpisu obiegu | formularz obiegu zapisuje pusty słownik (`config_flow.py:668`). Usunięcie obiegu zabiera listę samo (K12) |
| Nasłonecznienie i temperatura zewnętrzna (dom) | opcje wpisu albo nowy rodzaj podwpisu | opcje zapisują od nowa akcja `set_setpoint` (`__init__.py:205-206`) i formularz nastawy (`config_flow.py:387`) przez `settings_options`, które zwraca tylko nastawę (`installation.py:166-168`) |

Wariant osobnego rodzaju podwpisu „lista źródeł” (dla każdej wielkości) nie ma problemu z nadpisywaniem, ale usunięcie obiegu zostawia martwe odwołanie, które model zgłasza, zamiast żeby lista znikała (K12), chyba że porządki przy starcie ją usuną.

Kształt listy w formularzu:

| Selektor | Zmiana kolejności | Skutek |
|---|---|---|
| `SelectSelector` z `multiple` po identyfikatorach urządzeń (wzorzec `schema.py:174-188`) | tylko przez odznaczenie i ponowne wybranie, serwer odrzuca klucz `reorder` | Najbliższy istniejącemu kodowi |
| `EntitySelector` z `multiple` i `reorder`, zawężony `include_entities` do encji urządzeń regulatora | przeciąganie | Formularz pokazuje encje, a zapis trzeba przełożyć na urządzenia (ADR 0002, punkt 3) |
| `ObjectSelector` z polami i `multiple` | przeciąganie | Pozycja może mieć rodzaj źródła i własne pola, co pasuje do S-09 i S-10. Więcej kodu i walidacji |

Serwer zachowuje kolejność, ale przepuszcza duplikaty i nie sprawdza `filter` encji (`ha:helpers/selector.py:1147-1200, 1980-2024`, próba), więc unikalność i klasę sprawdza integracja. Nie klikano tych selektorów w przeglądarce.

Zapis listy jako listy pozycji z rodzajem źródła pozwala S-09 i S-10 dodać rodzaje bez migracji. Sama lista identyfikatorów urządzeń wymagałaby wtedy zmiany kształtu.

### 12. Czy zmiana listy musi przeładować integrację

Jeden słuchacz przeładowuje wpis po każdej zmianie podwpisu i opcji (`__init__.py:314, 347-351`). Przeładowania nie ma przy zapisie rejestru parametrów (ADR 0003, punkt 9).

Przy przeładowaniu ginie: licznik i czas cyklu (`__init__.py:71-79`), zegar cyklu (liczy od nowa), zgłoszenia pozycji i parametrów razem z „Ignoruj”, a w nowej zmianie także wszystko, co trzyma w pamięci: bieżące źródło wejścia, stan alarmu baterii, czas ostatniego dobrego odczytu. Stany innych encji w Home Assistant zostają, więc ich `last_reported` przetrwa przeładowanie regulatora. Traci się je dopiero przy restarcie Home Assistant.

Warianty: (a) listy w podwpisach i opcjach, przeładowanie jak dziś, spójne z ADR 0002 i z zamrożonym modelem, ocena zaraz po starcie wpisu, (b) listy w osobnym magazynie bez przeładowania, jak parametry, ale to drugi zapis konfiguracji i sprzeczne z ADR 0002, punkt 2.

### Gdzie dziś zapisać zdarzenie zmiany źródła

Repo nie ma żadnego magazynu zdarzeń ani SQLite (`grep sqlite custom_components`: brak trafień). Reguła `.claude/rules/integracja-ha.md` mówi: `Store` tylko na małe dane, a wektory, archiwum odstępstw i metryki do SQLite. Roadmapa ma precedens: zdarzenie blokady „trafia tu do dziennika, a do archiwum odstępstw dopiero w S-12” (`context/foundation/roadmap.md`, S-04).

| Wariant | Skutek |
|---|---|
| A. Dziennik Home Assistant | Zgodne z precedensem. Domyślny poziom to `WARNING` (`ha:bootstrap.py:657`), więc wpis `info` przepadnie bez zmiany konfiguracji, a `warning` miesza się z błędami. Nie da się po tym liczyć |
| B. Zdarzenie na szynie HA | Trafia do rejestratora i można je obejrzeć. To wystawienie informacji o źródle na zewnątrz, więc trzeba ocenić je wobec K9 (K9 mówi o stanach) |
| C. Własna tabela SQLite | Zgodne z regułą o archiwum. Pierwsza baza w projekcie, zapis w executorze i hooki kopii zapasowej, czyli część pracy S-11 i S-12 |
| D. Ograniczona historia w `Store` | Mały koszt, wzorzec `HISTORY_LIMIT` (`registry.py:64`). Reguła pozwala na `Store` tylko dla małych danych i jako przykład podaje rejestr parametrów, więc trzeba ocenić, czy historia zdarzeń się w tym mieści |

### Miejsca wpięcia

| Co | Gdzie | Wzorzec |
|---|---|---|
| Rodzaje czujników | `models.py:79`, `installation.py:121`, `schema.py:247-290`, `translations/en.json` | istniejące rodzaje urządzeń |
| Reguły list, świeżości, jakości i baterii | nowy czysty moduł bez `hass` | `installation.py`, `registry.py` (test `test_package.py` pilnuje, że katalog i reguły rejestru nie importują HA) |
| Typ wejścia (wartość, jakość, czas, rodzaj) | `dataclass(frozen=True)` | `.claude/rules/integracja-ha.md`, sekcja „Typy” |
| Czytanie stanów i rejestrów | `schema.py` (jedyny moduł z `cast`) | `registry_view`, `schema.py:344-360` |
| Ocena co cykl | `__init__.py:316-319` (`_async_run_cycle`) | dziś tylko licznik |
| Pierwsza ocena po starcie | nowe wywołanie w `async_setup_entry` po pełnym starcie HA | pierwszy przebieg zegara jest po pełnym odstępie, do 15 minut |
| Dwa nowe zgłoszenia | `issues.py`, `const.py:29-42`, czyszczenie w `__init__.py:305-311`, tłumaczenia | `async_report_exclusions`, `issues.py:103-143` |
| Zgłoszenie o martwym odwołaniu na liście | `models.py:116` (`ExclusionReason`), `installation.py:614` | `MISSING_DEVICE` dla pomieszczeń |
| Limit ciszy i próg w rejestrze | `parameters.py` (katalog), tłumaczenia opcji | parametr `home_only`, `parameters.py:232-241` |
| Listy domu | menu `config_flow.py:361-365` albo nowy rodzaj w `const.py:118` | menu „Konfiguruj” |

### Co trzeba przenieść w zapisanych danych

- **Nowe, opcjonalne pola** w danych strefy i obiegu nie wymagają migracji: brak pola to pusta lista. Tak samo postąpiono z ustawieniami (ADR 0002, punkt 1).
- **Wersja wpisu** (`MINOR_VERSION = 2`, `const.py:82`) musi wzrosnąć dopiero przy zmianie kształtu istniejących danych. Wtedy trzeba przerobić warunek `entry.minor_version >= ENTRY_MINOR_VERSION` (`__init__.py:254`), bo wpis w wersji 2 wszedłby w migrację offsetu.
- **Plik rejestru** (wersja 1, `const.py:16`): nowy parametr nie zmienia budowy pliku. Starsza integracja zignoruje nieznany klucz z ostrzeżeniem (`registry.py:1081-1088`) i zgubi go przy następnym zapisie. Home Assistant przy wyższej wersji pobocznej sam obniża ją przy wczytaniu (`ha:helpers/storage.py:509-513`), co ADR 0003 punkt 15 już uwzględnia.
- **Powrót do starszej wersji integracji**: nowy rodzaj urządzenia zostanie wykluczony jako błędne dane (`installation.py:226-227`), a zmiana strefy albo obiegu starszym formularzem usunie listę.

## Fakty

- Identyczna wiadomość MQTT przy `force_update: false` nie przesuwa `last_changed`, `last_updated` ani `last_reported` czujnika w HA 2026.12.2. Dowód: próba `test_mqtt_basic` w kontenerze `ha-test` (`same_live []`, `attr_msg_same []`) i `ha:components/mqtt/entity.py`, metody `_attrs_have_changed` i `_message_callback`. Szukanie kontrprzykładu: w tej samej próbie ta sama liczba zapisana innym napisem (`21.50`) i `force_update: true` przesuwają czasy.
- Liczba przywrócona po starcie (szablon, MQTT z `expire_after`) i liczba z retained dostają nowy `last_reported` bez oznaczenia. Dowód: próby `test_template_restore`, `test_mqtt_expire_restore`, `test_mqtt_reload`, `test_mqtt_avail_return`. Ta sama retained po samym ponownym połączeniu z brokerem nie przesuwa niczego (`test_retained_same_text`).
- W domu właściciela martwe czujniki miały `last_reported` z restartu Zigbee2MQTT i ze startu Home Assistant. Dowód: `/Users/artkoz8/Projects/HA/audit/diag_temperatura_20261105.md:37`.
- Czujniki stref w domu właściciela nie miały `availability` ani `retain`, więc Home Assistant nigdy nie pokazał `unavailable` (stan na 2026-11-05). Dowód: ten sam plik, wiersz 38.
- Sensor z klasą urządzenia po `nan` albo `inf` zostawia poprzednią liczbę. Dowód: `ha:components/sensor/entity.py:673`, próba.
- Domyślny poziom dziennika to `WARNING`. Dowód: `ha:bootstrap.py:657`.
- `settings_options` zwraca tylko nastawę, a jego wynik zastępuje całe opcje w akcji i w formularzu. Dowód: `installation.py:166-168`, `__init__.py:205-206`, `config_flow.py:387`. Szukanie innych zapisów opcji: `grep 'settings_options('` daje te miejsca i podpowiedź formularza (`config_flow.py:401`), a jedyny inny zapis to migracja, która zachowuje resztę (`__init__.py:269-276`).
- Usunięcie i ponowne utworzenie zgłoszenia gubi „Ignoruj”, a ponowne utworzenie istniejącego je zachowuje. Dowód: `ha:helpers/issue_registry.py:356-413`, próba.
- Integracja nie tworzy stanów także przy pełnej konfiguracji, a test tego pilnuje. Dowód: `tests/test_subentry_flows.py:2550-2582`.
- Konwencje: kod po angielsku (`CLAUDE.md`, „Granice”). `cast` tylko w `schema.py` i bez `hass.data` (`tests/test_package.py:581-600`). Brak znacznika świadomego skrótu: `grep -rn 'TODO|FIXME|XXX' custom_components tests` daje 0 trafień. Tłumaczenia tylko `translations/en.json`.
- Dostęp do punktów wejścia: zmiana dodaje pola i kroki w formularzach konfiguracji, opcji i podwpisów. Widoki tych formularzy w Home Assistant wymagają administratora (`ha:components/config/config_entries.py:250-256, 295-321, 338-384`, dekorator `require_admin`). Nie dodaje akcji, komendy WebSocket ani adresu HTTP według kryteriów K1 do K26. Formularze działają na jedynym wpisie integracji, a odwołania do pozycji sprawdzają same kroki (wzorzec `_references`, `config_flow.py`). Siostrzane punkty to istniejące formularze podwpisów i „Konfiguruj” z tą samą regułą dostępu.

## Do sprawdzenia

- Pliki prób leżą w katalogu tymczasowym sesji (`/private/tmp/claude-501/s/624001617809/scratchpad/`), więc po restarcie komputera mogą zniknąć. Plan, który chce je powtórzyć, przepisuje je jako testy.
- Czy w instalacji właściciela powtórzona temperatura z Zigbee2MQTT naprawdę nie przesuwa czasów. Próba dotyczy HA z atrapą brokera, a discovery odczytano ze źródła Zigbee2MQTT przez WebFetch. Rozstrzygnie odczyt `last_reported` żywego czujnika o stałej liczbie albo jego konfiguracji discovery (odczyt z produkcji, za zgodą właściciela).
- Czy w domu są nadpisania discovery (`force_update`), `availability` albo `last_seen`. Zapis z 2026-11-05 mówi tylko, że `availability` i `retain` nie było.
- Jak Zigbee2MQTT wystawia `last_seen` do HA (osobna encja czy atrybut, domyślnie włączona czy nie).
- Zachowanie z prawdziwym brokerem i pełny restart procesu HA. Próby używały atrap i symulacji przywracania.
- Zachowanie ZHA. Tylko odczyt kodu.
- Kolejność wyboru w `SelectSelector` i przeciąganie w `EntitySelector` w przeglądarce. Oceniono z kodu serwera i pakietu frontendu.
- Produkcja wg `docker-compose.yaml` jest na 2026.10.4, a minimum integracji to 2026.12.0 (`const.py:10`). Zachowań czasów na 2026.10.4 nie sprawdzano, bo integracja tam się nie uruchomi.

## Zgodność kodu z analizą

Analiza: `context/changes/input-sources/analysis.md`, zakończona. Potwierdzone: K1 do K11, K13 do K19, K21, K22, K26. Wyprowadzone: K12, K20, K23, K24, K25.

- **Kod już spełnia:** nic w Home Assistant (K9): integracja nie tworzy encji (`tests/test_subentry_flows.py:2550-2582`). Część „zepsutego źródła” (K11): urządzenie z usuniętą albo wyłączoną encją wypada z modelu ze zgłoszeniem (`installation.py:212-246`, `issues.py:103-129`), ale dopiero po przeładowaniu wpisu.
- **Brakuje:** listy i wybór źródła (K1, K2, K7, K10, K13), typ wejścia (K3), ocena czasu (K4, K14, K26), zdarzenie (K5), oznaczenie pomiaru dla blokady (K6), ustawienia limitu i progu (K8, K21), alarm baterii (K15 do K19), zgłoszenie o ciszy (K22, K23), czujniki stref pod limitem (K20), poziomy wejść (K24), usuwanie z konfiguracją (K12, K25). Takiego kodu nie ma.
- **Kod przeczy analizie:**
  - K4 (potwierdzone): Home Assistant nie zapisuje powtórzonego raportu MQTT, więc regulator go nie zobaczy (punkt 1).
  - K14 i K22 (potwierdzone): „czujnik nie odezwał się” nie da się odróżnić od „liczba się nie zmieniła”, a po restarcie martwy czujnik przez 2 godziny nie daje zgłoszenia.
  - K26 (potwierdzone): przy `nan` sensor z klasą urządzenia zostawia starą liczbę, więc źródło odpadnie dopiero po limicie ciszy.
  - K11 (potwierdzone): usunięcie encji w trakcie działania daje brak stanu i pominięcie źródła od razu, a zgłoszenie dopiero po przeładowaniu (`__init__.py:295-298`, ADR 0002, Konsekwencje).
  - K15 (potwierdzone): „po wymianie baterii zgłoszenie znika” zależy od tego, kiedy urządzenie wyśle nowy poziom.
  - Uzasadnienie w P6 („czujniki milczały, a zgłoszenie pokaże to po 2 godzinach”) zakłada brak restartów i ponownych wysyłek w tym czasie.
- **Otwarte pytania rozstrzygnięte przez kod:** pytanie 8 analizy nie ma odpowiedzi w kodzie, ale kod wyznacza granice: limit musi obejmować czujniki bez listy, a zapis poza rejestrem przeładowuje wpis (punkty 8 i 12).
- **Nadal otwarte:** wszystko z sekcji „Open Questions”.

## Code References

- `custom_components/predictive_regulator/__init__.py:71-118` stan w pamięci i zegar cyklu
- `custom_components/predictive_regulator/__init__.py:245-276` migracja wpisu
- `custom_components/predictive_regulator/__init__.py:279-351` start wpisu, zgłoszenia, cykl, przeładowanie
- `custom_components/predictive_regulator/installation.py:121-129` rodzaje urządzeń i wymagane encje
- `custom_components/predictive_regulator/installation.py:303-328` czujnik w jednym pomieszczeniu
- `custom_components/predictive_regulator/schema.py:174-188, 260-290, 344-360` listy, formularz urządzenia, odczyt rejestru
- `custom_components/predictive_regulator/issues.py:103-143` zgłoszenia i porządki
- `custom_components/predictive_regulator/parameters.py:232-241` parametr tylko dla domu

## Architecture Insights

- Model jest zamrożony i powstaje od nowa po każdej zmianie konfiguracji. Reguły są czyste i nie znają `hass`.
- Formularze i model stosują te same reguły z jednego miejsca. Nowe reguły list powinny iść tą samą drogą.
- Martwe odwołanie nigdy nie zatrzymuje startu, tylko wyklucza pozycję i tworzy zgłoszenie.
- Trwałe ustawienia mają dwa domy: podwpisy i opcje (z przeładowaniem) albo rejestr liczb (bez).

## Historical Context (from prior changes)

- `context/archive/2026-12-23-parameter-registry/plan.md:130, 200` dopuszczalny wiek odczytu zostawiono dla S-03.
- `context/archive/2026-12-15-installation-config/plan.md:151` listy źródeł przypisano do S-03, a łączenie czujników strefy i odczyt stanów do S-04.
- `docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md` Konsekwencje: lista źródeł może wskazywać urządzenia regulatora, przeładowanie do ponownej oceny przy stanie w pamięci.

## Related Research

Brak wcześniejszego researchu o źródłach wejść. Badania czujników: `.dev/pm/smart-regulator-temperatury/PM-032_wynik.md` i `PM-033_wynik.md` (poza gitem).

## Open Questions

Do właściciela przed planem albo w planie:

1. Czym liczyć świeżość, skoro Home Assistant nie widzi powtórzonej liczby z MQTT i odświeża czas po restarcie (punkt 1, warianty A do E). To podważa K4 i decyzję „świeżość z czasu raportu”.
2. Gdzie ustawiać limit ciszy (punkt 8).
3. Czy bateria tak/nie ma dawać to samo zgłoszenie i od jakiego poziomu kasować alarm (punkty 3 i 4).

Do planu:

4. Skala i miejsce progu jakości (punkt 6).
5. Kontrakt dla blokady (punkt 9).
6. Rodzaje czujników, miejsce i kształt list, formularz kolejności (punkt 11).
7. Zapis zdarzenia i start po restarcie (punkt 8 i sekcja o zdarzeniu).
8. Życie zgłoszeń i „Ignoruj” (punkt 10).
9. Jednostka nasłonecznienia i granice wartości (punkt 7).
10. Czy alarm baterii i ciszy obejmuje czujnik dodany do konfiguracji, ale nieużyty w żadnym pomieszczeniu ani liście. K16 wymienia tylko listy i strefy, a odpowiedź na P7 mówi o „wszystkich czujnikach z konfiguracji”.
