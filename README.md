# Weather App — Day 11

Show the current weather for any city, using the free, no-key
Open-Meteo API — no signup, no API key, no paid plan.

## Features

- Current weather for any city by name (`Sukkur`, `London`, …)
- Feels-like temperature, humidity and wind speed
- Plain-English conditions from WMO weather codes (clear sky, rain,
  thunderstorm, snow, fog, …)
- `--fahrenheit` for °F instead of °C
- `--forecast N` adds a 1–7 day daily forecast (high / low / condition)
- `--lat` / `--lon` lookup by coordinates instead of a city name
- Safe input handling: unknown cities, bad coordinates and network
  failures are rejected with a clear error, never a crash

## How to run

Requires Python 3.8+ and the `requests` library:

```bash
pip install -r requirements.txt
python weather.py "Sukkur"
```

```
Weather in Sukkur, Pakistan
  Condition : Mainly clear
  Temperature: 28.5°C
  Feels like : 30.1°C
  Humidity   : 45%
  Wind       : 12.0 km/h
```

**Useful options:**

```bash
python weather.py "London" --fahrenheit
python weather.py --lat 24.86 --lon 67.01
python weather.py "Karachi" --forecast 3
```

## How it works

1. The city name is sent to Open-Meteo's free geocoding API, which
   returns latitude and longitude.
2. Those coordinates go to Open-Meteo's forecast API, which returns
   the current conditions (and the daily forecast when asked).
3. The numeric WMO weather code is translated into plain English
   with the `WEATHER_CODES` table in `weather.py`.

All data comes from [Open-Meteo](https://open-meteo.com/) — free for
non-commercial use, no API key required.

## Run the tests

Tests mock the network, so no live API call is needed:

```bash
python -m unittest discover -v
```

## What you learn

- Calling a REST API with `requests` and parsing JSON
- Geocoding: turning a place name into coordinates
- Mapping numeric codes to human-readable text
- CLI arguments with `argparse`
- Handling network and API errors gracefully
- Writing tests with mocked HTTP calls (`unittest.mock`)
