# GraftWhip — complete Full-stack app command-line tool example app

Want to run your own command-line tool without paying for SaaS? **GraftWhip** is a free, Apache-2.0-licensed Full-stack app project that you can clone and self-host today. GraftWhip is a single-file, standard-library-only Python command-line tool for fruit-tree grafters: you pass a scion species and a rootstock species to `graftwhip check` and get a compatibility verdict with a one-line…. Every GraftWhip feature — every screen, every seed record — is here. [Open GraftWhip on cenius.ai](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp) to modify it without writing code.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![GraftWhip demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Watch the full demo video](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp)** — the complete walkthrough, playing on the project's cenius.ai page · [MP4 file](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="GraftWhip command-line tool screenshot 1"/> <img src=".github/media/shot-2.png" width="32%" alt="GraftWhip command-line tool screenshot 2"/>

## Usage guide

Three commands, one file, no setup. Every example below is real output from
`graftwhip.py` 2.0.0.

### `check <scion> <rootstock>` — will this scion take?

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

_Full guide: [`USAGE.md`](USAGE.md)_

## Features

- Scion/rootstock compatibility check
- Per-species grafting calendar
- Whip-and-tongue cut angle reference

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Architecture

Folder layout not shown. `install.sh` provisions dependencies and seeds demo data so the app starts with something real to explore. Built in Full-stack app (22 files). Step-by-step setup guide: [`INSTALL.md`](INSTALL.md).

## FAQ

### What does it take to self-host GraftWhip?

Pull the repo, run `./install.sh`, and you are up — the script installs packages and pre-seeds the database. [`INSTALL.md`](INSTALL.md) covers any platform-specific tweaks.

### Can I build a business on GraftWhip?

It is. Apache-2.0 licensing means you can build a product on it, sell it, or use it inside a company with no fees. Details: [LICENSE](LICENSE).

### Can I remove the GraftWhip name and use my own?

Absolutely. [Open it on cenius.ai](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp) and remix it there — platform modifications come with full rebrand and relicense rights over your derivative, so the result is entirely yours.

### What if I want to add features to GraftWhip without coding?

Yes — [load it on cenius.ai](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp), describe the change in plain English, and you get back a fresh build with your modification applied.

### How is GraftWhip built technically?

GraftWhip runs on Full-stack app. This repo holds the full production source: you can inspect every part of it before deploying. Highlights include per-species grafting calendar.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix GraftWhip on the marketplace](https://cenius.ai/marketplace/p/graftwhip?ref=gh&utm_campaign=graftwhip-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
