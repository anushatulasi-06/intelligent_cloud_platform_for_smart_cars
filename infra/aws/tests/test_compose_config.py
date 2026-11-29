"""Real Compose config parsing only; no daemon, network, builds, or cloud calls.

Set COMPOSE_TEST_BINARY to an existing standalone Compose plugin executable, or
install one locally as docker-compose. The parser tests skip when none is found.
Fictional consent values below satisfy YAML interpolation only, not deployment.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


AWS = Path(__file__).resolve().parents[1]
CA_PATH = "/etc/autosound/rds-ca/us-west-2-bundle.pem"


class ComposeConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("COMPOSE_TEST_BINARY") or shutil.which("docker-compose")
        if not selected or not Path(selected).is_file() or not os.access(selected, os.X_OK):
            raise unittest.SkipTest("No existing Compose config binary; set COMPOSE_TEST_BINARY to test the real parser")
        cls.compose = str(Path(selected).absolute())

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="compose-config-only-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project = self.root / "project"
        self.directory = self.project / "infra/aws/docker"
        self.directory.mkdir(parents=True)
        self.file = self.directory / "docker-compose.yml"
        shutil.copyfile(AWS / "docker/docker-compose.yml", self.file)
        (self.project / "backend").mkdir()
        (self.project / "scripts").mkdir()
        self.backend = self.project / "backend/.env"
        self.database_url = "postgresql+psycopg2://local:local@127.0.0.1:15432/config_only?sslmode=verify-full&sslrootcert=" + CA_PATH
        self.backend.write_text("APP_ENV=production\nCONFIG_TEST_MARKER=local-config-only\nDATABASE_URL=" + self.database_url + "\n")
        self.edge = self.project / "infra/aws/edge.env"
        config_root = self.root / "docker-config"
        config_root.mkdir()
        self.env = {
            "PATH": "/usr/bin:/bin", "DOCKER_CONFIG": str(config_root),
            "DOCKER_HOST": "unix://" + str(self.root / "no-daemon.sock"),
            "COMPOSE_DISABLE_ENV_FILE": "1", "COMPOSE_PROFILES": "edge,demo-data",
            "ALLOW_AWS_DEPLOYMENT": "I_ACCEPT_AWS_RESOURCE_CHANGES",
            "AWS_COST_ACK": "I_ACCEPT_AWS_USAGE_COSTS", "AWS_CREDIT_BUDGET_USD": "1",
        }

    def parse(self):
        # config is the only real Compose subcommand ever invoked. No inherited
        # Docker context, app settings, credentials, profiles, or proxy settings.
        return subprocess.run([self.compose, "--file", str(self.file),
                               "--profile", "*", "config", "--format", "json"],
                              cwd=self.project, env=self.env, capture_output=True, text=True, timeout=30)

    def test_all_profiles_parse_without_optional_edge_file(self):
        self.assertFalse(self.edge.exists())
        result = self.parse()
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        self.assertEqual(set(services), {"api", "frontend", "edge-demo", "demo-data"})
        self.assertEqual(services["api"]["environment"]["CONFIG_TEST_MARKER"], "local-config-only")
        self.assertEqual(services["demo-data"]["environment"]["CONFIG_TEST_MARKER"], "local-config-only")
        self.assertNotIn("EDGE_DEVICE_KEY", services["edge-demo"]["environment"])
        self.assertFalse(self.edge.exists(), "Compose config must not create a private settings file")
        self.assertFalse((self.root / "no-daemon.sock").exists())

    def test_backend_settings_remain_mandatory(self):
        self.edge.write_text("EDGE_CLIENT=replay_client\n")
        self.backend.unlink()
        result = self.parse()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("backend", result.stderr)
        self.assertIn(".env", result.stderr)

    def test_provided_optional_edge_settings_are_actually_loaded(self):
        settings = {
            "EDGE_CLIENT": "demo_client", "EDGE_CAR_ID": "73", "EDGE_DEVICE_ID": "74",
            "EDGE_CAMERA_DEVICE_ID": "75", "EDGE_DEVICE_KEY": "local-config-only-microphone",
            "EDGE_CAMERA_DEVICE_KEY": "local-config-only-camera", "EDGE_API_URL": "http://127.0.0.1:18000",
            "DEMO_DATA_ARGS": "--demo-only --refresh --live --offline 73 76",
            "DEMO_DATA_REFRESH_ACK": "I_UNDERSTAND_DEMO_DATA_REWRITE",
        }
        self.edge.write_text("".join(key + "=" + value + "\n" for key, value in settings.items()))
        result = self.parse()
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        for name in ("edge-demo", "demo-data"):
            with self.subTest(service=name):
                for key, value in settings.items():
                    if key != "EDGE_API_URL":
                        self.assertEqual(services[name]["environment"][key], value)
        self.assertEqual(services["edge-demo"]["environment"]["EDGE_API_URL"], "http://api:8000")
        self.assertEqual(services["demo-data"]["environment"]["CONFIG_TEST_MARKER"], "local-config-only")

    def test_database_services_share_existing_read_only_ca_mount(self):
        result = self.parse()
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        for name in ("api", "demo-data"):
            with self.subTest(service=name):
                matches = [volume for volume in services[name]["volumes"] if volume["target"] == CA_PATH]
                self.assertEqual(len(matches), 1)
                mount = matches[0]
                self.assertEqual(mount["type"], "bind")
                self.assertEqual(mount["source"], CA_PATH)
                self.assertIs(mount["read_only"], True)
                self.assertIs(mount["bind"]["create_host_path"], False)
                self.assertEqual(services[name]["environment"]["DATABASE_URL"], self.database_url)
        for name in ("frontend", "edge-demo"):
            self.assertFalse(any(volume["target"] == CA_PATH for volume in services[name].get("volumes", [])))


if __name__ == "__main__":
    unittest.main()
