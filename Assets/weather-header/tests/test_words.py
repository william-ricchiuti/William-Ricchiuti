"""National Weather Service wording -> the right picture and the right kind of sentence."""
import contextlib, io, pathlib, re, sys, unittest
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import scene
import update_header as uh

# forecast words, chance of rain in percent, what to draw, what it is, only a chance?
WORDS = [
    ("Sunny", 0, "clear", None, False), ("Mostly Clear", 0, "clear", None, False), ("Clear", None, "clear", None, False),
    ("Mostly Clear And Breezy", 0, "clear", None, False), ("Partly Sunny", 0, "partly", None, False),
    ("Partly Cloudy", None, "partly", None, False), ("Increasing Clouds", 0, "partly", None, False),
    ("Mostly Cloudy", 10, "cloudy", None, False), ("Cloudy", 0, "cloudy", None, False),

    ("Slight Chance Rain Showers", 18, "partly", "rain", True),
    ("Chance Showers And Thunderstorms", 45, "cloudy", "thunder", True),
    ("Isolated Showers And Thunderstorms", 15, "partly", "thunder", True),
    ("Scattered Rain Showers", 40, "cloudy", "rain", True), ("Light Rain", 40, "cloudy", "rain", True),
    ("Patchy Drizzle", 20, "partly", "rain", True),
    ("Mostly Sunny then Slight Chance Showers And Thunderstorms", 20, "clear", None, False),

    ("Showers And Thunderstorms", 90, "rain", "thunder", False), ("Heavy Rain", None, "rain", "rain", False),
    ("Showers And Thunderstorms Likely", 65, "rain", "thunder", False), ("Light Rain", 80, "rain", "rain", False),
    ("Rain Showers Likely", None, "rain", "rain", False), ("Areas Of Drizzle", 60, "rain", "rain", False),
    ("Rain Showers Likely then Mostly Cloudy", 60, "rain", "rain", False),

    ("Patchy Fog", 0, "partly", "fog", True), ("Patchy Fog then Chance Rain Showers", 30, "partly", "fog", True),
    ("Areas Of Fog", 0, "fog", "fog", False), ("Widespread Dense Fog", 0, "fog", "fog", False),
    ("Rain And Patchy Fog", 90, "rain", "rain", False), ("Ice Fog", 0, "fog", "fog", False),

    # Two kinds of weather, one certain and one not: go by the certain one.
    ("Showers Likely And Slight Chance Thunderstorms", 65, "rain", "rain", False),
    ("Chance Thunderstorms And Showers Likely", 70, "rain", "rain", False),
    ("Scattered Showers And Thunderstorms", 60, "cloudy", "thunder", True),
    ("Rain And Slight Chance Snow", 80, "rain", "rain", False),
    ("Rain Likely And Chance Freezing Rain", 70, "rain", "rain", False),
    ("Slight Chance Light Rain And Areas Of Fog", 20, "fog", "fog", False),
    ("Areas Of Dense Fog And Slight Chance Light Rain", 20, "fog", "fog", False),
    ("Chance Rain And Patchy Fog", 40, "cloudy", "rain", True),

    ("Snow", 90, "snow", "snow", False), ("Chance Snow Showers", 40, "cloudy", "snow", True),
    ("Rain And Snow", 80, "snow", "snow", False), ("Flurries", None, "snow", "snow", False),
    ("Blizzard", None, "snow", "snow", False), ("Freezing Rain", 90, "rain", "ice", False),
    ("Slight Chance Sleet", 20, "partly", "ice", True), ("Wintry Mix", None, "rain", "ice", False),

    ("Hurricane Conditions", 90, "rain", "hurricane", False),
    ("Hurricane Conditions Possible", 90, "rain", "hurricane", False),
    ("Tropical Storm Conditions Expected", 90, "rain", "tropical", False),
    ("Storm Surge", 90, "rain", "danger", False), ("Tornado", 90, "rain", "danger", False),

    ("Haze", 0, "haze", "haze", False), ("Areas Of Smoke", 0, "haze", "haze", False),
    ("Blowing Dust", 0, "haze", "haze", False), ("Dust Storm", 0, "haze", "haze", False),
    ("Patchy Haze", 0, "partly", "haze", True), ("Mostly Clear With Patchy Smoke", 0, "clear", "haze", True),

    ("Windy", 0, "unknown", None, False), ("Areas Of Frost", 0, "unknown", None, False),
    ("", None, "unknown", None, False), (None, None, "unknown", None, False),
]
NOON = datetime(2026, 10, 6, 12, 23, tzinfo=uh.TZ)


