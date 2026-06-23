import argparse
from pathlib import Path

from network_state_orchestrator import (
    InventoryStatus,
    NetBoxClient,
    collect_netbox_inventory,
    compare_inventory,
    load_expected_inventory,
)


DEFAULT_EXPECTED_FILE = Path("data/expected_inventory.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare expected inventory to live NetBox inventory.")
    parser.add_argument(
        "--expected-file",
        type=Path,
        default=DEFAULT_EXPECTED_FILE,
        help=f"Expected inventory JSON path. Defaults to {DEFAULT_EXPECTED_FILE}.",
    )
    args = parser.parse_args()

    expected = load_expected_inventory(args.expected_file)
    actual = collect_netbox_inventory(NetBoxClient.from_config())
    differences = compare_inventory(expected, actual)

    print(f"Inventory reconciliation: {len(differences)} device(s)")
    for difference in differences:
        print(f"- {difference.status.value.upper()} {difference.device}: {_detail(difference)}")


def _detail(difference) -> str:
    if difference.status == InventoryStatus.MATCH:
        return "expected inventory matches NetBox"
    if difference.status == InventoryStatus.MISSING:
        return "expected device is missing from NetBox"
    if difference.status == InventoryStatus.EXTRA:
        return "NetBox has a device not present in expected inventory"

    expected = difference.expected
    actual = difference.actual
    if expected is None or actual is None:
        return "inventory differs"

    changed_fields = []
    for field in ("status", "site", "role", "device_type", "manufacturer"):
        if getattr(expected, field) != getattr(actual, field):
            changed_fields.append(f"{field} expected={getattr(expected, field)} actual={getattr(actual, field)}")
    return "; ".join(changed_fields) or "inventory differs"


if __name__ == "__main__":
    main()
