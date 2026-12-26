# Podmienialne źródła wejść — streszczenie planu

> Pełny plan: `context/changes/input-sources/plan.md`
> Research: `context/changes/input-sources/research.md`
> Analiza: `context/changes/input-sources/analysis.md`

## What & Why

Administrator ma ustawiać, skąd regulator bierze temperaturę podłogi, wody w obiegu, temperaturę zewnętrzną i nasłonecznienie, i dokładać czujniki bez zmian w kodzie. Dwa czujniki w domu właściciela milczały ponad miesiąc, a Home Assistant dalej pokazywał stare liczby. Regulator ma to rozpoznać, zanim zacznie sterować zaworami.

## Starting Point

Regulator zna dziś zawory oraz czujniki temperatury i wilgotności pomieszczeń. Nie czyta żadnych odczytów i nie ma list źródeł. Zapis nastawy kasuje inne ustawienia zapisane obok niej, więc trzeba to poprawić, zanim staną tam listy.

## Desired End State

Każda z czterech wielkości ma listę czujników od najlepszego. W każdym cyklu regulator bierze pierwszy żywy, a gdy lepszy wraca, od razu wraca do niego. O czujniku, który milczy ponad 2 godziny albo ma baterię poniżej 5%, administrator dowiaduje się w Naprawach.

## Key Decisions Made

| Decyzja | Wybór | Dlaczego | Źródło |
|---|---|---|---|
| Kiedy czujnik żyje | Dowolny odczyt z jego własnego urządzenia; urządzenie nadrzędne się nie liczy | Home Assistant nie widzi powtórzonej tej samej liczby, a martwy czujnik pod żywym urządzeniem ma wyjść na jaw | Właściciel |
| Czas odczytu | Ostatni odczyt z własnego urządzenia czujnika | Jedna definicja świeżości | Właściciel |
| Kiedy znika zgłoszenie o ciszy | Dopiero po poprawnym, świeżym odczycie | Przejście na „niedostępny” nie znaczy, że czujnik działa | Właściciel |
| Limit ciszy | 2 godziny, jeden dla całego domu | Najdłuższa cisza urządzenia w danych to 35 minut | Właściciel |
| Powrót do lepszego źródła | Od razu | Po wymianie baterii czujnik wraca w jednym cyklu | Właściciel |
| Próg jakości | Jest, na start wyłączony | Niczego nie odcina, dopóki administrator go nie ustawi | Właściciel |
| Alarm baterii | Poniżej 5%, znika od 20%, gdy wszystkie odczyty baterii urządzenia są dostępne | Wahania wokół 5% nie migają w Naprawach, a alarm nie gaśnie, gdy słaby element zamilknie | Właściciel, 20% to założenie planu |
| Rola czujnika | Pomieszczenie albo listy jednej wielkości | Czujnik podłogi nie zepsuje temperatury strefy | Plan |
| Dane dla blokady | Osobno wybrana wartość i osobno pomiar | Źródło innego rodzaju niż czujnik nigdy nie zamknie zaworu | ADR 0001, Plan |
| Encja wyliczona w Home Assistant, wskazana jako czujnik | Przyjmowana i traktowana jak pomiar; mówi o tym formularz | Home Assistant nie mówi, czy wartość jest zmierzona | Właściciel |
| Luksy | Odrzucane do kolejnego kawałka | Przelicznik jest niepewny, a czujnika światła w domu nie ma | Plan |
| Historia zmian źródła | Osobny plik, ostatnie 1000 zmian | Trwa po restarcie, dziennik nie | Plan |
| Luki mapy zmiany | Wymiana encji liczy się jako nowe źródło, a zgłoszenia zaczynają od nowa; alarm znika, gdy urządzenie nie ma już baterii | Nic nie wisi w Naprawach bez końca | Plan |

## Scope

