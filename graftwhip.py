#!/usr/bin/env python3
"""GraftWhip - an offline fruit-tree grafting reference.

Three questions a grafter asks before touching a blade:

  check      is this scion compatible with this rootstock, and what cut should I use?
  calendar   are this species' scion-collection and bench-grafting windows open now?
  cut        what whip-and-tongue angles and tongue proportions apply to this stock?

Everything is bundled data plus in-process string formatting: no network, no
configuration, no state on disk. The same arguments always print the same bytes.

Design source of truth (calm-precise, terminal dark, monospace, compact):
  surface   terminal dark - GraftWhip paints no background, the terminal supplies it
  accent    oklch(0.58 0.12 269) == #5d76c1, carried as a token (THEME) for
            adjacent GraftWhip surfaces; the CLI itself emits no colour at all
  type      system monospace, aligned columns, ASCII rules
  signal    status is spelled out (OPEN / CLOSED, COMPATIBLE / ... / INCOMPATIBLE)
            so it survives a pipe, a diff and a monochrome terminal
  output    plain ASCII wrapped to 80 columns, no ANSI escapes ever: stdout is
            byte-identical for the same arguments whether or not it is a TTY
"""

from __future__ import annotations

import datetime
import math
import sys
import textwrap
from dataclasses import dataclass
from typing import Dict, List, Sequence, Tuple

__version__ = "2.0.0"
PROGRAM = "graftwhip.py"
TOOL = "graftwhip"
PAGE_WIDTH = 80

# --------------------------------------------------------------------------- #
# Design tokens (committed direction - every rendered line consumes these)
# --------------------------------------------------------------------------- #

THEME = {
    "surface": "terminal dark",
    "accent": "oklch(0.58 0.12 269)",
    "accent_hex": "#5d76c1",
    "type": "system monospace",
    "density": "compact",
    "signature": "aligned columns; one accent for primary status; no colour-only signal",
    "output": "plain ASCII, 80 columns, no ANSI escapes - same bytes on a TTY and in a pipe",
}

# Exit-code contract (plan F1/F2/F3): 0 ok, 2 usage/validation, 3 incompatible.
EXIT_OK = 0
EXIT_USAGE = 2
EXIT_INCOMPATIBLE = 3

VERDICT_COMPATIBLE = "compatible"
VERDICT_CAVEAT = "compatible-with-caveat"
VERDICT_INCOMPATIBLE = "incompatible"

VERDICT_LABEL = {
    VERDICT_COMPATIBLE: "Compatible",
    VERDICT_CAVEAT: "Compatible with caveat",
    VERDICT_INCOMPATIBLE: "Incompatible",
}

MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)


class DataError(AssertionError):
    """Raised at import time when the bundled reference tables are incomplete."""


# --------------------------------------------------------------------------- #
# Bundled reference data: species
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Species:
    id: str
    name: str
    botanical_name: str
    aliases: Tuple[str, ...]
    notes: str


SPECIES: Tuple[Species, ...] = (
    Species("apple", "Apple", "Malus domestica",
            ("malus", "domestic apple", "eating apple", "cider apple"),
            "Bench-grafts on Malling or seedling rootstocks; dormant wood only."),
    Species("crabapple", "Crab apple", "Malus sylvestris",
            ("crab", "crab-apple", "wild apple"),
            "Vigorous, disease-resistant Malus; useful as a frame or a pollinator."),
    Species("pear", "Pear", "Pyrus communis",
            ("pyrus", "common pear", "european pear"),
            "Quince stock dwarfs it; seedling pear gives a long-lived standard."),
    Species("quince", "Quince", "Cydonia oblonga",
            ("cydonia", "common quince"),
            "Grown mainly as a dwarfing rootstock for pear and medlar."),
    Species("medlar", "Medlar", "Mespilus germanica",
            ("mespilus", "common medlar"),
            "Traditionally worked on quince or hawthorn; slow to establish."),
    Species("plum", "Plum", "Prunus domestica",
            ("prunus", "european plum", "eating plum"),
            "Takes St Julien and Brompton stocks; bleeds if cut after bud-break."),
    Species("damson", "Damson", "Prunus insititia",
            ("bullace", "damascene", "prunus insititia"),
            "Close enough to plum to share its rootstocks and its unions."),
    Species("cherry", "Cherry", "Prunus avium",
            ("sweet cherry", "wild cherry", "gean"),
            "Mazzard or Colt stocks; the union is brittle, so stake for years."),
    Species("sour cherry", "Sour cherry", "Prunus cerasus",
            ("morello", "tart cherry", "pie cherry"),
            "Smaller, hardier Cerasus; often grown on its own roots from suckers."),
    Species("peach", "Peach", "Prunus persica",
            ("prunus persica", "common peach"),
            "Short-lived on any stock; needs a well-drained, sheltered site."),
    Species("apricot", "Apricot", "Prunus armeniaca",
            ("prunus armeniaca", "common apricot"),
            "Usually worked on plum stocks such as St Julien A in cool summers."),
    Species("almond", "Almond", "Prunus dulcis",
            ("prunus dulcis", "prunus amygdalus", "sweet almond"),
            "Drought-hardy Amygdalus; doubles as a rootstock for peach."),
)

