from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
import urllib.parse
from pathlib import Path
from dataclasses import dataclass
from typing import Any


class MissingNetBoxConfig(RuntimeError):
    """Raised when the shell does not provide the NetBox connection settings."""


class NetBoxApiError(RuntimeError):
    """Raised when NetBox rejects or cannot complete an API request."""


@dataclass(frozen=True)
class NetBoxClient:
    """Small NetBox API client for this lab workflow.

    Most methods are read-only. post() exists for the seed workflow only and is
    marked as a write trust boundary where callers must use preview/apply.
    """

    base_url: str
    token: str
    request_timeout_seconds: int = 10

    @classmethod
    def from_config(cls) -> "NetBoxClient":
        """Build a client from env vars first, then Bitwarden.

        Priority order:
        1. Use NETBOX_URL and NETBOX_TOKEN if they are already set.
        2. Otherwise ask Bitwarden CLI for the item named by
           NETBOX_BITWARDEN_ITEM, defaulting to "NetBox Local API".

        This gives day-to-day convenience without putting secrets in the repo.
        """

        base_url = os.environ.get("NETBOX_URL")
        token = os.environ.get("NETBOX_TOKEN")

        # If both values are already in the shell, do not call Bitwarden. This
        # keeps CI/tests/simple shells fast and avoids unnecessary secret access.
        if base_url and token:
            return cls(base_url=base_url, token=token)

        item_name = os.environ.get("NETBOX_BITWARDEN_ITEM", "NetBox Local API")
        bitwarden_config = _load_netbox_config_from_bitwarden(item_name)

        # Environment variables can still override Bitwarden one value at a time.
        # Example: keep the token in Bitwarden, but point NETBOX_URL at a lab VM.
        return cls(
            base_url=base_url or bitwarden_config["base_url"],
            token=token or bitwarden_config["token"],
        )

    @classmethod
    def from_environment(cls) -> "NetBoxClient":
        """Build a client from NETBOX_URL and NETBOX_TOKEN.

        This makes command-line scripts simple: the secret token stays in the
        user's shell or password manager workflow instead of being hardcoded in
        the repo.
        """

        base_url = os.environ.get("NETBOX_URL")
        token = os.environ.get("NETBOX_TOKEN")

        # A raw KeyError would tell us a dictionary lookup failed, but it would
        # not tell a future operator which environment variable they forgot.
        missing = [
            name
            for name, value in (
                ("NETBOX_URL", base_url),
                ("NETBOX_TOKEN", token),
            )
            if not value
        ]
        if missing:
            raise MissingNetBoxConfig(
                "Missing required NetBox environment variable(s): "
                + ", ".join(missing)
            )

        return cls(base_url=base_url, token=token)

    def get(self, path: str, query: dict[str, str] | None = None) -> dict[str, Any]:
        """Read one API path from NetBox and return the decoded JSON object."""

        if not path.startswith("/"):
            raise ValueError("NetBox API paths must start with '/'.")

        # rstrip("/") lets callers pass either "http://localhost:8000" or
        # "http://localhost:8000/" without producing a double slash in the URL.
        url = f"{self.base_url.rstrip('/')}{path}"
        if query:
            # Query strings let us ask NetBox targeted questions like
            # "is there already a site with slug lab-dc1?" before creating.
            url = f"{url}?{urllib.parse.urlencode(query)}"

        # REVIEW-NOTE: This request is read-only because urllib defaults to GET
        # when no body/data is supplied. Future POST/PATCH/DELETE helpers must
        # use preview/apply behavior and log target, action, and payload summary.
        request = urllib.request.Request(
            url,
            headers={"Authorization": f"Bearer {self.token}"},
        )

        # urlopen returns a response object. NetBox returns JSON bytes, so the
        # flow is bytes -> UTF-8 string -> Python dict.
        return _open_json(request, timeout_seconds=self.request_timeout_seconds)

    def post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Create one object in NetBox and return the decoded JSON response."""

        if not path.startswith("/"):
            raise ValueError("NetBox API paths must start with '/'.")

        url = f"{self.base_url.rstrip('/')}{path}"
        body = json.dumps(payload).encode("utf-8")

        # REVIEW-HIGH: This method crosses the NetBox API write trust boundary.
        # Callers must perform lookup/preview/explicit-apply before reaching it.
        request = urllib.request.Request(
            url,
            data=body,
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        return _open_json(request, timeout_seconds=self.request_timeout_seconds)

    def find_one(self, path: str, query: dict[str, str]) -> dict[str, Any] | None:
        """Return exactly one matching NetBox object, or None when absent."""

        payload = self.get(path, query=query)
        results = payload.get("results", [])
        if not results:
            return None
        return results[0]

    def status(self) -> dict[str, Any]:
        """Read NetBox health/version information."""

        return self.get("/api/status/")

    def sites(self) -> dict[str, Any]:
        """Read all DCIM sites visible to the token."""

        return self.get("/api/dcim/sites/")

    def devices(self) -> dict[str, Any]:
        """Read all DCIM devices visible to the token."""

        return self.get("/api/dcim/devices/")


def _load_netbox_config_from_bitwarden(item_name: str) -> dict[str, str]:
    """Read NetBox URL/token from one Bitwarden item using the `bw` CLI.

    Expected Bitwarden item shape:
    - item name: "NetBox Local API" unless NETBOX_BITWARDEN_ITEM overrides it
    - URI: http://localhost:8000
    - password: the NetBox API token

    Custom fields named NETBOX_URL/netbox_url and NETBOX_TOKEN/netbox_token are
    also accepted, which gives you a clean fallback if you do not want to use
    the login URI/password fields.
    """

    try:
        # No shell=True here. The item name is passed as one argument, which
        # avoids shell parsing problems and keeps secret lookup boring.
        bw_command = _find_bitwarden_cli()
        result = subprocess.run(
            [bw_command, "get", "item", item_name],
            capture_output=True,
            check=False,
            text=True,
        )
    except FileNotFoundError as error:
        raise MissingNetBoxConfig(
            "NETBOX_URL/NETBOX_TOKEN are not set, and Bitwarden CLI 'bw' was not found. "
            "Install Bitwarden CLI or set the env vars for this shell."
        ) from error

    if result.returncode != 0:
        # Do not include stdout because Bitwarden output could contain item data.
        # stderr normally contains safe operational errors like "not logged in".
        raise MissingNetBoxConfig(
            f"Could not read Bitwarden item '{item_name}'. "
            "Confirm the item exists and Bitwarden CLI is logged in/unlocked. "
            f"bw error: {result.stderr.strip()}"
        )

    item = json.loads(result.stdout)
    custom_fields = _bitwarden_custom_fields(item)
    base_url = custom_fields.get("NETBOX_URL") or custom_fields.get("netbox_url")
    token = custom_fields.get("NETBOX_TOKEN") or custom_fields.get("netbox_token")

    # For a Bitwarden Login item, URI and password are natural places for this:
    # URI = NetBox base URL, password = API token.
    login = item.get("login") or {}
    uris = login.get("uris") or []
    if not base_url and uris:
        base_url = uris[0].get("uri")
    if not token:
        token = login.get("password")

    missing = [
        name
        for name, value in (
            ("NetBox URL", base_url),
            ("NetBox token", token),
        )
        if not value
    ]
    if missing:
        raise MissingNetBoxConfig(
            f"Bitwarden item '{item_name}' is missing: " + ", ".join(missing)
        )

    return {"base_url": base_url, "token": token}


def _open_json(request: urllib.request.Request, timeout_seconds: int) -> dict[str, Any]:
    """Open a NetBox request and return decoded JSON with useful errors."""

    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        # NetBox validation errors are usually JSON in the response body. Keep
        # the token out of the message, but include the status/body so the user
        # can fix bad seed data without digging through a traceback.
        body = error.read().decode("utf-8", errors="replace")
        raise NetBoxApiError(
            f"NetBox API returned HTTP {error.code} for {request.full_url}: {body}"
        ) from error
    except urllib.error.URLError as error:
        raise NetBoxApiError(
            f"Could not reach NetBox at {request.full_url}: {error.reason}"
        ) from error
    except TimeoutError as error:
        raise NetBoxApiError(
            f"Timed out after {timeout_seconds} seconds reaching NetBox at {request.full_url}"
        ) from error


def _find_bitwarden_cli() -> str:
    """Find the Bitwarden CLI executable.

    On a normal terminal, `bw` should be on PATH. In long-running agent shells,
    PATH can be stale after a fresh WinGet install, so we also check WinGet's
    per-user package directory.
    """

    if found := shutil.which("bw"):
        return found

    user_profile = os.environ.get("USERPROFILE")
    if user_profile:
        winget_root = Path(user_profile) / "AppData/Local/Microsoft/WinGet/Packages"
        for candidate in winget_root.glob("Bitwarden.CLI_*/bw.exe"):
            return str(candidate)

    return "bw"


def _bitwarden_custom_fields(item: dict[str, Any]) -> dict[str, str]:
    """Return Bitwarden custom fields as a simple name -> value dictionary."""

    fields = item.get("fields") or []
    return {
        field["name"]: field["value"]
        for field in fields
        if field.get("name") and field.get("value")
    }
