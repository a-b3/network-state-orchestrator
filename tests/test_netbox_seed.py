import unittest

from network_state_orchestrator.netbox_seed import InvalidSeedData, NetBoxSeeder, validate_seed_data


SEED_DATA = {
    "site": {"name": "lab-dc1", "slug": "lab-dc1"},
    "manufacturer": {"name": "Arista", "slug": "arista"},
    "device_role": {"name": "Leaf Switch", "slug": "leaf-switch", "color": "2196f3"},
    "device_type": {"model": "vEOS-lab", "slug": "veos-lab"},
    "device": {"name": "leaf01", "status": "active"},
}


class FakeNetBoxClient:
    """In-memory fake for NetBoxClient.

    The seeder only needs find_one() and post(). This fake records POST payloads
    so tests can prove apply mode sends the right data without touching NetBox.
    """

    def __init__(self, existing=None):
        self.existing = existing or {}
        self.posts = []
        self.next_id = 100

    def find_one(self, path, query):
        key = (path, tuple(sorted(query.items())))
        return self.existing.get(key)

    def post(self, path, payload):
        self.posts.append((path, payload))
        created = dict(payload)
        created["id"] = self.next_id
        self.next_id += 1

        # Store the new object under the same lookup key the seeder uses later.
        if path == "/api/dcim/sites/":
            query = {"slug": created["slug"]}
        elif path == "/api/dcim/manufacturers/":
            query = {"slug": created["slug"]}
        elif path == "/api/dcim/device-roles/":
            query = {"slug": created["slug"]}
        elif path == "/api/dcim/device-types/":
            query = {"slug": created["slug"]}
        elif path == "/api/dcim/devices/":
            query = {"name": created["name"]}
        else:
            raise AssertionError(f"Unexpected path: {path}")

        key = (path, tuple(sorted(query.items())))
        self.existing[key] = created
        return created


class NetBoxSeederTest(unittest.TestCase):
    def test_validate_seed_data_requires_sections(self):
        incomplete = dict(SEED_DATA)
        del incomplete["device"]

        with self.assertRaises(InvalidSeedData):
            validate_seed_data(incomplete)

    def test_preview_reports_creates_without_posting(self):
        client = FakeNetBoxClient()
        seeder = NetBoxSeeder(client)

        result = seeder.preview(SEED_DATA)

        self.assertEqual(result.mode, "preview")
        self.assertEqual(result.created_count(), 5)
        self.assertEqual(result.skipped_count(), 0)
        self.assertEqual(client.posts, [])

    def test_preview_reports_skips_for_existing_records(self):
        existing = {
            ("/api/dcim/sites/", (("slug", "lab-dc1"),)): {"id": 1, "name": "lab-dc1"},
            ("/api/dcim/manufacturers/", (("slug", "arista"),)): {"id": 2, "name": "Arista"},
            ("/api/dcim/device-roles/", (("slug", "leaf-switch"),)): {"id": 3, "name": "Leaf Switch"},
            ("/api/dcim/device-types/", (("slug", "veos-lab"),)): {"id": 4, "model": "vEOS-lab"},
            ("/api/dcim/devices/", (("name", "leaf01"),)): {"id": 5, "name": "leaf01"},
        }
        client = FakeNetBoxClient(existing=existing)
        seeder = NetBoxSeeder(client)

        result = seeder.preview(SEED_DATA)

        self.assertEqual(result.created_count(), 0)
        self.assertEqual(result.skipped_count(), 5)
        self.assertEqual(client.posts, [])

    def test_apply_creates_dependencies_before_device(self):
        client = FakeNetBoxClient()
        seeder = NetBoxSeeder(client)

        result = seeder.apply(SEED_DATA)

        self.assertEqual(result.mode, "apply")
        self.assertEqual(result.created_count(), 5)
        self.assertEqual(
            [path for path, payload in client.posts],
            [
                "/api/dcim/sites/",
                "/api/dcim/manufacturers/",
                "/api/dcim/device-roles/",
                "/api/dcim/device-types/",
                "/api/dcim/devices/",
            ],
        )

        device_type_payload = client.posts[3][1]
        device_payload = client.posts[4][1]

        # The device type must point at the manufacturer ID created/read earlier.
        self.assertEqual(device_type_payload["manufacturer"], 101)

        # The device payload uses IDs for its foreign-key relationships. This is
        # how NetBox knows which site, role, and device type leaf01 belongs to.
        self.assertEqual(device_payload["site"], 100)
        self.assertEqual(device_payload["role"], 102)
        self.assertEqual(device_payload["device_type"], 103)
        self.assertEqual(device_payload["status"], "active")


if __name__ == "__main__":
    unittest.main()
