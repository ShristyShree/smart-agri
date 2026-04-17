"""
services/weather_service.py
Real weather data from OpenWeatherMap API.
Set OPENWEATHER_API_KEY in .env file.
"""
import os
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
BASE_URL = "https://api.openweathermap.org/data/2.5"

def get_current_weather(city: str = None, lat: float = None, lon: float = None):
    """
    Fetch real current weather. Returns structured dict.
    Requires OPENWEATHER_API_KEY in environment.
    """
    if not API_KEY:
        return {"error": "OPENWEATHER_API_KEY not set", "available": False}

    try:
        if lat and lon:
            url = f"{BASE_URL}/weather?lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
        elif city:
            url = f"{BASE_URL}/weather?q={city},IN&appid={API_KEY}&units=metric"
        else:
            return {"error": "Provide city or lat/lon", "available": False}

        r = requests.get(url, timeout=8)
        r.raise_for_status()
        d = r.json()

        return {
            "available": True,
            "city": d.get("name", city),
            "temp": round(d["main"]["temp"], 1),
            "feels_like": round(d["main"]["feels_like"], 1),
            "humidity": d["main"]["humidity"],
            "pressure": d["main"]["pressure"],
            "description": d["weather"][0]["description"].capitalize(),
            "wind_kmh": round(d["wind"]["speed"] * 3.6, 1),
            "rain_1h_mm": d.get("rain", {}).get("1h", 0),
            "clouds_pct": d["clouds"]["all"],
            "visibility_km": round(d.get("visibility", 10000) / 1000, 1),
            "timestamp": datetime.now().strftime("%d %b %Y %H:%M"),
        }
    except Exception as e:
        return {"error": str(e), "available": False}

def get_forecast(city: str = None, lat: float = None, lon: float = None):
    """
    Fetch 5-day/3-hour forecast. Aggregates daily values.
    """
    if not API_KEY:
        return {"error": "OPENWEATHER_API_KEY not set", "available": False}

    try:
        if lat and lon:
            url = f"{BASE_URL}/forecast?lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
        elif city:
            url = f"{BASE_URL}/forecast?q={city},IN&appid={API_KEY}&units=metric"
        else:
            return {"error": "Provide city or lat/lon", "available": False}

        r = requests.get(url, timeout=8)
        r.raise_for_status()
        d = r.json()

        # Aggregate by day
        days = {}
        for item in d["list"]:
            dt = datetime.fromtimestamp(item["dt"])
            day_key = dt.strftime("%a %d %b")
            if day_key not in days:
                days[day_key] = {"temps": [], "rain": 0, "humidity": [], "desc": []}
            days[day_key]["temps"].append(item["main"]["temp"])
            days[day_key]["rain"] += item.get("rain", {}).get("3h", 0)
            days[day_key]["humidity"].append(item["main"]["humidity"])
            days[day_key]["desc"].append(item["weather"][0]["description"])

        forecast = []
        for day, vals in list(days.items())[:7]:
            from collections import Counter
            most_common_desc = Counter(vals["desc"]).most_common(1)[0][0]
            forecast.append({
                "day": day,
                "temp_min": round(min(vals["temps"]), 1),
                "temp_max": round(max(vals["temps"]), 1),
                "rain_mm": round(vals["rain"], 1),
                "humidity": round(sum(vals["humidity"]) / len(vals["humidity"]), 0),
                "description": most_common_desc.capitalize(),
            })

        total_rain_7d = sum(f["rain_mm"] for f in forecast)
        return {
            "available": True,
            "forecast": forecast,
            "rain_7d_mm": round(total_rain_7d, 1),
        }

    except Exception as e:
        return {"error": str(e), "available": False}


def get_weather_and_forecast(city=None, lat=None, lon=None):
    """Combined call returning current + forecast merged."""
    current  = get_current_weather(city=city, lat=lat, lon=lon)
    forecast = get_forecast(city=city, lat=lat, lon=lon)

    if current.get("available"):
        current["rain_7d_mm"] = forecast.get("rain_7d_mm", 0) if forecast.get("available") else 0
        current["forecast"]   = forecast.get("forecast", [])

    return current