SPECIES_BY_ID: Dict[str, Species] = {species.id: species for species in SPECIES}


# --------------------------------------------------------------------------- #
# Bundled reference data: annual windows
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class GraftWindow:
    species_id: str
    kind: str                 # "scion" | "rootstock"
    start_month: int
    end_month: int
    range_label: str

    @property
    def crosses_year(self) -> bool:
        return self.start_month > self.end_month

    @property
    def months(self) -> Tuple[int, ...]:
        if self.crosses_year:
            return tuple(range(self.start_month, 13)) + tuple(range(1, self.end_month + 1))
        return tuple(range(self.start_month, self.end_month + 1))

    def is_open(self, month: int) -> bool:
        return month in self.months

    def describe(self) -> str:
        suffix = " (crosses the new year)" if self.crosses_year else ""
        return self.range_label + suffix


def month_range_label(start_month: int, end_month: int) -> str:
    return "{0} to {1}".format(MONTH_NAMES[start_month - 1], MONTH_NAMES[end_month - 1])


# Scion wood is cut from dormant one-year wood in winter; bench grafting follows
# as the stock wakes up. The two windows are deliberately independent per species.
_WINDOW_SPECS: Tuple[Tuple[str, int, int, int, int], ...] = (
    # species_id, scion start, scion end, rootstock start, rootstock end
    ("apple", 12, 2, 2, 4),
    ("crabapple", 12, 2, 2, 4),
    ("pear", 12, 2, 1, 3),
    ("quince", 11, 1, 2, 4),
    ("medlar", 11, 1, 2, 4),
    ("plum", 12, 2, 2, 4),
    ("damson", 12, 2, 2, 4),
    ("cherry", 12, 1, 1, 3),
    ("sour cherry", 12, 2, 2, 4),
    ("peach", 1, 2, 3, 5),
    ("apricot", 12, 1, 2, 4),
    ("almond", 12, 1, 2, 4),
)

WINDOWS: Tuple[GraftWindow, ...] = tuple(
    GraftWindow(species_id, kind, start, end, month_range_label(start, end))
    for species_id, scion_start, scion_end, stock_start, stock_end in _WINDOW_SPECS
    for kind, start, end in (("scion", scion_start, scion_end),
                             ("rootstock", stock_start, stock_end))
)


# --------------------------------------------------------------------------- #
# Bundled reference data: compatibility rules
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class CompatibilityRule:
    scion_id: str
    rootstock_id: str
    verdict: str
    reason: str
    technique: str


REASONS: Dict[str, str] = {
    "same_species": (
        "Scion and rootstock are the same species, so cambium layers and growth "
        "timing match and the union knits in a single season."
    ),
    "malus_malus": (
        "Apple and crabapple are both Malus, so the union is fully compatible; "
        "crabapple passes vigour and disease resistance on to the scion."
    ),
    "malus_pyrus": (
        "Apple (Malus) and pear (Pyrus) will not knit: the two genera grow at "
        "different rates and the union dies back within two seasons."
    ),
    "malus_medlar": (
        "Apple and medlar sit in the same Pyrinae group and the union usually "
        "takes, but medlar is the slower, dwarfing partner and the tree stays small."
    ),
    "pyrus_medlar": (
        "Pear and medlar are both Pyrinae and do intergraft, but the growth rates "
        "differ enough that the union stays a weak point for several years."
    ),
    "quince_as_scion": (
        "Quince is grown for its rootstock value, not as a scion on other roots: a "
        "quince scion on another Pyrinae root fails to knit and dies back."
    ),
    "on_quince": (
        "Quince dwarfs the scion and brings early fruiting, but a minority of "
        "cultivars reject the union outright, so the callus can fail after a "
        "promising first season."
    ),
    "pome_on_stone": (
        "Pome fruit (apple, pear, quince, medlar) and stone fruit (Prunus) sit in "
        "different subfamilies, so no cambial union forms at all."
    ),
    "stone_on_pome": (
        "Stone fruit (Prunus) will not unite with a pome rootstock: the two groups "
        "fail at the cambium regardless of how clean the cut is."
    ),
    "cherry_other_prunus": (
        "Cherry and sour cherry belong to the Cerasus group; plum, apricot and "
        "almond rootstocks reject them even though all are Prunus."
    ),
    "other_prunus_cherry": (
        "A cherry rootstock will not carry plum, apricot or almond wood: the "
        "unions blacken and die back in the first or second season."
    ),
    "plum_damson": (
        "Plum and damson are the same Prunus group and share rootstocks and "
        "unions, so the graft is fully compatible."
    ),
    "cherry_sour_cherry": (
        "Sweet and sour cherry are close but distinct species; the union takes, "
        "yet the size difference makes it brittle on some stocks."
    ),
    "stone_on_plum_stock": (
        "Plum and damson rootstocks (St Julien, Brompton, Adesoto) accept apricot, "
        "peach and almond scions and control size, but the union is brittle and "
        "the tree lives less long than on its own seedling stock."
    ),
    "plum_stock": (
        "Peach, apricot and almond rootstocks will carry a plum or damson scion, "
        "but they are thirstier, shorter lived and less hardy than a plum stock."
    ),
    "amygdalus_group": (
        "Peach, apricot and almond intergraft readily and are used commercially as "
        "rootstocks for one another, though delayed incompatibility can appear "
        "after several seasons."
    ),
}

