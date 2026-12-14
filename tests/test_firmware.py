"""Compile the real ESP32 sketch for the PC against stubs of the Arduino/ESP32 APIs and run it.

This checks the firmware logic and the JSON it publishes. It does NOT test the
real board, the ADC, the sensors or WiFi.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import support  # noqa: F401

from sensor_data import parse_payload

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKETCH_DIR = os.path.join(ROOT, 'firmware', 'esp32_weather_station')
STUBS = os.path.join(HERE, 'firmware_stubs')
COMPILER = shutil.which('g++')


def strict_json(text):
    """json.loads that rejects NaN / Infinity, which are not valid JSON."""
    def refuse(token):
        raise ValueError(f"invalid JSON constant {token}")
    return json.loads(text, parse_constant=refuse)


@unittest.skipUnless(COMPILER, 'g++ is not installed')
class FirmwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build_dir = tempfile.mkdtemp()
        cls.binary = os.path.join(cls.build_dir, 'firmware_harness')
        subprocess.run(
            [COMPILER, '-std=c++17', '-Wall', '-Wextra', '-Werror',
             f'-I{STUBS}', f'-I{SKETCH_DIR}', '-DFIRMWARE_INO="esp32_weather_station.ino"',
             os.path.join(STUBS, 'harness.cpp'), '-o', cls.binary],
            check=True, capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.build_dir, ignore_errors=True)

    def run_firmware(self, **env):
        environment = dict(os.environ)
        environment.update({k: str(v) for k, v in env.items()})
        result = subprocess.run([self.binary], env=environment, capture_output=True,
                                text=True, timeout=30, check=True)
        values = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
        values['json'] = strict_json(values['DATA'])
        return values

    def test_publishes_valid_json_with_the_english_keys_the_app_expects(self):
        out = self.run_firmware(ADC_LIGHT=2048)
        self.assertEqual(out['DATA_CODE'], '200')
        self.assertEqual(out['DATA_TYPE'], 'application/json')
        self.assertEqual(out['CORS'], '*')
        self.assertEqual(set(out['json']),
                         {'light', 'temperature', 'wind_speed', 'altitude', 'uptime_ms'})
        readings = parse_payload(out['DATA'])           # the app's own parser accepts it
        self.assertAlmostEqual(readings['light'], 50.0, delta=0.1)
        self.assertAlmostEqual(readings['altitude'], 2558.0, delta=0.1)

    def test_unknown_routes_return_404(self):
        self.assertEqual(self.run_firmware()['NOTFOUND_CODE'], '404')

    def test_missing_barometer_is_published_as_null_never_zero(self):
        out = self.run_firmware(BMP_PRESENT=0, BMP_ALT_PRESENT=0, LOOPS=10)
        self.assertIsNone(out['json']['altitude'])
        self.assertIsNone(parse_payload(out['DATA'])['altitude'])
        self.assertEqual(out['ROOT_HAS_NO_DATA'], '1')
        self.assertEqual(out['SERIAL_HAS_NODATA'], '1')

    def test_barometer_found_at_the_alternative_i2c_address(self):
        out = self.run_firmware(BMP_PRESENT=0, BMP_ALT_PRESENT=1, BMP_ALTITUDE=2600)
        self.assertAlmostEqual(out['json']['altitude'], 2600.0, delta=0.1)

    def test_invalid_barometer_reading_is_null(self):
        out = self.run_firmware(BMP_ALTITUDE='nan')
        self.assertIsNone(out['json']['altitude'])

    def test_altitude_is_limited_to_0_3000_m(self):
        self.assertEqual(self.run_firmware(BMP_ALTITUDE=5000)['json']['altitude'], 3000.0)
        self.assertEqual(self.run_firmware(BMP_ALTITUDE=-40)['json']['altitude'], 0.0)

    def test_light_scale(self):
        self.assertEqual(self.run_firmware(ADC_LIGHT=0)['json']['light'], 0.0)
        self.assertEqual(self.run_firmware(ADC_LIGHT=4095)['json']['light'], 100.0)

    def test_wind_speed_follows_the_calibration_table(self):
        # 357 mV -> 30 km/h, 612 mV is between 60 km/h (610 mV) and 65 km/h (669 mV)
        adc = lambda mv: round(mv / 3300.0 * 4095)
        self.assertAlmostEqual(self.run_firmware(ADC_WIND=adc(357))['json']['wind_speed'], 30.0, delta=0.5)
        self.assertAlmostEqual(self.run_firmware(ADC_WIND=adc(640))['json']['wind_speed'], 62.5, delta=1.0)
        self.assertEqual(self.run_firmware(ADC_WIND=0)['json']['wind_speed'], 0.0)
        self.assertEqual(self.run_firmware(ADC_WIND=4095)['json']['wind_speed'], 100.0)

    def test_temperature_filter_converges_and_is_limited_to_10_50_c(self):
        # ADC 1000 -> 0.806 V -> raw 36.6 C. The Kalman filter starts at 20 C and converges slowly.
        early = self.run_firmware(ADC_PT100=1000, LOOPS=5)['json']['temperature']
        late = self.run_firmware(ADC_PT100=1000, LOOPS=900)['json']['temperature']
        self.assertLess(early, 33.0)
        self.assertAlmostEqual(late, 36.6, delta=0.3)
        self.assertEqual(self.run_firmware(ADC_PT100=4095, LOOPS=2000)['json']['temperature'], 50.0)

    def test_wifi_reconnection_is_throttled_to_one_attempt_every_10_seconds(self):
        out = self.run_firmware(WIFI_OK=0, LOOPS=250)           # 25 s of simulated time
        self.assertEqual(out['WIFI_BEGIN_CALLS'], '3')          # setup + attempts at 10 s and 20 s
        self.assertEqual(self.run_firmware(WIFI_OK=1, LOOPS=250)['WIFI_BEGIN_CALLS'], '1')

    def test_status_page_and_logs_are_in_english(self):
        out = self.run_firmware()
        self.assertEqual(out['ROOT_HAS_SPANISH'], '0')
        self.assertEqual(out['SERIAL_BEGIN_OK'], '1')


class FirmwareSourceTests(unittest.TestCase):
    def test_credentials_come_from_an_uncommitted_secrets_file(self):
        self.assertTrue(os.path.exists(os.path.join(SKETCH_DIR, 'secrets.example.h')))
        self.assertFalse(os.path.exists(os.path.join(SKETCH_DIR, 'secrets.h')))
        with open(os.path.join(ROOT, '.gitignore'), encoding='utf-8') as f:
            self.assertIn('secrets.h', f.read())
        with open(os.path.join(SKETCH_DIR, 'esp32_weather_station.ino'), encoding='utf-8') as f:
            source = f.read()
        self.assertIn('#include "secrets.h"', source)
        self.assertNotRegex(source, r'(?i)const char\* (ssid|password) = "')


if __name__ == '__main__':
    unittest.main()
