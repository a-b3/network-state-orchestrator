from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from network_state_orchestrator.netbox_client import NetBoxClient


class InvalidSeedData(ValueError):
    """Raised when the seed file is missing required fields."""


@dataclass(frozen=True)
class SeedAction:
    """One planned seed operation.

    action is either:
    - "create": NetBox does not have the record yet
    - "skip": NetBox already has the record
    """

    action: str
    object_type: str
    name: str
    detail: str


@dataclass(frozen=True)
class SeedResult:
    """Output from preview or apply mode."""

    mode: str
    actions: tuple[SeedAction, ...]

    def created_count(self) -> int:
        return sum(1 for action in self.actions if action.action == "create")

    def skipped_count(self) -> int:
        return sum(1 for action in self.actions if action.action == "skip")


def load_seed_file(path: Path) -> dict[str, Any]:
    """Load and validate the JSON seed file."""

    with path.open(encoding="utf-8") as seed_file:
        seed_data = json.load(seed_file)

    validate_seed_data(seed_data)
    return seed_data


def validate_seed_data(seed_data: dict[str, Any]) -> None:
    """Validate only the fields this first seed workflow understands."""

    required_sections = ("site", "manufacturer", "device_role", "device_type", "device")
    for section in required_sections:
        if section not in seed_data:
            raise InvalidSeedData(f"Seed data is missing section: {section}")

    required_fields = {
        "site": ("name", "slug"),
        "manufacturer": ("name", "slug"),
        "device_role": ("name", "slug", "color"),
        "device_type": ("model", "slug"),
        "device": ("name", "status"),
    }
    for section, fields in required_fields.items():
        for field in fields:
            if not seed_data[section].get(field):
                raise InvalidSeedData(f"Seed section '{section}' is missing field: {field}")


