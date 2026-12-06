#!/usr/bin/env python3
"""SundialDial - gnomon angles, hourly shadow lengths and analemma corrections.

A single-file, standard-library-only command line tool for sundial work.

    python3 sundialdial.py gnomon    --lat 51.5 --date 2024-03-20
    python3 sundialdial.py shadow    --lat 51.5 --date 2024-03-20 --height 1
    python3 sundialdial.py analemma  --date 2024-03-20 --lon 0 --utc-offset 0

Results go to stdout as plain UTF-8 text, diagnostics to stderr, and every
rejected input exits with status 2 and a single line of explanation.
"""

from __future__ import annotations

import argparse
import math
import os
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime
from typing import NoReturn, Sequence

__version__ = "1.0.0"

PROG = "sundialdial"

# --- committed design tokens -------------------------------------------------
# calm-precise / terminal dark / monospace / one accent (hue 153).
# The accent is the single primary-status colour: the shortest-shadow marker
# and the header rule. Nothing else is coloured, and no signal is colour-only.
ACCENT_OKLCH = "oklch(0.58 0.12 153)"
ACCENT_HEX = "#368e57"
ACCENT_RGB = (0x36, 0x8E, 0x57)
TEXT_HEX = "#e6ece8"
MUTED_HEX = "#7d8a82"
RULE_HEX = "#2a3630"

RULE_GLYPH = "\u2500"  # ─
STAKE_GLYPH = "\u2502"  # │
MIN_MARKER = "\u25c0"  # ◀

LAT_RANGE = (-90.0, 90.0)
LON_RANGE = (-180.0, 180.0)
UTC_RANGE = (-12.0, 14.0)
DEFAULT_HEIGHT_M = 1.0

_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# --- errors -----------------------------------------------------------------
class CliError(Exception):
    """A user-facing problem that ends the run with one line and status 2."""

    exit_status = 2

    def __init__(self, flag: str, message: str) -> None:
        super().__init__(message)
        self.flag = flag
        self.message = message


# --- solar core -------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class SolarDay:
    """Declination, equation of time and solar-noon altitude for one day."""

    latitude_deg: float
    date_iso: str
    declination_deg: float
    eot_minutes: float
    noon_altitude_deg: float


@dataclass(frozen=True, slots=True)
class ShadowRow:
    """One whole solar hour of the shadow table; None means sun below horizon."""

    solar_hour: int
    altitude_deg: float | None
    shadow_length_m: float | None
    is_minimum: bool


@dataclass(frozen=True, slots=True)
class ShadowTable:
    """The 24 rows of one day, solar hours 0 (midnight) through 23."""

    latitude_deg: float
    date_iso: str
    gnomon_height_m: float
    declination_deg: float

    def rows(self) -> tuple[ShadowRow, ...]:
        return build_rows(self.latitude_deg, self.declination_deg, self.gnomon_height_m)


@dataclass(frozen=True, slots=True)
class GnomonResult:
    """The style angle of a horizontal dial plus the geometry behind it."""

    latitude_deg: float
    date_iso: str
    declination_deg: float
    noon_altitude_deg: float
    gnomon_angle_from_horizontal_deg: float
    gnomon_angle_from_vertical_deg: float


