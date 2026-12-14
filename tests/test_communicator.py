import time
import unittest

import support  # noqa: F401

import requests
from fake_esp32 import FakeESP32
from sensor_data import ESP32Communicator

_APP = support.get_app()


def run_communicator(ip, port, seconds, stop_when=None, **kwargs):
    """Run the polling thread for a while and collect what it emits.

    If ``stop_when(data, status)`` is given, stop as soon as it returns True
    (``seconds`` then acts as the maximum wait).
    """
    comm = ESP32Communicator(ip, port, request_interval_ms=20, timeout_s=0.5, **kwargs)
    data, status = [], []
    comm.data_received.connect(data.append)
    comm.connection_status.connect(lambda ok, msg: status.append((ok, msg)))
    comm.start()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        _APP.processEvents()
        if stop_when is not None and stop_when(data, status):
            break
        time.sleep(0.01)
    comm.stop()
    _APP.processEvents()
    return data, status


class CommunicatorTests(unittest.TestCase):
    def test_connects_and_emits_parsed_readings(self):
        with FakeESP32() as esp:
            data, status = run_communicator('127.0.0.1', esp.port, 0.6)
        self.assertGreater(len(data), 3)
        self.assertEqual(data[0]['temperature'], 24.5)
        self.assertEqual([s[0] for s in status], [True])     # reported exactly once

    def test_null_altitude_is_emitted_as_none(self):
        with FakeESP32() as esp:
            esp.readings['altitude'] = None
            data, _ = run_communicator('127.0.0.1', esp.port, 0.4)
        self.assertIsNone(data[0]['altitude'])

    def test_unreachable_esp32_reports_a_failure_even_if_never_connected(self):
        # Regression: nothing was reported when the first connection failed.
        # Nothing listens on port 1. Windows can take ~2 s to refuse each
        # connection, so wait for the report instead of using a fixed window.
        data, status = run_communicator('127.0.0.1', 1, 20.0,
                                        stop_when=lambda d, s: len(s) > 0)
        self.assertEqual(data, [])
        self.assertEqual(len(status), 1)
        self.assertFalse(status[0][0])
        self.assertTrue(status[0][1].startswith(('Cannot reach', 'Connection timeout')), status[0][1])

    def test_isolated_http_errors_do_not_cause_false_disconnections(self):
        # Regression: errors accumulated for the whole session and flapped the status.
        with FakeESP32() as esp:
            esp.fail_every = 5
            data, status = run_communicator('127.0.0.1', esp.port, 1.5)
        self.assertGreater(esp.request_count, 20)
        self.assertEqual([s[0] for s in status], [True])

    def test_reports_disconnection_and_then_recovery(self):
        with FakeESP32() as esp:
            comm = ESP32Communicator('127.0.0.1', esp.port, request_interval_ms=20, timeout_s=0.5)
            status = []
            comm.connection_status.connect(lambda ok, msg: status.append((ok, msg)))
            comm.start()
            end = time.monotonic() + 0.4
            while time.monotonic() < end:
                _APP.processEvents(); time.sleep(0.01)
            esp.status = 503
            end = time.monotonic() + 0.6
            while time.monotonic() < end:
                _APP.processEvents(); time.sleep(0.01)
            esp.status = 200
            end = time.monotonic() + 0.6
            while time.monotonic() < end:
                _APP.processEvents(); time.sleep(0.01)
            comm.stop()
            _APP.processEvents()
        self.assertEqual([s[0] for s in status], [True, False, True])
        self.assertIn('503', status[1][1])

    def test_invalid_response_body_is_a_failure_not_a_crash(self):
        with FakeESP32() as esp:
            esp.raw_body = '<html>captive portal</html>'
            data, status = run_communicator('127.0.0.1', esp.port, 0.8)
        self.assertEqual(data, [])
        self.assertEqual(len(status), 1)
        self.assertFalse(status[0][0])
        self.assertIn('Invalid response', status[0][1])

    def test_timeout_is_a_failure(self):
        with FakeESP32() as esp:
            esp.delay_s = 2.0
            data, status = run_communicator('127.0.0.1', esp.port, 2.5)
        self.assertEqual(data, [])
        self.assertFalse(status[0][0])
        self.assertIn('timeout', status[0][1].lower())

    def test_fetch_once_raises_on_http_error(self):
        with FakeESP32() as esp:
            esp.status = 500
            comm = ESP32Communicator('127.0.0.1', esp.port, timeout_s=0.5)
            with self.assertRaises(requests.exceptions.HTTPError):
                comm.fetch_once()


if __name__ == '__main__':
    unittest.main()
