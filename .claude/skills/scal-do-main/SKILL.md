---
name: scal-do-main
description: Scala bieżącą gałąź do lokalnego main wg PD-8. Przy więcej niż jednym commicie robi squash, przy jednym zwykły merge. Bez push i bez usuwania gałęzi.
disable-model-invocation: true
allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/scal.sh)
disallowed-tools: Edit Write NotebookEdit
---

Uruchom to jedno polecenie, bez dopisków i przekierowań:

`${CLAUDE_SKILL_DIR}/scripts/scal.sh`

Skrypt sam wykonuje walidację, wybór trybu, budowę komunikatu i scalenie. Przekaż operatorowi jego wynik dosłownie.

Po zakończeniu skryptu nie uruchamiaj niczego więcej, także gdy się zatrzymał albo zgłosił konflikt. Dalszy krok należy do operatora.
