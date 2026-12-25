"""The look of ordinary weather is locked here: every pixel of every frame, as it was on 25 December 2026.

If you change the drawing on purpose, run this file directly to print the new fingerprints:
  python Assets/weather-header/tests/test_scenes.py
"""
import hashlib, pathlib, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import scene
import update_header as uh

MESSAGE = ("It's 72°F and", "a test.")
SCENES = {
    "sunny day": dict(tod="day", sky="clear", moon=.3, hot=False),
    "hot sunny day": dict(tod="day", sky="clear", moon=.3, hot=True),
    "partly cloudy day": dict(tod="day", sky="partly", moon=.3, hot=False),
    "cloudy day": dict(tod="day", sky="cloudy", moon=.3, hot=False),
    "rainy day": dict(tod="day", sky="rain", moon=.3, hot=False),
    "foggy day": dict(tod="day", sky="fog", moon=.3, hot=False),
    "clear night": dict(tod="night", sky="clear", moon=.3, hot=False),
    "clear night, full moon": dict(tod="night", sky="clear", moon=.5, hot=False),
    "partly cloudy night": dict(tod="night", sky="partly", moon=.8, hot=False),
    "cloudy night": dict(tod="night", sky="cloudy", moon=.3, hot=False),
    "rainy night": dict(tod="night", sky="rain", moon=.3, hot=False),
    "foggy night": dict(tod="night", sky="fog", moon=.3, hot=False),
}
FINGERPRINTS = {
    "sunny day": "e90086cfbd4f9fcf",
    "hot sunny day": "608d6f2e8f4f159a",
    "partly cloudy day": "f834a19eff2a3ca4",
    "cloudy day": "bd359f1b60730051",
    "rainy day": "97785a3cd52f9e42",
    "foggy day": "71ee76fff57c3780",
    "clear night": "26306534d28869a5",
    "clear night, full moon": "77a744178e5ee277",
    "partly cloudy night": "8f768d7f9b58864b",
    "cloudy night": "9ca6c6d93c4e5d68",
    "rainy night": "4f29d6304033d0b6",
    "foggy night": "4645c81973dd5264",
}


def fingerprint(cond):
    h = hashlib.sha256()
    for frame in scene.render(cond, uh.STATUS, MESSAGE): h.update(frame.tobytes())
    return h.hexdigest()[:16]


class OrdinaryWeatherLooksTheSame(unittest.TestCase):
    def test_every_frame(self):
        for name, cond in SCENES.items():
            with self.subTest(name): self.assertEqual(fingerprint(cond), FINGERPRINTS[name])


class NarratorBox(unittest.TestCase):
    def test_every_character_is_hand_drawn(self):
        text = "".join(a + b for lines in uh.LINES.values() for a, b in lines) + "".join(uh.STATUS) + "0123456789-"
        text += "".join(uh.phase_words(i / 8) for i in range(8))
        for ch in sorted(set(text) - set(" {}")):
            with self.subTest(ch): self.assertIn(ch, scene.FONT5)

    def test_a_missing_character_is_named(self):
        with self.assertRaisesRegex(ValueError, "'Z'"): scene.glyph("Z")

    def test_every_line_fits_the_box(self):
        """At ordinary temperatures no line may be skipped for being too wide."""
        for key, lines in uh.LINES.items():
            for pair in lines:
                for i in range(8):
                    for text in pair:
                        text = text.format(t=88, fl=99, phase=uh.phase_words(i / 8))
                        with self.subTest(key=key, text=text):
                            self.assertLessEqual(scene.text_width(text), uh.MAX_LINE_PX)


if __name__ == "__main__":
    for name, cond in SCENES.items(): print(f'    "{name}": "{fingerprint(cond)}",')
