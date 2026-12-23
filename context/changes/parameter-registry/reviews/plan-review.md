<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Rejestr parametrów pracy

- **Plan**: context/changes/parameter-registry/plan.md
- **Mode**: Deep
- **Date**: 2026-12-23
- **Verdict**: REVISE → SOUND po poprawkach
- **Findings**: 0 critical, 7 warnings, 3 observations; przegląd poprawek: 5 warnings, 3 observations (F11–F18)
- **Unchecked**: zachowanie mypy i migracji w działaniu (przegląd był tylko do odczytu); kopia zapasowa Supervisora; formularz w przeglądarce (sprawdzony w kodzie frontendu, nie w panelu)

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | WARNING |
| Lean Execution | PASS |
| Architectural Fitness | WARNING |
| Blind Spots | WARNING |
| Plan Completeness | WARNING |

## Grounding

Grounding: 13/13 ścieżek ✓, symbole ✓, brief↔plan ✓, premises: 12 confirmed / 2 refuted / 0 unsettled

Obalone w brzmieniu ogólnym: „błąd zapisu `Store` jest tylko logowany” (wyjątek: nie da się utworzyć katalogu `.storage`, `helpers/storage.py:274`) i „uszkodzony plik daje `None`” (tylko gdy treść nie jest JSON-em). Skutki są w F5 i F8.

Potwierdzone, z warunkiem do wpisania w plan: wyczyszczone pole liczbowe nie wysyła klucza, o ile pole jest opcjonalne i nie ma wartości domyślnej w schemacie; HA woła migrację tylko wtedy, gdy klasa przepływu ma ustawione `MINOR_VERSION`.

## Findings

### F1 — Własny zakres strefy może nie obejmować wartości, którą strefa bierze z domu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: End-State Alignment
- **Location**: Faza 2 i faza 5; mapa N2, M5, M6
- **Detail**: Plan: „Pozycja ma wartość, opcjonalny zakres (para)” i „pole jest puste, gdy strefa nie ma własnej wartości”. Przy horyzoncie domu 75 min i zakresie strefy 80–90 min bez własnej wartości strefa działa poza swoim zakresem. To samo daje późniejsza zmiana wartości domu. Żadna klasa danych testowych tego nie obejmuje, więc wszystkie testy przejdą. Zawężenie zakresu zablokowane przez wartość strefy też nie ma testu. (mapa, TE-5)
- **Fix A ⭐ Recommended**: Wartość w pozycji jest opcjonalna, a reguła „obowiązująca wartość leży w obowiązującym zakresie” jest liczona dla domu i każdej strefy przy każdym zapisie, tak jak sprzeczne pary
  - Strength: Strefa może mieć własny zakres i dalej iść za wartością domu; ta sama droga co reguła N8.
  - Tradeoff: Zmiana domu może zostać odrzucona z powodu zakresu strefy.
  - Confidence: HIGH — plan ma już ten mechanizm dla par.
  - Blind spot: None significant
- **Fix B**: Zakres strefy wolno podać tylko razem z własną wartością
  - Strength: Mniej stanów do obsłużenia.
  - Tradeoff: Strefa z własnym zakresem przestaje iść za wartością domu.
  - Confidence: HIGH — prosta walidacja jednego formularza.
  - Blind spot: None significant
- **Decision**: FIXED (Fix A)

### F2 — Zgłoszenie o uszkodzonej wartości znika, zanim administrator je zobaczy, a formularz jej nie zaznacza

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: End-State Alignment
- **Location**: Faza 3 (magazyn), fazy 4 i 5 (formularze), faza 6 (zgłoszenia)
- **Detail**: Plan: pominięte pozycje „znikają z pliku przy następnym zapisie”, a zgłoszenie „znika po poprawnym zapisie rejestru”. Czyszczenie usuniętej strefy przy starcie i każdy zapis uczony też jest zapisem, więc zgłoszenie zniknie bez udziału administratora. Odwrotnie, zatwierdzenie pokazanej wartości domyślnej nie jest zmianą, więc zgłoszenie zostanie. ADR 0002 punkt 6 wymaga też błędu przy polu z uszkodzoną wartością (`docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md:32`, dziś `config_flow.py:132-144`), a kontrakty formularzy tego nie mówią. (spojnosc, reguły repo)
- **Fix**: Lista uszkodzonych pozycji zostaje w pliku, dopóki administrator nie zatwierdzi grupy z tym parametrem, także bez zmiany wartości. Formularz domu i strefy pokazuje przy takim polu błąd. Zgłoszenie o sprzecznej parze jest liczone z bieżącego stanu.
  - Strength: Spełnia kryterium o widocznym zgłoszeniu i ADR 0002.
  - Tradeoff: Jedno pole więcej w pliku i jeden stan więcej w testach.
  - Confidence: HIGH — oba scenariusze wynikają wprost z tekstu planu.
  - Blind spot: None significant
