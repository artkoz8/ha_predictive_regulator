# ADR 0001: Podmienialne źródła wejść regulatora

**Status:** Przyjęty jako decyzja `PD-21`.
**Data:** 2026-11-07.

## Kontekst

Regulator pracuje na wielkościach, których dana instalacja często nie mierzy. W instalacji właściciela nie ma dziś czujnika podłogi, nasłonecznienia, temperatury zewnętrznej ani temperatury czynnika. Właściciel chce wystartować bez nich, a czujnik fizyczny dołożyć w dowolnej chwili.

Decyzja o czujnikach fizycznych i wirtualnych (`PD-18`) oraz ticket `PM-029` rozwiązują to dla podłogi i nasłonecznienia. Temperatura zewnętrzna i temperatura czynnika nie są nimi objęte, choć mają ten sam problem. Research czujników czynnika (`PM-033`) pokazał dodatkowo, że jedna wielkość może mieć kilka źródeł. Temperaturę czynnika może podać czujnik, krzywa wyuczona albo oryginalna krzywa z kotła.

Kod nie może zawierać założeń o konkretnej instalacji (`PD-9`).

## Decyzja

1. Każda wielkość wejściowa to **wejście logiczne** z konfigurowalnym źródłem. Dotyczy to co najmniej podłogi, nasłonecznienia, temperatury zewnętrznej i temperatury czynnika w każdym obiegu.
2. Wejście udostępnia zawsze te same dane: wartość, jakość, czas odczytu i rodzaj źródła.
3. Dla wejścia konfiguruje się uporządkowaną listę źródeł. Regulator bierze pierwsze źródło z aktualną wartością o wystarczającej jakości. Przykład dla czynnika: czujnik, krzywa wyuczona, krzywa oryginalna.
4. Dodanie, usunięcie lub podmiana źródła jest zmianą konfiguracji. Nie wymaga zmian w kodzie ani w logice decyzji.
5. Logika decyzji korzysta tylko z wejścia logicznego i nie rozpoznaje źródła. Wyjątek: blokada przyjmuje wyłącznie wartości zmierzone. Wartość wirtualna nigdy do niej nie trafia (`PD-18`). Encja wskazana jako czujnik liczy się jako pomiar, także gdy Home Assistant ją wylicza, na przykład jako średnią (ADR 0004).
6. Rodzaj źródła trafia do wektora uczenia. Zmiana źródła jest zapisywana jako zdarzenie.

## Rozważone warianty

| Wariant | Ocena |
|---|---|
| Osobna obsługa każdej wielkości | Prostsze na start, ale logika czujników i rezerwy powtarza się w wielu miejscach. Odrzucony |
| Zasada tylko dla podłogi i nasłonecznienia, jak dziś | Temperatura zewnętrzna i czynnik potrzebowałyby osobnych rozwiązań. Odrzucony |
| Wymaganie czujników fizycznych | Sprzeczne z celem startu bez nich i z konfigurowalnością. Odrzucony |
| Jedno wejście logiczne z listą źródeł | Jeden kontrakt dla wszystkich wielkości. Wybrany |

## Konsekwencje

- Czujnik można dołożyć później, np. na północnej ścianie garażu, bez wydania nowej wersji.
- Awaria źródła fizycznego ma zdefiniowaną rezerwę, jeśli konfiguracja ją podaje.
- Podmiana czujnika nie zmienia logiki, ale **może zmienić dane**. Model uczony na wartościach z serwisu pogody dostanie po podmianie inny rozkład i inne przesunięcie. Sposób reakcji, np. obniżenie jakości wejścia lub douczenie, rozstrzyga architektura (`PM-019`).
- Świeżość liczy się z ostatniego odczytu z całego własnego urządzenia czujnika, a nie ze zmiany wartości, bo czujnik bateryjny przy stabilnej temperaturze może milczeć długo. Sam czas raportu mierzonej wielkości nie wystarcza, bo powtórzonej tej samej liczby z MQTT Home Assistant domyślnie nie zapisuje (ADR 0004).
- Zakres `PM-029` wymaga rozszerzenia o temperaturę zewnętrzną i czynnika. Konfiguracja (`PM-006`) i krzywe (`PM-007`) muszą przyjąć ten model.

## Do ustalenia

- Sposób reakcji modelu na zmianę źródła.
- Czy `CLAUDE.md` ma wskazywać `docs/adr/` jako źródło prawdy obok decyzji `PD-n`.
- Rozstrzygnięte w ADR 0004: progi jakości i świeżości, reguła przełączania między źródłami i powrotu do wyższego oraz to, że zmierzona temperatura czynnika może zasilać blokadę, a wartość z krzywej nie.
