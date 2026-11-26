#!/usr/bin/env python3
"""Offline regression sweep for GraftWhip.

Shells the CLI once for every ordered species pair and once for every
species x month, asserting that no run prints a traceback, that every exit code
is inside the documented contract, and that every pair run prints exactly one
verdict tier. It also sweeps the cut reference and the usage/error paths.

Usage:
    python3 graftwhip_selftest.py

Exit code 0 means every check passed; 1 means at least one failed (the failures
are listed on stderr). No network, no fixtures, no state.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
from typing import List

import graftwhip as gw

CLI = pathlib.Path(__file__).resolve().with_name("graftwhip.py")
CHECK_EXITS = {gw.EXIT_OK, gw.EXIT_INCOMPATIBLE}
VERDICTS = {label.upper() for label in gw.VERDICT_LABEL.values()}


def build_command(args: List[str]) -> List[str]:
    """Build an explicit argument vector for one CLI run.

    No shell is involved anywhere: the interpreter, the script path and every
    caller-supplied argument become separate list elements, so an argument can
    never be reinterpreted as shell syntax.
    """
    command = [sys.executable, str(CLI)]
    for arg in args:
        if not isinstance(arg, str) or "\x00" in arg:
            raise ValueError("CLI arguments must be plain strings without NUL bytes")
        command.append(arg)
    return command


def shell(*args: str) -> subprocess.CompletedProcess:
    """Run the CLI non-interactively with the given arguments (no shell, no pipes)."""
    return subprocess.run(build_command(list(args)),
                          stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL,
                          universal_newlines=True,
                          shell=False,
                          check=False)


def verdict_of(stdout: str) -> str:
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Verdict"):
            return stripped.split(":", 1)[1].strip()
    return ""


def main() -> int:
    failures: List[str] = []

    def check(condition: bool, message: str) -> None:
        if not condition:
            failures.append(message)

    species_ids = [species.id for species in gw.SPECIES]
    names_by_id = {species.id: species.name for species in gw.SPECIES}

    pairs = 0
    for scion_id in species_ids:
        for stock_id in species_ids:
            result = shell("check", scion_id, stock_id)
            pairs += 1
            label = "check {0} {1}".format(scion_id, stock_id)
            check("Traceback" not in result.stderr, label + ": traceback on stderr")
            check(result.returncode in CHECK_EXITS,
                  label + ": exit {0} outside 0/3".format(result.returncode))
            verdict = verdict_of(result.stdout)
            check(verdict in VERDICTS, label + ": no verdict tier in output")
            expected_exit = (gw.EXIT_INCOMPATIBLE
                             if gw.RULES[(scion_id, stock_id)].verdict == gw.VERDICT_INCOMPATIBLE
                             else gw.EXIT_OK)
            check(result.returncode == expected_exit,
                  label + ": exit {0} does not match its verdict".format(result.returncode))

    species_months = 0
    for species_id in species_ids:
        for month in range(1, 13):
            result = shell("calendar", species_id, "--month", str(month))
            species_months += 1
            label = "calendar {0} --month {1}".format(species_id, month)
            check(result.returncode == gw.EXIT_OK, label + ": exit {0}".format(result.returncode))
            check("Traceback" not in result.stderr, label + ": traceback on stderr")
            check(gw.MONTH_NAMES[month - 1] in result.stdout, label + ": month not named")
            check(names_by_id[species_id] in result.stdout,
                  label + ": species row missing")

    month_sweeps = 0
    for month in range(1, 13):
        result = shell("calendar", "--month", str(month))
        month_sweeps += 1
        label = "calendar --month {0}".format(month)
        check(result.returncode == gw.EXIT_OK, label + ": exit {0}".format(result.returncode))
        check("Traceback" not in result.stderr, label + ": traceback on stderr")
        for species_id in species_ids:
            check(names_by_id[species_id] in result.stdout,
                  label + ": missing row " + species_id)

    cut_checks = 0
    for diameter in ("3", "4", "8", "12.5", "25", "40"):
        result = shell("cut", "--diameter", diameter)
        cut_checks += 1
        label = "cut --diameter " + diameter
        check(result.returncode == gw.EXIT_OK, label + ": exit {0}".format(result.returncode))
        check("Traceback" not in result.stderr, label + ": traceback on stderr")
        check("DIAMETER BANDS" in result.stdout, label + ": band table missing")
    plain_cut = shell("cut")
    cut_checks += 1
    check(plain_cut.returncode == gw.EXIT_OK, "cut: exit {0}".format(plain_cut.returncode))
    check("Traceback" not in plain_cut.stderr, "cut: traceback on stderr")
    for diameter in ("abc", "0", "-3", ""):
        result = shell("cut", "--diameter", diameter)
        cut_checks += 1
        label = "cut --diameter {0!r}".format(diameter)
        check(result.returncode == gw.EXIT_USAGE, label + ": exit {0}".format(result.returncode))
        check("diameter must be a positive number in mm" in result.stderr,
              label + ": missing validation message")

    usage_checks = 0
    for args, expected in ((("--help",), gw.EXIT_OK),
                           (("--version",), gw.EXIT_OK),
                           ((), gw.EXIT_USAGE),
                           (("check",), gw.EXIT_USAGE),
                           (("check", "apple"), gw.EXIT_USAGE),
                           (("check", "apple", "banana"), gw.EXIT_USAGE),
                           (("calendar", "--month", "13"), gw.EXIT_USAGE),
                           (("calendar", "banana"), gw.EXIT_USAGE),
                           (("frobnicate",), gw.EXIT_USAGE)):
        result = shell(*args)
        usage_checks += 1
        label = "usage: {0!r}".format(" ".join(args) or "<no arguments>")
        check(result.returncode == expected,
              label + ": exit {0}, expected {1}".format(result.returncode, expected))
        check("Traceback" not in result.stderr, label + ": traceback on stderr")

    if failures:
        print("GraftWhip self-test FAILED ({0} problem(s)):".format(len(failures)),
              file=sys.stderr)
        for failure in failures:
            print("  - " + failure, file=sys.stderr)
        return 1

    print("GraftWhip self-test")
    print("  ordered pairs ...... {0}".format(pairs))
    print("  species-months ..... {0}".format(species_months))
    print("  month sweeps ....... {0}".format(month_sweeps))
    print("  cut checks ......... {0}".format(cut_checks))
    print("  usage checks ....... {0}".format(usage_checks))
    print("OK: {0} ordered pairs and {1} species-month calendar rows checked".format(
        pairs, species_months))
    return 0


if __name__ == "__main__":
    sys.exit(main())
