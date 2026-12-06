# SundialDial — complete Full-stack app command-line tool example app

**SundialDial** is Apache-2.0-licensed and fully open-source: a command-line tool written in Full-stack app that you can run, modify, and ship commercially without restrictions. SundialDial is a single-file, standard-library-only Python command-line tool that computes sundial geometry for a given latitude: the gnomon angle (from horizontal and from vertical), a 24-row hourly shadow-length tab…. Grab SundialDial from this repo and self-host it, or [remix it on cenius.ai](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp) — the platform grants full rebrand rights on every change.


[![License: Apache 2.0](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE) ![Stack](https://img.shields.io/badge/Stack-Full--stack%20app-3b82f6) [![Built with cenius.ai](https://img.shields.io/badge/Built%20with-cenius.ai-8b5cf6)](https://cenius.ai)

[![Open in cenius.ai](https://img.shields.io/badge/▶%20Open%20%26%20edit%20in-cenius.ai-8b5cf6?style=for-the-badge)](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp)

> **▶ [Open & edit in cenius.ai](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp)** — one click to an editable workspace: describe changes in plain English, get an instant preview, one-click deploy and host. Modifications made on the platform come with full rebrand & relicense rights.

_Local clone? See [Quick start](#quick-start) below. cenius.ai is the zero-setup path._

## Demo

![SundialDial demo — command-line tool built with Full-stack app](.github/media/hero.gif)

▶ **[Full demo walkthrough](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp)** — watch it on the project page · [download MP4](.github/media/demo.mp4)

## Screenshots

<img src=".github/media/shot-1.png" width="32%" alt="SundialDial command-line tool screenshot 1"/>

## Quick start

```bash
./install.sh   # installs dependencies + seeds demo data
```

See [`INSTALL.md`](INSTALL.md) for full setup and usage instructions.

## Usage guide

Three subcommands, one shared solar model, so `gnomon`, `shadow` and `analemma`
always agree with each other for a given latitude and date.

```
python3 sundialdial.py <command> [flags]
```

Run `python3 sundialdial.py --help` for the command list, or
`python3 sundialdial.py <command> --help` for the flags, ranges and defaults of
one command.

---

### 1. Sizing a gnomon for your latitude

You are cutting a horizontal dial plate and need the style height.

```bash
$ python3 sundialdial.py gnomon --lat 51.5 --date 2024-03-20
SundialDial — gnomon angle
──────────────────────────
latitude                          51.5°
date                          2024-03-20
declination                        0.0°
solar-noon altitude               38.5°
gnomon angle from horizontal      51.5°
gnomon angle from vertical        38.5°
```

Reading it:

- **gnomon angle from horizontal** is the style's tilt above the dial plate. For
  a horizontal dial it equals the latitude — 51.5° in London.
- **gnomon angle from vertical** is the complement, 90 − latitude, which is the
  angle you set a bevel gauge to when cutting the style from square stock.
- **solar-noon altitude** is how high the sun stands at local noon on that date
  (38.5° at the March equinox at 51.5° N). It is what fixes the style angle, and
  it is also the altitude of the shortest shadow your dial will cast.

Southern hemisphere latitudes are negative and work exactly the same way:

_Full guide: [`USAGE.md`](USAGE.md)_

## Features

- Gnomon angle by latitude
- Hourly shadow length table
- Analemma correction offset

## Architecture

Open the repo and you'll find a complete Full-stack app application (22 files). Top-level layout: `tests/`. One command (`./install.sh`) covers dependency setup and demo-data seeding. Installation walkthrough: [`INSTALL.md`](INSTALL.md).

## FAQ

### How do I self-host SundialDial?

It runs entirely on your own machine. Clone, run `./install.sh`, and follow [`INSTALL.md`](INSTALL.md) — the whole stack is in this repo, no external dependencies required.

### What if I want to add features to SundialDial without coding?

Non-developers can use [cenius.ai](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp) to make changes. Describe your goal in everyday language and the platform delivers an updated, ready-to-run project — zero coding on your part.

### Which technology stack does SundialDial use?

SundialDial is a Full-stack app application — and this repository holds the complete, runnable source, not a stripped-down sample. Highlights include hourly shadow length table.

### What license does SundialDial use?

Confirmed free for commercial use — MIT terms let you incorporate, resell, or ship it in any product. [LICENSE](LICENSE).

### Can I remove the SundialDial name and use my own?

Rebranding is straightforward under the MIT license — change what you want in the source. Or [open it on cenius.ai](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp): the platform handles the changes and grants full rebrand rights on the result.

## License & rebranding

Released under the [Apache License 2.0](LICENSE) (© 2026 Cenius AI) — free for personal and commercial use. The Cenius name/logo are trademarks (see NOTICE).

**Need a customized version?** [Remix this app on cenius.ai](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp) — modifications made on the platform come with **full rebrand & relicense rights** over your derivative.

## Built with cenius.ai

This entire application — code, design, seeded demo data — was generated on **[cenius.ai](https://cenius.ai)** from a plain-English description.

- 🚀 [Build your own app on cenius.ai](https://cenius.ai)
- 🎛️ [Remix SundialDial on the marketplace](https://cenius.ai/marketplace/p/sundialdial?ref=gh&utm_campaign=sundialdial-webapp) — open it in a workspace, prompt for changes, and ship your own version.

More open-source apps: [the Cenius-ai catalog](https://github.com/Cenius-ai) · [showcase index](https://github.com/Cenius-ai/showcase)
