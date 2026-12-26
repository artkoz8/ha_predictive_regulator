<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Podmienialne źródła wejść

- **Plan**: context/changes/input-sources/plan.md
- **Scope**: Phase 6 of 6
- **Range**: c00d83f2799eb529e4ef7fec9ddffac82df436c0..f647714c635b4a7a2321e21cb20e976337c98bdc
- **Date**: 2026-12-26
- **Verdict**: APPROVED
- **Findings**: 0 critical 0 warnings 0 observations
- **Przebiegi**: zgodność z planem, poprawnosc, testy, reguly, bledy i niezmiennik N17: wszystkie w sesji świeżego recenzenta, który nie pisał poprawek, bez agentów pomocniczych (mała różnica, w większości przejrzana już w przeglądzie delty)
- **Przeniesione do przeglądu całości**: —
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), CLAUDE.local.md (repo, nieśledzona), docs/adr/0004 (repo, śledzona), docs/adr/0002 (repo, śledzona, tylko zmieniony punkt), /Users/artkoz8/Projects/HA/CLAUDE.md, /Users/artkoz8/.claude/CLAUDE.md i /Users/artkoz8/.claude/rules/testy.md (poza repo)
- **Zasady fazy niesprawdzone**: —
- słabe testy: niesprawdzone (skryptu wzorców nie uruchomiono)

`R/` oznacza `custom_components/predictive_regulator/`. Numery linii dotyczą commita f647714.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | PASS |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

## Co przejęto z wcześniejszego przeglądu

Regułę ciszy, jej testy, test nieudanego startu, tekst zgłoszenia i zdania w dokumentach obejrzał przegląd delty w `reviews/impl-review.md` („Przegląd delty (iteracja 1)”, drzewo 0f08727d18f7e062f56bd4e5841c40b159a1cf7d). Jego mutacji i prób nie powtarzano.

Kod w commicie f647714 jest tym samym kodem z jednym wyjątkiem. Identyfikator drzewa bez `context/` to 344f14b0b77f40d671a2399bed3432010c219009, a porównanie z 0f08727d wskazuje tylko `tests/test_services.py`. To poprawki uwag F15 i F16, wprowadzone po przeglądzie delty. Porównanie pomija `context/`, więc zdania w PRD i roadmapie przeczytano w różnicy commita. Commit 284ff76 po fazie 6 zmienia tylko `context/`.

## Co sprawdzono teraz

**Zgodność z planem.** Wszystkie dziewięć punktów fazy 6 jest w commicie. Brzmienia z punktów 5–9 porównano z różnicą commita i są takie same. Poza planem fazy w kodzie i testach są tylko cztery poprawki przeglądu całości (F2, F3, F5, F6), które plan wymienia jako już naniesione, oraz F15 i F16 z decyzji P34. Zakres zgadza się z P30 i P35.

**Opisy w `R/config_flow.py`.** Zmieniły się tylko komentarze i opisy. Zgadzają się z działaniem: zapamiętywana jest lista zapisana (`:439`), pole wraca bez zmian, gdy ma te same oferowane czujniki w tej samej kolejności (`:450`), a po odmowie zmienione pole trzyma wpis administratora (`:460`).

**Komunikaty w `R/source_history.py`.** Trzy błędy podają rodzaj wartości zamiast treści (`:120`, `:126`, `:132`), a treść zostaje w odłożonej kopii. Po przywróceniu starych komunikatów na kopii padły dokładnie trzy przypadki nowego testu (`tests/test_source_history.py:589`), a 46 pozostałych przeszło.

**Test nastawy, F15.** Akcja zmieniona na kopii tak, żeby czekała na koniec przeładowania, daje czerwony test po 10,02 s (`TimeoutError`). Test już nie zawisa.

**Test nastawy, F16.** Z celowo błędną asercją w trakcie wstrzymanego startu 40 przebiegów na 40, po osiem naraz, dało jeden właściwy błąd. Mylącego błędu o pozostawionym zegarze nie było ani razu. Komentarz przy sprzątaniu zgadza się z działaniem.

## Kryteria sukcesu

