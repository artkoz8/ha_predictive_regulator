---
change_id: input-sources
title: Swappable input sources with fallback order and freshness (S-03)
status: archived
created: 2026-12-24
updated: 2026-12-26
archived_at: 2026-12-26T22:03:00Z
---

## Notes

Poprowadź zmianę S-03 z context/foundation/roadmap.md (FR-007, FR-008) od początku. Folderu zmiany jeszcze nie ma.
Wiążący jest docs/adr/0001-podmienialne-zrodla-wejsc.md: świeżość liczona z czasu raportu, a blokada przyjmuje tylko wartości zmierzone.
Dopuszczalny wiek odczytu czujnika należy do tej zmiany (odłożony z parameter-registry, context/archive/2026-12-23-parameter-registry/plan.md, wiersze 130 i 200).
Do rozstrzygnięcia z właścicielem przed planem: progi jakości i świeżości, reguła przełączania i powrotu do wyższego źródła, czy pomiar czynnika może zasilać blokadę.
Poza zakresem: sterowanie zaworem (S-04) i liczenie wartości wirtualnych (S-09).
