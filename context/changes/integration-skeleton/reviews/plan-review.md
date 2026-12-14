<!-- PLAN-REVIEW-REPORT -->
# Plan Review: Szkielet integracji z testami w kontenerze

- **Plan**: context/changes/integration-skeleton/plan.md
- **Mode**: Deep
- **Date**: 2026-12-14
- **Verdict**: REVISE
- **Findings**: 0 critical, 7 warnings, 6 observations
- **Unchecked**: poziomy testów (brak podsekcji, plan z 2026-12-14, więc to pozycja niesprawdzona); czy `pytest-homeassistant` ma typy pod mypy strict (pakietu nie ma lokalnie); zgodność z analizą biznesową (analizy nie ma); repo bez zdalnego, więc reguły czytane z lokalnego `main`

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| End-State Alignment | PASS |
| Lean Execution | PASS |
| Architectural Fitness | WARNING |
| Blind Spots | WARNING |
| Plan Completeness | WARNING |

## Grounding
Ścieżki ✓ (nowe pliki; `docker-compose.yaml`, `roadmap.md`, `tech-stack.md` istnieją), symbole w obrazie HA 2026.12.2 ✓, brief↔plan ✓, przesłanki: 7 potwierdzonych / 3 obalone / 0 nieustalonych. Hassfest 2026.12.2 na kopii szkieletu w scratchpadzie: „Invalid integrations: 0”.

## Findings

### F1 — Testu „za stara wersja, potem wystarczająca” nie da się zrobić w jednej instancji HA

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — jest realny wybór; warto go przemyśleć
- **Dimension**: Blind Spots
- **Location**: Mapa N2 (klasy danych), Testing Strategy, „Integration Tests”
- **Detail**: [tresc-wykonawcza] Plan przewiduje test „wersja za stara, potem wystarczająca (zgłoszenie znika)” i „za stara wersja dwa razy (jedno zgłoszenie)”. Gdy `async_setup` zwróci False, HA zapamiętuje ten wynik dla domeny. Każde kolejne ustawienie domeny w tej samej instancji HA od razu zwraca False i nie uruchamia `async_setup` ponownie (`setup.py:288-289`; wynik jest kasowany tylko po sukcesie, `setup.py:622`). Usunięcie zgłoszenia po udanym starcie ma inny skutek, niż zakłada plan. Zgłoszenie nietrwałe po restarcie wraca do rejestru jako nieaktywne, a razem z nim wraca informacja, że użytkownik je zignorował (`helpers/issue_registry.py:84-92`, `577-595`). Usunięcie kasuje ten zapis, więc kolejne zgłoszenie o za starej wersji znów będzie widoczne.
- **Fix A ⭐ Recommended**: Zostawić usuwanie zgłoszenia i testować je bez drugiego setupu: test wpisuje zgłoszenie do rejestru (tak jak po restarcie), uruchamia udany setup i sprawdza, że zgłoszenia nie ma. Przypadek „dwa razy” zamienić na dwa wywołania funkcji tworzącej zgłoszenie. Poprawić uzasadnienie w N2 i M2 (zgłoszenie znika z widoku, nie z rejestru).
  - Strength: Usuwanie ma realny skutek: kasuje zapamiętane zignorowanie.
  - Tradeoff: Test nie przechodzi pełnej ścieżki przez dwa starty HA.
  - Confidence: HIGH — mechanizm potwierdzony w kodzie obrazu 2026.12.2.
  - Blind spot: Brak istotnych.
- **Fix B**: Usunąć usuwanie zgłoszenia z N2 i oba przypadki testowe.
  - Strength: Mniej kodu i testów.
  - Tradeoff: Zignorowane raz zgłoszenie zostaje ukryte przy każdej kolejnej za starej wersji.
  - Confidence: HIGH.
  - Blind spot: Brak istotnych.
- **Decision**: FIXED (Fix A)

### F2 — `ruff check .` sprawdzi też nieśledzony katalog tools/

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Blind Spots
- **Location**: Faza 1, zmiana 1 i 2; kryterium 1.2
- **Detail**: Kryterium 1.2: "ruff check . && ruff format --check .". W `tools/thermal_analysis/` jest 15 plików `.py`. Git ich nie śledzi, ale też ich nie ignoruje (`git check-ignore` zwraca 1). Ruff je sprawdzi, a plan nie ma wykluczeń. Kryterium 1.2 prawdopodobnie będzie czerwone albo wymusi poprawki poza zakresem zmiany.
- **Fix**: Ograniczyć ruff do `custom_components tests` w komendach albo dodać `extend-exclude = ["tools"]` w `pyproject.toml`.
- **Decision**: FIXED (Fix in plan: ruff i mypy na `custom_components tests`, filtr plików w hookach prek; skrypty `tools/` w osobnym zadaniu, decyzja właściciela)

