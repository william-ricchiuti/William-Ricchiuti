"""Getting the forecast: retries, the right hour, and what happens when the weather service is down."""
import contextlib, io, json, pathlib, sys, tempfile, unittest, urllib.error
from datetime import datetime, timedelta, timezone
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import update_header as uh

NOW = datetime(2026, 12, 25, 0, 23, tzinfo=uh.TZ)


def forecast(first_hour, hours=12, updated=NOW - timedelta(hours=4), **extra):
    start = lambda i: first_hour.replace(minute=0) + timedelta(hours=i)
    return dict(updateTime=updated.isoformat(), periods=[
        dict(startTime=start(i).isoformat(), endTime=start(i + 1).isoformat(), temperature=50 + i,
             shortForecast="Sunny", **extra) for i in range(hours)])


def weather_service(*answers):
    """Stands in for urlopen: gives each answer in turn, raising the ones that are errors."""
    left = list(answers)
    def urlopen(req, timeout):
        a = left.pop(0)
        if isinstance(a, Exception): raise a
        return io.BytesIO(a if isinstance(a, bytes) else json.dumps(a).encode())
    return mock.patch("urllib.request.urlopen", urlopen)


def http_error(code): return urllib.error.HTTPError("https://api.weather.gov", code, "no", {}, None)


@contextlib.contextmanager
def quiet():
    out = io.StringIO()
    with mock.patch("time.sleep"), contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()): yield out


def clock(now):
    """Makes it `now` for the script."""
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None): return now.astimezone(tz)
    return mock.patch.object(uh, "datetime", Clock)


class Retries(unittest.TestCase):
    def test_waits_longer_each_time(self):
        with quiet(), weather_service(*[http_error(503)] * 4), mock.patch("time.sleep") as sleep:
            with self.assertRaises(urllib.error.HTTPError): uh.get("https://api.weather.gov/x")
        waits = [c.args[0] for c in sleep.call_args_list]
        self.assertEqual((waits, waits[0]), (sorted(set(waits)), 0))
        self.assertGreaterEqual(sum(waits), 60)

    def test_tries_again_after_a_hiccup(self):
        for trouble in (http_error(503), http_error(404), http_error(429), urllib.error.URLError("down"),
                        TimeoutError(), ConnectionResetError(), b"<html>"):
            with self.subTest(trouble), quiet(), weather_service(trouble, trouble, {"ok": 1}):
                self.assertEqual(uh.get("https://api.weather.gov/x"), {"ok": 1})

    def test_gives_up_after_four(self):
        with quiet(), weather_service(*[http_error(500)] * 4), self.assertRaises(urllib.error.HTTPError):
            uh.get("https://api.weather.gov/x")

    def test_does_not_repeat_a_bad_request(self):
        with quiet(), weather_service(http_error(403)), self.assertRaises(urllib.error.HTTPError):
            uh.get("https://api.weather.gov/x")


class TheRightHour(unittest.TestCase):
    def test_current_period_skips_hours_that_are_over(self):
        point = {"properties": {"forecastHourly": "https://api.weather.gov/hourly"}}
        with quiet(), weather_service(point, {"properties": forecast(NOW - timedelta(hours=1))}):
            self.assertEqual(uh.current_period(NOW)["temperature"], 51)

    def test_rejects_an_old_forecast(self):
        with self.assertRaisesRegex(ValueError, "old"):
            uh.pick_period(forecast(NOW, updated=NOW - timedelta(hours=25)), NOW)

    def test_rejects_a_forecast_without_this_hour(self):
        with self.assertRaisesRegex(ValueError, "this hour"):
            uh.pick_period(forecast(NOW - timedelta(hours=12)), NOW)

    def test_rejects_an_hour_without_a_temperature(self):
        f = forecast(NOW); f["periods"][0]["temperature"] = None
        with self.assertRaisesRegex(ValueError, "temperature"): uh.pick_period(f, NOW)
        del f["periods"][0]["temperature"]
        with self.assertRaisesRegex(ValueError, "temperature"): uh.pick_period(f, NOW)


class Temperature(unittest.TestCase):
    def test_every_form(self):
        for period, want in [({"temperature": 72, "temperatureUnit": "F"}, 72), ({"temperature": 72}, 72),
                             ({"temperature": 20, "temperatureUnit": "C"}, 68),
                             ({"temperature": {"unitCode": "wmoUnit:degC", "value": 20}}, 68),
                             ({"temperature": {"unitCode": "wmoUnit:degF", "value": 72}}, 72),
                             ({"temperature": 0}, 0), ({"temperature": None}, None), ({}, None)]:
            with self.subTest(period): self.assertEqual(uh.fahrenheit(period), want)


