# Frame Brief: S-01 installation-config — opis instalacji konfiguracją

> Framing step before /10x-plan. This document captures what is *actually*
> at issue, separated from what was initially assumed.

## Reported Observation

Roadmapa każe w S-01 dać administratorowi opis instalacji wyłącznie konfiguracją: pomieszczenia, strefy, kondygnacje, łączenie pomieszczeń, sąsiedztwo stref, zawory ze znaczeniem stanu „otwarty”, czujniki, główna nastawa i offset strefy z ograniczonego zakresu (PRD FR-001…FR-004). Research (`research.md`) znalazł 12 luk: wymagania nazywają byty, ale nie definiują relacji między nimi, a część pozycji jest sprzeczna z innymi kawałkami roadmapy.

## Initial Framing (preserved)

- **User's stated cause or approach**: S-01 jest gotowy do planu jako jeden kawałek (status `ready`, „Unknowns: —”); zadanie to formularze konfiguracji HA (wpis i podwpisy) dla dziesięciu pozycji.
- **User's proposed direction**: `/10x-plan installation-config` od razu, jedna zmiana na całe FR-001…FR-004.
- **Pre-dispatch narrowing**: właściciel wskazał jako główny niepokój brak modelu domeny (nie wiadomo, jak pomieszczenie, strefa i kondygnacja łączą się ze sobą ani co znaczą „łączenie pomieszczeń” i „sąsiedztwo stref”), przed zakresem S-01 i ryzykiem po stronie HA.

## Dimension Map

1. **Dokumenty wymagań i decyzji** — relacji nikt nie zdefiniował; luka prawdziwa, rozstrzyga właściciel.  ← założenie researchu
2. **Historia projektu** (briefy PM, wyniki architektury, notatki PM) — model mógł być ustalony tam, gdzie research nie czytał.
3. **Odbiorcy konfiguracji** (S-02…S-18, FR-005…FR-036) — wystarczający model wynika z tego, co późniejsze kawałki czytają; część pozycji nie ma odbiorcy w pierwszej wersji.
4. **Mapa instalacji i rejestry HA** — instalacja albo obszary i kondygnacje HA już wyznaczają znaczenie pojęć.

## Hypothesis Investigation

| Hypothesis | Evidence | Verdict |
| --- | --- | --- |
| 1. Relacje niezdefiniowane w dokumentach | PRD:99-102 nazywa byty bez relacji; wcześniejszy brief konfiguracji instalacji mówi tylko, że pomieszczenia można łączyć, a sąsiedztwo jest konfiguracją; offset „pokoju” w specyfikacji §3 (`opis_wymagan_funkcjonalnych.md:25`) i tabeli parametrów, „strefy” w PRD:102, :117 — sprzeczność nierozstrzygnięta | STRONG |
| 2. Model ustalony w historii projektu | Decyzja o pełnej konfigurowalności wymienia „łączenie pomieszczeń” bez definicji; brak zdań o liczności pomieszczenie–strefa, o przypięciu zaworu do strefy, o symetrii sąsiedztwa; prototypy liczą tylko na strefach | NONE |
| 3. Model wyznaczają odbiorcy | Jednostką decyzji jest strefa: US-01/02/03 (PRD:58, :68, :74), reguła „Zawór strefy jest otwarty…” (PRD:183), wejścia „temperatura odczuwalna strefy… główna nastawa i offset” (PRD:187), kryterium sukcesu per strefa (PRD:41); sąsiedztwo czyta tylko FR-020 (PRD:141, nice-to-have), kolejność kondygnacji tylko FR-024 (PRD:145, nice-to-have); obieg ma odbiorcę must-have (FR-007 PRD:105, S-03, S-10), a nie ma go w S-01 (roadmap:103); nastawę zmieniają też tryb uczenia (FR-017), panel (FR-033) i akcje (FR-034); zakres offsetu to twarda granica z tabeli parametrów (PRD:117, S-02) | STRONG |
| 4. Instalacja i rejestry HA przesądzają znaczenie | Mapa zgodna z odczytem „strefa = grupa pomieszczeń z zaworem i czujnikiem”, ale go nie wymusza; obszary HA niespójne (otwarta przestrzeń jako obszar zbiorczy i trzy osobne), brak kondygnacji piętra, zawory i czujniki bez obszaru (odczyt rejestrów produkcyjnego HA z 4–5 listopada 2026) | WEAK |

## Narrowing Signals

