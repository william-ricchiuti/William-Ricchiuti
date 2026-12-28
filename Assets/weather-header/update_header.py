#!/usr/bin/env python3
"""Draw the profile header for the current New Orleans weather.

1. Ask the National Weather Service (api.weather.gov, no key) for the hourly forecast.
2. Turn it into a scene: clear/partly/cloudy/rain/snow/fog/haze, day or night from the real sunrise and sunset,
   and the moon in its real phase.
3. Write a Sierra-style narrator line (rotates each hour so it doesn't repeat all day).
4. Render the animated GIF.

  python update_header.py                     # live weather -> header.gif
  python update_header.py --mock period.json  # test with a saved forecast period

If the weather service is down, the last picture stays up. --published-at says when that picture was made:
once it is 3 hours old, one run a day fails, so GitHub can email the owner. The other runs only warn.
"""
import argparse, http.client, json, math, pathlib, re, sys, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import scene

LAT, LON = 29.9511, -90.0715                     # French Quarter
UA = "william-ricchiuti-profile-header (github.com/william-ricchiuti)"
TZ = ZoneInfo("America/Chicago")
STATUS = ("William Ricchiuti", "Making AI make sense")
MAX_LINE_PX = 112                                 # narrator box must clear the cathedral spires


RETRY_WAITS = (0, 10, 30, 60)                     # seconds before each try; the service often recovers in a minute
MAX_FORECAST_AGE = timedelta(hours=24)            # offices update a few times a day; older means something is stuck
MAX_PICTURE_AGE = timedelta(hours=3)
# During a long outage only the run in this hour fails (9 or 10 AM in New Orleans): one email a day, not one an hour.
ALARM_HOUR_UTC = 15
FETCH_ERRORS = (OSError, http.client.HTTPException, ValueError, KeyError,      # network trouble or a broken answer
                TypeError, AttributeError)                                    # an answer in a shape we don't know


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    for wait in RETRY_WAITS:
        time.sleep(wait)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except FETCH_ERRORS as e:
            if isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code not in (404, 408, 429):
                raise                              # our request is wrong; asking again won't help
            error = e
            print(f"weather service: {e}", file=sys.stderr)
    raise error


def fahrenheit(period):
    """Whole degrees F, or None. The API sends a plain number, or {"unitCode", "value"} in its newer format."""
    t, unit = period.get("temperature"), period.get("temperatureUnit") or "F"
    if isinstance(t, dict): t, unit = t.get("value"), t.get("unitCode") or "degC"
    if t is None: return None
    return round(t if unit.endswith("F") else t * 9 / 5 + 32)


def number(period, field):
    """A side value like the humidity, or None when it is missing or not a number."""
    v = period.get(field)
    if isinstance(v, dict): v = v.get("value")
    return v if isinstance(v, (int, float)) else None


def pick_period(forecast, now):
    """The hour we are in. The first one listed can be the hour before, or older if the answer was cached."""
    stamp = forecast.get("updateTime") or forecast.get("generatedAt")
    if stamp and now - datetime.fromisoformat(stamp) > MAX_FORECAST_AGE:
        raise ValueError(f"the forecast is old, last updated {stamp}")
    for p in forecast["periods"]:
        if datetime.fromisoformat(p["startTime"]) <= now < datetime.fromisoformat(p["endTime"]):
            if fahrenheit(p) is None: raise ValueError("this hour has no temperature")
            return p
    raise ValueError("no forecast for this hour")


def current_period(now):
    pt = get(f"https://api.weather.gov/points/{LAT},{LON}")
    return pick_period(get(pt["properties"]["forecastHourly"])["properties"], now)


def fetch_failed(error, published_at, now):
    """Exit code when there is no weather to draw: 0 is a warning, 1 a failed run."""
    try: age = now - datetime.fromisoformat(published_at)
    except (TypeError, ValueError): age = None     # never published, or GitHub did not say
    how_old = "of unknown age" if age is None else f"{age.total_seconds() / 3600:.0f} hours old"
    stale = age is None or age >= MAX_PICTURE_AGE
    alarm = stale and now.astimezone(timezone.utc).hour == ALARM_HOUR_UTC
    print(f"::{'error' if alarm else 'warning'}::No weather, keeping the last picture, which is {how_old}: {error}")
    return int(alarm)