TECHNIQUES: Dict[str, str] = {
    "whip": "Whip-and-tongue at the bench on matched diameters, then wax the union.",
    "whip_stake": "Whip-and-tongue at the bench on matched diameters, then stake for two seasons.",
    "whip_careful": "Whip-and-tongue with a generous tongue, then stake and inspect the union yearly.",
    "whip_interstem": (
        "Whip-and-tongue the scion onto an 8-12 mm interstem first, then graft the "
        "interstem onto the stock; or bench-graft directly and keep a spare."
    ),
    "no_graft": (
        "No graft: grow the scion on its own roots, or buy a rootstock of a "
        "compatible species and graft onto that instead."
    ),
}

# (scion ids, rootstock ids, verdict, reason key, technique key).
# First matching spec wins, so a species paired with itself is always compatible.
VERDICT_SPECS: Tuple[Tuple[Tuple[str, ...], Tuple[str, ...], str, str, str], ...] = (
    (("apple", "crabapple"), ("apple", "crabapple"),
     VERDICT_COMPATIBLE, "malus_malus", "whip"),
    (("apple", "crabapple"), ("pear",),
     VERDICT_INCOMPATIBLE, "malus_pyrus", "no_graft"),
    (("pear",), ("apple", "crabapple"),
     VERDICT_INCOMPATIBLE, "malus_pyrus", "no_graft"),
    (("apple", "crabapple"), ("medlar",),
     VERDICT_CAVEAT, "malus_medlar", "whip_stake"),
    (("medlar",), ("apple", "crabapple"),
     VERDICT_CAVEAT, "malus_medlar", "whip_stake"),
    (("pear",), ("medlar",),
     VERDICT_CAVEAT, "pyrus_medlar", "whip_stake"),
    (("medlar",), ("pear",),
     VERDICT_CAVEAT, "pyrus_medlar", "whip_stake"),
    (("quince",), ("apple", "crabapple", "pear", "medlar"),
     VERDICT_INCOMPATIBLE, "quince_as_scion", "no_graft"),
    (("apple", "crabapple", "pear", "medlar"), ("quince",),
     VERDICT_CAVEAT, "on_quince", "whip_interstem"),
    (("apple", "crabapple", "pear", "quince", "medlar"),
     ("plum", "damson", "cherry", "sour cherry", "peach", "apricot", "almond"),
     VERDICT_INCOMPATIBLE, "pome_on_stone", "no_graft"),
    (("plum", "damson", "cherry", "sour cherry", "peach", "apricot", "almond"),
     ("apple", "crabapple", "pear", "quince", "medlar"),
     VERDICT_INCOMPATIBLE, "stone_on_pome", "no_graft"),
    (("cherry", "sour cherry"), ("plum", "damson", "peach", "apricot", "almond"),
     VERDICT_INCOMPATIBLE, "cherry_other_prunus", "no_graft"),
    (("plum", "damson", "peach", "apricot", "almond"), ("cherry", "sour cherry"),
     VERDICT_INCOMPATIBLE, "other_prunus_cherry", "no_graft"),
    (("plum", "damson"), ("plum", "damson"),
     VERDICT_COMPATIBLE, "plum_damson", "whip"),
    (("cherry", "sour cherry"), ("cherry", "sour cherry"),
     VERDICT_CAVEAT, "cherry_sour_cherry", "whip_careful"),
    (("plum", "damson"), ("peach", "apricot", "almond"),
     VERDICT_CAVEAT, "stone_on_plum_stock", "whip_stake"),
    (("peach", "apricot", "almond"), ("plum", "damson"),
     VERDICT_CAVEAT, "plum_stock", "whip_stake"),
    (("peach", "apricot", "almond"), ("peach", "apricot", "almond"),
     VERDICT_CAVEAT, "amygdalus_group", "whip_stake"),
)


def build_rules() -> Dict[Tuple[str, str], CompatibilityRule]:
    """Expand the ordered spec list into exactly one rule per ordered species pair."""
    rules: Dict[Tuple[str, str], CompatibilityRule] = {}
    for species in SPECIES:                     # self-pairs first, always compatible
        rules[(species.id, species.id)] = CompatibilityRule(
            species.id, species.id, VERDICT_COMPATIBLE,
            REASONS["same_species"], TECHNIQUES["whip"],
        )
    for scions, stocks, verdict, reason_key, technique_key in VERDICT_SPECS:
        for scion_id in scions:
            for stock_id in stocks:
                key = (scion_id, stock_id)
                if key in rules:
                    continue                    # first matching spec wins
                rules[key] = CompatibilityRule(
                    scion_id, stock_id, verdict,
                    REASONS[reason_key], TECHNIQUES[technique_key],
                )
    return rules


