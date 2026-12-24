<!-- ORKIESTRATOR -->
# Orkiestrator: parameter-registry

- **Krok**: gotowe
- **Status**: ukończony
- **Wejście**: zmiana
- **Etap**: od-planu
- **Postęp**: faza 8 z 8 · poprawki: — · bramki: pominięte (repo nie ma pliku pre-push) · zostało: nic · pominięte: weryfikacja w przeglądarce (projekt nie ma pliku środowiska aplikacji); samoprzegląd (praca wprost na gałęzi docelowej main)
- **Repo**: /Users/artkoz8/Projects/HA/termostat
- **Cel**: `origin/main` (9ba99763ef962d6615c78b7cd659ffd423aa8605)
- **Drzewo przy zapisie**: 7ba6071283074039479099c2312ad8ed56efcd8f
- **HEAD przy zapisie**: e87ca5bc0ba5451535ce344ecc71bbd659e8502a
- **Drzewo przed fazą**: fa56d8bf6570b580c2aca0b218b6aceb8d257d1c
- **Opis MR zapisany**: —
- **Repo zmiany**: —
- **Cechy repo**: —

## Notatki do wznowienia

Ustalenia, których nie ma w planie ani w raportach. Odpowiedzi właściciela są w `pytania.md` (P1–P51), uwagi z przeglądów w `reviews/`.

- **Reguły uczenia, wersji z historią i przeniesienia offsetu (N3, N5, N7)** sprawdzone osobno 2026-12-24, poza raportem samoprzeglądu: 1013 testów i hassfest zielone, 35 celowych zepsuć wykrytych, 400 losowych przebiegów bez złamania reguły, dwie drobne luki w P40. Właściciel kazał je poprawić teraz: druga pętla w `petla-poprawek.md`. Po niej commit za zgodą, samoprzegląd od nowa (HEAD się zmieni) i pozycja końcowa z werdyktem push.
- **Test ręczny fazy 6** zrobiony: `evidence/manual-panel-test-phase6-2026-12-24.md`. Testowe HA przywrócone, ma kod fazy 6 w pamięci. Kopia `.dev/ha-dev/config.bak-p6-2026-12-24`.
- **Do przeglądu całości z fazy 6:** teksty zgłoszeń każą wybrać „Configure”, a polski panel pokazuje ikonę z etykietą „Konfiguruj”; pomocnik czytający nazwy z tłumaczeń formularzy i cały kod zgłoszeń stoją w `__init__.py`, który urósł o około 250 linii.
- **Test ręczny fazy 5** zrobiony: `evidence/manual-panel-test-phase5-2026-12-23.md`. Testowe HA przywrócone, ma kod fazy 5 w pamięci. Kopia `.dev/ha-dev/config.bak-p5-2026-12-23`.
- **Test ręczny fazy 4** zrobiony: `evidence/manual-panel-test-phase4-2026-12-23.md`. Testowe HA przywrócone, ma już przeniesiony offset (`minor_version` 2) i kod fazy 4 w pamięci. Kopia sprzed przeniesienia: `.dev/ha-dev/config.bak-p4-2026-12-23`.
- **Commity** są lokalne na `main`, bez push i bez tagów (repo nie ma reguły tagowania), bez atrybucji AI. Wykonawca commita dostaje wiadomość z pliku w scratchpadzie bieżącej sesji.
- **Test ręczny fazy 3** zrobiony: `evidence/manual-panel-test-phase3-2026-12-23.md`. Testowe HA ma przywróconą konfigurację; kopia `.dev/ha-dev/config.bak-p3-2026-12-23`, katalog z testu `.dev/ha-dev/config.test-p3-2026-12-23`.
- **Do przeglądu całości z fazy 5 (teksty, potwierdzone w panelu):** przy uszkodzonej wartości strefy błąd mówi „Check the value shown and submit”, a pole strefy jest puste; menu grup strefy nie podaje jej nazwy; błąd zakresu z jedną granicą stoi przy pustym polu, nie przy wypełnionym.
- **Zmiana formatu pliku rejestru w przyszłości** musi podnieść wersję główną: plik z wyższą tylko wersją drugorzędną HA przepisuje przy odczycie.
- **Do przeglądu całości** przeszły z przeglądu fazy 3 listy kontrolne: obsługa błędów i bezpieczeństwo.
- **Pytania do właściciela:** zadawać narzędziem AskUserQuestion (prośba właściciela, 2026-12-24); od skutku dla użytkownika, prostym językiem, opcje bez szczegółów technicznych. Pierwsza wersja P10 była dla niego niejasna.

## Historia