@dataclass(frozen=True, slots=True)
class AnalemmaCorrection:
    """Equation of time plus longitude/UTC corrections for one date."""

    date_iso: str
    eot_minutes: float
    longitude_deg: float
    utc_offset_hours: float

    @property
    def longitude_correction_minutes(self) -> float:
        return 4.0 * self.longitude_deg

    @property
    def utc_correction_minutes(self) -> float:
        return -60.0 * self.utc_offset_hours

    @property
    def total_offset_minutes(self) -> float:
        return (
            self.eot_minutes
            + self.longitude_correction_minutes
            + self.utc_correction_minutes
        )

    def solar_noon_clock(self) -> tuple[int, int]:
        """Clock time of apparent solar noon, as an (hour, minute) pair."""
        minutes = 12 * 60 - self.total_offset_minutes
        wrapped = minutes % (24 * 60)
        hour = int(wrapped // 60)
        minute = int(round(wrapped - hour * 60))
        if minute == 60:
            hour, minute = (hour + 1) % 24, 0
        return hour, minute


def julian_day(day: date) -> float:
    """Julian Day for 00:00 UT of the given calendar date."""
    return day.toordinal() + 1721424.5


def solar_position(day: date) -> tuple[float, float]:
    """Low-precision solar series: (declination in degrees, EoT in minutes).

    Closed-form Astronomical-Almanac approximation, evaluated at 00:00 UT so a
    given date always produces identical numbers.
    """
    days_since_j2000 = julian_day(day) - 2451545.0
    mean_longitude_deg = 280.460 + 0.9856474 * days_since_j2000
    mean_anomaly = math.radians((357.528 + 0.9856003 * days_since_j2000) % 360.0)
    ecliptic_longitude = math.radians(
        (mean_longitude_deg + 1.915 * math.sin(mean_anomaly) + 0.020 * math.sin(2.0 * mean_anomaly))
        % 360.0
    )
    obliquity = math.radians(23.439 - 0.0000004 * days_since_j2000)

    declination_deg = math.degrees(
        math.asin(math.sin(obliquity) * math.sin(ecliptic_longitude))
    )
    right_ascension_deg = math.degrees(
        math.atan2(math.cos(obliquity) * math.sin(ecliptic_longitude), math.cos(ecliptic_longitude))
    )
    # Equation of time = mean longitude - right ascension, wrapped to +/-180 deg.
    eot_deg = ((mean_longitude_deg - right_ascension_deg + 180.0) % 360.0) - 180.0
    return declination_deg, 4.0 * eot_deg


def solar_altitude_deg(latitude_deg: float, declination_deg: float, solar_hour: int) -> float:
    """Altitude of the sun at a whole solar hour (hour angle 15 deg per hour)."""
    hour_angle = math.radians(15.0 * (solar_hour - 12))
    lat = math.radians(latitude_deg)
    dec = math.radians(declination_deg)
    sin_altitude = math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour_angle)
    return math.degrees(math.asin(max(-1.0, min(1.0, sin_altitude))))


def solar_day(latitude_deg: float, day: date) -> SolarDay:
    """Everything the gnomon and shadow commands need about one day."""
    declination_deg, eot_minutes = solar_position(day)
    return SolarDay(
        latitude_deg=latitude_deg,
        date_iso=day.isoformat(),
        declination_deg=declination_deg,
        eot_minutes=eot_minutes,
        noon_altitude_deg=solar_altitude_deg(latitude_deg, declination_deg, 12),
    )


def gnomon_result(model: SolarDay) -> GnomonResult:
    return GnomonResult(
        latitude_deg=model.latitude_deg,
        date_iso=model.date_iso,
        declination_deg=model.declination_deg,
        noon_altitude_deg=model.noon_altitude_deg,
        gnomon_angle_from_horizontal_deg=model.latitude_deg,
        gnomon_angle_from_vertical_deg=90.0 - model.latitude_deg,
    )


def shadow_table(latitude_deg: float, day: date, height_m: float) -> ShadowTable:
    return ShadowTable(
        latitude_deg=latitude_deg,
        date_iso=day.isoformat(),
        gnomon_height_m=height_m,
        declination_deg=solar_position(day)[0],
    )


def build_rows(
    latitude_deg: float, declination_deg: float, height_m: float
) -> tuple[ShadowRow, ...]:
    """24 rows, one per whole solar hour; night hours carry no values.

    Solar noon is where the sun stands highest, so the shortest shadow always
    falls on hour 12 whenever the sun rises at all - that is the single row
    that carries the minimum marker. During polar night no row is marked.
    """
    altitudes = [
        solar_altitude_deg(latitude_deg, declination_deg, hour) for hour in range(24)
    ]
    noon_is_daylight = altitudes[12] > 0.0
    rows: list[ShadowRow] = []
    for hour, altitude in enumerate(altitudes):
        if altitude > 0.0:
            length_m = height_m / math.tan(math.radians(altitude))
            rows.append(
                ShadowRow(
                    solar_hour=hour,
                    altitude_deg=altitude,
                    shadow_length_m=length_m,
                    is_minimum=noon_is_daylight and hour == 12,
                )
            )
        else:
            rows.append(
                ShadowRow(solar_hour=hour, altitude_deg=None, shadow_length_m=None, is_minimum=False)
            )
    return tuple(rows)


