#!/usr/bin/env bash
# SundialDial end-to-end demo: runs every subcommand once, non-interactively,
# with fixed dates so the output is identical on every machine.
# No installation, no network, no prompts.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
TOOL="$PYTHON sundialdial.py"

show() {
    printf '\n$ %s sundialdial.py %s\n' "$PYTHON" "$*"
    # shellcheck disable=SC2086
    $TOOL "$@"
}

printf 'SundialDial %s — non-interactive demo\n' "$("$PYTHON" -c 'import sundialdial; print(sundialdial.__version__)')"
printf '=====================================\n'

show --version
show gnomon --lat 51.5 --date 2024-03-20
show gnomon --lat -33.9 --date 2024-03-20
show shadow --lat 51.5 --date 2024-03-20 --height 1
show shadow --lat 51.5 --date 2024-06-21 --height 2.5
show analemma --date 2024-03-20
show analemma --date 2024-11-03 --lon -0.1 --utc-offset 0
show analemma --date 2024-03-20 --lon 15 --utc-offset 1

printf '\n$ %s sundialdial.py gnomon --lat 120   (a rejected input)\n' "$PYTHON"
set +e
"$PYTHON" sundialdial.py gnomon --lat 120 >/dev/null
status=$?
set -e
printf 'exit status: %s\n' "$status"

printf '\nDemo complete. Help: %s sundialdial.py --help\n' "$PYTHON"
