from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from network_state_orchestrator.models import DeviceState, InterfaceState


class DriftStatus(str, Enum):
    MATCH = "match"
    MISSING = "missing"
    EXTRA = "extra"
    DIFFERENT = "different"


@dataclass(frozen=True)
class Drift:
    device: str
    interface: str
    status: DriftStatus
    intended: InterfaceState | None
    observed: InterfaceState | None


def compare_interfaces(intended: DeviceState, observed: DeviceState) -> tuple[Drift, ...]:
    """Compare intended and observed interface state for one device."""

    intended_by_name = intended.interface_map()
    observed_by_name = observed.interface_map()
    all_names = sorted(set(intended_by_name) | set(observed_by_name))
    drift: list[Drift] = []

    for name in all_names:
        intended_interface = intended_by_name.get(name)
        observed_interface = observed_by_name.get(name)

        if intended_interface is None:
            status = DriftStatus.EXTRA
        elif observed_interface is None:
            status = DriftStatus.MISSING
        elif intended_interface == observed_interface:
            status = DriftStatus.MATCH
        else:
            status = DriftStatus.DIFFERENT

        drift.append(
            Drift(
                device=intended.hostname,
                interface=name,
                status=status,
                intended=intended_interface,
                observed=observed_interface,
            )
        )

    return tuple(drift)
