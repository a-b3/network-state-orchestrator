import os
import urllib.error
import unittest
from subprocess import CompletedProcess
from unittest.mock import patch

from network_state_orchestrator import MissingNetBoxConfig, NetBoxApiError, NetBoxClient
from network_state_orchestrator.netbox_client import _find_bitwarden_cli


class FakeResponse:
    """Tiny stand-in for urllib's HTTP response object.

    The production code uses the response as a context manager:
    `with urllib.request.urlopen(...) as response`. These two magic methods make
    the fake behave the same way inside the unit test.
    """

    def __init__(self, body: bytes):
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self) -> bytes:
        return self._body


class NetBoxClientTest(unittest.TestCase):
    def test_from_environment_requires_url_and_token(self):
        # patch.dict(clear=True) gives this test a clean environment so an
        # existing NETBOX_TOKEN in the user's shell cannot hide the failure.
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(MissingNetBoxConfig) as error:
                NetBoxClient.from_environment()

        self.assertIn("NETBOX_URL", str(error.exception))
        self.assertIn("NETBOX_TOKEN", str(error.exception))

    def test_from_environment_builds_client(self):
        with patch.dict(
            os.environ,
            {
                "NETBOX_URL": "http://localhost:8000",
                "NETBOX_TOKEN": "test-token",
            },
            clear=True,
        ):
            client = NetBoxClient.from_environment()

        self.assertEqual(client.base_url, "http://localhost:8000")
        self.assertEqual(client.token, "test-token")

    def test_from_config_prefers_environment_without_calling_bitwarden(self):
        with patch.dict(
            os.environ,
            {
                "NETBOX_URL": "http://localhost:8000",
                "NETBOX_TOKEN": "env-token",
            },
            clear=True,
        ):
            with patch("network_state_orchestrator.netbox_client.subprocess.run") as run:
                client = NetBoxClient.from_config()

        self.assertEqual(client.base_url, "http://localhost:8000")
        self.assertEqual(client.token, "env-token")
        run.assert_not_called()

    def test_from_config_reads_login_uri_and_password_from_bitwarden(self):
        bitwarden_item = """
        {
          "login": {
            "uris": [{"uri": "http://localhost:8000"}],
            "password": "bitwarden-token"
          }
        }
        """

        with patch.dict(os.environ, {}, clear=True):
            with patch(
                "network_state_orchestrator.netbox_client.subprocess.run",
                return_value=CompletedProcess(
                    args=["bw", "get", "item", "NetBox Local API"],
                    returncode=0,
                    stdout=bitwarden_item,
                    stderr="",
                ),
            ) as run:
                client = NetBoxClient.from_config()

        self.assertEqual(client.base_url, "http://localhost:8000")
        self.assertEqual(client.token, "bitwarden-token")
        run.assert_called_once_with(
            ["bw", "get", "item", "NetBox Local API"],
            capture_output=True,
            check=False,
            text=True,
        )

    def test_from_config_reads_custom_fields_from_bitwarden(self):
        bitwarden_item = """
        {
          "fields": [
            {"name": "NETBOX_URL", "value": "http://netbox.example.test"},
            {"name": "NETBOX_TOKEN", "value": "custom-field-token"}
          ]
        }
        """

        with patch.dict(
            os.environ,
            {"NETBOX_BITWARDEN_ITEM": "NetBox Lab Token"},
            clear=True,
        ):
            with patch(
                "network_state_orchestrator.netbox_client.subprocess.run",
                return_value=CompletedProcess(
                    args=["bw", "get", "item", "NetBox Lab Token"],
                    returncode=0,
                    stdout=bitwarden_item,
                    stderr="",
                ),
            ):
                client = NetBoxClient.from_config()

        self.assertEqual(client.base_url, "http://netbox.example.test")
        self.assertEqual(client.token, "custom-field-token")

    def test_from_config_reports_missing_bitwarden_cli(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch(
                "network_state_orchestrator.netbox_client.subprocess.run",
                side_effect=FileNotFoundError(),
            ):
                with self.assertRaises(MissingNetBoxConfig) as error:
                    NetBoxClient.from_config()

        self.assertIn("Bitwarden CLI 'bw' was not found", str(error.exception))

    def test_from_config_reports_locked_or_missing_bitwarden_item(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch(
                "network_state_orchestrator.netbox_client.subprocess.run",
                return_value=CompletedProcess(
                    args=["bw", "get", "item", "NetBox Local API"],
                    returncode=1,
                    stdout="",
                    stderr="You are not logged in.",
                ),
            ):
                with self.assertRaises(MissingNetBoxConfig) as error:
                    NetBoxClient.from_config()

        self.assertIn("Could not read Bitwarden item", str(error.exception))
        self.assertIn("logged in/unlocked", str(error.exception))

    def test_find_bitwarden_cli_prefers_path_lookup(self):
        with patch(
            "network_state_orchestrator.netbox_client.shutil.which",
            return_value="C:\\tools\\bw.exe",
        ):
            self.assertEqual(_find_bitwarden_cli(), "C:\\tools\\bw.exe")

    def test_get_builds_bearer_request_and_decodes_json(self):
        captured_requests = []

        def fake_urlopen(request, timeout=None):
            # Capture the request so the test can prove which URL and auth
            # header would have been sent to NetBox.
            captured_requests.append((request, timeout))
            return FakeResponse(b'{"count": 1, "results": [{"name": "Home Lab"}]}')

        client = NetBoxClient(
            base_url="http://localhost:8000/",
            token="test-token",
        )

        with patch("urllib.request.urlopen", fake_urlopen):
            payload = client.get("/api/dcim/sites/")

        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["results"][0]["name"], "Home Lab")
        self.assertEqual(captured_requests[0][0].full_url, "http://localhost:8000/api/dcim/sites/")
        self.assertEqual(captured_requests[0][0].get_header("Authorization"), "Bearer test-token")
        self.assertEqual(captured_requests[0][1], 10)

    def test_get_adds_query_string(self):
        captured_requests = []

        def fake_urlopen(request, timeout=None):
            captured_requests.append((request, timeout))
            return FakeResponse(b'{"count": 0, "results": []}')

        client = NetBoxClient(
            base_url="http://localhost:8000",
            token="test-token",
        )

        with patch("urllib.request.urlopen", fake_urlopen):
            client.get("/api/dcim/sites/", query={"slug": "lab-dc1"})

        self.assertEqual(
            captured_requests[0][0].full_url,
            "http://localhost:8000/api/dcim/sites/?slug=lab-dc1",
        )

    def test_post_sends_json_payload(self):
        captured_requests = []

        def fake_urlopen(request, timeout=None):
            captured_requests.append((request, timeout))
            return FakeResponse(b'{"id": 1, "name": "lab-dc1"}')

        client = NetBoxClient(
            base_url="http://localhost:8000",
            token="test-token",
        )

        with patch("urllib.request.urlopen", fake_urlopen):
            payload = client.post("/api/dcim/sites/", {"name": "lab-dc1", "slug": "lab-dc1"})

        self.assertEqual(payload["id"], 1)
        self.assertEqual(captured_requests[0][0].get_method(), "POST")
        self.assertEqual(captured_requests[0][0].get_header("Content-type"), "application/json")
        self.assertEqual(captured_requests[0][0].data, b'{"name": "lab-dc1", "slug": "lab-dc1"}')
        self.assertEqual(captured_requests[0][1], 10)

    def test_get_rejects_relative_paths(self):
        client = NetBoxClient(
            base_url="http://localhost:8000",
            token="test-token",
        )

        with self.assertRaises(ValueError):
            client.get("api/dcim/sites/")

    def test_get_wraps_connection_errors(self):
        client = NetBoxClient(
            base_url="http://localhost:8000",
            token="test-token",
        )

        with patch(
            "urllib.request.urlopen",
            side_effect=urllib.error.URLError("connection refused"),
        ):
            with self.assertRaises(NetBoxApiError):
                client.get("/api/dcim/sites/")

    def test_endpoint_helpers_use_expected_paths(self):
        requested_paths = []
        client = NetBoxClient(
            base_url="http://localhost:8000",
            token="test-token",
        )

        def fake_get(self, path):
            requested_paths.append(path)
            return {"count": 0, "results": []}

        # NetBoxClient is frozen, so we patch the class method instead of
        # assigning over one instance. The test is still focused on whether the
        # helper methods point at the correct NetBox API paths.
        with patch.object(NetBoxClient, "get", fake_get):
            client.status()
            client.sites()
            client.devices()

        self.assertEqual(
            requested_paths,
            [
                "/api/status/",
                "/api/dcim/sites/",
                "/api/dcim/devices/",
            ],
        )


if __name__ == "__main__":
    unittest.main()