RULES: Dict[Tuple[str, str], CompatibilityRule] = build_rules()

# Phase 1 shipped exactly six bundled species, which is 6 x 6 = 36 ordered-pair
# rules. Phase 2 (task T5) widened the same table to twelve species / 144 rules.
# The phase-1 slice is kept explicit and asserted at import, so the smaller
# contract stays provably complete inside the wider one.
PHASE1_SPECIES_IDS: Tuple[str, ...] = ("apple", "pear", "quince", "plum", "cherry", "peach")


# --------------------------------------------------------------------------- #
# Bundled reference data: whip-and-tongue cut table
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class CutReference:
    band_label: str
    diameter_min_mm: float
    diameter_max_mm: float
    cut_angle_min_deg: int
    cut_angle_max_deg: int
    tongue_length_ratio: float
    tongue_start_ratio: float
    bevel_deg: int


CUT_BANDS: Tuple[CutReference, ...] = (
    CutReference("thin", 3.0, 6.0, 10, 14, 0.33, 0.33, 20),
    CutReference("medium", 6.0, 12.0, 8, 12, 0.33, 0.33, 20),
    CutReference("thick", 12.0, 25.0, 6, 10, 0.30, 0.35, 25),
)

STANDARD_CUT = CUT_BANDS[1]      # the medium band is the everyday reference
SHARPENING_NOTE = (
    "Hone both bevels on a 1000-grit stone and strop; a dull blade crushes "
    "cambium instead of slicing it, and a crushed union never calluses cleanly."
)


def _assert_data_complete() -> None:
    """Fail loudly at import time if any bundled table is incomplete."""
    if not SPECIES:
        raise DataError("no species bundled")
    species_ids = {species.id for species in SPECIES}
    if len(species_ids) != len(SPECIES):
        raise DataError("duplicate species id in SPECIES")

    for species in SPECIES:
        kinds = sorted(window.kind for window in WINDOWS if window.species_id == species.id)
        if kinds != ["rootstock", "scion"]:
            raise DataError(
                "species {0!r} must own exactly one scion and one rootstock window, got {1!r}"
                .format(species.id, kinds)
            )
    for window in WINDOWS:
        if window.species_id not in species_ids:
            raise DataError("window references unknown species {0!r}".format(window.species_id))
        for month in (window.start_month, window.end_month):
            if not 1 <= month <= 12:
                raise DataError("window month {0} out of range for {1!r}"
                                .format(month, window.species_id))

    expected_pairs = {(a, b) for a in species_ids for b in species_ids}
    missing = sorted(expected_pairs - set(RULES))
    if missing:
        raise DataError("no compatibility rule for ordered pair(s): {0}"
                        .format(", ".join("{0}/{1}".format(a, b) for a, b in missing)))
    extra = sorted(set(RULES) - expected_pairs)
    if extra:
        raise DataError("rule(s) reference unknown species: {0}"
                        .format(", ".join("{0}/{1}".format(a, b) for a, b in extra)))
    for species_id in PHASE1_SPECIES_IDS:
        if species_id not in species_ids:
            raise DataError("phase-1 species {0!r} is not bundled".format(species_id))
        kinds = sorted(w.kind for w in WINDOWS if w.species_id == species_id)
        if kinds != ["rootstock", "scion"]:
            raise DataError("phase-1 species {0!r} lacks its two windows".format(species_id))
    phase1_pairs = {(a, b) for a in PHASE1_SPECIES_IDS for b in PHASE1_SPECIES_IDS}
    if len(phase1_pairs) != 36:
        raise DataError("the phase-1 slice must hold 36 ordered pairs, got {0}"
                        .format(len(phase1_pairs)))
    missing_phase1 = sorted(phase1_pairs - set(RULES))
    if missing_phase1:
        raise DataError("phase-1 ordered pair(s) without a compatibility rule: {0}"
                        .format(", ".join("{0}/{1}".format(a, b) for a, b in missing_phase1)))

    for (scion_id, stock_id), rule in RULES.items():
        if rule.scion_id != scion_id or rule.rootstock_id != stock_id:
            raise DataError("rule key {0}/{1} does not match its own fields"
                            .format(scion_id, stock_id))
        if rule.verdict not in VERDICT_LABEL:
            raise DataError("unknown verdict {0!r} for {1}/{2}"
                            .format(rule.verdict, scion_id, stock_id))
        if not rule.reason.strip() or not rule.technique.strip():
            raise DataError("empty reason or technique for {0}/{1}".format(scion_id, stock_id))

    if len(CUT_BANDS) != 3:
        raise DataError("exactly three diameter bands are expected")
    for band in CUT_BANDS:
        if band.diameter_min_mm > band.diameter_max_mm:
            raise DataError("band {0!r} has an inverted diameter range".format(band.band_label))
        if band.cut_angle_min_deg > band.cut_angle_max_deg:
            raise DataError("band {0!r} has an inverted angle range".format(band.band_label))


_assert_data_complete()


# --------------------------------------------------------------------------- #
# Rendering helpers - aligned columns, ASCII rules, no colour-only signal
# --------------------------------------------------------------------------- #

