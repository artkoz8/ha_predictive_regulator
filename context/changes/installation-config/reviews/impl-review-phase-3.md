<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Konfiguracja instalacji — faza 3 (akcja „ustaw nastawę” tylko dla administratora)

- **Plan**: context/changes/installation-config/plan.md
- **Scope**: Phase 3 of 6
- **Range**: 2b4aa01c20134bf724be7298dd23241812cfb87e..2b4aa01c20134bf724be7298dd23241812cfb87e plus zmiany niezacommitowane (drzewo 37994d7ced02a117bd50a0f9df21a177641be0b7)
- **Date**: 2026-12-22
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 2 warnings, 3 observations (2 z przeglądu delty); po triage: F1, F2, F3 naprawione, F4, F5 odłożone, bez PENDING
- **Przebiegi**: A: poprawnosc, testy, reguly · B: cykl-zycia, bledy, bezpieczenstwo · niezmienniki: N9, N7
- **Przeniesione do przeglądu całości**: —
- **Zasady sprawdzone**: CLAUDE.md (repo, śledzona), .claude/rules/integracja-ha.md (repo, śledzona), docs/adr/0002-konfiguracja-instalacji-w-podwpisach.md (repo, śledzona), ~/.claude/rules/testy.md (osobista, poza repo)
- **Zasady fazy niesprawdzone**: — (plan nie ma linii `Zasady fazy:`)
- słabe testy: niesprawdzone (brak wzorców w konfiguracji projektu)

Gałąź docelowa: lokalna `main` (repo nie ma zdalnego). Przegląd objął drzewo robocze, bo faza nie jest zacommitowana.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | PASS |
| Scope Discipline | PASS |
| Safety & Quality | WARNING |
| Architecture | PASS |
| Pattern Consistency | PASS |
| Success Criteria | PASS |

## Kontrole automatyczne

Wyniki przejęte z `evidence/wyniki-weryfikacji.jsonl` dla tego samego drzewa (implement p3, 2026-12-22 17:44–17:45): ruff, mypy, pytest (144 testy) i hassfest zielone. Kroki ręczne 3.8 i 3.9 czekają na osobnego testera.

Kontrolę testów na celowo zepsutym kodzie wykonano na kopiach repo w katalogu tymczasowym, w kontenerze `ha-test`: wszystkie mutacje sprawdzenia uprawnień, zakresu, kroku, zapisu i rejestracji zostały wykryte.

## Findings

### F1 — Konta systemowe Home Assistant z prawami administratora mogą zmienić nastawę bez człowieka

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/__init__.py:118
- **Detail**: Akcja sprawdza tylko, czy użytkownik ma prawa administratora (`if not user.is_admin:`). HA sam zakłada konta systemowe w grupie administratorów: „Supervisor” (`components/hassio/__init__.py:228-229`) i „Home Assistant Link”, czyli chmura HA (`components/cloud/prefs.py:424-425`). Scenariusz: administrator udostępnia asystentowi głosowemu przez chmurę skrypt z tą akcją, a dowolny domownik uruchamia go głosem. HA wpisuje w wywołanie konto chmury (`components/cloud/client.py:369-375`, `:398`), więc nastawa się zmienia. Próba z obsługą Google i takim kontem zmieniła nastawę z 21,0 na 22,0. Skrypty nie są udostępniane domyślnie (`exposed_entities.py:54-66`). Druga droga to dodatek z własną automatyzacją, np. Node-RED, który łączy się przez Supervisora (prawdopodobne: kodu Supervisora nie ma w obrazie). PRD (`prd.md:209`) i mapa planu (`plan.md:86`) mówią o użytkowniku-administratorze i wywołaniu bez użytkownika, kont systemowych nie nazywają. HA umie je odróżnić (`system_generated`, `components/websocket_api/decorators.py:108`), ale jego własne akcje administracyjne ich nie odrzucają (`helpers/service.py:1008-1013`).
- **Fix A ⭐ Recommended**: Odrzucać konta systemowe
  - Strength: Zgodne z zamiarem PRD, że nastawę zmienia tylko administrator; jeden warunek w sprawdzeniu uprawnień i test z kontem systemowym.
  - Tradeoff: Administrator też nie zmieni nastawy głosem przez chmurę HA ani z dodatku.
  - Confidence: HIGH — pole jest w modelu użytkownika HA i HA samo go tak używa.
  - Blind spot: Token długoterminowy założony przez administratora przejdzie nadal, bo jest nie do odróżnienia od niego.
