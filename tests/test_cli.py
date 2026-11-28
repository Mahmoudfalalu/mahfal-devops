import unittest
from unittest.mock import patch

from mahfal_devops.cli import build_parser, main


class CliDispatchTests(unittest.TestCase):
    def test_dashboard_command_is_registered(self):\n        args = build_parser().parse_args(["dashboard", "--port", "9000"])\n        self.assertEqual(args.command, "dashboard")\n        self.assertEqual(args.host, "127.0.0.1")\n        self.assertEqual(args.port, 9000)\n\n    @patch("mahfal_devops.cli.run_dashboard")\n    def test_dashboard_command_dispatches(self, run_dashboard):\n        self.assertEqual(main(["dashboard", "--port", "9000"]), 0)\n        run_dashboard.assert_called_once_with("127.0.0.1", 9000)\n\n    def test_resources_command_is_registered(self):
        args = build_parser().parse_args(["resources", "--interval", "0.5"])
        self.assertEqual(args.command, "resources")
        self.assertEqual(args.interval, 0.5)

    @patch("mahfal_devops.cli.resource_report", return_value={"CPU usage percent": 12.5})
    def test_resources_command_dispatches_to_report(self, report):
        self.assertEqual(main(["resources", "--interval", "0.5"]), 0)
        report.assert_called_once_with(0.5)

    def test_disk_command_is_registered(self):
        args = build_parser().parse_args(["disk", "--path", "/tmp"])
        self.assertEqual(args.command, "disk")
        self.assertEqual(args.path, "/tmp")

    @patch(
        "mahfal_devops.cli.disk_report",
        return_value={"status": "ok", "healthy": True},
    )
    def test_disk_command_dispatches_to_report(self, report):
        self.assertEqual(main(["disk", "--path", "/tmp"]), 0)
        report.assert_called_once_with(
            "/tmp", warning_percent=80.0, critical_percent=90.0
        )


if __name__ == "__main__":
    unittest.main()
