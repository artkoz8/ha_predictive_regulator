#!/bin/sh
# Scala bieżącą gałąź do lokalnego main (PD-8): więcej niż jeden commit to squash,
# dokładnie jeden to zwykły `git merge <gałąź>`. Bez push i bez usuwania gałęzi.
#
# Kody wyjścia: 0 scalono, 1 stop bez zmian w repo, 2 stop ze zmienionym stanem repo.
#
# Cała logika jest w main(), bo powłoka czyta skrypt w trakcie działania, a przejście
# na main może usunąć ten plik z drzewa roboczego (dopóki nie jest scalony).

set -u

# Bez tego `git merge` w terminalu otworzyłby edytor. To zmienna środowiska, nie flaga.
GIT_MERGE_AUTOEDIT=no
export GIT_MERGE_AUTOEDIT

TRAILER='Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'

stop() {
	printf 'STOP: %s\nNie zmieniono niczego.\n' "$1"
	exit 1
}

# Numery PM-NNN z nazwy gałęzi i pełnych komunikatów commitów, np. "PM-020, PM-021".
find_tickets() {
	{
		printf '%s\n' "$branch"
		git log --format=%B "$range"
	} | grep -oE 'PM-[0-9]+' | sort -u | tr '\n' ',' | sed 's/,$//; s/,/, /g'
}

# Komunikat squasha: wszystkie numery, opis pierwszego commitu, lista commitów, stopka.
build_squash_message() {
	[ -n "$tickets" ] || stop "brak numeru PM-NNN w nazwie gałęzi i w commitach, więc komunikat nie spełni PD-7. Dodaj numer do commitów."

	description=$(git log --reverse --no-merges --format=%s "$range" |
		sed -E 's/^(PM-[0-9]+[,:;. -]*)+//' | sed '/^[[:space:]]*$/d' | head -n 1)
	[ -n "$description" ] || stop "commity gałęzi nie mają opisu poza numerem PM-NNN, więc nie ma z czego zbudować komunikatu."

	message="$tickets: $description

$(git log --reverse --no-merges --format='- %s' "$range")

$TRAILER"

	# Skrypt nie tłumaczy, a PD-5 wymaga angielskiego. Znaki spoza ASCII to sygnał, że tak nie jest.
	if printf '%s\n' "$message" | LC_ALL=C grep -q '[^ -~]'; then
		stop "komunikaty commitów mają znaki spoza ASCII, więc mogą nie spełniać PD-5. Popraw je po angielsku."
	fi
}

# Komunikat scalenia zostaje w repo, żeby `git commit` po konflikcie go użył.
# --cleanup=strip usuwa komentarz "# Conflicts:", który git dopisuje za stopką.
report_conflict() {
	printf '%s\n' "$message" >"$(git rev-parse --git-path "$1")"
	printf '\nKONFLIKT. Scalenie zatrzymane, konfliktów nie rozwiązuję.\n'
	printf 'Pliki w konflikcie:\n'
	git diff --name-only --diff-filter=U | sed 's/^/  /'
	printf '\nStan repo:\n'
	printf '  - bieżąca gałąź to main, scalenie jest niedokończone, zmiany są w drzewie roboczym,\n'
	printf '  - nowy commit nie powstał: main nadal wskazuje %s,\n' "$main_sha"
	printf '  - gałąź %s jest nietknięta.\n' "$branch"
	printf '\nCo możesz zrobić:\n'
	printf '  - dokończyć: rozwiąż konflikty, wykonaj git add, potem git commit --no-edit --cleanup=strip (komunikat jest gotowy),\n'
	printf '  - wycofać: %s, potem git switch %s.\n' "$2" "$branch"
	exit 2
}

# Niepowodzenie bez konfliktu. Git już wypisał powód.
fail_on_main() {
	printf '\nSTOP: %s\nBieżąca gałąź to main, sprawdź stan przez git status. Gałąź %s jest nietknięta.\n' "$1" "$branch"
	exit 2
}

