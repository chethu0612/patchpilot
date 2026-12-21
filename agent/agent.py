import time
import requests

from collector import collect

API_URL = "http://127.0.0.1:8000/servers"
INTERVAL_SECONDS = 10


def send_report():
    report = collect()
    response = requests.post(API_URL, json=report, timeout=5)
    print(response.status_code, response.json())


if __name__ == "__main__":
    while True:
        try:
            send_report()
        except requests.exceptions.RequestException as error:
            print("Could not reach API:", error)
        time.sleep(INTERVAL_SECONDS)