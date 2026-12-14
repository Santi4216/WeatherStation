"""
Weather Station Monitoring System - data management and ESP32 communication.

Contents:
    parse_payload        Pure function: JSON text from the ESP32 -> {sensor: value or None}
    ConnectionTracker    Pure state machine deciding when to report (dis)connection
    SensorDataManager    Stores readings, computes statistics, status and exports
    ESP32Communicator    QThread that polls the ESP32 over HTTP

A reading that is missing or invalid is represented by ``None`` (stored as NaN
in the history), never as 0.0, so a sensor failure cannot be mistaken for a
real measurement.
"""

import csv
import json
import math
import time
from collections import deque
from typing import Any, Dict, Optional, Tuple

import numpy as np
import requests
from PyQt5.QtCore import QThread, pyqtSignal

from config import (SENSORS, GRAPH_MAX_POINTS, CONNECTION_TIMEOUT, STATS_WINDOW_SECONDS,
                    REQUEST_INTERVAL, FAILURES_BEFORE_DISCONNECT)

# Sensor status values
STATUS_OK = 'OK'
STATUS_LOW = 'LOW'
STATUS_HIGH = 'HIGH'
STATUS_NO_DATA = 'NO DATA'

EMPTY_STATS = {'min': 0.0, 'max': 0.0, 'avg': 0.0, 'std': 0.0, 'current': 0.0, 'count': 0}


