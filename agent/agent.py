import os
import time

import requests

from collector import collect

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")
INTERVAL_SECONDS = 10


def send_report():
    report = collect()
    response = requests.post(f"{API_BASE}/servers", json=report, timeout=5)
    print(f"Sent report for {report['hostname']}: {response.status_code}")


if __name__ == "__main__":
    print(f"PatchPilot agent started. Sending to {API_BASE} every {INTERVAL_SECONDS}s")
    while True:
        try:
            send_report()
        except requests.exceptions.RequestException as error:
            print(f"Could not reach API: {error}")
        time.sleep(INTERVAL_SECONDS)