# --- validation -------------------------------------------------------------
def parse_float(flag: str, raw: str, low: float, high: float) -> float:
    """Parse one numeric flag, rejecting junk and anything outside [low, high]."""
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise CliError(
            flag, f"{flag} must be a number between {low:g} and {high:g} (got {raw!r})"
        ) from None
    if math.isnan(value) or math.isinf(value) or not low <= value <= high:
        raise CliError(flag, f"{flag} must be between {low:g} and {high:g} (got {raw!r})")
    return value


def parse_height(raw: str) -> float:
    """Parse --height: any finite number greater than zero, in metres."""
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise CliError(
            "--height", f"--height must be a number greater than 0 (got {raw!r})"
        ) from None
    if math.isnan(value) or math.isinf(value) or value <= 0.0:
        raise CliError("--height", f"--height must be greater than 0 (got {raw!r})")
    return value


def parse_date(raw: str | None) -> date:
    """Parse --date as strict ISO YYYY-MM-DD; None means today."""
    if raw is None:
        return date.today()
    text = raw.strip()
    if not _ISO_DATE.match(text):
        raise CliError(
            "--date", f"--date must be an ISO date in YYYY-MM-DD format (got {raw!r})"
        )
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise CliError(
            "--date", f"--date must be a real calendar date in YYYY-MM-DD format (got {raw!r})"
        ) from None


# --- colour -----------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Palette:
    """ANSI wrapper that is a no-op unless stdout is an interactive terminal."""

    accent: str = ""
    dim: str = ""
    bold: str = ""
    reset: str = ""

    @classmethod
    def for_stream(cls, stream: object, force_plain: bool = False) -> "Palette":
        if force_plain or os.environ.get("NO_COLOR", "") != "":
            return cls()
        if os.environ.get("TERM", "") == "dumb":
            return cls()
        if not getattr(stream, "isatty", lambda: False)():
            return cls()
        red, green, blue = ACCENT_RGB
        return cls(
            accent=f"\x1b[38;2;{red};{green};{blue}m",
            dim="\x1b[2m",
            bold="\x1b[1m",
            reset="\x1b[0m",
        )


# --- rendering --------------------------------------------------------------
LABEL_WIDTH = 30
VALUE_WIDTH = 9


def _num(value: float, places: int) -> str:
    """Fixed-decimal text with negative zero normalised away (no '-0.0')."""
    rounded = round(value, places)
    if rounded == 0.0:
        rounded = 0.0
    return f"{rounded:.{places}f}"


def _headline(palette: Palette, title: str) -> list[str]:
    rule = RULE_GLYPH * len(title)
    return [title, f"{palette.accent}{rule}{palette.reset}"]


def _labelled(palette: Palette, label: str, value: str) -> str:
    return f"{palette.dim}{label:<{LABEL_WIDTH}}{palette.reset}{value:>{VALUE_WIDTH}}"


def render_gnomon(result: GnomonResult, palette: Palette) -> list[str]:
    return _headline(palette, "SundialDial \u2014 gnomon angle") + [
        _labelled(palette, "latitude", f"{_num(result.latitude_deg, 1)}\u00b0"),
        _labelled(palette, "date", result.date_iso),
        _labelled(palette, "declination", f"{_num(result.declination_deg, 1)}\u00b0"),
        _labelled(palette, "solar-noon altitude", f"{_num(result.noon_altitude_deg, 1)}\u00b0"),
        _labelled(
            palette,
            "gnomon angle from horizontal",
            f"{_num(result.gnomon_angle_from_horizontal_deg, 1)}\u00b0",
        ),
        _labelled(
            palette,
            "gnomon angle from vertical",
            f"{_num(result.gnomon_angle_from_vertical_deg, 1)}\u00b0",
        ),
    ]


HOUR_WIDTH = 6
ALT_WIDTH = 10
SHADOW_WIDTH = 9
MARK_WIDTH = 4
COLUMN_GAP = f" {STAKE_GLYPH} "
HOUR_HEADER = "hour"
ALT_HEADER = "altitude\u00b0"
SHADOW_HEADER = "shadow m"
MARK_HEADER = "min"


def _table_rule(joint: str) -> str:
    """Separator line whose joints line up with the COLUMN_GAP separators."""
    segments = (HOUR_WIDTH, ALT_WIDTH, SHADOW_WIDTH, MARK_WIDTH)
    return f"{RULE_GLYPH}{joint}{RULE_GLYPH}".join(
        RULE_GLYPH * width for width in segments
    )


