"""Getting the forecast: retries, the right hour, and what happens when the weather service is down."""
import contextlib, io, json, pathlib, sys, tempfile, unittest, urllib.error
from datetime import datetime, timedelta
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


class Retries(unittest.TestCase):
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


class WeatherServiceDown(unittest.TestCase):
    def run_main(self, *args, trouble=None):
        """Run the script with the service down. Returns (exit code, what it printed, was a picture made)."""
        with tempfile.TemporaryDirectory() as d:
            gif = pathlib.Path(d, "header.gif")
            with quiet() as out, mock.patch("sys.argv", ["x", "--out", str(gif), *args]), \
                    weather_service(*[trouble or urllib.error.URLError("down")] * 4):
                code = uh.main()
            return code, out.getvalue(), gif.exists()

    def ago(self, **k): return (datetime.now(uh.TZ) - timedelta(**k)).isoformat()

    def test_recent_picture_only_warns(self):
        code, out, made = self.run_main("--published-at", self.ago(hours=2))
        self.assertEqual((code, made), (0, False)); self.assertIn("::warning::", out)

    def test_stale_picture_fails_the_run(self):
        code, out, made = self.run_main("--published-at", self.ago(hours=3, minutes=1))
        self.assertEqual((code, made), (1, False)); self.assertIn("3 hours old", out)

    def test_github_time_format(self):
        self.assertEqual(self.run_main("--published-at", "2026-01-01T00:00:00Z")[0], 1)

    def test_unknown_age_fails_the_run(self):
        for args in ((), ("--published-at", ""), ("--published-at", "soon")):
            with self.subTest(args): self.assertEqual(self.run_main(*args)[0], 1)


if __name__ == "__main__":
    unittest.main()