- Właściciel definiuje „łączenie pomieszczeń” jako **wzajemny wpływ cieplny**, nie grupę sterowania: gabinet i strefa dzienna wpływają na siebie przez nieszczelne drzwi; parter wpływa na piętro przez otwartą klatkę schodową (ciepłe powietrze idzie w górę). Wyklucza to odczyt „łączenie = skład strefy”.
- Przykład właściciela dotyczy dwóch stref (gabinet ↔ strefa dzienna) i dwóch kondygnacji. „Łączenie pomieszczeń”, „sąsiedztwo stref” i napływ ciepła z niższej kondygnacji to więc prawdopodobnie jedna relacja sprzężenia cieplnego na różnych poziomach. Hipoteza, niepotwierdzona przez właściciela.
- Właściciel definiuje strefę jako **jedną wspólną kubaturę**: grupę pomieszczeń otwartych na siebie, bez fizycznych przegród, sterowaną jako całość (np. strefa dzienna = pokój dzienny, korytarz, jadalnia, kuchnia). Żaden dokument tego nie zapisuje; źródłem są słowa właściciela w tym kroku.
- Urządzenia strefy według właściciela mogą mieć dwa układy: jeden przełącznik dla zaworów wszystkich pętli i jeden termometr na całą strefę (dzisiejsza instalacja) albo osobny przełącznik i osobne termometry w każdym pomieszczeniu strefy. W obu układach to nadal jedna strefa.
- Pomieszczenia zamknięte z pętlą stale otwartą (łazienka, sień) to według właściciela osobne strefy z jednego pomieszczenia, **niesterowane**; są oddzielone od siebie innym pomieszczeniem, więc nie ma między nimi sprzężenia.
- Strefa z kilkoma urządzeniami według właściciela: termometry łączy statystyka (średnia albo mediana) i według niej strefa jest sterowana; wszystkie przełączniki i zawory strefy działają zawsze jak jeden przełącznik. Wiele termometrów ma też dać dokładniejszy pomiar i pozwolić wykryć wpływ otoczenia (nasłonecznienie, strona świata, straty i zyski ciepła) — to odbiorca z modelu, nie z S-01.
- Wynika z tego: pomieszczenie należy do dokładnie jednej strefy (potwierdzone później przez właściciela razem z przynależnością do obiegu). Wniosek, niezapisany przez właściciela: pojedyncze zamknięte pomieszczenie (np. gabinet) jest strefą z jednego pomieszczenia; przegroda (drzwi) oddziela strefy, a wpływ cieplny przez nią to sprzężenie z pierwszego sygnału.

## Cross-System Convention

- Sprawdzenie odwrotne: jeśli „łączenie” to sprzężenie cieplne, jego jedynym odbiorcą powinien być model. Potwierdzone: FR-020 („sprzężeniem stref sąsiednich”) i FR-024 („napływ ciepła z niższej kondygnacji”) są nice-to-have, a żaden kawałek S-02…S-18 nie czyta sąsiedztwa. Wcześniejsza notatka mapy instalacji wiąże „łączenie” z kominkiem w salonie, czyli z rozchodzeniem się ciepła, nie ze sterowaniem.
- Konwencja HA: rejestry obszarów i kondygnacji nie mają relacji wpływu cieplnego ani strefy sterowania; HA nie sprawdza odwołań między podwpisami konfiguracji (research, sekcja o podwpisach).
- Osobnego, niezależnego przeszukania bez hipotezy nie uruchamiano; pewność opiera się na zgodnych wynikach trzech przeszukań i słowach właściciela.

## Reframed Problem Statement

> **The actual problem to plan around is**: model domeny instalacji nie istnieje, a lista S-01 skleja w jeden „opis konfiguracją” różne rzeczy: strukturę sterowania (obieg, strefa, jej skład, zawory, czujniki), relację sprzężenia cieplnego (łączenie pomieszczeń, sąsiedztwo stref, wpływ między kondygnacjami), cel administratora (nastawa) mylony w dokumentach z temperaturą sterowaną i parametr (granica korekty odczucia, czyli offset).

Założenie, że S-01 to formularze dla dziesięciu pozycji, nie wytrzymało sprawdzenia: formularza nie da się zaprojektować bez odpowiedzi, czym jest strefa i do czego przypinają się zawory i czujniki. Odbiorcy z pierwszej wersji czytają strukturę sterowania per strefa. Sprzężenie cieplne czyta tylko model AI spoza pierwszej wersji. Nastawę zmienia też użytkownik, tryb uczenia i automatyzacje. Zakres offsetu należy do rejestru parametrów. Bez rozdzielenia tych rzeczy plan albo zaprojektuje relacje, których nikt nie czyta, albo zgadnie model strefy.

## Confidence

**HIGH** — dwa przeszukania z mocnymi dowodami, trzecie słabe, ale zgodne, i rozstrzygający sygnał od właściciela (znaczenie „łączenia”).

## What Changes for /10x-plan

Plan zaczyna od modelu domeny ustalonego przez właściciela w tym kroku. Model jest zapisany w PRD (sekcja „Model instalacji”, przeredagowane FR-001, 002, 004, 006, 017, 018, 024, 033, 034, 035, pytania otwarte 21–24) i w roadmapie (S-01 z niewiadomymi, S-10, S-11, S-13, S-16). Specyfikacji §3 nie zmieniano.

