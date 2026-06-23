from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class InterfaceState:
    """Interface intent or observation for one network device port."""

    name: str
    enabled: bool
    description: str = ""
    vlans: tuple[int, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DeviceState:
    """Structured state for a single network device."""

    hostname: str
    interfaces: tuple[InterfaceState, ...]

    def interface_map(self) -> dict[str, InterfaceState]:
        return {interface.name: interface for interface in self.interfaces}