def field_lines(pairs: Sequence[Tuple[str, str]], label_width: int = 12,
                indent: str = "  ") -> List[str]:
    """Render aligned 'label : value' rows, wrapping the value under its column."""
    head_len = len(indent) + label_width + 2
    body_width = max(PAGE_WIDTH - head_len, 20)
    lines: List[str] = []
    for label, value in pairs:
        head = "{0}{1:<{2}}: ".format(indent, label, label_width)
        wrapped = textwrap.wrap(value, width=body_width, break_long_words=False,
                                break_on_hyphens=False) or [""]
        lines.append(head + wrapped[0])
        for extra in wrapped[1:]:
            lines.append(" " * head_len + extra)
    return lines


def paragraph(text: str, indent: str = "  ") -> List[str]:
    return textwrap.wrap(text, width=PAGE_WIDTH - len(indent),
                         initial_indent=indent, subsequent_indent=indent,
                         break_long_words=False, break_on_hyphens=False)


def month_number(value: str) -> int:
    """Parse a 1-12 month argument, raising ValueError with a friendly message."""
    text = value.strip()
    try:
        number = int(text, 10)
    except ValueError:
        raise ValueError("month must be 1-12")
    if not 1 <= number <= 12:
        raise ValueError("month must be 1-12")
    return number


def resolve_species(token: str) -> Species:
    """Resolve a display name, bundled id or alias to a Species; KeyError if unknown."""
    key = " ".join(token.strip().lower().replace("_", " ").split())
    for species in SPECIES:
        if key in (species.id, species.name.lower()):
            return species
        if key in (alias.lower() for alias in species.aliases):
            return species
    raise KeyError(token)


def species_name_list() -> str:
    return ", ".join(species.name for species in SPECIES)


def valid_species_lines() -> List[str]:
    """The 'valid species: ...' list, wrapped so an error never exceeds 80 columns."""
    return textwrap.wrap("valid species: " + species_name_list(), width=PAGE_WIDTH,
                         subsequent_indent="  ")


def band_range_label(band: CutReference) -> str:
    return "{0:g}-{1:g} mm".format(band.diameter_min_mm, band.diameter_max_mm)


def band_for_diameter(diameter_mm: float) -> CutReference:
    """Pick the band a stock diameter falls into; the thinnest matching band wins."""
    for band in CUT_BANDS:
        if diameter_mm <= band.diameter_max_mm:
            return band
    return CUT_BANDS[-1]


def window_by_kind(kind: str) -> Dict[str, GraftWindow]:
    return {window.species_id: window for window in WINDOWS if window.kind == kind}


# --------------------------------------------------------------------------- #
# Usage text
# --------------------------------------------------------------------------- #

def usage_lines() -> List[str]:
    lines = [
        "GraftWhip {0} - offline fruit-tree grafting reference".format(__version__),
        "",
        "USAGE",
        "  {0} check <scion> <rootstock>  verdict, reason, technique".format(TOOL),
        "  {0} calendar [species] [--month N]  scion and rootstock windows".format(TOOL),
        "  {0} cut [--diameter MM]  whip-and-tongue angles".format(TOOL),
        "",
        "  {0} --help | --version".format(TOOL),
        "  Run it as: python3 {0} check apple apple".format(PROGRAM),
        "",
        "EXAMPLES",
        "  {0} check apple apple".format(TOOL),
        "  {0} check apple quince".format(TOOL),
        "  {0} calendar pear --month 12".format(TOOL),
        "  {0} cut --diameter 8".format(TOOL),
        "",
        "SPECIES ({0})".format(len(SPECIES)),
    ]
    lines += paragraph(species_name_list())
    lines += [
        "",
        "EXIT CODES",
        "  0  success: a verdict of compatible or compatible with caveat, or a report",
        "  2  usage or validation error",
        "  3  the ordered pair is incompatible",
        "",
    ]
    lines += paragraph("No network, no configuration and no files: the bundled tables "
                       "are the whole answer, so the same arguments always print the "
                       "same output.")
    return lines


def check_usage_lines() -> List[str]:
    lines = [
        "GraftWhip check - is this scion compatible with this rootstock?",
        "",
        "USAGE",
        "  {0} check <scion> <rootstock>".format(TOOL),
        "",
        "EXAMPLE",
        "  {0} check apple apple".format(TOOL),
        "  {0} check apple quince".format(TOOL),
        "  {0} check apple pear".format(TOOL),
        "  {0} check 'sour cherry' apple   (quote two-word names)".format(TOOL),
        "",
        "  Run it as: python3 {0} check apple apple".format(PROGRAM),
        "",
    ]
    lines += paragraph("Give both a scion and a rootstock: the rule table is ordered, so "
                       "'check pear quince' and 'check quince pear' can differ.")
    lines += ["", "SPECIES ({0})".format(len(SPECIES))]
    lines += paragraph(species_name_list())
    return lines


