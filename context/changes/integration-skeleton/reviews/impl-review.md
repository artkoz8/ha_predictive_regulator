<!-- IMPL-REVIEW-REPORT -->
# Implementation Review: Szkielet integracji z testami w kontenerze

- **Plan**: context/changes/integration-skeleton/plan.md
- **Scope**: całość planu (Phase 1 of 1)
- **Range**: 69e36d91ff5092672b9d7ea9e325a366772ced3b..b951fd6827f0f0441e07d0475c484d8e4de38488
- **Date**: 2026-12-15
- **Verdict**: NEEDS ATTENTION
- **Findings**: 0 critical, 8 warnings, 6 observations (+ delta: 2 warnings, 2 observations)
- **Triage**: 2026-12-15 — fixed: F1, F2, F3, F5, F6, F7, F8, F9, F10, F11, F12, F13, F14, F15, F16; accepted: F4; follow-up: F17, F18 (`follow-ups/review-fixes.md`). Delta re-review wykonany dla F3, F5, F6, F9, F13; poprawki F15 i F16 nie były ponownie recenzowane.
- **Przebiegi**: A: poprawnosc, testy, reguly · B: wydajnosc, operacje · C: bledy · niezmienniki: N1, N2, N4, N9 | N8, N6, N3, N5 (N7 poza limitem)
- słabe testy: niesprawdzone (brak wzorców `10x-slaby-test-…` w konfiguracji projektu)

