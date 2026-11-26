# Installing GraftWhip

GraftWhip is a single Python file that uses only the standard library, so
"installing" it means putting the directory somewhere and checking that the
interpreter is new enough. Nothing is downloaded, compiled, registered or run as a
service.

## Prerequisites (install these yourself, if missing)

| Requirement | Notes |
| ----------- | ----- |
| Python 3.8 or newer | `python3 --version`. Developed and tested on 3.11. |
| POSIX shell | Only for `install.sh` and `demo.sh`; the tool itself needs nothing but Python. |

No root, no administrator rights and no system packages are required. There is no
database, no server, no background process and no account system.

## Step 1 — run the setup check

```bash
bash install.sh
```

Expected output:

```
python 3.11.15 ... ok
graftwhip 2.0.0 ... ok (12 species, 24 windows, 144 rules, 3 cut bands)

Setup complete. No third-party packages are required at runtime.
```

The script is idempotent: run it as often as you like, it changes nothing. It
exits non-zero only if `python3` is missing or too old, or if the bundled tables
fail their completeness assertion (which would be a bug in the shipped file, not
in your machine). It never starts the tool.

## Step 2 — confirm the tool answers

```bash
python3 graftwhip.py --help
python3 graftwhip.py check apple apple
```

`--help` exits `0`; a bare `python3 graftwhip.py` prints the same usage block and
exits `2` so a mis-typed invocation is detectable in scripts.

## Step 3 — optional: reproduce the test suite

The tool needs no packages. The suite does:

```bash
python3 -m pip install -r requirements.txt   # pytest==8.3.4, test-only
python3 -m pytest -q
python3 graftwhip_selftest.py
```

Both must finish green. `graftwhip_selftest.py` shells the CLI for all 144 ordered
pairs and all 144 species-months; it takes a few seconds and needs no network.

## Where to put it

Any directory. `graftwhip.py` reads no files and writes none, so it works from a
read-only location, from a USB stick, or from a phone-accessible share:

```bash
cp graftwhip.py /usr/local/bin/graftwhip     # optional: make it callable by name
python3 /usr/local/bin/graftwhip check pear quince
```

There is no configuration file, no environment variable that must be set, and no
state carried between runs. No environment variable changes the output either:
GraftWhip never emits colour or ANSI escapes, so a terminal, a pipe and a file
all receive the same bytes for the same arguments.

## Uninstalling

Delete the directory. Nothing else was created.
