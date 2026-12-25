from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import subprocess
import sys
import unittest
from socket import socket

from energyforecast import api, container
from energyforecast.demo import build
from scripts.smoke_container import smoke


class ContainerTests(unittest.TestCase):
    def test_explicit_container_entrypoint(self):
        with patch("energyforecast.container.serve") as serve:
            container.main()
            serve.assert_called_once_with("/opt/energy-demo/runs.db", 8765, bind="0.0.0.0")

    def test_default_cli_bind(self):
        with patch("energyforecast.api.list_runs"), patch("energyforecast.api.ThreadingHTTPServer") as server:
            api.serve("demo.db")
            server.assert_called_once()
            self.assertEqual(server.call_args.args[0], ("127.0.0.1", 8765))
        with patch("energyforecast.api.list_runs"):
            with self.assertRaises(ValueError):
                api.serve("demo.db", bind="remote.example")

    def test_live_demo_smoke(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            build(root)
            with socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            proc = subprocess.Popen([sys.executable, "-m", "energyforecast", "serve",
                                     str(root / "runs.db"), "--port", str(port)],
                                    stdout=subprocess.DEVNULL)
            try:
                smoke(port=port)
            finally:
                proc.terminate()
                proc.wait(timeout=5)
