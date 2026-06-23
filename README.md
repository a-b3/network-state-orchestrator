# Network State Orchestrator

Portfolio-grade network automation project for proving safe intended-state workflows:

- NetBox-style intended state as source of truth
- observed state collection through mock, lab, or device adapters
- drift detection before mutation
- dry-run preview by default
- explicit confirmation before any network/config mutation
- verification after mutation

Current phase: NetBox source-of-truth foundation. The project can read a local
NetBox API, seed missing lab source-of-truth records with explicit `--apply`,
and convert raw NetBox device JSON into project-owned inventory snapshot
objects. No real network device writes, SSH sessions, Docker changes, or config
mutations are implemented yet.

## Trust Boundaries

The project treats these as explicit trust boundaries:

- credentials and secrets
- SSH and network device sessions
- NetBox API writes
- Docker/Containerlab changes
- filesystem writes outside generated local reports
- config commit, replace, merge, or rollback actions

Mutation paths must log target, action, and payload summary; support preview/dry-run; require explicit confirmation; and verify observed state after commit.

## Quick Start

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

`tests\fixtures\mock_leaf01.py` contains a representative current-state and
intended-state pair that exercises match, different, extra, and missing drift
outcomes.

## Initial Architecture

```text
intended state source
        |
        v
  desired model  ----+
                     |
observed collector --+--> drift detector --> preview plan --> confirmation gate --> commit adapter --> verification
```

The first implementation uses in-memory mock data so the safety model and drift behavior can be tested before introducing NetBox, NAPALM, Ansible, or lab devices.

## NetBox Seed Workflow

Seed data lives in `data/netbox_seed.json`. It is intended state for the lab's
source of truth and must not contain secrets.

Preview the seed plan:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\netbox_seed.py --preview
```

Apply missing records only:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\netbox_seed.py --apply
```

The seed script uses `NetBoxClient.from_config()`, so credentials come from
`NETBOX_URL`/`NETBOX_TOKEN` or the Bitwarden item named `NetBox Local API`.
The script performs lookup-before-create and verifies readback after apply.

For Windows Docker Desktop, prefer `NETBOX_URL=http://127.0.0.1:8000` if
`localhost` connections are slow or time out.

## NetBox Inventory Snapshot

`snapshot_from_netbox_devices()` converts raw `/api/dcim/devices/` JSON into
`NetBoxInventorySnapshot` and `NetBoxDeviceRecord` objects. This keeps API
response details at the adapter boundary and gives drift/reconciliation code a
stable project-owned shape to consume.

Read the live NetBox device list as owned inventory state:

```powershell
$env:PYTHONPATH = "src"
$env:NETBOX_URL = "http://127.0.0.1:8000"
.\.venv\Scripts\python.exe scripts\netbox_inventory.py
```

Compare expected inventory to live NetBox inventory:

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe scripts\netbox_inventory_check.py
```

## Containerlab Setup

Containerlab is installed in the Ubuntu WSL2 distro and is reached from Windows
through WSL:

```powershell
wsl -d Ubuntu -- clab version
wsl -d Ubuntu -- docker version
```

Verified local tooling:

- WSL version: 2.6.3.0
- Ubuntu distro: Ubuntu 26.04 LTS
- Ubuntu WSL Docker Engine: 29.1.3
- Docker Desktop engine: 29.4.3, used for Windows-hosted stacks like NetBox
- Containerlab: 0.76.0

Keep Containerlab lab deployment behind the same safety model as the rest of the
project: generate or inspect topology intent first, preview the Docker changes,
then deploy only after an explicit confirmation gate.

Containerlab labs should use the Docker Engine running inside Ubuntu WSL, not the
Docker Desktop Windows integration. Containerlab needs local Linux bridge and
veth visibility.

## Simple BGP Lab

A disposable two-router FRRouting eBGP lab lives in
`labs/simple-bgp/README.md`. It is intended for learning Containerlab lifecycle,
FRR CLI basics, eBGP neighbor formation, route advertisement, verification, and
cleanup.

Read the lab README before deploy. `clab deploy` creates Docker containers and
networks; `clab destroy --cleanup` removes them.
