import unittest
from unittest.mock import patch

from mahfal_devops.cli import build_parser, main


class CliDispatchTests(unittest.TestCase):
    def test_dashboard_command_is_registered(self):
        args = build_parser().parse_args(["dashboard", "--port", "9000"])
        self.assertEqual(args.command, "dashboard")
        self.assertEqual(args.host, "127.0.0.1")
        self.assertEqual(args.port, 9000)

    @patch("mahfal_devops.cli.run_dashboard")
    def test_dashboard_command_dispatches(self, run_dashboard):
        self.assertEqual(main(["dashboard", "--port", "9000"]), 0)
        run_dashboard.assert_called_once_with("127.0.0.1", 9000)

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

    @patch("mahfal_devops.cli.disk_report", return_value={"status": "ok", "healthy": True})
    def test_disk_command_dispatches_to_report(self, report):
        self.assertEqual(main(["disk", "--path", "/tmp"]), 0)
        report.assert_called_once_with("/tmp", warning_percent=80.0, critical_percent=90.0)

    def test_logs_command_is_registered(self):
        args = build_parser().parse_args(["logs", "--lines", "25", "--unit", "ssh.service"])
        self.assertEqual(args.command, "logs")
        self.assertEqual(args.lines, 25)
        self.assertEqual(args.unit, "ssh.service")

    @patch("mahfal_devops.cli.journal_report", return_value={"entries": ["sample log"]})
    def test_logs_command_dispatches(self, report):
        self.assertEqual(main(["logs", "--lines", "25", "--unit", "ssh.service"]), 0)
        report.assert_called_once_with(25, unit="ssh.service")

    def test_compose_command_is_registered(self):
        args = build_parser().parse_args(["compose"])
        self.assertEqual(args.command, "compose")

    @patch("mahfal_devops.cli.compose_report", return_value={"project_count": 0, "projects": []})
    def test_compose_command_dispatches(self, report):
        self.assertEqual(main(["compose"]), 0)
        report.assert_called_once_with()



    def test_docker_stats_command_is_registered(self):
        args = build_parser().parse_args(["docker-stats"])
        self.assertEqual(args.command, "docker-stats")

    @patch("mahfal_devops.cli.docker_stats_report", return_value={"container_count": 0, "containers": []})
    def test_docker_stats_command_dispatches(self, report):
        self.assertEqual(main(["docker-stats"]), 0)
        report.assert_called_once_with()

    def test_deploy_check_command_is_registered(self):
        args = build_parser().parse_args(["deploy-check", "./app", "--json"])
        self.assertEqual(args.command, "deploy-check")
        self.assertEqual(args.project, "./app")
        self.assertTrue(args.json_output)

    @patch("mahfal_devops.cli.deployment_preflight", return_value={"project_path": "./app", "detected_stacks": ["Python"], "files_detected": [], "findings": [], "scope": "read-only"})
    def test_deploy_check_command_dispatches_json(self, inspect_project):
        self.assertEqual(main(["deploy-check", "./app", "--json"]), 0)
        inspect_project.assert_called_once_with("./app")
if __name__ == "__main__":
    unittest.main()



class SshCliTests(unittest.TestCase):
    def test_ssh_check_command_is_registered(self):
        args = build_parser().parse_args([
            "ssh-check", "example.com", "--user", "ubuntu",
            "--port", "2222", "--identity", "~/.ssh/id_ed25519",
        ])
        self.assertEqual(args.command, "ssh-check")
        self.assertEqual(args.host, "example.com")
        self.assertEqual(args.user, "ubuntu")
        self.assertEqual(args.port, 2222)

    @patch("mahfal_devops.cli.ssh_check", return_value={"connected": True})
    def test_ssh_check_command_dispatches(self, check):
        self.assertEqual(main([
            "ssh-check", "example.com", "--user", "ubuntu", "--timeout", "5",
        ]), 0)
        check.assert_called_once_with(
            "example.com", "ubuntu", port=22, identity_file=None, timeout=5,
        )