def parse_payload(text: str) -> Dict[str, Optional[float]]:
    """Parse the JSON object sent by the ESP32 at /data.

    Returns one entry per configured sensor. A value that is missing, null,
    NaN, infinite or not a number becomes ``None``.

    Raises:
        ValueError: if the text is not a JSON object.
    """
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"response is not valid JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("response is not a JSON object")

    readings: Dict[str, Optional[float]] = {}
    for sensor_key in SENSORS:
        value = raw.get(sensor_key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            readings[sensor_key] = None
        elif math.isnan(value) or math.isinf(value):
            readings[sensor_key] = None
        else:
            readings[sensor_key] = float(value)
    return readings


class ConnectionTracker:
    """Decide when the connection state changes.

    The state starts as "not connected". The first successful request reports
    a connection. After ``failures_before_disconnect`` consecutive failures a
    disconnection is reported, including when the ESP32 was never reachable.
    Any success resets the failure counter, so isolated errors never accumulate.
    """

    def __init__(self, failures_before_disconnect: int = FAILURES_BEFORE_DISCONNECT) -> None:
        self.failures_before_disconnect = failures_before_disconnect
        self.connected = False
        self._failure_reported = False
        self._consecutive_failures = 0

    def on_success(self) -> Optional[Tuple[bool, None]]:
        """Register a successful request. Returns (True, None) on a state change."""
        self._consecutive_failures = 0
        self._failure_reported = False
        if not self.connected:
            self.connected = True
            return (True, None)
        return None

    def on_failure(self, reason: str) -> Optional[Tuple[bool, str]]:
        """Register a failed request. Returns (False, reason) when it must be reported."""
        self._consecutive_failures += 1
        if self._consecutive_failures < self.failures_before_disconnect:
            return None
        if self._failure_reported:
            return None
        self._failure_reported = True
        self.connected = False
        return (False, reason)


class SensorDataManager:
    """Stores sensor readings and computes status, statistics and exports."""

    def __init__(self) -> None:
        self.data = {key: deque(maxlen=GRAPH_MAX_POINTS) for key in SENSORS}
        self.timestamps = {key: deque(maxlen=GRAPH_MAX_POINTS) for key in SENSORS}
        self.last_values: Dict[str, Optional[float]] = {}
        self.start_time = time.monotonic()

    def add_data(self, sensor_key: str, value: Optional[float],
                 timestamp: Optional[float] = None) -> None:
        """Store one reading. ``None`` records an invalid reading (stored as NaN)."""
        if sensor_key not in self.data:
            return
        if timestamp is None:
            timestamp = time.monotonic() - self.start_time
        number = None if value is None else float(value)
        if number is not None and not math.isfinite(number):
            number = None
        self.data[sensor_key].append(float('nan') if number is None else number)
        self.timestamps[sensor_key].append(float(timestamp))
        self.last_values[sensor_key] = number

    def get_plot_data(self, sensor_key: str) -> Tuple[np.ndarray, np.ndarray]:
        """Return (timestamps, values) arrays; invalid readings are NaN (gaps in the plot)."""
        if sensor_key not in self.data or len(self.data[sensor_key]) == 0:
            return np.array([]), np.array([])
        return (np.array(self.timestamps[sensor_key]), np.array(self.data[sensor_key]))

    def get_current_value(self, sensor_key: str) -> Optional[float]:
        """Latest reading, or None if there is none or the last one was invalid."""
        return self.last_values.get(sensor_key)

    def get_sensor_status(self, sensor_key: str) -> str:
        """Return STATUS_OK, STATUS_LOW, STATUS_HIGH or STATUS_NO_DATA."""
        value = self.last_values.get(sensor_key)
        if value is None:
            return STATUS_NO_DATA
        config = SENSORS[sensor_key]
        if 'alarm_threshold_low' in config and value < config['alarm_threshold_low']:
            return STATUS_LOW
        if 'alarm_threshold_high' in config and value > config['alarm_threshold_high']:
            return STATUS_HIGH
        return STATUS_OK

    def is_alarm(self, sensor_key: str) -> bool:
        """True if the latest valid reading is outside the configured thresholds.

        There is no alarm without data: a missing reading is reported as
        STATUS_NO_DATA instead of raising a threshold alarm.
        """
        return self.get_sensor_status(sensor_key) in (STATUS_LOW, STATUS_HIGH)

    def get_stats(self, sensor_key: str) -> Dict[str, Any]:
        """Statistics over the last STATS_WINDOW_SECONDS, ignoring invalid readings."""
        if sensor_key not in self.data or len(self.data[sensor_key]) == 0:
            return dict(EMPTY_STATS)
        timestamps = np.array(self.timestamps[sensor_key])
        values = np.array(self.data[sensor_key])
        in_window = timestamps >= (timestamps[-1] - STATS_WINDOW_SECONDS)
        window_values = values[in_window]
        window_values = window_values[np.isfinite(window_values)]
        if len(window_values) == 0:
            return dict(EMPTY_STATS)
        return {
            'min': float(np.min(window_values)),
            'max': float(np.max(window_values)),
            'avg': float(np.mean(window_values)),
            'std': float(np.std(window_values)),
            'current': float(window_values[-1]),
            'count': int(len(window_values)),
        }

    def clear_data(self) -> None:
        """Discard all stored readings and restart the time base."""
        for sensor_key in SENSORS:
            self.data[sensor_key].clear()
            self.timestamps[sensor_key].clear()
        self.last_values.clear()
        self.start_time = time.monotonic()

    def export_data_csv(self, filename: str) -> bool:
        """Export the history to CSV. Returns False if there is nothing to export or on error."""
        point_count = max(len(self.data[key]) for key in SENSORS)
        if point_count == 0:
            return False
        try:
            with open(filename, 'w', newline='', encoding='utf-8') as csv_file:
                writer = csv.writer(csv_file)
                writer.writerow(['Time (s)'] + [f"{cfg['name']} ({cfg['unit']})"
                                                for cfg in SENSORS.values()])
                for i in range(point_count):
                    # Every packet stores one entry per sensor, so the indexes line up.
                    timestamp = next((self.timestamps[key][i] for key in SENSORS
                                      if i < len(self.timestamps[key])), None)
                    if timestamp is None:
                        continue
                    row = [f"{timestamp:.2f}"]
                    for key in SENSORS:
                        value = self.data[key][i] if i < len(self.data[key]) else float('nan')
                        row.append('' if math.isnan(value) else f"{value:.2f}")
                    writer.writerow(row)
            return True
        except OSError as exc:
            print(f"CSV export failed: {exc}")
            return False

    def export_data_json(self, filename: str) -> bool:
        """Export the history to JSON. Invalid readings are written as null."""
        try:
            export = {
                'metadata': {
                    'export_time': time.strftime('%Y-%m-%d %H:%M:%S'),
                    'sensors': {key: cfg['name'] for key, cfg in SENSORS.items()},
                },
                'data': {},
            }
            for key, cfg in SENSORS.items():
                values = [{'timestamp': float(t),
                           'value': None if math.isnan(v) else float(v)}
                          for t, v in zip(self.timestamps[key], self.data[key])]
                export['data'][key] = {
                    'name': cfg['name'],
                    'unit': cfg['unit'],
                    'values': values,
                    'statistics': self.get_stats(key),
                }
            with open(filename, 'w', encoding='utf-8') as json_file:
                json.dump(export, json_file, indent=2, ensure_ascii=False)
            return True
        except OSError as exc:
            print(f"JSON export failed: {exc}")
            return False


class ESP32Communicator(QThread):
    """Thread that polls the ESP32 /data endpoint over WiFi (HTTP)."""

    data_received = pyqtSignal(dict)
    connection_status = pyqtSignal(bool, str)

    def __init__(self, ip: str, port: int, request_interval_ms: int = REQUEST_INTERVAL,
                 timeout_s: float = CONNECTION_TIMEOUT) -> None:
        super().__init__()
        self.ip = ip
        self.port = port
        self.request_interval_ms = request_interval_ms
        self.timeout_s = timeout_s
        self.running = False
        self.url = f"http://{self.ip}:{self.port}/data"
        self.tracker = ConnectionTracker()
        self.session = requests.Session()

    def fetch_once(self) -> Dict[str, Optional[float]]:
        """Request /data once and return the parsed readings.

        Raises:
            requests.RequestException: network or HTTP error.
            ValueError: the response body is not a valid payload.
        """
        response = self.session.get(self.url, timeout=self.timeout_s)
        response.raise_for_status()
        return parse_payload(response.text)

    def run(self) -> None:
        """Polling loop: fetch, emit the readings and report connection changes."""
        self.running = True
        while self.running:
            change = None
            try:
                readings = self.fetch_once()
            except requests.exceptions.Timeout:
                change = self.tracker.on_failure("Connection timeout")
            except requests.exceptions.ConnectionError:
                change = self.tracker.on_failure(f"Cannot reach {self.ip}")
            except requests.exceptions.HTTPError as exc:
                change = self.tracker.on_failure(f"HTTP error {exc.response.status_code}")
            except (requests.exceptions.RequestException, ValueError) as exc:
                change = self.tracker.on_failure(f"Invalid response: {exc}")
            else:
                self.data_received.emit(readings)
                change = self.tracker.on_success()
                if change:
                    self.connection_status.emit(True, f"Connected to ESP32 ({self.ip})")
                    change = None
            if change:
                self.connection_status.emit(*change)
            self.msleep(self.request_interval_ms)

    def stop(self) -> None:
        """Stop the polling thread and wait for it to finish."""
        self.running = False
        self.wait()
