"""Verify the public dashboard/API contract against a running local demo."""
from http.client import HTTPConnection
import json
from time import monotonic, sleep


def request(method, path, host=None, port=8765):
    conn = HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request(method, path, headers={"Host": host} if host else {})
        response = conn.getresponse()
        return response.status, response.read()
    finally:
        conn.close()


def smoke(port=8765):
    deadline = monotonic() + 45
    while True:
        try:
            status, body = request("GET", "/api/health", port=port)
            if status == 200 and json.loads(body)["status"] == "ok":
                break
        except (OSError, ValueError, KeyError):
            pass
        if monotonic() >= deadline:
            raise RuntimeError("Demo did not become healthy")
        sleep(.25)
    def get(path, expected=200):
        status, body = request("GET", path, port=port)
        assert status == expected, (path, status, body[:100])
        return body
    assert b"EnergyForecast" in get("/")
    assert get("/dashboard.js")
    assert get("/dashboard.css")
    runs = json.loads(get("/api/runs"))["runs"]
    assert len(runs) == 2
    assert {r["kind"] for r in runs} == {"backtest", "interval"}
    for run in runs:
        path = "/api/runs/" + run["id"]
        summary = json.loads(get(path))
        assert summary["synthetic_only"] is True
        series = json.loads(get(path + "/series?limit=3"))
        assert len(series["records"]) == 3 and series["total"] == 720
        assert all(r["origin_utc"] < r["timestamp_utc"] for r in series["records"])
    assert request("POST", "/api/runs", port=port)[0] == 405
    assert request("GET", "/api/runs", host="example.invalid", port=port)[0] == 403
    assert json.loads(get("/api/runs"))["runs"] == runs
    print("Smoke passed: health, dashboard assets, two verified runs, bounded evidence, read-only and Host checks")


if __name__ == "__main__":
    smoke()