def period(words, pop=None, temp=72):
    return dict(shortForecast=words, temperature=temp, temperatureUnit="F", isDaytime=True,
                probabilityOfPrecipitation={"value": pop}, relativeHumidity={"value": 50})


def sentences(words, pop=None, temp=72):
    """(sky drawn, every sentence the narrator can say): the line rotates by the hour."""
    p = period(words, pop, temp)
    said = {" ".join(uh.narrate(*uh.classify(p), "day", temp, None, .3, hour)) for hour in range(24)}
    return uh.build(p, NOON)[0]["sky"], said


class Vocabulary(unittest.TestCase):
    def test_every_wording(self):
        for words, pop, *want in WORDS:
            with self.subTest(words=words, pop=pop):
                self.assertEqual(list(uh.classify(period(words, pop))), want)

    def test_a_chance_of_rain_does_not_pour(self):
        sky, said = sentences("Slight Chance Rain Showers", 20)
        self.assertEqual(sky, "partly")
        for s in said: self.assertRegex(s, "might|umbrella")

    def test_dangerous_weather_is_never_sunny_or_funny(self):
        for words in ("Hurricane Conditions", "Hurricane Conditions Possible", "Tropical Storm Conditions"):
            with self.subTest(words):
                sky, said = sentences(words, 90)
                self.assertEqual(sky, "rain")
                for s in said: self.assertRegex(s, "Hurricane|Dangerous|Tropical")

    def test_unknown_words_say_only_the_temperature_and_warn(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): cond, message = uh.build(period("Frogs"), NOON)
        self.assertEqual((cond["sky"], message), ("partly", ("It's 72°F", "in New Orleans.")))
        self.assertIn("::warning::Unknown forecast words: 'Frogs'", out.getvalue())

    def test_ordinary_sentences_are_unchanged(self):
        for words, want in [("Sunny", "Sunny and 72°F in New Orleans."), ("Partly Sunny", "72°F with a few clouds rolling by."),
                            ("Cloudy", "Gray skies and 72°F over the Quarter."), ("Rain", "It's 72°F and raining in New Orleans.")]:
            with self.subTest(words): self.assertEqual(" ".join(uh.build(period(words), NOON)[1]), want)


class Limits(unittest.TestCase):
    """The numbers where the picture or the sentence changes."""
    def test_rain_is_drawn_from_55_percent(self):
        self.assertEqual([uh.classify(period("Light Rain", pop))[0] for pop in (54, 55)], ["cloudy", "rain"])

    def test_a_small_chance_leaves_some_blue_sky(self):
        self.assertEqual([uh.classify(period("Light Rain", pop))[0] for pop in (24, 25)], ["partly", "cloudy"])

    def test_cold_sentences_up_to_45_degrees(self):
        cold = lambda temp: any("chilly" in s for s in sentences("Sunny", 0, temp)[1])
        self.assertEqual([cold(45), cold(46)], [True, False])

    def test_hot_sentences_from_a_heat_index_of_95(self):
        hot = lambda feels: "feels like" in " ".join(uh.narrate("clear", None, False, "day", 88, feels, .3, 0))
        self.assertEqual([hot(94), hot(95), hot(None)], [False, True, False])

    def test_hot_colors_from_88_degrees_by_day(self):
        night = NOON.replace(hour=23)
        self.assertEqual([uh.build(period("Sunny", 0, t), when)[0]["hot"] for t, when in ((87, NOON), (88, NOON), (88, night))],
                         [False, True, False])
        day = dict(tod="day", sky="clear", moon=.3)
        self.assertEqual([scene.palette_for(dict(day, hot=h)) for h in (False, True)], [scene.DAY, scene.HOT])


class TrueSentences(unittest.TestCase):
    def test_the_moon_reads_as_english(self):
        said = [" ".join(uh.narrate("clear", None, False, "night", 60, None, i / 8, 1)) for i in range(1, 8)]
        self.assertEqual(said, ["60°F. The moon is " + p for p in (
            "a waxing crescent.", "at first quarter.", "a waxing gibbous.", "full.",
            "a waning gibbous.", "at last quarter.", "a waning crescent.")])

    def test_nice_day_for_a_ride_only_when_mild(self):
        ride = lambda temp: any("ride" in s for s in sentences("Sunny", 0, temp)[1])
        self.assertEqual([t for t in (46, 59, 60, 72, 85, 86, 93) if ride(t)], [60, 72, 85])

    def test_shade_only_when_the_sun_is_out(self):
        for sky, want in (("clear", True), ("partly", True), ("cloudy", False)):
            with self.subTest(sky):
                said = [uh.narrate(sky, None, False, "day", 95, 104, .3, h)[1] for h in range(24)]
                self.assertEqual("Stay in the shade." in said, want)