| Kryterium | Wynik |
|---|---|
| 6.1 lint, format, typy, testy | uruchomione na drzewie 344f14b0: lint i format zielone (31 plików), mypy bez błędów (31 plików), 1517 testów zielonych |
| 6.2 hassfest | uruchomione na drzewie 344f14b0: 0 błędnych integracji |
| 6.3 test nastawy 100 razy przy ośmiu przebiegach naraz | uruchomione na drzewie 344f14b0: 100 na 100, kod 0. Zapisany wcześniej wynik dotyczył wersji testu sprzed F15 i F16, więc przebieg powtórzono |
| 6.4 testy padają na wersji sprzed poprawki | przejęte z przeglądu delty: stara reguła wywraca 6 testów, stary tekst 1 |
| 6.5 test nieudanego startu pada przy usuwaniu zgłoszeń | przejęte z przeglądu delty |
| 6.6 brzmienia dokumentów i brak odwołań poza repo | porównane w różnicy commita; wyszukanie odwołań w ADR 0002, ADR 0004 i PRD: brak trafień, zmieniony wiersz roadmapy przeczytany |
| 6.7 krok ręczny w panelu | odhaczony, dowód: `evidence/manual-panel-test-phase6-2026-12-26.md`. Kroku nie powtarzano |

## Findings

Brak uwag.

## Czego nie sprawdzono

- Panelu testowego HA: wynik kroku 6.7 przyjęto z raportu testera.
- Zdań ADR 0004 o powrocie do starszej wersji: przyjęto z przeglądu delty, bez uruchamiania starszego kodu.
- Mutacji reguły ciszy i testu nieudanego startu: przyjęto z przeglądu delty, bo te pliki się od niego nie zmieniły.

## Świadome decyzje

Decyzje P26–P35 z `pytania.md` obowiązują, a ten przegląd nie znalazł nowego faktu przeciw żadnej z nich. Warunki ważności wcześniejszych decyzji:

- **Dwa nadmiarowe parametry przy sprawdzaniu ról zostają (faza 3, F12)** · confirmed: commit zmienia w `R/config_flow.py` tylko opisy
- **Dwie kopie pomocnika testów, który wstrzymuje zapis (faza 4, F8)** · confirmed: commit nie dodaje trzeciej kopii; test nastawy wstrzymuje start wpisu, nie zapis
- **Cofnięcie zegara systemu wydłuża odliczanie czasu bez liczby (przegląd całości, F13)** · confirmed w części widocznej w kodzie: źródła czasu i kod odliczania (`R/inputs.py:194-205`) nie zmieniły się w tym commicie. To, czy zegar serwera bywa cofany, zależy od środowiska i nie wynika z kodu; to ryzyko właściciel przyjął wprost w P29 i P33, więc nie jest tu uwagą
- **Usunięcie wpisu po nieudanym starcie nie czeka na zapis historii (przegląd całości, F14)** · confirmed: commit nie zmienia `R/__init__.py`, więc nie dochodzi nowe miejsce, w którym start może się nie udać

## Pokrycie reguł mapy

Kolumna „Faza” mapy nie przypisuje fazie 6 żadnej reguły. Plan fazy 6 rozszerza jednak regułę N17 o nową klasę danych, dlatego jest tu jej wiersz.

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N17 | faza 6 | f647714c635b4a7a2321e21cb20e976337c98bdc | `custom_components/predictive_regulator/inputs.py:228`, `custom_components/predictive_regulator/input_monitor.py:145`, `custom_components/predictive_regulator/issues.py:428`; `tests/test_inputs.py:333` test_issue_appears_when_the_sensor_is_silent_over_the_limit; `tests/test_inputs.py:368` test_silence_of_the_device_does_not_count_without_a_number (milcząca inna encja, brak liczby i liczba niemożliwa); `tests/test_input_cycle.py:630` test_time_without_a_number_starts_at_the_first_evaluation_that_finds_it; `tests/test_sensor_issues.py:293` test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number („niedostępny” i „nieznany”) |

## Pokrycie kryteriów

| Kryterium | Przegląd | SHA sprawdzenia | Test | Przypadki brzegowe |
|---|---|---|---|---|
| K22 | faza 6 | f647714c635b4a7a2321e21cb20e976337c98bdc | `tests/test_inputs.py:368` test_silence_of_the_device_does_not_count_without_a_number; `tests/test_sensor_issues.py:293` test_long_silent_battery_does_not_hasten_the_issue_of_a_sensor_without_number; `tests/test_package.py:510` test_issue_of_a_silent_sensor_claims_no_time_of_the_silence; pozycja ręczna 6.7 | klasy danych N17 (wiersz N17 w „Pokrycie reguł mapy”) |