def render_shadow(table: ShadowTable, palette: Palette) -> list[str]:
    rows = table.rows()
    header = COLUMN_GAP.join(
        (
            f"{HOUR_HEADER:^{HOUR_WIDTH}}",
            f"{ALT_HEADER:^{ALT_WIDTH}}",
            f"{SHADOW_HEADER:^{SHADOW_WIDTH}}",
            f"{MARK_HEADER:^{MARK_WIDTH}}",
        )
    )
    lines = _headline(palette, "SundialDial \u2014 hourly shadow table")
    lines.append(
        f"latitude {_num(table.latitude_deg, 1)}\u00b0   "
        f"date {table.date_iso}   "
        f"gnomon height {_num(table.gnomon_height_m, 2)} m"
    )
    lines.append("solar hour 0 = solar midnight, 12 = solar noon")
    lines.append("")
    lines.append(header)
    lines.append(_table_rule("\u253c"))
    for row in rows:
        altitude = "" if row.altitude_deg is None else f"{_num(row.altitude_deg, 1)}"
        length = "" if row.shadow_length_m is None else f"{_num(row.shadow_length_m, 2)}"
        marker = f"{MIN_MARKER if row.is_minimum else '':^{MARK_WIDTH}}"
        if row.is_minimum and palette.accent:
            marker = marker.replace(MIN_MARKER, f"{palette.accent}{MIN_MARKER}{palette.reset}")
        line = COLUMN_GAP.join(
            (
                f"{row.solar_hour:^{HOUR_WIDTH}}",
                f"{altitude:>{ALT_WIDTH}}",
                f"{length:>{SHADOW_WIDTH}}",
                marker,
            )
        )
        lines.append(line.rstrip())
    lines.append(_table_rule("\u2534"))
    lines.append(f"{MIN_MARKER} shortest shadow (solar noon)")
    lines.append("blank cells = sun at or below the horizon")
    return lines


def render_analemma(result: AnalemmaCorrection, palette: Palette) -> list[str]:
    hour, minute = result.solar_noon_clock()
    return _headline(palette, "SundialDial \u2014 analemma correction") + [
        _labelled(palette, "date", result.date_iso),
        _labelled(palette, "longitude", f"{_num(result.longitude_deg, 1)}\u00b0"),
        _labelled(palette, "utc offset", f"{_num(result.utc_offset_hours, 1)} h"),
        _labelled(palette, "equation of time", f"{_num(result.eot_minutes, 1)} min"),
        _labelled(
            palette, "longitude correction", f"{_num(result.longitude_correction_minutes, 1)} min"
        ),
        _labelled(palette, "utc-offset correction", f"{_num(result.utc_correction_minutes, 1)} min"),
        _labelled(palette, "total offset", f"{_num(result.total_offset_minutes, 1)} min"),
        _labelled(palette, "solar-noon clock time", f"{hour:02d}:{minute:02d}"),
    ]


# --- subcommand handlers ----------------------------------------------------
def _run_gnomon(args: argparse.Namespace) -> int:
    latitude = parse_float("--lat", args.lat, *LAT_RANGE)
    day = parse_date(args.date)
    model = solar_day(latitude, day)
    palette = Palette.for_stream(sys.stdout, force_plain=args.no_color)
    _emit(render_gnomon(gnomon_result(model), palette))
    return 0


def _run_shadow(args: argparse.Namespace) -> int:
    latitude = parse_float("--lat", args.lat, *LAT_RANGE)
    height = parse_height(args.height)
    day = parse_date(args.date)
    palette = Palette.for_stream(sys.stdout, force_plain=args.no_color)
    _emit(render_shadow(shadow_table(latitude, day, height), palette))
    return 0


def _run_analemma(args: argparse.Namespace) -> int:
    longitude = parse_float("--lon", args.lon, *LON_RANGE)
    utc_offset = parse_float("--utc-offset", args.utc_offset, *UTC_RANGE)
    day = parse_date(args.date)
    palette = Palette.for_stream(sys.stdout, force_plain=args.no_color)
    correction = AnalemmaCorrection(
        date_iso=day.isoformat(),
        eot_minutes=solar_position(day)[1],
        longitude_deg=longitude,
        utc_offset_hours=utc_offset,
    )
    _emit(render_analemma(correction, palette))
    return 0


