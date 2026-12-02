#!/usr/bin/env python3
"""Tests for the Weather App (Day 11).

Network calls are mocked — no live API needed to run these tests:

    python -m unittest discover -v
"""

import unittest
from unittest.mock import patch

import requests

import weather
from weather import (
    WeatherError,
    describe_weather,
    fetch_current,
    fetch_forecast,
    format_current,
    format_forecast,
    geocode,
    main,
)


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} error")


def fake_geocode_response(*args, **kwargs):
    return FakeResponse({
        "results": [{
            "name": "Sukkur",
            "country": "Pakistan",
            "latitude": 27.713,
            "longitude": 68.848,
        }]
    })


def fake_current_response(*args, **kwargs):
    return FakeResponse({
        "current": {
            "temperature_2m": 28.5,
            "apparent_temperature": 30.1,
            "relative_humidity_2m": 45,
            "weather_code": 1,
            "wind_speed_10m": 12.0,
        }
    })


def fake_forecast_response(*args, **kwargs):
    return FakeResponse({
        "daily": {
            "time": ["2026-11-13", "2026-11-14", "2026-11-15"],
            "temperature_2m_max": [30.0, 31.5, 29.0],
            "temperature_2m_min": [18.0, 19.5, 17.0],
            "weather_code": [0, 2, 61],
        }
    })


class TestDescribeWeather(unittest.TestCase):
    def test_known_codes(self):
        self.assertEqual(describe_weather(0), "Clear sky")
        self.assertEqual(describe_weather(3), "Overcast")
        self.assertEqual(describe_weather(61), "Slight rain")
        self.assertEqual(describe_weather(95), "Thunderstorm")
        self.assertEqual(describe_weather(71), "Slight snow fall")

    def test_unknown_code(self):
        self.assertEqual(describe_weather(12345), "Unknown conditions")


class TestGeocode(unittest.TestCase):
    @patch("weather.requests.get", side_effect=fake_geocode_response)
    def test_city_found(self, mock_get):
        lat, lon, name = geocode("Sukkur")
        self.assertAlmostEqual(lat, 27.713)
        self.assertAlmostEqual(lon, 68.848)
        self.assertEqual(name, "Sukkur, Pakistan")

    @patch("weather.requests.get")
    def test_city_not_found(self, mock_get):
        mock_get.return_value = FakeResponse({"results": []})
        with self.assertRaises(WeatherError):
            geocode("Nowhereville")

    @patch("weather.requests.get")
    def test_empty_city_rejected(self, mock_get):
        with self.assertRaises(WeatherError):
            geocode("   ")
        mock_get.assert_not_called()

    @patch("weather.requests.get", side_effect=requests.ConnectionError("down"))
    def test_network_failure(self, mock_get):
        with self.assertRaises(WeatherError):
            geocode("Sukkur")


class TestFetchCurrent(unittest.TestCase):
    @patch("weather.requests.get", side_effect=fake_current_response)
    def test_parses_current(self, mock_get):
        result = fetch_current(27.713, 68.848)
        self.assertEqual(result["temperature"], 28.5)
        self.assertEqual(result["feels_like"], 30.1)
        self.assertEqual(result["humidity"], 45)
        self.assertEqual(result["wind_speed"], 12.0)
        self.assertEqual(result["condition"], "Mainly clear")
        self.assertEqual(result["unit"], "°C")

    @patch("weather.requests.get", side_effect=fake_current_response)
    def test_fahrenheit_unit(self, mock_get):
        result = fetch_current(27.713, 68.848, fahrenheit=True)
        self.assertEqual(result["unit"], "°F")
        # The request must ask the API for fahrenheit.
        params = mock_get.call_args.kwargs["params"]
        self.assertEqual(params["temperature_unit"], "fahrenheit")

    @patch("weather.requests.get")
    def test_missing_current_rejected(self, mock_get):
        mock_get.return_value = FakeResponse({})
        with self.assertRaises(WeatherError):
            fetch_current(0.0, 0.0)

    @patch("weather.requests.get", side_effect=requests.Timeout("slow"))
    def test_timeout(self, mock_get):
        with self.assertRaises(WeatherError):
            fetch_current(0.0, 0.0)


class TestFetchForecast(unittest.TestCase):
    @patch("weather.requests.get", side_effect=fake_forecast_response)
    def test_parses_days(self, mock_get):
        days = fetch_forecast(27.713, 68.848, days=3)
        self.assertEqual(len(days), 3)
        self.assertEqual(days[0]["date"], "2026-11-13")
        self.assertEqual(days[0]["max"], 30.0)
        self.assertEqual(days[0]["min"], 18.0)
        self.assertEqual(days[0]["condition"], "Clear sky")
        self.assertEqual(days[2]["condition"], "Slight rain")

    def test_days_out_of_range(self):
        with self.assertRaises(WeatherError):
            fetch_forecast(0.0, 0.0, days=0)
        with self.assertRaises(WeatherError):
            fetch_forecast(0.0, 0.0, days=8)

    @patch("weather.requests.get", side_effect=requests.ConnectionError("down"))
    def test_network_failure(self, mock_get):
        with self.assertRaises(WeatherError):
            fetch_forecast(0.0, 0.0, days=3)


class TestFormatting(unittest.TestCase):
    def test_format_current(self):
        text = format_current("Sukkur, Pakistan", {
            "temperature": 28.5, "feels_like": 30.1, "humidity": 45,
            "wind_speed": 12.0, "condition": "Mainly clear", "unit": "°C",
        })
        self.assertIn("Sukkur, Pakistan", text)
        self.assertIn("28.5°C", text)
        self.assertIn("Mainly clear", text)
        self.assertIn("45%", text)
        self.assertIn("12.0 km/h", text)

    def test_format_current_missing_optionals(self):
        text = format_current("Somewhere", {
            "temperature": 10, "feels_like": None, "humidity": None,
            "wind_speed": None, "condition": "Overcast", "unit": "°C",
        })
        self.assertIn("10°C", text)
        self.assertNotIn("Feels like", text)

    def test_format_forecast(self):
        text = format_forecast("Sukkur, Pakistan", [
            {"date": "2026-11-13", "max": 30.0, "min": 18.0,
             "condition": "Clear sky", "unit": "°C"},
            {"date": "2026-11-14", "max": 31.5, "min": 19.5,
             "condition": "Partly cloudy", "unit": "°C"},
        ])
        self.assertIn("2-day forecast", text)
        self.assertIn("2026-11-13: Clear sky, 18.0°C – 30.0°C", text)


class TestMain(unittest.TestCase):
    def test_no_args_returns_error(self):
        self.assertEqual(main([]), 2)

    def test_lon_without_lat_returns_error(self):
        self.assertEqual(main(["--lon", "67.0"]), 2)

    def test_bad_latitude_returns_error(self):
        self.assertEqual(main(["--lat", "200", "--lon", "67.0"]), 2)

    def test_city_flow_with_mocks(self):
        with patch("weather.geocode", return_value=(27.713, 68.848, "Sukkur, Pakistan")), \
             patch("weather.fetch_current", return_value={
                 "temperature": 28.5, "feels_like": 30.1, "humidity": 45,
                 "wind_speed": 12.0, "condition": "Mainly clear", "unit": "°C"}):
            self.assertEqual(main(["Sukkur"]), 0)

    def test_api_error_returns_1(self):
        with patch("weather.geocode", side_effect=WeatherError("City not found")):
            self.assertEqual(main(["Nowhereville"]), 1)


if __name__ == "__main__":
    unittest.main()