### F3 — Usługa ha-test nie ma katalogu roboczego

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Blind Spots
- **Location**: Faza 1, zmiana 1 (kontrakt `ha-test`)
- **Detail**: Plan rezygnuje dla `ha-test` z kotwicy `x-limits`, która dawała katalog `working_dir: /work` (`docker-compose.yaml:32`). Kontrakt mówi tylko „montuje korzeń repo”. Bez katalogu roboczego `ruff .`, `pytest` i względne ścieżki plików z hooków prek trafią w domyślny katalog obrazu, nie w repo.
- **Fix**: W kontrakcie podać punkt montowania i `working_dir` (np. `.:/repo`, `working_dir: /repo`).
- **Decision**: FIXED (Fix in plan)

### F4 — Plan każe zwracać True z async_setup_entry i async_unload_entry

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Architectural Fitness
- **Location**: Faza 1, zmiana 3 (`__init__.py`); mapa P4
- **Detail**: Reguła repo (`integracja-ha.md`: API HA sprawdzać w obrazie, nie z pamięci). W HA 2026.12.2 te metody mają zwracać None. Wartość logiczną HA jeszcze toleruje, ale tylko w integracjach własnych, a w integracjach wbudowanych to już błąd (`config_entries.py:348-366`). Plan: "async_unload_entry zwraca True".
- **Fix**: Obie metody zwracają None. Poprawić kontrakt i P4.
- **Decision**: FIXED (Fix in plan)

### F5 — Trzy dowody w mapie są nieścisłe

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Mapa P2, P3, N7, Key Discoveries
- **Detail**: [warunek-waznosci] (1) „Funkcje z `async_on_unload` biegną dopiero po udanym `async_unload_entry`” — biegną też po nieudanym `async_setup_entry` (`config_entries.py:1036-1038`); dla P2 to dobra wiadomość: timer zostanie anulowany także przy błędzie setupu. (2) Ikona 256×256: dla integracji własnej hassfest zgłasza przy niej tylko ostrzeżenie, nie błąd (`brand_images.py:42-47`). (3) „`runner.py:222`” — tę linię HA wykonuje tylko w trybie debug; zwykły log powstaje w `runner.py:230-235`.
- **Fix**: Poprawić te trzy wpisy.
- **Decision**: FIXED (Fix in plan)

### F6 — „Asercje według TE-3” bez treści

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Faza 1, zmiana 4
- **Detail**: Oznaczenie z listy kontrolnej pluginu, którego nie ma w repo, więc wykonawca nie wie, co ma sprawdzić.
- **Fix**: Wpisać treść, np. asercje dokładnych wartości (licznik równy 3, zgłoszenie istnieje i ma obie wersje w danych), a przy przerwaniu przepływu sprawdzać kod powodu.
- **Decision**: FIXED (Fix in plan)

### F7 — Dokumenty fundamentu: zostają nieaktualne zdania o wersji 2026.10.4

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Faza 1, zmiana 5
- **Detail**: [spojnosc] Plan aktualizuje `tech-stack.md` i wybrane miejsca w `roadmap.md`. Pomija `roadmap.md:79` („wszystkie w wersji 2026.10.4; brak repozytorium na GitHubie”) oraz `stack-assessment.md:127` i `:192` (brak zgodnej wersji pakietu testowego nadal opisany jako blokada pętli „kod – test”).
- **Fix**: Dopisać te miejsca do zmiany 5.
- **Decision**: FIXED (Fix in plan)

### F8 — Tryb strict mypy nie zabrania typów dynamicznych

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Faza 1, zmiana 2 (`pyproject.toml`, `[tool.mypy]`, `[tool.ruff]`)
- **Detail**: Dodana w triażu po wymaganiu właściciela „zero typów dynamicznych” (2026-12-14). Plan: "`[tool.mypy]` z `strict = true`". Tryb strict wymusza adnotacje, ale przepuszcza jawne `Any`. Lista reguł ruff w planie nie zawiera `ANN`.
- **Fix**: Dodać w `[tool.mypy]` `disallow_any_explicit = true` i `disallow_any_generics = true` (to drugie już w strict), w ruff regułę `ANN` (w tym `ANN401`), i test pakietu albo kryterium, które to sprawdza.
- **Decision**: FIXED (Fix differently) — zakaz Any wszędzie (także `disallow_any_expr`), decyzja właściciela; nowa reguła N9 w mapie

## Delta re-review (2026-12-14)

Świeży agent przejrzał połączony diff poprawek z triażu. Nowe uwagi: F9–F13.