def sun_altitude(when):
    """Degrees above the horizon in New Orleans (the usual low-precision formula, good to about a minute of time)."""
    d = (when - datetime(2000, 1, 1, 12, tzinfo=timezone.utc)).total_seconds() / 86400
    g = math.radians(357.529 + .98560028 * d)                                                    # mean anomaly
    lam = math.radians(280.459 + .98564736 * d + 1.915 * math.sin(g) + .020 * math.sin(2 * g))   # ecliptic longitude
    tilt = math.radians(23.439)
    ra = math.atan2(math.cos(tilt) * math.sin(lam), math.cos(lam))
    dec = math.asin(math.sin(tilt) * math.sin(lam))
    hour_angle = math.radians(280.46062 + 360.98564737 * d + LON) - ra
    lat = math.radians(LAT)
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(hour_angle)))


def is_day(when):
    """Between sunrise and sunset. The forecast has an isDaytime flag, but its docs don't tie it to the sun."""
    return sun_altitude(when) > -.833               # sunrise counts from the sun's top edge, bent up by the air


def moon_phase(when):
    """0 = new, .5 = full. Mean synodic month from the 2000-01-06 18:14 UTC new moon (good to ~a day)."""
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    return ((when - ref).total_seconds() / 86400 / 29.530588853) % 1.0


def phase_name(p):
    names = ["new", "waxing crescent", "first quarter", "waxing gibbous",
             "full", "waning gibbous", "last quarter", "waning crescent"]
    return names[int((p * 8) + .5) % 8]


def phase_words(p):
    """The phase as it reads after "The moon is"."""
    name = phase_name(p)
    return "at " + name if "quarter" in name else "a " + name if "crescent" in name or "gibbous" in name else name


def heat_index(t, rh):
    if t < 80 or rh is None: return None
    return round(-42.379 + 2.04901523 * t + 10.14333127 * rh - .22475541 * t * rh - .00683783 * t * t
                 - .05481717 * rh * rh + .00122874 * t * t * rh + .00085282 * t * rh * rh - .00000199 * t * t * rh * rh)


MAYBE = r"\b(slight chance|chance|isolated|scattered|few|patchy|possible)\b"
PRECIP = r"rain|shower|drizzle|sprinkle|thunder|t-?storm|snow|flurr|blizzard|sleet|\bice\b(?! (fog|crystals))|wintry mix|freezing spray"


