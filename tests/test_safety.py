import unittest

from network_state_orchestrator import CommitRequest, MutationDenied


class CommitRequestSafetyTest(unittest.TestCase):
    def test_unconfirmed_mutation_is_denied(self):
        request = CommitRequest(
            target="leaf01",
            action="merge_config",
            payload_summary="shutdown Ethernet1/2",
        )

        with self.assertRaises(MutationDenied):
            request.require_confirmation()

    def test_confirmed_mutation_passes_confirmation_gate(self):
        request = CommitRequest(
            target="leaf01",
            action="merge_config",
            payload_summary="shutdown Ethernet1/2",
            confirmed=True,
        )

        request.require_confirmation()


if __name__ == "__main__":
    unittest.main()
