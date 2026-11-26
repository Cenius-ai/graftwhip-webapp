"""Test suite for the GraftWhip CLI.

Every test drives the real entry point: `graftwhip.main(argv)` in process for
speed, plus a handful of subprocess runs so the `__main__` path and the process
exit codes are exercised for real.

Run with:  python3 -m pytest -q
"""

from __future__ import annotations

import contextlib
import datetime
import io
import os
import pathlib
import subprocess
import sys
import threading

import pytest

import graftwhip as gw

CLI = pathlib.Path(__file__).resolve().with_name("graftwhip.py")
VERDICT_WORDS = {"COMPATIBLE", "COMPATIBLE WITH CAVEAT", "INCOMPATIBLE"}


def run_cli(*args):
    """Run the CLI as a real process with an explicit argument vector (never a shell)."""
    command = [sys.executable, str(CLI)]
    for arg in args:
        if not isinstance(arg, str) or "\x00" in arg:
            raise ValueError("CLI arguments must be plain strings without NUL bytes")
        command.append(arg)
    return subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, universal_newlines=True,
                          shell=False, check=False)


def invoke(*args):
    """Run the CLI in process; return (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = gw.main(list(args))
    return code, out.getvalue(), err.getvalue()


def verdict_in(stdout):
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("Verdict"):
            return stripped.split(":", 1)[1].strip()
    return ""


def row_for(stdout, species_name):
    for line in stdout.splitlines():
        if line.startswith(species_name + " "):
            return line
    return ""


# --------------------------------------------------------------------------- #
# Bundled tables and the import-time completeness assertion
# --------------------------------------------------------------------------- #

def test_bundled_tables_are_complete():
    assert len(gw.SPECIES) == 12
    assert len(gw.WINDOWS) == 24
    assert len(gw.RULES) == 144
    ids = [species.id for species in gw.SPECIES]
    for species_id in ids:
        kinds = sorted(w.kind for w in gw.WINDOWS if w.species_id == species_id)
        assert kinds == ["rootstock", "scion"]
    for scion_id in ids:
        for stock_id in ids:
            rule = gw.RULES[(scion_id, stock_id)]
            assert rule.verdict in gw.VERDICT_LABEL
            assert rule.reason.strip() and rule.technique.strip()


def test_phase1_six_species_slice_is_complete():
    """Phase 1 promised one rule for every ordered pair of its six species (36)."""
    assert len(gw.PHASE1_SPECIES_IDS) == 6
    phase1_pairs = {(a, b) for a in gw.PHASE1_SPECIES_IDS for b in gw.PHASE1_SPECIES_IDS}
    assert len(phase1_pairs) == 36
    for pair in phase1_pairs:
        rule = gw.RULES[pair]
        assert rule.scion_id == pair[0] and rule.rootstock_id == pair[1]
        assert rule.verdict in gw.VERDICT_LABEL
        assert rule.reason.strip() and rule.technique.strip()
    # Phase 2 widened the same table; the phase-1 slice is a strict subset of it.
    assert len(gw.RULES) == 144
    assert phase1_pairs < set(gw.RULES)


def test_missing_phase1_rule_fails_loudly(monkeypatch):
    broken = {key: value for key, value in gw.RULES.items() if key != ("pear", "quince")}
    monkeypatch.setattr(gw, "RULES", broken)
    with pytest.raises(gw.DataError):
        gw._assert_data_complete()


def test_missing_rule_fails_loudly(monkeypatch):
    broken = dict(gw.RULES)
    del broken[("apple", "pear")]
    monkeypatch.setattr(gw, "RULES", broken)
    with pytest.raises(gw.DataError):
        gw._assert_data_complete()


def test_missing_window_fails_loudly(monkeypatch):
    trimmed = tuple(w for w in gw.WINDOWS if not (w.species_id == "pear" and w.kind == "scion"))
    monkeypatch.setattr(gw, "WINDOWS", trimmed)
    with pytest.raises(gw.DataError):
        gw._assert_data_complete()


def test_every_species_resolves_by_id_name_and_alias():
    for species in gw.SPECIES:
        assert gw.resolve_species(species.id) is species
        assert gw.resolve_species(species.name) is species
        for alias in species.aliases:
            assert gw.resolve_species(alias) is species
    assert gw.resolve_species("  MALUS  ") is gw.SPECIES_BY_ID["apple"]
    with pytest.raises(KeyError):
        gw.resolve_species("banana")


# --------------------------------------------------------------------------- #
# Usage, help and exit-code contract
# --------------------------------------------------------------------------- #

def test_no_arguments_prints_usage_and_exits_2():
    code, out, err = invoke()
    assert code == gw.EXIT_USAGE
    assert out == ""
    for word in ("check", "calendar", "cut"):
        assert word in err
    assert "calendar [species] [--month N]" in err
    assert "graftwhip check apple apple" in err


def test_help_exits_0_with_same_usage_block():
    code, out, _ = invoke("--help")
    assert code == gw.EXIT_OK
    assert "USAGE" in out
    assert "graftwhip check apple apple" in out
    assert "python3 graftwhip.py check apple apple" in out
    assert invoke("-h")[0] == gw.EXIT_OK


def test_version_exits_0():
    code, out, _ = invoke("--version")
    assert code == gw.EXIT_OK
    assert out.strip() == "GraftWhip {0}".format(gw.__version__)


def test_unknown_command_exits_2():
    code, out, err = invoke("frobnicate")
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "frobnicate" in err
    assert "USAGE" in err


def test_subcommand_help_is_free():
    for command in ("check", "calendar", "cut"):
        code, out, _ = invoke(command, "--help")
        assert code == gw.EXIT_OK
        assert "USAGE" in out
        assert "graftwhip {0}".format(command) in out


# --------------------------------------------------------------------------- #
# check
# --------------------------------------------------------------------------- #

def test_check_same_species_is_compatible():
    code, out, err = invoke("check", "apple", "apple")
    assert code == gw.EXIT_OK
    assert err == ""
    assert "Apple (Malus domestica)" in out
    assert verdict_in(out) == "COMPATIBLE"
    assert "Reason" in out and "Technique" in out
    assert "Whip-and-tongue" in out


def test_check_apple_on_quince_is_compatible_with_caveat():
    code, out, _ = invoke("check", "apple", "quince")
    assert code == gw.EXIT_OK
    assert verdict_in(out) == "COMPATIBLE WITH CAVEAT"
    assert "Quince" in out
    assert "dwarfs" in out
    assert "cultivar" in out


def test_check_apple_on_pear_is_incompatible_and_exits_3():
    code, out, _ = invoke("check", "apple", "pear")
    assert code == gw.EXIT_INCOMPATIBLE
    assert verdict_in(out) == "INCOMPATIBLE"
    assert "Pyrus" in out and "Malus" in out
    assert "No graft" in out


def test_check_accepts_aliases_and_display_names():
    code, out, _ = invoke("check", "Malus", "Cydonia")
    assert code == gw.EXIT_OK
    assert "Apple (Malus domestica)" in out
    assert "Quince (Cydonia oblonga)" in out

    code2, out2, _ = invoke("check", "crab apple", "apple")
    assert code2 == gw.EXIT_OK
    assert "Crab apple" in out2
    assert verdict_in(out2) == "COMPATIBLE"


def test_check_is_ordered_not_symmetric():
    _, out_forward, _ = invoke("check", "pear", "quince")
    code_reverse, out_reverse, _ = invoke("check", "quince", "pear")
    assert verdict_in(out_forward) == "COMPATIBLE WITH CAVEAT"
    assert verdict_in(out_reverse) == "INCOMPATIBLE"
    assert code_reverse == gw.EXIT_INCOMPATIBLE
    assert out_forward != out_reverse


def test_check_unlisted_pair_is_deterministic():
    first = invoke("check", "pear", "plum")
    second = invoke("check", "pear", "plum")
    assert first == second
    assert first[0] in (gw.EXIT_OK, gw.EXIT_INCOMPATIBLE)
    assert verdict_in(first[1]) in VERDICT_WORDS


def test_every_ordered_pair_prints_exactly_one_tier():
    for scion in gw.SPECIES:
        for stock in gw.SPECIES:
            code, out, err = invoke("check", scion.id, stock.id)
            assert err == ""
            assert code in (gw.EXIT_OK, gw.EXIT_INCOMPATIBLE)
            assert verdict_in(out) in VERDICT_WORDS
            expected = (gw.EXIT_INCOMPATIBLE
                        if gw.RULES[(scion.id, stock.id)].verdict == gw.VERDICT_INCOMPATIBLE
                        else gw.EXIT_OK)
            assert code == expected
            assert "unknown" not in out.lower()


@pytest.mark.parametrize("args", [(), ("apple",), ("apple", "quince", "pear")])
def test_check_wrong_arity_prints_check_usage(args):
    code, out, err = invoke("check", *args)
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "graftwhip check apple apple" in err
    assert "USAGE" in err


def test_check_unknown_species_names_the_token_and_lists_species():
    code, out, err = invoke("check", "apple", "banana")
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "'banana'" in err
    assert "valid species:" in err
    for species in gw.SPECIES:
        assert species.name in err


def test_check_unknown_option_is_a_usage_error():
    code, _, err = invoke("check", "--verbose", "apple", "apple")
    assert code == gw.EXIT_USAGE
    assert "--verbose" in err
    assert "USAGE" in err


# --------------------------------------------------------------------------- #
# calendar
# --------------------------------------------------------------------------- #

def test_calendar_all_species_names_the_month_and_every_row():
    code, out, err = invoke("calendar", "--month", "3")
    assert code == gw.EXIT_OK
    assert err == ""
    assert "month used: March (3)" in out
    for species in gw.SPECIES:
        assert row_for(out, species.name), "missing row for " + species.name


def test_calendar_apple_january_scion_open_stock_closed():
    code, out, _ = invoke("calendar", "apple", "--month", "1")
    assert code == gw.EXIT_OK
    row = row_for(out, "Apple")
    assert row, out
    assert "OPEN" in row and "CLOSED" in row
    assert row.index("OPEN") < row.index("CLOSED")
    assert "December to February" in row
    assert "February to April" in row


def test_calendar_apple_march_scion_closed_stock_open():
    code, out, _ = invoke("calendar", "apple", "--month", "3")
    assert code == gw.EXIT_OK
    row = row_for(out, "Apple")
    assert "OPEN" in row and "CLOSED" in row
    assert row.index("CLOSED") < row.index("OPEN")


def test_calendar_defaults_to_the_current_month():
    today = datetime.date.today()
    code, out, _ = invoke("calendar", "apple")
    assert code == gw.EXIT_OK
    expected = "month used: {0} ({1})".format(gw.MONTH_NAMES[today.month - 1], today.month)
    assert expected in out
    assert row_for(out, "Apple")


def test_calendar_pear_december_wraps_across_the_new_year():
    code, out, _ = invoke("calendar", "pear", "--month", "12")
    assert code == gw.EXIT_OK
    row = row_for(out, "Pear")
    tokens = row.split()
    assert tokens[0] == "Pear"
    assert tokens[1] == "OPEN"
    assert tokens[-4:] == ["CLOSED", "January", "to", "March"]
    assert "December to February*" in row
    assert "crosses the new year" in out


def test_calendar_window_expansion_handles_wrapping():
    pear_scion = next(w for w in gw.WINDOWS if w.species_id == "pear" and w.kind == "scion")
    assert pear_scion.crosses_year
    assert set(pear_scion.months) == {12, 1, 2}
    assert pear_scion.describe() == "December to February (crosses the new year)"
    apple_scion = next(w for w in gw.WINDOWS if w.species_id == "apple" and w.kind == "scion")
    assert apple_scion.is_open(1) and not apple_scion.is_open(3)


def test_calendar_empty_month_says_so_and_invites_january():
    code, out, err = invoke("calendar", "--month", "7")
    assert code == gw.EXIT_OK
    assert err == ""
    assert "No bundled species has" in out
    assert "calendar --month 1" in out


def test_calendar_accepts_equals_form_and_species_only():
    code, out, _ = invoke("calendar", "--month=3")
    assert code == gw.EXIT_OK
    assert "March (3)" in out
    code2, out2, _ = invoke("calendar", "pear", "--month=12")
    assert code2 == gw.EXIT_OK
    assert row_for(out2, "Pear")


@pytest.mark.parametrize("month", ["13", "0", "-2", "abc", ""])
def test_calendar_bad_month_exits_2(month):
    code, out, err = invoke("calendar", "--month", month)
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "month must be 1-12" in err


def test_calendar_missing_month_value_exits_2():
    code, _, err = invoke("calendar", "--month")
    assert code == gw.EXIT_USAGE
    assert "month must be 1-12" in err


def test_calendar_unknown_species_exits_2_and_lists_species():
    code, out, err = invoke("calendar", "banana")
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "'banana'" in err
    for species in gw.SPECIES:
        assert species.name in err


def test_calendar_rejects_two_species():
    code, _, err = invoke("calendar", "apple", "pear")
    assert code == gw.EXIT_USAGE
    assert "at most one species" in err


# --------------------------------------------------------------------------- #
# cut
# --------------------------------------------------------------------------- #

def test_cut_prints_the_full_reference():
    code, out, err = invoke("cut")
    assert code == gw.EXIT_OK
    assert err == ""
    assert "degrees per side" in out
    assert "Tongue length" in out
    assert "Tongue start" in out
    assert "Blade bevel" in out
    assert "1000-grit" in out
    for band in gw.CUT_BANDS:
        assert band.band_label in out
    assert "DIAMETER BANDS" in out


def test_cut_diameter_8_echoes_the_medium_band():
    code, out, _ = invoke("cut", "--diameter", "8")
    assert code == gw.EXIT_OK
    assert "MEDIUM (6-12 mm)" in out
    assert "8-12 degrees per side" in out
    assert "DIAMETER BANDS" in out


@pytest.mark.parametrize("diameter,band", [("4", "THIN"), ("8", "MEDIUM"),
                                           ("12.5", "THICK"), ("25", "THICK")])
def test_cut_diameter_selects_the_right_band(diameter, band):
    code, out, _ = invoke("cut", "--diameter", diameter)
    assert code == gw.EXIT_OK
    assert "Matching band" in out
    assert band in out


def test_cut_above_the_table_says_so():
    code, out, _ = invoke("cut", "--diameter", "40")
    assert code == gw.EXIT_OK
    assert "25 mm ceiling" in out


def test_band_lookup_boundaries():
    assert gw.band_for_diameter(3).band_label == "thin"
    assert gw.band_for_diameter(6).band_label == "thin"
    assert gw.band_for_diameter(6.5).band_label == "medium"
    assert gw.band_for_diameter(12).band_label == "medium"
    assert gw.band_for_diameter(13).band_label == "thick"
    assert gw.band_for_diameter(90).band_label == "thick"


@pytest.mark.parametrize("diameter", ["abc", "0", "-3", "", "1e999"])
def test_cut_invalid_diameter_exits_2(diameter):
    code, out, err = invoke("cut", "--diameter", diameter)
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert "diameter must be a positive number in mm" in err


def test_cut_missing_diameter_value_exits_2():
    code, _, err = invoke("cut", "--diameter")
    assert code == gw.EXIT_USAGE
    assert "diameter must be a positive number in mm" in err


# --------------------------------------------------------------------------- #
# Output contract: deterministic, ASCII, 80 columns
# --------------------------------------------------------------------------- #

OUTPUT_CASES = (
    ("--help",),
    ("check", "apple", "apple"),
    ("check", "apple", "quince"),
    ("check", "apple", "pear"),
    ("check", "pear", "plum"),
    ("calendar", "--month", "1"),
    ("calendar", "--month", "3"),
    ("calendar", "--month", "7"),
    ("calendar", "pear", "--month", "12"),
    ("cut",),
    ("cut", "--diameter", "8"),
)


@pytest.mark.parametrize("args", OUTPUT_CASES)
def test_output_is_ascii_and_fits_80_columns(args):
    code, out, err = invoke(*args)
    assert code in (gw.EXIT_OK, gw.EXIT_INCOMPATIBLE)
    for line in (out + err).splitlines():
        assert len(line) <= 80, "line too long: {0!r}".format(line)
        assert all(32 <= ord(char) < 127 for char in line), "non-ASCII: {0!r}".format(line)


@pytest.mark.parametrize("args", OUTPUT_CASES)
def test_output_is_deterministic(args):
    assert invoke(*args) == invoke(*args)


ERROR_CASES = (
    (),
    ("check",),
    ("check", "apple", "banana"),
    ("calendar", "--month", "13"),
    ("calendar", "banana"),
    ("cut", "--diameter", "abc"),
    ("frobnicate",),
)


@pytest.mark.parametrize("args", ERROR_CASES)
def test_error_output_is_ascii_and_fits_80_columns(args):
    code, out, err = invoke(*args)
    assert code == gw.EXIT_USAGE
    assert out == ""
    assert err.strip(), "an error must explain itself on stderr"
    for line in err.splitlines():
        assert len(line) <= 80, "line too long: {0!r}".format(line)
        assert all(32 <= ord(char) < 127 for char in line), "non-ASCII: {0!r}".format(line)


# --------------------------------------------------------------------------- #
# The real process boundary (exit codes and stream routing)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("args,expected", [
    (("check", "apple", "apple"), 0),
    (("check", "apple", "quince"), 0),
    (("check", "apple", "pear"), 3),
    (("calendar", "--month", "3"), 0),
    (("calendar", "--month", "13"), 2),
    (("cut", "--diameter", "8"), 0),
    (("cut", "--diameter", "abc"), 2),
    ((), 2),
    (("--help",), 0),
])
def test_subprocess_exit_codes(args, expected):
    result = run_cli(*args)
    assert result.returncode == expected
    assert "Traceback" not in result.stderr
    if expected == 0:
        assert result.stdout.strip(), "success must print a report on stdout"


def test_errors_go_to_stderr_not_stdout():
    result = run_cli("check", "apple", "banana")
    assert result.returncode == gw.EXIT_USAGE
    assert result.stdout == ""
    assert "banana" in result.stderr


def test_output_never_contains_ansi_escapes():
    for args in OUTPUT_CASES:
        _, out, err = invoke(*args)
        assert "\x1b" not in out + err
        assert "\x9b" not in out + err


@pytest.mark.skipif(not hasattr(os, "openpty"), reason="no pty support on this platform")
def test_tty_and_pipe_produce_identical_bytes():
    """The output contract: the same arguments give the same bytes on a TTY too."""
    import pty

    piped = run_cli("check", "apple", "apple")
    assert piped.returncode == gw.EXIT_OK

    master, slave = pty.openpty()
    chunks = []

    def drain():
        while True:
            try:
                data = os.read(master, 4096)
            except OSError:
                return
            if not data:
                return
            chunks.append(data)

    reader = threading.Thread(target=drain)
    reader.start()
    try:
        proc = subprocess.run([sys.executable, str(CLI), "check", "apple", "apple"],
                              stdin=subprocess.DEVNULL, stdout=slave,
                              stderr=subprocess.DEVNULL, shell=False, check=False,
                              close_fds=True)
    finally:
        os.close(slave)
    reader.join(timeout=10)
    os.close(master)

    assert proc.returncode == gw.EXIT_OK
    on_tty = b"".join(chunks).decode("utf-8").replace("\r\n", "\n")
    assert on_tty == piped.stdout, "a TTY must not change the bytes"
    assert "\x1b" not in on_tty


# --------------------------------------------------------------------------- #
# Phase-2 breadth: the widened table keeps every command working
# --------------------------------------------------------------------------- #

def test_newly_added_species_work_in_all_three_commands():
    code, out, _ = invoke("check", "apricot", "apricot")
    assert code == gw.EXIT_OK
    assert verdict_in(out) == "COMPATIBLE"

    code2, out2, _ = invoke("calendar", "apricot", "--month", "2")
    assert code2 == gw.EXIT_OK
    row = row_for(out2, "Apricot")
    assert "OPEN" in row and "CLOSED" in row
    assert "February" in out2