def classify(period):
    """What to draw, what the weather is, and whether it is only a chance: (sky, kind, maybe).

    sky    clear, partly, cloudy, rain, snow, fog, haze, or unknown when the words say nothing about the sky
    kind   hurricane, danger, tropical, ice, snow, thunder, rain, fog, haze or None
    maybe  True for "Slight Chance Showers" and the like: draw the clouds, only mention the rain
    """
    text = str(period.get("shortForecast") or "").lower()
    now = re.split(r"\bthen\b", text)[0]             # "Sunny then Chance Showers": the hour starts sunny
    pop = number(period, "probabilityOfPrecipitation")
    has = lambda words: re.search(words, now) is not None

    if has(r"hurricane"): return "rain", "hurricane", False
    if has(r"storm surge|tornado"): return "rain", "danger", False
    if has(r"tropical (storm|depression)"): return "rain", "tropical", False
    sure, chancy = [], False                         # the parts that are not just a chance
    for part in now.split(" and "):                  # "Chance Showers And Thunderstorms": the chance covers both
        chancy = re.search(MAYBE, part) is not None or (chancy and "likely" not in part and re.search(PRECIP, part) is not None)
        if not chancy: sure.append(part)
    if (pop or 0) >= 55 and re.search(PRECIP, " and ".join(sure)):
        now = " and ".join(sure)                     # "Showers Likely And Slight Chance Thunderstorms": go by the showers
    kind = ("ice" if has(r"freezing (rain|drizzle|spray)|sleet|\bice\b(?! (fog|crystals))|wintry mix") else
            "snow" if has(r"snow|flurr|blizzard") else
            "thunder" if has(r"thunder|t-?storm") else
            "rain" if has(r"rain|shower|drizzle|sprinkle") else None)
    cover = ("cloudy" if has(r"mostly cloudy|(?<!partly )\bcloudy|overcast") else
             "partly" if has(r"partly|(increasing|decreasing) clouds|becoming|clearing") else
             "clear" if has(r"sunny|clear|\bfair\b") else None)
    if kind:
        maybe = has(MAYBE) or (pop is not None and pop < 55)     # the weather service says "likely" from 60%
        if not maybe: return "snow" if kind == "snow" else "rain", kind, False
        if kind == "rain" and any(re.search(r"fog|\bmist\b", part) for part in sure):
            return "fog", "fog", False                   # "Areas Of Fog And Slight Chance Rain": the fog is there now
        slight = has(r"slight chance|isolated|few") or (pop is not None and pop < 25)
        return cover or ("partly" if slight else "cloudy"), kind, True
    if has(r"fog|\bmist\b"):
        return (cover or "partly", "fog", True) if has("patchy") else ("fog", "fog", False)
    if has(r"haze|smoke|dust|sand|\bash\b"):
        return (cover or "partly", "haze", True) if has("patchy") else ("haze", "haze", False)
    return cover or "unknown", None, False


LINES = {
    "rain": [("It's {t}°F and raining", "in New Orleans."), ("Rain on the roofs.", "{t}°F in the Quarter."),
             ("{t}°F. The streets", "shine with rain.")],
    "thunder": [("Thunder and rain.", "{t}°F and pouring."), ("{t}°F. A storm rolls", "over the Quarter.")],
    "maybe_rain": [("{t}°F. Rain might", "show up later."), ("Keep an umbrella by", "the door. {t}°F."),
                   ("{t}°F. It might rain.", "It might not.")],
    "maybe_thunder": [("{t}°F. Thunder might", "roll in later."), ("{t}°F. Maybe a storm,", "maybe just talk.")],
    "maybe_snow": [("{t}°F. It might even", "snow, cher."), ("Snow? In this town?", "Maybe. {t}°F.")],
    "maybe_ice": [("{t}°F. It might turn", "icy. Step carefully.")],
    "snow": [("Snow in the Quarter!", "{t}°F, cher."), ("{t}°F. Snow on the", "balconies."),
             ("It's {t}°F and snowing", "in New Orleans.")],
    "ice": [("{t}°F and icy.", "Go slow out there."), ("Ice in New Orleans.", "{t}°F. Stay in.")],
    # Dangerous weather gets plain words and no jokes.
    "tropical": [("Tropical storm", "weather. {t}°F."), ("Tropical weather.", "Follow local alerts.")],
    "hurricane": [("Hurricane weather.", "Follow local alerts."), ("Dangerous weather.", "Follow local alerts.")],
    "danger": [("Dangerous weather.", "Follow local alerts.")],
    "fog": [("Fog rolls in off the", "river. {t}°F."), ("{t}°F. The fog hides", "the skyline.")],
    "maybe_fog": [("{t}°F. Patches of fog", "off the river.")],
    "haze": [("{t}°F and hazy", "in New Orleans."), ("{t}°F. The skyline is", "lost in the haze.")],
    "maybe_haze": [("{t}°F and hazy", "in spots.")],
    "clear_night": [("A clear {t}°F night", "in the Quarter."), ("{t}°F. The moon is", "{phase}."),
                    ("Stars over Jackson", "Square. {t}°F.")],
    "new_moon": [("A clear {t}°F night.", "No moon tonight."), ("Stars over Jackson", "Square. {t}°F.")],
    "partly_night": [("{t}°F. Clouds drift", "past the moon."), ("A few clouds tonight.", "{t}°F.")],
    "cloudy_night": [("A cloudy {t}°F night", "in New Orleans."), ("No stars tonight.", "{t}°F and overcast.")],
    "clear_day": [("Sunny and {t}°F", "in New Orleans."), ("{t}°F and clear.", "Nice day for a ride."),
                  ("Blue skies over the", "Quarter. {t}°F.")],
    "hot": [("{t}°F, feels like {fl}°.", "Stay in the shade."), ("It's {t}°F. Even the", "pigeons are resting.")],
    "partly_day": [("{t}°F with a few", "clouds rolling by."), ("Partly sunny, {t}°F.", "Not bad at all.")],
    "cloudy_day": [("Gray skies and {t}°F", "over the Quarter."), ("Overcast and {t}°F", "in New Orleans.")],
    "cold": [("A chilly {t}°F.", "Grab a jacket, cher."), ("{t}°F in New Orleans.", "Gumbo weather.")],
    "unknown": [("It's {t}°F", "in New Orleans.")],
}


