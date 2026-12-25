"""Day and night follow the real sun, not the clock."""
import pathlib, sys, unittest
from datetime import datetime, timedelta

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import update_header as uh

# New Orleans sunrise and sunset, from https://sunrisesunset.io/us/louisiana/new-orleans/2026/
SUN = [((3, 20), "07:03", "19:12"), ((6, 21), "05:59", "20:04"), ((9, 22), "06:48", "18:57"), ((12, 21), "06:51", "17:05")]


class DayAndNight(unittest.TestCase):
    def test_sunrise_and_sunset_within_three_minutes(self):
        for (month, day), rise, down in SUN:
            for clock, before in ((rise, False), (down, True)):
                with self.subTest(month=month, day=day, clock=clock):
                    t = datetime(2026, month, day, *map(int, clock.split(":")), tzinfo=uh.TZ)
                    self.assertEqual(uh.is_day(t - timedelta(minutes=3)), before)
                    self.assertEqual(uh.is_day(t + timedelta(minutes=3)), not before)

    def drawn(self, *when, **extra):
        period = dict(shortForecast="Clear", temperature=72, temperatureUnit="F", **extra)
        return uh.build(period, datetime(*when, tzinfo=uh.TZ))[0]["tod"]

    def test_june_evening_is_drawn_as_day(self):
        self.assertEqual(self.drawn(2026, 6, 21, 19, 23, isDaytime=False), "day")

    def test_december_evening_and_morning_are_drawn_as_night(self):
        self.assertEqual(self.drawn(2026, 12, 21, 17, 23, isDaytime=True), "night")
        self.assertEqual(self.drawn(2026, 12, 21, 6, 23, isDaytime=True), "night")

    def test_empty_daytime_flag_at_noon(self):
        self.assertEqual(self.drawn(2026, 12, 21, 12, 23, isDaytime=None), "day")


if __name__ == "__main__":
    unittest.main()