### F9 — Zakaz Any wszędzie nie da się spełnić samym zawężaniem

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — jest realny wybór; warto go przemyśleć
- **Dimension**: Plan Completeness
- **Location**: Faza 1, zmiana 2; mapa N9; Critical Implementation Details
- **Detail**: [tresc-wykonawcza] Plan: „nasz kod zawęża jawnie: adnotacją albo `cast` do nazwanego typu”. Przy `disallow_any_expr` mypy zgłasza błąd także na wyrażeniach, których nie da się zawęzić: zwrot kroku przepływu `ConfigFlowResult` zawiera `Mapping[str, Any]` (`config_entries.py:3665-3675`, `data_entry_flow.py:174`), `await hass.config_entries.flow.async_init(...)` w testach (`config_entries.py:1590-1596`), `data={}`, `async_setup_component(hass, DOMAIN, {})`, dekorator `@callback` (`core.py:217`), `CONFIG_SCHEMA = cv.config_entry_only_config_schema(...)`. Sprawdzone próbnym uruchomieniem mypy z czterema flagami w scratchpadzie.
- **Decision**: FIXED (Fix differently; not re-reviewed) — pełny zakaz także w testach, wyjątki `# type: ignore[misc]  # Any z API HA: …` tylko z zamkniętej listy w planie; akcja cyklu jako `async def`; test pakietu pilnuje komentarzy (decyzja właściciela)

### F10 — mypy nie widzi HA zainstalowanego w obrazie w trybie edytowalnym

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Blind Spots
- **Location**: Faza 1, zmiana 2 (`[tool.mypy]`); kryterium 1.3
- **Detail**: [warunek-waznosci] HA w obrazie 2026.12.2 jest zainstalowany przez hak importu (`__editable___homeassistant_2026_12_2_finder.py` w site-packages). mypy go nie widzi (`import-not-found`). Po wskazaniu `MYPYPATH=/usr/src/homeassistant` flagi z globalnego `[tool.mypy]` sprawdzają też kod HA (ok. 38 tys. błędów).
- **Fix**: `mypy_path = "/usr/src/homeassistant"` i `[[tool.mypy.overrides]] module = "homeassistant.*"` z `follow_imports = "silent"`; kryterium, że mypy odczytuje typy HA (np. celowy błąd typu w próbce jest zgłaszany).
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F11 — Przegląd fazy wymienia N1–N8, a @callback kłóci się z N9

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Phase 1 Overview; Critical Implementation Details
- **Detail**: [spojnosc] „z testami reguł N1–N8”, podczas gdy 1.8 wymienia N9; „Akcja cyklu jest `@callback`” daje błąd przy `disallow_any_expr`.
- **Fix**: „N1–N9”; sposób na `@callback` zależny od decyzji w F9.
- **Decision**: FIXED (Fix in plan; not re-reviewed) — razem z F9

### F12 — „Stan po restarcie” w danych testowych N2 nie da się wpisać publicznym API

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Mapa N2; Integration Tests
- **Detail**: [tresc-wykonawcza, TE-1] `ir.async_create_issue` i `ir.async_ignore_issue` tworzą zgłoszenie aktywne; stan nieaktywny po restarcie powstaje tylko przy wczytaniu z magazynu (`helpers/issue_registry.py:577-595`). `async_delete` usuwa zgłoszenie bez względu na zignorowanie (`:401-402`).
- **Fix**: Wpisać zgłoszenie przez `async_create_issue` i zignorować przez `async_ignore_issue`; usunąć słowa „stan po restarcie”.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

### F13 — Klasy danych N9 bez punktu, który je przypina

- **Severity**: OBSERVATION
- **Impact**: 🏃 LOW — szybka decyzja; poprawka oczywista i wąska
- **Dimension**: Plan Completeness
- **Location**: Mapa N9
- **Detail**: [mapa] Klasy „adnotacja `Any` w kodzie” i „`Mapping[str, Any]` bez zawężenia” nie mają testu; test pakietu sprawdza tylko flagi.
- **Fix**: Przypiąć je do kryterium 1.3 jako jednorazowe sprawdzenie na próbce (mypy i ruff padają), albo usunąć z klas.
- **Decision**: FIXED (Fix in plan; not re-reviewed)

## Triage summary (2026-12-14)

- Fixed: F1 (Fix A), F2, F3, F4, F5, F6, F7, F8 (Fix differently), F9 (Fix differently), F10, F11, F12, F13 (13)
- Skipped / Accepted / Dismissed: brak
- Delta re-review: 5 new findings (F9–F13)
- Not re-reviewed (fixes made while triaging delta findings): F9, F10, F11, F12, F13 — przegląd implementacji powinien je przeczytać.
- Verdict after fixes: REVISE → SOUND
