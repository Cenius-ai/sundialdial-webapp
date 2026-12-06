#!/usr/bin/env bash
# SundialDial setup: install project-level dependencies, verify, then EXIT.
# Runs as an unprivileged user. No system package manager, no sudo, no server.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

echo "==> Python: $("$PYTHON" -V 2>&1)"

# 1. Refresh the packaging toolchain (required for modern editable installs).
#    SundialDial itself has zero third-party dependencies, so a failure here
#    (for example on a fully offline machine) is not fatal for the tool.
if "$PYTHON" -m pip install --upgrade pip setuptools wheel >/dev/null 2>&1; then
    echo "==> packaging toolchain is up to date"
else
    echo "==> note: could not refresh pip/setuptools/wheel (offline?); continuing,"
    echo "    SundialDial needs no third-party packages to run."
fi

# 2. Install the project itself, which puts the 'sundialdial' console script on
#    PATH. --no-build-isolation/--no-index keep this strictly local: no network,
#    no downloads, nothing outside this project.
if "$PYTHON" -m pip install --no-build-isolation --no-index -e . >/dev/null 2>&1; then
    echo "==> installed the 'sundialdial' console script"
else
    echo "==> note: editable install skipped; run 'python3 sundialdial.py' instead."
fi

# 3. Self-checks: the module must import, and every subcommand must answer.
"$PYTHON" -c 'import sundialdial' || { echo "ERROR: sundialdial does not import" >&2; exit 1; }
"$PYTHON" sundialdial.py gnomon --lat 51.5 >/dev/null || { echo "ERROR: gnomon fails" >&2; exit 1; }
"$PYTHON" sundialdial.py shadow --lat 51.5 >/dev/null || { echo "ERROR: shadow fails" >&2; exit 1; }
"$PYTHON" sundialdial.py analemma >/dev/null || { echo "ERROR: analemma fails" >&2; exit 1; }

echo "==> ready. Try:  $PYTHON sundialdial.py --help    (or: sundialdial --help)"
echo "==> tests:       $PYTHON -m unittest discover -s tests"
echo "==> demo:        bash demo.sh"
