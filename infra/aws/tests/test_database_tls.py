"""AWS database preflight checks use synthetic settings and local public CA files only."""
import base64
import importlib.util
from pathlib import Path
import ssl
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode


AWS = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("aws_database_tls_config", AWS / "validate_production_env.py")
config = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config)


class DatabaseTLSValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ca = self.root / "public root CA.pem"
        candidates = (Path("/etc/ssl/certs/ca-certificates.crt"),
                      Path("/etc/pki/tls/certs/ca-bundle.crt"), Path("/etc/ssl/cert.pem"))
        public_ca = next((path for path in candidates if path.is_file()), None)
        if public_ca is None:
            self.skipTest("An installed OS public CA bundle is required; this test never downloads one")
        self.ca.write_bytes(public_ca.read_bytes())

    def url(self, pairs=None, *, hostname="database.example.invalid", scheme="postgresql+psycopg2"):
        if pairs is None:
            pairs = [("sslmode", "verify-full"), ("sslrootcert", str(self.ca))]
        return f"{scheme}://private-user:private-password@{hostname}:5432/autosound?{urlencode(pairs)}"

    def assert_blocked(self, database_url):
        errors = config.validate_database_tls(database_url)
        self.assertTrue(errors)
        rendered = " ".join(errors)
        for private_value in ("private-user", "private-password", "database.example.invalid", str(self.root)):
            self.assertNotIn(private_value, rendered)
        return errors

    def test_explicit_verified_tls_accepts_a_real_local_ca_with_encoded_space(self):
        with patch("socket.create_connection", side_effect=AssertionError("Preflight attempted a network connection")):
            self.assertEqual(config.validate_database_tls(self.url()), [])

    def test_loopback_synthetic_postgresql_settings_do_not_require_tls_or_read_ca(self):
        with patch.object(ssl, "create_default_context", side_effect=AssertionError("Loopback read a CA file")):
            for hostname in ("localhost", "127.0.0.1", "127.0.0.2", "[::1]"):
                for scheme in ("postgresql", "postgresql+psycopg2"):
                    with self.subTest(hostname=hostname, scheme=scheme):
                        self.assertEqual(config.validate_database_tls(self.url([], hostname=hostname, scheme=scheme)), [])

    def test_non_loopback_requires_the_configured_psycopg2_driver(self):
        for scheme in ("postgresql", "postgresql+psycopg", "http", "sqlite"):
            with self.subTest(scheme=scheme):
                self.assert_blocked(self.url(scheme=scheme))

    def test_missing_weak_or_duplicated_sslmode_is_refused(self):
        cases = [[], [("sslmode", "")], [("sslmode", "prefer")], [("sslmode", "require")],
                 [("sslmode", "verify-ca")], [("sslmode", "disable")], [("sslmode", "VERIFY-FULL")],
                 [("sslmode", "verify-full ")], [("sslmode", "verify-full"), ("sslmode", "require")],
                 [("sslmode", "verify-full"), ("sslmode", "verify-full")]]
        for modes in cases:
            with self.subTest(modes=modes):
                self.assert_blocked(self.url([*modes, ("sslrootcert", str(self.ca))]))

    def test_missing_relative_or_duplicated_ca_is_refused(self):
        for certificates in ([], [("sslrootcert", "")], [("sslrootcert", "relative.pem")],
                             [("sslrootcert", str(self.ca)), ("sslrootcert", str(self.ca))]):
            with self.subTest(certificates=certificates):
                self.assert_blocked(self.url([("sslmode", "verify-full"), *certificates]))

    def test_ca_must_exist_be_a_file_and_parse_as_certificates(self):
        invalid = self.root / "invalid CA.pem"
        invalid.write_text("private-invalid-certificate-content")
        empty = self.root / "empty.pem"
        empty.touch()
        for path in (self.root / "missing.pem", self.root, invalid, empty):
            with self.subTest(kind=path.name):
                errors = self.assert_blocked(self.url([("sslmode", "verify-full"), ("sslrootcert", str(path))]))
                self.assertNotIn("private-invalid-certificate-content", " ".join(errors))

    def test_unreadable_ca_error_is_sanitized(self):
        with patch.object(ssl, "create_default_context", side_effect=PermissionError(f"private-password {self.ca}")):
            self.assert_blocked(self.url())

    def test_host_hostaddr_and_service_overrides_cannot_bypass_loopback_exemption(self):
        for hostname in ("localhost", "database.example.invalid"):
            for name in ("host", "hostaddr", "service", "HOST", "HostAddr", "SERVICE"):
                with self.subTest(hostname=hostname, name=name):
                    self.assert_blocked(self.url([("sslmode", "verify-full"), ("sslrootcert", str(self.ca)),
                                                  (name, "private-override")], hostname=hostname))
        self.assert_blocked(self.url() + "&h%6fst=private-override")

    def test_noncanonical_tls_parameter_spelling_is_refused(self):
        for pairs in ([('SSLMODE', 'verify-full'), ('sslrootcert', str(self.ca))],
                      [('sslmode', 'verify-full'), ('SSLROOTCERT', str(self.ca))],
                      [('sslmode', 'verify-full'), ('SSLMODE', 'disable'), ('sslrootcert', str(self.ca))]):
            with self.subTest(pairs=pairs):
                self.assert_blocked(self.url(pairs))

    def test_malformed_urls_fail_without_echoing_private_values(self):
        for url in ("private-password", "postgresql+psycopg2:///autosound",
                    "postgresql+psycopg2://private-user:private-password@[bad/autosound",
                    "postgresql+psycopg2://private-user:private-password@database.example.invalid:bad/autosound",
                    self.url() + "#private-password", self.url() + "&sslmode", self.url() + "\x00"):
            with self.subTest(kind=url[:16]):
                self.assert_blocked(url)

    def test_production_file_validation_applies_tls_requirement_without_connection(self):
        settings = {
            "APP_ENV": "production", "DATABASE_URL": self.url(),
            "MONGO_URI": "mongodb://localhost/test", "S3_BUCKET": "local-test-only",
            "AWS_REGION": "us-west-2", "JWT_SECRET": "local-test-JWT-AbCdEfGhIjKlMnOpQrStUvWxYz0123456789",
            "WIFI_ENCRYPTION_KEY": base64.urlsafe_b64encode(bytes(range(32))).decode(),
            "CORS_ORIGINS": "http://127.0.0.1:5173", "SES_FROM_EMAIL": "test@example.invalid",
            "DEV_FAKE_EMAIL": "false", "DEV_FAKE_BACKUP": "false", "S3_ENDPOINT_URL": "",
            "S3_PUBLIC_ENDPOINT_URL": "",
        }
        env_file = self.root / "synthetic.env"
        env_file.write_text("".join(f"{key}={value}\n" for key, value in settings.items()))
        self.assertEqual(config.validate(env_file), [])
        settings["DATABASE_URL"] = self.url([("sslmode", "require"), ("sslrootcert", str(self.ca))])
        env_file.write_text("".join(f"{key}={value}\n" for key, value in settings.items()))
        errors = config.validate(env_file)
        self.assertTrue(any("sslmode=verify-full" in error for error in errors))
        self.assertNotIn("private-password", " ".join(errors))


if __name__ == "__main__":
    unittest.main()