class MalformedAnswers(unittest.TestCase):
    """The service answers, but not with a forecast in the shape we know. That counts as no weather."""
    def test_wrong_shapes(self):
        point, good = {"properties": {"forecastHourly": "https://api.weather.gov/hourly"}}, forecast(NOW)
        period = good["periods"][0]
        for answers in [(None,), ([],), ({"properties": None},), ({"properties": {"forecastHourly": None}},), ({},),
                        (point, None), (point, []), (point, {"properties": None}), (point, {"properties": []}),
                        *[(point, {"properties": dict(good, **bad)}) for bad in (
                            {"periods": None}, {"periods": {}}, {"periods": 5}, {"periods": [None]}, {"updateTime": 5},
                            {"updateTime": "2026-12-25T06:00:00"}, {"updateTime": "today"},
                            *({"periods": [dict(period, **p)]} for p in (
                                {"startTime": None}, {"endTime": 5}, {"startTime": "2026-12-25T00:00:00"},
                                {"temperature": "50"}, {"temperature": []}, {"temperatureUnit": 5})))]]:
            with self.subTest(answers), quiet() as out, tempfile.TemporaryDirectory() as d:
                gif = pathlib.Path(d, "header.gif")
                recent = (NOW - timedelta(hours=1)).isoformat()
                with clock(NOW), weather_service(*answers), \
                        mock.patch("sys.argv", ["x", "--out", str(gif), "--published-at", recent]):
                    self.assertEqual((uh.main(), gif.exists()), (0, False))
                self.assertIn("::warning::No weather", out.getvalue())

    def test_a_broken_side_value_does_not_cost_the_picture(self):
        for field in ("probabilityOfPrecipitation", "relativeHumidity", "shortForecast"):
            for bad in (None, 5, "5", [], {}, {"value": None}, {"value": "5"}):
                with self.subTest(field=field, bad=bad), quiet():
                    p = dict(temperature=84, temperatureUnit="F", shortForecast="Sunny")
                    self.assertEqual(uh.build(dict(p, **{field: bad}), NOW)[0]["tod"], "night")

    def test_a_bug_in_the_drawing_is_not_taken_for_bad_weather_data(self):
        point = {"properties": {"forecastHourly": "https://api.weather.gov/hourly"}}
        with quiet(), clock(NOW), weather_service(point, {"properties": forecast(NOW)}), \
                mock.patch("sys.argv", ["x"]), mock.patch("scene.render", side_effect=TypeError("a bug")), \
                self.assertRaisesRegex(TypeError, "a bug"):
            uh.main()


class WeatherServiceDown(unittest.TestCase):
    def run_main(self, now, published_at=None):
        """Run the script with the service down. Returns (exit code, what it printed, was a picture made)."""
        with tempfile.TemporaryDirectory() as d:
            gif = pathlib.Path(d, "header.gif")
            args = [] if published_at is None else ["--published-at", published_at]
            with quiet() as out, clock(now), mock.patch("sys.argv", ["x", "--out", str(gif), *args]), \
                    weather_service(*[urllib.error.URLError("down")] * 4):
                code = uh.main()
            return code, out.getvalue(), gif.exists()

    def failed_hours(self, start, hours, published_at):
        runs = [(start + timedelta(hours=i), self.run_main(start + timedelta(hours=i), published_at)) for i in range(hours)]
        for now, (code, out, made) in runs:
            self.assertFalse(made); self.assertIn("::error::" if code else "::warning::", out)
        return [now for now, (code, *_) in runs if code]

    def test_a_long_outage_fails_one_run_a_day(self):
        start = datetime(2026, 12, 25, 0, 23, tzinfo=timezone.utc)
        for published_at in ("2026-12-25T00:00:00Z", "", None, "soon"):        # a known age, then an unknown one
            with self.subTest(published_at):
                self.assertEqual(self.failed_hours(start, 72, published_at), [start + timedelta(hours=h) for h in (15, 39, 63)])

    def test_a_recent_picture_never_fails_the_run(self):
        alarm = datetime(2026, 12, 25, 15, 23, tzinfo=timezone.utc)
        for age, want in ((timedelta(hours=1), 0), (timedelta(hours=2, minutes=59), 0), (timedelta(hours=3), 1)):
            with self.subTest(age): self.assertEqual(self.run_main(alarm, (alarm - age).isoformat())[0], want)

    def test_the_message_says_how_old_the_picture_is(self):
        self.assertIn("6 hours old", self.run_main(NOW, "2026-12-25T00:23:00Z")[1])
        self.assertIn("of unknown age", self.run_main(NOW, "")[1])


if __name__ == "__main__":
    unittest.main()