**Ustalone przez właściciela (do zapisania w wymaganiach):**

- **Strefa** to jedna wspólna kubatura: grupa pomieszczeń otwartych na siebie, bez przegród. Wszystkie przełączniki i zawory strefy działają jak jeden przełącznik; kilka termometrów łączy średnia albo mediana. Zamknięte pomieszczenie z pętlą stale otwartą (łazienka, sień) to niesterowana strefa z jednego pomieszczenia.
- **Sprzężenie cieplne** (łączenie pomieszczeń, sąsiedztwo stref, wpływ parteru na piętro) należy do S-01 i jest traktowane jak inne zyski i straty ciepła (pogoda, nasłonecznienie, kominek).
- **Nastawa główna** to cel, do którego dąży cały system; zmienia ją tylko administrator. Przesuwanie w górę i w dół (tryb uczenia, korekta odczucia) dotyczy temperatury sterowanej, czyli drogi do celu. Właściciel nazywa połączenie tych pojęć w dokumentach błędem architektonicznym: FR-017 mówi o „zmianach nastawy” przez tryb uczenia.
- **Panel użytkownika** steruje temperaturą odczuwalną: użytkownik zgłasza „za zimno” albo „za ciepło”. FR-033 („zmieniać nastawy”) i FR-034 (akcja „ustaw nastawę”) wymagają przeredagowania.
- **Offset** to twarda granica, o ile odczucie człowieka może przesunąć temperaturę zadaną (przy 23,5 °C odczuwane 22,5 albo 24,5 °C, nie 17 °C). Nie jest osobnym mechanizmem korekty obok szacunku temperatury odczuwalnej (FR-010, FR-029), tylko jego granicą (rola „twarda granica”, PRD:117).

- **Obieg grzewczy** ma własną krzywą grzewczą, sterowaną pogodowo, z własnymi parametrami; krzywa jest też ważna dla predykcji temperatury. Pomieszczenie należy do dokładnie jednej strefy i do dokładnie jednego obiegu. Strefa należy do dokładnie jednego obiegu: pomieszczenia jednej strefy z dwóch obiegów to według właściciela błąd logiczny i instalacyjny. FR-006 (krzywa przypisana kondygnacji albo pomieszczeniu) wymaga przeredagowania.
- **Pętla** (fizyczna pętla z fizycznym elektrozaworem, który steruje tylko nią) należy do dokładnie jednego pomieszczenia i do dokładnie jednego obiegu. To poziom fizyczny; poziom sterowania jest osobny: jeden przełącznik w HA może zasilać kilka elektrozaworów, a przełączniki strefy działają jak jeden. Wniosek (nie słowa właściciela): obieg pętli jest zawsze obiegiem jej pomieszczenia. FR-002 („pomieszczeniu przypisuje zawory”) jest zgodne z poziomem fizycznym; rozjazd dotyczy tylko jednostki decyzji, którą jest strefa.
- **Kondygnacja** jest według właściciela zbędna i wypada z modelu; krzywa należy do obiegu. Wpływ parteru na piętro to sprzężenie cieplne. Do przeredagowania: FR-001, FR-002, FR-006, FR-018 („kondygnacje” w wektorze), FR-024 („napływ ciepła z niższej kondygnacji”) oraz S-01, S-10 i S-11 w roadmapie.
- **Pętle bez sterowania** regulator nie musi znać: nie steruje nimi, więc to informacja nadmiarowa. Jeśli w niesterowanej strefie są czujniki temperatury, regulator może je znać, bo przydają się do sprzężenia cieplnego między pomieszczeniami.

**Luki otwarte (rekomendacja: rozstrzygnąć w planie, bo dotyczą sposobu wykonania):**

1. Granica korekty odczucia (offset) w S-01 czy w rejestrze parametrów z S-02; globalnie czy dla strefy.
2. Pomieszczenie jako byt regulatora czy obszar HA.

**Dla planu (sposób wykonania):** wybór średniej albo mediany i miejsce łączenia pomiarów (konfiguracja strefy czy wejście logiczne z S-03); kanał, którym administrator zmienia nastawę (formularz konfiguracji czy panel i akcja tylko dla administratora); identyfikatory i przeładowanie z `research.md`.

## References

- Research: `context/changes/installation-config/research.md` (sekcje „Wymagania: model domeny”, „Open Questions”)
- PRD: `context/foundation/prd.md:41, 58, 68, 74, 99-105, 117, 141, 145, 183, 187`
- Roadmapa: `context/foundation/roadmap.md:40, 101-111`
- Specyfikacja: `opis_wymagan_funkcjonalnych.md:23-27`
- Business analysis: brak
- Investigation tasks: trzy przeszukania tylko do odczytu (historia projektu, odbiorcy konfiguracji, mapa instalacji z rejestrami HA)