- **Fix B**: Przyjąć i opisać
  - Strength: Działa sterowanie głosem przez chmurę; zachowanie jak we wbudowanych akcjach administracyjnych HA.
  - Tradeoff: Nastawę zmieni każdy, kto uruchomi udostępniony skrypt, i automatyzacja w dodatku. Zapis PRD trzeba poluzować (`prd.md:117`, `:174`, `:209`), tak samo regułę w planie i tekst w `translations/en.json`.
  - Confidence: HIGH — kod się nie zmienia.
  - Blind spot: Nie wiadomo, czy instalacja używa chmury HA albo takich dodatków.
- **Klasa**: wlasciciel (dwie uprawnione opcje, zmiana kręgu uprawnionych)
- **Decision**: FIXED (Fix A; decyzja właściciela 2026-12-15, że akcja przyjmuje wyłącznie użytkownika-administratora, potwierdzona 2026-12-22: `pytania.md`, P4)

### F2 — Przy uszkodzonych zapisanych ustawieniach akcja po cichu kasuje poprawne granice offsetu

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: custom_components/predictive_regulator/installation.py:155 (zapis: custom_components/predictive_regulator/__init__.py:138-139)
- **Detail**: Plan każe zapisać nastawę „z zachowaniem granic offsetu” (`plan.md:373`). Gdy choć jedna zapisana wartość jest niepoprawna, akcja bierze komplet wartości domyślnych (`changed = settings_options(settings_in_use(raw))`) i zapisuje go na stałe. Scenariusz potwierdzony próbą: zapis to nastawa 30,0 (niepoprawna) i offset −0,5 / +1,5 (poprawny), administrator ustawia 22,0, a w pliku zostaje 22,0 / −1,0 / +1,0. Wywołujący widzi sukces, w dzienniku nie ma ostrzeżenia, a wykluczenie `invalid_settings` znika z modelu, więc po fazie 6 zniknie też zgłoszenie w Naprawach. Formularz podstawia te same wartości, ale pokazuje je przed zapisem. Taki stan powstaje tylko poza formularzem i akcją (ręczna edycja pliku, kopia z innej wersji, przyszłe zawężenie zakresu), a regulator już wcześniej pracuje wtedy na wartościach domyślnych. Zachowanie przypina test `test_damaged_options_are_replaced_by_the_settings_in_use` (`tests/test_services.py:260`); plan tego przypadku nie rozstrzyga.
- **Fix A ⭐ Recommended**: Podmieniać tylko nastawę, a przy uszkodzonym offsecie odrzucać akcję z komunikatem „popraw ustawienia w Konfiguruj”
  - Strength: Poprawne granice offsetu nigdy nie giną, a uszkodzona nastawa daje się naprawić akcją.
  - Tradeoff: Nowy klucz błędu i tekst; akcja musi rozróżnić, która wartość jest niepoprawna; zmiana jednego testu i dodanie drugiego.
  - Confidence: HIGH — `InvalidSettings.keys` już mówi, które wartości są niepoprawne.
  - Blind spot: Do czasu poprawy w formularzu regulator zostaje na nastawie domyślnej 23,5.
- **Fix B**: Przyjąć i dopisać jedno zdanie w planie
  - Strength: Kod bez zmian; zapis zgadza się z tym, na czym regulator już pracuje.
  - Tradeoff: Utrata wartości i zniknięcie śladu uszkodzenia bez wiedzy administratora.
  - Confidence: HIGH — zachowanie jest przetestowane.
  - Blind spot: None significant.
- **Klasa**: wlasciciel (dwie uprawnione opcje)
- **Decision**: FIXED (Fix A; rozstrzygnięte 2026-12-22 przez sesję zlecającą na podstawie planu, nie słowami właściciela: `plan.md:373` każe zachować granice offsetu, `plan.md:122` odrzuca cichy powrót niepoprawnej opcji do wartości domyślnej)

