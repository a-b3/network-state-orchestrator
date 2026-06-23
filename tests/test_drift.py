import unittest

from network_state_orchestrator import DeviceState, DriftStatus, InterfaceState, compare_interfaces
from tests.fixtures.mock_leaf01 import CURRENT_LEAF01, INTENDED_LEAF01


class DriftDetectionTest(unittest.TestCase):
    def test_compare_interfaces_marks_matches_and_differences(self):
        intended = DeviceState(
            hostname="leaf01",
            interfaces=(
                InterfaceState(name="Ethernet1/1", enabled=True, description="server-a", vlans=(10,)),
                InterfaceState(name="Ethernet1/2", enabled=False, description="unused", vlans=()),
            ),
        )
        observed = DeviceState(
            hostname="leaf01",
            interfaces=(
                InterfaceState(name="Ethernet1/1", enabled=True, description="server-a", vlans=(10,)),
                InterfaceState(name="Ethernet1/2", enabled=True, description="unused", vlans=()),
                InterfaceState(name="Ethernet1/3", enabled=True, description="unexpected", vlans=(20,)),
            ),
        )

        drift = {item.interface: item for item in compare_interfaces(intended, observed)}

        self.assertEqual(drift["Ethernet1/1"].status, DriftStatus.MATCH)
        self.assertEqual(drift["Ethernet1/2"].status, DriftStatus.DIFFERENT)
        self.assertEqual(drift["Ethernet1/3"].status, DriftStatus.EXTRA)

    def test_mock_leaf01_config_covers_drift_cases(self):
        drift = {item.interface: item for item in compare_interfaces(INTENDED_LEAF01, CURRENT_LEAF01)}

        self.assertEqual(drift["Ethernet1/1"].status, DriftStatus.DIFFERENT)
        self.assertEqual(drift["Ethernet1/2"].status, DriftStatus.MATCH)
        self.assertEqual(drift["Ethernet1/3"].status, DriftStatus.DIFFERENT)
        self.assertEqual(drift["Ethernet1/4"].status, DriftStatus.EXTRA)
        self.assertEqual(drift["Ethernet1/5"].status, DriftStatus.MISSING)


if __name__ == "__main__":
    unittest.main()