- **Decision**: FIXED (Fix)

### F3 — Sprzeczna para, która już jest w rejestrze, blokuje zmianę zupełnie innych parametrów

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Blind Spots
- **Location**: Faza 2 („sprzeczne pary liczone na wartościach domu i każdej podanej strefy”), faza 4
- **Detail**: Gdy długość ochrony masy jest uszkodzona i wraca do 20 min przy minimalnym pulsie 40 min, zmiana tolerancji w innej grupie zostanie odrzucona, a błąd dotyczy pola, którego w tym formularzu nie ma. Tak samo zadziała uszkodzona nastawa. Pewność: prawdopodobne, przy założeniu, że każdy zapis sprawdza wszystkie pary. (mapa N8)
- **Fix**: Zapis odrzuca tylko pary, które ta zmiana psuje albo których pole zmienia. Istniejąca sprzeczność zostaje w Naprawach. Nastawa do porównania pochodzi z opcji wpisu, nie z modelu.
  - Strength: Administrator zawsze może zmienić niezwiązany parametr i wyjść ze sprzeczności.
  - Tradeoff: Rejestr może przez jakiś czas zawierać sprzeczną parę, zgłoszoną w Naprawach.
  - Confidence: HIGH — nie osłabia decyzji o odrzucaniu nowych sprzeczności.
  - Blind spot: None significant
- **Decision**: FIXED (Fix)

### F4 — Faza trwałego zapisu psuje cztery pliki, których nie wymienia

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Completeness
- **Location**: Faza 3, zmiany 2–4, kryteria 3.1 i 3.2; faza 2, zmiana 3
- **Detail**: „stała `CYCLE_INTERVAL` znika”, a importują ją też `tests/test_repairs.py:37` i `tests/test_subentry_flows.py:34`. Tekst nowego błędu startu wymaga `translations/en.json`, a `tests/test_package.py:237` żąda dokładnego zbioru tekstów. Nowe sprawdzenie w teście pakietu dochodzi już w fazie 2.
- **Fix**: Dopisać te cztery pliki do fazy 3, oba testy do polecenia 3.2, a `tests/test_package.py` także do plików fazy 2.
- **Decision**: FIXED

### F5 — Chwilowy błąd dysku przy przenoszeniu offsetu wyłącza regulator do restartu HA

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: Faza 4, zmiana 2; mapa P3
- **Detail**: „Nieudany zapis rejestru kończy migrację błędem, a opcje zostają”. Stan błędu migracji nie pozwala na przeładowanie wpisu (`homeassistant/config_entries.py`, `MIGRATION_ERROR = "migration_error", False`), a migracja obsługuje `ConfigEntryNotReady` i ponawia start. Plan nie wymienia też `MINOR_VERSION = 2` klasy przepływu, bez którego HA migracji nie wywoła.
- **Fix**: Przy niezgodności po ponownym odczycie i przy błędzie dysku rzucić `ConfigEntryNotReady`; wpisać `MINOR_VERSION = 2` do kontraktu; test: pierwszy zapis pada, ponowienie przenosi offset.
- **Decision**: FIXED (Fix)

### F6 — Bez żadnej zmiany parametrów rejestr dostaje nowy identyfikator przy każdym starcie

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: Faza 3, zmiana 1; założenie o identyfikatorze
- **Detail**: „Brak pliku i plik uszkodzony dają pusty rejestr z nowym identyfikatorem”, a „Zapis bez zmiany nie robi nic”. Instalacja na wartościach domyślnych nie ma pliku, więc zebrane później wektory wyglądałyby jak z wielu rejestrów. Migracja offsetu równego domyślnemu też nie zostawi pliku, więc porównanie po odczycie może fałszywie zgłosić niezgodność. (spojnosc)
- **Fix**: Nowy rejestr zapisać od razu, bez podnoszenia wersji. Test: dwa starty bez zmian dają ten sam identyfikator.
- **Decision**: FIXED (Fix)