def calendar_usage_lines() -> List[str]:
    lines = [
        "GraftWhip calendar - when to cut scion wood and when to bench-graft.",
        "",
        "USAGE",
        "  {0} calendar [species] [--month N]".format(TOOL),
        "",
        "EXAMPLE",
        "  {0} calendar".format(TOOL),
        "  {0} calendar apple --month 1".format(TOOL),
        "  {0} calendar pear --month 12".format(TOOL),
        "  {0} calendar 'sour cherry'      (quote two-word names)".format(TOOL),
        "",
        "  Run it as: python3 {0} calendar apple --month 1".format(PROGRAM),
        "",
    ]
    lines += paragraph("--month takes 1-12 and defaults to the current calendar month. "
                       "Each row reports the scion-collection window and the "
                       "rootstock / bench-grafting window separately.")
    lines += ["", "SPECIES ({0})".format(len(SPECIES))]
    lines += paragraph(species_name_list())
    return lines


def cut_usage_lines() -> List[str]:
    lines = [
        "GraftWhip cut - whip-and-tongue cut angle reference.",
        "",
        "USAGE",
        "  {0} cut [--diameter MM]".format(TOOL),
        "",
        "EXAMPLE",
        "  {0} cut".format(TOOL),
        "  {0} cut --diameter 8".format(TOOL),
        "",
        "  Run it as: python3 {0} cut --diameter 8".format(PROGRAM),
        "",
    ]
    lines += paragraph("--diameter takes a positive stock diameter in millimetres and "
                       "echoes the matching band: thin {0}, medium {1}, thick {2}.".format(
                           band_range_label(CUT_BANDS[0]),
                           band_range_label(CUT_BANDS[1]),
                           band_range_label(CUT_BANDS[2])))
    return lines


# --------------------------------------------------------------------------- #
# check command
# --------------------------------------------------------------------------- #

def render_check(scion: Species, rootstock: Species) -> List[str]:
    rule = RULES[(scion.id, rootstock.id)]
    label = VERDICT_LABEL[rule.verdict]
    lines = ["GraftWhip compatibility check", ""]
    lines += field_lines([
        ("Scion", "{0} ({1})".format(scion.name, scion.botanical_name)),
        ("Rootstock", "{0} ({1})".format(rootstock.name, rootstock.botanical_name)),
    ], label_width=15)
    lines += [""]
    lines += field_lines([
        ("Verdict", label.upper()),
        ("Reason", rule.reason),
        ("Technique", rule.technique),
    ], label_width=15)
    lines += [""]
    lines += field_lines([
        ("Scion note", scion.notes),
        ("Rootstock note", rootstock.notes),
    ], label_width=15)
    lines += [""]
    lines += paragraph("Ordered pair, not a genus summary: swap the two species and the "
                       "answer can change.")
    return lines


def run_check(args: Sequence[str]) -> int:
    positionals: List[str] = []
    for arg in args:
        if arg.startswith("-"):
            print("error: unknown option {0!r}".format(arg), file=sys.stderr)
            print("\n".join(check_usage_lines()), file=sys.stderr)
            return EXIT_USAGE
        positionals.append(arg)

    if len(positionals) != 2:
        print("\n".join(check_usage_lines()), file=sys.stderr)
        return EXIT_USAGE

    resolved: List[Species] = []
    for index, token in enumerate(positionals):
        try:
            resolved.append(resolve_species(token))
        except KeyError:
            role = "scion" if index == 0 else "rootstock"
            print("error: unknown {0} species {1!r}".format(role, token), file=sys.stderr)
            print("\n".join(valid_species_lines()), file=sys.stderr)
            print("run '{0} check --help' for the full usage block".format(PROGRAM),
                  file=sys.stderr)
            return EXIT_USAGE

    print("\n".join(render_check(resolved[0], resolved[1])))
    rule = RULES[(resolved[0].id, resolved[1].id)]
    return EXIT_INCOMPATIBLE if rule.verdict == VERDICT_INCOMPATIBLE else EXIT_OK


# --------------------------------------------------------------------------- #
# calendar command
# --------------------------------------------------------------------------- #

def marker_cell(is_open: bool, width: int = 6) -> str:
    """The status word, padded to its column. The word itself is the signal."""
    return "{0:<{1}}".format("OPEN" if is_open else "CLOSED", width)


def wrap_footnote_lines(species_list: Sequence[Species], scion_windows: Dict[str, GraftWindow],
                        stock_windows: Dict[str, GraftWindow]) -> List[str]:
    groups: Dict[Tuple[str, str], List[str]] = {}
    for species in species_list:
        for kind_label, window in (("scion collection", scion_windows[species.id]),
                                   ("rootstock / bench grafting", stock_windows[species.id])):
            if window.crosses_year:
                groups.setdefault((kind_label, window.range_label), []).append(species.name)
    if not groups:
        return []
    lines = ["* window crosses the new year (it runs through 1 January):"]
    for (kind_label, range_label), names in sorted(groups.items()):
        lines += textwrap.wrap(
            "{0}: {1} - {2}".format(kind_label, range_label, ", ".join(names)),
            width=PAGE_WIDTH - 2, initial_indent="  ", subsequent_indent="    ",
            break_long_words=False, break_on_hyphens=False)
    return lines


