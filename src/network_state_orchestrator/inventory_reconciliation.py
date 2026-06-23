from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from network_state_orchestrator.netbox_inventory import NetBoxDeviceRecord, NetBoxInventorySnapshot


class InventoryStatus(str, Enum):
    MATCH = "match"
    MISSING = "missing"
    EXTRA = "extra"
    DIFFERENT = "different"


class InvalidExpectedInventory(ValueError):
    """Raised when expected inventory JSON is not shaped as expected."""


@dataclass(frozen=True)
class ExpectedDeviceRecord:
    """Expected source-of-truth inventory for one device."""

    name: str
    status: str
    site: str
    role: str
    device_type: str
    manufacturer: str


@dataclass(frozen=True)
class ExpectedInventory:
    """Project-owned expected inventory loaded from local intended state."""

    devices: tuple[ExpectedDeviceRecord, ...]

    def device_map(self) -> dict[str, ExpectedDeviceRecord]:
        return {device.name: device for device in self.devices}


@dataclass(frozen=True)
class InventoryDifference:
    """One inventory reconciliation result."""

    device: str
    status: InventoryStatus
    expected: ExpectedDeviceRecord | None
    actual: NetBoxDeviceRecord | None


def load_expected_inventory(path: Path) -> ExpectedInventory:
    """Load expected inventory JSON from disk."""

    with path.open(encoding="utf-8") as inventory_file:
        payload = json.load(inventory_file)
    return expected_inventory_from_json(payload)


def expected_inventory_from_json(payload: dict[str, Any]) -> ExpectedInventory:
    """Convert expected inventory JSON into owned state."""

    devices = payload.get("devices")
    if not isinstance(devices, list):
        raise InvalidExpectedInventory("Expected inventory is missing a devices list.")

    return ExpectedInventory(devices=tuple(_expected_device_from_json(device) for device in devices))


def compare_inventory(
    expected: ExpectedInventory,
    actual: NetBoxInventorySnapshot,
) -> tuple[InventoryDifference, ...]:
    """Compare expected inventory to the NetBox source-of-truth snapshot."""

    expected_by_name = expected.device_map()
    actual_by_name = actual.device_map()
    all_names = sorted(set(expected_by_name) | set(actual_by_name))
    differences: list[InventoryDifference] = []

    for name in all_names:
        expected_device = expected_by_name.get(name)
        actual_device = actual_by_name.get(name)

        if expected_device is None:
            status = InventoryStatus.EXTRA
        elif actual_device is None:
            status = InventoryStatus.MISSING
        elif _records_match(expected_device, actual_device):
            status = InventoryStatus.MATCH
        else:
            status = InventoryStatus.DIFFERENT

        differences.append(
            InventoryDifference(
                device=name,
                status=status,
                expected=expected_device,
                actual=actual_device,
            )
        )

    return tuple(differences)


def _expected_device_from_json(device: dict[str, Any]) -> ExpectedDeviceRecord:
    required = ("name", "status", "site", "role", "device_type", "manufacturer")
    for field in required:
        if not device.get(field):
            raise InvalidExpectedInventory(f"Expected inventory device is missing field: {field}")

    return ExpectedDeviceRecord(
        name=str(device["name"]),
        status=str(device["status"]),
        site=str(device["site"]),
        role=str(device["role"]),
        device_type=str(device["device_type"]),
        manufacturer=str(device["manufacturer"]),
    )


def _records_match(expected: ExpectedDeviceRecord, actual: NetBoxDeviceRecord) -> bool:
    return (
        expected.name == actual.name
        and expected.status == actual.status
        and expected.site == actual.site
        and expected.role == actual.role
        and expected.device_type == actual.device_type
        and expected.manufacturer == actual.manufacturer
    )
