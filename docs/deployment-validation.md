# Lab deployment record — October 20, 2026

## Deployed application

- Ubuntu 24.04 LTS VM **201 / kestrel**, 2 vCPUs, 1536 MB RAM, 32 GB disk.
- One NIC on **vmbr1**, static **10.10.10.200/24**, gateway/DNS **10.10.10.1**.
  Three ARP duplicate-address probes received no responses before assignment.
- Source at `/opt/kestrel`; Flask and SQLite retain the repository architecture.
  Web and collector run as non-root Docker Compose services with separate
  persistent database and collector-spool volumes.
- Final image `kestrel:local`:
  `sha256:7f29846248141003bc96aab5df10ee60002148d1aa0bf057d7da4759604f1cb0`.
  Source is the deployment working tree based on commit
  `d2c2cd35fbfb0473e0052698ecb65faac813f894`; these changes are not committed.
- **34 runtime tests passed locally and all 34 passed in Docker on Ubuntu**,
  including the final real-format parser fixtures. Final image build and
  Compose health checks passed after host recovery.

## Real DNS and access verification

- pfSense query logging and DNS-only remote syslog forwarding are saved in its
  native configuration. Its actual format is
  `[PID:THREAD] query: CLIENT DOMAIN TYPE CLASS`, without an `info:` prefix.
- A controlled VM lookup of `example.com` stored separate A and AAAA records
  with client **10.10.10.200**, sender **10.10.10.1**, source `pfsense-unbound`,
  and timestamp provenance `syslog`. This passed again after recovery, with
  **535 events** stored and fresh requests present in the live API summary.
- The administrator ran `nslookup example.org 10.10.10.1` on the ER706W Wi-Fi.
  Both record types arrived under **10.10.10.100**, confirming that the current
  NAT or DNS-forwarding path collapses wireless-client attribution.
- Authenticated dashboard and API access passed on the administrator's computer
  at **http://127.0.0.1:3000**. Unauthenticated event requests returned 401.
  The VM dashboard binds to localhost, passes through a dedicated reverse SSH
  relay on Proxmox loopback port 13000, then an administrator SSH tunnel.
- Dashboard credentials and the local tunnel helper are private ignored files:
  `.local/dashboard-access.txt` and `.local/Open-Kestrel.ps1`. Where required,
  run the helper with PowerShell's process-only `-ExecutionPolicy Bypass -File`
  option; no permanent execution-policy change was made.
- Daily seven-day retention and the collector's Docker firewall restriction to
  pfSense are enabled. Retained raw syslog payloads were **0**.
- Guest access to home-side Proxmox TCP 8006 succeeded before isolation and
  failed afterward, including after recovery. The service-VM-only TCP 22 relay
  exception, public HTTPS, and pfSense DNS remained reachable. No IPv6 default
  route was present; a LAN firewall rule blocks routed guest IPv6.

## Infrastructure and recovery

Proxmox management remains **192.168.0.67**, gateway **192.168.0.2**. vmbr0 and
the host management addressing were preserved. vmbr1 has no host IPv4 address
or default gateway. pfSense VM **200** runs pfSense **2.9.0** / Unbound **1.26.1**,
WAN **192.168.0.154**, LAN **10.10.10.1**, with a UTC resolver clock. Its actual
saved DHCP pool is **10.10.10.100–10.10.10.199**. The 6.7 GiB host could not
accommodate the handoff's proposed 8 GB application VM.

During final verification the host stopped responding to SSH and web management;
the administrator also observed no display signal and restarted it physically.
The previous journal ends without a recorded orderly shutdown, kernel panic, or
out-of-memory failure. **The outage cause remains unconfirmed.** Relay retries
appear near the journal end; their presence does not establish causation.

After restart, VM 201 was running; pfSense VM 200 and the existing webserver CT
100 were started to restore their prior running state. SQLite integrity returned
**ok**, with **532 saved events** before further verification. Host storage was
active, about 1.9 GiB RAM was available, swap use was zero, and no current-boot
critical kernel messages were recorded. Temporary HTTP staging on port 8010 was
absent and its stale PID marker was removed.

Fresh DNS still resolved, but resolver logging had stopped after boot despite
saved logging options and a running syslog daemon. Reapplying the saved resolver
configuration with `services_unbound_configure(false)` restored actual local and
remote query logs; DHCP and routing were not restarted. A stale logging socket
is suspected from this behavior, but its exact boot trigger is unconfirmed.
**After another firewall reboot or syslog restart, verify a fresh query reaches
Kestrel; if not, reapply/restart DNS Resolver and verify again.** No automatic
firewall-restart workaround was installed. Historical pfSense reports describe
similar symptoms, but do not prove the same defect on this release:
[Netgate issue 6915](https://redmine.pfsense.org/issues/6915).

Startup is now enabled for VM 200 at order 10, then VM 201 at order 20, with
shutdown in reverse order. CT 100 was not repurposed or reconfigured. The relay
account allows only remote TCP forwarding to loopback port 13000, disables Unix
socket forwarding, and uses server keepalives to expire dead sessions. The
script verified identical effective administrator SSH settings before reloading
SSH. No second host reboot was performed to test startup ordering.

## Remaining limits

No generated classifier dataset or trained model is in this checkout. Production
events therefore use **Unknown** until the existing dataset is built/imported.
Lookup and optional ML behavior were tested with isolated fixtures; these are
not production category labels. DNS counts do not measure bandwidth, visits,
time spent, or people. Encrypted/external DNS and caches also limit coverage.

The **Omada ER706W AX3000** configuration remained unchanged. TP-Link support
states there is no official AP-only mode for this model:
[manufacturer support response](https://community.tp-link.com/en/home/forum/topic/800062).
Per-device wireless attribution needs a separately verified topology change.

UDP syslog cannot guarantee delivery before receipt. The durable queue retries
HTTP delivery with a stable UID after receipt; UDP duplicates can count twice.
Sender filtering is not cryptographic authentication. A dedicated services
segment and tighter pfSense management access remain future hardening work.

Private full pfSense backups remain on the firewall, including
`/cf/conf/kestrel-before-dns-20261020T224248.xml` and
`/cf/conf/kestrel-before-isolation-20261020T230239.xml`. They contain sensitive
configuration and must stay outside the repository.
