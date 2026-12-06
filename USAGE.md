# Using SundialDial

Three subcommands, one shared solar model, so `gnomon`, `shadow` and `analemma`
always agree with each other for a given latitude and date.

```
python3 sundialdial.py <command> [flags]
```

Run `python3 sundialdial.py --help` for the command list, or
`python3 sundialdial.py <command> --help` for the flags, ranges and defaults of
one command.

---

## 1. Sizing a gnomon for your latitude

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

```bash
$ python3 sundialdial.py gnomon --lat -33.9 --date 2024-03-20
…
solar-noon altitude               56.1°
gnomon angle from horizontal     -33.9°
gnomon angle from vertical       123.9°
```

Omit `--date` to use today.

## 2. Building an hourly shadow-length table for a class demo

You have a 1 m vertical gnomon (a metre rule taped upright) and want to know how
far the shadow reaches at each solar hour.

```bash
$ python3 sundialdial.py shadow --lat 51.5 --date 2024-03-20 --height 1
SundialDial — hourly shadow table
─────────────────────────────────
latitude 51.5°   date 2024-03-20   gnomon height 1.00 m
solar hour 0 = solar midnight, 12 = solar noon

 hour  │ altitude°  │ shadow m  │ min
───────┼────────────┼───────────┼─────
  0    │            │           │
  1    │            │           │
  2    │            │           │
  3    │            │           │
  4    │            │           │
  5    │            │           │
  6    │            │           │
  7    │        9.2 │      6.15 │
  8    │       18.1 │      3.06 │
  9    │       26.1 │      2.04 │
 10    │       32.6 │      1.57 │
 11    │       36.9 │      1.33 │
 12    │       38.5 │      1.26 │  ◀
 13    │       36.9 │      1.33 │
 14    │       32.6 │      1.57 │
 15    │       26.1 │      2.04 │
 16    │       18.1 │      3.06 │
 17    │        9.2 │      6.15 │
 18    │            │           │
 …
 23    │            │           │
───────┴────────────┴───────────┴─────
◀ shortest shadow (solar noon)
blank cells = sun at or below the horizon
```

- 24 rows, one per whole solar hour: 0 = solar midnight, 12 = solar noon. They
  are *solar* hours, so they are not shifted by longitude or daylight saving —
  use `analemma` for that.
- `shadow m = height / tan(altitude)`; the default height is 1 m.
- Night rows print blank cells rather than disappearing, so the table always has
  24 rows and you can see the sunrise/sunset boundary move with the season.
- Exactly one row carries the `◀` marker: solar noon, where the sun is highest
  and the shadow shortest (`min` column). During polar night no row is marked.

Scale it to a real gnomon by changing the height — the table scales linearly:

```bash
$ python3 sundialdial.py shadow --lat 51.5 --date 2024-06-21 --height 2.5
…
 12    │       61.9 │      1.33 │  ◀
```

Midsummer at 51.5° N: the noon sun is 61.9° up, so even a 2.5 m pole throws only
a 1.33 m shadow.

To save a table for a handout:

```bash
python3 sundialdial.py shadow --lat 51.5 --date 2024-06-21 > solstice.txt
```

The report is plain UTF-8 text on stdout; diagnostics only ever go to stderr.

## 3. Converting solar noon to clock time

A dial shows *apparent solar* time. To compare it with your watch you need the
equation of time plus a longitude/UTC-offset correction.

```bash
$ python3 sundialdial.py analemma --date 2024-03-20
SundialDial — analemma correction
─────────────────────────────────
date                          2024-03-20
longitude                          0.0°
utc offset                        0.0 h
equation of time               -7.5 min
longitude correction            0.0 min
utc-offset correction           0.0 min
total offset                   -7.5 min
solar-noon clock time             12:07
```

Reading it:

- **equation of time** is how far the real sun runs ahead of (positive) or
  behind (negative) the mean sun on that date. Near 20 March the sun is about
  7.5 minutes slow, so solar noon happens at 12:07 mean time.
- **longitude correction** is `4 × longitude` minutes: one degree east of your
  time-zone meridian moves every solar event four minutes earlier.
- **utc-offset correction** is `−60 × UTC offset` minutes.
- **total offset** is the sum of those three; the solar-noon clock time is
  `12:00 − total offset`.

East of Greenwich, with a clock on UTC+1:

```bash
$ python3 sundialdial.py analemma --date 2024-03-20 --lon 15 --utc-offset 1
…
equation of time               -7.5 min
longitude correction           60.0 min
utc-offset correction         -60.0 min
total offset                   -7.5 min
solar-noon clock time             12:07
```

The longitude and time-zone corrections cancel, leaving only the equation of
time — exactly what you would expect for a site on its zone's central meridian.

The equation of time swings about ±16 minutes across the year; try
`--date 2024-11-03` (about +16.4 min, solar noon at 11:44) and
`--date 2024-02-11` (about −14.2 min, solar noon at 12:14).

---

## Errors and exit codes

Every rejected input produces exactly one line on stderr, nothing on stdout, and
exit status 2 — never a traceback:

```bash
$ python3 sundialdial.py shadow --lat 120
sundialdial: --lat must be between -90 and 90 (got '120')
$ echo $?
2

$ python3 sundialdial.py analemma --lon 200
sundialdial: --lon must be between -180 and 180 (got '200')

$ python3 sundialdial.py shadow --lat 51.5 --height 0
sundialdial: --height must be greater than 0 (got '0')

$ python3 sundialdial.py shadow --lat 51.5 --date 2024-13-40
sundialdial: --date must be a real calendar date in YYYY-MM-DD format (got '2024-13-40')

$ python3 sundialdial.py gnomon --lat abc
sundialdial: --lat must be a number between -90 and 90 (got 'abc')
```

| Exit | Meaning |
| --- | --- |
| 0 | success (also `--help`, `--version`, bare invocation) |
| 2 | rejected input — one diagnostic line on stderr |

## Colour

The accent colour (the `◀` marker and the header rule) is emitted only when
stdout is an interactive terminal. Piping to a file, or setting `NO_COLOR=1` or
`TERM=dumb`, gives clean plain text. `--no-color` forces plain text.

## Quick reference

```bash
python3 sundialdial.py gnomon   --lat 51.5
python3 sundialdial.py gnomon   --lat 51.5 --date 2024-03-20
python3 sundialdial.py shadow   --lat 51.5 --height 2.5
python3 sundialdial.py analemma --date 2024-06-21 --lon -0.1 --utc-offset 0
python3 sundialdial.py --help
bash demo.sh
```