### F7 — Część zasad planu to moje założenia, których właściciel jeszcze nie przyjął

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Plan Completeness
- **Location**: „Założenia do akceptacji”; źródła reguł N3, N5, N6; faza 1
- **Detail**: Faza 1 zapisałaby te założenia w ADR jako decyzje. Dwa zmieniają to, co właściciel może zrobić: skrajne granice zakresów, „których administrator nie przekroczy”, zawężają zdanie z PRD „rozszerzenie zakresu to decyzja administratora” (`context/foundation/prd.md:205`), a „»Konfiguruj« wymaga załadowanego wpisu” odbiera zmianę nastawy, gdy integracja nie wystartuje. Trzy odmowy nie mają wiersza w tabeli reguł. (rozszerzenie, mapa)
- **Fix**: Uzyskać decyzję właściciela przed fazą 1, wpisać ją jako źródło i dodać brakujące wiersze reguł.
  - Strength: ADR zapisze decyzje, nie domysły.
  - Tradeoff: Dodatkowe pytania przed startem.
  - Confidence: HIGH — żadna wcześniejsza odpowiedź właściciela nie nazywa tych założeń.
  - Blind spot: None significant
- **Decision**: FIXED (Fix (dwie decyzje właściciela z 2026-12-23))

### F8 — Ręcznie popsuty, ale poprawny składniowo plik rejestru zatrzyma start

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Blind Spots
- **Location**: Faza 3; kryterium E8; mapa P1
- **Detail**: HA zwraca „brak danych” tylko dla treści, która nie jest JSON-em. JSON bez klucza `version` albo z listą zamiast obiektu rzuca wyjątek (`homeassistant/helpers/storage.py:477-488`). Kryterium E8 mówi też „nie zatrzymuje”, a plik z nowszej wersji ma zatrzymywać start. (warunek-waznosci)
- **Fix**: Traktować taki plik jak uszkodzony, dodać go do testów, a w E8 dopisać wyjątek dla pliku z nowszej wersji.
- **Decision**: FIXED (Fix)

### F9 — Historia nie zapisuje zmiany samego zakresu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: End-State Alignment
- **Location**: Założenie o historii; faza 2; E6
- **Detail**: Wpis ma „stara i nowa wartość”. Po zmianie zakresu z 15–30 na 15–25 przy wartości 20 wersja rośnie, a z historii nie da się odtworzyć zakresu.
- **Fix**: Dodać do wpisu stary i nowy zakres oraz klasę danych „zmiana samego zakresu” w N5.
- **Decision**: FIXED (Fix)

### F10 — Druga kopia istniejącej walidacji i nienazwane wyłączenie z zakresu

- **Severity**: ℹ️ OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Architectural Fitness
- **Location**: Mapa N2 („zostaje dla nastawy”); „What We're NOT Doing”, ostatni wpis
- **Detail**: `is_on_step` i `_setting_value` (`custom_components/predictive_regulator/installation.py:146-177`) mają już obsługę złych liczb, a różni je tylko stały krok 0,1. Wpis „Dwie drobne uwagi i lista życzeń” nie nazywa uwag ani zamykanego skutku.
- **Fix**: Jedna funkcja z krokiem jako parametrem, użyta dla nastawy i parametrów; tak samo sprzątanie zgłoszeń z przedrostkiem jako parametrem. Wpis usunąć, bo ta lista ma swoje miejsce w archiwum konfiguracji instalacji.
- **Decision**: FIXED (Fix)

## Uwagi z przeglądu poprawek

Świeży recenzent sprawdził różnicę planu po poprawkach F1–F10. Poprawek F11–F18 nikt już osobno nie czytał, więc przegląd implementacji faz 2, 3 i 6 ma na nie zwrócić uwagę.

### F11 — Zgłoszenie o pliku rejestru o złej budowie znika przy pierwszym przeładowaniu

