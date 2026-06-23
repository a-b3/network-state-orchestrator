from network_state_orchestrator import DeviceState, InterfaceState


INTENDED_LEAF01 = DeviceState(
    hostname="leaf01",
    interfaces=(
        InterfaceState(
            name="Ethernet1/1",
            enabled=True,
            description="uplink-to-core01",
            vlans=(10, 20, 30),
        ),
        InterfaceState(
            name="Ethernet1/2",
            enabled=True,
            description="server-a",
            vlans=(10,),
        ),
        InterfaceState(
            name="Ethernet1/3",
            enabled=False,
            description="unused",
            vlans=(),
        ),
        InterfaceState(
            name="Ethernet1/5",
            enabled=True,
            description="server-b",
            vlans=(20,),
        ),
    ),
)


CURRENT_LEAF01 = DeviceState(
    hostname="leaf01",
    interfaces=(
        InterfaceState(
            name="Ethernet1/1",
            enabled=True,
            description="uplink-to-core01",
            vlans=(10, 20),
        ),
        InterfaceState(
            name="Ethernet1/2",
            enabled=True,
            description="server-a",
            vlans=(10,),
        ),
        InterfaceState(
            name="Ethernet1/3",
            enabled=True,
            description="unused",
            vlans=(),
        ),
        InterfaceState(
            name="Ethernet1/4",
            enabled=True,
            description="unexpected-lab-host",
            vlans=(999,),
        ),
    ),
)
