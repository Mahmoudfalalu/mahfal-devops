import unittest
from unittest.mock import Mock, patch

from mahfal_devops.tls import tls_check


class TLSCheckTests(unittest.TestCase):
    @patch("mahfal_devops.tls.socket.create_connection")
    @patch("mahfal_devops.tls.ssl.create_default_context")
    def test_tls_check_reports_certificate_details(self, create_context, create_connection):
        raw_socket = Mock()
        raw_socket.__enter__ = Mock(return_value=raw_socket)
        raw_socket.__exit__ = Mock(return_value=False)
        create_connection.return_value = raw_socket

        tls_socket = Mock()
        tls_socket.__enter__ = Mock(return_value=tls_socket)
        tls_socket.__exit__ = Mock(return_value=False)
        tls_socket.getpeercert.return_value = {
            "notAfter": "Dec 31 23:59:59 2030 GMT",
            "subject": ((("commonName", "example.com"),),),
            "issuer": ((("organizationName", "Example CA"),),),
        }
        tls_socket.version.return_value = "TLSv1.3"
        create_context.return_value.wrap_socket.return_value = tls_socket

        result = tls_check("example.com", warning_days=30)

        self.assertEqual(result["hostname"], "example.com")
        self.assertEqual(result["TLS version"], "TLSv1.3")
        self.assertEqual(result["subject"], "commonName=example.com")
        self.assertTrue(result["healthy"])
        create_connection.assert_called_once()

    def test_tls_check_rejects_url_instead_of_hostname(self):
        with self.assertRaisesRegex(ValueError, "hostname only"):
            tls_check("https://example.com")

    def test_tls_check_rejects_invalid_port(self):
        with self.assertRaisesRegex(ValueError, "Port"):
            tls_check("example.com", port=70000)

    def test_tls_check_rejects_negative_warning_days(self):
        with self.assertRaisesRegex(ValueError, "Warning days"):
            tls_check("example.com", warning_days=-1)


if __name__ == "__main__":
    unittest.main()
