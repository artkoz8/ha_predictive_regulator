# Szkielet integracji z testami w kontenerze — skrót planu

> Pełny plan: `context/changes/integration-skeleton/plan.md`

## Co i po co

Pierwszy kod produktu: integracja Home Assistant `predictive_regulator`, która ładuje się w testowym HA z pustego wpisu, sama sprawdza wersję HA i uruchamia własny cykl niezależny od encji. Testy, lint, typy i hassfest działają w kontenerach. Bez tej ścieżki weryfikacji nie da się sprawdzić żadnego kolejnego kawałka roadmapy.

## Punkt wyjścia

Repo nie ma kodu Pythona. `docker-compose.yaml` ma usługi na HA 2026.10.4, a oficjalny pakiet testowy `pytest-homeassistant` istnieje dopiero od HA 2026.11. Na obrazie 2026.12.2 próbny szkielet przeszedł testy, ale instalacja pakietu wymaga `--index-strategy unsafe-best-match`.

## Stan docelowy

Integrację da się dodać w testowym HA 2026.12.2 jako jeden wpis, a pusty cykl biegnie co 5 minut. Na HA starszym niż 2026.12.0 integracja nie startuje i pokazuje zgłoszenie w Naprawach. Jedna komenda w kontenerze uruchamia ruff, mypy strict i pytest, hassfest przechodzi, a prek pilnuje lintu i typów przed commitem.

## Kluczowe decyzje

| Decyzja | Wybór | Dlaczego | Źródło |
|---|---|---|---|
| Wersja HA w testach | nowa usługa testowa i `ha-dev` na 2026.12.2; usługi pomiarowe zostają na 2026.10.4 | najnowsze stabilne HA z pakietem testowym, a pomiary dalej porównywalne z Pi | Plan |
| Minimum integracji | 2026.12.0 | deklarowane minimum to wersja sprawdzona testami | Plan |
| Domena | `predictive_regulator`, nazwa „Predictive Regulator” | angielska jak kod, niezależna od roboczej nazwy produktu | Plan |
| Za stary HA | błąd w dzienniku, zgłoszenie w Naprawach, setup zwraca False | powód widoczny w panelu bez czytania logów | Plan |
| Cykl | stała 5 min, pusty przebieg z licznikiem w pamięci | nie przesądza parametrów, które ustawi rejestr parametrów | Plan |
| Narzędzia | ruff, mypy strict bez typów dynamicznych (zakaz `Any` także z API HA), pytest, hassfest w kontenerze, prek przed commitem; ruff i mypy tylko na integracji i testach | reguły projektu wymagają ich od pierwszego kodu; zakaz `Any` i zakres to decyzje właściciela z przeglądu planu | Plan |
| Testowe HA | kopia konfiguracji, potem aktualizacja w miejscu | konto testowe zostaje, powrót przez kopię | Plan |
| Adresy w manifeście | repo `github.com/artkoz8/ha_predictive_regulator`, `codeowners` puste | właściciel założył repo | Plan |
| Luki mapy zmiany | 7 luk rozstrzygniętych odczytem kodu HA 2026.12.2 i decyzjami | m.in. cykl przeżywa wyjątek, zgłoszenie w Naprawach jest nietrwałe | Plan |
| Liczba faz | jedna | szkielet jest mały | Plan |

## Zakres

**W zakresie:**
- usługi `ha-test` i `hassfest`, `ha-dev` na 2026.12.2;
- `pyproject.toml` i konfiguracja prek;
- integracja (manifest, `hacs.json`, setup, config flow, tłumaczenia, ikona) i testy reguł;
- wpis decyzji o wersji HA w `tech-stack.md` i `roadmap.md`.

**Poza zakresem:**
- konfiguracja instalacji, parametry, sterowanie, magazyn danych, panel i akcje;
- push, CI i akcja HACS;
- aktualizacja produkcji;
- zmiana usług pomiarowych.

## Podejście

Usługa testowa to obraz budowany z obrazu Pi 2026.12.2 z pakietami testowymi z grupy uv. Testy idą przez publiczne interfejsy HA: wpisy konfiguracji, rejestr zgłoszeń i przesuwanie czasu. Wersję sprawdza czysta funkcja na AwesomeVersion w `async_setup`. Stan wpisu leży w typowanym `runtime_data`, a timer jest rejestrowany przez `entry.async_on_unload`. Testowe HA montuje integrację z repo tylko do odczytu.

## Fazy

| Faza | Co dostarcza | Główne ryzyko |
|---|---|---|
| 1. Szkielet integracji z testami w kontenerze | środowisko, narzędzia, integracja z testami, hassfest, test ręczny | instalacja pakietu testowego w obrazie HA i limit pamięci usługi testowej |

**Warunki wstępne:** obrazy 2026.12.2 pobrane (są); zgoda na instalację prek na Macu; kopia konfiguracji testowego HA przed jego aktualizacją.
**Szacowany nakład:** jedna sesja implementacji.

## Otwarte ryzyka i założenia

- Produkcja (2026.10.4) jest poniżej minimum: przed uruchomieniem u właściciela trzeba ją zaktualizować do ≥ 2026.12.0. To osobna operacja za zgodą.
- Pin `pytest-homeassistant` i tag obrazu muszą zmieniać się razem. Pilnuje tego test spójności, a rozjazd kazałby uv doinstalować inne HA.
- Akcja HACS nie jest sprawdzana, dopóki nie ma CI na GitHubie.
- Sonda z wcześniejszych pomiarów w testowym HA może logować błędy na 2026.12.2. Nie dotyczą one tej zmiany.

## Kryteria sukcesu (skrót)

- Integracja dodana w testowym HA 2026.12.2, jeden wpis, brak encji, cykl biegnie.
- Testy reguł, ruff, mypy strict i hassfest przechodzą w kontenerach.
- Na za starym HA integracja nie startuje i pokazuje zgłoszenie w Naprawach (potwierdzone testem automatycznym).
