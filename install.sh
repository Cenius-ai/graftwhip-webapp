#!/usr/bin/env bash
# GraftWhip setup.
#
# GraftWhip is a single file of Python that uses only the standard library, so
# there is nothing to download or compile: this script verifies the interpreter,
# runs the import self-check (which also runs the bundled-table completeness
# assertion), and exits. It never starts the tool and never needs root.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    printf 'error: %s was not found on PATH. Install Python 3.8 or newer first.\n' "$PYTHON" >&2
    printf 'See INSTALL.md for the system prerequisites.\n' >&2
    exit 1
fi

"$PYTHON" - <<'PYCHECK'
import sys

if sys.version_info < (3, 8):
    sys.exit("error: GraftWhip needs Python 3.8 or newer; this is %s"
             % sys.version.split()[0])
print("python %s ... ok" % sys.version.split()[0])
PYCHECK

# Import self-check: an incomplete species / window / rule table fails here,
# loudly, instead of at the bench.
"$PYTHON" -c 'import graftwhip as g; print("graftwhip %s ... ok (%d species, %d windows, %d rules, %d cut bands)" % (g.__version__, len(g.SPECIES), len(g.WINDOWS), len(g.RULES), len(g.CUT_BANDS)))'

printf '\nSetup complete. No third-party packages are required at runtime.\n'
printf 'Run:   %s graftwhip.py --help\n' "$PYTHON"
printf 'Demo:  sh demo.sh\n'
printf 'Tests: %s -m pytest -q   (test-only dependency: pytest, see requirements.txt)\n' "$PYTHON"
