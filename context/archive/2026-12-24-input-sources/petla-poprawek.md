<!-- PETLA-POPRAWEK -->
# Pętla poprawek: input-sources

- **Przegląd**: przegląd całości
- **Raport wejściowy**: `reviews/impl-review.md` Range 5bf7d7c..c00d83f
- **Cel**: `origin/main` (5bf7d7c700466aae87717c4d171b493da0e5ef7f)
- **Zgoda na blok zlecenia**: 2026-12-26 (P30) · uwagi do poprawy: F1, F4, F7, F8, F9, F10, F11, F12 · commity faz: tak
- **Iteracja**: 1 z 3
- **Krok**: po pętli: bramki
- **Status kroku**: ukończony
- **HEAD przy zapisie**: c00d83f2799eb529e4ef7fec9ddffac82df436c0
- **Drzewo przy zapisie**: 344f14b0b77f40d671a2399bed3432010c219009
- **Koniec**: brak uwag

## Decyzje właściciela
| Uwaga | Treść | Decyzja | Powód | Data |
|---|---|---|---|---|
| F1 | Zgłoszenie o milczącym czujniku pojawia się od razu, gdy jego encja jest niedostępna, a inna encja urządzenia dawno się nie odzywała | poprawić | P26: „Liczyć czas od braku liczby”; gdy czujnik nie ma liczby, liczy się tylko czas bez liczby | 2026-12-26 |
| F4 | Test dwóch zmian nastawy pod rząd pada czasem na obciążonym komputerze | poprawić | P27: „Tylko test nastawy”; jawna odmowa w trakcie przeładowania, po nim wygrywa ostatnia nastawa, akcja bez zmian | 2026-12-26 |
| F7 | ADR 0004 nie mówi, że po nieudanym starcie zgłoszenia czujników zostają do udanego startu i pierwszego cyklu | poprawić | P28: „Uzupełnić wszystkie pięć”; zdanie w ADR 0004 i jeden test, kod bez zmian | 2026-12-26 |
| F8 | ADR 0004 nie mówi, że powrót do starszej wersji gubi limit ciszy i progi jakości, a plik historii zostaje po usunięciu wpisu w starszej wersji | poprawić | P28: „Uzupełnić wszystkie pięć” | 2026-12-26 |
| F9 | Żaden ADR nie mówi, że martwa pozycja listy nie wyklucza strefy ani obiegu i która rola czujnika wygrywa | poprawić | P28: „Uzupełnić wszystkie pięć”; ADR 0002 pkt 6 i ADR 0004 pkt 10 | 2026-12-26 |
| F10 | PRD FR-038 podaje jeden z trzech warunków zniknięcia alarmu baterii | poprawić | P28: „Uzupełnić wszystkie pięć” | 2026-12-26 |
| F11 | Roadmapa zleca S-06 wykrywanie czujnika bez stanu, które już działa | poprawić | P28: „Uzupełnić wszystkie pięć”; dla S-06 zostaje zachowanie strefy | 2026-12-26 |
| F12 | Po wydłużeniu limitu trwające zgłoszenie o ciszy podaje nieprawdziwy czas | poprawić | P29: „Tylko tekst zgłoszenia”; tekst mówi, że czujnik nie daje poprawnego odczytu, i osobno podaje obecny limit | 2026-12-26 |
| F13 | Cofnięcie zegara systemu opóźnia zgłoszenie o ciszy | świadoma decyzja | P29: przyjęte ryzyko | 2026-12-26 |
| F14 | Usunięcie wpisu po nieudanym starcie przy dysku wolniejszym niż 10 s może zostawić plik z pustą historią | świadoma decyzja | P29: przyjęte ryzyko | 2026-12-26 |
| plan F1 | Żaden dokument nie mówi, że czujnik milczący krócej niż limit, który potem stał się niedostępny, dostaje zgłoszenie do jednego limitu później | odpowiedź na pytanie agenta | P31: „Punkt w ADR 0004”; brzmienie z `reviews/plan-review.md`, PRD bez zmian, poprawione zdanie planu | 2026-12-26 |
| plan F2 | Nowe zdanie roadmapy przy S-06 mówi nieprawdę o encji ukrytej, która ma w Home Assistant zwykły stan | odpowiedź na pytanie agenta | P32: „Pisać o encji bez stanu”; brzmienie z `reviews/plan-review.md`; te same słowa w ADR 0002 i przy S-05 zostają, bo są poza listą | 2026-12-26 |
| plan F3 | Plan niedokładnie opisuje dwa przyjęte ryzyka: cofnięty zegar i pozostawiony plik historii | odpowiedź na pytanie agenta | P33: „Poprawić opisy ryzyk”; brzmienia z `reviews/plan-review.md`, ryzyko nadal przyjęte, kod bez zmian | 2026-12-26 |
| F15, F16 | Test zmiany nastawy w trakcie przeładowania może zawisnąć zamiast paść, a komentarz przy sprzątaniu mówi nieprawdę | poprawić (w sesji, bez pętli) | P34: „Poprawić test teraz”; edycję robi wykonawca, przegląd osobny | 2026-12-26 |

## Iteracje
| Iteracja | Uwagi wejściowe | Baza delty | Faza planu | Raport przeglądu planu | Po implementacji | Przegląd delty | Nowe blokujące i ważne |
|---|---|---|---|---|---|---|---|
| 1 | F1, F4, F7, F8, F9, F10, F11, F12 | 163b1d91cecbbb7906bcfb4832b74596a61863ad (niezacommitowane poprawki z przeglądu na SHA c00d83f2799eb529e4ef7fec9ddffac82df436c0) | Phase 6: Poprawki przed MR (iteracja 1) | `reviews/plan-review.md` · Date 2026-12-26 · Verdict REVISE → SOUND | 0f08727d18f7e062f56bd4e5841c40b159a1cf7d | `reviews/impl-review.md` baza delty `163b1d91` → drzewo `0f08727d` | 0 |

## Zastosowane automatycznie

Cztery uwagi klasy `kod` (F2, F3, F5, F6) wgrał wykonawca przeglądu przed pętlą; opis w `reviews/impl-review.md`, „Zastosowane automatycznie”.

Bramki po pętli: pominięte (repo nie ma pliku pre-push).