| Czas | Krok | Status | Drzewo | HEAD | Artefakt albo uwaga |
|---|---|---|---|---|---|
| 2026-12-23 09:55 | implement p2 | rozpoczęty | 9860eeb2 | 9fb907ee | Zmiana przyjęta bez pliku stanu, faza 1 zacommitowana wcześniej (9fb907e). Niezacommitowany `plan.md` to dopisany sha fazy 1. Pominięte: bramki (repo nie ma pliku pre-push), weryfikacja w przeglądarce (projekt nie ma pliku środowiska aplikacji) |
| 2026-12-23 10:12 | implement p2 | ukończony | 6635d40c | 9fb907ee | Wiersze 2.1–2.3 `[x]`, sesja powtórzyła testy obszaru: 319 zielonych. Pytanie bez odpowiedzi z raportu, nie blokuje: co robi zapis uczony, gdy bieżąca wartość już leży poza zakresem (dziś odmowa) |
| 2026-12-23 10:12 | wyzwalacze p2 | ukończony | 6635d40c | 9fb907ee | 0 trafień skryptu; nowego wzorca brak: czysty moduł reguł jak `installation.py`, kształt zapisany w ADR 0003 |
| 2026-12-23 10:12 | phase-review p2 | rozpoczęty | 6635d40c | 9fb907ee | Plan: „Przegląd fazy: zalecany” |
| 2026-12-23 11:56 | phase-review p2 | rozpoczęty | 6635d40c | 9fb907ee | Przebieg przerwany limitem użycia, bez raportu; ten sam wykonawca wznowiony, drzewo bez zmian |
| 2026-12-23 12:16 | phase-review p2 | czeka na właściciela: P1 | c4b5e0ca | 9fb907ee | `reviews/impl-review-phase-2.md`: 8 uwag klasy `kod` poprawionych, 6 do decyzji właściciela, zadawane po jednej. Sesja powtórzyła lint, typy i testy obszaru: 333 zielone. Wyzwalacze po poprawkach: 0 trafień |
| 2026-12-23 13:05 | phase-review p2 | czeka na właściciela: P2 | c4b5e0ca | 9fb907ee | P1 rozstrzygnięte: przepada tylko uszkodzona strefa, brak całej części domu albo stref to plik uszkodzony. Poprawki po zebraniu wszystkich decyzji |
| 2026-12-23 13:18 | phase-review p2 | czeka na właściciela: P3 | c4b5e0ca | 9fb907ee | P2 rozstrzygnięte: numer wersji zawsze oznacza jeden zestaw wartości (uszkodzenie tworzy nową wersję, S-11 zapisuje też wersję integracji) |
| 2026-12-23 13:20 | phase-review p2 | czeka na właściciela: P4 | c4b5e0ca | 9fb907ee | P3 rozstrzygnięte: uczenie wartości leżącej poza zakresem czeka na administratora (kod bez zmian, wyjątek do planu i ADR 0003) |
| 2026-12-23 13:21 | phase-review p2 | czeka na właściciela: P5 | c4b5e0ca | 9fb907ee | P4 rozstrzygnięte: uczenie domu nie oddala strefy od jej własnego zakresu |
| 2026-12-23 13:21 | phase-review p2 | czeka na właściciela: P6 | c4b5e0ca | 9fb907ee | P5 rozstrzygnięte: stara sprzeczność wartości nie blokuje zmiany samego zakresu |
| 2026-12-23 13:24 | phase-review p2 | rozpoczęty | c4b5e0ca | 9fb907ee | P6 rozstrzygnięte: uczona wartość domu równa domyślnej zostaje w pliku. Zlecony triage sześciu uwag z odpowiedziami P1–P6, baza delty c4b5e0ca |
| 2026-12-23 13:42 | phase-review p2 | czeka na właściciela: P7 | 8c0da3b6 | 9fb907ee | Sześć uwag poprawionych według P1–P6, przegląd delty: jedna uwaga do decyzji (F15, zakres przesuwa wartość uczoną przy starej sprzeczności). Sesja sprawdziła: lint, format, typy i cały zestaw 629 testów zielone; wyzwalacze: 0 trafień |
| 2026-12-23 14:10 | phase-review p2 | rozpoczęty | 8c0da3b6 | 9fb907ee | P7 rozstrzygnięte: przesunięcie wartości uczonej przez nowy zakres przechodzi mimo starej sprzeczności. Poprawka zlecona temu samemu wykonawcy, baza delty 8c0da3b6 |
| 2026-12-23 14:20 | phase-review p2 | ukończony | 50af9ff4 | 9fb907ee | `reviews/impl-review-phase-2.md` bez uwag `PENDING`. Sesja sprawdziła: lint, format, typy i 638 testów zielone; wyzwalacze: 0 trafień |
| 2026-12-23 14:20 | commit | czeka na właściciela: P8 | 50af9ff4 | 9fb907ee | Commit fazy 2; `tag: brak reguły tagowania w repo` |
| 2026-12-23 14:19 | commit | rozpoczęty | 50af9ff4 | 9fb907ee | Zgoda właściciela na treść i pliki (P8) |
| 2026-12-23 14:21 | commit | ukończony | 50af9ff4 | 4d24e9f2 | Commit fazy 2: 4d24e9f, lokalnie, bez push i bez tagu |
| 2026-12-23 14:21 | implement p3 | rozpoczęty | 50af9ff4 | 4d24e9f2 | Trwały zapis i cykl. Krok ręczny 3.5 zlecany osobnemu testerowi po przeglądzie fazy |
| 2026-12-23 14:36 | implement p3 | ukończony | 7e18bfae | 4d24e9f2 | Wiersze 3.1–3.4 `[x]`, 3.5 (ręczny) otwarty. Sesja sprawdziła: lint, format, typy, cały zestaw 697 testów i hassfest zielone |
| 2026-12-23 14:36 | wyzwalacze p3 | ukończony | 7e18bfae | 4d24e9f2 | 0 trafień skryptu; nowego wzorca brak: magazyn, słuchacze i osobny zegar są w planie i ADR 0003 |
| 2026-12-23 14:36 | phase-review p3 | rozpoczęty | 7e18bfae | 4d24e9f2 | Plan: „Przegląd fazy: zalecany” |
| 2026-12-23 15:01 | phase-review p3 | czeka na właściciela: P9 | 06dd9a82 | 4d24e9f2 | `reviews/impl-review-phase-3.md`: 5 uwag o testach poprawionych, 4 do decyzji właściciela, zadawane po jednej. Baza delty 7e18bfae. Sesja sprawdziła: lint, format, typy i 703 testy zielone |
| 2026-12-23 15:02 | phase-review p3 | czeka na właściciela: P10 | 06dd9a82 | 4d24e9f2 | P9 rozstrzygnięte: przeładowanie czeka na koniec zapisu, zerwane połączenie zapisu nie przerywa |
| 2026-12-23 15:04 | phase-review p3 | czeka na właściciela: P10 | 06dd9a82 | 4d24e9f2 | P10 doprecyzowane po raz pierwszy: pytanie było niejasne |
| 2026-12-23 15:05 | phase-review p3 | czeka na właściciela: P11 | 06dd9a82 | 4d24e9f2 | P10 rozstrzygnięte: uszkodzony plik zostaje na miejscu do udanego zapisu, więc ostrzeżenie wraca przy każdym starcie |
| 2026-12-23 15:06 | phase-review p3 | czeka na właściciela: P12 | 06dd9a82 | 4d24e9f2 | P11 rozstrzygnięte: ustawienie zapisuje się zawsze, błąd powiadamianej części trafia do dziennika, formularz pokazuje zapis udany |
| 2026-12-23 15:07 | phase-review p3 | rozpoczęty | 06dd9a82 | 4d24e9f2 | P12 rozstrzygnięte: pliku wgranego przy działającym HA nie obsługujemy (świadoma decyzja). Poprawki P9–P11 zlecone wykonawcy przeglądu, baza delty 7e18bfae |
| 2026-12-23 17:06 | phase-review p3 | rozpoczęty | 3e5c831f | 4d24e9f2 | Przebieg poprawek przerwany limitem użycia w trakcie edycji; ten sam wykonawca wznowiony |
| 2026-12-23 17:36 | phase-review p3 | ukończony | f001a220 | 4d24e9f2 | `reviews/impl-review-phase-3.md` bez uwag `PENDING`, P9–P12 wdrożone, przegląd delty czysty. Sesja sprawdziła: lint, format, typy, 717 testów i hassfest zielone; wyzwalacze: 0 trafień. Sesja kończy pracę na prośbę właściciela, dalej nowa sesja od „NASTĘPNY KROK” w notatkach |
| 2026-12-23 17:39 | implement p3 | rozpoczęty | f001a220 | 4d24e9f2 | Nowa sesja. Drzewo i HEAD zgodne z zapisem, kod fazy bez zmian. Zlecony tylko krok ręczny 3.5 osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase3-2026-12-23.md` |
| 2026-12-23 17:43 | implement p3 | ukończony | f001a220 | 4d24e9f2 | Krok ręczny 3.5 `[x]`, raport w `evidence/manual-panel-test-phase3-2026-12-23.md`. Plik z nowszej wersji zostawia w dzienniku ślad błędu zapisany przez HA: poza kryterium 3.5, zgodne z planem (E8) i ADR 0003 punkt 15 |
| 2026-12-23 17:43 | commit | czeka na właściciela: P13 | f001a220 | 4d24e9f2 | Commit fazy 3; `tag: brak reguły tagowania w repo` |
| 2026-12-23 17:44 | commit | rozpoczęty | f001a220 | 4d24e9f2 | Zgoda właściciela na treść i pliki (P13) |
| 2026-12-23 17:45 | commit | ukończony | f001a220 | 7de321ac | Commit fazy 3: 7de321a, lokalnie, bez push i bez tagu |
| 2026-12-23 17:45 | implement p4 | rozpoczęty | f001a220 | 7de321ac | Formularz domu i przeniesienie offsetu. Kroki ręczne 4.5–4.8 zlecane osobnemu testerowi po przeglądzie fazy |
| 2026-12-23 18:28 | implement p4 | ukończony | 13758899 | 7de321ac | Wiersze 4.1–4.4 `[x]`, 4.5–4.8 (ręczne) otwarte. Sesja sprawdziła: lint, format, typy, cały zestaw 819 testów i hassfest zielone |
| 2026-12-23 18:28 | wyzwalacze p4 | ukończony | 13758899 | 7de321ac | 0 trafień skryptu; nowego wzorca brak: menu, przeniesienie offsetu i zapis z odczytem kontrolnym są w planie |
| 2026-12-23 18:28 | phase-review p4 | rozpoczęty | 13758899 | 7de321ac | Plan: „Przegląd fazy: zalecany” |
| 2026-12-23 18:59 | phase-review p4 | czeka na właściciela: P14 | 73b2a4ff | 7de321ac | `reviews/impl-review-phase-4.md`: 6 uwag o testach poprawionych, 7 drobnych do decyzji właściciela, zadawane po jednej. Baza delty 13758899. Sesja sprawdziła: lint, format, typy, 856 testów i hassfest zielone; wyzwalacze: 0 trafień |
| 2026-12-23 20:11 | phase-review p4 | czeka na właściciela: P15 | 73b2a4ff | 7de321ac | P14 rozstrzygnięte: ostrzeżenie o uszkodzonym ustawieniu zostaje w formularzu do udanego zapisu. Poprawki po zebraniu wszystkich decyzji |
| 2026-12-23 20:22 | phase-review p4 | czeka na właściciela: P16 | 73b2a4ff | 7de321ac | P15 rozstrzygnięte: drugie błędne pole dostaje ogólny tekst, że też jest odrzucone |
| 2026-12-23 20:44 | phase-review p4 | czeka na właściciela: P17 | 73b2a4ff | 7de321ac | P16 rozstrzygnięte: po odmowie pola nieruszone przez administratora pokazują bieżące wartości |
| 2026-12-23 21:14 | phase-review p4 | czeka na właściciela: P18 | 73b2a4ff | 7de321ac | P17 rozstrzygnięte: zapis formularza może zatwierdzić uszkodzenie, którego nie pokazał (świadoma decyzja, kod bez zmian) |
| 2026-12-23 21:45 | phase-review p4 | czeka na właściciela: P19 | 73b2a4ff | 7de321ac | P18 rozstrzygnięte: nazw zapasowych uszkodzonego pliku przy pełnym dysku nie ograniczamy (świadoma decyzja, kod bez zmian) |
| 2026-12-23 21:46 | phase-review p4 | czeka na właściciela: P20 | 73b2a4ff | 7de321ac | P19 rozstrzygnięte: mylący błąd przy zakresie, który przesuwa wartość wyuczoną, poprawiamy teraz |
| 2026-12-23 21:49 | phase-review p4 | rozpoczęty | 73b2a4ff | 7de321ac | P20 rozstrzygnięte: dopisać test przeniesienia offsetu przy pliku o złej budowie i pełnym dysku. Wszystkie decyzje zebrane, poprawki P14–P16, P19 i P20 zlecone wykonawcy przeglądu, baza delty 73b2a4ff |
| 2026-12-23 22:09 | phase-review p4 | ukończony | 602d45df | 7de321ac | `reviews/impl-review-phase-4.md` bez uwag `PENDING`, P14–P20 wdrożone albo zapisane, przegląd delty zamknięty. Sesja sprawdziła: lint, format, typy, 875 testów i hassfest zielone; wyzwalacze: 0 trafień |
| 2026-12-23 22:09 | implement p4 | rozpoczęty | 602d45df | 7de321ac | Kroki ręczne 4.5–4.8 zlecone osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase4-2026-12-23.md` |
| 2026-12-23 22:30 | implement p4 | ukończony | 602d45df | 7de321ac | Kroki ręczne 4.5–4.8 `[x]`, raport w `evidence/manual-panel-test-phase4-2026-12-23.md`, sesja sprawdziła dzienniki i pliki testowego HA |
| 2026-12-23 22:30 | commit | czeka na właściciela: P21 | 602d45df | 7de321ac | Commit fazy 4; `tag: brak reguły tagowania w repo` |
| 2026-12-23 23:03 | commit | rozpoczęty | 602d45df | 7de321ac | Zgoda właściciela na treść i pliki (P21) |
| 2026-12-23 23:03 | commit | ukończony | 602d45df | 24e64fd4 | Commit fazy 4: 24e64fd, lokalnie, bez push i bez tagu |
| 2026-12-23 23:03 | implement p5 | rozpoczęty | 602d45df | 24e64fd4 | Formularz strefy. Kroki ręczne 5.5–5.7 zlecane osobnemu testerowi po implementacji |
| 2026-12-23 23:46 | implement p5 | rozpoczęty | b24ae740 | 24e64fd4 | Wiersze 5.1–5.4 `[x]`. Sesja sprawdziła: lint, format, typy, 978 testów i hassfest zielone. Kroki ręczne 5.5–5.7 zlecone osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase5-2026-12-23.md` |
| 2026-12-23 23:46 | wyzwalacze p5 | ukończony | b24ae740 | 24e64fd4 | 0 trafień skryptu; nowego wzorca brak: formularz strefy używa funkcji formularza domu |
| 2026-12-23 23:57 | implement p5 | ukończony | b24ae740 | 24e64fd4 | Kroki ręczne 5.5–5.7 `[x]`, raport w `evidence/manual-panel-test-phase5-2026-12-23.md`, sesja sprawdziła dzienniki i pliki testowego HA |
| 2026-12-23 23:57 | commit | czeka na właściciela: P22 | b24ae740 | 24e64fd4 | Commit fazy 5; `tag: brak reguły tagowania w repo` |
| 2026-12-24 00:21 | commit | rozpoczęty | b24ae740 | 24e64fd4 | Zgoda właściciela na treść i pliki (P22) |
| 2026-12-24 00:22 | commit | ukończony | b24ae740 | 99fcaadd | Commit fazy 5: 99fcaad, lokalnie, bez push i bez tagu |
| 2026-12-24 00:22 | implement p6 | rozpoczęty | b24ae740 | 99fcaadd | Zgłoszenia w Naprawach. Krok ręczny 6.4 zlecany osobnemu testerowi po implementacji |
| 2026-12-24 00:31 | implement p6 | rozpoczęty | c6871807 | 99fcaadd | Wiersze 6.1–6.3 `[x]`. Sesja sprawdziła: lint, format, typy, 1007 testów i hassfest zielone. Krok ręczny 6.4 zlecony osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase6-2026-12-24.md` |
| 2026-12-24 00:31 | wyzwalacze p6 | ukończony | c6871807 | 99fcaadd | 0 trafień skryptu; nowego wzorca brak: zgłoszenia liczone jak zgłoszenia pozycji, słuchacz jak zegar cyklu. Odczyt nazw z tłumaczeń formularzy (pomocnik w `__init__.py`) do obejrzenia w przeglądzie całości |
| 2026-12-24 00:39 | implement p6 | ukończony | c6871807 | 99fcaadd | Krok ręczny 6.4 `[x]`, raport w `evidence/manual-panel-test-phase6-2026-12-24.md`, sesja sprawdziła dzienniki i pliki testowego HA |
| 2026-12-24 00:39 | commit | czeka na właściciela: P23 | c6871807 | 99fcaadd | Commit fazy 6; `tag: brak reguły tagowania w repo` |
| 2026-12-24 07:05 | commit | rozpoczęty | c6871807 | 99fcaadd | Zgoda właściciela na treść i pliki (P23) |
| 2026-12-24 07:06 | commit | ukończony | c6871807 | 91ee002e | Commit fazy 6: 91ee002, lokalnie, bez push i bez tagu |
| 2026-12-24 07:06 | impl-review | rozpoczęty | c6871807 | 91ee002e | Pełny przegląd całego planu, zakres 9ba9976..91ee002; fazy 5 i 6 bez wcześniejszego przeglądu |
| 2026-12-24 08:26 | impl-review | czeka na właściciela: P24 | 790446e7 | 91ee002e | `reviews/impl-review.md`: 0 krytycznych, 7 ważnych, 10 drobnych; 6 poprawionych, 11 do decyzji właściciela w 6 pytaniach, zadawanych po jednym. Sesja sprawdziła: lint, format, typy, 1010 testów i hassfest zielone; wyzwalacze: 0 trafień |
| 2026-12-24 08:42 | impl-review | czeka na właściciela: P25 | 790446e7 | 91ee002e | P24 rozstrzygnięte: nowe uszkodzenie odkrywa zignorowane zgłoszenie. Poprawki po zebraniu wszystkich decyzji |
| 2026-12-24 08:44 | impl-review | czeka na właściciela: P26 | 790446e7 | 91ee002e | P25 rozstrzygnięte: poprawić pięć mylących tekstów panelu; miejsce błędu przy jednej granicy i słowo „Configure” zostają |
| 2026-12-24 08:47 | impl-review | czeka na właściciela: P27 | 790446e7 | 91ee002e | P26 rozstrzygnięte: przyjęte wyjątki dopisać do planu i ADR 0003, a sprawdzenie twardych dowiązań do roadmapy przy S-14 |
| 2026-12-24 08:50 | impl-review | czeka na właściciela: P28 | 790446e7 | 91ee002e | P27 rozstrzygnięte: pytanie o przegrzanie przez inne źródło ciepła nie blokuje uruchomienia; poprawić wpis na liście pytań otwartych roadmapy |
| 2026-12-24 08:51 | impl-review | czeka na właściciela: P29 | 790446e7 | 91ee002e | P28 rozstrzygnięte: dopisać test zmiany nastawy w chwili startu i poprawić komentarz w const.py |
| 2026-12-24 10:12 | impl-review | czeka na właściciela: P30 | 790446e7 | 91ee002e | P29 rozstrzygnięte: usunąć około 218 linii powtórzonych testów, bez trzech testów formularza strefy |
| 2026-12-24 10:43 | impl-review | czeka na właściciela: P31 | 790446e7 | 91ee002e | P30 rozstrzygnięte: przenieść oba rodzaje zgłoszeń do issues.py. Wszystkie uwagi rozstrzygnięte, pytanie o zgodę na blok zlecenia poprawek |
| 2026-12-24 10:50 | impl-review | ukończony | 790446e7 | 91ee002e | Wszystkie uwagi rozstrzygnięte (P24–P30), decyzje w `petla-poprawek.md` |
| 2026-12-24 10:50 | fix-loop | rozpoczęty | 790446e7 | 91ee002e | Zgoda na blok zlecenia (P31). Runda 1: plan poprawek zlecony wykonawcy (DM-8), baza delty 790446e7 |
| 2026-12-24 11:03 | fix-loop | rozpoczęty | 790446e7 | 91ee002e | Runda 1: plan poprawek gotowy (faza 7 w `plan.md`), bez pytań; przegląd planu zlecony świeżemu wykonawcy (DM-5) |
| 2026-12-24 11:20 | fix-loop | czeka na właściciela: P32 | 790446e7 | 91ee002e | Runda 1: `reviews/plan-review.md` REVISE, 0 krytycznych, 2 ważne, 5 drobnych; 1 poprawiona, 6 do właściciela w 3 pytaniach |
| 2026-12-24 11:24 | fix-loop | czeka na właściciela: P33 | 790446e7 | 91ee002e | P32 rozstrzygnięte: przy pliku, którego nie da się zapisać, zignorowane zgłoszenie może wracać; opisać w planie |
| 2026-12-24 11:30 | fix-loop | czeka na właściciela: P34 | 790446e7 | 91ee002e | P33 rozstrzygnięte: zaniku zasilania tuż po starcie nie zabezpieczamy; opisać w planie jako znane ograniczenie |
| 2026-12-24 11:35 | fix-loop | rozpoczęty | 790446e7 | 91ee002e | P34 rozstrzygnięte: poprawić cztery nieścisłe opisy (F3–F6 przeglądu planu). Wpisanie P32–P34 do planu zlecone wykonawcy przeglądu planu |
| 2026-12-24 11:42 | fix-loop | czeka na właściciela: P35 | 790446e7 | 91ee002e | Runda 1: P32–P34 w planie, werdykt SOUND po poprawkach; dwie nowe drobne sprawy do właściciela (F11, F12) |
| 2026-12-24 11:43 | fix-loop | czeka na właściciela: P36 | 790446e7 | 91ee002e | P35 rozstrzygnięte: zignorowane zgłoszenie może raz wrócić po usunięciu strefy |
| 2026-12-24 11:52 | fix-loop | rozpoczęty | 790446e7 | 91ee002e | P36 rozstrzygnięte: poprawić też zdanie w PRD o innym źródle ciepła. Wpisanie P35 i P36 do planu zlecone wykonawcy przeglądu planu |
| 2026-12-24 11:52 | fix-loop | rozpoczęty | 790446e7 | 91ee002e | Runda 1: przegląd planu zamknięty (12 uwag FIXED, SOUND), wdrożenie fazy 7 zlecone wykonawcy (DM-3), baza delty 790446e7 |
| 2026-12-24 12:05 | fix-loop | rozpoczęty | a8e868c1 | 91ee002e | Runda 1: faza 7 wdrożona, wiersze 7.1–7.8 `[x]`. Sesja sprawdziła: lint, format, typy, 1013 testów i hassfest zielone; wyzwalacze: 0 trafień. Przegląd delty 790446e7..a8e868c1 zlecony świeżemu wykonawcy (DM-5) |
| 2026-12-24 12:14 | fix-loop | czeka na właściciela: P37 | 78fb0f13 | 91ee002e | Runda 1: przegląd delty bez uwag blokujących i ważnych, jedna drobna do właściciela (F18, ADR 0003). Sesja sprawdziła: lint, format, typy i 1013 testów zielone. Kroki ręczne 7.9–7.13 zlecone osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase7-2026-12-24.md` |
| 2026-12-24 12:16 | fix-loop | rozpoczęty | 78fb0f13 | 91ee002e | P37 rozstrzygnięte: opisać w ADR 0003 powrót zignorowanego zgłoszenia i trzy ograniczenia. Edycja jednego dokumentu zlecona wykonawcy wdrożenia, potem przegląd tej różnicy |
| 2026-12-24 12:18 | fix-loop | ukończony | fa56d8bf | 91ee002e | Koniec: brak uwag, po rundzie 1. F18 dopisane do ADR 0003 i sprawdzone przez innego wykonawcę |
| 2026-12-24 12:18 | implement p7 | rozpoczęty | fa56d8bf | 91ee002e | Kroki ręczne 7.9–7.13 w toku u testera |
| 2026-12-24 12:23 | implement p7 | ukończony | fa56d8bf | 91ee002e | Kroki ręczne 7.9–7.13 `[x]`, raport w `evidence/manual-panel-test-phase7-2026-12-24.md`, sesja sprawdziła rejestr zgłoszeń i dzienniki z etapów |
| 2026-12-24 12:23 | commit | czeka na właściciela: P38 | fa56d8bf | 91ee002e | Commit fazy 7 i sześciu poprawek z przeglądu; `tag: brak reguły tagowania w repo` |
| 2026-12-24 12:25 | commit | rozpoczęty | fa56d8bf | 91ee002e | Zgoda właściciela na treść i pliki (P38) |
| 2026-12-24 12:25 | commit | rozpoczęty | fa56d8bf | 91ee002e | Wstrzymany przez właściciela przed wykonaniem; commita nie ma, HEAD bez zmian |
| 2026-12-24 12:28 | commit | czeka na właściciela: P39 | fa56d8bf | 91ee002e | Nowa sesja. Drzewo i HEAD zgodne z zapisem. Pytanie o commit fazy 7 zadane od nowa po wycofaniu zgody z P38 |
| 2026-12-24 12:44 | commit | rozpoczęty | fa56d8bf | 91ee002e | Zgoda właściciela na treść i pliki (P39) |
| 2026-12-24 12:45 | commit | ukończony | fa56d8bf | eab79b6a | Commit fazy 7: eab79b6, lokalnie, bez push i bez tagu |
| 2026-12-24 12:45 | pre-mr | rozpoczęty | fa56d8bf | eab79b6a | Samoprzegląd gałęzi względem origin/main (9ba9976), siedem commitów |
| 2026-12-24 12:50 | pre-mr | ukończony | fa56d8bf | eab79b6a | `reviews/pre-mr.md`: POMINIĘTY, praca wprost na gałęzi docelowej main; aktualny dla HEAD według skryptu. Reguły N3, N5 i N7 sprawdzone osobno: 0 blokujących, 0 ważnych, 2 drobne; sesja potwierdziła obie w kodzie |
| 2026-12-24 12:50 | pre-mr | czeka na właściciela: P40 | fa56d8bf | eab79b6a | Dwie drobne luki: do roadmapy albo poprawka teraz |
| 2026-12-24 13:19 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | P40 rozstrzygnięte: obie drobne luki poprawić teraz. Druga pętla, runda 1: plan poprawek zlecony wykonawcy (DM-8), baza delty fa56d8bf |
| 2026-12-24 13:28 | fix-loop | czeka na właściciela: P41 | fa56d8bf | eab79b6a | Runda 1: faza 8 w `plan.md` w toku, obie luki odtworzone w kontenerze. Dwa pytania o sposób poprawki, zadawane po jednym. Faza wychodzi poza listę rozstrzygnięć, więc po przeglądzie planu pada pytanie o jej akceptację |
| 2026-12-24 13:30 | fix-loop | czeka na właściciela: P42 | fa56d8bf | eab79b6a | P41 rozstrzygnięte: oznaczeniem ustawień jest numer wersji razem z czasem jej powstania |
| 2026-12-24 13:53 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | P42 rozstrzygnięte: w strefie wartość na granicy zapisać jako wyuczoną i zgłosić. Dokończenie planu fazy 8 zlecone temu samemu wykonawcy |
| 2026-12-24 13:57 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | Runda 1: plan fazy 8 gotowy, bez pytań; przegląd planu zlecony świeżemu wykonawcy (DM-5) |
| 2026-12-24 14:08 | fix-loop | czeka na właściciela: P43 | fa56d8bf | eab79b6a | `reviews/plan-review.md` REVISE: 0 krytycznych, 1 ważna, 7 drobnych; 1 poprawiona, 7 do właściciela w 4 pytaniach. Po nich pytanie o akceptację fazy 8 |
| 2026-12-24 14:16 | fix-loop | czeka na właściciela: P44 | fa56d8bf | eab79b6a | P43 rozstrzygnięte: cztery teksty zgłoszeń domu poprawić teraz, rada o minimalnym pulsie do roadmapy przy S-18 |
| 2026-12-24 14:18 | fix-loop | czeka na właściciela: P45 | fa56d8bf | eab79b6a | P44 rozstrzygnięte: skutek wartości strefy dla innych ustawień domu opisać w ADR 0003 i sprawdzić testem |
| 2026-12-24 14:27 | fix-loop | czeka na właściciela: P46 | fa56d8bf | eab79b6a | P45 rozstrzygnięte: zebrane dane zapisują też identyfikator pliku ustawień |
| 2026-12-24 14:30 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | P46 rozstrzygnięte: poprawić cztery opisy. Wpisanie P43–P46 do planu zlecone wykonawcy przeglądu planu; potem pytanie o akceptację fazy 8 |
| 2026-12-24 14:37 | fix-loop | czeka na właściciela: P47 | fa56d8bf | eab79b6a | P43–P46 wpisane do planu, przegląd planu SOUND po poprawkach. Pytanie o akceptację fazy 8; obejmuje też zalecenie całego zestawu testów (F13) |
| 2026-12-24 14:59 | akceptacja planu | ukończony | fa56d8bf | eab79b6a | P47: plan fazy 8 zaakceptowany razem z przebiegiem całego zestawu testów |
| 2026-12-24 14:59 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | Dopisanie całego zestawu testów do kryterium 8.3 zlecone wykonawcy przeglądu planu; potem wdrożenie fazy 8 |
| 2026-12-24 14:59 | fix-loop | rozpoczęty | fa56d8bf | eab79b6a | Runda 1: przegląd planu zamknięty (SOUND, bez otwartych uwag), wdrożenie fazy 8 zlecone wykonawcy (DM-3), baza delty fa56d8bf |
| 2026-12-24 15:09 | fix-loop | rozpoczęty | 5749ea8f | eab79b6a | Runda 1: faza 8 wdrożona, wiersze 8.1–8.6 `[x]`. Sesja sprawdziła: lint, format, typy, 1065 testów i hassfest zielone; wyzwalacze: 0 trafień. Przegląd delty fa56d8bf..5749ea8f zlecony świeżemu wykonawcy (DM-5); krok ręczny 8.7 po nim |
| 2026-12-24 15:49 | fix-loop | czeka na właściciela: P48 | 5749ea8f | eab79b6a | Runda 1: przegląd delty bez uwag blokujących i ważnych, pięć drobnych (F19–F23) w jednym pytaniu. Krok ręczny 8.7 zlecony osobnemu testerowi (DM-2), raport w `evidence/manual-panel-test-phase8-2026-12-24.md` |
| 2026-12-24 15:51 | implement p8 | ukończony | 5749ea8f | eab79b6a | Krok ręczny 8.7 `[x]`, raport w `evidence/manual-panel-test-phase8-2026-12-24.md`, testowe HA przywrócone, kopia `.dev/ha-dev/config.bak-p8-2026-12-24`. P48 nadal czeka |
| 2026-12-24 16:07 | fix-loop | rozpoczęty | 5749ea8f | eab79b6a | P48 rozstrzygnięte: wgrać porządki F19–F23. Kod, testy, ADR i roadmapa zlecone wykonawcy wdrożenia, brzmienia w `plan.md` wykonawcy planu; potem przegląd różnicy od 5749ea8f |
| 2026-12-24 16:09 | fix-loop | rozpoczęty | 7ba60712 | eab79b6a | Porządki F19–F23 wgrane, 1064 testy i hassfest zielone dla tego drzewa. Przegląd różnicy 5749ea8f..7ba60712 zlecony wykonawcy przeglądu delty |
| 2026-12-24 16:10 | fix-loop | ukończony | 7ba60712 | eab79b6a | Druga pętla zamknięta: brak uwag, po rundzie 1; przegląd porządków F19–F23 bez nowych uwag |
| 2026-12-24 16:10 | commit | czeka na właściciela: P49 | 7ba60712 | eab79b6a | Commit fazy 8, 34 pliki; `tag: brak reguły tagowania w repo` |
| 2026-12-24 16:30 | commit | rozpoczęty | 7ba60712 | eab79b6a | Zgoda właściciela na treść i pliki (P49) |
| 2026-12-24 16:31 | commit | ukończony | 7ba60712 | e87ca5bc | Commit fazy 8: e87ca5b, lokalnie, bez push i bez tagu |
| 2026-12-24 16:31 | pre-mr | rozpoczęty | 7ba60712 | e87ca5bc | Samoprzegląd od nowa dla nowego HEAD |
| 2026-12-24 16:31 | pre-mr | ukończony | 7ba60712 | e87ca5bc | `reviews/pre-mr.md`: POMINIĘTY, praca wprost na gałęzi docelowej main; aktualny dla HEAD według skryptu |
| 2026-12-24 16:31 | commit | czeka na właściciela: P50 | 7ba60712 | e87ca5bc | Końcowe dokumenty zmiany, 4 pliki |
| 2026-12-24 16:32 | commit | ukończony | 7ba60712 | e87ca5bc | Zgoda P50. Ten wpis wchodzi do końcowego commita dokumentów |
| 2026-12-24 16:32 | gotowe | ukończony | 7ba60712 | e87ca5bc | Werdykt push TAK (P51). Push wykonuje właściciel, potem `/10x:11x-archive parameter-registry` |