do_squash() {
	git merge --squash "$branch" 2>&1
	merge_status=$?
	if [ -n "$(git diff --name-only --diff-filter=U)" ]; then
		report_conflict SQUASH_MSG 'git reset --merge (git merge --abort tu nie zadziała)'
	fi
	[ "$merge_status" -eq 0 ] || fail_on_main 'git merge --squash nie powiódł się.'

	if git diff --cached --quiet; then
		rm -f "$(git rev-parse --git-path SQUASH_MSG)"
		git switch --quiet "$branch" || fail_on_main "powrót na $branch nie powiódł się."
		stop "zmiany z gałęzi są już w main, więc squash byłby pustym commitem."
	fi

	printf '%s\n' "$message" | git commit --quiet -F - ||
		fail_on_main 'commit squasha nie powiódł się, zmiany zostały w indeksie.'
	result="squash (commitów na gałęzi: $count)"
}

do_merge() {
	git merge "$branch" 2>&1
	merge_status=$?
	if [ -n "$(git diff --name-only --diff-filter=U)" ]; then
		report_conflict MERGE_MSG 'git merge --abort'
	fi
	[ "$merge_status" -eq 0 ] || fail_on_main 'git merge nie powiódł się.'

	if [ "$(git rev-parse HEAD)" = "$branch_sha" ]; then
		result='merge (fast-forward)'
	else
		# git merge bez flag nie przyjmuje komunikatu, a domyślny łamie PD-7.
		printf '%s\n' "$message" | git commit --quiet --amend -F - ||
			fail_on_main 'zmiana komunikatu commitu scalającego nie powiodła się.'
		result='merge (commit scalający)'
	fi
}

main() {
	[ "$#" -eq 0 ] || stop 'skrypt nie przyjmuje argumentów.'

	top=$(git rev-parse --show-toplevel 2>/dev/null) || stop 'to nie jest repozytorium git.'
	cd "$top" || stop "nie można wejść do $top."

	branch=$(git symbolic-ref --quiet --short HEAD) || stop 'HEAD jest odłączony, przejdź na gałąź funkcjonalną.'
	git show-ref --verify --quiet refs/heads/main || stop 'brak lokalnej gałęzi main.'
	[ "$branch" != main ] || stop 'uruchomiono na main, przejdź na gałąź funkcjonalną.'

	dirty=$(git status --porcelain)
	[ -z "$dirty" ] || stop "drzewo robocze nie jest czyste:
$dirty"

	branch_sha=$(git rev-parse --verify --quiet "refs/heads/$branch^{commit}") || stop "gałąź $branch nie ma commitów."
	main_sha=$(git rev-parse --verify "refs/heads/main^{commit}")
	range="$main_sha..$branch_sha"
	count=$(git rev-list --count "$range")
	[ "$count" -gt 0 ] || stop "gałąź $branch nie ma commitów, których nie ma w main."

	tickets=$(find_tickets)
	warning=''
	if [ "$count" -gt 1 ]; then
		build_squash_message
	elif git merge-base --is-ancestor "$main_sha" "$branch_sha"; then
		# Fast-forward nie tworzy commitu, więc nie ma czego budować.
		message=''
		if ! git log -1 --format=%s "$branch_sha" | grep -qE '^PM-[0-9]+'; then
			warning='UWAGA: commit nie zaczyna się od PM-NNN (PD-7), a trafił do main bez zmian.'
		fi
	else
		[ -n "$tickets" ] || stop "brak numeru PM-NNN w nazwie gałęzi i w commicie, więc commit scalający nie spełni PD-7."
		message="$tickets: Merge $branch into main

$TRAILER"
	fi

	switch_output=$(git switch --quiet main 2>&1) || stop "przejście na main nie powiodło się: $switch_output"

	if [ "$count" -gt 1 ]; then
		do_squash
	else
		do_merge
	fi

	printf '\nSCALONO\n'
	printf 'Tryb: %s\n' "$result"
	printf 'Hash: %s\n' "$(git rev-parse HEAD)"
	printf 'Stan main: %s\n' "$(git status --short --branch | head -n 1)"
	final_message=$(git log -1 --format=%B)
	printf 'Komunikat:\n'
	printf '%s\n' "$final_message" | sed 's/^/  /'
	printf 'Gałąź %s została bez zmian, nic nie wypchnięto.\n' "$branch"
	[ -z "$warning" ] || printf '%s\n' "$warning"
}

main "$@"
