import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

from mahfal_devops.dashboard import create_dashboard_server, dashboard_snapshot, run_dashboard_task


class DashboardTests(unittest.TestCase):
    def test_dashboard_snapshot_has_expected_sections(self):
        with patch("mahfal_devops.dashboard.system_report", return_value={"Python": "3.x"}), \
             patch("mahfal_devops.dashboard.resource_report", return_value={"CPU usage percent": 5}), \
             patch("mahfal_devops.dashboard.disk_report", return_value={"used_percent": 20}), \
             patch("mahfal_devops.dashboard.security_audit", return_value={"findings": []}):
            result = dashboard_snapshot()
        self.assertIn("generated_at", result)
        self.assertEqual(result["resources"]["CPU usage percent"], 5)
        self.assertEqual(result["disk"]["used_percent"], 20)

    def test_dashboard_serves_html_and_json(self):
        with patch("mahfal_devops.dashboard.dashboard_snapshot", return_value={"ok": True}):
            server = create_dashboard_server(port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                with urlopen(base + "/", timeout=2) as response:
                    self.assertIn("text/html", response.headers["Content-Type"])
                    self.assertIn(b"MAHFAL DevOps", response.read())
                with urlopen(base + "/api/status", timeout=2) as response:
                    self.assertIn("application/json", response.headers["Content-Type"])
                    self.assertEqual(json.loads(response.read()), {"ok": True})
                with self.assertRaises(HTTPError) as error:
                    urlopen(base + "/missing", timeout=2)
                self.assertEqual(error.exception.code, 404)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


    def test_task_runner_executes_allowlisted_system_report(self):
        with patch("mahfal_devops.dashboard.system_report", return_value={"Python": "3.x"}):
            result = run_dashboard_task({"action": "system"})
        self.assertEqual(result, {"Python": "3.x"})

    def test_task_runner_rejects_arbitrary_actions(self):
        with self.assertRaisesRegex(ValueError, "Unsupported task"):
            run_dashboard_task({"action": "shell", "command": "whoami"})

    def test_task_runner_validates_required_vps_fields(self):
        with self.assertRaisesRegex(ValueError, "host is required"):
            run_dashboard_task({"action": "remote-monitor", "username": "deploy"})

    def test_task_api_accepts_allowlisted_task_and_rejects_unknown_action(self):
        with patch("mahfal_devops.dashboard.dashboard_snapshot", return_value={"ok": True}), \
             patch("mahfal_devops.dashboard.system_report", return_value={"Python": "3.x"}):
            server = create_dashboard_server(port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f"http://127.0.0.1:{server.server_port}"
                request = __import__("urllib.request", fromlist=["Request"]).Request(
                    base + "/api/tasks",
                    data=json.dumps({"action": "system"}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(request, timeout=2) as response:
                    data = json.loads(response.read())
                    self.assertTrue(data["ok"])
                    self.assertEqual(data["result"], {"Python": "3.x"})
                bad_request = __import__("urllib.request", fromlist=["Request"]).Request(
                    base + "/api/tasks",
                    data=json.dumps({"action": "shell", "command": "id"}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with self.assertRaises(HTTPError) as error:
                    urlopen(bad_request, timeout=2)
                self.assertEqual(error.exception.code, 400)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


    def test_task_runner_dispatches_dns_scan(self):
        with patch("mahfal_devops.dashboard.dns_scan", return_value={"hostname": "example.com"}) as scan:
            result = run_dashboard_task({"action": "dnsscan", "target": "example.com"})
        self.assertEqual(result["hostname"], "example.com")
        scan.assert_called_once_with("example.com")

    def test_task_runner_validates_port_check(self):
        with self.assertRaisesRegex(ValueError, "TCP port"):
            run_dashboard_task({"action": "port-check", "target": "example.com", "port": 70000})

    def test_task_runner_rejects_unknown_network_action(self):
        with self.assertRaisesRegex(ValueError, "Unsupported task"):
            run_dashboard_task({"action": "subdomain-bruteforce", "target": "example.com"})

    def test_dashboard_rejects_invalid_port(self):
        with self.assertRaises(ValueError):
            create_dashboard_server(port=70000)


if __name__ == "__main__":
    unittest.main()
