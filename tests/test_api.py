from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_report_with_bad_cpu_is_rejected():
    bad_report = {
        "hostname": "test-bad",
        "cpu_percent": "high",
        "memory_percent": 40.2,
        "disk_percent": 55.0,
    }
    response = client.post("/servers", json=bad_report)
    assert response.status_code == 422


def test_report_is_saved_and_listed():
    report = {
        "hostname": "test-server",
        "cpu_percent": 10.0,
        "memory_percent": 20.0,
        "disk_percent": 30.0,
    }
    response = client.post("/servers", json=report)
    assert response.status_code == 200

    hostnames = [s["hostname"] for s in client.get("/servers").json()]
    assert "test-server" in hostnames