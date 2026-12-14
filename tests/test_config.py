import unittest

import support  # noqa: F401  (must be imported first)

import config


class ConfigTests(unittest.TestCase):
    def test_every_sensor_has_the_required_fields(self):
        for key, sensor in config.SENSORS.items():
            for field in ('name', 'icon', 'unit', 'color', 'graph_color', 'min', 'max'):
                self.assertIn(field, sensor, f"{key} is missing {field}")

    def test_json_keys_are_the_english_ones_published_by_the_firmware(self):
        self.assertEqual(set(config.SENSORS), {'light', 'temperature', 'wind_speed', 'altitude'})

    def test_alarm_thresholds_are_inside_the_sensor_range_and_ordered(self):
        for key, sensor in config.SENSORS.items():
            low = sensor.get('alarm_threshold_low')
            high = sensor.get('alarm_threshold_high')
            if low is not None:
                self.assertGreaterEqual(low, sensor['min'], key)
            if high is not None:
                self.assertLessEqual(high, sensor['max'], key)
            if low is not None and high is not None:
                self.assertLess(low, high, key)

    def test_wind_alarm_is_reachable_with_the_firmware_calibration_table(self):
        # The firmware wind table tops out at 100 km/h.
        self.assertLessEqual(config.SENSORS['wind_speed']['alarm_threshold_high'], 100)

    def test_only_implemented_export_formats_are_listed(self):
        self.assertEqual(config.EXPORT_FORMATS, ['CSV', 'JSON'])

    def test_project_info_has_no_student_codes_emails_or_teacher(self):
        text = repr(config.PROJECT_INFO).lower()
        for forbidden in ('codigo', 'código', 'email', '@', 'docente', 'teacher'):
            self.assertNotIn(forbidden, text)


if __name__ == '__main__':
    unittest.main()
