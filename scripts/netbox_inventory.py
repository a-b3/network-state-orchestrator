from network_state_orchestrator import NetBoxClient, collect_netbox_inventory


def main() -> None:
    # This command is read-only. It converts NetBox API JSON into project-owned
    # state objects before printing so future reconciliation code is not tied to
    # raw API response shape.
    client = NetBoxClient.from_config()
    snapshot = collect_netbox_inventory(client)

    print(f"NetBox inventory devices: {len(snapshot.devices)}")
    for device in snapshot.devices:
        type_name = " ".join(part for part in (device.manufacturer, device.device_type) if part)
        print(
            "- "
            f"{device.name}: "
            f"status={device.status}, "
            f"site={device.site}, "
            f"role={device.role}, "
            f"type={type_name}"
        )


if __name__ == "__main__":
    main()
