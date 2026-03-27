import os
import requests

API_KEY = os.getenv("OPENWEATHER_API_KEY")

def get_weather(location):
    lat, lon = location

    return {
        "temp": 7,
        "wind": 35,
        "rain": 10,
        "risk": "HIGH (wind exposure)"
    }

# def get_weather(location):
#     try:
#         lat, lon = location

#         if not API_KEY:
#             return {"error": "Missing API key"}

#         url = (
#             f"https://api.openweathermap.org/data/2.5/weather?"
#             f"lat={lat}&lon={lon}&appid={API_KEY}&units=metric"
#         )

#         res = requests.get(url, timeout=5)
#         data = res.json()

#        
#         if "main" not in data:
#             return {"error": data.get("message", "Weather API error")}

#         temp = data["main"]["temp"]
#         wind = data["wind"]["speed"] * 3.6
#         rain = data.get("rain", {}).get("1h", 0)

#         # risk logic
#         risk = "LOW"
#         if temp < 5 and wind > 30:
#             risk = "HIGH (hypothermia)"
#         elif wind > 40:
#             risk = "HIGH (wind exposure)"

#         return {
#             "temp": round(temp, 1),
#             "wind": round(wind, 1),
#             "rain": rain,
#             "risk": risk
#         }

#     except Exception as e:
#         return {"error": str(e)}