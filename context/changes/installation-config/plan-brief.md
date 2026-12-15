# Konfiguracja instalacji — skrót planu

> Full plan: `context/changes/installation-config/plan.md`
> Frame brief: `context/changes/installation-config/frame.md`
> Research: `context/changes/installation-config/research.md`

## What & Why

Model domeny instalacji nie istniał, a lista S-01 sklejała różne rzeczy w jeden „opis konfiguracją”:
- strukturę sterowania: obieg, strefa, jej skład, zawory, czujniki;
- sprzężenie cieplne;
- cel administratora, czyli nastawę;
- granicę korekty odczucia, czyli offset.

Model ustalił właściciel w kroku frame. Ta zmiana daje administratorowi opis instalacji według tego modelu, wyłącznie w formularzach HA, bez zmian w kodzie. Każda późniejsza decyzja regulatora czyta strefę z tej konfiguracji.

## Starting Point

Integracja ma jeden pusty wpis bez formularza i cykl co 5 minut, który niczego nie czyta. Formularze HA niosą typ `Any`, którego projekt zakazuje. Próba techniczna pokazała, że cały `Any` mieści się w jednym module granicznym, bez nowych wyjątków. HA nie pilnuje odwołań między pozycjami konfiguracji i nie pozwala zablokować usunięcia.

## Desired End State

Administrator ustawia w „Konfiguruj” nastawę i offset. Dodaje i zmienia obiegi, strefy, urządzenia regulatora (każde wskazuje jedną encję HA), pomieszczenia i sprzężenia stref. Regulator po każdej zmianie przeładowuje się z modelem zgodnym z konfiguracją. Błędne odwołanie wyłącza tylko jedną pozycję i daje zgłoszenie w Naprawach. Regulator niczego nie wystawia do HA.

## Key Decisions Made

| Decision | Choice | Why (1 sentence) | Source |
|---|---|---|---|
| Model instalacji | Obieg, strefa jako wspólna kubatura, pomieszczenie, przełączniki i czujniki, sprzężenie, nastawa jako cel, offset jako granica | Ustalony przez właściciela; kondygnacja wypada | Frame |
| Pomieszczenie | Własny byt regulatora, nie obszar HA | Obszary HA są niespójne i można je usunąć poza regulatorem | Plan |
| Offset | Globalny w S-01, dla strefy z rejestrem parametrów S-02 | Spełnia wymaganie bez tymczasowego mechanizmu dla stref | Plan |
| Łączenie czujników strefy | S-01 tylko przypisuje; średnią albo medianę wybiera S-04 | Bez kodu bez odbiorcy | Plan |
| Zmiana nastawy | Formularz „Konfiguruj” i akcja `set_setpoint` tylko dla użytkownika-administratora, odrzucana z automatyzacji | „Nastawę zmienia tylko administrator”; wbudowany pomocnik HA przepuszcza automatyzacje | Plan |
| Encje HA | Własna lista urządzeń regulatora z czytelnym `entity_id`; zmiana nazwy w HA to poprawka jednego wpisu | Czytelne przypisanie dla operatora | Plan |
| Usunięcie pozycji | Pozycja z martwym odwołaniem wypada i ma zgłoszenie w Naprawach; reszta działa | Jeden błąd nie zatrzymuje domu | Plan |
| Sprzężenie | Lista par stref (wiele do wielu), bez kierunku; miejsce na wagi A→B i B→A | Jedna relacja w jednym miejscu | Plan |
| Luki mapy zmiany | Przełącznik w kilku pomieszczeniach jednej strefy; czujnik wilgotności już w S-01; nastawa 18,0–26,0 °C; offset do ±1,5 °C; odwołania przez stały identyfikator; encje tylko z rejestru HA | Fizyka instalacji, odczuwalna w S-09, odporność na zmianę nazw i start HA | Plan |

## Scope

**In scope:**
- poprawki PRD, roadmapy i stosu oraz ADR 0002;
- formularz „Konfiguruj” i akcja `set_setpoint`;
- pięć typów pozycji konfiguracji z dodawaniem, zmianą i walidacją;
- model w pamięci i przeładowanie po zmianie;
- zgłoszenia w Naprawach dla martwych odwołań.

**Out of scope:**
- offset dla strefy i rejestr parametrów (S-02), źródła wejść (S-03);
- statystyka czujników i sterowanie (S-04, S-05), krzywe (S-10), panel (S-16);
- wagi sprzężeń;
- śledzenie zmian nazw encji;
- produkcja.

## Architecture / Approach

Jeden wpis integracji. Ustawienia regulatora leżą w opcjach wpisu, a obiegi, strefy, urządzenia, pomieszczenia i sprzężenia to podwpisy HA z odwołaniami przez stały identyfikator. `schema.py` to jedyne miejsce z typem `Any` z HA. `installation.py` buduje zamrożony model (`models.py`) czystą funkcją bez `hass`, z danych podwpisów, opcji i wycinka rejestru encji. `__init__.py` przy starcie wpisu buduje model, tworzy i sprząta zgłoszenia i rejestruje słuchacza przeładowania. Akcję rejestruje przy starcie domeny.

## Phases at a Glance

| Phase | What it delivers | Key risk |
|---|---|---|
| 1. Dokumenty | PRD, roadmapa, stos i ADR 0002 zgodne z decyzjami | Rozjazd wymagań z kodem, jeśli pominięta |
| 2. Ustawienia, model, przeładowanie | „Konfiguruj” z nastawą i offsetem; moduł graniczny; model w `runtime_data` | Typy HA: wyciek `Any` poza `schema.py` |
| 3. Akcja nastawy | `set_setpoint` tylko dla administratora | Przepuszczenie wywołania z automatyzacji |
| 4. Obiegi, strefy, urządzenia | Trzy typy pozycji; mapa urządzenie → encja HA ze znaczeniem stanu „otwarty” | Kształt zapisu wiąże przyszłe migracje |
| 5. Pomieszczenia, sprzężenia | Przynależność urządzeń, przełącznik w jednej strefie, pary stref | Złe złożenie przełączników strefy |
| 6. Martwe odwołania | Wykluczenia z kaskadą i zgłoszenia w Naprawach | Zgłoszenia, które nie znikają po naprawie |

**Prerequisites:**
- obraz `ha-test` 2026.12.2;
- testowe HA `ha-dev`;
- subagent-tester w Chrome do testów ręcznych.

**Estimated effort:** ok. 4–6 sesji na 6 faz; kod >300 linii w ~8 plikach, testy >300 linii w ~6 plikach.

## Open Risks & Assumptions

- Przeładowanie po każdej zmianie konfiguracji (także nastawy) zeruje stan w pamięci. Wraca do oceny w S-04 i S-05.
- Strefa, której przełączniki wypadły z modelu, jest w S-01 niesterowana. To, co dzieje się wtedy z zaworem, i natychmiastowa reakcja na zmianę rejestru encji należą do S-05.
- Encje spoza rejestru HA (YAML bez `unique_id`) nie mogą być urządzeniami regulatora.
- Wyścig dwóch kart (rodzic usunięty w trakcie formularza) zapisze martwe odwołanie. Model je wykluczy ze zgłoszeniem.

## Success Criteria (Summary)

- Administrator opisuje instalację testową wyłącznie z panelu HA, bez restartu i bez encji `predictive_regulator`: FR-001, FR-002, FR-003, FR-004.
- Nastawę zmienia tylko administrator, w formularzu albo akcją; automatyzacja nie zmienia.
- Usunięcie pozycji albo encji daje czytelne zgłoszenie, które znika po naprawie, a reszta konfiguracji działa.