Gałąź docelowa: `main` bez zdalnego; praca leży na `main`, więc baza to commit planu `69e36d9`. Nieśledzone `docs/analizy/` i `tools/` są poza zakresem (plan, „What We're NOT Doing”). Faktów projektu brak.

## Verdicts

| Dimension | Verdict |
|-----------|---------|
| Plan Adherence | WARNING |
| Scope Discipline | WARNING |
| Safety & Quality | WARNING |
| Architecture | WARNING |
| Pattern Consistency | PASS |
| Success Criteria | WARNING |

## Weryfikacja kryteriów automatycznych (2026-12-15, w kontenerach)

| Kryterium | Komenda | Wynik |
|---|---|---|
| 1.1 | `docker compose -f docker-compose.yaml build ha-test` | rc=0 |
| 1.2 | `run --rm -T ha-test sh -c "ruff check … && ruff format --check …"` | rc=0, „All checks passed!”, „8 files already formatted” |
| 1.3 | `run --rm -T ha-test mypy custom_components tests` | rc=0, „no issues found in 8 source files”; próbki z `Any` wykrywane (sondy przebiegu niezmienników, kopia repo w `/tmp` kontenera) |
| 1.4 | `run --rm -T ha-test pytest` | rc=0, 45 passed, 1 ostrzeżenie z kodu HA (`http/server.py:249`) |
| 1.5 | `run --rm -T hassfest` | rc=0, „Invalid integrations: 0” |
| 1.6 | `sh .githooks/pre-commit` | rc=0, ale przy pustym indeksie hook kończy się na filtrze; ścieżka z ruff i mypy nie została w tym przeglądzie uruchomiona |
| 1.7 | pełny przebieg w limicie pamięci | kody wyjścia 0 w limicie domyślnym 1500m; szczytu pamięci nie mierzono |
| 1.8 | reguły przypięte testami | potwierdzone przebiegami niezmienników dla N1–N6, N9 (niżej); N7 nie sprawdzono (limit); N8 bez testu hooka (F4, F6) |

Kryteria ręczne 1.9–1.13: odhaczone, w repo brak raportu z przebiegu (F8).

## Findings

### F1 — Otwarte luki stoją pod nagłówkiem decyzji w tech-stack.md

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/foundation/tech-stack.md:92-97
- **Detail**: Nowy nagłówek `## Decyzje dotyczące wersji HA` wstawiono w środek listy luk. Pod nim stoją teraz trzy nierozstrzygnięte punkty: rodzaj modelu predykcji, kontrakt zewnętrznego serwisu obliczeń, próg spowolnienia HA. `CLAUDE.md` każe czytać nierozstrzygnięte wybory jako luki z tego pliku, więc kolejne planowanie może wziąć je za rozstrzygnięte.
- **Fix**: Przenieść trzy punkty z powrotem pod `## Luki (decyzje właściciela)`, a sekcję decyzji o wersji HA postawić za lukami.
- **Decision**: FIXED (Fix)

### F2 — Commit implementacji nie zaczyna się od numeru PM-NNN

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Architecture
- **Location**: commit b951fd6, pierwsza linia
- **Detail**: Reguła repo: „Ticket to `PM-NNN` z backlogu, a commit zaczyna się od tego numeru” (`CLAUDE.md:18`). Pierwsza linia: `feat(integration-skeleton): Add integration skeleton with container tests`. W backlogu PM nie ma ticketu tej zmiany. Trzy wcześniejsze commity 10x (6b28615, b3957e0, 69e36d9) mają ten sam format, ale są poza zakresem. Skutek: historii nie da się powiązać z backlogiem.
- **Fix A ⭐ Recommended**: Nadać zmianie numer PM w backlogu i poprawić wiadomość commita b951fd6 lokalnie (repo nie ma zdalnego).
  - Strength: Zgodne z obiema regułami (repo i globalną o pierwszej linii commita); backlog odzyskuje ślad pracy.
  - Tradeoff: Przepisanie ostatniego commita na `main`; trzy starsze commity dokumentów zostają w starym formacie.
  - Confidence: MED — reguła jest jednoznaczna, ale numer nadaje PM.
  - Blind spot: Nie wiadomo, czy PM chce osobnego ticketu dla kawałków roadmapy.
- **Fix B**: Dopisać do `CLAUDE.md` wyjątek: zmiany 10x bez ticketu PM zaczynają commit od identyfikatora zmiany.
  - Strength: Legalizuje format czterech istniejących commitów bez przepisywania historii.
  - Tradeoff: Praca roadmapy przestaje być widoczna w backlogu PM.
  - Confidence: MED — zależy od tego, jak właściciel chce prowadzić backlog.
  - Blind spot: Zgodność z globalną regułą o numerze ticketu w pierwszej linii.
- **Decision**: FIXED (inaczej: decyzja właściciela 2026-12-15 — projekt prowadzi tylko roadmapa, bez systemu zadań; reguła commitów w `CLAUDE.md` zmieniona na typ, identyfikator zmiany z roadmapy w nawiasie i tytuł; commit b951fd6 spełnia nową regułę)

### F3 — Polski znacznik w kodzie: `# Any z API HA:`

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Architecture
- **Location**: custom_components/predictive_regulator/__init__.py:24, config_flow.py:25, tests/conftest.py:19, tests/test_config_flow.py:31, tests/test_package.py:280
- **Detail**: Reguła repo „Kod i commity powstają po angielsku” (`CLAUDE.md:17`). Znacznik `# type: ignore[misc]  # Any z API HA: …` wymusza wyrażenie regularne w `test_package.py:280`, więc każdy nowy wyjątek musi mieć polski tekst. Znacznik wpisał plan (N9); decyzja właściciela z przeglądu planu dotyczy miejsca wyjątku, nie języka.
- **Fix**: Zmienić znacznik na angielski (np. `# Any from HA API:`) w czterech liniach i w wyrażeniu w `test_package.py:280`, a opis N9 w planie i `change.md` zaktualizować.
- **Decision**: FIXED (Fix) — znacznik `# Any from HA API:` w 4 liniach i w teście; plan i change.md zaktualizowane; pełny przebieg `ha-test` (ruff, mypy, 45 testów) rc=0

### F4 — Hook przed commitem sprawdza drzewo robocze, nie zawartość commita

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Safety & Quality
- **Location**: .githooks/pre-commit:6, :20-22
- **Detail**: Komentarz: „The checks read the working tree, not only the staged snapshot.” Scenariusz: do indeksu trafia plik z błędem mypy, poprawka zostaje tylko w drzewie roboczym; hook przechodzi, a commit zawiera kod, który nie przechodzi mypy. Repo nie ma CI. Odwrotnie: niedokończona praca w drzewie blokuje commit poprawnych zmian. `change.md:16` opisuje mechanizm, ale nie nazywa tego skutku jako przyjętego.
- **Fix A**: Hook kopiuje stan indeksu (`git checkout-index -a --prefix=<katalog w repo, ignorowany>/`) i uruchamia ruff i mypy na tej kopii w kontenerze.
  - Strength: Hook sprawdza dokładnie to, co trafi do commita.
  - Tradeoff: Bardziej złożony hook; kopia musi leżeć w repo, bo tylko repo jest montowane do kontenera.
  - Confidence: MED — wymaga sprawdzenia, czy mypy z `mypy_path` i `explicit_package_bases` działa na kopii.
  - Blind spot: Czas hooka przy kopii całego indeksu.
- **Fix B ⭐ Recommended**: Wpisać skutek do „Siła testów: przyjęte luki” w `change.md` jako decyzję właściciela.
  - Strength: Projekt ma jednego dewelopera, a pełny przebieg `ha-test` jest bramką przed Pi (`CLAUDE.md`); zero nowej złożoności.
  - Tradeoff: Częściowe dodawanie zmian do commita dalej może przepuścić błąd typów do historii.
  - Confidence: HIGH — luka jest znana i ograniczona do świadomego częściowego stage'owania.
  - Blind spot: Gdy dojdzie CI albo drugi deweloper, warunek przestaje obowiązywać.
- **Decision**: ACCEPTED (Fix B) — decyzja właściciela 2026-12-15, wpis w `change.md`, „Siła testów: przyjęte luki”

### F5 — Obraz `ha-test` nie jest przebudowywany i bywa pobierany z rejestru

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: docker-compose.yaml:54-61 (usługa `ha-test`), .githooks/pre-commit:17
- **Detail**: Usługa ma `build:` i `image: termostat/ha-test:2026.12.2`, bez `pull_policy`. (1) Po zmianie pinu ruff/mypy w `pyproject.toml` obraz o tym samym tagu istnieje, więc `run` go nie przebudowuje: hook sprawdza commit starymi narzędziami; rozjazd łapie dopiero pytest, którego hook nie uruchamia. (2) Gdy obrazu nie ma lokalnie (świeży klon, prune, nowy tag), Compose najpierw próbuje pobrać `docker.io/termostat/ha-test:<tag>`, a dopiero potem buduje — potwierdzone próbą na Docker Compose v5.1.3 („Pulling … authorization failed … Building”). Gdyby taki obraz istniał w rejestrze, hook uruchomiłby cudzy obraz z repo (w tym `.git`, `.dev/`) zamontowanym do zapisu. Skutek (2) jest prawdopodobny: nie sprawdzono, czy przestrzeń `termostat` na Docker Hub jest zajęta.
- **Fix**: Dodać `pull_policy: build` do usługi `ha-test`: Compose nigdy nie pobiera obrazu, a przy każdym `run` buduje go z pamięci podręcznej warstw (pełna instalacja tylko po zmianie `pyproject.toml`).
- **Decision**: FIXED (Fix) — `pull_policy: build` w `docker-compose.yaml` (usługa `ha-test`); `run` pokazuje „Building”, bez „Pulling”; budowa z pamięci podręcznej trwa poniżej 1 s; pełny przebieg rc=0, 45 testów

### F6 — Filtr hooka nie widzi przeniesienia pliku poza `custom_components/` i `tests/`

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: .githooks/pre-commit:11-12
- **Detail**: Przy wykrytej zmianie nazwy `git diff --cached --name-only` podaje tylko ścieżkę docelową (sprawdzone w repo próbnym: `git mv tests/a.py other/a.py` daje tylko `other/a.py`). Commit przenoszący moduł integracji poza te katalogi psuje importy, a hook kończy się kodem 0 bez ruff i mypy.
- **Fix**: Dodać `--no-renames` do `git diff --cached --name-only --diff-filter=ACMRD`; ścieżka źródłowa pojawi się jako usunięcie i filtr ją złapie.
- **Decision**: FIXED (Fix) — `--no-renames` w `.githooks/pre-commit:11`; próba w repo próbnym: `git mv tests/a.py other/a.py` bez opcji pomija sprawdzenie, z opcją je uruchamia; pełny hook na kopii indeksu (ruff, format, mypy) rc=0

### F7 — Roadmapa nadal mówi, że F-01 czeka na decyzję o wersji HA

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/foundation/roadmap.md:338
- **Detail**: Tabela przekazania do backlogu: F-01 „Czeka na decyzję o wersji HA w obrazach testowych”. Plan („Key Discoveries”) wymienia `roadmap.md:338` wśród miejsc, które ta zmiana rozstrzyga, a intencja zmiany 5 to, żeby kolejne kawałki nie czytały luki jako otwartej. Brak tej poprawki (MISSING).
- **Fix**: Zmienić notatkę F-01 w `roadmap.md:338` na rozstrzygnięcie (testy na 2026.12.2, minimum 2026.12.0); statusu kawałka nie ruszać — robi to archiwizacja.
- **Decision**: FIXED (Fix) — `roadmap.md:338`: „Wersja HA rozstrzygnięta 2026-12-14: testy na 2026.12.2, minimum integracji 2026.12.0”

### F8 — Testy ręczne 1.9–1.13 odhaczone bez raportu w repo

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Success Criteria
- **Location**: context/changes/integration-skeleton/plan.md:330-334
- **Detail**: Plan wymaga raportu subagenta-testera z przebiegu w panelu testowego HA. W folderze zmiany ani w `change.md` raportu nie ma. Ślady poza gitem: kopia konfiguracji `.dev/ha-dev/config.bak-2026-12-14` (`.HA_VERSION` 2026.10.4; bez pliku sumy kontrolnej wymaganej w kroku wdrożeniowym 1), konfiguracja na 2026.12.2, dziennik startu bez błędów `predictive_regulator` (wspiera 1.9), `core.config_entries` bez wpisu domeny (pasuje do usunięcia, 1.13). Dla 1.10–1.12 (dodanie z panelu, komunikat o jednym wpisie, brak encji i zgłoszeń) śladu nie ma.
- **Fix A ⭐ Recommended**: Subagent-tester w Chrome powtarza kroki 1.10–1.13 na `localhost:18123` i raport trafia do folderu zmiany.
  - Strength: Daje dowód wymagany przez plan i `CLAUDE.md` (test w panelu testowego HA przed Pi).
  - Tradeoff: Kilkanaście minut pracy testera i start `ha-dev`.
  - Confidence: HIGH — ścieżka jest opisana w planie, środowisko istnieje.
  - Blind spot: Suma kontrolna kopii z kroku 1 nie da się już odtworzyć dla stanu sprzed migracji, jeśli kopia była modyfikowana.
- **Fix B**: Odznaczyć 1.10–1.12 i oznaczyć je jako niezweryfikowane w `change.md`.
  - Strength: Uczciwy stan bez dodatkowej pracy.
  - Tradeoff: Zmiana nie spełnia kryteriów ręcznych planu; archiwizacja się wstrzyma.
  - Confidence: HIGH.
  - Blind spot: None significant.
- **Decision**: FIXED (Fix A) — subagent-tester w Chrome na `localhost:18123` (obraz 2026.12.2): 1.10–1.13 zaliczone, 0 linii ERROR; raport `context/changes/integration-skeleton/evidence/manual-panel-test-2026-12-15.md`. Niesprawdzone: cykl (log tylko DEBUG), zachowanie po restarcie HA z istniejącym wpisem.

### F9 — Hook startuje kontener trzy razy i traci pamięć podręczną mypy

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: .githooks/pre-commit:20-22, docker-compose.yaml:68-70
- **Detail**: Trzy osobne `run --rm` z obrazem ok. 3,8 GB; `MYPY_CACHE_DIR` w `/tmp` kontenera znika z `--rm`, więc każdy commit analizuje typy HA od zera. Czasu nie mierzono.
- **Fix**: Jedno `run … sh -c 'ruff check … && ruff format --check … && mypy …'` i pamięć podręczna na nazwanym wolumenie Compose (pliki nadal poza repo); przed zmianą zmierzyć czas.
- **Decision**: FIXED (Fix) — hook startuje kontener raz; pamięć podręczna mypy i ruff na wolumenie `ha-test-cache` (`/cache`). Czas hooka: 28 s przed, 1,6–1,8 s po (pierwszy przebieg 26 s buduje pamięć). Próba z błędem typu: mypy rc=1. Pełny przebieg `ha-test` rc=0, 45 testów; w repo brak plików pamięci podręcznej.

### F10 — Zmiana reguły repo bez wzmianki w notatkach zmiany

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: .claude/rules/integracja-ha.md:45
- **Detail**: Zdanie o prek zastąpiono zdaniem o zwykłym hooku gita. Plan nie wymienia tego pliku; `change.md` opisuje decyzję („Hooki przed commitem”), ale nie samą edycję reguły. Nowa reguła zgadza się z kodem.
- **Fix**: Dopisać w `change.md`, że decyzja zmieniła `.claude/rules/integracja-ha.md`, `tech-stack.md` i `stack-assessment.md`.
- **Decision**: FIXED (Fix)

### F11 — `explicit_package_bases = true` bez opisu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Scope Discipline
- **Location**: pyproject.toml:35
- **Detail**: Ustawienie spoza planu i spoza listy odstępstw w `change.md`. Dotyczy tylko rozpoznawania modułów, sprawdzeń nie osłabia.
- **Fix**: Dopisać jedną linię do „Odstępstwa implementacji od planu” w `change.md`.
- **Decision**: FIXED (Fix) — wpis w `change.md` razem ze zmianami z przeglądu (F5, F6, F9)

### F12 — Zmienna `HA_TEST_MEM_LIMIT` bez wiersza w krokach wdrożeniowych

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: docker-compose.yaml:65
- **Detail**: `mem_limit: ${HA_TEST_MEM_LIMIT:-1500m}` — nowy odczyt zmiennej środowiskowej; ma wartość domyślną, więc żadna czynność nie jest wymagana.
- **Fix**: Wspomnieć zmienną w kroku wdrożeniowym 2 planu albo w komentarzu nagłówka `docker-compose.yaml`.
- **Decision**: FIXED (Fix) — komentarz nagłówka `docker-compose.yaml` opisuje `HA_TEST_MEM_LIMIT`; zdanie o ręcznej przebudowie obrazu zastąpione opisem budowy przy każdym uruchomieniu

### F13 — Filtr hooka nie ma testu automatycznego

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Success Criteria
- **Location**: .githooks/pre-commit:11-14
- **Detail**: Pomyłka w wyrażeniu filtra sprawi, że hook przestanie sprawdzać commity integracji, a wynik nadal będzie 0. Kryterium 1.6 sprawdzono raz ręcznie; w tym przeglądzie hook przy pustym indeksie zakończył się na filtrze.
- **Fix**: Test w `tests/test_package.py`, który podaje filtrowi przykładowe listy ścieżek (w tym usunięcie i przeniesienie z F6) i sprawdza decyzję.
- **Decision**: FIXED (Fix) — `tests/test_package.py`: `test_hook_filter_selects_integration_paths` (9 ścieżek) i `test_hook_lists_staged_paths_without_rename_detection`; cztery celowe usterki hooka (brak `--no-renames`, brak `tests/`, brak końca wzorca przy `pyproject.toml`, brak początku wzorca) dają po jednym błędzie testu; pełny przebieg rc=0, 55 testów. Test nie uruchamia gita.

### F14 — Punkty Progress bez SHA commita

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Plan Adherence
- **Location**: context/changes/integration-skeleton/plan.md:319-334
- **Detail**: Konwencja Progress każe dopisać ` — <sha>` przy odhaczonym kroku; żaden z 1.1–1.13 go nie ma. Przegląd musiał przyjąć bazę z historii.
- **Fix**: Dopisać ` — b951fd6` przy krokach 1.1–1.8 (i przy ręcznych po F8).
- **Decision**: FIXED (Fix) — ` — b951fd6` przy 1.1–1.8; przy 1.9–1.13 dodatkowo odnośnik do raportu testera

### F15 — Nowa reguła commitów przeczy reszcie CLAUDE.md i skryptowi scalania

- **Severity**: ⚠️ WARNING
- **Impact**: 🔎 MEDIUM — real tradeoff; pause to reason through it
- **Dimension**: Architecture
- **Location**: CLAUDE.md:7, :16, :18, :28; .claude/skills/scal-do-main/scripts/scal.sh:33, :139, :142
- **Origin**: delta
- **Detail**: Po F2 `CLAUDE.md:18` mówi, że projekt nie ma systemu zadań i pracę prowadzi roadmapa. Zostały zdania: `:7` (źródło prawdy: backlog i tickety `PM-n`), `:16` („Backlog prowadzi PM. Praca poza zakresem ticketu wraca do operatora”), `:28` (kryteria akceptacji ticketu). Śledzony skill `scal-do-main` zatrzymuje scalanie gałęzi bez numeru `PM-NNN` („brak numeru PM-NNN … nie spełni PD-7”), więc gałąź z commitami w nowym formacie nie da się scalić tym skillem.
- **Fix**: Dostosować `CLAUDE.md:7`, `:16`, `:28` do modelu z roadmapą i przestawić `scal.sh` oraz `SKILL.md` na format `<typ>(<identyfikator zmiany>): <tytuł>` (albo wycofać skill).
- **Decision**: FIXED (inaczej, decyzja właściciela 2026-12-15: bez zmian w skillach) — `CLAUDE.md` dostosowany do roadmapy w liniach o źródłach prawdy, zakresie pracy i definicji ukończenia; reguła commitów mówi wprost, że `scal-do-main` wymaga jeszcze `PM-NNN` i zatrzyma scalenie, a format wyznacza reguła, nie skill. Skill `scal-do-main` bez zmian (świadomie).

### F16 — Hook: `sh -c` bez przerwania na błędzie, testy sprawdzają tylko tekst

- **Severity**: ⚠️ WARNING
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: .githooks/pre-commit:17-21; tests/test_package.py (testy hooka)
- **Origin**: delta
- **Detail**: Po F9 trzy narzędzia biegną w jednym `sh -c '… && … && …'`. Bez `-e` błąd ruff przechodzi, gdy ktoś przeformatuje blok i zgubi `&&` — wcześniej trzy osobne `run` pod `set -eu` były na to odporne. Testy z F13 przechodzą zielono na hooku z odwróconym `if !`, bez `&&`, z dopisanym `-M` po `--no-renames` i bez `exit 0` (próby mutacyjne recenzenta delta). Próba zachowania z atrapą `docker` potwierdziła, że obecny hook zwraca 1 przy błędzie każdego narzędzia i 125 przy błędzie dockera.
- **Fix**: `sh -ec` zamiast `sh -c` w hooku; opcjonalnie test zachowania hooka w kontenerze (tymczasowe repo, atrapa `docker` na `PATH`, kody wyjścia).
- **Decision**: FIXED (Fix, bez testu zachowania) — `sh -ec` w `.githooks/pre-commit`; próba: błąd ruff bez `&&` daje rc=0 pod `sh -c` i rc=1 pod `sh -ec`; hook na kopii indeksu rc=0; pełny przebieg `ha-test` rc=0, 55 testów. Testy hooka nadal sprawdzają tylko tekst (świadome).

### F17 — Zbędne instrukcje ręcznej przebudowy obrazu

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Pattern Consistency
- **Location**: .githooks/pre-commit:5; context/changes/integration-skeleton/plan.md:300
- **Origin**: delta
- **Detail**: Po `pull_policy: build` hook i krok wdrożeniowy 2 nadal każą ręcznie budować obraz po zmianie grupy testowej. Komenda działa, ale krok nie jest już potrzebny.
- **Fix**: Usunąć albo przeformułować obie wzmianki.
- **Decision**: FIXED (follow-up, 2026-12-15)

### F18 — Pierwsza budowa po wyczyszczeniu pamięci budowania wymaga sieci

- **Severity**: 💡 OBSERVATION
- **Impact**: 🏃 LOW — quick decision; fix is obvious and narrowly scoped
- **Dimension**: Safety & Quality
- **Location**: docker-compose.yaml:65
- **Origin**: delta
- **Detail**: Z `pull_policy: build` po `docker builder prune` (albo automatycznym sprzątaniu) hook robi pełne `uv pip install` z PyPI; bez sieci commit się zatrzyma, choć obraz leży lokalnie. Prawdopodobne: nie sprawdzano, bo wymagałoby czyszczenia pamięci budowania.
- **Fix**: Jedno zdanie w nagłówku `docker-compose.yaml` albo świadome przyjęcie.
- **Decision**: FIXED (follow-up, 2026-12-15)

## Świadome decyzje

- **F4 — Hook przed commitem sprawdza drzewo robocze, nie zawartość commita** · ACCEPTED · Why: jeden deweloper; pełny przebieg `ha-test` jest bramką przed Pi (decyzja właściciela 2026-12-15) · Evidence: `.githooks/pre-commit:6` komentarz „The checks read the working tree, not only the staged snapshot.”; `change.md`, „Siła testów: przyjęte luki” · Valid while: projekt ma jednego dewelopera, nie ma CI, a przed Pi obowiązuje pełny przebieg `ha-test`
- **F15 — Skill scalania nadal wymaga numerów PM-NNN** · ACCEPTED (część o skillu) · Why: właściciel nie zmienia skilli; `CLAUDE.md` opisuje rozjazd · Evidence: `.claude/skills/scal-do-main/scripts/scal.sh:33` `stop "brak numeru PM-NNN …"`; `CLAUDE.md:18` · Valid while: nikt nie scala gałęzi skillem `scal-do-main`
- **F16 — Testy hooka sprawdzają tekst, nie zachowanie** · ACCEPTED (część o teście zachowania) · Why: właściciel wybrał samo `sh -ec`; test z atrapą dockera to większa praca · Evidence: `tests/test_package.py` testy `test_hook_*` czytają tekst hooka; próba mutacyjna recenzenta delta: odwrócone `if !`, dopisane `-M`, usunięte `exit 0` przechodzą zielono · Valid while: hook zmienia się rzadko, a pełny przebieg `ha-test` jest bramką przed Pi

Pozostałe drobne: `change.md` ma `status` inny niż `archived` (zamyka archiwizacja); `plan-brief.md` nadal mówi o prek (plik spoza zakresu, z commitu planu); status F-01 `blocked` w `roadmap.md:39` i `:97` zmienia archiwizacja zgodnie z planem.

## Pokrycie reguł mapy

| ID reguły | Przegląd | SHA sprawdzenia | Dowód |
|---|---|---|---|
| N1 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/__init__.py:48` (egzekucja); `tests/test_version.py:27` test_is_supported_ha_version (klasy: 2026.12.0, 2026.12.0b1, 2026.9.5, 2026.12.10, 2026.10.4); `tests/test_init.py:163` test_too_old_ha_does_not_start_and_reports_issue |
| N2 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/__init__.py:56` (egzekucja); `tests/test_init.py:226` test_successful_start_deletes_earlier_issue (klasa: zgłoszenie zwykłe i zignorowane); `tests/test_init.py:261` test_repeated_version_check_keeps_one_issue |
| N4 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/__init__.py:87` (egzekucja); `tests/test_init.py:57` test_cycle_runs_once_per_interval (klasy: 4:59, interwał, trzy interwały); `tests/test_init.py:127` test_reload_starts_new_counter_with_single_timer |
| N9 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `pyproject.toml:26` (egzekucja); `tests/test_package.py:210` test_mypy_forbids_dynamic_types (klasa: brak flagi); `tests/test_package.py:277` test_type_ignores_are_documented_any_exceptions |
| N8 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | brak dowodu: uwaga F4 |
| N6 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/const.py:10` (egzekucja); `tests/test_package.py:83` test_compose_image_tag_matches_ha_of_image (klasa: tag różny od HA w obrazie); `tests/test_package.py:105` test_hacs_minimum_equals_code_minimum |
| N3 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/manifest.json:12` (egzekucja); `tests/test_config_flow.py:35` test_user_flow_creates_single_empty_entry (klasa: drugi przepływ, kod single_instance_allowed) |
| N5 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | `custom_components/predictive_regulator/__init__.py:80` (egzekucja); `tests/test_init.py:105` test_unload_stops_cycle_and_drops_runtime_data (klasa: po wyładowaniu brak runtime_data); `tests/test_init.py:82` test_no_entities_and_no_issue_after_cycle |
| N7 | całość | b951fd6827f0f0441e07d0475c484d8e4de38488 | brak dowodu: nie sprawdzono: limit |