def render_calendar(species_list: Sequence[Species], month: int) -> List[str]:
    scion_windows = window_by_kind("scion")
    stock_windows = window_by_kind("rootstock")

    name_width = max(max(len(species.name) for species in species_list), len("SPECIES"))
    scion_range_width = max(
        len(scion_windows[s.id].range_label) + (1 if scion_windows[s.id].crosses_year else 0)
        for s in species_list)
    stock_range_width = max(
        len(stock_windows[s.id].range_label) + (1 if stock_windows[s.id].crosses_year else 0)
        for s in species_list)
    scion_range_width = max(scion_range_width, len("SCION WINDOW"))
    stock_range_width = max(stock_range_width, len("STOCK WINDOW"))

    header = "{0:<{1}}  {2:<6}  {3:<{4}}  {5:<6}  {6}".format(
        "SPECIES", name_width, "SCION", "SCION WINDOW", scion_range_width,
        "STOCK", "STOCK WINDOW")
    underline = "{0}  {1}  {2}  {3}  {4}".format(
        "-" * name_width, "-" * 6, "-" * scion_range_width, "-" * 6, "-" * stock_range_width)

    lines = [
        "GraftWhip calendar - month used: {0} ({1})".format(MONTH_NAMES[month - 1], month),
        "",
        header,
        underline,
    ]

    open_any = False
    for species in species_list:
        scion = scion_windows[species.id]
        stock = stock_windows[species.id]
        scion_open = scion.is_open(month)
        stock_open = stock.is_open(month)
        open_any = open_any or scion_open or stock_open
        scion_text = scion.range_label + ("*" if scion.crosses_year else "")
        stock_text = stock.range_label + ("*" if stock.crosses_year else "")
        lines.append("{0:<{1}}  {2}  {3:<{4}}  {5}  {6}".format(
            species.name, name_width,
            marker_cell(scion_open), scion_text, scion_range_width,
            marker_cell(stock_open), stock_text))

    lines += [""]
    if open_any:
        lines += paragraph("OPEN means the window covers {0}; CLOSED means it does not. "
                           "The two windows move independently, so a species can be "
                           "collecting-ripe and grafting-closed on the same day."
                           .format(MONTH_NAMES[month - 1]))
    else:
        lines += paragraph("No bundled species has a scion-collection or "
                           "bench-grafting window open in {0}.".format(MONTH_NAMES[month - 1]))
        lines += paragraph("Try '{0} calendar --month 1' for a month inside the "
                           "dormant-season windows.".format(PROGRAM))

    footnote = wrap_footnote_lines(species_list, scion_windows, stock_windows)
    if footnote:
        lines += [""] + footnote
    return lines


def run_calendar(args: Sequence[str]) -> int:
    month = datetime.date.today().month
    species_token = ""
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--month" or arg.startswith("--month="):
            if arg == "--month":
                if index + 1 >= len(args):
                    print("error: --month needs a value; month must be 1-12", file=sys.stderr)
                    return EXIT_USAGE
                raw = args[index + 1]
                index += 2
            else:
                raw = arg.split("=", 1)[1]
                index += 1
            try:
                month = month_number(raw)
            except ValueError as exc:
                print("error: {0} (got {1!r})".format(exc, raw), file=sys.stderr)
                return EXIT_USAGE
            continue
        if arg.startswith("-"):
            print("error: unknown option {0!r}".format(arg), file=sys.stderr)
            print("\n".join(calendar_usage_lines()), file=sys.stderr)
            return EXIT_USAGE
        if species_token:
            print("error: calendar takes at most one species (got {0!r} and {1!r})".format(
                species_token, arg), file=sys.stderr)
            print("\n".join(valid_species_lines()), file=sys.stderr)
            return EXIT_USAGE
        species_token = arg
        index += 1

    species_list: Sequence[Species]
    if species_token:
        try:
            species_list = (resolve_species(species_token),)
        except KeyError:
            print("error: unknown species {0!r}".format(species_token), file=sys.stderr)
            print("\n".join(valid_species_lines()), file=sys.stderr)
            print("run '{0} calendar --help' for the full usage block".format(PROGRAM),
                  file=sys.stderr)
            return EXIT_USAGE
    else:
        species_list = SPECIES

    print("\n".join(render_calendar(species_list, month)))
    return EXIT_OK


# --------------------------------------------------------------------------- #
# cut command
# --------------------------------------------------------------------------- #

