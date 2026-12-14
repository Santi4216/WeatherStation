"""
Weather Station Monitoring System - global configuration.

Academic project of the "Sensors and Laboratory" course
(Universidad Militar Nueva Granada).
"""

# ==================== PROJECT INFORMATION ====================
PROJECT_INFO = {
    'title': 'WEATHER STATION',
    'university': 'Universidad Militar Nueva Granada',
    'course': 'Sensors and Laboratory',
    'members': [
        {'name': 'Karol Daniela Mosquera', 'program': 'Mechatronics Engineering'},
        {'name': 'David Santiago García Suárez', 'program': 'Mechatronics Engineering'},
        {'name': 'Santiago Rubiano Garzón', 'program': 'Mechatronics Engineering'},
    ],
}

# ==================== SENSOR CONFIGURATION ====================
# The keys of this dictionary are also the keys of the JSON object sent by the
# ESP32 firmware at /data (see firmware/esp32_weather_station).
#
# min / max             Range shown on the comparison graph and in the info dialog.
# alarm_threshold_low   Values below this trigger a LOW alarm (optional).
# alarm_threshold_high  Values above this trigger a HIGH alarm (optional).
SENSORS = {
    'light': {
        'name': 'Light Intensity',
        'icon': '💡',
        'unit': '%',
        'color': '#F6E58D',
        'min': 0,
        'max': 100,
        'resolution': 0.1,
        'type': 'Analog sensor',
        'alarm_threshold_low': 10,
        'description': 'Light intensity measurement (heliograph)',
        'graph_color': '#FFC312',
    },
    'temperature': {
        'name': 'Temperature',
        'icon': '🌡️',
        'unit': '°C',
        'color': '#FF6B6B',
        'min': 10,
        'max': 50,
        'resolution': 0.1,
        'type': 'RTD Pt100',
        'alarm_threshold_low': 15,
        'alarm_threshold_high': 45,
        'description': 'Resistance temperature detector (RTD)',
        'graph_color': '#FF4757',
    },
    'wind_speed': {
        'name': 'Wind Speed',
        'icon': '🌪️',
        'unit': 'km/h',
        'color': '#95E1D3',
        'min': 0,
        'max': 150,
        'resolution': 0.01,
        'type': 'Digital anemometer',
        # The firmware calibration table tops out at 100 km/h, so a threshold
        # above 100 could never trigger. 90 km/h (90 % of the measurable
        # maximum) is a default; adjust it to your application.
        'alarm_threshold_high': 90,
        'description': 'Wind speed measurement',
        'graph_color': '#38D9A9',
    },
    'altitude': {
        'name': 'Altitude (Barometer)',
        'icon': '⛰️',
        'unit': 'm',
        'color': '#4ECDC4',
        'min': 0,
        'max': 3000,
        'resolution': 1,
        'type': 'Digital barometer (BMP280)',
        'alarm_threshold_high': 2800,
        'description': 'Altitude estimated from barometric pressure',
        'graph_color': '#26D0CE',
    },
}

# ==================== ESP32 COMMUNICATION ====================
# IMPORTANT: set this to the IP address printed in the ESP32 serial monitor
# after it connects to your WiFi network.
ESP32_IP = "192.168.137.177"
ESP32_PORT = 80               # HTTP port of the ESP32 web server
CONNECTION_TIMEOUT = 5        # HTTP request timeout, in seconds
REQUEST_INTERVAL = 100        # Delay between requests, in ms (100 ms = 10 Hz)
FAILURES_BEFORE_DISCONNECT = 3  # Consecutive failed requests before reporting a disconnection

# ==================== GRAPH SETTINGS ====================
GRAPH_UPDATE_RATE = 100         # Graph refresh interval, in ms
GRAPH_HISTORY_TIME = 300        # History kept for the longest zoom, in seconds
GRAPH_MAX_POINTS = 3000         # Maximum points kept in memory per sensor
GRAPH_RANGE_PADDING = 0.05      # Vertical padding of the auto-ranged graph (5 %)

# Available zoom levels (time window shown on the graphs)
ZOOM_LEVELS = {
    'zoom_30s': {'label': '30s', 'seconds': 30},
    'zoom_1m': {'label': '1min', 'seconds': 60},
    'zoom_2m': {'label': '2min', 'seconds': 120},
    'zoom_5m': {'label': '5min', 'seconds': 300},
}

# ==================== ALARMS ====================
ALARM_CHECK_INTERVAL = 500  # How often alarms are evaluated, in ms
# Optional sound file played while an alarm is active. The repository does not
# ship one: put your own .wav here to enable audible alarms (needs pygame).
ALARM_SOUND_FILE = 'assets/alarm.wav'

# ==================== COLORS - DARK THEME ====================
DARK_THEME = {
    'background': '#000000',
    'panel': '#0D1117',
    'panel_hover': '#161B22',
    'border': '#30363D',
    'text_primary': '#F1F5F9',
    'text_secondary': '#94A3B8',
    'accent_cyan': '#06B6D4',
    'accent_green': '#10B981',
    'accent_red': '#EF4444',
    'accent_orange': '#F59E0B',
    'accent_blue': '#3B82F6',
    'graph_bg': '#0D1117',
    'grid_alpha': 0.15,
}

# ==================== COLORS - LIGHT THEME ====================
LIGHT_THEME = {
    'background': '#F8FAFC',
    'panel': '#FFFFFF',
    'panel_hover': '#F1F5F9',
    'border': '#CBD5E1',
    'text_primary': '#0F172A',
    'text_secondary': '#475569',
    'accent_cyan': '#0891B2',
    'accent_green': '#059669',
    'accent_red': '#DC2626',
    'accent_orange': '#D97706',
    'accent_blue': '#2563EB',
    'graph_bg': '#FFFFFF',
    'grid_alpha': 0.3,
}

# Active colors (switched by the theme button)
COLORS = DARK_THEME.copy()

# ==================== DATA EXPORT ====================
EXPORT_FORMATS = ['CSV', 'JSON']
DEFAULT_EXPORT_PATH = './exports/'

# ==================== UI SETTINGS ====================
WINDOW_MIN_WIDTH = 1400
WINDOW_MIN_HEIGHT = 900
SIDEBAR_WIDTH = 320
CARD_HEIGHT = 140
GRAPH_MIN_HEIGHT = 450

# ==================== STATISTICS ====================
STATS_UPDATE_INTERVAL = 1000  # How often the statistics panel refreshes, in ms
STATS_WINDOW_SECONDS = 60     # Rolling window used for min / max / average / std
