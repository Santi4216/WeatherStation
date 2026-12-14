import io
import unittest
from contextlib import redirect_stdout

import support  # noqa: F401

from fake_esp32 import FakeESP32
from diagnostics import check_connection


def run(args):
    out = io.StringIO()
    with redirect_stdout(out):
        code = check_connection.main(args)
    return code, out.getvalue()


class CheckConnectionTests(unittest.TestCase):
    def test_success_against_a_working_esp32(self):
        with FakeESP32() as esp:
            esp.readings['altitude'] = None
            code, text = run(['--ip', '127.0.0.1', '--port', str(esp.port), '--no-ping'])
        self.assertEqual(code, 0)
        self.assertIn('Valid readings received', text)
        self.assertIn('altitude: no data (null)', text)

    def test_failure_when_nothing_is_listening(self):
        code, text = run(['--ip', '127.0.0.1', '--port', '1', '--timeout', '1', '--no-ping'])
        self.assertEqual(code, 1)
        # Linux refuses at once; Windows may time out first.
        self.assertTrue('cannot reach' in text or 'did not answer' in text, text)
        self.assertIn('serial monitor', text)

    def test_failure_on_an_invalid_response(self):
        with FakeESP32() as esp:
            esp.raw_body = 'not json'
            code, text = run(['--ip', '127.0.0.1', '--port', str(esp.port), '--no-ping'])
        self.assertEqual(code, 1)
        self.assertIn('not valid JSON', text)


if __name__ == '__main__':
    unittest.main()
