# Uwagi z przeglądów odłożone na później

## Faza 3 (`reviews/impl-review-phase-3.md`)

- [x] F4 — Test konta systemowego odtwarza tylko konto chmury, nie konto Supervisora (Origin: delta). Domknięte w przeglądzie całości.
- [x] F5 — Inne miejsca planu nie wymieniają dwóch nowych odmów akcji (Origin: delta). Domknięte w przeglądzie całości: uzupełnione opisy akcji, bez zmiany treści odhaczonego kryterium 3.5.

## Faza 5 (`reviews/impl-review-phase-5.md`)

- [x] F8 — Zbieg zajętej nazwy z usuniętą strefą albo obiegiem nie ma testu (Origin: delta). Domknięte w przeglądzie całości.
- [x] F9 — Opis reguły urządzeń nie mówi, że formularz i model podają inny zbiór stref (Origin: delta). Domknięte w przeglądzie całości.

## Cała zmiana (`reviews/impl-review.md`)

- [ ] F16 — Test pustej nazwy nie obejmuje zgłoszenia o kilku brakujących urządzeniach (Origin: delta)
- [ ] F17 — Urządzenie usunięte przy otwartym formularzu pomieszczenia znika bez słowa, gdy zapis zatrzymał inny błąd (Origin: delta)

## Życzenia z testów w panelu

Żadne nie jest błędem względem planu ani PRD. Źródło: `evidence/manual-panel-test-phase*.md`.

- [ ] Odmowa w formularzu pomieszczenia nie mówi, który zawór lub czujnik jest zajęty i przez które pomieszczenie (faza 5)
- [ ] Lista urządzeń w formularzu pomieszczenia nie pokazuje rodzaju urządzenia (faza 5)
- [ ] Przy dodawaniu urządzenia rodzaj „Valve switch” jest zaznaczony z góry, a rodzaju nie da się potem zmienić (faza 4)
- [ ] Zgłoszenie o usuniętym urządzeniu podaje tylko liczbę, bo usunięte urządzenie nie ma już nazwy (faza 6)
- [ ] Teksty integracji są tylko po angielsku (fazy 2–6)
- [ ] Integracji nie uruchomiono na Home Assistant 2026.12.0, czyli na deklarowanej wersji minimalnej (przeglądy faz 4 i 5)
