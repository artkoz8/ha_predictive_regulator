<!-- PETLA-POPRAWEK -->
# Pętla poprawek: installation-config

- **Przegląd**: przegląd całości
- **Raport wejściowy**: `reviews/impl-review.md` Range 4aab90e..14c8b4d
- **Cel**: `main` (4aab90e, gałąź lokalna; repo nie ma zdalnego, baza sprzed zmiany)
- **Zgoda na blok zlecenia**: 2026-12-23 (odpowiedzi P12, P13 i P14 w `pytania.md`) · uwagi do poprawy: F1, F3, F6, F7, F14 · commity faz: tak, każdy po osobnej zgodzie na wiadomość
- **Iteracja**: 1 z 3
- **Krok**: 4 przegląd delty
- **Status kroku**: ukończony
- **HEAD przy zapisie**: 14c8b4dee5a5356cf8df4b0fa07e5c36e30b23a3
- **Drzewo przy zapisie**: a32e61d413f66f0969482d0b74b18ed0f20d27e5
- **Koniec**: brak uwag

## Decyzje właściciela
| Uwaga | Treść | Decyzja | Powód | Data |
|---|---|---|---|---|
| F1 | Formularz pomieszczenia bez słowa gubi usunięte urządzenie | poprawić | P12: komunikat przy liście urządzeń, ponowny zapis przechodzi | 2026-12-23 |
| F6 | „Konfiguruj” przy jednej uszkodzonej wartości podstawia domyślne także za poprawne | poprawić | P12: dobre wartości zostają, zła dostaje domyślną z komunikatem | 2026-12-23 |
| F7 | Sprzężenie nosi stare nazwy stref na liście i w Naprawach | poprawić | P13: nazwa odświeżana razem z nazwą strefy | 2026-12-23 |
| F3 | Roadmapa i plan obiecują, że model odróżnia strefę, która straciła zawór | poprawić | P14: tylko zdania, rozróżnienie ustala część o sterowaniu zaworami | 2026-12-23 |
| F14 | CLAUDE.md, reguła HA i roadmapa opisują stary model | poprawić | P14: tylko zdania | 2026-12-23 |

## Iteracje
| Iteracja | Uwagi wejściowe | Baza delty | Faza planu | Raport przeglądu planu | Po implementacji | Przegląd delty | Nowe blokujące i ważne |
|---|---|---|---|---|---|---|---|
| 1 | F1, F3, F6, F7, F14 | 18391baefaf49fb1f6762f9f9ae32995127189f9 | Phase 7: Poprawki po przeglądzie całości (iteracja 1) | `reviews/plan-review.md`, „Przegląd fazy 7” · Date 2026-12-23 · Verdict REVISE, 7 uwag LOW naniesionych na plan | a32e61d413f66f0969482d0b74b18ed0f20d27e5 | `reviews/impl-review.md` baza delty `18391bae` → drzewo `a32e61d4` | 0 |

## Zastosowane automatycznie
| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
