# ADR 0002: Konfiguracja instalacji w podwpisach wpisu integracji

**Status:** Przyjęty.
**Data:** 2026-12-15.

## Kontekst

Regulator potrzebuje opisu instalacji ogrzewania podłogowego: obiegów grzewczych, stref, pomieszczeń, przełączników zaworów ze znaczeniem stanu „otwarty”, czujników temperatury i wilgotności, sprzężeń cieplnych między strefami oraz nastawy głównej i offsetu. Model tych bytów opisuje PRD (sekcja „Model instalacji”). Kod nie może zawierać założeń o konkretnym domu, a administrator ma opisać instalację bez zmian w kodzie i bez reinstalacji.

Home Assistant daje integracji wpis konfiguracji z opcjami, podwpisy (pozycje przypięte do wpisu, każdy typ z własnymi formularzami dodania i zmiany) oraz rejestry obszarów i encji. Kilka faktów z HA 2026.12 ogranicza wybór:
- HA nie zna odwołań między podwpisami i nie pozwala integracji zablokować usunięcia podwpisu, do którego coś się odwołuje.
- Dodanie, zmiana i usunięcie podwpisu wołają tylko słuchaczy zmian wpisu. Integracja nie dostaje osobnego zdarzenia.
- Tytuł podwpisu może zmienić polecenie HA, które omija formularze integracji.
- Selektor encji z filtrem domeny i klasy urządzenia tylko zawęża listę w panelu. Po stronie serwera przyjmuje każdą encję, więc domenę i klasę sprawdza integracja.
- Typy API HA niosą `Any`, a projekt sprawdza typy w trybie strict.

Integracja nie tworzy encji i nie wystawia wartości wewnętrznych do HA.

## Decyzja

1. **Ustawienia regulatora** (nastawa główna, dolna i górna granica offsetu) są w opcjach wpisu. Administrator zmienia je w formularzu „Konfiguruj”, a nastawę także akcją administracyjną. Brak opcji oznacza wartości domyślne, więc wpis utworzony przed tą decyzją nie wymaga migracji. Zmienione przez ADR 0003: granice offsetu przechodzą do rejestru parametrów, a w opcjach zostaje nastawa główna. Zmienione przez ADR 0004: obok nastawy stoją w opcjach listy źródeł temperatury zewnętrznej i nasłonecznienia, które administrator też ustawia w „Konfiguruj”.
2. **Obiegi, strefy, pomieszczenia, urządzenia regulatora i sprzężenia** są podwpisami wpisu, każdy typ z formularzem dodania i zmiany. Pomieszczenie jest własnym bytem regulatora, nie obszarem HA.
3. **Urządzenie regulatora** to przełącznik zaworu (ze znaczeniem stanu „otwarty”), czujnik temperatury, czujnik wilgotności albo czujnik nasłonecznienia. Czujnik ma jedną rolę: należy do pomieszczenia albo stoi na listach źródeł jednej wielkości (ADR 0004). Rodzaj urządzenia ustala się przy dodaniu i nie zmienia. Urządzenie wskazuje jedną encję HA, zapisaną jako czytelny `entity_id`, a jedna encja jest najwyżej jednym urządzeniem. Pomieszczenia odwołują się do urządzeń regulatora, nie do encji.
4. **Odwołania między pozycjami** trzymają stały identyfikator podwpisu (`subentry_id`), nie nazwę. Unikalność nazw w obrębie typu pilnują formularze, porównując znormalizowane tytuły pozycji. Podwpisy z nazwą nie mają `unique_id`. Sprzężenie ma `unique_id` z posortowanych identyfikatorów obu stref, a jego zapis ma stały porządek stron, więc zmieści później osobną siłę wpływu w każdą stronę.
   Sprzężenie nie ma własnej nazwy: jego nazwa powstaje z bieżących nazw stref i jest odświeżana przy starcie wpisu, więc idzie za zmianą nazwy strefy. Nazwa nadana sprzężeniu ręcznie zostaje zastąpiona. Sprzężenie usuniętej strefy zachowuje dotychczasową nazwę.
5. **Model instalacji** to zamrożone typy, budowane przy każdym starcie wpisu czystą funkcją bez dostępu do `hass`. Funkcja dostaje dane podwpisów, opcje i wycinek rejestru encji. Na żadnych danych nie rzuca wyjątku.
6. **Martwe odwołanie** wyklucza pozycję z modelu, a administrator dostaje zgłoszenie w Naprawach HA. Reszta konfiguracji działa.
   - Brak wymaganej pozycji nadrzędnej (obiegu strefy, strefy pomieszczenia, strefy sprzężenia) wyklucza pozycję, kaskadowo w dół.
   - Urządzenie, którego encji nie ma w rejestrze, które wskazuje encję wyłączoną albo niezgodną z rodzajem, wypada z modelu.
   - Martwe odwołanie z listy urządzeń pomieszczenia usuwa tylko to odwołanie. Pomieszczenie zostaje ze zgłoszeniem.
   - Martwe odwołanie z listy źródeł strefy, obiegu albo domu usuwa tylko to odwołanie. Strefa albo obieg zostaje w modelu, pozostałe źródła działają, a administrator dostaje zgłoszenie o tej liście.
   - Gdy strefa albo obieg, do którego odwołuje się pozycja, już nie istnieje, formularz zmiany wymaga wybrania nowego i żadnego nie podpowiada.
   - Formularze pokazują utracone urządzenie i uszkodzone ustawienie już przy otwarciu. Formularz pomieszczenia ma błąd przy liście urządzeń, gdy zapisane urządzenie zniknęło albo ma uszkodzony rodzaj, albo gdy listy nie da się odczytać. „Konfiguruj” podpowiada poprawne zapisane wartości, a za uszkodzoną wartość domyślną z błędem przy jej polu.
   - Te zgłoszenia są nietrwałe: odtwarzane przy każdym starcie wpisu i usuwane przy jego wyładowaniu. Inaczej działają zgłoszenia o ciszy i baterii czujnika, które przetrwają przeładowanie (ADR 0004).
