#!/usr/bin/env python3
"""Weather App — Day 11 of the Daily AI & CS Mini Projects series.

Show the current weather for any city, using the free, no-key
Open-Meteo APIs — no signup, no API key, no paid plan:

- Geocoding:  https://geocoding-api.open-meteo.com/v1/search
- Forecast:    https://api.open-meteo.com/v1/forecast

Run it:

    pip install -r requirements.txt
    python weather.py "Sukkur"
    python weather.py "London" --fahrenheit
    python weather.py --lat 24.86 --lon 67.01
    python weather.py "Karachi" --forecast 3

What you learn: calling a REST API with ``requests``, parsing JSON,
mapping WMO weather codes to plain words, CLI arguments with
``argparse``, and handling network/API errors gracefully.
"""

import argparse
import sys

import requests

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 15

# WMO weather codes (https://open-meteo.com/en/docs#weathervariables)
WEATHER_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class WeatherError(Exception):
    """Raised when the weather lookup cannot be completed."""


def describe_weather(code):
    """Return a plain-English description for a WMO weather code."""
    return WEATHER_CODES.get(code, "Unknown conditions")


def geocode(city):
    """Turn a city name into (latitude, longitude, display name).

    Raises WeatherError if the city is not found or the API fails.
    """
    if not city or not city.strip():
        raise WeatherError("Please give a city name, e.g. weather.py \"Sukkur\".")
    try:
        resp = requests.get(
            GEOCODING_URL,
            params={"name": city.strip(), "count": 1},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise WeatherError(f"Could not reach the geocoding service: {exc}") from exc
    results = data.get("results") or []
    if not results:
        raise WeatherError(f"City not found: {city!r}. Check the spelling and try again.")
    place = results[0]
    name = place["name"]
    if place.get("country"):
        name += f", {place['country']}"
    return float(place["latitude"]), float(place["longitude"]), name


def fetch_current(latitude, longitude, fahrenheit=False):
    """Fetch the current weather for a coordinate pair.

    Returns a dict with temperature, feels-like, humidity, wind speed
    and a plain-English condition. Raises WeatherError on failure.
    """
    unit = "fahrenheit" if fahrenheit else "celsius"
    try:
        resp = requests.get(
            FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "current": (
                    "temperature_2m,relative_humidity_2m,"
                    "apparent_temperature,weather_code,wind_speed_10m"
                ),
                "temperature_unit": unit,
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise WeatherError(f"Could not reach the weather service: {exc}") from exc
    current = data.get("current") or {}
    if "temperature_2m" not in current:
        raise WeatherError("Weather service returned an unexpected response.")
    return {
        "temperature": current["temperature_2m"],
        "feels_like": current.get("apparent_temperature"),
        "humidity": current.get("relative_humidity_2m"),
        "wind_speed": current.get("wind_speed_10m"),
        "condition": describe_weather(current.get("weather_code")),
        "unit": "°F" if fahrenheit else "°C",
    }


def fetch_forecast(latitude, longitude, days=3, fahrenheit=False):
    """Fetch a simple daily forecast (max/min temp + condition).

    Returns a list of dicts, one per day. Raises WeatherError on failure.
    """
    if days < 1 or days > 7:
        raise WeatherError("Forecast days must be between 1 and 7.")
    unit = "fahrenheit" if fahrenheit else "celsius"
    try:
        resp = requests.get(
            FORECAST_URL,
            params={
                "latitude": latitude,
                "longitude": longitude,
                "daily": "temperature_2m_max,temperature_2m_min,weather_code",
                "temperature_unit": unit,
                "forecast_days": days,
                "timezone": "auto",
            },
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        raise WeatherError(f"Could not reach the weather service: {exc}") from exc
    daily = data.get("daily") or {}
    dates = daily.get("time") or []
    if not dates:
        raise WeatherError("Weather service returned an unexpected response.")
    return [
        {
            "date": dates[i],
            "max": daily["temperature_2m_max"][i],
            "min": daily["temperature_2m_min"][i],
            "condition": describe_weather(daily["weather_code"][i]),
            "unit": "°F" if fahrenheit else "°C",
        }
        for i in range(len(dates))
    ]


def format_current(place, weather):
    """Format the current weather as a readable one-screen report."""
    lines = [
        f"Weather in {place}",
        f"  Condition : {weather['condition']}",
        f"  Temperature: {weather['temperature']}{weather['unit']}",
    ]
    if weather["feels_like"] is not None:
        lines.append(f"  Feels like : {weather['feels_like']}{weather['unit']}")
    if weather["humidity"] is not None:
        lines.append(f"  Humidity   : {weather['humidity']}%")
    if weather["wind_speed"] is not None:
        lines.append(f"  Wind       : {weather['wind_speed']} km/h")
    return "\n".join(lines)


def format_forecast(place, days):
    """Format a daily forecast as a readable table."""
    lines = [f"{len(days)}-day forecast for {place}"]
    for day in days:
        lines.append(
            f"  {day['date']}: {day['condition']}, "
            f"{day['min']}{day['unit']} – {day['max']}{day['unit']}"
        )
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(
        description="Show the current weather for a city (free Open-Meteo API, no key)."
    )
    parser.add_argument("city", nargs="?", help='City name, e.g. "Sukkur"')
    parser.add_argument("--lat", type=float, help="Latitude (use with --lon instead of a city)")
    parser.add_argument("--lon", type=float, help="Longitude (use with --lat instead of a city)")
    parser.add_argument("--fahrenheit", action="store_true", help="Show temperatures in °F")
    parser.add_argument("--forecast", type=int, default=0,
                        help="Also show a daily forecast for N days (1-7)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.lat is not None or args.lon is not None:
            if args.lat is None or args.lon is None:
                print("Error: --lat and --lon must be given together.", file=sys.stderr)
                return 2
            if not (-90 <= args.lat <= 90 and -180 <= args.lon <= 180):
                print("Error: latitude must be -90..90 and longitude -180..180.",
                      file=sys.stderr)
                return 2
            latitude, longitude = args.lat, args.lon
            place = f"{latitude}, {longitude}"
        elif args.city:
            latitude, longitude, place = geocode(args.city)
        else:
            print('Error: give a city name, e.g. weather.py "Sukkur", '
                  "or --lat/--lon coordinates.", file=sys.stderr)
            return 2

        weather = fetch_current(latitude, longitude, fahrenheit=args.fahrenheit)
        print(format_current(place, weather))
        if args.forecast:
            days = fetch_forecast(latitude, longitude, days=args.forecast,
                                  fahrenheit=args.fahrenheit)
            print()
            print(format_forecast(place, days))
    except WeatherError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
