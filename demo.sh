#!/usr/bin/env bash
# GraftWhip end-to-end demo: every command, plus the documented error states.
# Non-interactive and deterministic - the calendar months are passed explicitly
# so the recording is identical on any day of the year.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
RULE="$(printf '=%.0s' $(seq 1 78))"

banner() {
    printf '\n%s\n%s\n%s\n' "$RULE" "$1" "$RULE"
}

run() {
    printf '\n$ %s graftwhip.py %s\n' "$PYTHON" "$*"
    set +e
    "$PYTHON" graftwhip.py "$@"
    local code=$?
    set -e
    printf '[exit %s]\n' "$code"
}

banner "GraftWhip - offline fruit-tree grafting reference"
"$PYTHON" graftwhip.py --version

banner "1. Compatible pair: apple scion on apple rootstock"
run check apple apple

banner "2. Compatible with caveat: apple scion on quince rootstock"
run check apple quince

banner "3. Incompatible: apple scion on pear rootstock (exit 3)"
run check apple pear

banner "4. The table is ordered: quince scion on pear rootstock differs from 2"
run check quince pear

banner "5. Aliases resolve too: 'malus' is apple, 'cydonia' is quince"
run check malus cydonia

banner "6. Whole spring calendar: both windows for all twelve species"
run calendar --month 3

banner "7. One species in December: the scion window crosses the new year"
run calendar pear --month 12

banner "8. A month with nothing open - the empty state invites January"
run calendar --month 7

banner "9. Measured 8 mm stock: the medium band with its own angle range"
run cut --diameter 8

banner "10. No measurement: the full whip-and-tongue reference"
run cut

banner "11. Error states: unknown species and a bad diameter (exit 2)"
run check apple banana
run cut --diameter abc

banner "12. Help"
run --help

banner "Demo complete"
printf 'Every command above ran offline from the bundled tables: no network, no\n'
printf 'configuration, no files written, and identical output on every run.\n'
