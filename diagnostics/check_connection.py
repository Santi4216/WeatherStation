"""Check the connection with the ESP32 weather station.

Usage:
    python diagnostics/check_connection.py [--ip 192.168.1.50] [--port 80] [--no-ping]

Defaults come from config.py. Exit code: 0 if /data answers with valid readings,
1 otherwise.
"""
import argparse
import os
import platform
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # noqa: E402

from config import ESP32_IP, ESP32_PORT  # noqa: E402
from sensor_data import parse_payload  # noqa: E402


def check_root(base_url: str, timeout: float) -> bool:
    print("\n1. Testing the root page (/)...")
    try:
        response = requests.get(f"{base_url}/", timeout=timeout)
    except requests.exceptions.Timeout:
        print(f"   FAIL: the ESP32 did not answer within {timeout:g} s")
    except requests.exceptions.ConnectionError:
        print("   FAIL: cannot reach the ESP32. Check that it is powered on,")
        print("         connected to your WiFi network and that the IP address is correct.")
    except requests.exceptions.RequestException as exc:
        print(f"   FAIL: {exc}")
    else:
        print(f"   Answer received - status {response.status_code}")
        return response.status_code == 200
    return False


def check_data(base_url: str, timeout: float) -> bool:
    print("\n2. Testing the data endpoint (/data)...")
    try:
        response = requests.get(f"{base_url}/data", timeout=timeout)
        response.raise_for_status()
        readings = parse_payload(response.text)
    except requests.exceptions.Timeout:
        print("   FAIL: timeout")
    except requests.exceptions.HTTPError as exc:
        print(f"   FAIL: HTTP error {exc.response.status_code}")
    except requests.exceptions.RequestException as exc:
        print(f"   FAIL: {exc}")
    except ValueError as exc:
        print(f"   FAIL: {exc}")
    else:
        print("   Valid readings received:")
        for key, value in readings.items():
            print(f"     {key}: {'no data (null)' if value is None else value}")
        return True
    return False


def ping(ip: str) -> bool:
    print("\n3. Checking network connectivity (ping)...")
    flag = '-n' if platform.system().lower() == 'windows' else '-c'
    try:
        result = subprocess.run(['ping', flag, '1', ip], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"   Could not run ping: {exc}")
        return False
    if result.returncode == 0:
        print("   Ping OK - the ESP32 is on the network")
        return True
    print("   Ping failed - the ESP32 does not answer")
    return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the connection with the ESP32.")
    parser.add_argument('--ip', default=ESP32_IP)
    parser.add_argument('--port', type=int, default=ESP32_PORT)
    parser.add_argument('--timeout', type=float, default=5.0)
    parser.add_argument('--no-ping', action='store_true')
    args = parser.parse_args(argv)

    base_url = f"http://{args.ip}:{args.port}"
    print("=" * 60)
    print("ESP32 CONNECTION CHECK")
    print("=" * 60)
    print(f"Target: {base_url}")

    check_root(base_url, args.timeout)
    data_ok = check_data(base_url, args.timeout)
    if not args.no_ping:
        ping(args.ip)

    if not data_ok:
        print("\nIf there are errors:")
        print("1. Open the Arduino IDE serial monitor (115200 baud).")
        print("2. Look for the line 'IP: 192.168.X.XXX'.")
        print("3. Put that address in config.py (ESP32_IP) or pass it with --ip.")
        print("4. Make sure your PC is on the same WiFi network as the ESP32.")
    return 0 if data_ok else 1


if __name__ == '__main__':
    sys.exit(main())
