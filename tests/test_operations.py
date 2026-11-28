import json
import tempfile
import unittest
from pathlib import Path

from mahfal_devops.operations import create_backup, health_check, run_monitor, system_report


class OperationsTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
