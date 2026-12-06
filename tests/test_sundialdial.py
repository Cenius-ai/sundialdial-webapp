"""Regression suite for SundialDial.

Run either way:

    python3 -m unittest discover -s tests
    python3 -m pytest tests

The suite pins the golden numerics from the build contract (51.5-latitude
equinox gnomon angle, the 24-row table with its marked solar-noon row at
1.26 m, the -7.5-minute equation of time) and the exit-status-2 contract for
every rejected input.
"""

from __future__ import annotations

import math
import re
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sundialdial  # noqa: E402  (path set up above)

SCRIPT = ROOT / "sundialdial.py"
LABEL_RE = re.compile(r"^(?P<label>\S.*?)\s{2,}(?P<value>\S.*?)\s*$")
ROW_RE = re.compile(r"^\s*(?P<hour>\d{1,2})\s*\u2502")
PLAIN_ROW_RE = re.compile(r"^\s*(?P<hour>\d{1,2})\s*\|")


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Invoke the tool exactly as a user would, capturing both streams."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        timeout=30,
    )


def parse_labelled(text: str) -> dict[str, str]:
    """Turn a 'label    value' block into a dict."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = LABEL_RE.match(line)
        if match:
            values[match.group("label").strip()] = match.group("value").strip()
    return values


def parse_table(text: str) -> list[dict[str, object]]:
    """Parse the 24 shadow-table rows into {hour, altitude, shadow, marked}."""
    rows: list[dict[str, object]] = []
    for line in text.splitlines():
        match = ROW_RE.match(line) or PLAIN_ROW_RE.match(line)
        if not match:
            continue
        cells = re.split(r"[\u2502|]", line)
        if len(cells) < 4:
            continue
        altitude = cells[1].strip()
        shadow = cells[2].strip()
        markers = cells[3].strip()
        rows.append(
            {
                "hour": int(match.group("hour")),
                "altitude": None if altitude == "" else float(altitude),
                "shadow": None if shadow == "" else float(shadow),
                "marked": "\u25c0" in markers,
            }
        )
    return rows


def as_degrees(text: str) -> float:
    return float(text.rstrip("\u00b0"))


def clock_minutes(text: str) -> int:
    hour, minute = text.split(":")
    return int(hour) * 60 + int(minute)


class GnomonSubcommandTest(unittest.TestCase):
    """F1 - gnomon angle by latitude."""

    def test_equinox_golden_values(self) -> None:
        result = run_cli("gnomon", "--lat", "51.5", "--date", "2024-03-20")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        values = parse_labelled(result.stdout)
        self.assertAlmostEqual(as_degrees(values["latitude"]), 51.5, places=1)
        self.assertEqual(values["date"], "2024-03-20")
        self.assertLessEqual(abs(as_degrees(values["declination"])), 1.0)
        self.assertAlmostEqual(as_degrees(values["solar-noon altitude"]), 38.5, delta=0.5)
        self.assertAlmostEqual(
            as_degrees(values["gnomon angle from horizontal"]), 51.5, delta=0.05
        )
        self.assertAlmostEqual(
            as_degrees(values["gnomon angle from vertical"]), 38.5, delta=0.05
        )

    def test_date_defaults_to_today(self) -> None:
        result = run_cli("gnomon", "--lat", "51.5")
        self.assertEqual(result.returncode, 0, result.stderr)
        values = parse_labelled(result.stdout)
        self.assertEqual(values["date"], date.today().isoformat())

    def test_southern_hemisphere_noon_altitude(self) -> None:
        result = run_cli("gnomon", "--lat", "-33.9", "--date", "2024-03-20")
        self.assertEqual(result.returncode, 0, result.stderr)
        values = parse_labelled(result.stdout)
        self.assertAlmostEqual(as_degrees(values["solar-noon altitude"]), 56.1, delta=0.5)
        self.assertAlmostEqual(
            as_degrees(values["gnomon angle from horizontal"]), -33.9, delta=0.05
        )

    def test_output_is_one_labelled_value_per_line(self) -> None:
        result = run_cli("gnomon", "--lat", "51.5", "--date", "2024-03-20")
        labelled = [line for line in result.stdout.splitlines() if LABEL_RE.match(line)]
        self.assertEqual(len(labelled), 6)

    def test_repeated_runs_are_byte_identical(self) -> None:
        first = run_cli("gnomon", "--lat", "51.5", "--date", "2024-03-20")
        second = run_cli("gnomon", "--lat", "51.5", "--date", "2024-03-20")
        self.assertEqual(first.stdout, second.stdout)


class ShadowSubcommandTest(unittest.TestCase):
    """F2 - the 24-row hourly shadow-length table."""

    def test_prints_exactly_24_hourly_rows(self) -> None:
        result = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20", "--height", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = parse_table(result.stdout)
        self.assertEqual([row["hour"] for row in rows], list(range(24)))

    def test_height_defaults_to_one_metre(self) -> None:
        defaulted = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20")
        explicit = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20", "--height", "1")
        self.assertEqual(defaulted.returncode, 0, defaulted.stderr)
        self.assertEqual(defaulted.stdout, explicit.stdout)

    def test_solar_noon_row_altitude_and_shadow(self) -> None:
        result = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20")
        noon = next(row for row in parse_table(result.stdout) if row["hour"] == 12)
        self.assertIsNotNone(noon["altitude"])
        self.assertIsNotNone(noon["shadow"])
        self.assertAlmostEqual(float(noon["altitude"]), 38.5, delta=0.5)
        self.assertAlmostEqual(float(noon["shadow"]), 1.26, delta=0.02)

    def test_night_rows_are_blank_and_day_rows_carry_both_values(self) -> None:
        result = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20")
        rows = parse_table(result.stdout)
        for row in rows:
            with self.subTest(hour=row["hour"]):
                if row["altitude"] is None:
                    self.assertIsNone(row["shadow"])
                if row["shadow"] is None:
                    self.assertIsNone(row["altitude"])
        for night_hour in (0, 23):
            night = next(row for row in rows if row["hour"] == night_hour)
            self.assertIsNone(night["altitude"])
            self.assertIsNone(night["shadow"])
        self.assertIsNotNone(next(row for row in rows if row["hour"] == 12)["altitude"])

    def test_exactly_one_minimum_marker_on_the_noon_row(self) -> None:
        result = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20")
        marked = [row for row in parse_table(result.stdout) if row["marked"]]
        self.assertEqual(len(marked), 1)
        self.assertEqual(marked[0]["hour"], 12)
        self.assertAlmostEqual(float(marked[0]["shadow"]), 1.26, delta=0.02)

    def test_shadow_length_scales_with_gnomon_height(self) -> None:
        one_metre = parse_table(
            run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20").stdout
        )
        two_metres = parse_table(
            run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20", "--height", "2").stdout
        )
        noon_one = float(next(r for r in one_metre if r["hour"] == 12)["shadow"])
        noon_two = float(next(r for r in two_metres if r["hour"] == 12)["shadow"])
        self.assertAlmostEqual(noon_two, 2.0 * noon_one, delta=0.02)

    def test_polar_night_prints_no_marker(self) -> None:
        result = run_cli("shadow", "--lat", "78", "--date", "2024-12-21")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = parse_table(result.stdout)
        self.assertEqual(len(rows), 24)
        self.assertTrue(all(row["altitude"] is None for row in rows))
        self.assertFalse(any(row["marked"] for row in rows))

    def test_columns_line_up_across_every_row(self) -> None:
        result = run_cli("shadow", "--lat", "51.5", "--date", "2024-03-20")
        lines = [line for line in result.stdout.splitlines() if "\u2502" in line]
        widths = {len(line.split("\u2502")) for line in lines}
        self.assertEqual(widths, {4})


class AnalemmaSubcommandTest(unittest.TestCase):
    """F3 - equation-of-time offset and solar-noon clock time."""

    def test_equinox_equation_of_time_and_clock(self) -> None:
        result = run_cli("analemma", "--date", "2024-03-20")
        self.assertEqual(result.returncode, 0, result.stderr)
        values = parse_labelled(result.stdout)
        eot = float(values["equation of time"].split()[0])
        self.assertAlmostEqual(eot, -7.5, delta=1.5)
        self.assertAlmostEqual(clock_minutes(values["solar-noon clock time"]), 12 * 60 + 7, delta=2)

    def test_longitude_east_moves_noon_earlier(self) -> None:
        result = run_cli("analemma", "--date", "2024-03-20", "--lon", "15", "--utc-offset", "0")
        self.assertEqual(result.returncode, 0, result.stderr)
        values = parse_labelled(result.stdout)
        self.assertAlmostEqual(
            clock_minutes(values["solar-noon clock time"]), 11 * 60 + 7, delta=2
        )

    def test_longitude_and_utc_default_to_zero(self) -> None:
        defaulted = run_cli("analemma", "--date", "2024-03-20")
        explicit = run_cli("analemma", "--date", "2024-03-20", "--lon", "0", "--utc-offset", "0")
        self.assertEqual(defaulted.stdout, explicit.stdout)

    def test_total_offset_is_the_sum_of_its_parts(self) -> None:
        values = parse_labelled(
            run_cli("analemma", "--date", "2024-03-20", "--lon", "15", "--utc-offset", "1").stdout
        )
        eot = float(values["equation of time"].split()[0])
        longitude = float(values["longitude correction"].split()[0])
        utc = float(values["utc-offset correction"].split()[0])
        total = float(values["total offset"].split()[0])
        self.assertAlmostEqual(longitude, 60.0, delta=0.05)
        self.assertAlmostEqual(utc, -60.0, delta=0.05)
        self.assertAlmostEqual(total, eot + longitude + utc, delta=0.15)

    def test_every_month_stays_inside_the_known_eot_envelope(self) -> None:
        for month in range(1, 13):
            day = f"2024-{month:02d}-15"
            with self.subTest(date=day):
                values = parse_labelled(run_cli("analemma", "--date", day).stdout)
                eot = float(values["equation of time"].split()[0])
                self.assertLess(abs(eot), 17.5)


class ValidationContractTest(unittest.TestCase):
    """F4 - one stderr line naming the flag, exit status 2, no traceback."""

    CASES = (
        (("gnomon", "--lat", "120"), "--lat"),
        (("shadow", "--lat", "120"), "--lat"),
        (("gnomon", "--lat", "abc"), "--lat"),
        (("shadow", "--lat", "51.5", "--height", "0"), "--height"),
        (("shadow", "--lat", "51.5", "--height", "-1"), "--height"),
        (("shadow", "--lat", "51.5", "--height", "tall"), "--height"),
        (("analemma", "--lon", "200"), "--lon"),
        (("analemma", "--lon", "-181"), "--lon"),
        (("analemma", "--utc-offset", "20"), "--utc-offset"),
        (("analemma", "--utc-offset", "-13"), "--utc-offset"),
        (("shadow", "--lat", "51.5", "--date", "2024-13-40"), "--date"),
        (("gnomon", "--lat", "51.5", "--date", "20-03-2024"), "--date"),
        (("gnomon", "--lat", "51.5", "--date", "2024-3-2"), "--date"),
        (("gnomon",), "--lat"),
        (("shadow", "--lat", "51.5", "--height", "nan"), "--height"),
        (("gnomon", "--lat", "nan"), "--lat"),
        (("wobble",), "wobble"),
    )

    def test_each_bad_input_exits_2_with_one_clean_stderr_line(self) -> None:
        for args, flag in self.CASES:
            with self.subTest(args=args):
                result = run_cli(*args)
                self.assertEqual(result.returncode, 2, result.stdout)
                self.assertEqual(result.stdout, "")
                lines = result.stderr.strip().splitlines()
                self.assertEqual(len(lines), 1, result.stderr)
                self.assertIn(flag, lines[0])
                self.assertNotIn("Traceback", result.stderr)
                self.assertNotIn("Traceback", result.stdout)

    def test_range_message_states_the_allowed_range(self) -> None:
        message = run_cli("gnomon", "--lat", "120").stderr
        self.assertIn("-90", message)
        self.assertIn("90", message)
        self.assertIn("--lat", message)

    def test_date_message_states_the_expected_format(self) -> None:
        message = run_cli("shadow", "--lat", "51.5", "--date", "2024-13-40").stderr
        self.assertIn("--date", message)
        self.assertIn("YYYY-MM-DD", message)

    def test_valid_runs_keep_stderr_empty(self) -> None:
        for args in (
            ("gnomon", "--lat", "51.5"),
            ("shadow", "--lat", "51.5"),
            ("analemma",),
        ):
            with self.subTest(args=args):
                self.assertEqual(run_cli(*args).stderr, "")


class HelpAndVersionTest(unittest.TestCase):
    """The usage surface: every subcommand, every default, exit 0."""

    def test_help_lists_every_subcommand(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        for name in ("gnomon", "shadow", "analemma"):
            self.assertIn(name, result.stdout)

    def test_help_states_the_defaults(self) -> None:
        self.assertIn("--lat", run_cli("--help").stdout)
        self.assertIn("(default: today)", run_cli("gnomon", "--help").stdout)
        self.assertIn("(default: today)", run_cli("shadow", "--help").stdout)
        self.assertIn("(default: today)", run_cli("analemma", "--help").stdout)
        shadow_help = run_cli("shadow", "--help").stdout
        self.assertIn("(default: 1)", shadow_help)
        self.assertIn("greater than 0", shadow_help)
        analemma_help = run_cli("analemma", "--help").stdout
        self.assertIn("(default: 0)", analemma_help)
        self.assertIn("--lon", analemma_help)
        self.assertIn("--utc-offset", analemma_help)

    def test_bare_invocation_prints_usage_and_exits_zero(self) -> None:
        result = run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_version_exits_zero(self) -> None:
        result = run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertIn(sundialdial.__version__, result.stdout)

    def test_subcommand_help_exits_zero(self) -> None:
        for name in ("gnomon", "shadow", "analemma"):
            with self.subTest(command=name):
                result = run_cli(name, "--help")
                self.assertEqual(result.returncode, 0)
                self.assertIn("usage:", result.stdout)


class SolarCoreTest(unittest.TestCase):
    """The shared solar math, exercised directly."""

    def test_julian_day_of_a_known_midnight(self) -> None:
        self.assertAlmostEqual(sundialdial.julian_day(date(2024, 3, 20)), 2460389.5, places=1)

    def test_declination_is_near_zero_at_the_equinox(self) -> None:
        declination, _ = sundialdial.solar_position(date(2024, 3, 20))
        self.assertLess(abs(declination), 0.5)

    def test_declination_reaches_the_solstice_extremes(self) -> None:
        june, _ = sundialdial.solar_position(date(2024, 6, 21))
        december, _ = sundialdial.solar_position(date(2024, 12, 21))
        self.assertAlmostEqual(june, 23.44, delta=0.3)
        self.assertAlmostEqual(december, -23.44, delta=0.3)

    def test_noon_altitude_is_ninety_minus_the_latitude_spread(self) -> None:
        declination = 0.0
        for latitude in (-60.0, -33.9, 0.0, 51.5, 71.0):
            with self.subTest(latitude=latitude):
                altitude = sundialdial.solar_altitude_deg(latitude, declination, 12)
                self.assertAlmostEqual(altitude, 90.0 - abs(latitude - declination), places=6)

    def test_altitude_is_symmetric_about_solar_noon(self) -> None:
        declination = 10.0
        for hour in range(0, 12):
            with self.subTest(hour=hour):
                self.assertAlmostEqual(
                    sundialdial.solar_altitude_deg(40.0, declination, hour),
                    sundialdial.solar_altitude_deg(40.0, declination, 24 - hour),
                    places=6,
                )

    def test_shadow_length_is_height_over_tan_altitude(self) -> None:
        rows = sundialdial.build_rows(51.5, 0.0, 2.0)
        for row in rows:
            if row.shadow_length_m is None:
                continue
            with self.subTest(hour=row.solar_hour):
                expected = 2.0 / math.tan(math.radians(float(row.altitude_deg)))
                self.assertAlmostEqual(row.shadow_length_m, expected, places=9)

    def test_rows_are_twenty_four_and_ordered(self) -> None:
        rows = sundialdial.build_rows(51.5, 0.0, 1.0)
        self.assertEqual([row.solar_hour for row in rows], list(range(24)))

    def test_exactly_one_minimum_when_the_sun_rises(self) -> None:
        rows = sundialdial.build_rows(51.5, 0.0, 1.0)
        marked = [row for row in rows if row.is_minimum]
        self.assertEqual(len(marked), 1)
        self.assertEqual(marked[0].solar_hour, 12)
        daytime = [row for row in rows if row.shadow_length_m is not None]
        shortest = min(daytime, key=lambda row: float(row.shadow_length_m))
        self.assertEqual(shortest.solar_hour, 12)

    def test_solar_noon_clock_wraps_into_a_single_day(self) -> None:
        for longitude, utc_offset in ((-180.0, 0.0), (180.0, 14.0), (0.0, -12.0), (15.0, 1.0)):
            with self.subTest(longitude=longitude, utc_offset=utc_offset):
                correction = sundialdial.AnalemmaCorrection(
                    date_iso="2024-03-20",
                    eot_minutes=-7.5,
                    longitude_deg=longitude,
                    utc_offset_hours=utc_offset,
                )
                hour, minute = correction.solar_noon_clock()
                self.assertGreaterEqual(hour, 0)
                self.assertLess(hour, 24)
                self.assertGreaterEqual(minute, 0)
                self.assertLess(minute, 60)

    def test_renderers_never_emit_negative_zero(self) -> None:
        palette = sundialdial.Palette()
        result = sundialdial.GnomonResult(
            latitude_deg=51.5,
            date_iso="2024-03-20",
            declination_deg=-0.04,
            noon_altitude_deg=38.45,
            gnomon_angle_from_horizontal_deg=51.5,
            gnomon_angle_from_vertical_deg=38.5,
        )
        text = "\n".join(sundialdial.render_gnomon(result, palette))
        self.assertNotIn("-0.0", text)
        self.assertIn("0.0\u00b0", text)


if __name__ == "__main__":
    unittest.main()
