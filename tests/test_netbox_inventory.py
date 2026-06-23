import unittest

from network_state_orchestrator import InvalidNetBoxInventory, collect_netbox_inventory, snapshot_from_netbox_devices


DEVICE_PAYLOAD = {
    "count": 1,
    "results": [
        {
            "id": 42,
            "name": "leaf01",
            "status": {"value": "active", "label": "Active"},
            "site": {"name": "lab-dc1", "slug": "lab-dc1"},
            "role": {"name": "Leaf Switch", "slug": "leaf-switch"},
            "device_type": {
                "model": "vEOS-lab",
                "slug": "veos-lab",
                "manufacturer": {"name": "Arista", "slug": "arista"},
            },
        }
    ],
}


class FakeNetBoxClient:
    def __init__(self, devices_payload):
        self.devices_payload = devices_payload
        self.devices_calls = 0

    def devices(self):
        self.devices_calls += 1
        return self.devices_payload


class NetBoxInventorySnapshotTest(unittest.TestCase):
    def test_snapshot_converts_raw_netbox_device_json_to_owned_state(self):
        snapshot = snapshot_from_netbox_devices(DEVICE_PAYLOAD)

        self.assertEqual(len(snapshot.devices), 1)
        device = snapshot.device_map()["leaf01"]
        self.assertEqual(device.id, 42)
        self.assertEqual(device.name, "leaf01")
        self.assertEqual(device.status, "active")
        self.assertEqual(device.site, "lab-dc1")
        self.assertEqual(device.role, "Leaf Switch")
        self.assertEqual(device.device_type, "vEOS-lab")
        self.assertEqual(device.manufacturer, "Arista")

    def test_collect_inventory_reads_devices_once_and_returns_owned_state(self):
        client = FakeNetBoxClient(DEVICE_PAYLOAD)

        snapshot = collect_netbox_inventory(client)

        self.assertEqual(client.devices_calls, 1)
        self.assertEqual(snapshot.devices[0].name, "leaf01")
        self.assertEqual(snapshot.devices[0].site, "lab-dc1")

    def test_snapshot_rejects_payload_without_results_list(self):
        with self.assertRaises(InvalidNetBoxInventory):
            snapshot_from_netbox_devices({"count": 0})

    def test_snapshot_rejects_device_missing_required_field(self):
        payload = {
            "count": 1,
            "results": [
                {
                    "id": 42,
                    "name": "leaf01",
                    "status": "active",
                    "site": {"name": "lab-dc1"},
                    "device_type": {"model": "vEOS-lab"},
                }
            ],
        }

        with self.assertRaises(InvalidNetBoxInventory) as error:
            snapshot_from_netbox_devices(payload)

        self.assertIn("role", str(error.exception))


if __name__ == "__main__":
    unittest.main()