def _emit(lines: Sequence[str]) -> None:
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


# --- argparse surface -------------------------------------------------------
DESCRIPTION = (
    "SundialDial \u2014 gnomon angles, hourly shadow lengths and analemma "
    "corrections for sundial work."
)

EPILOG = """\
examples:
  sundialdial gnomon   --lat 51.5                       gnomon angle for today
  sundialdial gnomon   --lat 51.5 --date 2024-03-20      gnomon angle for a date
  sundialdial shadow   --lat 51.5 --height 1            24-row shadow table
  sundialdial analemma --date 2024-03-20 --lon 0.1       equation-of-time offset
  sundialdial analemma --lon 15 --utc-offset 1           correct for a clock zone

output goes to stdout, diagnostics to stderr; a rejected input exits 2.
"""


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that reports problems as one-line CliError diagnostics."""

    def error(self, message: str) -> NoReturn:
        raise CliError("", message)


def _add_date_flag(sub: argparse.ArgumentParser) -> None:
    sub.add_argument(
        "--date",
        metavar="YYYY-MM-DD",
        default=None,
        help="calendar date to evaluate (default: today)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog=PROG,
        description=DESCRIPTION,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="disable the accent colour even on a terminal",
    )
    subparsers = parser.add_subparsers(dest="command", metavar="<command>")

    gnomon = subparsers.add_parser(
        "gnomon",
        help="gnomon (style) angle for a latitude",
        description=(
            "Print the gnomon angle of a horizontal dial for --lat, together with "
            "the solar declination and the solar-noon altitude that drive it. "
            "The style angle from horizontal equals the latitude; from vertical "
            "it is 90 minus the latitude."
        ),
    )
    gnomon.add_argument(
        "--lat",
        metavar="DEG",
        required=True,
        help="latitude in decimal degrees, -90..90 (south is negative); required",
    )
    _add_date_flag(gnomon)
    gnomon.set_defaults(handler=_run_gnomon)

    shadow = subparsers.add_parser(
        "shadow",
        help="24-row hourly shadow-length table",
        description=(
            "Print one row per whole solar hour 0..23 for a vertical gnomon: the "
            "solar altitude and the shadow length height/tan(altitude). Rows "
            "where the sun is at or below the horizon are printed blank, and the "
            "shortest shadow (solar noon) carries the marker."
        ),
    )
    shadow.add_argument(
        "--lat",
        metavar="DEG",
        required=True,
        help="latitude in decimal degrees, -90..90 (south is negative); required",
    )
    _add_date_flag(shadow)
    shadow.add_argument(
        "--height",
        metavar="M",
        default=str(DEFAULT_HEIGHT_M),
        help=f"gnomon height in metres, greater than 0 (default: {DEFAULT_HEIGHT_M:g})",
    )
    shadow.set_defaults(handler=_run_shadow)

    analemma = subparsers.add_parser(
        "analemma",
        help="equation-of-time offset and solar-noon clock time",
        description=(
            "Print the equation-of-time offset for --date, the longitude and "
            "UTC-offset corrections that convert solar time to clock time, the "
            "total offset and the resulting solar-noon clock time as HH:MM."
        ),
    )
    _add_date_flag(analemma)
    analemma.add_argument(
        "--lon",
        metavar="DEG",
        default="0",
        help="longitude in decimal degrees, -180..180 (east is positive; default: 0)",
    )
    analemma.add_argument(
        "--utc-offset",
        metavar="H",
        default="0",
        help="clock time zone as hours from UTC, -12..14 (default: 0)",
    )
    analemma.set_defaults(handler=_run_analemma)

    return parser


def _configure_streams() -> None:
    """Pin stdout/stderr to UTF-8 so box-drawing output survives odd locales."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            # A stream that cannot be reconfigured still works with its codec.
            pass


def main(argv: Sequence[str] | None = None) -> int:
    _configure_streams()
    parser = build_parser()
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments:
        parser.print_help()
        return 0
    try:
        args = parser.parse_args(arguments)
        if getattr(args, "handler", None) is None:
            parser.print_help()
            return 0
        return int(args.handler(args))
    except CliError as err:
        print(f"{PROG}: {err.message}", file=sys.stderr)
        return CliError.exit_status


if __name__ == "__main__":
    sys.exit(main())
