from flask import Flask, render_template, request, jsonify
import requests
from datetime import datetime

app = Flask(__name__)

# Weather API - Open-Meteo (free, no API key needed)
GEOCODING_API = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_API = "https://api.open-meteo.com/v1/forecast"

# Weather condition descriptions and icons
WEATHER_ICONS = {
    "clear": "☀️",
    "cloudy": "☁️",
    "overcast": "☁️",
    "rainy": "🌧️",
    "rain": "🌧️",
    "drizzle": "🌧️",
    "snowy": "❄️",
    "snow": "❄️",
    "thunderstorm": "⛈️",
    "foggy": "🌫️",
    "windy": "💨",
}


def get_weather_icon(condition):
    """Get emoji icon for weather condition"""
    condition_lower = condition.lower()
    for key, icon in WEATHER_ICONS.items():
        if key in condition_lower:
            return icon
    return "🌤️"  # default


@app.route("/", methods=["GET", "POST"])
def index():
    weather_data = None
    error = None
    current_temp = None
    condition = None
    icon = None
    temp_unit = "F"

    if request.method == "POST":
        city = request.form.get("city", "").strip()
        temp_unit = request.form.get("temp_unit", "F").upper()

        if not city:
            error = "Please enter a city name"
        else:
            try:
                # Get city coordinates
                geo_response = requests.get(
                    GEOCODING_API,
                    params={"name": city, "count": 1, "language": "en", "format": "json"},
                    timeout=5,
                )
                geo_data = geo_response.json()

                if not geo_data.get("results"):
                    error = f"City '{city}' not found"
                else:
                    # Get first result
                    location = geo_data["results"][0]
                    lat = location["latitude"]
                    lon = location["longitude"]
                    display_name = (
                        f"{location['name']}, {location.get('admin1', '')}, {location.get('country', '')}"
                    )

                    # Get weather data
                    temp_param = "fahrenheit" if temp_unit == "F" else "celsius"
                    weather_response = requests.get(
                        WEATHER_API,
                        params={
                            "latitude": lat,
                            "longitude": lon,
                            "current": "temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m",
                            "temperature_unit": temp_param,
                        },
                        timeout=5,
                    )
                    weather = weather_response.json()

                    current = weather.get("current", {})
                    current_temp = int(current.get("temperature_2m", 0))
                    humidity = current.get("relative_humidity_2m", 0)
                    wind_speed = int(current.get("wind_speed_10m", 0))

                    # Decode weather code to description
                    code = current.get("weather_code", 0)
                    condition = decode_weather_code(code)
                    icon = get_weather_icon(condition)

                    weather_data = {
                        "city": display_name,
                        "temperature": current_temp,
                        "condition": condition,
                        "icon": icon,
                        "humidity": humidity,
                        "wind_speed": wind_speed,
                        "unit": temp_unit,
                    }

            except requests.exceptions.Timeout:
                error = "Request timed out. Please try again."
            except requests.exceptions.RequestException:
                error = "Error fetching weather data. Please try again."
            except Exception as e:
                error = f"An error occurred: {str(e)}"

    return render_template(
        "index.html", weather_data=weather_data, error=error, selected_unit=temp_unit
    )


def decode_weather_code(code):
    """Convert WMO weather code to description"""
    codes = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Depsoiting rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snow",
        73: "Moderate snow",
        75: "Heavy snow",
        77: "Snow grains",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        85: "Slight snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Thunderstorm with heavy hail",
    }
    return codes.get(code, "Unknown")


if __name__ == "__main__":
    print("Weather app running at http://localhost:5000")
    app.run(debug=True, port=5000)