### F3 — Opis testu dwóch kolejnych wywołań obiecuje zachowanie, którego test nie sprawdza

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_services.py:278-283
- **Detail**: Opis testu: „A call made before the reload of the previous one finished is not lost.” Sprawdzone w kopii repo: po pierwszym wywołaniu wpis jest już ponownie załadowany, więc test sprawdza dwa kolejne zapisy, nie zapis w trakcie przeładowania. Gdy przeładowanie naprawdę trwa (dodane w kopii jedno oddanie sterowania przy wyładowaniu), drugie wywołanie jest odrzucane jawnym błędem „Predictive Regulator is not loaded”, a nie przyjmowane. Kod akcji jest poprawny; myli tylko nazwa i opis testu.
- **Fix**: Zmienić nazwę i opis testu tak, żeby mówiły o dwóch kolejnych wywołaniach, z których obowiązuje ostatnie.
- **Klasa**: kod (potwierdzona przez świeżego agenta)
- **Decision**: FIXED (auto: kod)

### F4 — Test konta systemowego odtwarza tylko konto chmury, nie konto Supervisora

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: tests/test_services.py:180-182
- **Origin**: delta
- **Detail**: Test zakłada konto z `local_only=True`, tak jak chmura HA. Konto Supervisora powstaje bez tego pola. Kod odrzuca oba, ale test nie wykryje warunku zawężonego do kont z `local_only` albo do nazwy konta chmury (obie mutacje przeszły zielono). Usunięcie warunku test wykrywa.
- **Fix**: Uruchamiać test dla dwóch kont: chmury z `local_only=True` i Supervisora bez tego pola.
- **Decision**: FOLLOW-UP

### F5 — Inne miejsca planu nie wymieniają dwóch nowych odmów akcji

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/changes/installation-config/plan.md:185, :370, :404, :720
- **Origin**: delta
- **Detail**: Reguła w mapie i punkt 1.4 fazy 3 mówią o odmowie kontu systemowemu i przy uszkodzonej granicy offsetu. Lista odmów w punkcie 1.1 i opis sprawdzenia użytkownika w „Critical Implementation Details” pomijają konto systemowe, a kryterium „Test każdego wyniku akcji” i jego wiersz w Progress pomijają oba wyniki.
- **Fix**: Dopisać konto systemowe w liniach 185 i 370, a oba wyniki w liniach 404 i 720.
- **Decision**: FOLLOW-UP

## Poprawki po decyzjach

Poprawki F1 i F2 (baza: drzewo 096cf6d764aab29f3e0a2780944397ed5df969c9, po poprawkach: 5ac3430628b8d131369cf26efa4eb777cc63c959):
- `__init__.py`: konto z `system_generated` dostaje `Unauthorized`; uszkodzona granica offsetu daje `ServiceValidationError` z kluczem `invalid_stored_offsets`, bez zapisu.
- `installation.py`: akcja podmienia tylko nastawę w zapisanych opcjach. Usunięte `settings_in_use`, więc `config_flow.py` jest znów identyczny z 2b4aa01.
- `const.py`, `translations/en.json`: nowy klucz błędu i jego tekst.
- `plan.md`: reguła N9 w mapie i faza 3, punkt 1.4.
- `tests/test_services.py`: konto systemowe, uszkodzona nastawa, uszkodzona granica (4 przypadki), wpis bez opcji.

Nowe testy na kodzie sprzed poprawek: 6 czerwonych. Test wpisu bez opcji był zielony, bo pilnuje zachowania, które się nie zmienia. Po poprawkach zielone: ruff, mypy, pytest (150 testów), hassfest.

Przegląd delty przez świeżego agenta: kod bez uwag, dwie drobne uwagi (F4, F5) odłożone do `follow-ups/review-fixes.md`.

## Świadome decyzje

