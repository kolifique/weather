import requests
import json
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import time
import sqlite3
from typing import Dict, List, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

plt.style.use('default')
sns.set_palette("husl")

class WeatherApp:
    def __init__(self, openweather_api_key: str = None, weatherapi_key: str = None):
        self.openweather_api_key = openweather_api_key
        self.weatherapi_key = weatherapi_key
        self.weather_data = {}
        self.favorite_locations = []
        self.setup_database()
        
        self.openweather_base = "http://api.openweathermap.org/data/2.5"
        self.weatherapi_base = "http://api.weatherapi.com/v1"
        
    def setup_database(self):
        self.conn = sqlite3.connect('weather_app.db', check_same_thread=False)
        cursor = self.conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS weather_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT NOT NULL,
                temperature REAL,
                humidity INTEGER,
                pressure INTEGER,
                description TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS favorite_locations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                location TEXT UNIQUE NOT NULL,
                country TEXT,
                added_date DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.conn.commit()
        
    def get_current_weather(self, location: str) -> Dict:
        try:
            if self.openweather_api_key:
                url = f"{self.openweather_base}/weather"
                params = {
                    'q': location,
                    'appid': self.openweather_api_key,
                    'units': 'metric'
                }
                
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    return self._parse_openweather_current(data)
                    
            if self.weatherapi_key:
                url = f"{self.weatherapi_base}/current.json"
                params = {
                    'key': self.weatherapi_key,
                    'q': location
                }
                
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    return self._parse_weatherapi_current(data)
                    
            raise Exception("No API keys provided or all APIs failed")
            
        except Exception as e:
            print(f"Error fetching current weather: {e}")
            return self._get_sample_data()
    
    def get_forecast(self, location: str, days: int = 5) -> Dict:
        try:
            if self.openweather_api_key:
                url = f"{self.openweather_base}/forecast"
                params = {
                    'q': location,
                    'appid': self.openweather_api_key,
                    'units': 'metric'
                }
                
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    return self._parse_openweather_forecast(data)
                    
            if self.weatherapi_key:
                url = f"{self.weatherapi_base}/forecast.json"
                params = {
                    'key': self.weatherapi_key,
                    'q': location,
                    'days': days
                }
                
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    return self._parse_weatherapi_forecast(data)
                    
            raise Exception("No API keys provided or all APIs failed")
            
        except Exception as e:
            print(f"Error fetching forecast: {e}")
            return self._get_sample_forecast()
    
    def get_weather_alerts(self, location: str) -> List[Dict]:
        try:
            if self.openweather_api_key:
                url = f"{self.openweather_base}/onecall"
                params = {
                    'q': location,
                    'appid': self.openweather_api_key,
                    'exclude': 'current,minutely,hourly,daily'
                }
                
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    return data.get('alerts', [])
                    
            return []
            
        except Exception as e:
            print(f"Error fetching alerts: {e}")
            return []
    
    def _parse_openweather_current(self, data: Dict) -> Dict:
        weather_info = {
            'location': data['name'],
            'country': data['sys']['country'],
            'temperature': data['main']['temp'],
            'feels_like': data['main']['feels_like'],
            'humidity': data['main']['humidity'],
            'pressure': data['main']['pressure'],
            'wind_speed': data['wind']['speed'],
            'wind_direction': data['wind'].get('deg', 0),
            'description': data['weather'][0]['description'],
            'icon': data['weather'][0]['icon'],
            'visibility': data.get('visibility', 0),
            'cloudiness': data['clouds']['all'],
            'sunrise': datetime.fromtimestamp(data['sys']['sunrise']).strftime('%H:%M'),
            'sunset': datetime.fromtimestamp(data['sys']['sunset']).strftime('%H:%M'),
            'data_source': 'OpenWeatherMap'
        }
        
        self._save_to_history(weather_info)
        
        return weather_info
    
    def _parse_weatherapi_current(self, data: Dict) -> Dict:
        current = data['current']
        location = data['location']
        
        weather_info = {
            'location': location['name'],
            'country': location['country'],
            'temperature': current['temp_c'],
            'feels_like': current['feelslike_c'],
            'humidity': current['humidity'],
            'pressure': current['pressure_mb'],
            'wind_speed': current['wind_kph'] / 3.6,
            'wind_direction': current['wind_degree'],
            'description': current['condition']['text'],
            'icon': current['condition']['icon'],
            'visibility': current['vis_km'] * 1000,
            'cloudiness': current['cloud'],
            'sunrise': '',
            'sunset': '',
            'data_source': 'WeatherAPI'
        }
        
        self._save_to_history(weather_info)
        
        return weather_info
    
    def _parse_openweather_forecast(self, data: Dict) -> Dict:
        forecast_data = []
        
        for item in data['list']:
            forecast_data.append({
                'datetime': datetime.fromtimestamp(item['dt']),
                'temperature': item['main']['temp'],
                'feels_like': item['main']['feels_like'],
                'humidity': item['main']['humidity'],
                'pressure': item['main']['pressure'],
                'wind_speed': item['wind']['speed'],
                'description': item['weather'][0]['description'],
                'icon': item['weather'][0]['icon'],
                'pop': item.get('pop', 0)
            })
        
        return {
            'location': data['city']['name'],
            'country': data['city']['country'],
            'forecast': forecast_data,
            'data_source': 'OpenWeatherMap'
        }
    
    def _parse_weatherapi_forecast(self, data: Dict) -> Dict:
        forecast_data = []
        
        for day in data['forecast']['forecastday']:
            forecast_data.append({
                'datetime': datetime.strptime(day['date'], '%Y-%m-%d'),
                'temperature': day['day']['avgtemp_c'],
                'feels_like': day['day']['avgtemp_c'],
                'humidity': day['day']['avghumidity'],
                'pressure': day['hour'][0]['pressure_mb'],
                'wind_speed': day['day']['maxwind_kph'] / 3.6,
                'description': day['day']['condition']['text'],
                'icon': day['day']['condition']['icon'],
                'pop': day['day']['daily_chance_of_rain'] / 100
            })
        
        return {
            'location': data['location']['name'],
            'country': data['location']['country'],
            'forecast': forecast_data,
            'data_source': 'WeatherAPI'
        }
    
    def _save_to_history(self, weather_data: Dict):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO weather_history (location, temperature, humidity, pressure, description)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            weather_data['location'],
            weather_data['temperature'],
            weather_data['humidity'],
            weather_data['pressure'],
            weather_data['description']
        ))
        self.conn.commit()
    
    def add_favorite_location(self, location: str, country: str = ""):
        cursor = self.conn.cursor()
        try:
            cursor.execute('''
                INSERT OR IGNORE INTO favorite_locations (location, country)
                VALUES (?, ?)
            ''', (location, country))
            self.conn.commit()
            print(f"Added {location} to favorites")
        except Exception as e:
            print(f"Error adding favorite: {e}")
    
    def get_favorite_locations(self) -> List[Dict]:
        cursor = self.conn.cursor()
        cursor.execute('SELECT location, country FROM favorite_locations')
        return [{'location': row[0], 'country': row[1]} for row in cursor.fetchall()]
    
    def get_weather_history(self, location: str, days: int = 7) -> pd.DataFrame:
        cursor = self.conn.cursor()
        cutoff_date = datetime.now() - timedelta(days=days)
        
        cursor.execute('''
            SELECT timestamp, temperature, humidity, pressure, description
            FROM weather_history 
            WHERE location = ? AND timestamp > ?
            ORDER BY timestamp DESC
        ''', (location, cutoff_date))
        
        data = cursor.fetchall()
        if data:
            df = pd.DataFrame(data, columns=['timestamp', 'temperature', 'humidity', 'pressure', 'description'])
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            return df
        else:
            return pd.DataFrame()
    
    def _get_sample_data(self) -> Dict:
        return {
            'location': 'Sample City',
            'country': 'SC',
            'temperature': 22.5,
            'feels_like': 23.1,
            'humidity': 65,
            'pressure': 1013,
            'wind_speed': 3.5,
            'wind_direction': 180,
            'description': 'clear sky',
            'icon': '01d',
            'visibility': 10000,
            'cloudiness': 0,
            'sunrise': '06:30',
            'sunset': '18:45',
            'data_source': 'Sample Data'
        }
    
    def _get_sample_forecast(self) -> Dict:
        base_time = datetime.now()
        forecast_data = []
        
        for i in range(5):
            forecast_data.append({
                'datetime': base_time + timedelta(days=i),
                'temperature': 20 + i * 2,
                'feels_like': 21 + i * 2,
                'humidity': 60 + i * 5,
                'pressure': 1010 - i * 2,
                'wind_speed': 2.5 + i * 0.5,
                'description': ['clear sky', 'few clouds', 'scattered clouds', 'broken clouds', 'light rain'][i],
                'icon': ['01d', '02d', '03d', '04d', '10d'][i],
                'pop': i * 0.2
            })
        
        return {
            'location': 'Sample City',
            'country': 'SC',
            'forecast': forecast_data,
            'data_source': 'Sample Data'
        }
    
    def display_current_weather(self, weather_data: Dict):
        print("\n" + "="*50)
        print(f"CURRENT WEATHER - {weather_data['location']}, {weather_data['country']}")
        print("="*50)
        
        print(f"Temperature: {weather_data['temperature']:.1f}C")
        print(f"Feels like: {weather_data['feels_like']:.1f}C")
        print(f"Humidity: {weather_data['humidity']}%")
        print(f"Pressure: {weather_data['pressure']} hPa")
        print(f"Wind: {weather_data['wind_speed']:.1f} m/s")
        print(f"Conditions: {weather_data['description'].title()}")
        
        if weather_data.get('visibility'):
            print(f"Visibility: {weather_data['visibility']/1000:.1f} km")
        if weather_data.get('cloudiness'):
            print(f"Cloudiness: {weather_data['cloudiness']}%")
        if weather_data.get('sunrise'):
            print(f"Sunrise: {weather_data['sunrise']}")
        if weather_data.get('sunset'):
            print(f"Sunset: {weather_data['sunset']}")
            
        print(f"Data Source: {weather_data['data_source']}")
    
    def display_forecast(self, forecast_data: Dict):
        print(f"\n5-DAY FORECAST - {forecast_data['location']}, {forecast_data['country']}")
        print("-"*50)
        
        for day in forecast_data['forecast']:
            date_str = day['datetime'].strftime('%a, %b %d')
            print(f"{date_str}:")
            print(f"  Temp: {day['temperature']:.1f}C (feels {day['feels_like']:.1f}C)")
            print(f"  Humidity: {day['humidity']}%")
            print(f"  Wind: {day['wind_speed']:.1f} m/s")
            print(f"  Conditions: {day['description'].title()}")
            if day.get('pop', 0) > 0:
                print(f"  Chance of rain: {day['pop']*100:.0f}%")
            print()
    
    def create_weather_charts(self, weather_data: Dict, forecast_data: Dict):
        if not forecast_data['forecast']:
            print("No forecast data available for charts")
            return
            
        dates = [day['datetime'] for day in forecast_data['forecast']]
        temps = [day['temperature'] for day in forecast_data['forecast']]
        humidity = [day['humidity'] for day in forecast_data['forecast']]
        pop = [day.get('pop', 0) * 100 for day in forecast_data['forecast']]
        
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle(f'Weather Analysis - {weather_data["location"]}', fontsize=16, fontweight='bold')
        
        axes[0, 0].plot(dates, temps, marker='o', linewidth=2, color='red')
        axes[0, 0].set_title('Temperature Forecast')
        axes[0, 0].set_ylabel('Temperature (C)')
        axes[0, 0].grid(True, alpha=0.3)
        axes[0, 0].tick_params(axis='x', rotation=45)
        
        axes[0, 1].bar(dates, humidity, color='blue', alpha=0.7)
        axes[0, 1].set_title('Humidity Forecast')
        axes[0, 1].set_ylabel('Humidity (%)')
        axes[0, 1].grid(True, alpha=0.3)
        axes[0, 1].tick_params(axis='x', rotation=45)
        
        axes[1, 0].bar(dates, pop, color='lightblue', alpha=0.7)
        axes[1, 0].set_title('Chance of Rain')
        axes[1, 0].set_ylabel('Probability (%)')
        axes[1, 0].grid(True, alpha=0.3)
        axes[1, 0].tick_params(axis='x', rotation=45)
        
        current_metrics = [
            weather_data['temperature'],
            weather_data['humidity'],
            weather_data['pressure'] / 10,
            weather_data['wind_speed'] * 10
        ]
        labels = ['Temp (C)', 'Humidity (%)', 'Pressure (hPa/10)', 'Wind (m/sx10)']
        axes[1, 1].pie(current_metrics, labels=labels, autopct='%1.1f%%', startangle=90)
        axes[1, 1].set_title('Current Weather Metrics')
        
        plt.tight_layout()
        plt.show()
    
    def get_weather_summary(self, location: str) -> Dict:
        current = self.get_current_weather(location)
        forecast = self.get_forecast(location)
        alerts = self.get_weather_alerts(location)
        history = self.get_weather_history(location, 7)
        
        return {
            'current': current,
            'forecast': forecast,
            'alerts': alerts,
            'history': history,
            'summary': self._generate_summary(current, forecast, alerts)
        }
    
    def _generate_summary(self, current: Dict, forecast: Dict, alerts: List[Dict]) -> str:
        summary = f"Weather summary for {current['location']}:\n"
        summary += f"Currently {current['description']} with temperature around {current['temperature']}C.\n"
        
        if forecast['forecast']:
            tomorrow = forecast['forecast'][1]
            temp_trend = "warming" if tomorrow['temperature'] > current['temperature'] else "cooling"
            summary += f"Expect {temp_trend} tomorrow to {tomorrow['temperature']}C.\n"
        
        if alerts:
            summary += f"ALERT: {len(alerts)} weather alert(s) in effect.\n"
        else:
            summary += "No weather alerts.\n"
            
        return summary

