import json
import tempfile
import unittest
from unittest.mock import patch, Mock, MagicMock
from pathlib import Path

from mahfal_devops.operations import create_backup, disk_report, _cpu_usage_percent, _parse_proc_meminfo, dns_lookup, dns_scan, traceroute_host, whois_lookup, ping_host, port_check, reverse_dns, docker_report, health_check, run_monitor, security_audit, system_report, verify_backup


class OperationsTests(unittest.TestCase):
    @patch("mahfal_devops.operations.subprocess.run")
    def test_docker_report_summarizes_containers(self, run):
        run.side_effect = [
            Mock(stdout="27.0.3\n"),
            Mock(stdout="web|Up 2 hours|nginx:latest\nworker|Exited (0) 1 hour ago|python:3\n"),
        ]
        report = docker_report()
        self.assertEqual(report["Docker client version"], "27.0.3")
        self.assertEqual(report["Total containers"], 2)
        self.assertEqual(report["Running containers"], 1)
        self.assertEqual(report["Stopped containers"], 1)

    @patch("mahfal_devops.operations.subprocess.run", side_effect=FileNotFoundError)
    def test_docker_report_explains_missing_cli(self, run):
        with self.assertRaisesRegex(ValueError, "Docker CLI was not found"):
            docker_report()


    @patch("mahfal_devops.operations.socket.getaddrinfo")
    def test_dns_lookup_returns_unique_addresses(self, lookup):
        lookup.return_value = [
            (2, 1, 6, "", ("192.0.2.10", 0)),
            (2, 1, 6, "", ("192.0.2.10", 0)),
            (10, 1, 6, "", ("2001:db8::10", 0, 0, 0)),
        ]
        result = dns_lookup("example.com")
        self.assertEqual(result["address_count"], 2)
        self.assertEqual(result["addresses"], ["192.0.2.10", "2001:db8::10"])

    def test_dns_lookup_rejects_url_input(self):
        with self.assertRaises(ValueError):
            dns_lookup("https://example.com")


    @patch("mahfal_devops.operations.shutil.which", return_value="/usr/bin/dig")
    @patch("mahfal_devops.operations.subprocess.run")
    def test_dns_scan_queries_common_records(self, run, which):
        run.return_value = Mock(stdout="example.com. 300 IN A 192.0.2.1\\n", returncode=0)
        result = dns_scan("example.com")
        self.assertEqual(result["hostname"], "example.com")
        self.assertEqual(result["records"]["A"], ["example.com. 300 IN A 192.0.2.1"])
        self.assertEqual(run.call_count, 7)

    @patch("mahfal_devops.operations.shutil.which", return_value=None)
    def test_dns_scan_explains_missing_dig(self, which):
        with self.assertRaisesRegex(ValueError, "dig"):
            dns_scan("example.com")

    @patch("mahfal_devops.operations.shutil.which", return_value="/usr/bin/traceroute")
    @patch("mahfal_devops.operations.subprocess.run")
    def test_traceroute_is_bounded(self, run, which):
        run.return_value = Mock(stdout="1 192.0.2.1\\n", stderr="", returncode=0)
        result = traceroute_host("example.com", max_hops=5, timeout=1)
        self.assertEqual(result["max_hops"], 5)
        self.assertIn("-m", run.call_args.args[0])

    def test_traceroute_rejects_excessive_hops(self):
        with self.assertRaisesRegex(ValueError, "1 and 30"):
            traceroute_host("example.com", max_hops=100)

    @patch("mahfal_devops.operations.shutil.which", return_value="/usr/bin/whois")
    @patch("mahfal_devops.operations.subprocess.run")
    def test_whois_returns_registration_output(self, run, which):
        run.return_value = Mock(stdout="Domain Name: EXAMPLE.COM", stderr="", returncode=0)
        self.assertIn("EXAMPLE.COM", whois_lookup("example.com")["output"])

    @patch("mahfal_devops.operations.shutil.which", return_value="/usr/bin/ping")
    @patch("mahfal_devops.operations.subprocess.run")
    def test_ping_limits_probe_count(self, run, which):
        run.return_value = Mock(stdout="1 packets transmitted", stderr="", returncode=0)
        self.assertTrue(ping_host("example.com", count=1)["reachable"])
        self.assertIn("-c", run.call_args.args[0])

    def test_port_check_validates_single_port(self):
        with self.assertRaisesRegex(ValueError, "between 1 and 65535"):
            port_check("example.com", 70000)

    @patch("mahfal_devops.operations.socket.create_connection")
    def test_port_check_reports_open_port(self, connect):
        connect.return_value.__enter__.return_value = Mock()
        result = port_check("example.com", 443)
        self.assertTrue(result["open"])

    @patch("mahfal_devops.operations.socket.gethostbyaddr", return_value=("host.example", [], ["192.0.2.1"]))
    def test_reverse_dns_lookup(self, lookup):
        result = reverse_dns("192.0.2.1")
        self.assertEqual(result["hostname"], "host.example")

    @patch("mahfal_devops.operations.platform.system", return_value="Darwin")
    def test_security_audit_marks_non_linux_checks_unavailable(self, system):
        report = security_audit()
        self.assertEqual(report["scope"], "Linux-only checks")
        self.assertEqual(report["findings"][0]["status"], "unavailable")

    @patch("mahfal_devops.operations.platform.system", return_value="Linux")
    @patch("mahfal_devops.operations.shutil.which", return_value=None)
    def test_security_audit_handles_missing_linux_tools(self, which, system):
        report = security_audit()
        self.assertIn("summary", report)
        self.assertEqual(report["summary"]["unavailable"], 3)
        self.assertEqual(len(report["findings"]), 3)

    def test_parse_proc_meminfo_uses_memavailable(self):
        parsed = _parse_proc_meminfo("MemTotal: 1000 kB\nMemAvailable: 250 kB\n")
        self.assertEqual(parsed, {"total_bytes": 1024000, "available_bytes": 256000})

    def test_cpu_usage_percent_from_snapshots(self):
        self.assertEqual(_cpu_usage_percent([100, 0, 50, 850, 0], [150, 0, 100, 900, 0]), 50.0)

    @patch("mahfal_devops.operations.shutil.disk_usage")
    def test_disk_report_calculates_capacity_and_status(self, disk_usage):
        disk_usage.return_value = type("Usage", (), {"total": 1000, "used": 850, "free": 150})()
        result = disk_report("/", warning_percent=80, critical_percent=90)
        self.assertEqual(result["used_percent"], 85.0)
        self.assertEqual(result["status"], "warning")
        self.assertFalse(result["healthy"])

    def test_disk_report_rejects_invalid_thresholds(self):
        with self.assertRaisesRegex(ValueError, "Thresholds"):
            disk_report("/", warning_percent=90, critical_percent=80)

    def test_system_report_has_basic_fields(self):
        report = system_report()
        self.assertIn("Operating system", report)
        self.assertIn("Python", report)

    def test_health_rejects_invalid_scheme(self):
        with self.assertRaises(ValueError):
            health_check("ftp://example.com")

    def test_monitor_rejects_empty_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "monitor.json"
            config.write_text(json.dumps({"checks": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                run_monitor(config)

    def test_monitor_rejects_invalid_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            config = Path(temp) / "monitor.json"
            config.write_text(json.dumps({"checks": [{"url": "https://example.com", "timeout": 0}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                run_monitor(config)

    def test_backup_creates_archive_and_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "project"
            source.mkdir()
            (source / "hello.txt").write_text("hello", encoding="utf-8")
            archive, checksum = create_backup(source, root / "backups", checksum=True)
            self.assertTrue(archive.is_file())
            self.assertIsNotNone(checksum)
            self.assertTrue(archive.with_suffix(".tar.gz.sha256").is_file())
            self.assertTrue((source / "hello.txt").is_file())

    def test_backup_rejects_output_inside_source(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "project"
            source.mkdir()
            with self.assertRaises(ValueError):
                create_backup(source, source / "backups")

    def test_verify_backup_checks_archive_and_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "project"
            source.mkdir()
            (source / "hello.txt").write_text("hello", encoding="utf-8")
            archive, _ = create_backup(source, root / "backups", checksum=True)
            result = verify_backup(archive, require_checksum=True)
            self.assertTrue(result["valid"])
            self.assertEqual(result["files_checked"], 1)
            self.assertEqual(result["checksum"], "verified")

    def test_verify_backup_rejects_missing_required_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "project"
            source.mkdir()
            archive, _ = create_backup(source, root / "backups")
            with self.assertRaisesRegex(ValueError, "checksum file is required"):
                verify_backup(archive, require_checksum=True)

    def test_verify_backup_rejects_modified_checksum(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "project"
            source.mkdir()
            archive, _ = create_backup(source, root / "backups", checksum=True)
            archive.with_suffix(".tar.gz.sha256").write_text("bad  archive.tar.gz\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                verify_backup(archive)

    @patch("mahfal_devops.operations.subprocess.run")
    def test_journal_report_returns_recent_entries(self, run):
        from mahfal_devops.operations import journal_report
        run.return_value = Mock(stdout="2026-11-29T00:00:00 host sshd[1]: started\\n")
        result = journal_report(10, unit="ssh.service")
        self.assertEqual(result["returned_lines"], 1)
        self.assertEqual(result["unit"], "ssh.service")
        self.assertIn("ssh.service", run.call_args.args[0])

    def test_journal_report_rejects_invalid_line_count(self):
        from mahfal_devops.operations import journal_report
        with self.assertRaisesRegex(ValueError, "between 1 and 5000"):
            journal_report(0)

    def test_journal_report_rejects_unsafe_unit_filter(self):
        from mahfal_devops.operations import journal_report
        with self.assertRaisesRegex(ValueError, "unit name"):
            journal_report(10, unit="--all")

    @patch("mahfal_devops.operations.subprocess.run")
    def test_compose_report_parses_project_list(self, run):
        from mahfal_devops.operations import compose_report
        run.return_value = Mock(stdout='[{"Name":"demo","Status":"running(1)","ConfigFiles":"compose.yaml"}]')
        report = compose_report()
        self.assertEqual(report["project_count"], 1)
        self.assertEqual(report["projects"][0]["Name"], "demo")
        self.assertEqual(run.call_args.args[0], ["docker", "compose", "ls", "--all", "--format", "json"])

    @patch("mahfal_devops.operations.subprocess.run", side_effect=FileNotFoundError)
    def test_compose_report_explains_missing_docker(self, run):
        from mahfal_devops.operations import compose_report
        with self.assertRaisesRegex(ValueError, "Docker CLI was not found"):
            compose_report()

    @patch("mahfal_devops.operations.subprocess.run")
    def test_compose_report_handles_empty_output(self, run):
        from mahfal_devops.operations import compose_report
        run.return_value = Mock(stdout="")
        report = compose_report()
        self.assertEqual(report["project_count"], 0)



    @patch("mahfal_devops.operations.subprocess.run")
    def test_docker_stats_report_parses_container_metrics(self, run):
        from mahfal_devops.operations import docker_stats_report
        run.return_value = Mock(stdout='{"Name":"web","CPUPerc":"2.50%","MemUsage":"20MiB / 1GiB","MemPerc":"1.95%","NetIO":"1kB / 2kB","BlockIO":"3kB / 4kB","PIDs":"5"}\\n')
        report = docker_stats_report()
        self.assertEqual(report["container_count"], 1)
        self.assertEqual(report["containers"][0]["name"], "web")
        self.assertEqual(report["containers"][0]["cpu_percent"], "2.50%")
        self.assertEqual(run.call_args.args[0][:3], ["docker", "stats", "--no-stream"])

    @patch("mahfal_devops.operations.subprocess.run", side_effect=FileNotFoundError)
    def test_docker_stats_report_explains_missing_cli(self, run):
        from mahfal_devops.operations import docker_stats_report
        with self.assertRaisesRegex(ValueError, "Docker CLI was not found"):
            docker_stats_report()

    @patch("mahfal_devops.operations.subprocess.run")
    def test_docker_stats_report_handles_no_running_containers(self, run):
        from mahfal_devops.operations import docker_stats_report
        run.return_value = Mock(stdout="")
        report = docker_stats_report()
        self.assertEqual(report["container_count"], 0)
        self.assertEqual(report["containers"], [])

    @patch("mahfal_devops.operations.subprocess.run")
    def test_docker_stats_report_rejects_malformed_json(self, run):
        from mahfal_devops.operations import docker_stats_report
        run.return_value = Mock(stdout="not-json\\n")
        with self.assertRaisesRegex(ValueError, "malformed JSON"):
            docker_stats_report()

    def test_deployment_preflight_detects_python_and_docker(self):
        from mahfal_devops.operations import deployment_preflight
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "Dockerfile").write_text("FROM python:3.12", encoding="utf-8")
            (root / "requirements.txt").write_text("flask", encoding="utf-8")
            (root / ".env.example").write_text("API_KEY=replace-me", encoding="utf-8")
            (root / ".gitignore").write_text(".env\\n", encoding="utf-8")
            report = deployment_preflight(root)
            self.assertIn("Python", report["detected_stacks"])
            self.assertIn("Docker / Docker Compose", report["detected_stacks"])
            self.assertEqual(report["summary"]["pass"] >= 1, True)

    def test_deployment_preflight_warns_about_unignored_env(self):
        from mahfal_devops.operations import deployment_preflight
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".env").write_text("DO_NOT_READ=this-is-a-secret", encoding="utf-8")
            report = deployment_preflight(root)
            finding = next(item for item in report["findings"] if item["check"] == "Environment secret protection")
            self.assertEqual(finding["status"], "warning")
            self.assertNotIn("DO_NOT_READ", json.dumps(report))

    def test_deployment_preflight_rejects_missing_directory(self):
        from mahfal_devops.operations import deployment_preflight
        with self.assertRaisesRegex(ValueError, "existing directory"):
            deployment_preflight("/path/that/does/not/exist/mahfal")
if __name__ == "__main__":
    unittest.main()


if __name__ == "__main__":
    unittest.main()



class SshCheckTests(unittest.TestCase):
    @patch("mahfal_devops.operations.subprocess.run")
    def test_ssh_check_uses_strict_batch_mode_and_fixed_read_only_command(self, run):
        from mahfal_devops.operations import ssh_check
        run.return_value = Mock(stdout="Linux vps 6.8.0 x86_64 GNU/Linux\n")
        result = ssh_check("192.0.2.10", "ubuntu", port=2222)
        self.assertTrue(result["connected"])
        self.assertIn("Linux vps", result["remote_system"])
        command = run.call_args.args[0]
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertIn("BatchMode=yes", command)
        self.assertEqual(command[-1], "uname -a")
        self.assertEqual(command[-2], "ubuntu@192.0.2.10")

    @patch("mahfal_devops.operations.subprocess.run", side_effect=FileNotFoundError)
    def test_ssh_check_explains_missing_openssh(self, run):
        from mahfal_devops.operations import ssh_check
        with self.assertRaisesRegex(ValueError, "OpenSSH client was not found"):
            ssh_check("example.com", "ubuntu")

    def test_ssh_check_rejects_unsafe_host_and_user(self):
        from mahfal_devops.operations import ssh_check
        with self.assertRaisesRegex(ValueError, "Host must"):
            ssh_check("-oProxyCommand=bad", "ubuntu")
        with self.assertRaisesRegex(ValueError, "Username"):
            ssh_check("example.com", "bad user")

    def test_ssh_check_rejects_invalid_port_and_timeout(self):
        from mahfal_devops.operations import ssh_check
        with self.assertRaisesRegex(ValueError, "port"):
            ssh_check("example.com", "ubuntu", port=0)
        with self.assertRaisesRegex(ValueError, "timeout"):
            ssh_check("example.com", "ubuntu", timeout=0)



class RemoteMonitorTests(unittest.TestCase):
    @patch("mahfal_devops.operations.subprocess.run")
    def test_remote_monitor_parses_metrics_and_uses_strict_ssh(self, run):
        from mahfal_devops.operations import remote_monitor
        payload = {
            "cpu_percent": 12.5, "cpu_count": 2,
            "memory_total_bytes": 1000, "memory_available_bytes": 250,
            "memory_used_percent": 75.0, "disk_total_bytes": 2000,
            "disk_used_bytes": 1000, "disk_free_bytes": 1000,
            "disk_used_percent": 50.0, "load_average": [0.1, 0.2, 0.3],
            "uptime_seconds": 12345,
        }
        run.return_value = Mock(stdout=json.dumps(payload))
        report = remote_monitor("192.0.2.10", "ubuntu", port=2222)
        self.assertTrue(report["connected"])
        self.assertEqual(report["cpu_percent"], 12.5)
        command = run.call_args.args[0]
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertIn("BatchMode=yes", command)
        self.assertEqual(command[-2], "ubuntu@192.0.2.10")
        self.assertIn("python3 -c", command[-1])
        import base64
        encoded_script = command[-1].split("'")[1]
        compile(base64.b64decode(encoded_script), "<remote-monitor>", "exec")

    @patch("mahfal_devops.operations.subprocess.run")
    def test_remote_monitor_rejects_invalid_json(self, run):
        from mahfal_devops.operations import remote_monitor
        run.return_value = Mock(stdout="not-json")
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            remote_monitor("192.0.2.10", "ubuntu")

    def test_remote_monitor_validates_host_and_port(self):
        from mahfal_devops.operations import remote_monitor
        with self.assertRaisesRegex(ValueError, "Host must"):
            remote_monitor("-bad", "ubuntu")
        with self.assertRaisesRegex(ValueError, "port"):
            remote_monitor("example.com", "ubuntu", port=70000)

    @patch("mahfal_devops.operations.subprocess.run", side_effect=FileNotFoundError)
    def test_remote_monitor_handles_missing_ssh(self, run):
        from mahfal_devops.operations import remote_monitor
        with self.assertRaisesRegex(ValueError, "OpenSSH client was not found"):
            remote_monitor("example.com", "ubuntu")
