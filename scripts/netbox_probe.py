from network_state_orchestrator import NetBoxClient


def main() -> None:
    # Keep this script tiny: connection setup and HTTP logic live in the package
    # so tests can cover them without depending on a live NetBox instance.
    # from_config() checks env vars first, then falls back to the Bitwarden item
    # named by NETBOX_BITWARDEN_ITEM, defaulting to "NetBox Local API".
    client = NetBoxClient.from_config()
    sites = client.sites()
    devices = client.devices()

    print(f"Sites: {sites['count']}")
    for site in sites["results"]:
        print(f"- {site['name']} ({site['slug']})")

    print(f"Devices: {devices['count']}")
    for device in devices["results"]:
        print(f"- {device['name']}")


if __name__ == "__main__":
    main()
