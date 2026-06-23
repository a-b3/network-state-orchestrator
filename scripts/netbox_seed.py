import argparse
from pathlib import Path

from network_state_orchestrator import NetBoxClient
from network_state_orchestrator.netbox_seed import NetBoxSeeder, load_seed_file


DEFAULT_SEED_FILE = Path("data/netbox_seed.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview or apply the NetBox lab seed data.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true", help="Read NetBox and show what would change.")
    mode.add_argument("--apply", action="store_true", help="Create missing NetBox records, then verify them.")
    parser.add_argument(
        "--seed-file",
        type=Path,
        default=DEFAULT_SEED_FILE,
        help=f"Seed JSON path. Defaults to {DEFAULT_SEED_FILE}.",
    )
    args = parser.parse_args()

    # The seed file contains intended source-of-truth records. It should not
    # contain secrets. Secrets come from env vars or Bitwarden via from_config().
    seed_data = load_seed_file(args.seed_file)
    client = NetBoxClient.from_config()
    seeder = NetBoxSeeder(client)

    if args.preview:
        result = seeder.preview(seed_data)
    else:
        # REVIEW-HIGH: --apply is the explicit confirmation gate for NetBox API
        # writes. The seeder still performs lookup-before-create and readback
        # verification, but this flag is what allows mutation at all.
        result = seeder.apply(seed_data)

    print(f"NetBox seed {result.mode}: {result.created_count()} create, {result.skipped_count()} skip")
    for action in result.actions:
        print(f"- {action.action.upper()} {action.object_type} {action.name}: {action.detail}")


if __name__ == "__main__":
    main()
