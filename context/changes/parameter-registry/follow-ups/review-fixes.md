# Uwagi z przeglądów odłożone na później

## Faza 4 (`reviews/impl-review-phase-4.md`)

- [x] F17 — Dwie funkcje formularza domu wymagają zmiany, zanim użyje ich formularz strefy (Origin: delta). Trasa: faza 5. Strefa uszkodzona w całości nie ma nazwy parametru na liście uszkodzonych, więc `_damage_marks` nie zaznacza dla niej żadnego pola, a zapis dowolnej grupy zdejmuje ją z listy. `_error_key` dopisuje `_zone` do każdego błędu strefy, a dla zwykłych pomyłek (`not_a_number_zone`, `out_of_bounds_zone`, `not_on_step_zone`, `reversed_range_zone`, `incomplete_range_zone`) nie ma tekstu. Test pustego pola po odmowie w `_refilled` też należy do formularza strefy.
- [x] Komentarz przy `ZONE_PARAMETER_ERRORS` w `const.py` mówi, że każdy z tych błędów może znaleźć zmiana domu, a błędu granicy bezpieczeństwa strefy zmiana domu nie da nigdy. Trasa: faza 5, w której formularz strefy użyje tego tekstu. Zdanie zgodne z kodem: „The errors of the registry that have a second text, which names a zone.”
