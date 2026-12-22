import os
import subprocess
import time

import requests

from collector import collect

API_BASE = os.getenv("API_BASE", "http://127.0.0.1:8000")
INTERVAL_SECONDS = 10
PATCH_COMMAND = "apt-get update && DEBIAN_FRONTEND=noninteractive apt-get -y upgrade"


def send_report():
    report = collect()
    response = requests.post(f"{API_BASE}/servers", json=report, timeout=5)
    print(f"Sent report for {report['hostname']}: {response.status_code}")
    return report["hostname"]


def run_patch():
    try:
        result = subprocess.run(
            PATCH_COMMAND, shell=True, capture_output=True, text=True, timeout=900
        )
        return result.returncode == 0, result.stdout + result.stderr
    except subprocess.TimeoutExpired:
        return False, "Patch timed out after 15 minutes"


def check_for_job(hostname):
    response = requests.get(f"{API_BASE}/jobs/next", params={"hostname": hostname}, timeout=5)
    job = response.json()["job"]
    if job is None:
        return

    print(f"Got job {job['id']}: patching {hostname}...")
    success, output = run_patch()
    requests.post(
        f"{API_BASE}/jobs/{job['id']}/result",
        json={"success": success, "output": output[-2000:]},
        timeout=5,
    )
    print(f"Job {job['id']} finished: {'success' if success else 'failed'}")


if __name__ == "__main__":
    print(f"PatchPilot agent started. Sending to {API_BASE} every {INTERVAL_SECONDS}s")
    while True:
        try:
            hostname = send_report()
            check_for_job(hostname)
        except requests.exceptions.RequestException as error:
            print(f"Could not reach API: {error}")
        time.sleep(INTERVAL_SECONDS)