<!-- PETLA-POPRAWEK -->
# Pętla poprawek: parameter-registry

- **Przegląd**: przegląd całości
- **Raport wejściowy**: `reviews/impl-review.md` Range 9ba9976..91ee002
- **Cel**: `origin/main` (9ba99763ef962d6615c78b7cd659ffd423aa8605)
- **Zgoda na blok zlecenia**: 2026-12-24 · uwagi do poprawy: F1, F5, F6, F7, F11, F12, F13, F14, F15, F16, F17 · commity faz: tak
- **Iteracja**: 1 z 3
- **Krok**: po pętli: bramki
- **Status kroku**: ukończony
- **HEAD przy zapisie**: 91ee002eb9076d5d064412d364c528191a6db288
- **Drzewo przy zapisie**: fa56d8bf6570b580c2aca0b218b6aceb8d257d1c
- **Koniec**: brak uwag

## Decyzje właściciela
| Uwaga | Treść | Decyzja | Powód | Data |
|---|---|---|---|---|
| F1 | Zignorowane zgłoszenie o uszkodzonych ustawieniach ukrywa późniejsze, nowe uszkodzenie | poprawić | P24: „Odkryć zgłoszenie”; nowe uszkodzenie kasuje „Ignoruj”, stare zignorowane nie wraca przy każdym restarcie | 2026-12-24 |
| F13 | Teksty o uszkodzonych ustawieniach mówią nieprawdę w dwóch przypadkach | poprawić | P25: „Poprawić teksty” | 2026-12-24 |
| F14 | Zgłoszenie o granicy każe rozszerzyć zakres, którego formularz nie pozwoli rozszerzyć | poprawić | P25: „Poprawić teksty” | 2026-12-24 |
| F15 | Zgłoszenie „poza zakresem” dla strefy mówi, że regulator nie dostraja wartości | poprawić | P25: „Poprawić teksty” | 2026-12-24 |
| F16 | Menu grup strefy nie podaje jej nazwy | poprawić | P25: „Poprawić teksty”; miejsce błędu przy jednej granicy zakresu i słowo „Configure” zostają bez zmian | 2026-12-24 |
| F6 | Kryteria planu są ostrzejsze niż zachowanie, które właściciel przyjął | poprawić | P26: „Dopisać wyjątki” do kryteriów E4, E6, E7, E8 | 2026-12-24 |
| F12 (ADR) | ADR 0003 pomija cztery przyjęte zachowania i nie oznacza punktów rozstrzygniętych przez właściciela | poprawić | P26: „Dopisać wyjątki”; w roadmapie przy S-14 sprawdzenie twardych dowiązań na docelowym sprzęcie | 2026-12-24 |
| F12 (roadmapa) | Roadmapa przeczy sobie, czy pytanie o przegrzanie przez inne źródło ciepła blokuje S-14 | poprawić | P27: „Nie blokuje”; przy S-14 zostaje „Block: no”, a wpis nr 24 na liście pytań otwartych przestaje mówić „do rozstrzygnięcia przed S-14” | 2026-12-24 |
| F5 | Żaden test nie pilnuje, że start czyta konfigurację po ostatnim oczekiwaniu | poprawić | P28: „Dopisać test”; gotowa łatka w scratchpadzie sesji, `prop.patch` | 2026-12-24 |
| F11 | Nieścisły komentarz w `const.py:165`; test usunięcia wpisu i nieużywana jednostka zostają bez zmian | poprawić | P28: komentarz poprawiany razem z testem | 2026-12-24 |
| F7 | Testy są ponad 2,5 raza większe niż kod, a część powtarza inne | poprawić | P29: „Usunąć powtórzenia”; lista w `reviews/impl-review.md`, „Powtórzone testy”, bez pozycji z gwiazdką | 2026-12-24 |
| F17 | Kod zgłoszeń zajmuje prawie połowę pliku startu integracji | poprawić | P30: „Przenieść zgłoszenia”; oba rodzaje do `issues.py`, bez zmiany działania | 2026-12-24 |
| plan F1 | Gdy pliku ustawień nie da się zapisać, zignorowane zgłoszenie wraca po każdym restarcie | odpowiedź na pytanie agenta | P32: „Może wracać”; mechanizm bez zmian, wyjątek opisany w kroku 3 fazy 7 | 2026-12-24 |
| plan F2 | Zanik zasilania tuż po starcie może zostawić nowe uszkodzenie ukryte | świadoma decyzja | P33: „Nie zabezpieczać”; znane ograniczenie opisane w kroku 3 fazy 7 | 2026-12-24 |
| plan F3, F4, F5, F6 | Dwa nieścisłe zdania planowane do ADR, brak brzmienia tekstu dla strefy, tabele planu bez zachowań z fazy 7 | odpowiedź na pytanie agenta | P34: „Poprawić opisy” według brzmień z `reviews/plan-review.md` | 2026-12-24 |
| plan F11 | Uszkodzona wartość usuniętej strefy raz odkrywa zignorowane zgłoszenie | świadoma decyzja | P35: „Może wrócić raz”; kod bez zmian, znane ograniczenie w kroku 3 fazy 7 | 2026-12-24 |
| plan F12 | PRD mówi o rozstrzygnięciu „przed uruchomieniem”, choć pytanie go nie blokuje | poprawić | P36: „Poprawić PRD”; rozszerzenie listy o `context/foundation/prd.md:286` | 2026-12-24 |
| F18 | ADR 0003 nie mówi, że nowe uszkodzenie znów pokazuje zignorowane zgłoszenie | poprawić (w sesji, bez pętli) | P37: „Dopisać do ADR”; jeden dokument, edycję robi wykonawca, przegląd delty osobny | 2026-12-24 |

## Iteracje
| Iteracja | Uwagi wejściowe | Baza delty | Faza planu | Raport przeglądu planu | Po implementacji | Przegląd delty | Nowe blokujące i ważne |
|---|---|---|---|---|---|---|---|
| 1 | F1, F5, F6, F7, F11, F12, F13, F14, F15, F16, F17 | 790446e745aeeee5a3097c05bbecf9c473c471c8 (niezacommitowane poprawki z przeglądu na SHA 91ee002eb9076d5d064412d364c528191a6db288) | Phase 7: Poprawki przed MR (iteracja 1) | `reviews/plan-review.md` · Date 2026-12-24 · Verdict REVISE → SOUND | a8e868c1ef124f1436891faebb50dd8afcaf1c03 (po samym przeniesieniu: 7d4261317b64232cef4eea4a1bd6f461ff993f9a) | `reviews/impl-review.md` baza delty `790446e7` → drzewo `78fb0f13` | 0 |

## Zastosowane automatycznie

Sześć uwag klasy `kod` (F2, F3, F4, F8, F9, F10) wgrał wykonawca przeglądu przed pętlą; opis w `reviews/impl-review.md`, „Zastosowane automatycznie”.

Bramki po pętli: pominięte (repo nie ma pliku pre-push).
