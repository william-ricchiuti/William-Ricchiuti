"""Shared by the tests: the ordinary scenes, each drawn once."""
import functools, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np

import scene

MESSAGE = ("It's 72°F and", "a test.")
SCENES = {
    "sunny day": dict(tod="day", sky="clear", moon=.3, hot=False),
    "hot sunny day": dict(tod="day", sky="clear", moon=.3, hot=True),
    "partly cloudy day": dict(tod="day", sky="partly", moon=.3, hot=False),
    "cloudy day": dict(tod="day", sky="cloudy", moon=.3, hot=False),
    "rainy day": dict(tod="day", sky="rain", moon=.3, hot=False),
    "snowy day": dict(tod="day", sky="snow", moon=.3, hot=False),
    "foggy day": dict(tod="day", sky="fog", moon=.3, hot=False),
    "hazy day": dict(tod="day", sky="haze", moon=.3, hot=False),
    "clear night": dict(tod="night", sky="clear", moon=.3, hot=False),
    "clear night, full moon": dict(tod="night", sky="clear", moon=.5, hot=False),
    "partly cloudy night": dict(tod="night", sky="partly", moon=.8, hot=False),
    "cloudy night": dict(tod="night", sky="cloudy", moon=.3, hot=False),
    "rainy night": dict(tod="night", sky="rain", moon=.3, hot=False),
    "snowy night": dict(tod="night", sky="snow", moon=.3, hot=False),
    "foggy night": dict(tod="night", sky="fog", moon=.3, hot=False),
    "hazy night": dict(tod="night", sky="haze", moon=.3, hot=False),
}


@functools.cache
def film(name): return scene.render(SCENES[name], MESSAGE, 12)


def grid(name):
    """The first frame as 24 x 12 average colors: enough to notice a change you can see, blind to rounding."""
    img = film(name).rgb(0)[:scene.H // 12 * 12, :].astype(float)
    return np.round(img.reshape(12, scene.H // 12, 24, scene.W // 24, 3).mean((1, 3))).astype(int)
