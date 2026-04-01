import requests

GEOCODE_URL = "https://nominatim.openstreetmap.org/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "hikebot/1.0 (weather lookup)"

WEATHER_CODES = {
    0: "Clear",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Freezing drizzle",
    57: "Heavy freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Freezing rain",
    67: "Heavy freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Rain showers",
    81: "Heavy rain showers",
    82: "Violent rain showers",
    85: "Snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Severe thunderstorm with hail",
}


def describe_weather(code):
    return WEATHER_CODES.get(code, "Unknown")


def geocode_location(query):
    try:
        res = requests.get(
            GEOCODE_URL,
            params={"q": query, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        res.raise_for_status()
        results = res.json()

        if not results:
            return {"error": f"Could not find location '{query}'"}

        best = results[0]
        return {
            "query": query,
            "name": best.get("display_name", query),
            "lat": float(best["lat"]),
            "lon": float(best["lon"]),
        }
    except (ValueError, TypeError, KeyError):
        return {"error": "Geocoding returned an invalid location"}
    except requests.RequestException as e:
        return {"error": f"Geocoding failed: {e}"}


def get_weather(location):
    try:
        res = requests.get(
            FORECAST_URL,
            params={
                "latitude": location["lat"],
                "longitude": location["lon"],
                "current": "temperature_2m,precipitation,weather_code",
                "hourly": "temperature_2m,precipitation_probability,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum",
                "forecast_days": 5,
                "forecast_hours": 24,
                "timezone": "auto",
            },
            timeout=10,
        )
        res.raise_for_status()
        data = res.json()
    except requests.RequestException as e:
        return {"error": f"Weather API failed: {e}"}

    current = data.get("current")
    hourly = data.get("hourly")
    daily = data.get("daily")

    if not current:
        return {"error": "Weather API returned no current conditions"}
    if not hourly:
        return {"error": "Weather API returned no hourly forecast"}
    if not daily:
        return {"error": "Weather API returned no daily forecast"}

    next_24h = []
    hourly_times = hourly.get("time", [])
    hourly_temps = hourly.get("temperature_2m", [])
    hourly_rain = hourly.get("precipitation_probability", [])
    hourly_codes = hourly.get("weather_code", [])

    for idx, timestamp in enumerate(hourly_times[:24]):
        hour_label = timestamp.split("T", 1)[1] if "T" in timestamp else timestamp
        next_24h.append(
            {
                "time": hour_label,
                "temp": hourly_temps[idx] if idx < len(hourly_temps) else None,
                "rain_chance": hourly_rain[idx] if idx < len(hourly_rain) else None,
                "summary": describe_weather(hourly_codes[idx]) if idx < len(hourly_codes) else "Unknown",
            }
        )

    daily_forecast = []
    dates = daily.get("time", [])
    codes = daily.get("weather_code", [])
    temp_max = daily.get("temperature_2m_max", [])
    temp_min = daily.get("temperature_2m_min", [])
    rain_chance = daily.get("precipitation_probability_max", [])
    rain_total = daily.get("precipitation_sum", [])

    for idx, date in enumerate(dates[:5]):
        daily_forecast.append(
            {
                "date": date,
                "summary": describe_weather(codes[idx]) if idx < len(codes) else "Unknown",
                "temp_max": temp_max[idx] if idx < len(temp_max) else None,
                "temp_min": temp_min[idx] if idx < len(temp_min) else None,
                "rain_chance": rain_chance[idx] if idx < len(rain_chance) else None,
                "rain_total": rain_total[idx] if idx < len(rain_total) else None,
            }
        )

    return {
        "location": location["name"],
        "lat": location["lat"],
        "lon": location["lon"],
        "current": {
            "summary": describe_weather(current.get("weather_code")),
            "temp": current.get("temperature_2m"),
            "rain": current.get("precipitation"),
        },
        "hourly": next_24h,
        "forecast": daily_forecast,
    }