def main():
    print("PYTHON WEATHER APPLICATION")
    print("="*50)
    
    app = WeatherApp()
    
    while True:
        print("\nOptions:")
        print("1. Get current weather")
        print("2. Get 5-day forecast")
        print("3. Get comprehensive weather report")
        print("4. Add location to favorites")
        print("5. View favorite locations")
        print("6. View weather history")
        print("7. Create weather visualizations")
        print("8. Exit")
        
        choice = input("\nEnter your choice (1-8): ").strip()
        
        if choice == '1':
            location = input("Enter city name: ").strip()
            if location:
                weather_data = app.get_current_weather(location)
                app.display_current_weather(weather_data)
        
        elif choice == '2':
            location = input("Enter city name: ").strip()
            if location:
                forecast_data = app.get_forecast(location)
                app.display_forecast(forecast_data)
        
        elif choice == '3':
            location = input("Enter city name: ").strip()
            if location:
                summary = app.get_weather_summary(location)
                print("\n" + "="*50)
                print("COMPREHENSIVE WEATHER REPORT")
                print("="*50)
                app.display_current_weather(summary['current'])
                app.display_forecast(summary['forecast'])
                print(summary['summary'])
        
        elif choice == '4':
            location = input("Enter city name to add to favorites: ").strip()
            if location:
                country = input("Enter country (optional): ").strip()
                app.add_favorite_location(location, country)
        
        elif choice == '5':
            favorites = app.get_favorite_locations()
            if favorites:
                print("\nFAVORITE LOCATIONS:")
                for fav in favorites:
                    print(f"- {fav['location']}, {fav['country']}")
            else:
                print("No favorite locations saved.")
        
        elif choice == '6':
            location = input("Enter city name: ").strip()
            if location:
                history = app.get_weather_history(location, 7)
                if not history.empty:
                    print(f"\nWEATHER HISTORY - {location} (Last 7 days)")
                    print(history.to_string(index=False))
                else:
                    print("No history data available for this location.")
        
        elif choice == '7':
            location = input("Enter city name: ").strip()
            if location:
                weather_data = app.get_current_weather(location)
                forecast_data = app.get_forecast(location)
                app.create_weather_charts(weather_data, forecast_data)
        
        elif choice == '8':
            print("Thank you for using the Weather App!")
            break
        
        else:
            print("Invalid choice. Please try again.")

if __name__ == "__main__":
    main()