# What a sentence claims -> when that is true of the picture. The hour decides the line, so try them all.
CLAIMS = {
    r"No moon": lambda c, t: c["tod"] == "night" and c["sky"] == "clear" and uh.phase_name(c["moon"]) == "new",
    r"moon is|past the moon": lambda c, t: c["tod"] == "night" and c["sky"] in ("clear", "partly") and uh.phase_name(c["moon"]) != "new",
    r"Stars over": lambda c, t: c["tod"] == "night" and c["sky"] == "clear",
    r"No stars|night": lambda c, t: c["tod"] == "night",
    r"No stars|[Oo]vercast|Gray skies|A cloudy": lambda c, t: c["sky"] == "cloudy",
    r"Sunny|Blue skies": lambda c, t: c["tod"] == "day" and c["sky"] == "clear",
    r"Partly sunny": lambda c, t: c["tod"] == "day" and c["sky"] == "partly",
    r"and clear|A clear": lambda c, t: c["sky"] == "clear",
    r"[Ff]ew clouds|a few": lambda c, t: c["sky"] == "partly",
    r"raining|pouring|Rain on|with rain|storm rolls": lambda c, t: c["sky"] == "rain",
    r"snowing|Snow in|Snow on": lambda c, t: c["sky"] == "snow",
    r"fog hides|Fog rolls": lambda c, t: c["sky"] == "fog",
    r"lost in the haze": lambda c, t: c["sky"] == "haze",
    r"chilly|Gumbo": lambda c, t: t <= 45,
    r"feels like|resting|shade": lambda c, t: c["tod"] == "day" and t >= 80,
    r"[Hh]urricane": lambda c, t: c["words"].startswith("Hurricane"),
}


class EverySentenceFitsThePicture(unittest.TestCase):
    def test_all_words_hours_moons_and_temperatures(self):
        checked = set()
        for words, pop, *_ in WORDS:
            for day in range(0, 30, 2):                    # one whole moon cycle, new moon on 9 December 2026
                for hour in range(24):
                    temp = (30, 60, 84, 95)[(day // 2 + hour) % 4]
                    now = datetime(2026, 12, 1 + day, hour, 23, tzinfo=uh.TZ)
                    with contextlib.redirect_stdout(io.StringIO()): cond, message = uh.build(period(words, pop, temp), now)
                    said = " ".join(message)
                    for claim, true in CLAIMS.items():
                        if not re.search(claim, said): continue
                        checked.add(claim)
                        self.assertTrue(true(dict(cond, words=words or ""), temp), (words, temp, now, cond, said))
        self.assertEqual(checked, set(CLAIMS))

    def test_no_moon_sentence_under_a_new_moon(self):
        now = datetime(2026, 12, 9, 22, 23, tzinfo=uh.TZ)
        self.assertEqual(uh.build(period("Partly Cloudy"), now)[1], ("A few clouds tonight.", "72°F."))


class Snow(unittest.TestCase):
    def test_it_snows_day_and_night(self):
        for tod in ("day", "night"):
            with self.subTest(tod):
                cond = dict(tod=tod, moon=.3, hot=False)
                snowy = scene.render(dict(cond, sky="snow"), uh.STATUS, ("Snow.",))
                white = scene.vga(scene.palette_for(dict(cond, sky="snow"))["snow"])
                self.assertGreater(sum(p == white for p in scene._flat(snowy[0])), 300)
                self.assertNotEqual(snowy[0].tobytes(), snowy[10].tobytes())
                self.assertLessEqual(len({c for f in snowy for _, c in f.getcolors(1 << 16)}), 255)


class Haze(unittest.TestCase):
    def test_haze_leaves_the_street_dry(self):
        """Fog mirrors the lights on a wet street. Haze looks the same above the street, which stays dry."""
        for tod in ("day", "night"):
            with self.subTest(tod):
                cond = dict(tod=tod, moon=.3, hot=False)
                fog, haze = (scene.render(dict(cond, sky=s), uh.STATUS, ("Hi.",))[0] for s in ("fog", "haze"))
                above = (0, 0, scene.W, scene.GROUND)
                self.assertEqual(fog.crop(above).tobytes(), haze.crop(above).tobytes())
                mirrored = {scene.vga(scene.palette_for(dict(cond, sky="haze"))[c]) for c in ("refl0", "refl1")}
                street = (0, scene.GROUND + 4, scene.W, scene.H)
                seen = lambda im: mirrored & {c for _, c in im.crop(street).getcolors(1 << 16)}
                self.assertEqual((bool(seen(fog)), bool(seen(haze))), (True, False))


if __name__ == "__main__":
    unittest.main()
