from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from energyforecast.api import handler_for, route
from energyforecast.dataset import export_dataset
from energyforecast.store import record


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data, self.db = Path(self.tmp.name)/"data", Path(self.tmp.name)/"db"
        export_dataset(data, 1, 15)
        self.id = record(self.db, data, initial_hours=336, horizon=12, methods=("persistence",))

    def test_routes(self):
        self.assertEqual(route(self.db, "/api/health")[0], 200)
        self.assertEqual(route(self.db, "/api/runs")[1]["runs"][0]["id"], self.id)
        summary = route(self.db, f"/api/runs/{self.id}")[1]
        self.assertIn("persistence", summary["methods"])
        series = route(self.db, f"/api/runs/{self.id}/series?offset=2&limit=4")[1]
        self.assertEqual(len(series["records"]), 4)
        self.assertEqual(series["records"][0]["lead_hours"], 3)
        self.assertEqual(route(self.db, "/api/runs/" + "0"*64)[0], 404)
        with self.assertRaises(ValueError):
            route(self.db, "/api/runs?limit=999")
        with self.assertRaises(ValueError):
            route(self.db, f"/api/runs/{self.id}/series?method=unknown")

    def test_http_read_only_and_host(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.db)) as server:
            thread = Thread(target=server.serve_forever)
            thread.start()
            try:
                conn = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                conn.request("GET", "/api/health")
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["status"], "ok")
                for asset, content_type in (("/", "text/html"), ("/dashboard.css", "text/css"), ("/dashboard.js", "text/javascript")):
                    conn.request("GET", asset)
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200)
                    self.assertIn(content_type, response.getheader("Content-Type"))
                    self.assertIn("default-src 'self'", response.getheader("Content-Security-Policy"))
                    self.assertTrue(response.read())
                conn.request("GET", "/../store.py")
                response = conn.getresponse()
                self.assertEqual(response.status, 404)
                response.read()
                conn.request("POST", "/api/runs")
                response = conn.getresponse()
                self.assertEqual(response.status, 405)
                response.read()
                conn.request("GET", "/api/runs", headers={"Host": "example.invalid"})
                response = conn.getresponse()
                self.assertEqual(response.status, 403)
                response.read()
                conn.close()
            finally:
                server.shutdown()
                thread.join()
