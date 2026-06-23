from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from network_state_orchestrator.netbox_client import NetBoxClient


class InvalidNetBoxInventory(ValueError):
    """Raised when raw NetBox inventory JSON is not shaped as expected."""


@dataclass(frozen=True)
class NetBoxDeviceRecord:
    """Project-owned view of one NetBox device record.

    This intentionally keeps only the fields the orchestrator owns today. Raw
    NetBox JSON stays at the adapter boundary; downstream workflow code should
    depend on this stable shape instead of API response details.
    """

    id: int
    name: str
    status: str
    site: str
    role: str
    device_type: str
    manufacturer: str


@dataclass(frozen=True)
class NetBoxInventorySnapshot:
    """Source-of-truth inventory snapshot derived from NetBox device JSON."""

    devices: tuple[NetBoxDeviceRecord, ...]

    def device_map(self) -> dict[str, NetBoxDeviceRecord]:
        return {device.name: device for device in self.devices}


def snapshot_from_netbox_devices(payload: dict[str, Any]) -> NetBoxInventorySnapshot:
    """Convert a NetBox /api/dcim/devices/ response into owned inventory state."""

    results = payload.get("results")
    if not isinstance(results, list):
        raise InvalidNetBoxInventory("NetBox device payload is missing a results list.")

    devices = tuple(_device_from_netbox_json(device) for device in results)
    return NetBoxInventorySnapshot(devices=devices)


def collect_netbox_inventory(client: NetBoxClient) -> NetBoxInventorySnapshot:
    """Read NetBox devices and convert them into an owned inventory snapshot."""

    return snapshot_from_netbox_devices(client.devices())


def _device_from_netbox_json(device: dict[str, Any]) -> NetBoxDeviceRecord:
    required = ("id", "name", "status", "site", "role", "device_type")
    for field in required:
        if field not in device:
            raise InvalidNetBoxInventory(f"NetBox device record is missing field: {field}")

    device_type = device["device_type"]
    manufacturer = ""
    if isinstance(device_type, dict):
        manufacturer = _display_value(device_type.get("manufacturer"))

    return NetBoxDeviceRecord(
        id=int(device["id"]),
        name=str(device["name"]),
        status=_status_value(device["status"]),
        site=_display_value(device["site"]),
        role=_display_value(device["role"]),
        device_type=_display_value(device_type),
        manufacturer=manufacturer,
    )


def _status_value(raw_status: Any) -> str:
    if isinstance(raw_status, dict):
        for key in ("value", "label", "name", "display"):
            if raw_status.get(key):
                return str(raw_status[key])
        return ""
    return str(raw_status)


def _display_value(raw_value: Any) -> str:
    if raw_value is None:
        return ""
    if isinstance(raw_value, dict):
        for key in ("name", "model", "display", "slug", "value"):
            if raw_value.get(key):
                return str(raw_value[key])
        return ""
    return str(raw_value)
