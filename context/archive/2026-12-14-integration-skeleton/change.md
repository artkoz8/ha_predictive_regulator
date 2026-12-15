---
change_id: integration-skeleton
title: Integration skeleton
status: archived
created: 2026-12-14
updated: 2026-12-15
archived_at: 2026-12-15T10:27:19Z
---

## Notes

<!-- Free-form notes for this change: links, ad-hoc context, decisions that don't belong in research/frame/plan. -->

### Hooki przed commitem (2026-12-14)

Decyzja właściciela: bez prek i innych narzędzi na komputerze dewelopera. Kontrolę przed commitem robi zwykły hook gita `.githooks/pre-commit` (ruff check, ruff format --check, mypy w kontenerze `ha-test`), włączany raz w klonie przez `git config core.hooksPath .githooks`. Hook uruchamia się tylko przy zmianach w `custom_components/`, `tests/` albo `pyproject.toml` i sprawdza drzewo robocze, nie samą zawartość indeksu.

Decyzja zmieniła regułę repo `.claude/rules/integracja-ha.md` (sekcja „Narzędzia”: zwykły hook gita zamiast prek) oraz opisy narzędzi w `context/foundation/tech-stack.md` i `context/foundation/stack-assessment.md`.

### Odstępstwa implementacji od planu (2026-12-14)

- mypy: override `homeassistant.*` ma też `ignore_errors = true`, bo `follow_imports = "silent"` nie wycisza plików `.pyi` HA (`util/hass_dict.pyi`, `util/event_type.pyi`, `util/signal_type.pyi`: 16 błędów `explicit-any`).
- mypy: nowy override `pytest_homeassistant.*` (`follow_untyped_imports`, `follow_imports = "silent"`, `ignore_errors`), bo pakiet nie ma `py.typed`.
- `async_setup(hass, config: Mapping[str, object])` zamiast `ConfigType` (`dict[str, Any]`), a `async_step_user(user_input: Mapping[str, object] | None)`: szerszy parametr jest zgodny z nadpisywaną metodą i trzyma `Any` poza sygnaturą.
- Krok `user` tworzy wpis od razu, bez formularza; tekst `config.step.user` w `en.json` nie jest pokazywany. Formularz potwierdzenia wniósłby wyniki `async_show_form`/`async_configure` spoza zamkniętej listy wyjątków `Any`.
- Fikstury jako `@pytest.fixture()` z nawiasami: goły dekorator łamie `disallow_any_expr`.
- Rozmiar PNG w teście czytany przez `int.from_bytes`, bo `struct.unpack` zwraca `Any`.
- Decyzja właściciela: ruff i mypy przypięte dokładnie (`ruff==0.17.7`, `mypy==2.4.1`); test pilnuje, że piny grupy testowej równają się wersjom w obrazie.
- Testy `docker-compose.yaml` czytają YAML przez `annotatedyaml` (typowana nakładka HA na PyYAML), bo PyYAML w obrazie nie ma typów.
- mypy: `explicit_package_bases = true`, żeby katalogi `custom_components` i `tests` dawały nazwy modułów od korzenia repo. Sprawdzeń typów nie osłabia.
- Z przeglądu implementacji (2026-12-15):
  - usługa `ha-test` ma `pull_policy: build`: obraz jest zawsze budowany lokalnie z pamięci podręcznej warstw i nigdy nie jest pobierany z rejestru, więc zmiana grupy testowej działa bez ręcznej przebudowy;
  - hook filtruje pliki z `--no-renames`, więc przeniesienie pliku poza `custom_components/` albo `tests/` też uruchamia sprawdzenie;
  - hook startuje kontener raz dla ruff, formatu i mypy, a pamięć podręczna mypy i ruff leży na wolumenie Dockera `ha-test-cache` poza repo (czas hooka z ok. 28 s do ok. 2 s).

### Plan a obraz HA 2026.12.2 (2026-12-14)

- Komunikat „Integration failed to initialize.” jest w `setup.py:582` (plan: 581) i idzie przez pomocnika z `setup.py:413`, który tworzy też powiadomienie o błędzie konfiguracji.
- `FlowResult.data_schema` ma typ `probatio.Schema` (`data_entry_flow.py:16`, probatio 0.13.0); voluptuous 0.16.0 też jest w obrazie.
- `issue_registry.async_delete` ma od 2026.12.2 opcję `defer_to_refresh`; bez niej usuwa od razu, czego używamy.

### Siła testów: przyjęte luki (2026-12-14)

Zimna recenzja mutacyjna: 55 błędnych implementacji, 45 złapanych. Trzy ważne luki (klucz tłumaczenia zgłoszenia ze stałej, tagi obrazów HA w `docker-compose.yaml`, nadpisania mypy) zamyka ta zmiana. Właściciel przyjął bez testu:

- strefa czasowa `last_cycle_at`: porównanie z `utcnow()` przechodzi także dla czasu lokalnego z przesunięciem;
- log debug w cyklu nie jest sprawdzany;
- zakaz `DataUpdateCoordinator` nie ma testu;
- komentarz `# mypy:` w pliku testu wyłącza sprawdzenia bez wykrycia;
- wyjątek `# type: ignore[misc]  # Any from HA API:` nie jest ograniczony do zamkniętej listy miejsc;
- test zakazu `hass.data` szuka tylko tej pisowni.

Z przeglądu implementacji (2026-12-15) właściciel przyjął:

- hook przed commitem sprawdza katalog roboczy, nie zawartość commita, więc przy częściowym dodaniu zmian do commita błąd ruff albo mypy może przejść. Ważne, dopóki projekt ma jednego dewelopera, nie ma CI i przed Pi obowiązuje pełny przebieg `ha-test`.