**In scope:** listy źródeł, czujnik nasłonecznienia w W/m², ocena czujników w cyklu, limit ciszy i progi jakości, historia zmian źródła, zgłoszenia o ciszy i baterii, poprawki PRD, roadmapy, opisu stosu i ADR.

**Out of scope:** sterowanie zaworem, wartości wyliczone, pogoda i krzywe jako źródła, zamykanie zaworów przez zbyt gorącą wodę, limit ciszy przy pojedynczym czujniku, encja „ostatnio widziany”, rozpoznawanie encji wyliczonych, luksy, podgląd wejść w panelu.

## Architecture / Approach

Reguły oceny są czystym kodem bez Home Assistant. Osobna warstwa zamienia stany i rejestry na prostą migawkę czujnika. Cykl ocenia wszystkie czujniki i wejścia i trzyma wynik w pamięci dla sterowania. Listy stoją w danych strefy i obiegu oraz w ustawieniach domu, a limit i progi w rejestrze parametrów.

## Phases at a Glance

| Faza | Co powstaje | Główne ryzyko |
|---|---|---|
| 1. Dokumenty | Uzupełnione PRD, roadmapa, opis stosu, trzy ADR i nowy ADR 0004 | Rozjazd z decyzjami właściciela |
| 2. Reguły | Ocena czujnika, wybór źródła, reguła baterii | Pomylona granica limitu albo progu |
| 3. Listy w formularzach | Listy, czujnik nasłonecznienia, zgłoszenia o martwych pozycjach | Kształt zapisanych danych i utrata listy przy zapisie |
| 4. Ocena w cyklu | Odczyt z Home Assistant, limit, progi, historia | Największa faza, z jej wyniku skorzysta sterowanie |
| 5. Zgłoszenia | Cisza i bateria w Naprawach | Zgłoszenie, które nie znika albo miga |
| 6. Poprawki przed MR (iteracja 1) | Zgłoszenie o ciszy bez fałszywego pośpiechu i z prawdziwym tekstem, stabilny test nastawy, uzupełnione ADR, PRD i roadmapa | Dokument, który mówi co innego niż kod |

Osobny przegląd fazy plan zaleca po fazach 3 i 4.

**Prerequisites:** zakończone S-01 i S-02, działający Docker z obrazem HA 2026.12.2.
**Estimated effort:** 6 faz, każda kończy się testami i osobną zgodą na commit.

## Open Risks & Assumptions

- Po restarcie Home Assistant, ponownym połączeniu z brokerem MQTT i przeładowaniu integracji czujnika martwy czujnik uchodzi za żywy jeszcze przez limit ciszy, a jego zgłoszenie znika na ten czas.
- Wyliczona wartość wskazana jako czujnik może uruchomić blokadę; pilnuje tego administrator.
- Sprawny czujnik wydzielony z większego urządzenia, o długo stałej wartości, może odpaść po limicie ciszy.
- Odczyt baterii, który nigdy nie wróci, trzyma alarm, dopóki administrator nie wyłączy tej encji.
- Zepsuta sonda w działającym urządzeniu nie wyjdzie przez ciszę.
- Czasów stanów nie sprawdzano z prawdziwym brokerem MQTT ani z ZHA.
- Po wymianie baterii zgłoszenie znika dopiero, gdy czujnik wyśle nowy poziom.
- Założenia i skutki do akceptacji są w pełnym planie, w tabeli „Założenia do akceptacji” i pod nią.

## Success Criteria (Summary)

- Administrator ustawia listy, a regulator przełącza się na następne źródło i wraca bez jego udziału (K1, K2, K13, K14).
- Milczący czujnik i słaba bateria są widoczne w Naprawach i znikają po naprawie (K15, K17, K22).
- Źródło innego rodzaju niż czujnik nigdy nie jest podane blokadzie jako pomiar (K6).
- Bez osobnego potwierdzenia właściciela: K12, K20, K23, K24 i K25, wyprowadzone z dokumentów.
