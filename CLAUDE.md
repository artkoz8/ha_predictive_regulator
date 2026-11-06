# termostat

Niestandardowy komponent Home Assistant w Pythonie, dystrybuowany przez HACS: regulator temperatury oparty na MPC, sterujący elektrozaworami ogrzewania podłogowego.

## Źródła prawdy
- Wymagania: `opis_wymagan_funkcjonalnych.md`.
- Decyzje `PD-n` (wiążące), backlog i tickety `PM-n`: `.dev/pm/smart-regulator-temperatury/`, poza gitem.
- Sprzeczność specyfikacji z `PD-n` albo ze stanem instalacji zgłaszasz operatorowi. Nie rozstrzygasz jej sam.

## Granice
- Architektura nie jest przesądzona. Miejsce obliczeń, model, biblioteki ML, magazyn danych, narzędzia testowe i bramki jakości wybiera operator w PM-019. Wybór obowiązuje dopiero jako `PD-n`.
- Kod, testy i narzędzia nie wysyłają poleceń do prawdziwych zaworów ani do produkcyjnego HA bez zgody właściciela na konkretną operację.
- Zaworami podczas uczenia rusza tryb uczenia, w granicach bezpieczeństwa (PM-022). MPC działa najpierw w trybie cienia: liczy decyzje, nie porusza zaworami. Pierwszy ruch zaworu i przejście MPC na realne sterowanie to decyzje właściciela (PM-021, PM-012).
- Kod nie zawiera założeń o tej instalacji. Pomieszczenia, strefy, kondygnacje, krzywe, encje i nastawy pochodzą z konfiguracji (PM-006, PM-007).
- Backlog prowadzi PM. Praca poza zakresem ticketu wraca do operatora.
- Kod i commity powstają po angielsku.
- Projekt nie używa Jiry. Ticket to `PM-NNN` z backlogu, a commit zaczyna się od tego numeru.
- `.claude/settings.json` działa tylko w sesji uruchomionej w korzeniu repo. Poza korzeniem powiedz o tym operatorowi przed pracą dotykającą HA.

## Definicja ukończenia
Zachowanie z kryteriów akceptacji ticketu jest potwierdzone testem albo jawnie oznaczone jako niezweryfikowane.
