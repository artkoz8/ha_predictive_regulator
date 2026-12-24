# Rejestr parametrów pracy — streszczenie planu

> Pełny plan: `context/changes/parameter-registry/plan.md`

## What & Why

Administrator ma ustawiać każdy parametr pracy regulatora dla domu i osobno dla strefy, bez zmian w kodzie. Termostat, blokada i ochrona masy będą czytać swoje granice i czasy z jednego miejsca, więc rejestr powstaje przed nimi.

## Starting Point

Dziś w „Konfiguruj” są tylko nastawa i offset, wspólne dla całego domu. Odstęp cyklu (5 minut) jest wpisany w kod, a reszta parametrów nie istnieje.

## Desired End State

W „Konfiguruj” jest menu: nastawa, parametry domu, parametry strefy. Zmiana działa od razu i trwa po restarcie. Puste pole przy strefie oznacza wartość domu. Regulator odrzuca wartości niedozwolone i wykluczające się, zapisuje historię zmian i zgłasza kłopoty w Naprawach.

## Key Decisions Made

| Decyzja | Wybór | Dlaczego |
|---|---|---|
| Zawartość rejestru | Wszystkie parametry od razu, 21 pozycji | Decyzja właściciela |
| Brakujące wartości | Wartości tymczasowe z tabeli planu | Wystarczą do testowego HA, potwierdzenie przed pierwszym ruchem prawdziwego zaworu |
| Sprzeczne wartości | Zapis odrzucony, także przy zmianie nastawy | Decyzja właściciela |
| Miejsce zapisu | Osobny plik `Store` w HA, nie opcje wpisu | Zapis parametru nie przeładowuje regulatora |
| Offset | Przechodzi do rejestru razem z zapisaną wartością | Strefa może mieć własny |
| Granice zakresu uczenia | Administrator rozszerza zakres tylko do granic zapisanych w kodzie | Literówka nie wyłączy ochrony |
| „Konfiguruj” bez działającej integracji | Komunikat, niczego nie zapisuje | Granicę bezpieczeństwa zna tylko działająca integracja |
| Wartość domu a zakres strefy | Zmiana domu poza zakres strefy, która ją dziedziczy, jest odrzucana z nazwą strefy | Strefa nie wychodzi poza własny zakres |
| Odstęp cyklu | Tylko dla całego domu | Regulator ma jeden cykl |
| Luki mapy zmiany | Uszkodzona pozycja pomija tylko siebie i jest zgłoszona do zatwierdzenia przez administratora, usunięta strefa traci wartości, zawężony zakres przesuwa wartość uczoną na granicę | Regulator działa dalej, a administrator widzi, co się stało |

## Scope

**In scope:** katalog i reguły parametrów, trwały zapis, wersje i historia, formularze domu i strefy, przeniesienie offsetu, odstęp cyklu z rejestru, zgłoszenia w Naprawach.

**Out of scope:** użycie parametrów w sterowaniu zaworem, samo uczenie, podgląd historii w panelu, akcja HA do zmiany parametrów, wiek odczytu czujnika, okna cech i prognozy.

## Architecture / Approach

Lista parametrów i wszystkie reguły to czysty kod bez Home Assistant. Osobna warstwa trzyma stan w pamięci i zapisuje plik po każdej zmianie. Formularze, cykl i zgłoszenia korzystają z tego samego stanu. Obowiązuje wartość strefy, potem domu, potem domyślna.

## Phases at a Glance

| Faza | Co powstaje | Główne ryzyko |
|---|---|---|
| 1. Dokumenty | ADR, uzupełnione PRD i roadmapa | Rozjazd z decyzjami właściciela |
| 2. Katalog i reguły | Czysty kod z testami | Kontrakt, na którym stoi cała reszta |
| 3. Trwały zapis i cykl | Rejestr po restarcie, odstęp cyklu | Utrata danych, dwa cykle naraz |
| 4. Formularz domu i offset | Pierwsza zmiana w panelu | Zgubienie zapisanego offsetu |
| 5. Formularz strefy | Wartości stref | Zamrożenie dziedziczonej wartości |
| 6. Zgłoszenia | Granica zakresu, uszkodzone wartości | Zgłoszenie, które nie znika |
| 7. Poprawki po przeglądzie | Zgłoszenia i teksty po przeglądzie całej zmiany | Nowe uszkodzenie ukryte pod „Ignoruj” |
| 8. Poprawki przed MR | Numer wersji z czasem, zgłoszenie uczenia zatrzymanego od początku na granicy | Strefa, która przestaje iść za domem |

**Prerequisites:** zakończona konfiguracja instalacji, działający Docker z obrazem HA 2026.12.2.
**Estimated effort:** 8 faz, każda kończy się testami i osobną zgodą na commit.

## Open Risks & Assumptions

- Wartości tymczasowych nie sprawdzono na prawdziwym domu. Kilka pochodzi z symulatora i prototypu.
- Dla reakcji na szybką zmianę i temperatury odczuwalnej nie ma jeszcze wzoru, więc ich parametry mogą się zmienić.
- Nic się jeszcze nie uczy, więc dojście do granicy zakresu potwierdzają tylko testy.
- Ostatnich 8 poprawek z przeglądu planu nikt osobno nie czytał. Dotyczą głównie uszkodzonego pliku i uczenia.
- Założenia techniczne są w pełnym planie w tabeli „Założenia do akceptacji”.

## Success Criteria (Summary)

- Administrator zmienia każdy parametr dla domu i strefy, a zmiana trwa po restarcie.
- Offset sprzed aktualizacji ma tę samą wartość po niej.
- Wartości niedozwolone i wykluczające się nie zapisują się, a komunikat mówi dlaczego.
