# NetBox Source-of-Truth Data Model

This is the intended-state data model the orchestrator pushes to real gear. NetBox
owns approved intent; code renders that intent to device config, previews the diff,
requires confirmation, pushes, and verifies.

Canonical machine-readable schema: [`data/lab_sot.json`](../data/lab_sot.json).
Visual map: [`docs/data-model-diagram.html`](data-model-diagram.html).

## Scope and disposition (avoid competing intent stores)

This project's thesis is *one* source of truth, so the relationship between intent
files is stated explicitly rather than left to drift:

| File | Device universe | Status |
|---|---|---|
| `data/netbox_seed.json` | `leaf01` (Arista vEOS) | **Original proven slice** — create-only seed, tested. Keep green. |
| `data/expected_inventory.json` | `leaf01` | **Original proven slice** — inventory reconciliation, tested. Keep green. |
| `data/lab_sot.json` | `r1`, `r2` (FRR) | **Forward design target** — richer intent for the render→push phase. Not yet consumed by code. |

`leaf01` proved the read/seed/reconcile mechanics against an abstract device.
`r1`/`r2` is the next slice because the simple-bgp Containerlab routers are the only
gear code can actually push to today. `lab_sot.json`'s device list will subsume
`expected_inventory.json` once the loader understands interfaces, IPs, ASNs, and
local context data — at that point the old file is superseded, not competing.

## Two locked decisions

1. **Target the real FRR `r1`/`r2` lab**, not an abstract fabric, so the pipeline is
   end-to-end testable against gear that exists.
2. **BGP intent lives in NetBox device *local context data*** (the `local_context_data`
   field on a device — a JSON blob), not the `netbox-bgp` plugin. Zero plugin install
   in the netbox-docker stack; the renderer reads `device.local_context_data["bgp"]`.
   Graduate to the plugin later if a clickable BGP UI is wanted.

   > Terminology: NetBox also has standalone **Config Context** objects (with weight and
   > site/role/platform assignment rules). We are using **local context data** — the
   > per-device override field — which is simpler and explicit. Don't conflate the two.

## Object tiers

| Tier | NetBox app | Objects |
|---|---|---|
| Foundation | DCIM | Site, Manufacturer, Platform, Device Role, Device Type |
| Devices | DCIM | Device (`r1`, `r2`) |
| Interfaces | DCIM | Interface (`eth0`, `lo`) |
| Addressing | IPAM | RIR, ASN, Prefix, IP Address |
| Intent | DCIM field | Device `local_context_data.bgp` |

## Naming conventions

The hard rule is that names must map to **real gear**, or config render/push silently
targets the wrong thing.

| Object | Convention | Lab values | Why load-bearing |
|---|---|---|---|
| Device name | lowercase; **must equal the Containerlab node short-name** | `r1`, `r2` | Push adapter targets `clab-simple-bgp-<name>` |
| Interface name | **exact OS name**, never a pretty alias | `eth0`, `lo` | Renderer emits `interface eth0`; a renamed port no-ops |
| Slugs | `[a-z0-9-]+`, lowercase-hyphen | `lab-dc1`, `frr`, `rfc6996-private` | NetBox enforces it |
| Site | `<purpose>-<n>` | `lab-dc1` | — |
| Platform | vendor-os token; drives which renderer/template runs | `frr` | Tells the pipeline which config dialect to emit |

## Allowed values

| Field | Allowed set | Lab default |
|---|---|---|
| Device `status` | NetBox builtin: `active`, `planned`, `staged`, `offline`, `decommissioning` | `active` |
| Interface `type` | `virtual` for Containerlab veth + loopback | `virtual` |
| Interface `enabled` | `true` / `false` | `true` |
| ASN | private range 64512–65534 only | `65001`, `65002` |

## Value conventions (derivable, not arbitrary)

- **Loopback:** `10.255.<n>.<n>/32` → `r1` `10.255.1.1/32`, `r2` `10.255.2.2/32`. This is
  both the advertised network and the BGP router-id.
- **Peering / P2P:** Containerlab mgmt bridge `172.20.20.0/24`, `r1` `.11`, `r2` `.12`
  (matches `labs/simple-bgp`).
- **Router-id = loopback IP** (deterministic).
- **One eBGP session**; neighbor = the other router's `eth0` address.

## Known seeding dependencies (so "render-ready" isn't overclaimed)

Every field maps to an FRR `vtysh` line, but the eventual seeder must respect NetBox
foreign-key ordering before any of this loads cleanly:

- **ASN requires an RIR.** NetBox `ipam.ASN` has a required `rir` FK and ships no
  "private" RIR. The seeder must create an RIR first (here: `RFC 6996 Private`, flagged
  `is_private`), then the ASNs.
- **IP assignment is its own object.** An interface IP is an `ipam.IPAddress` bound to the
  interface via `assigned_object`; the `/32` loopback is also set as the device
  `primary_ip4`.
- **Manufacturer before Device Type; Site/Role/Type before Device** — the existing
  `netbox_seed.py` already encodes this lookup-before-create ordering for the leaf01 tier.

## Next build step

Extend the seed loader to understand the `lab_sot.json` tiers (RIR → ASN → Prefix →
Device → Interface → IPAddress → local context data), keeping the same
preview / explicit-apply / readback-verify safety model the leaf01 path uses.
