# termostat

Niestandardowy komponent Home Assistant w Pythonie, dystrybuowany przez HACS: regulator temperatury oparty na MPC, sterujący elektrozaworami ogrzewania podłogowego.

## Źródła prawdy
- Wymagania: `opis_wymagan_funkcjonalnych.md`.
- Decyzje `PD-n` (wiążące): `.dev/pm/smart-regulator-temperatury/`, poza gitem. Tickety `PM-n` z tego katalogu to historia; pracę planuje roadmapa `context/foundation/roadmap.md`, a każdą zmianę jej plan w `context/changes/<Change ID>/`.
- Sprzeczność specyfikacji z `PD-n` albo ze stanem instalacji zgłaszasz operatorowi. Nie rozstrzygasz jej sam.

## Granice
- Stos i architekturę opisuje `context/foundation/tech-stack.md`. Nierozstrzygnięte wybory są tam lukami i rozstrzyga je właściciel.
- Kod, testy i narzędzia nie wysyłają poleceń do prawdziwych zaworów ani do produkcyjnego HA bez zgody właściciela na konkretną operację.
- Do zaworu mówi tylko warstwa wykonawcza, a podstawa działa zawsze. AI głosuje w ramach zaufania nadanego przez nadzorcę, a w trybie cienia jego głosy są tylko zapisywane. Blokada stoi ponad wszystkim (PD-17). Pierwszy ruch zaworu i nadanie AI uprawnień to decyzje właściciela (PM-021, PM-012).
- Nic nie trafia na produkcyjne Pi bez testu w Dockerze (`docker-compose.yaml`) i testu manualnego w panelu testowego HA. Testy nie działają bezpośrednio na Macu.
- Kod nie zawiera założeń o tej instalacji. Pomieszczenia, strefy, kondygnacje, krzywe, encje i nastawy pochodzą z konfiguracji (PM-006, PM-007).
- Praca poza zakresem zmiany z roadmapy wraca do operatora.
- Kod i commity powstają po angielsku.
- Projekt nie ma systemu zadań (Jiry ani innego): pracę prowadzi roadmapa `context/foundation/roadmap.md`, a zadanie to zmiana z jej kolumny `Change ID`. Pierwsza linia commita to typ, identyfikator zmiany w nawiasie i tytuł, np. `feat(integration-skeleton): Add integration skeleton with container tests`. Skill `scal-do-main` wymaga jeszcze numeru `PM-NNN` (dawna decyzja PD-7) i zatrzyma scalenie gałęzi w tym formacie; format commitów wyznacza ta reguła, nie skill.
- `.claude/settings.json` działa tylko w sesji uruchomionej w korzeniu repo. Poza korzeniem powiedz o tym operatorowi przed pracą dotykającą HA.

## Zlecanie pracy
- Implementację, testy, pomiary, research i weryfikację zlecaj subagentom, a gdy wykonawcy muszą uzgadniać wyniki między sobą, nazwanym członkom zespołu (Agent Teams). Zakres dobierz do potrzeb zadania.
- Testy manualne wykonuje za właściciela subagent-tester w Chrome (Claude in Chrome), wyłącznie na testowym HA. Dane konta testowego są poza gitem, a właściciel dostaje raport z przebiegu.
- Główna sesja trzyma plan, decyzje i kontakt z właścicielem. Sama robi drobne zmiany i szybkie odczyty.
- Główna sesja sprawdza wynik subagenta, zanim zgłosi go właścicielowi. Operacje na produkcji i ich zgody zostają w głównej sesji.

## Definicja ukończenia
Zachowanie z kryteriów akceptacji zmiany (plan w `context/changes/<Change ID>/`) jest potwierdzone testem albo jawnie oznaczone jako niezweryfikowane.