class NetBoxSeeder:
    """Preview and apply a small, idempotent NetBox lab seed.

    Idempotent means it is safe to run more than once: the seeder looks for each
    object first and only creates it when it is missing.
    """

    def __init__(self, client: NetBoxClient):
        self.client = client

    def preview(self, seed_data: dict[str, Any]) -> SeedResult:
        """Read NetBox and report what apply mode would create or skip."""

        validate_seed_data(seed_data)
        actions = [
            self._preview_site(seed_data["site"]),
            self._preview_manufacturer(seed_data["manufacturer"]),
            self._preview_device_role(seed_data["device_role"]),
            self._preview_device_type(seed_data["device_type"]),
            self._preview_device(seed_data["device"]),
        ]
        return SeedResult(mode="preview", actions=tuple(actions))

    def apply(self, seed_data: dict[str, Any]) -> SeedResult:
        """Create missing seed records, then verify each record can be read back."""

        validate_seed_data(seed_data)
        actions: list[SeedAction] = []

        site = self._ensure_site(seed_data["site"], actions)
        manufacturer = self._ensure_manufacturer(seed_data["manufacturer"], actions)
        role = self._ensure_device_role(seed_data["device_role"], actions)
        device_type = self._ensure_device_type(seed_data["device_type"], manufacturer, actions)
        self._ensure_device(seed_data["device"], site, role, device_type, actions)

        # Verification is intentionally read-only. If a create returned success
        # but the object cannot be found afterward, this will fail loudly.
        self._verify_seed(seed_data)
        return SeedResult(mode="apply", actions=tuple(actions))

    def _preview_site(self, site: dict[str, Any]) -> SeedAction:
        existing = self.client.find_one("/api/dcim/sites/", {"slug": site["slug"]})
        return _preview_action("site", site["name"], site["slug"], existing)

    def _preview_manufacturer(self, manufacturer: dict[str, Any]) -> SeedAction:
        existing = self.client.find_one("/api/dcim/manufacturers/", {"slug": manufacturer["slug"]})
        return _preview_action("manufacturer", manufacturer["name"], manufacturer["slug"], existing)

    def _preview_device_role(self, role: dict[str, Any]) -> SeedAction:
        existing = self.client.find_one("/api/dcim/device-roles/", {"slug": role["slug"]})
        return _preview_action("device_role", role["name"], role["slug"], existing)

    def _preview_device_type(self, device_type: dict[str, Any]) -> SeedAction:
        existing = self.client.find_one("/api/dcim/device-types/", {"slug": device_type["slug"]})
        return _preview_action("device_type", device_type["model"], device_type["slug"], existing)

    def _preview_device(self, device: dict[str, Any]) -> SeedAction:
        existing = self.client.find_one("/api/dcim/devices/", {"name": device["name"]})
        return _preview_action("device", device["name"], device["name"], existing)

    def _ensure_site(self, site: dict[str, Any], actions: list[SeedAction]) -> dict[str, Any]:
        existing = self.client.find_one("/api/dcim/sites/", {"slug": site["slug"]})
        if existing:
            actions.append(_skip_action("site", site["name"], site["slug"]))
            return existing

        payload = {"name": site["name"], "slug": site["slug"]}
        actions.append(_create_action("site", site["name"], site["slug"]))
        return self.client.post("/api/dcim/sites/", payload)

    def _ensure_manufacturer(
        self,
        manufacturer: dict[str, Any],
        actions: list[SeedAction],
    ) -> dict[str, Any]:
        existing = self.client.find_one("/api/dcim/manufacturers/", {"slug": manufacturer["slug"]})
        if existing:
            actions.append(_skip_action("manufacturer", manufacturer["name"], manufacturer["slug"]))
            return existing

        payload = {"name": manufacturer["name"], "slug": manufacturer["slug"]}
        actions.append(_create_action("manufacturer", manufacturer["name"], manufacturer["slug"]))
        return self.client.post("/api/dcim/manufacturers/", payload)

    def _ensure_device_role(self, role: dict[str, Any], actions: list[SeedAction]) -> dict[str, Any]:
        existing = self.client.find_one("/api/dcim/device-roles/", {"slug": role["slug"]})
        if existing:
            actions.append(_skip_action("device_role", role["name"], role["slug"]))
            return existing

        payload = {
            "name": role["name"],
            "slug": role["slug"],
            # NetBox uses color to render role badges in the UI.
            "color": role["color"],
        }
        actions.append(_create_action("device_role", role["name"], role["slug"]))
        return self.client.post("/api/dcim/device-roles/", payload)

    def _ensure_device_type(
        self,
        device_type: dict[str, Any],
        manufacturer: dict[str, Any],
        actions: list[SeedAction],
    ) -> dict[str, Any]:
        existing = self.client.find_one("/api/dcim/device-types/", {"slug": device_type["slug"]})
        if existing:
            actions.append(_skip_action("device_type", device_type["model"], device_type["slug"]))
            return existing

        payload = {
            "model": device_type["model"],
            "slug": device_type["slug"],
            # NetBox wants related objects by database ID when creating records.
            "manufacturer": manufacturer["id"],
        }
        actions.append(_create_action("device_type", device_type["model"], device_type["slug"]))
        return self.client.post("/api/dcim/device-types/", payload)

    def _ensure_device(
        self,
        device: dict[str, Any],
        site: dict[str, Any],
        role: dict[str, Any],
        device_type: dict[str, Any],
        actions: list[SeedAction],
    ) -> dict[str, Any]:
        existing = self.client.find_one("/api/dcim/devices/", {"name": device["name"]})
        if existing:
            actions.append(_skip_action("device", device["name"], device["name"]))
            return existing

        payload = {
            "name": device["name"],
            "status": device["status"],
            "site": site["id"],
            "role": role["id"],
            "device_type": device_type["id"],
        }
        actions.append(_create_action("device", device["name"], device["name"]))
        return self.client.post("/api/dcim/devices/", payload)

    def _verify_seed(self, seed_data: dict[str, Any]) -> None:
        """Confirm every desired object is visible after apply mode."""

        checks = (
            ("/api/dcim/sites/", {"slug": seed_data["site"]["slug"]}, "site"),
            ("/api/dcim/manufacturers/", {"slug": seed_data["manufacturer"]["slug"]}, "manufacturer"),
            ("/api/dcim/device-roles/", {"slug": seed_data["device_role"]["slug"]}, "device_role"),
            ("/api/dcim/device-types/", {"slug": seed_data["device_type"]["slug"]}, "device_type"),
            ("/api/dcim/devices/", {"name": seed_data["device"]["name"]}, "device"),
        )
        for path, query, object_type in checks:
            if not self.client.find_one(path, query):
                raise RuntimeError(f"Apply verification failed for {object_type}: {query}")


def _preview_action(
    object_type: str,
    name: str,
    lookup_value: str,
    existing: dict[str, Any] | None,
) -> SeedAction:
    if existing:
        return _skip_action(object_type, name, lookup_value)
    return _create_action(object_type, name, lookup_value)


def _create_action(object_type: str, name: str, lookup_value: str) -> SeedAction:
    return SeedAction(
        action="create",
        object_type=object_type,
        name=name,
        detail=f"missing; would create using lookup value {lookup_value}",
    )


def _skip_action(object_type: str, name: str, lookup_value: str) -> SeedAction:
    return SeedAction(
        action="skip",
        object_type=object_type,
        name=name,
        detail=f"already exists using lookup value {lookup_value}",
    )