- **F4 — Test konta systemowego odtwarza tylko konto chmury, nie konto Supervisora** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty, kod odrzuca oba konta · Evidence: `custom_components/predictive_regulator/__init__.py:122` · Valid while: warunek sprawdza `system_generated`, nie nazwę ani `local_only`
- **F5 — Inne miejsca planu nie wymieniają dwóch nowych odmów akcji** · FOLLOW-UP · Why: drobna uwaga z przeglądu delty, regułę niosą mapa i punkt 1.4 · Evidence: — · Valid while: —

## Zastosowane automatycznie

Przegląd delty przez świeżego agenta: bez uwag (baza: drzewo 37994d7ced02a117bd50a0f9df21a177641be0b7, po poprawce: 096cf6d764aab29f3e0a2780944397ed5df969c9). Po poprawce zielone: ruff, mypy, pytest (144 testy), hassfest. Zmiany są niezacommitowane.

| Uwaga | Klasa | Dowód | Poprawka | Test | Jak cofnąć |
|---|---|---|---|---|---|
| F3 — Opis testu dwóch kolejnych wywołań | kod | `custom_components/predictive_regulator/schema.py:106-112` (tylko wpis załadowany), `tests/test_services.py:291` (asercja czyta model) | `tests/test_services.py`: nazwa `test_second_call_right_after_the_first_wins` → `test_last_of_two_calls_in_a_row_wins`; opis „A call made before the reload of the previous one finished is not lost.” → „Of two calls in a row, the setpoint of the last one is in use.” | nazwy i opisu nie da się przypiąć testem; testy obszaru zielone | przywróć nazwę i opis w `tests/test_services.py:278` i `:283` |

## Sprawdzone bez uwag

- Sprawdzenie uprawnień (`__init__.py:108-124`) stoi przed odczytem i zapisem wpisu. Odrzucone są: brak użytkownika, nieznany użytkownik, zwykły użytkownik, użytkownik tylko do odczytu i wyłączone konto administratora (ostatnie sprawdzone próbą, bez testu w repo).
- Drogi wywołania w kodzie obrazu 2026.12.2: panel, przycisk, REST, aplikacja mobilna i skrypt niosą użytkownika, który je uruchomił; automatyzacja, także uruchomiona ręcznie, nie niesie żadnego i jest odrzucana.
- Między odczytem opcji a zapisem nie ma `await`, więc równoległy zapis nie zginie. W trakcie przeładowania, po wyładowaniu i po usunięciu wpisu akcja kończy się jawnym błędem.
- Wyniesienie wyboru „zapisane albo domyślne” do `settings_in_use` nie zmienia zachowania formularza z fazy 2 (`config_flow.py:65`).
- Zakres i krok w `services.yaml` zgadzają się z kodem i pilnuje tego test (`tests/test_package.py:209`). `cast` jest nadal tylko w `schema.py`, nowych `# type: ignore` nie ma.
- Kroki wdrożeniowe: brak sygnałów w diffie, zgodnie z „Brak.” w planie. Granice „What We're NOT Doing” zachowane.

## Czego nie sprawdzono

- Prawdziwej automatyzacji wołającej akcję: w testach jest tylko wywołanie bez użytkownika, resztę obejmuje krok ręczny 3.9.
- Kodu Supervisora, prawdziwego dodatku i prawdziwej chmury HA.
- REST, aplikacji mobilnej, Alexy i Assist przez uruchomienie; wnioski pochodzą z kodu.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N9 | faza 3 | 2b4aa01c20134bf724be7298dd23241812cfb87e | brak dowodu: uwaga F1 |
| N7 | faza 3 | 2b4aa01c20134bf724be7298dd23241812cfb87e | brak dowodu: niezacommitowane zmiany; sprawdzone w drzewie roboczym: `custom_components/predictive_regulator/const.py:38`, `custom_components/predictive_regulator/schema.py:76`, `custom_components/predictive_regulator/installation.py:89` (egzekucja); `tests/test_services.py:124` test_value_on_step_is_stored_rounded, `tests/test_services.py:190` test_value_outside_range_is_refused, `tests/test_services.py:208` test_value_off_step_is_refused, `tests/test_options_flow.py:196` test_out_of_range_value_is_refused_before_the_step |
