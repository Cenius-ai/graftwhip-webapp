# Using GraftWhip

Three commands, one file, no setup. Every example below is real output from
`graftwhip.py` 2.0.0.

## `check <scion> <rootstock>` — will this scion take?

```bash
python3 graftwhip.py check apple apple
```

```
GraftWhip compatibility check

  Scion          : Apple (Malus domestica)
  Rootstock      : Apple (Malus domestica)

  Verdict        : COMPATIBLE
  Reason         : Scion and rootstock are the same species, so cambium layers
                   and growth timing match and the union knits in a single
                   season.
  Technique      : Whip-and-tongue at the bench on matched diameters, then wax
                   the union.
...
```

The verdict is one of three tiers:

| Verdict | Exit code | Meaning |
| ------- | --------- | ------- |
| `COMPATIBLE` | 0 | the union knits normally |
| `COMPATIBLE WITH CAVEAT` | 0 | it takes, but with a documented risk (dwarfing, cultivar-dependent rejection, brittle union) |
| `INCOMPATIBLE` | 3 | no union forms; the reason says why and the technique line says what to do instead |

The rule table is **ordered**: `check pear quince` is compatible with caveat (quince
dwarfs pear), while `check quince pear` is incompatible (a quince scion on a pear
root is not a graft anyone makes). Always pass the scion first.

Names resolve through display name, bundled id or alias — `apple`, `Apple`,
`malus` and `cider apple` are the same species:

```bash
python3 graftwhip.py check malus cydonia     # Apple (Malus domestica) / Quince (Cydonia oblonga)
```

Exactly one rule exists for every ordered pair of the twelve bundled species
(144 in all), enforced at import time, so a recognised pair can never fall through
to an "unknown" answer.

Missing arguments print the check usage block — the one that shows
`graftwhip.py check apple apple` — and exit `2`. An unknown name prints the bad
token and every valid species, and exits `2`:

```bash
$ python3 graftwhip.py check apple banana
error: unknown rootstock species 'banana'
valid species: Apple, Crab apple, Pear, Quince, Medlar, Plum, Damson, Cherry,
  Sour cherry, Peach, Apricot, Almond
run 'graftwhip.py check --help' for the full usage block
```

## `calendar [species] [--month N]` — is the window open?

```bash
python3 graftwhip.py calendar --month 3
```

```
GraftWhip calendar - month used: March (3)

SPECIES      SCION   SCION WINDOW           STOCK   STOCK WINDOW
-----------  ------  ---------------------  ------  -----------------
Apple        CLOSED  December to February*  OPEN    February to April
Crab apple   CLOSED  December to February*  OPEN    February to April
Pear         CLOSED  December to February*  OPEN    January to March
...
```

Each row carries **two independent markers**: scion-wood collection and rootstock /
bench grafting. In January apple reads scion `OPEN`, stock `CLOSED`; in March the
same species reads the other way round:

```bash
python3 graftwhip.py calendar apple --month 1
python3 graftwhip.py calendar apple --month 3
```

A `*` marks a window that **crosses the new year**; the footnote spells it out:

```
* window crosses the new year (it runs through 1 January):
  scion collection: December to February - Apple, Crab apple, Pear, Plum, ...
```

`--month` takes `1`-`12` (or `--month=3`) and defaults to today's month, which is
always named in the header. A month with nothing open says so and points at
January:

```
$ python3 graftwhip.py calendar --month 7
No bundled species has a scion-collection or bench-grafting window open in July.
Try 'graftwhip.py calendar --month 1' for a month inside the dormant-season windows.
```

Out-of-range months print `month must be 1-12` and exit `2`; an unknown species
prints the token plus the valid list and exits `2`.

## `cut [--diameter MM]` — what do I cut?

```bash
python3 graftwhip.py cut --diameter 8
```

```
GraftWhip whip-and-tongue cut reference

  Measured stock : 8 mm
  Matching band  : MEDIUM (6-12 mm)
  Band cut angle : 8-12 degrees per side, 16-24 degrees included
  Band tongue    : 0.33 of the cut length, starting 0.33 down from the tip
  Band bevel     : 20 degrees

FULL REFERENCE
  Cut angle     : 8-12 degrees per side, ...
  Tongue length : 0.33 of the cut length: a 20-30 mm face carries a 7-10 mm tongue
  Tongue start  : 0.33 of the way down from the tip. Start the slit behind the
                  thin edge so the tongue keeps some body.
  Blade bevel   : 20 degrees. Hone both bevels on a 1000-grit stone and strop; ...

DIAMETER BANDS

  BAND      DIAMETER     CUT PER SIDE   TONGUE     BEVEL
  --------  -----------  -------------  ---------  -----
  thin      3-6 mm       10-14 deg      0.33       20 deg
  medium    6-12 mm      8-12 deg       0.33       20 deg
  thick     12-25 mm     6-10 deg       0.30       25 deg
```

Boundary values belong to the thinner band (`6 mm` is thin, `6.5 mm` is medium);
`--diameter` is a lookup into the bundled table, not a formula. Stock above 25 mm
gets the thick band plus a note that it is outside the table.

`--diameter abc`, `--diameter 0` and `--diameter -3` all print
`diameter must be a positive number in mm` and exit `2`.

## Scripting

Results go to stdout, errors to stderr, and the exit code tells you the verdict, so
the tool drops into a shell pipeline without parsing:

```bash
if python3 graftwhip.py check pear plum >/dev/null; then
    echo "safe to graft"
fi

python3 graftwhip.py calendar --month 2 | grep OPEN
```

Output is plain ASCII, wrapped to 80 columns, with no colour or escape sequences
anywhere, and byte-identical for identical arguments on a terminal and in a pipe —
diff two runs and nothing changes.