7. **Przeładowanie:** jeden słuchacz zmian wpisu planuje przeładowanie wpisu po każdej zmianie podwpisu i opcji.
8. **Granica typów HA:** cały `Any` z API HA w kodzie integracji jest w jednym module granicznym, który zawęża wartości do typów bez `Any`.

```mermaid
erDiagram
    OBIEG ||--o{ STREFA : "zawiera"
    STREFA ||--o{ POMIESZCZENIE : "zawiera"
    POMIESZCZENIE }o--o{ URZADZENIE : "korzysta z"
    URZADZENIE ||--|| ENCJA_HA : "wskazuje"
    SPRZEZENIE }o--|| STREFA : "strona A"
    SPRZEZENIE }o--|| STREFA : "strona B"
```

## Rozważone warianty

| Wariant | Ocena |
|---|---|
| Pomieszczenie jako obszar HA | Obszary służą do porządkowania interfejsu HA, a ich zmiana poza regulatorem zmieniałaby model sterowania. W instalacji, na której regulator powstaje, obszary nie pokrywają się ze strefami, a zawory i czujniki nie mają obszaru. Regulator musiałby też czytać rejestr obszarów. Odrzucony |
| Konfiguracja w YAML | Wymaga edycji plików i nie daje formularzy z walidacją. Reguły projektu wskazują config flow, opcje i podwpisy. Odrzucony |
| Własny magazyn `Store` z własnymi formularzami | Własny zapis, kopia zapasowa i formularze do napisania, a podwpisy dają je z HA. `Store` zostaje dla rejestru parametrów. Odrzucony |
| Pomieszczenie wskazuje encje HA wprost | Zmiana encji w HA wymagałaby poprawek w wielu pomieszczeniach. Znaczenie stanu „otwarty” nie miałoby jednego miejsca. Odrzucony |
| Odwołania przez nazwę albo `unique_id` z nazwy | Tytuł zmienia też polecenie HA z pominięciem formularzy, więc `unique_id` z nazwy robi się nieaktualny. Ta sama nazwa w dwóch typach dawałaby fałszywy duplikat. Odrzucony |
| Blokada usunięcia pozycji, do której coś się odwołuje | HA nie przepuszcza usunięcia podwpisu przez integrację, więc blokady nie da się zbudować. Odrzucony |
| Sprawdzanie istnienia encji po stanach zamiast rejestru | Przy starcie HA encje innych integracji nie mają jeszcze stanu, więc dawałoby to fałszywe braki. Odrzucony |
| Podwpisy z odwołaniami przez `subentry_id`, urządzenia jako mapa na encje, wykluczenie ze zgłoszeniem | Wybrany |

## Konsekwencje

- Przeładowanie po każdej zmianie konfiguracji i nastawy zeruje stan regulatora w pamięci i przesuwa następny przebieg cyklu o pełny odstęp. Gdy regulator będzie miał stan w pamięci (sterowanie zaworami), trzeba to ocenić ponownie.
- HA nie blokuje usunięcia pozycji, do której coś się odwołuje. Administrator widzi skutek w Naprawach. Formularze przy zapisie sprawdzają bieżące pozycje i nie zapisują odwołania do pozycji, której nie ma. Martwe odwołanie do innej pozycji zostawia tylko jej usunięcie.
- Zignorowanie zgłoszenia o martwym odwołaniu trwa do następnego przeładowania wpisu, więc kończy je też każda zmiana konfiguracji. Zgłoszenia o ciszy i baterii czujnika przetrwają przeładowanie razem z wyborem „Ignoruj” (ADR 0004).
- Usunięcie encji w HA, zmiana jej `entity_id` albo jej wyłączenie lub włączenie w rejestrze dociera do modelu dopiero przy następnym przeładowaniu wpisu.
- Encja, która przejmie dawny `entity_id` innej i pasuje do rodzaju urządzenia, jest dla modelu tą samą encją, bez zgłoszenia.
- Formularz przyjmuje encję, która nie ma stanu albo jest niedostępna, na przykład dlatego, że jej integracja się nie załadowała. Taki brak obsługuje warstwa, która czyta stany.
- Formularz przyjmuje też encję ukrytą. Ukrycie dotyczy tylko widoku w HA, więc encja działa i ma zwykły stan.
- Duplikat nazwy zapisany z pominięciem formularza nie psuje modelu. Formularz żąda unikalnej nazwy przy następnej edycji tej pozycji.
- Podwpisy nie mają własnej wersji. Zmiana kształtu ich danych wymaga migracji przez `async_update_subentry` w `async_migrate_entry`.
- Mapa „urządzenie regulatora → encja HA” jest zgodna z podmienialnymi źródłami wejść (ADR 0001): lista źródeł może wskazywać urządzenia regulatora.
- Integracja nie tworzy encji także przy pełnej konfiguracji.

## Do ustalenia

- Co robi zawór strefy, której przełączniki wypadły z modelu, i czy model ma reagować na zmianę rejestru encji od razu. Należy do sterowania zaworami.
- Rozstrzygnięte w ADR 0003: offset, dla domu i dla strefy, należy do rejestru parametrów w osobnym magazynie.
