"""Loopback-only analytics API with read-only, bounded SQLite queries."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit

from energyforecast.dataset import canonical
from energyforecast.store import get_run, list_runs


def _integer(query, key, default, maximum):
    values = query.get(key, [str(default)])
    if len(values) != 1 or not values[0].isascii() or not values[0].isdigit() or len(values[0]) > 6:
        raise ValueError("Invalid pagination parameter")
    result = int(values[0])
    if not (1 if key == "limit" else 0) <= result <= maximum:
        raise ValueError("Pagination out of range")
    return result


def route(database, target):
    url = urlsplit(target)
    if url.scheme or url.netloc or url.fragment:
        return 400, {"error": "Invalid request target"}
    params = parse_qs(url.query, keep_blank_values=True, max_num_fields=4)
    if url.path == "/api/health":
        list_runs(database, 1)
        return 200, {"status": "ok", "schema_version": 1}
    if url.path == "/api/runs":
        if set(params) - {"limit", "offset"}:
            raise ValueError("Unknown query parameter")
        return 200, {"runs": list_runs(database, _integer(params, "limit", 50, 100),
                                       _integer(params, "offset", 0, 100000))}
    parts = url.path.split("/")
    if len(parts) not in (4, 5) or parts[:3] != ["", "api", "runs"]:
        return 404, {"error": "Not found"}
    run = get_run(database, parts[3])
    if run is None:
        return 404, {"error": "Run not found"}
    report = run["report"]
    meta = {key: report[key] for key in ("energy_unit", "horizon_hours", "dataset_sha256", "provenance", "synthetic_only")}
    if len(parts) == 4:
        summary = ({"methods": {name: result["overall"] for name, result in report["methods"].items()},
                    "rank_by_mae": report["rank_by_mae"]}
                   if run["kind"] == "backtest" else
                   {"overall": report["overall"], "nominal_coverage_percent": report["nominal_coverage_percent"]})
        return 200, {"id": run["id"], "kind": run["kind"], **meta, **summary}
    if parts[4] != "series":
        return 404, {"error": "Not found"}
    if set(params) - {"method", "limit", "offset"}:
        raise ValueError("Unknown query parameter")
    if run["kind"] == "backtest":
        methods = params.get("method", [report["rank_by_mae"][0]])
        if len(methods) != 1 or methods[0] not in report["methods"]:
            raise ValueError("Unknown method")
        series = report["methods"][methods[0]]["predictions"]
        method = methods[0]
    else:
        if "method" in params:
            raise ValueError("Interval run has a fixed method")
        series, method = report["test_records"], report["method"]
    limit = _integer(params, "limit", 100, 100)
    offset = _integer(params, "offset", 0, 100000)
    return 200, {"method": method, "total": len(series), "offset": offset,
                 "records": series[offset:offset+limit], **meta}


ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
          "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8")}


def handler_for(database):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, value):
            body = canonical(value)
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            port = self.server.server_port
            if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
                self.respond(403, {"error": "Loopback Host required"})
                return
            if self.path in ASSETS:
                name, content_type = ASSETS[self.path]
                data = (Path(__file__).parent / "web" / name).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
                return
            try:
                status, value = route(database, self.path)
            except (ValueError, OverflowError):
                status, value = 400, {"error": "Invalid request or experiment"}
            except (OSError, sqlite3.Error, KeyError, TypeError):
                status, value = 503, {"error": "Experiment database unavailable"}
            self.respond(status, value)

        def do_POST(self):
            self.respond(405, {"error": "Read-only API"})

        do_PUT = do_PATCH = do_DELETE = do_POST

        def log_message(self, format, *args):
            pass
    return Handler


def serve(database, port=8765, *, bind="127.0.0.1"):
    list_runs(database, 1)
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Choose a port from 1024 to 65535")
    if bind not in ("127.0.0.1", "0.0.0.0"):
        raise ValueError("Unsupported bind address")
    with ThreadingHTTPServer((bind, port), handler_for(database)) as server:
        print(f"Analytics API: http://127.0.0.1:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
