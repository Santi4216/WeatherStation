"""Render a screenshot of the interface using SIMULATED sensor data (no ESP32 needed).

Usage:
    python diagnostics/render_preview.py [output.png] [--no-icons]

Use --no-icons on a machine without an emoji font (for example a headless
server), where the sensor icons would be drawn as empty boxes.

The data is synthetic (smooth curves with a little noise and one invalid
altitude reading); it only shows the layout of the application.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")

from PyQt5.QtWidgets import QApplication  # noqa: E402

import weather_station_gui as gui  # noqa: E402
from config import SENSORS  # noqa: E402


def render(output_path: str, seconds: int = 55, rate_hz: int = 10, hide_icons: bool = False) -> None:
    app = QApplication.instance() or QApplication([])
    window = gui.MainWindow(start_communication=False)
    window.resize(1600, 950)
    window.show()
    random.seed(7)

    manager = window.data_manager
    for i in range(seconds * rate_hz):
        t = i / rate_hz
        values = {
            'light': 62 + 12 * math.sin(t / 9) + random.uniform(-0.6, 0.6),
            'temperature': 24.5 + 1.2 * math.sin(t / 14) + random.uniform(-0.05, 0.05),
            'wind_speed': max(0.0, 14 + 6 * math.sin(t / 5) + random.uniform(-0.8, 0.8)),
            'altitude': 2558 + random.uniform(-1.0, 1.0),
        }
        for key in SENSORS:
            value = None if (key == 'altitude' and 24 <= t < 26) else values[key]
            manager.add_data(key, value, t)

    window.on_connection_status(True, "Connected to ESP32 (simulated data)")
    window.select_sensor('temperature')
    window.update_graphs()
    window.update_stats()
    window.check_alarms()
    if hide_icons:
        from PyQt5.QtWidgets import QLabel
        for key, card in window.sensor_cards.items():
            for label in card.findChildren(QLabel):
                if label.text() == SENSORS[key]['icon']:
                    label.setText('')
        window.sensor_title.setText(SENSORS['temperature']['name'])
    app.processEvents()
    window.grab().save(output_path)
    window.close()


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    target = args[0] if args else os.path.join('assets', 'interface-preview.png')
    render(target, hide_icons='--no-icons' in sys.argv)
    print(f"Saved {target}")
