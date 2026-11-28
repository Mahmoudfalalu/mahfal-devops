import unittest
from unittest.mock import patch

from mahfal_devops.cli import build_parser, main


class CliDispatchTests(unittest.TestCase):
    def test_resources_command_is_registered(self):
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