# Sentences that are only true some of the time.
ONLY_WHEN = {
    "Nice day for a ride.": lambda sky, temp: 60 <= temp <= 85,
    "Stay in the shade.": lambda sky, temp: sky in ("clear", "partly"),
}


def narrate(sky, kind, maybe, tod, temp, feels, phase, hour):
    if maybe: key = "maybe_" + kind
    elif kind: key = kind
    elif temp <= 45: key = "cold"
    elif tod == "day" and feels and feels >= 95: key = "hot"
    elif sky == "unknown": key = "unknown"
    elif tod == "night": key = {"clear": "new_moon" if phase_name(phase) == "new" else "clear_night",
                                 "partly": "partly_night", "cloudy": "cloudy_night"}[sky]
    else: key = {"clear": "clear_day", "partly": "partly_day", "cloudy": "cloudy_day"}[sky]
    opts = LINES[key]
    for k in range(len(opts)):                         # rotate by hour; skip any line that is untrue or too wide
        a, b = opts[(hour + k) % len(opts)]
        if b in ONLY_WHEN and not ONLY_WHEN[b](sky, temp): continue
        if b == "past the moon." and phase_name(phase) == "new": continue     # there is no moon to see
        lines = tuple(s.format(t=temp, fl=feels or temp, phase=phase_words(phase)) for s in (a, b))
        if all(scene.text_width(l) <= MAX_LINE_PX for l in lines): return lines
    return tuple(s.format(t=temp) for s in LINES["unknown"][0])


def build(period, now=None):
    now = now or datetime.now(TZ)
    temp = fahrenheit(period)
    feels = heat_index(temp, number(period, "relativeHumidity"))
    sky, kind, maybe = classify(period)
    tod = "day" if is_day(now) else "night"
    phase = moon_phase(now.astimezone(timezone.utc))
    message = narrate(sky, kind, maybe, tod, temp, feels, phase, now.hour)
    if sky == "unknown":                              # words this script doesn't know: a few clouds, no claims
        print(f"::warning::Unknown forecast words: {period.get('shortForecast')!r}")
        sky = "partly"
    cond = dict(tod=tod, sky=sky, moon=phase, hot=temp >= 88 and tod == "day")
    return cond, message


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock"); ap.add_argument("--out", default=str(pathlib.Path(__file__).parent / "header.gif"))
    ap.add_argument("--published-at", help="when the picture now on the profile was made (ISO time)")
    a = ap.parse_args()
    now = datetime.now(TZ)
    try:
        period = json.loads(pathlib.Path(a.mock).read_text()) if a.mock else current_period(now)
    except FETCH_ERRORS as e:
        return fetch_failed(e, a.published_at, now)
    cond, message = build(period, now)
    scene.save_gif(scene.render(cond, STATUS, message), a.out)
    print(cond["tod"], cond["sky"], "|", " / ".join(message))


if __name__ == "__main__":
    sys.exit(main())