class RemoteMonitorCliTests(unittest.TestCase):
    def test_remote_monitor_command_is_registered(self):
        args = build_parser().parse_args([
            "remote-monitor", "192.0.2.10", "--user", "ubuntu", "--json",
        ])
        self.assertEqual(args.command, "remote-monitor")
        self.assertEqual(args.host, "192.0.2.10")
        self.assertTrue(args.json_output)

    @patch("mahfal_devops.cli.remote_monitor", return_value={"host": "192.0.2.10", "cpu_percent": 10})
    def test_remote_monitor_command_dispatches_json(self, monitor):
        with patch("builtins.print") as output:
            self.assertEqual(main([
                "remote-monitor", "192.0.2.10", "--user", "ubuntu", "--json",
            ]), 0)
        monitor.assert_called_once_with(
            "192.0.2.10", "ubuntu", port=22, identity_file=None, timeout=10,
        )
        output.assert_called_once()



class VersionFlagTests(unittest.TestCase):
    def test_version_flag_prints_package_version(self):
        from mahfal_devops import __version__
        with self.assertRaises(SystemExit) as raised:
            build_parser().parse_args(["--version"])
        self.assertEqual(raised.exception.code, 0)

    def test_version_flag_output(self):
        from mahfal_devops import __version__
        with patch("sys.stdout") as output:
            with self.assertRaises(SystemExit):
                build_parser().parse_args(["--version"])
        output.write.assert_called_once_with(f"mahfal {__version__}\\n")


class NetworkDiagnosticsCliTests(unittest.TestCase):
    def test_network_commands_are_registered(self):
        cases = [
            (["dnsscan", "example.com"], "dnsscan"),
            (["traceroute", "example.com", "--max-hops", "8"], "traceroute"),
            (["whois", "example.com"], "whois"),
            (["ping", "example.com", "--count", "2"], "ping"),
            (["port-check", "example.com", "443"], "port-check"),
            (["reverse-dns", "192.0.2.1"], "reverse-dns"),
        ]
        for argv, expected in cases:
            with self.subTest(command=expected):
                self.assertEqual(build_parser().parse_args(argv).command, expected)

    @patch("mahfal_devops.cli.dns_scan", return_value={"hostname": "example.com"})
    def test_dnsscan_dispatches(self, scan):
        self.assertEqual(main(["dnsscan", "example.com"]), 0)
        scan.assert_called_once_with("example.com")

    @patch("mahfal_devops.cli.traceroute_host", return_value={"destination": "example.com"})
    def test_traceroute_dispatches(self, trace):
        self.assertEqual(main(["traceroute", "example.com", "--max-hops", "8"]), 0)
        trace.assert_called_once_with("example.com", max_hops=8, timeout=2)

    @patch("mahfal_devops.cli.whois_lookup", return_value={"query": "example.com"})
    def test_whois_dispatches(self, whois):
        self.assertEqual(main(["whois", "example.com"]), 0)
        whois.assert_called_once_with("example.com")

    @patch("mahfal_devops.cli.ping_host", return_value={"reachable": True})
    def test_ping_dispatches(self, ping):
        with patch("builtins.print"):
            self.assertEqual(main(["ping", "example.com", "--count", "2"]), 0)
        ping.assert_called_once_with("example.com", count=2, timeout=2)

    @patch("mahfal_devops.cli.port_check", return_value={"open": True})
    def test_port_check_dispatches(self, check):
        with patch("builtins.print"):
            self.assertEqual(main(["port-check", "example.com", "443"]), 0)
        check.assert_called_once_with("example.com", 443, timeout=3.0)

    @patch("mahfal_devops.cli.reverse_dns", return_value={"hostname": "host.example"})
    def test_reverse_dns_dispatches(self, lookup):
        self.assertEqual(main(["reverse-dns", "192.0.2.1"]), 0)
        lookup.assert_called_once_with("192.0.2.1")
