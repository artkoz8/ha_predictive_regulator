<!-- ORKIESTRATOR -->
# Orkiestrator: parameter-registry

- **Krok**: commit
- **Status**: rozpoczęty
- **Wejście**: zmiana
- **Etap**: od-planu
- **Postęp**: faza 6 z 6 · poprawki: — · bramki: pominięte (repo nie ma pliku pre-push) · zostało: commit p6, impl-review, pre-mr, gotowe · pominięte: weryfikacja w przeglądarce (projekt nie ma pliku środowiska aplikacji)
- **Repo**: /Users/artkoz8/Projects/HA/termostat
- **Cel**: `origin/main` (9ba99763ef962d6615c78b7cd659ffd423aa8605)
- **Drzewo przy zapisie**: c6871807d3ca33001ba207067abd67000731f982
- **HEAD przy zapisie**: 99fcaaddd3f2e08e118c4c5e7b0bd7010da56a2b
- **Drzewo przed fazą**: b24ae7406aa636d159a2b09a1ea949040857c320
- **Opis MR zapisany**: —
- **Repo zmiany**: —
- **Cechy repo**: —

## Notatki do wznowienia

Ustalenia, których nie ma w planie ani w raportach. Odpowiedzi właściciela są w `pytania.md` (P1–P23), uwagi z przeglądów w `reviews/`.

- **NASTĘPNY KROK: commit fazy 6 po odpowiedzi na P23**, wiadomość i pliki stoją w P23. Po „tak” zlecić commit wykonawcy (`faza.py zamknij --faza 6 …`), potem przegląd całości (impl-review), a po nim samoprzegląd (pre-mr).
- **Test ręczny fazy 6** zrobiony: `evidence/manual-panel-test-phase6-2026-12-24.md`. Testowe HA przywrócone, ma kod fazy 6 w pamięci. Kopia `.dev/ha-dev/config.bak-p6-2026-12-24`.
- **Do przeglądu całości z fazy 6:** teksty zgłoszeń każą wybrać „Configure”, a polski panel pokazuje ikonę z etykietą „Konfiguruj”; pomocnik czytający nazwy z tłumaczeń formularzy i cały kod zgłoszeń stoją w `__init__.py`, który urósł o około 250 linii.
- **Test ręczny fazy 5** zrobiony: `evidence/manual-panel-test-phase5-2026-12-23.md`. Testowe HA przywrócone, ma kod fazy 5 w pamięci. Kopia `.dev/ha-dev/config.bak-p5-2026-12-23`.
- **Test ręczny fazy 4** zrobiony: `evidence/manual-panel-test-phase4-2026-12-23.md`. Testowe HA przywrócone, ma już przeniesiony offset (`minor_version` 2) i kod fazy 4 w pamięci. Kopia sprzed przeniesienia: `.dev/ha-dev/config.bak-p4-2026-12-23`.
- **Commity** są lokalne na `main`, bez push i bez tagów (repo nie ma reguły tagowania), bez atrybucji AI. Wykonawca commita dostaje wiadomość z pliku w scratchpadzie bieżącej sesji.
- **Test ręczny fazy 3** zrobiony: `evidence/manual-panel-test-phase3-2026-12-23.md`. Testowe HA ma przywróconą konfigurację; kopia `.dev/ha-dev/config.bak-p3-2026-12-23`, katalog z testu `.dev/ha-dev/config.test-p3-2026-12-23`.
- **Do przeglądu całości z fazy 5 (teksty, potwierdzone w panelu):** przy uszkodzonej wartości strefy błąd mówi „Check the value shown and submit”, a pole strefy jest puste; menu grup strefy nie podaje jej nazwy; błąd zakresu z jedną granicą stoi przy pustym polu, nie przy wypełnionym.
- **Zmiana formatu pliku rejestru w przyszłości** musi podnieść wersję główną: plik z wyższą tylko wersją drugorzędną HA przepisuje przy odczycie.
- **Do przeglądu całości** przeszły z przeglądu fazy 3 listy kontrolne: obsługa błędów i bezpieczeństwo.
- **Pytania do właściciela:** od skutku dla użytkownika, prostym językiem, opcje bez szczegółów technicznych. Pierwsza wersja P10 była dla niego niejasna.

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
