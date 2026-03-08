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

                    # Get weather data with forecast
                    temp_param = "fahrenheit" if temp_unit == "F" else "celsius"
                    weather_response = requests.get(
                        WEATHER_API,
                        params={
                            "latitude": lat,
                            "longitude": lon,
                            "current": "temperature_2m,weather_code,relative_humidity_2m,wind_speed_10m",
                            "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_sum",
                            "hourly": "temperature_2m,weather_code,precipitation_probability,wind_speed_10m",
                            "temperature_unit": temp_param,
                        },
                        timeout=5,
                    )
                    weather = weather_response.json()

                    # Get air quality data
                    aqi_response = requests.get(
                        "https://air-quality-api.open-meteo.com/v1/air-quality",
                        params={
                            "latitude": lat,
                            "longitude": lon,
                            "current": "pm10,pm2_5,o3,no2,us_aqi",
                        },
                        timeout=5,
                    )
                    aqi_data = aqi_response.json()

                    current = weather.get("current", {})
                    current_temp = int(current.get("temperature_2m", 0))
                    humidity = current.get("relative_humidity_2m", 0)
                    wind_speed = int(current.get("wind_speed_10m", 0))

                    # Decode weather code to description
                    code = current.get("weather_code", 0)
                    condition = decode_weather_code(code)
                    icon = get_weather_icon(condition)

                    # Get 5-day forecast
                    forecast_list = []
                    daily = weather.get("daily", {})
                    times = daily.get("time", [])
                    temps_max = daily.get("temperature_2m_max", [])
                    temps_min = daily.get("temperature_2m_min", [])
                    codes = daily.get("weather_code", [])
                    precip = daily.get("precipitation_sum", [])

                    for i in range(min(5, len(times))):
                        forecast_list.append({
                            "date": times[i] if i < len(times) else "",
                            "max_temp": int(temps_max[i]) if i < len(temps_max) else 0,
                            "min_temp": int(temps_min[i]) if i < len(temps_min) else 0,
                            "condition": decode_weather_code(codes[i]) if i < len(codes) else "Unknown",
                            "icon": get_weather_icon(decode_weather_code(codes[i])) if i < len(codes) else "🌤️",
                            "precipitation": round(precip[i], 1) if i < len(precip) else 0,
                        })

                    # Get 24-hour forecast
                    hourly_list = []
                    hourly = weather.get("hourly", {})
                    hourly_times = hourly.get("time", [])
                    hourly_temps = hourly.get("temperature_2m", [])
                    hourly_codes = hourly.get("weather_code", [])
                    hourly_precip = hourly.get("precipitation_probability", [])
                    hourly_wind = hourly.get("wind_speed_10m", [])

                    # Get current hour index to start from next 24 hours
                    current_time = datetime.now()
                    start_idx = 0
                    for idx, hour_str in enumerate(hourly_times[:48]):  # Check first 48 hours
                        try:
                            hour_time = datetime.fromisoformat(hour_str)
                            if hour_time > current_time:
                                start_idx = idx
                                break
                        except:
                            pass

                    # Collect next 24 hours
                    for i in range(start_idx, min(start_idx + 24, len(hourly_times))):
                        try:
                            hour_time = datetime.fromisoformat(hourly_times[i])
                            hourly_list.append({
                                "time": hour_time.strftime("%H:%M"),
                                "temperature": int(hourly_temps[i]) if i < len(hourly_temps) else 0,
                                "condition": decode_weather_code(hourly_codes[i]) if i < len(hourly_codes) else "Unknown",
                                "icon": get_weather_icon(decode_weather_code(hourly_codes[i])) if i < len(hourly_codes) else "🌤️",
                                "precipitation": hourly_precip[i] if i < len(hourly_precip) else 0,
                                "wind_speed": int(hourly_wind[i]) if i < len(hourly_wind) else 0,
                            })
                        except:
                            pass

                    # Process AQI data
                    aqi_current = aqi_data.get("current", {})
                    us_aqi = aqi_current.get("us_aqi", 50)
                    pm25 = aqi_current.get("pm2_5", 0)
                    pm10 = aqi_current.get("pm10", 0)
                    o3 = aqi_current.get("o3", 0)
                    no2 = aqi_current.get("no2", 0)
                    
                    # Determine AQI category
                    if us_aqi <= 50:
                        aqi_category = "Good"
                        aqi_color = "#00E400"
                        aqi_recommendation = "Air quality is satisfactory."
                    elif us_aqi <= 100:
                        aqi_category = "Moderate"
                        aqi_color = "#FFFF00"
                        aqi_recommendation = "Air quality is acceptable."
                    elif us_aqi <= 150:
                        aqi_category = "Unhealthy for Sensitive Groups"
                        aqi_color = "#FF7E00"
                        aqi_recommendation = "Sensitive groups may experience health effects."
                    elif us_aqi <= 200:
                        aqi_category = "Unhealthy"
                        aqi_color = "#FF0000"
                        aqi_recommendation = "Everyone may experience health effects."
                    elif us_aqi <= 300:
                        aqi_category = "Very Unhealthy"
                        aqi_color = "#8F3F97"
                        aqi_recommendation = "Health alert: Everyone should avoid outdoor activities."
                    else:
                        aqi_category = "Hazardous"
                        aqi_color = "#7E0023"
                        aqi_recommendation = "Health warning: Stay indoors."

                    weather_data = {
                        "city": display_name,
                        "temperature": current_temp,
                        "condition": condition,
                        "icon": icon,
                        "humidity": humidity,
                        "wind_speed": wind_speed,
                        "unit": temp_unit,
                        "forecast": forecast_list,
                        "aqi": {
                            "index": int(us_aqi),
                            "category": aqi_category,
                            "color": aqi_color,
                            "recommendation": aqi_recommendation,
                            "pm25": round(pm25, 1),
                            "pm10": round(pm10, 1),
                            "o3": round(o3, 1),
                            "no2": round(no2, 1),
                        },
                        "hourly": hourly_list,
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
