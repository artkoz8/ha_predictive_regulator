<!-- PRE-MR-REPORT -->
# Samoprzegląd przed MR: input-sources

- **Werdykt**: POMINIĘTY
- **Powód**: praca wprost na gałęzi docelowej main
- **Data**: 2026-12-26
- **HEAD**: f647714c635b4a7a2321e21cb20e976337c98bdc · gałąź `main` · repo /Users/artkoz8/Projects/HA/termostat
- **Cel**: `main` · źródło: argument
- **Bramki**: bramki: pominięte (repo nie ma pliku pre-push)

## Czego nie sprawdzono
Całej gałęzi: samoprzegląd pominięty, bo praca wprost na gałęzi docelowej main. Przegląd implementacji zostaje jedynym przeglądem kodu tej zmiany.

## Kontrole przed MR
- kontrole przed MR: 2026-12-26 21:54 · HEAD f647714 · drzewo 880cee97
- numery ADR i migracji wolne: niesprawdzone (brak gałęzi zdalnych origin/* (refy nie były pobrane)) · ostatni git fetch: 2026-12-23 08:40
- samoprzegląd aktualny dla HEAD: pominięty (praca wprost na gałęzi docelowej main)
- opis MR zgodny z mr-opis.md: niesprawdzone: brak dostępu do systemu MR (brak konfiguracji systemu MR (klucz 10x-system-mr))
- fakty planu (plik:linia) w drzewie HEAD: brakuje 134 z 140: plan.md:13 `R/__init__.py:316` (brak pliku); plan.md:14 `R/models.py:79` (brak pliku); plan.md:14 `R/installation.py:111` (brak pliku); plan.md:15 `R/installation.py:303` (brak pliku); plan.md:16 `R/installation.py:195` (brak pliku); … (razem 134)
- reguły mapy z dowodem przeglądu implementacji: N1, N2, N3, N4, N5, N6, N7, N8, N9, N10, N11, N12, N13, N14, N15, N16, N17, N18, N19, N20, N21, N22, N23, N24, N25, N26 · wprowadzane bez dowodu: brak
- kroki wdrożeniowe: brak
- odwołania z plików zmiany do plików nieśledzonych albo poza repo: 30: analysis.md:20 .dev/pm/smart-regulator-temperatury/PM-032_wynik.md (nieśledzony); analysis.md:20 .dev/pm/smart-regulator-temperatury/backlog/PM-036.md (nieśledzony); analysis.md:67 pytania.md (nieśledzony); analysis.md:134 .dev/pm/smart-regulator-temperatury/PM-033_wynik.md (nieśledzony); analysis.md:162 .dev/pm/smart-regulator-temperatury/project_memory.md (nieśledzony); … (razem 30)
- gałąź względem origin/main: przed o 6 · ostatni git fetch: 2026-12-23 08:40
