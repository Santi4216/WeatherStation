# Changelog

## v2.0 - Portfolio revision

Maintenance revision of the course project. Software checked with an automated test suite (fake ESP32 and firmware compiled for a PC). The ESP32 must be re-flashed because the JSON keys changed.

### Why
The project was an academic deliverable that worked on the course station. This revision translates the code, interface and documentation to English and makes a few edge cases more robust.

### Improved
- **Connection failures were not reported at start-up.** With the ESP32 off, the interface never showed "cannot connect".
- **False disconnections.** Isolated request errors accumulated for the whole session and made the status flap between connected and error even when most requests succeeded. The failure counter now resets on every success.
- **The low-light alarm never fired in total darkness.** Alarms were skipped when the value was 0. The card status and the alarm now use the same single rule.
- **The wind alarm could never trigger.** Its threshold was 120 km/h, but the firmware calibration table tops out at 100 km/h. The default is now 90 km/h.
- **A failed reading was shown as a real 0.0.** The firmware reported altitude 0 when the BMP280 was missing, and the application replaced invalid values with 0. Invalid readings are now `null` in the JSON, `None` in the application and "No data" on screen, with no threshold alarm.
- The JSON parser replaced the text `nan` inside the whole response, which could corrupt other text. It now parses real JSON.
- Stale values stayed on screen after the connection was lost. All sensors now show "No data".
- The Y axis ignored readings equal to 0. It now ranges over all valid readings.
- The statistics title labels were black on a black background in the dark theme.
- The theme code found widgets by their Spanish text or by a magic height, so part of it never ran. It now uses direct references.
- The exported file had no extension if the user did not type one.
- The statistics were recomputed from the whole history on every sample; they are now computed on demand.
- A forced PyQt5 binding for pyqtgraph, so the application does not fail when PyQt6 or PySide6 are installed.
- `test_conexion.py` had its own hard-coded IP address; it is now `diagnostics/check_connection.py` and reads `config.py`.
- The Pt100 pin is now documented consistently as GPIO 33 (firmware header, code and README).
- `firmware/bmp280_check` added the known altitude twice to its result. It now prints the sea-level pressure to use as a reference.
- The per-request serial message of the firmware flooded the serial port at 10 Hz.

### Changed
- All code, comments, interface text, serial messages, HTML page and documentation are in English.
- The JSON keys are now English: `light`, `temperature`, `wind_speed`, `altitude`, `uptime_ms` (before they were Spanish names). The application and firmware must be updated together.
- Files renamed: `interfazestm.py` → `weather_station_gui.py`, `esp32_estacion_meteorologica/` → `firmware/esp32_weather_station/`.
- WiFi credentials moved to an ignored `secrets.h` file (template: `secrets.example.h`).
- Timers use a monotonic clock.
- The license names the author and contributors.
- The interface no longer shows the teacher's name or placeholder fields.

### Added
- Test suite that runs without hardware (fake ESP32, headless interface, firmware compiled for a PC).
- `requirements.txt`, `CHANGELOG.md`.
- `diagnostics/render_preview.py` to render a screenshot with simulated data.
- Interface preview rendered with simulated data (the previous screenshot showed the Spanish interface with no data).

### Removed
- Dead code: an unused moving average in the firmware, commented-out MAX31865 code, an unused XLSX export option and unused settings.
- Student codes, institutional email addresses and WiFi credentials from the repository. The Git history was rewritten (squashed) to remove them.

### Unchanged on purpose
- Pins, calibration values (Pt100, anemometer table, sea-level pressure), alarm thresholds other than the wind one, and the layout of the interface.

## v1.0 - Original course project

Academic deliverable of the *Sensors and Laboratory* course, developed and demonstrated during the semester at Universidad Militar Nueva Granada, in Spanish. Developed by a team of three.
