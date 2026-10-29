# Portable Kestrel demo kit

The venue supplies an Internet uplink. pfSense, Proxmox administration, the
dashboard, and stored data use addresses inside the kit.

| Component | Address/path |
| --- | --- |
| pfSense LAN/DNS | `10.10.10.1` |
| Proxmox management | `https://10.10.10.2:8006` |
| Kestrel VM | `10.10.10.200` |
| Dashboard on the demo laptop | `http://127.0.0.1:3000` through SSH |
| Omada uplink | Existing DHCP address on `10.10.10.0/24` |

The Omada router retains its current routing/Wi-Fi configuration. NAT still
combines wireless clients under its uplink address; portability does not fix
per-device attribution.

## Validation recorded October 29, 2026

The operator confirmed the private-side network cutover and readiness checks.
After restarting the ThinkPad and reconnecting the laptop to Omada Wi-Fi, the
operator confirmed that the dashboard worked through the SSH tunnel.

With the built-in Ethernet uplink disconnected and the USB Ethernet connection
retained, the operator reported every local readiness check passed, **1,411
stored events**, and `Venue Internet: unavailable; local readiness passed`.
This checks local DNS, fresh syslog ingestion, database integrity, and
authenticated dashboard access. These final results were reported by the
operator; the workstation running Codex cannot reach the private network after
cutover. A move to a different venue uplink and a Wi-Fi-only uplink have not
been tested.

## Cabling and startup

1. Connect the venue Ethernet to the ThinkPad's built-in Ethernet port (`nic0`).
2. Keep the USB Ethernet adapter connected to the Omada WAN port used in the lab.
3. Power the router and ThinkPad. pfSense VM 200 starts before Kestrel VM 201;
   Docker and the private dashboard relay start automatically. Allow about two
   minutes for the boot-time resolver logging checks.
4. Join the Omada Wi-Fi from the demo laptop. Its network remains under your
   control even when the venue addressing changes.

After the confirmed host migration, `vmbr0` has no host IPv4 address or default
gateway, and host IPv6 is disabled on that bridge. This does not disable the
bridge's Layer 2 forwarding to pfSense WAN. `vmbr1` holds Proxmox's private
management address and the host default route/DNS points to pfSense. The saved
Proxmox hostname mapping uses `10.10.10.2`. The bridge ports and guest NIC
attachments remain unchanged.

pfSense WAN uses DHCP and automatic outbound NAT. Its portable rules allow
local resolver access, block the currently connected WAN subnet and private
upstream destinations, and block routed guest IPv6. Local administration remains
available on the private network and requires its normal administrator login.
The old exception to `192.168.0.67` is removed. Upstream private-network blocking
on WAN is disabled because venue uplinks commonly supply private addresses.

## Dashboard access

On the Wi-Fi-connected laptop, keep this command running in PowerShell:

```powershell
ssh -N -L 3000:127.0.0.1:13000 root@10.10.10.2
```

Authenticate to Proxmox locally, then open `http://127.0.0.1:3000` and enter the
separate Kestrel dashboard credentials. On first connection, independently check
the Proxmox fingerprint:
`SHA256:VihunH6G5rY9yDjFDM1AQf9Id1Weu4AFV6HBHZnrh1Q`.
`scripts/Open-KestrelDemo.ps1` provides the same tunnel with the public host key
pinned, optional `-IdentityFile`, and a configurable local port. It contains no
private key or password. Copy that helper to the demo laptop for reuse.

The VM reverse tunnel connects to `10.10.10.2` and exposes only Proxmox loopback
port 13000. The dashboard remains on VM localhost. Neither hop requires the
venue to forward a port or discover a venue-side management address.

## Readiness and logging recovery

In the Proxmox node's Shell:

```sh
/usr/local/sbin/kestrel-demo-check
```

This shows migration phase and VM states, checks the private relay, sends a real
DNS query for a unique `.invalid` name to pfSense, verifies its appearance in
Kestrel, checks SQLite and authenticated dashboard access, then reports Internet
availability separately. The local check needs no public DNS or Internet. These
operational probe requests appear in DNS counts.

The saved pfSense boot command reconstructs its PHP logging helper from content
embedded in `config.xml` and launches it with FreeBSD's daemon facility. The
helper checks local query logging after a delay and again a minute later. It
reapplies saved resolver settings only when logging is stale; DHCP/routing are
not restarted. Status is in `/var/log/kestrel-logging-check.log`. The source and
installer are `deploy/pfsense_logging_check.php` and
`deploy/configure-pfsense-portable.php`; the installer defaults to a dry run and
saves a private on-firewall configuration backup before applying.

If syslog is restarted later during a running demo, rerun the readiness check.
Manual resolver reapply remains available as documented in `deployment.md`.

## Staged host migration and recovery

The installed `/usr/local/sbin/kestrel-proxmox-portable` tool is scoped to the
verified standalone host, bridge names, and original management addressing. It
refuses clustered hosts and unexpected configuration. Originals are saved in
root-only `/var/lib/kestrel-portability/state.json`.

`stage` probes the proposed address for conflicts, adds `10.10.10.2`, and keeps
the home management path and route. Verify Proxmox login and the SSH dashboard
tunnel from Omada Wi-Fi before continuing.

From the **private-side** Proxmox node Shell:

```sh
/usr/local/sbin/kestrel-proxmox-portable commit
```

This arms a five-minute rollback, applies the portable host settings, and removes
the home-only IPv4 address. Refresh the private-side Proxmox page, verify the
dashboard tunnel, and then confirm from the same node Shell:

```sh
/usr/local/sbin/kestrel-proxmox-portable confirm
/usr/local/sbin/kestrel-demo-check
```

Confirmation cancels rollback. If confirmation does not arrive, rollback restores
the home management path while retaining the staged private address. Do not
reboot during the confirmation window. `status` shows the current phase;
`rollback` restores the staged two-address configuration manually. A safe
shutdown/restart test should follow confirmation before traveling.

## Offline use, Wi-Fi uplinks, and limits

Cached Docker images, volumes, and the web assets live on the ThinkPad; startup
does not pull Git or rebuild images. The [CPU classifier deployment guide](ml-deployment.md)
documents the transferred lookup data/model and its offline ThinkPad installer.
The operator confirmed its deployment checks passed on October 29, 2026. New
requests use eligible exact lookup matches, then CPU ML fallback; low-confidence
predictions remain Unknown. Stored analytics, model inference, and local DNS
probes work offline; ordinary browsing needs an Internet uplink.

For a Wi-Fi-only venue, use an external Wi-Fi-to-Ethernet client/travel adapter
ahead of the ThinkPad WAN port. Keep the Omada providing the demo Wi-Fi. That
adapter requires its own venue SSID/authentication setup; no such hardware has
been installed or tested here. See [TP-Link client-mode guidance](https://www.tp-link.com/fr/support/faq/2031/).

Captive portals, enterprise authentication, and an upstream subnet overlapping
the demo LAN can require extra configuration. For a powered-on move between
networks, pfSense's virtual WAN may need DHCP release/renew because a physical
cable change need not appear as a virtual link change. The predictable procedure
is to attach the uplink before boot. Shut down Proxmox cleanly before removing
power; disconnecting Ethernet alone does not require shutting down.

Boot-command support is documented by [Netgate](https://docs.netgate.com/pfsense/en/latest/development/boot-commands.html).
