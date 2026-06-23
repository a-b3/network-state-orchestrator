# Simple BGP Containerlab

Two FRRouting containers form one eBGP session over a point-to-point link.
Each router advertises its loopback address.

```text
          AS 65001                    AS 65002
      loopback 10.255.1.1/32      loopback 10.255.2.2/32

        r1 eth0 ---------------- r2 eth0
      172.20.20.11             172.20.20.12
```

## Start

From PowerShell:

```powershell
wsl -d Ubuntu -u root -- systemctl start docker
wsl -d Ubuntu -- bash -lc 'cd /mnt/d/projects/network/network-state-orchestrator/labs/simple-bgp && clab deploy -t simple-bgp.clab.yml --skip-labdir-acl'
```

## Check

```powershell
wsl -d Ubuntu -- bash -lc 'docker exec clab-simple-bgp-r1 vtysh -c "show bgp summary"'
wsl -d Ubuntu -- bash -lc 'docker exec clab-simple-bgp-r1 vtysh -c "show ip bgp"'
wsl -d Ubuntu -- bash -lc 'docker exec clab-simple-bgp-r1 ping -c 3 10.255.2.2'
wsl -d Ubuntu -- bash -lc 'docker exec clab-simple-bgp-r2 ping -c 3 10.255.1.1'
```

Expected learning signal:

- `show bgp summary` should show one established neighbor.
- `show ip bgp` on `r1` should show `10.255.2.2/32`.
- `show ip bgp` on `r2` should show `10.255.1.1/32`.
- Pings to the far loopback should work after BGP converges.

Give FRR roughly 30-60 seconds after deploy before judging BGP state. During
startup, the neighbor can briefly show `Idle` or `Active` before it reaches
`Established`.

## Delete

```powershell
wsl -d Ubuntu -- bash -lc 'cd /mnt/d/projects/network/network-state-orchestrator/labs/simple-bgp && clab destroy -t simple-bgp.clab.yml --cleanup'
```

## Troubleshooting

This first lab peers over the Containerlab management bridge (`eth0`) because it
is the most reliable disposable setup on this Windows/WSL host. If BGP stays
`Idle` or `Active`, confirm both containers are still on the `clab` network:

```powershell
wsl -d Ubuntu -- docker exec clab-simple-bgp-r1 ip -br addr
wsl -d Ubuntu -- docker exec clab-simple-bgp-r2 ip -br addr
```

If the addresses are wrong or missing, destroy and deploy the lab again.

## Commands Inside A Router

```powershell
wsl -d Ubuntu -- docker exec -it clab-simple-bgp-r1 vtysh
```

Inside `vtysh`:

```text
show interface brief
show bgp summary
show ip bgp
show ip route bgp
show running-config
```
