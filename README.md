# Weather Station Monitoring System

Desktop application for real-time monitoring of an ESP32-based weather station. An ESP32 reads four sensors and publishes them over WiFi; a PyQt5 application polls the data, plots it live, computes statistics, raises threshold alarms and exports the readings to CSV or JSON.

[![Python](https://img.shields.io/badge/Python-3-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/) [![PyQt5](https://img.shields.io/badge/GUI-PyQt5-41CD52)](https://pypi.org/project/PyQt5/) [![ESP32](https://img.shields.io/badge/Hardware-ESP32-E7352C)](https://www.espressif.com/) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

## The station

<table>
  <tr>
    <td><img src="assets/station-photo.jpg" alt="The weather station set up outdoors on a tripod" height="420"></td>
    <td><a href="assets/station-demo.mp4"><img src="assets/station-demo.gif" alt="Original application connected to the station" height="420"></a></td>
  </tr>
</table>

*Original v1.0 application running on the physical station during a WiFi range test (laptop indoors, station outdoors). The temperature sensor was disconnected in this recording. Click the animation to watch the full video (no audio).*

## Interface preview (v2.0)

<img src="assets/interface-preview.png" alt="Weather station interface rendered with simulated data" width="450">

*Screenshot rendered with **simulated** data (no station connected). The sensor icons are omitted because it was rendered on a machine without an emoji font. You can render your own with `python diagnostics/render_preview.py`.*

## Context and individual contribution

This was an academic project of the *Sensors and Laboratory* course at Universidad Militar Nueva Granada, developed by a team of three (see [Credits](#credits)). The original project was demonstrated working on the physical station.

**My contribution (David Santiago García Suárez):** I designed and developed the software: the ESP32 firmware, the HTTP API and the whole PyQt5 desktop application, including data visualization, statistics, alarm handling and export. I also helped with the characterization and physical testing of the sensors and took part in the electronics. My teammates took the lead on the physical assembly of the station.

## Key features

- Live monitoring of light intensity, temperature, wind speed and altitude.
- Temperature smoothed with a Kalman filter in the firmware.
- Dark and light themes, three views (individual, comparison, dashboard) and selectable time windows (30 s to 5 min).
- Sensor cards with the current value and a status: normal, low, high or no data.
- Threshold alarms with optional sound.
- Rolling statistics (current, minimum, maximum, average) over the last 60 seconds.
- Export to CSV and JSON.
- A reading that cannot be obtained is shown as **no data**, never as 0: the firmware publishes `null` and the application shows `--`.
- Connection monitoring: the application reports when the ESP32 cannot be reached, also at start-up.

## Repository structure

```text
.
├── weather_station_gui.py        # Main window and application entry point (PyQt5)
├── sensor_data.py                # Payload parsing, connection tracking, data storage, statistics, export
├── config.py                     # Sensors, thresholds, ESP32 address, colors and UI settings
├── firmware/
│   ├── esp32_weather_station/    # ESP32 firmware (Arduino framework)
│   │   ├── esp32_weather_station.ino
│   │   └── secrets.example.h     # Template for your WiFi credentials
│   └── bmp280_check/             # Helper sketch to read the BMP280 and get the sea-level pressure
├── diagnostics/
│   ├── check_connection.py       # Checks the connection with the ESP32
│   └── render_preview.py         # Renders a screenshot with simulated data
├── tests/                        # Test suite that runs without hardware
├── assets/                       # University logo and interface preview
├── CHANGELOG.md
├── requirements.txt
├── LICENSE
└── README.md
```

## Hardware and sensors

| Variable | Sensor | ESP32 pin | Range |
|---|---|---|---|
| Light intensity | Analog light sensor | GPIO 35 | 0 - 100 % |
| Temperature | Pt100, read as an analog voltage | GPIO 33 | 10 - 50 °C |
| Wind speed | Anemometer, analog millivolts | GPIO 34 | 0 - 100 km/h |
| Altitude | BMP280 barometer (I2C) | SDA 21, SCL 22 | 0 - 3000 m |

How each value is obtained:

- **Temperature:** `T (°C) = 40 · V + 4.4`, from a two-point calibration (18 °C → 0.34 V and 20 °C → 0.39 V), then filtered with a Kalman filter and limited to 10-50 °C. The calibration was measured only between 18 and 20 °C, so values outside that interval are an extrapolation.
- **Wind speed:** linear interpolation of a 21-point calibration table (10 mV → 0 km/h up to 1052 mV → 100 km/h). The output saturates at 100 km/h.
- **Altitude:** the barometric formula with a fixed sea-level pressure (`SEA_LEVEL_PRESSURE_HPA = 1007.2`). The result drifts with the weather; use `firmware/bmp280_check` to compute a reference pressure for your location.

### HTTP API of the ESP32

| Route | Answer |
|---|---|
| `GET /` | HTML status page with the current readings |
| `GET /data` | JSON with the readings |

```json
{"light": 50.5, "temperature": 25.2, "wind_speed": 3.1, "altitude": 2558.0, "uptime_ms": 123456}
```

A value that is not available is sent as `null` (for example `"altitude": null` when the BMP280 is not found).

## Requirements

- Python 3 with the packages in `requirements.txt` (PyQt5, pyqtgraph, NumPy, requests). `pygame` is optional, only for audible alarms.
- Arduino IDE (or arduino-cli) with ESP32 board support and the *Adafruit BMP280* library.
- An ESP32 with the sensors and a WiFi network shared with your computer.

## Installation

```bash
pip install -r requirements.txt
```

**Firmware**

1. In `firmware/esp32_weather_station/`, copy `secrets.example.h` to `secrets.h` and write your WiFi name and password. `secrets.h` is ignored by Git, so your credentials are not committed.
2. Open `esp32_weather_station.ino`, select your ESP32 board and upload it.
3. Open the serial monitor at 115200 baud and note the IP address it prints.
4. Set that address in `config.py` (`ESP32_IP`).

## Usage

```bash
python weather_station_gui.py
```

To check the connection first (the address and port come from `config.py`, or pass `--ip` and `--port`):

```bash
python diagnostics/check_connection.py
```

## Configuration

Everything is in `config.py`:

| Setting | Meaning |
|---|---|
| `ESP32_IP`, `ESP32_PORT` | Address of the ESP32 |
| `CONNECTION_TIMEOUT`, `REQUEST_INTERVAL` | HTTP timeout and polling interval |
| `FAILURES_BEFORE_DISCONNECT` | Consecutive failed requests before reporting a disconnection |
| `SENSORS` | Names, units, colors and alarm thresholds of each sensor |
| `ALARM_SOUND_FILE` | Optional `.wav` played while an alarm is active |
| `GRAPH_*`, `ZOOM_LEVELS`, `STATS_*` | Graph and statistics settings |

Default alarm thresholds: light below 10 %, temperature below 15 °C or above 45 °C, wind above 90 km/h, altitude above 2800 m. The wind threshold must stay at or below 100 km/h, the maximum the firmware can report.

**About the wind threshold:** the default is 90 km/h (`alarm_threshold_high` of `wind_speed` in `config.py`). It is an adjustable default, not a measured value. The firmware calibration table ends at 100 km/h, so the output saturates there and a threshold above 100 would never trigger. Change it to suit your site.

## Alarms

An alarm is active while the latest valid reading is outside its thresholds. With no data there is no threshold alarm: the card shows **No data** instead. For audible alarms, install `pygame` and put your own sound in `assets/alarm.wav` (the repository does not include one).

## Testing without hardware

The tests need neither the ESP32 nor a display:

```bash
python -m unittest discover -s tests -v
```

- A **fake ESP32** (a small HTTP server on localhost) exercises the real polling thread: connection, failures, timeouts, invalid responses.
- The **application** runs headless (Qt offscreen) and is checked end to end against the fake ESP32.
- The **real firmware** is compiled for the PC (`g++` required) against small stubs of the Arduino/ESP32 APIs, and its JSON, calibration, filters and reconnection logic are checked.
- Repository checks look for leftover Spanish text, personal data and credentials.

The tests cover the software; the sensors, WiFi range and wiring are exercised with the physical station.

## Exported data

CSV (one row per sample, empty cells for invalid readings) and JSON (readings with timestamps, `null` for invalid ones, plus statistics). Files go to `exports/` by default.

## Troubleshooting

- **The window opens but no data arrives:** check that the ESP32 is on and that `ESP32_IP` matches the address in the serial monitor, then run `python diagnostics/check_connection.py`.
- **"Cannot reach" in the status area:** the ESP32 is off, on another network, or has a different IP.
- **A sensor shows "No data":** the ESP32 reported `null` for it (for example the BMP280 is not connected) or the connection was lost.
- **No sound on alarms:** install `pygame` and add `assets/alarm.wav`.
- **The application fails with a Qt error mentioning PyQt6 or PySide6:** the application forces the PyQt5 binding; make sure PyQt5 is installed.

## Status and notes

- This revision (v2.0) is a maintenance update of the original course project (v1.0, in Spanish): English code and documentation, clearer handling of missing readings, and an automated test suite.
- Pins and sensor calibrations are the ones from the course project. The firmware logic is checked automatically by compiling it for a PC against small Arduino/ESP32 stubs.
- The JSON keys are now in English, so the ESP32 must be re-flashed with the firmware in this repository to work with this version of the application.
- The temperature calibration has two points (18 and 20 °C), so readings far from that interval are an extrapolation.
- Altitude depends on a fixed sea-level pressure and drifts with the weather.
- The ESP32 API has no authentication or encryption and allows any origin (CORS `*`): use it only on a trusted local network.
- The audible alarm needs your own sound file.

## Credits

Academic project developed at Universidad Militar Nueva Granada, course *Sensors and Laboratory*.

- Karol Daniela Mosquera
- David Santiago García Suárez
- Santiago Rubiano Garzón

## License

Released under the MIT License (see [LICENSE](LICENSE)).
