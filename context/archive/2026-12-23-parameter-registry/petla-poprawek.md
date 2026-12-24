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

<!-- PETLA-POPRAWEK -->
# Pętla poprawek: parameter-registry

- **Przegląd**: przegląd całości
- **Raport wejściowy**: `reviews/impl-review.md` Range 9ba9976..91ee002; uzupełnienie o reguły N3, N5 i N7 na commicie eab79b6 (uwagi w tabeli niżej)
- **Cel**: `origin/main` (9ba99763ef962d6615c78b7cd659ffd423aa8605)
- **Zgoda na blok zlecenia**: 2026-12-24 (P40: „Popraw teraz”) · uwagi do poprawy: G1, G2 · commity faz: tak
- **Iteracja**: 1 z 3
- **Krok**: po pętli: bramki
- **Status kroku**: ukończony
- **HEAD przy zapisie**: eab79b6ada05569dfa1264b23e237519f9675843
- **Drzewo przy zapisie**: 7ba6071283074039479099c2312ad8ed56efcd8f
- **Koniec**: brak uwag

## Decyzje właściciela
| Uwaga | Treść | Decyzja | Powód | Data |
|---|---|---|---|---|
| G1 | Uczenie, które od początku chce zejść poniżej dolnej granicy zakresu, nie daje zgłoszenia w Naprawach: wartość domyślna leży już na granicy, więc nic się nie zapisuje (`registry.py:885-886`, `change_learned`). Dotyczy długości ochrony masy (20 przy zakresie 20–30) i progu weta (0 przy 0–0,5). Gdy wartość najpierw wzrośnie i wróci do 20, zgłoszenie jest. Odtworzone w kontenerze | poprawić | P40: „Popraw teraz”; sposób poprawki nierozstrzygnięty | 2026-12-24 |
| G2 | Po nieudanym zapisie pliku i restarcie następna zmiana dostaje numer wersji użyty już przed restartem, przy innych ustawieniach (`registry.py:634`, `parameter_store.py:199-281`; Store tylko loguje błąd zapisu). Wektory zapisujące numer wersji (S-11) byłyby niejednoznaczne. Wniosek z odczytu kodu, nieodtworzony | poprawić | P40: „Popraw teraz”; sposób poprawki nierozstrzygnięty; samo zniknięcie zmiany po awarii dysku zostaje przyjęte w „What We're NOT Doing” | 2026-12-24 |
| G2, sposób | Jak odróżnić dwa zestawy ustawień po nieudanym zapisie i restarcie | odpowiedź na pytanie agenta | P41: „Numer z czasem”; rejestr podaje numer i czas powstania wersji, zbieranie danych (S-11) zapisuje oba; zasada „jeden numer, jeden zestaw” (P2) zmienia się na „numer z czasem, jeden zestaw” | 2026-12-24 |
| G1, strefa | Strefa bez własnej wartości, której uczenie od początku opiera się o granicę zakresu | odpowiedź na pytanie agenta | P42: „Zapisz i zgłoś”; wartość zapisuje się jako własna, wyuczona wartość strefy, zgłoszenie trwa po restarcie; strefa przestaje iść za domem, dopóki administrator nie wyczyści pola | 2026-12-24 |
| plan fazy 8, F1 | Zgłoszenie dla domu mówi, że regulator dostroił wartość, która się nie ruszyła; rada o zakresie pomija minimalny puls | poprawić | P43: „Popraw teksty teraz”; cztery teksty domu na wzór tekstów stref, rada o minimalnym pulsie do roadmapy przy S-18; rozszerzenie listy | 2026-12-24 |
| plan fazy 8, F2 | Zapisana wartość strefy może zablokować zmianę innego ustawienia domu | poprawić | P44: „Opisz w ADR”; skutek przyjęty, jedno zdanie w „Konsekwencjach” ADR 0003 i jeden test | 2026-12-24 |
| plan fazy 8, F3 | Identyfikator pliku ustawień w oznaczeniu wersji | odpowiedź na pytanie agenta | P45: „Zapisuj identyfikator”; zebrane dane zapisują numer, czas i identyfikator pliku, dopisek w tabeli założeń | 2026-12-24 |
| plan fazy 8, F4–F7 | Cztery opisy w planie niezgodne z działaniem kodu | odpowiedź na pytanie agenta | P46: „Popraw opisy” według brzmień z `reviews/plan-review.md` | 2026-12-24 |
| plan fazy 8, F13 i akceptacja | Akceptacja fazy 8 razem z przebiegiem całego zestawu testów na końcu | odpowiedź na pytanie agenta | P47: „Akceptuję plan”; kryterium 8.3 obejmuje cały zestaw testów | 2026-12-24 |
| F19, F20, F21, F22, F23 | Trzy nieścisłe opisy, zakres z jedną wartością, powtórzone testy | poprawić (w sesji, bez pętli) | P48: „Wgraj porządki”; bez zmiany działania: opisy według brzmień z przeglądu delty, F22 tylko wpis w roadmapie przy S-18, F23 usunięcie powtórek; edycję robi wykonawca, przegląd delty osobny, baza 5749ea8f | 2026-12-24 |

## Iteracje
| Iteracja | Uwagi wejściowe | Baza delty | Faza planu | Raport przeglądu planu | Po implementacji | Przegląd delty | Nowe blokujące i ważne |
|---|---|---|---|---|---|---|---|
| 1 | G1, G2 | fa56d8bf6570b580c2aca0b218b6aceb8d257d1c (+ SHA eab79b6ada05569dfa1264b23e237519f9675843) | Phase 8: Poprawki przed MR (iteracja 1) | `reviews/plan-review.md` · Date 2026-12-24 · Verdict REVISE → SOUND | 5749ea8f7761120af87a55df68da8a647bbab00a | `reviews/impl-review.md` baza delty `fa56d8bf` → drzewo `5749ea8f` | 0 |

## Zastosowane automatycznie
| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|

Porządki F19–F23 (bez pętli): drzewo `5749ea8f` → `7ba60712`, przegląd różnicy bez uwag (`reviews/impl-review.md`).

Bramki po pętli: pominięte (repo nie ma pliku pre-push).