- **Severity**: ⚠️ WARNING
- **Location**: Faza 3, zmiana 1; faza 6; mapa M9, N9
- **Detail**: Nowy plik zapisany od razu nie mówi, że powstał po uszkodzeniu, a po migracji start widzi już dobry plik.
- **Fix**: Znacznik „odtworzony po uszkodzeniu” w pliku, zgłoszenie liczone z niego, dopóki administrator nie zatwierdzi grupy parametrów domu.
- **Decision**: FIXED (Fix; not re-reviewed)

### F12 — Wartość, która już leży poza zakresem, może zablokować inne parametry i nie ma zgłoszenia

- **Severity**: ⚠️ WARNING
- **Location**: Faza 2, zmiana 2; mapa N2, M12
- **Detail**: Uszkodzona wartość domu albo nowa wartość domyślna może zostawić strefę poza jej zakresem. Pary dostały regułę „nie blokuje innych”, zakres nie.
- **Fix**: Ta sama reguła dla zakresu i zgłoszenie z bieżącego stanu.
- **Decision**: FIXED (Fix; not re-reviewed)

### F13 — Plan nie mówił, co robi uczenie w domu, gdy wartość wypada poza własny zakres strefy

- **Severity**: ⚠️ WARNING
- **Location**: Faza 2, zmiana 2; mapa M6, M7
- **Detail**: Możliwe były trzy różne zachowania.
- **Fix**: Uczona wartość domu jest przycinana do zakresów stref, które ją dziedziczą, i zgłaszana jest granica strefy.
- **Decision**: FIXED (Fix; not re-reviewed)

### F14 — Jedno pochodzenie na wartość i zakres gubi informację, że wartość jest uczona

- **Severity**: ⚠️ WARNING
- **Location**: Faza 2, zmiana 2; mapa N4, M6
- **Detail**: Po zmianie samego zakresu dojście do granicy nie byłoby zgłoszone.
- **Fix**: Osobne pochodzenie wartości i zakresu.
- **Decision**: FIXED (Fix; not re-reviewed)

### F15 — Uszkodzonej pozycji bez pola w formularzu nie da się zatwierdzić

- **Severity**: ⚠️ WARNING
- **Location**: Faza 3, zmiana 1; mapa N9, M12
- **Detail**: Zgłoszenie o parametrze usuniętym z katalogu zostałoby na zawsze.
- **Fix**: Pozycja nieznana katalogowi jest pomijana z wpisem w logu.
- **Decision**: FIXED (Fix; not re-reviewed)

### F16 — Zła budowa pliku nie obejmowała zawartości, a atrapa testowa nie odtwarza błędów HA

- **Severity**: ℹ️ OBSERVATION
- **Location**: Faza 3, zmiany 1 i 4
- **Detail**: `homeassistant/helpers/storage.py:484-488` oddaje `data` bez sprawdzenia; atrapa rzuca `ValueError` (`pytest_homeassistant/common.py`, `mock_storage`).
- **Fix**: Definicja złej budowy obejmuje zawartość, a testy idą przez prawdziwy plik.
- **Decision**: FIXED (Fix; not re-reviewed)

### F17 — Formularz strefy nie miał kontroli niezaładowanego wpisu, a listy reguł w testach były niepełne

- **Severity**: ℹ️ OBSERVATION
- **Location**: Faza 5; kontrakty testów faz 2–6
- **Detail**: Kroki zapisu strefy powstają w fazie 5, której reguła nie wymieniała.
- **Fix**: Reguła N11 także w fazie 5, listy reguł wyrównane.
- **Decision**: FIXED (Fix; not re-reviewed)

### F18 — Przeniesienie kontroli kroku psuje test spoza listy plików

- **Severity**: ℹ️ OBSERVATION
- **Location**: Faza 2, zmiana 3
- **Detail**: `tests/test_installation_model.py:30` importuje `is_on_step`.
- **Fix**: Plik dopisany do fazy 2.
- **Decision**: FIXED (Fix; not re-reviewed)

## Odrzucone przy weryfikacji

- Zawężenie ostatniego kryterium („pełny przebieg lintu, typów i testów” w fazie 6): zostaje. Repo nie ma CI ani pliku pre-push, a hook przed commitem uruchamia tylko ruff i mypy, więc bez tego kryterium pełny zestaw testów nie uruchomiłby się nigdzie.
