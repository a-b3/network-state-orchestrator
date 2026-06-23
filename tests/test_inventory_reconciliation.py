import unittest

from network_state_orchestrator import (
    ExpectedInventory,
    InvalidExpectedInventory,
    InventoryStatus,
    NetBoxDeviceRecord,
    NetBoxInventorySnapshot,
    compare_inventory,
    expected_inventory_from_json,
)


EXPECTED_PAYLOAD = {
    "devices": [
        {
            "name": "leaf01",
            "status": "active",
            "site": "lab-dc1",
            "role": "Leaf Switch",
            "device_type": "vEOS-lab",
            "manufacturer": "Arista",
        }
    ]
}


def actual_snapshot(*devices):
    return NetBoxInventorySnapshot(devices=devices)


def actual_leaf01(**overrides):
    values = {
        "id": 42,
        "name": "leaf01",
        "status": "active",
        "site": "lab-dc1",
        "role": "Leaf Switch",
        "device_type": "vEOS-lab",
        "manufacturer": "Arista",
    }
    values.update(overrides)
    return NetBoxDeviceRecord(**values)


class InventoryReconciliationTest(unittest.TestCase):
    def test_expected_inventory_from_json_loads_devices(self):
        expected = expected_inventory_from_json(EXPECTED_PAYLOAD)

        self.assertEqual(len(expected.devices), 1)
        self.assertEqual(expected.devices[0].name, "leaf01")

    def test_expected_inventory_rejects_missing_devices_list(self):
        with self.assertRaises(InvalidExpectedInventory):
            expected_inventory_from_json({})

    def test_compare_inventory_marks_match(self):
        expected = expected_inventory_from_json(EXPECTED_PAYLOAD)

        differences = compare_inventory(expected, actual_snapshot(actual_leaf01()))

        self.assertEqual(differences[0].status, InventoryStatus.MATCH)

    def test_compare_inventory_marks_missing(self):
        expected = expected_inventory_from_json(EXPECTED_PAYLOAD)

        differences = compare_inventory(expected, actual_snapshot())

        self.assertEqual(differences[0].device, "leaf01")
        self.assertEqual(differences[0].status, InventoryStatus.MISSING)

    def test_compare_inventory_marks_extra(self):
        expected = ExpectedInventory(devices=())

        differences = compare_inventory(expected, actual_snapshot(actual_leaf01()))

        self.assertEqual(differences[0].device, "leaf01")
        self.assertEqual(differences[0].status, InventoryStatus.EXTRA)

    def test_compare_inventory_marks_different(self):
        expected = expected_inventory_from_json(EXPECTED_PAYLOAD)

        differences = compare_inventory(expected, actual_snapshot(actual_leaf01(status="offline")))

        self.assertEqual(differences[0].device, "leaf01")
        self.assertEqual(differences[0].status, InventoryStatus.DIFFERENT)


if __name__ == "__main__":
    unittest.main()