def render_cut(diameter_mm: float | None) -> List[str]:
    lines = ["GraftWhip whip-and-tongue cut reference", ""]
    if diameter_mm is not None:
        band = band_for_diameter(diameter_mm)
        lines += field_lines([
            ("Measured stock", "{0:g} mm".format(diameter_mm)),
            ("Matching band", "{0} ({1})".format(band.band_label.upper(),
                                                 band_range_label(band))),
            ("Band cut angle", "{0}-{1} degrees per side, {2}-{3} degrees included".format(
                band.cut_angle_min_deg, band.cut_angle_max_deg,
                band.cut_angle_min_deg * 2, band.cut_angle_max_deg * 2)),
            ("Band tongue", "{0:.2f} of the cut length, starting {1:.2f} down from the tip"
                            .format(band.tongue_length_ratio, band.tongue_start_ratio)),
            ("Band bevel", "{0} degrees".format(band.bevel_deg)),
        ], label_width=15)
        if diameter_mm > CUT_BANDS[-1].diameter_max_mm:
            lines += paragraph("Above the bundled table's 25 mm ceiling; the thick band "
                               "values still apply.")
        lines += ["", "FULL REFERENCE", ""]

    lines += field_lines([
        ("Cut angle", "{0}-{1} degrees per side, so the two faces meet at {2}-{3} degrees "
                      "included. Measure from the stem axis, not from the flat of the "
                      "blade.".format(STANDARD_CUT.cut_angle_min_deg,
                                       STANDARD_CUT.cut_angle_max_deg,
                                       STANDARD_CUT.cut_angle_min_deg * 2,
                                       STANDARD_CUT.cut_angle_max_deg * 2)),
        ("Tongue length", "{0:.2f} of the cut length: a 20-30 mm face carries a 7-10 mm "
                          "tongue, about a third of the face it sits in.".format(
                              STANDARD_CUT.tongue_length_ratio)),
        ("Tongue start", "{0:.2f} of the way down from the tip. Start the slit behind the "
                         "thin edge so the tongue keeps some body.".format(
                             STANDARD_CUT.tongue_start_ratio)),
        ("Blade bevel", "{0} degrees. {1}".format(STANDARD_CUT.bevel_deg, SHARPENING_NOTE)),
    ], label_width=15)

    lines += ["", "DIAMETER BANDS", ""]
    lines.append("  {0:<8}  {1:<11}  {2:<13}  {3:<9}  {4}".format(
        "BAND", "DIAMETER", "CUT PER SIDE", "TONGUE", "BEVEL"))
    lines.append("  {0}  {1}  {2}  {3}  {4}".format(
        "-" * 8, "-" * 11, "-" * 13, "-" * 9, "-" * 5))
    for band in CUT_BANDS:
        lines.append("  {0:<8}  {1:<11}  {2:<13}  {3:<9}  {4}".format(
            band.band_label,
            band_range_label(band),
            "{0}-{1} deg".format(band.cut_angle_min_deg, band.cut_angle_max_deg),
            "{0:.2f}".format(band.tongue_length_ratio),
            "{0} deg".format(band.bevel_deg)))

    lines += [""]
    lines += paragraph("Match the two faces by diameter before cutting: whip-and-tongue "
                       "wants stock and scion within about 2 mm of each other, otherwise "
                       "use a whip graft or a side veneer instead.")
    lines += paragraph("Stock thicker than 25 mm sits outside the bundled table; the thick "
                       "band values still apply.")
    return lines


def run_cut(args: Sequence[str]) -> int:
    diameter: float | None = None
    index = 0
    while index < len(args):
        arg = args[index]
        if arg == "--diameter" or arg.startswith("--diameter="):
            if arg == "--diameter":
                if index + 1 >= len(args):
                    print("diameter must be a positive number in mm; no value given",
                          file=sys.stderr)
                    return EXIT_USAGE
                raw = args[index + 1]
                index += 2
            else:
                raw = arg.split("=", 1)[1]
                index += 1
        else:
            print("error: unknown option {0!r}".format(arg), file=sys.stderr)
            print("\n".join(cut_usage_lines()), file=sys.stderr)
            return EXIT_USAGE

        try:
            value = float(raw)
        except ValueError:
            print("diameter must be a positive number in mm (got {0!r})".format(raw),
                  file=sys.stderr)
            return EXIT_USAGE
        if not math.isfinite(value) or value <= 0:
            print("diameter must be a positive number in mm (got {0!r})".format(raw),
                  file=sys.stderr)
            return EXIT_USAGE
        diameter = value

    print("\n".join(render_cut(diameter)))
    return EXIT_OK


# --------------------------------------------------------------------------- #
# Dispatch
# --------------------------------------------------------------------------- #

COMMANDS = {
    "check": run_check,
    "calendar": run_calendar,
    "cut": run_cut,
}

COMMAND_USAGE = {
    "check": check_usage_lines,
    "calendar": calendar_usage_lines,
    "cut": cut_usage_lines,
}

def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code; usage text goes to stderr on misuse."""
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        print("\n".join(usage_lines()), file=sys.stderr)
        return EXIT_USAGE

    command = args[0]
    rest = args[1:]

    if command in ("-h", "--help", "help"):
        print("\n".join(usage_lines()))
        return EXIT_OK
    if command in ("-V", "--version", "version"):
        print("GraftWhip {0}".format(__version__))
        return EXIT_OK

    handler = COMMANDS.get(command)
    if handler is None:
        print("error: unknown command {0!r}".format(command), file=sys.stderr)
        print("\n".join(usage_lines()), file=sys.stderr)
        return EXIT_USAGE

    if any(arg in ("-h", "--help") for arg in rest):
        print("\n".join(COMMAND_USAGE[command]()))
        return EXIT_OK

    return handler(rest)


if __name__ == "__main__":
    sys.exit(main())
