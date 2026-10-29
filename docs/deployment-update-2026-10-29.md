# Deployment update — October 29, 2026

Later that day, the portable network cutover, host restart, and disconnected
uplink readiness test were completed. See [the portable demo guide](portable-demo.md)
for current management addresses, resolver logging recovery, and the
operator-reported final validation. The observations below describe the earlier
application deployment.

The merged Suzuko dashboard is deployed on the existing Kestrel VM 201 at
10.10.10.200. Production application source is commit **a210cb8** from
`integration/suzuko-dashboard`. Both services now use `kestrel:a210cb8`, with
image ID `sha256:326814e469e821c4f49192b8400e510906f1a302fd7ad1f10d1a5d5ed1e99e7f`.
The image tag is saved in the private VM `.env` so later Compose operations
select the deployed version.

## Validation

- Proxmox, pfSense VM 200, and Kestrel VM 201 were running after the user's host
  restart. Existing CT 100 was stopped and was left unchanged.
- All **44 runtime tests passed inside the new Linux image before activation**.
  Six dashboard JavaScript tests and a headless Edge smoke test passed during
  merge validation on the workstation.
- Production web health, authenticated `/` and `/dashboard`, all seven read
  APIs, and rejection of unauthenticated dashboard requests passed. The local
  administrator tunnel was reopened at **http://127.0.0.1:3000**; deployed
  JavaScript and recent classifications were checked through that tunnel.
- Database integrity returned `ok`. The database and spool volume names were
  unchanged across container replacement. No database restore was needed.
- Fresh controlled `example.com` A and AAAA events reached Kestrel with client
  10.10.10.200 and sender 10.10.10.1. The collector queue drained to zero.
- Guest access to home-side Proxmox TCP 8006 remained blocked; the service-VM SSH
  exception, public HTTPS, and pfSense DNS worked. Collector firewall, retention
  timer, and dashboard relay were active.

## Reboot and retention findings

The persistent daily retention timer ran at **07:57:12 UTC**, deleting **960 DNS
events** older than the configured seven days. This was recorded in the service
journal before the new application was activated. Those expired records were
already captured in the verified pre-deployment backup; live history then began
with fresh resolver traffic. Retention policy was not changed.

As observed on the previous reboot, pfSense resolved DNS but stopped producing
query logs despite saved logging options. Reapplying its saved resolver
configuration with `services_unbound_configure(false)` restored local and remote
query logging. This briefly restarted DNS, leaving DHCP and routing running.
Automatic recovery of this logging issue after another reboot remains unproven;
verify a fresh query after reboot as described in the deployment guide.

pfSense's DHCP WAN address is now **192.168.0.158**; its LAN remains 10.10.10.1.
Router mode and the existing NAT attribution limitation are unchanged. No
classifier dataset or model was added, so production lookup misses remain Unknown.

## Private rollback material

On the VM, `/opt/kestrel/backups/before-a210cb8-20261029T075519Z` contains a
verified SQLite backup of the 960 prior events, a source archive, the previous
image ID/tag, and a private environment backup. The directory is mode 0700 and
credential/database files are mode 0600. Do not commit or publish its contents.
The old Docker image was tagged and retained. The release directory path is also
saved in `/opt/kestrel/backups/latest-a210cb8`.

Activation had automatic rollback for failed health/API checks. For a later
application rollback, restore the saved private environment file and run
`docker compose up --no-build -d --wait` from `/opt/kestrel`; the old image is
still available and the same volumes are reused. Restore the SQLite backup only
as a separate deliberate recovery operation, since doing so replaces newer data.
