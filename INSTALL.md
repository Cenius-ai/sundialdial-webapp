# Installing SundialDial

SundialDial is one Python file plus a standard-library test suite. There is no
database, no service, no environment file and no secret to configure.

## Prerequisites

| Requirement | Notes |
| --- | --- |
| Python 3.9 or newer | `python3 --version`. 3.11 is the reference interpreter. |
| A shell (`bash` or `sh`) | Only to run the optional helper scripts. |

Nothing else is needed. **No** pip package is required at runtime, so no system
libraries, compilers or dev headers are involved.

Verify:

```bash
python3 --version
```

## Install

1. Unpack the project and enter it:

   ```bash
   cd sundialdial
   ```

2. Run the setup script (installs the project itself, then exits):

   ```bash
   bash install.sh
   ```

   It refreshes `pip`/`setuptools`/`wheel`, installs this project so that the
   `sundialdial` console script lands on `PATH`, and then runs a self-check of
   all three subcommands. It never starts a long-running process, never uses
   `sudo`, never touches a system package manager, and is safe to re-run.

   Skipping this step is fine: `python3 sundialdial.py …` always works from the
   checkout without any install.

3. (Optional) confirm the tool answers:

   ```bash
   python3 sundialdial.py --version
   python3 sundialdial.py gnomon --lat 51.5 --date 2024-03-20
   ```

## Run

```bash
python3 sundialdial.py --help          # or, after install.sh: sundialdial --help
python3 sundialdial.py gnomon   --lat 51.5
python3 sundialdial.py shadow   --lat 51.5 --height 1
python3 sundialdial.py analemma --date 2024-03-20 --lon 0 --utc-offset 0
```

There is no server and no port to open. See `USAGE.md` for walkthroughs.

## Test

```bash
python3 -m unittest discover -s tests
```

or, if pytest is available:

```bash
python3 -m pytest tests
```

Both run the same 37 tests, offline, with no fixtures to download.

## Demo

```bash
bash demo.sh
```

Prints every subcommand's real output with fixed dates, then shows a rejected
input exiting with status 2. Non-interactive.

## Uninstall

```bash
python3 -m pip uninstall sundialdial    # only if you ran install.sh
```

Deleting the directory is otherwise a complete uninstall — nothing is written
outside it except the optional console script above.
