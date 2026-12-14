import csv
import json
import math
import os
import tempfile
import unittest

import support  # noqa: F401

import sensor_data
from sensor_data import (ConnectionTracker, SensorDataManager, parse_payload,
                         STATUS_HIGH, STATUS_LOW, STATUS_NO_DATA, STATUS_OK)


class ParsePayloadTests(unittest.TestCase):
    def test_valid_payload(self):
        text = json.dumps({"light": 50, "temperature": 24.5, "wind_speed": 3.0,
                           "altitude": 2558.0, "uptime_ms": 5})
        self.assertEqual(parse_payload(text),
                         {"light": 50.0, "temperature": 24.5, "wind_speed": 3.0, "altitude": 2558.0})

    def test_null_and_missing_values_become_none_not_zero(self):
        readings = parse_payload('{"light": null, "temperature": 20}')
        self.assertIsNone(readings["light"])
        self.assertIsNone(readings["wind_speed"])
        self.assertIsNone(readings["altitude"])
        self.assertEqual(readings["temperature"], 20.0)

    def test_nan_infinity_strings_and_booleans_become_none(self):
        readings = parse_payload('{"light": NaN, "temperature": Infinity, "wind_speed": "3", "altitude": true}')
        self.assertEqual(readings, {"light": None, "temperature": None, "wind_speed": None, "altitude": None})

    def test_keys_that_contain_nan_are_not_corrupted(self):
        # The old implementation replaced the text 'nan' everywhere in the response.
        readings = parse_payload('{"light": 1, "financial_nan_note": 5}')
        self.assertEqual(readings["light"], 1.0)

    def test_invalid_json_raises_value_error(self):
        for text in ('', 'not json', '[1, 2]', '"text"', '{"light": 1'):
            with self.assertRaises(ValueError, msg=text):
                parse_payload(text)


class ConnectionTrackerTests(unittest.TestCase):
    def test_first_success_reports_connected_once(self):
        tracker = ConnectionTracker(3)
        self.assertEqual(tracker.on_success(), (True, None))
        self.assertIsNone(tracker.on_success())

    def test_never_connected_still_reports_failure_after_threshold(self):
        tracker = ConnectionTracker(3)
        self.assertIsNone(tracker.on_failure("x"))
        self.assertIsNone(tracker.on_failure("x"))
        self.assertEqual(tracker.on_failure("unreachable"), (False, "unreachable"))
        self.assertIsNone(tracker.on_failure("unreachable"))   # reported only once

    def test_isolated_errors_never_accumulate(self):
        tracker = ConnectionTracker(3)
        tracker.on_success()
        for _ in range(50):
            self.assertIsNone(tracker.on_failure("blip"))
            self.assertIsNone(tracker.on_failure("blip"))
            self.assertIsNone(tracker.on_success())
        self.assertTrue(tracker.connected)

    def test_recovers_after_a_reported_disconnection(self):
        tracker = ConnectionTracker(2)
        tracker.on_success()
        tracker.on_failure("a")
        self.assertEqual(tracker.on_failure("a"), (False, "a"))
        self.assertEqual(tracker.on_success(), (True, None))
        self.assertIsNone(tracker.on_failure("a"))             # counter restarted


class SensorDataManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = SensorDataManager()

    def test_status_ok_low_high_and_no_data(self):
        self.assertEqual(self.manager.get_sensor_status('temperature'), STATUS_NO_DATA)
        self.manager.add_data('temperature', 25.0, 1)
        self.assertEqual(self.manager.get_sensor_status('temperature'), STATUS_OK)
        self.manager.add_data('temperature', 10.0, 2)
        self.assertEqual(self.manager.get_sensor_status('temperature'), STATUS_LOW)
        self.manager.add_data('temperature', 50.0, 3)
        self.assertEqual(self.manager.get_sensor_status('temperature'), STATUS_HIGH)

    def test_zero_light_raises_the_low_alarm(self):
        # Regression: alarms were skipped for value == 0, i.e. in total darkness.
        self.manager.add_data('light', 0.0, 1)
        self.assertEqual(self.manager.get_sensor_status('light'), STATUS_LOW)
        self.assertTrue(self.manager.is_alarm('light'))

    def test_no_data_raises_no_threshold_alarm(self):
        self.manager.add_data('light', None, 1)
        self.assertEqual(self.manager.get_sensor_status('light'), STATUS_NO_DATA)
        self.assertFalse(self.manager.is_alarm('light'))
        self.assertIsNone(self.manager.get_current_value('light'))

    def test_invalid_numbers_are_stored_as_no_data(self):
        self.manager.add_data('altitude', float('nan'), 1)
        self.manager.add_data('altitude', float('inf'), 2)
        self.assertIsNone(self.manager.get_current_value('altitude'))
        _, values = self.manager.get_plot_data('altitude')
        self.assertTrue(all(math.isnan(v) for v in values))

    def test_statistics_ignore_invalid_readings(self):
        for t, v in enumerate([10.0, None, 20.0, None, 30.0], start=1):
            self.manager.add_data('wind_speed', v, t)
        stats = self.manager.get_stats('wind_speed')
        self.assertEqual((stats['min'], stats['max'], stats['count']), (10.0, 30.0, 3))
        self.assertAlmostEqual(stats['avg'], 20.0)
        self.assertEqual(stats['current'], 30.0)

    def test_statistics_use_only_the_rolling_window(self):
        window = sensor_data.STATS_WINDOW_SECONDS
        self.manager.add_data('wind_speed', 100.0, 0)
        self.manager.add_data('wind_speed', 10.0, window + 5)
        self.manager.add_data('wind_speed', 20.0, window + 6)
        stats = self.manager.get_stats('wind_speed')
        self.assertEqual((stats['min'], stats['max'], stats['count']), (10.0, 20.0, 2))

    def test_statistics_of_an_empty_or_all_invalid_history_are_zero_counts(self):
        self.assertEqual(self.manager.get_stats('light')['count'], 0)
        self.manager.add_data('light', None, 1)
        self.assertEqual(self.manager.get_stats('light')['count'], 0)

    def test_history_is_limited_to_the_configured_maximum(self):
        for i in range(sensor_data.GRAPH_MAX_POINTS + 50):
            self.manager.add_data('light', 50.0, i)
        self.assertEqual(len(self.manager.data['light']), sensor_data.GRAPH_MAX_POINTS)

    def test_unknown_sensor_is_ignored(self):
        self.manager.add_data('humidity', 50.0, 1)
        self.assertNotIn('humidity', self.manager.data)

    def test_clear_data(self):
        self.manager.add_data('light', 50.0, 1)
        self.manager.clear_data()
        self.assertEqual(len(self.manager.data['light']), 0)
        self.assertIsNone(self.manager.get_current_value('light'))

    def _fill(self):
        for t in range(3):
            for key in sensor_data.SENSORS:
                self.manager.add_data(key, None if (key == 'altitude' and t == 1) else float(t + 1), t)

    def test_csv_export_leaves_invalid_cells_empty(self):
        self._fill()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'out.csv')
            self.assertTrue(self.manager.export_data_csv(path))
            with open(path, newline='', encoding='utf-8') as f:
                rows = list(csv.reader(f))
        self.assertEqual(len(rows), 4)                       # header + 3 samples
        self.assertEqual(rows[0][0], 'Time (s)')
        self.assertEqual(rows[2][-1], '')                    # altitude was invalid at t=1
        self.assertEqual(rows[1][-1], '1.00')

    def test_json_export_writes_null_for_invalid_readings(self):
        self._fill()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'out.json')
            self.assertTrue(self.manager.export_data_json(path))
            with open(path, encoding='utf-8') as f:
                text = f.read()
        self.assertNotIn('NaN', text)
        values = json.loads(text)['data']['altitude']['values']
        self.assertEqual([v['value'] for v in values], [1.0, None, 3.0])

    def test_export_without_data_or_to_a_bad_path_returns_false(self):
        self.assertFalse(self.manager.export_data_csv('unused.csv'))
        self._fill()
        bad = os.path.join(tempfile.gettempdir(), 'no_such_folder_xyz', 'out.csv')
        self.assertFalse(self.manager.export_data_csv(bad))
        self.assertFalse(self.manager.export_data_json(bad))


if __name__ == '__main__':
    unittest.main()
