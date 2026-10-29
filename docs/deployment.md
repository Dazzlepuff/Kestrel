# Proxmox / pfSense deployment

For the portable management addresses and cutover procedure, use the
[portable demo guide](portable-demo.md). The dated host facts below describe
the original home-network deployment.

## What the repository actually runs

Flask serves HTML/CSS/JavaScript and JSON analytics APIs. SQLite stores DNS
events, classification results, and imported domain data. The classifier uses
eligible exact domain matches, then an optional exported PyTorch model, then
Unknown. No generated dataset or trained model is checked in. PostgreSQL,
React, and a separate frontend server are not dependencies of this application.

The deployment preserves this implementation. Two containers use the same
versioned image: Gunicorn/Flask and a UDP Unbound collector. Each has a separate
persistent volume. There is no database network port. The collector queues
accepted messages before posting to the internal authenticated ingestion API.
The live page polls the existing category, domain, client, hourly, and alert APIs.

## Verified host facts (2026-10-20)

- Proxmox: `192.168.0.67`, version 9.1.1; management gateway **192.168.0.2**
  (the handoff's 192.168.0.1 was an assumption).
- `vmbr0`: `nic0`, management IPv4 `192.168.0.67/24`.
- `vmbr1`: `enx00051b6736ec`, no host IPv4 or gateway.
- pfSense: VM 200, 2 vCPUs, 2048 MB, 20 GB; WAN on vmbr0, LAN on vmbr1.
- Existing web server: CT 100, 512 MB, 8 GB. Do not repurpose it.
- Host: 8 logical CPUs, 6.7 GiB RAM, 2.6 GiB available at inspection.
- Use **2 vCPUs, 1536 MB RAM, 32 GB disk** for Kestrel's lookup-only runtime.
  Train ML elsewhere; measure capacity before enabling model inference here.

The saved pfSense configuration and its DHCP lease to Kestrel confirmed the
pool is **10.10.10.100–10.10.10.199**. Kestrel uses the ARP-conflict-checked static
address **10.10.10.200** on vmbr1 only. The router is a TP-Link Omada **ER706W
AX3000**. A controlled Wi-Fi lookup was observed as **10.10.10.100**, its WAN
address, demonstrating collapsed client attribution in the current setup.

## Create the independent VM

Use an official Ubuntu Server 24.04 LTS cloud image, verify its SHA256SUMS, and
choose an unused VM ID. `scripts/proxmox_create_vm.sh` implements this for VM
201. Inspect the script before running as root on Proxmox. Put the administrator's
public SSH key in `/root/kestrel-deploy.pub`; never copy a private key to Proxmox.

The script refuses VM/CT ID collisions, checks available RAM, imports a new disk,
and enables cloud-init and the guest agent. It adds `snippets` to local storage's
allowed content types while preserving the existing types. Existing VMs, CTs,
bridges, and firewall settings are untouched. The new VM initially gets DHCP
on vmbr0 for provisioning. Its cloud-init vendor data installs Docker Compose
and qemu-guest-agent. Check `cloud-init status --wait` and logs before proceeding.

Before placing it on vmbr1, check pfSense leases/static mappings and conflicts
for `10.10.10.200`. Reserve it or choose a verified free address outside the DHCP
pool. Use `10.10.10.1` as gateway and resolver on that network. Update cloud-init
IP settings and the VM's interface together during a maintenance step for this
new VM. Do not change Proxmox's own bridge addresses. The guest agent provides
console administration independently of guest routing. Keep only the vmbr1
interface attached in the final topology.

After verifying the host and downstream connectivity, run
`sh scripts/configure_lab_startup.sh` on Proxmox to enable pfSense-first startup
and application-first shutdown for the verified VM IDs. This only changes the
two VMs' startup policy and does not start/stop them or modify CT 100.
This policy is applied in the lab: pfSense starts first (order 10), then Kestrel
(order 20); shutdown uses the reverse order.

## Install and run

On the Ubuntu VM, place this checkout in `/opt/kestrel` (or another directory
owned by your deployment account). Docker access is administrative access.

```sh
cd /opt/kestrel
python3 scripts/configure_deployment.py
# Edit .env: collector bind = verified VM IP; timezone = pfSense system timezone.
sh scripts/deploy.sh
docker compose logs --tail=50 web collector
curl --fail http://127.0.0.1:3000/healthz
```

The generator creates random dashboard and ingestion secrets, with mode 0600,
and refuses to overwrite .env. Keep .env outside Git. The dashboard username is
`admin`; retrieve the password locally from .env without copying it into logs.
Never post the output of `docker compose config` with secrets expanded.
Use `docker compose config --quiet` for validation.

Dashboard access defaults to VM localhost. From an authorized machine with a
route to the VM (normally on the downstream Wi-Fi):

```sh
ssh -N -L 3000:127.0.0.1:3000 kestrel@10.10.10.200
```

Then open `http://127.0.0.1:3000` and enter the dashboard credentials. The SSH
tunnel protects Basic authentication and the DNS data. For shared dashboard
access, put a trusted HTTPS proxy in front and restrict access to demo admins.
Do not expose Basic authentication over ordinary guest-network HTTP. Port 8000
is internal to Docker; only 3000/loopback and 5514/UDP are published.

## Private dashboard relay

The VM connects to a dedicated `kestrel-tunnel` account at **10.10.10.2** on Proxmox, forwarding
the dashboard to **Proxmox loopback port 13000**. It stays attached to vmbr1 only.
Both endpoints are on the private demo subnet; an upstream management exception
is not required. Portable isolation blocks access to upstream private networks.

To reproduce, generate an Ed25519 key as the VM's `kestrel` user:
`ssh-keygen -t ed25519 -N '' -f ~/.ssh/dashboard_tunnel`. Transfer only its public
key to Proxmox, then run `sh scripts/setup_dashboard_relay.sh /path/to/public-key`
there as root. The dedicated account has no interactive shell and the key limits
forwarding destinations. Store Proxmox's independently verified public host key
in `/home/kestrel/.ssh/proxmox_known_hosts` on the VM. Enable the relay using
`sudo sh scripts/setup_vm_operations.sh` after deploying in `/opt/kestrel`.
This installs the daily seven-day retention timer and collector firewall too.
The relay setup includes a dedicated-account SSH policy at the end of
`sshd_config`, validates its syntax, and compares effective administrator SSH
settings before reloading. It permits remote TCP forwarding only to loopback
port 13000, disables Unix socket forwarding, and expires unresponsive relay
clients using 30-second keepalives with two missed replies. The guest retries
after 15 seconds and limits connection establishment to 10 seconds.

From an administrator laptop on the Omada Wi-Fi:

```sh
ssh -N -L 127.0.0.1:3000:127.0.0.1:13000 root@10.10.10.2
```

Then open `http://127.0.0.1:3000`; the HTTP traffic is inside SSH tunnels.
Dashboard credentials remain separate from SSH and pfSense credentials.

If firewall state expiry leaves an old relay session holding port 13000, restart
the VM's tunnel service and terminate only the dedicated relay account's stale
sessions on Proxmox (`pkill -TERM -u kestrel-tunnel`). The guest service retries
automatically. Verify `curl --fail --max-time 5 http://127.0.0.1:13000/healthz` on
Proxmox before testing the admin computer's local tunnel. A listening port alone
does not establish that the dashboard responds.

## pfSense query logging and forwarding

The reviewed CLI helper `deploy/configure-pfsense-dns.php` was validated and
applied on pfSense 2.9.0 / Unbound 1.26.1 in this lab. It defaults to a dry run;
`php configure-pfsense-dns.php 10.10.10.200 --apply` validates the full proposed
resolver configuration, saves a private on-firewall backup, configures DNS
forwarding, and applies Unbound with DHCP restart disabled. This briefly restarts
DNS. On this host, dynamically enabling logging after restarting syslog did not
produce query output; applying the native resolver configuration restored it.
Do not infer working query logging from successful syslog probes alone.
After the lab firewall reboot, DNS remained available but query logging stopped.
Reapplying the saved resolver configuration restored logging. After any reboot
or syslog restart, check a fresh query reaches Kestrel. If local resolver logs
are stale, reapply/restart DNS Resolver, then check the full path again. In the
pfSense console shell, the verified native apply command is:

```sh
php -r 'require_once("services.inc"); exit(services_unbound_configure(false));'
```

It briefly restarts DNS, without restarting DHCP or routing. This is a documented
manual recovery step; automatic log recovery across firewall reboot is unproven.

First save a pfSense configuration backup and confirm management access. Inspect
the installed version and existing DNS Resolver custom options; preserve them.
In **Services > DNS Resolver**, ensure LAN and localhost are listening and add
these supported server options in the custom-options server section if no GUI
equivalent is available:

```text
server:
    log-queries: yes
    log-replies: no
    log-tag-queryreply: yes
    use-syslog: yes
```

Merge with an existing `server:` section instead of duplicating unrelated options.
Keep resolver verbosity at its normal setting: higher verbosity is not a
substitute for `log-queries`. Apply through the GUI, verify the service remains
running, and perform a lookup explicitly against `10.10.10.1`. Confirm the local
   resolver log contains a query with client, domain, type, and class. This lab
   emits `[PID:THREAD] query: CLIENT DOMAIN TYPE CLASS` without an `info:` prefix.
   Untagged `info: CLIENT DOMAIN TYPE CLASS` and older `info: query:` forms also
   work. Service startup messages do not establish query logging.

In **Status > System Logs > Settings**, enable remote logging, set the remote
server to **`10.10.10.200:5514`**, select **DNS Events**, and use IPv4 with LAN as
the source address. Stock pfSense forwarding uses UDP. Match `.env`'s sender
allowlist to the observed source address and its BSD-log timezone to pfSense.
RFC5424 offset timestamps are honored directly; missing timestamps use receipt
time, recorded as `timestamp_source=received`. BSD's missing year is inferred
from the closest date to receipt; historic archives need a separate replay tool.

Sources: [Netgate remote logging](https://docs.netgate.com/pfsense/en/latest/monitoring/logs/remote.html)
and [Unbound configuration](https://unbound.docs.nlnetlabs.nl/en/latest/manpages/unbound.conf.html).
Unbound documents a performance cost for query logging; measure it in this lab.

## Collection, trust, and limits

- Allow UDP 5514 to the VM **from pfSense's LAN IP only** at the VM/Proxmox
  firewall. The application also checks the datagram sender. UDP sender addresses
  are not cryptographic authentication; guests on the same segment could spoof
  them. A dedicated services segment is the stronger final design.
- Docker publishes ports using its own firewall rules. UFW INPUT rules alone
  do not restrict published ports; use Proxmox VM firewall or the Docker
  `DOCKER-USER` chain with rules checked against the actual Docker backend.
- UDP has no delivery acknowledgement and datagrams may be lost before the
  receiver queues them. The on-disk queue survives restarts and API outages;
  it is not a guarantee against network loss or disk failure.
- Each received query has a new persisted UID. HTTP retries retain it and are
  idempotent. Identical legitimate queries in one second stay separate. Duplicate
  UDP packets may count twice because Unbound provides no unique query ID.
- Queue capacity defaults to 100,000 events. A full queue drops new arrivals;
  receive counters report this each minute. Monitor disk usage and delivery
  warnings. Failed deliveries back off to 30 seconds and remain queued.
- Raw syslog retention defaults **off** (`KESTREL_KEEP_RAW=false`); optional raw
  payload, normalized type/class, sender, receipt time, and timestamp provenance
  are kept in `dns_event_metadata`. Invalid/non-query messages are discarded.
- The collector supports a single Unbound log line per datagram in BSD, RFC5424,
  or timestamped Unbound file format. Arbitrary DNS/forwarder/debug log formats
  are not silently accepted. Check a real message before claiming compatibility.

## Classification data and optional ML

Build the existing dataset using `scripts/README.md`. Import the resulting CSV
through the existing importer, copying it into the running web container first:

```sh
docker compose cp data/processed/domain-categories-v1/kestrel_domains.csv web:/tmp/domains.csv
docker compose exec web python -c "from src.kestrel.storage.domain_import import import_domains; import_domains('/tmp/domains.csv', '/state/kestrel.sqlite3')"
docker compose exec web rm /tmp/domains.csv
```

The import remains in the database volume across image updates. Without data
and a model, every eligible lookup miss is truthfully Unknown. Do not present
the synthetic test categories as a real classifier dataset. The default image
supports lookup-only operation. The optional [CPU ML deployment](ml-deployment.md)
uses the transferred weights, an inference-only dependency set, and a read-only
model mount. Its offline installer preserves existing event history and validates
the candidate inside the VM before activation. A missing model never prevents
DNS event storage.

## Verification and isolation gates

1. Check both container states and web health; inspect logs for rejected senders,
   ignored messages, queue saturation, or deferred API delivery.
2. From a consenting downstream client: `nslookup example.com 10.10.10.1`.
   Verify the matching domain/client/type in metadata and an increased dashboard
   count. The test suite supplies **synthetic** fixture coverage separately.
3. Confirm an Unbound startup/status line does not increase query counts.
4. Restart web while collector runs, then verify queued messages drain. Restart
   both containers and confirm event history persists. Do not remove volumes.
5. Identify the TP-Link model and operating mode before changing it. While its
   WAN is `10.10.10.100`, NAT or DNS forwarding may collapse clients into one
   address. Do not label distinct IP counts as devices or people. After a planned
   AP/bridge conversion, verify two consenting clients get unique 10.10.10.x
   leases and appear independently in query logs. Keep pfSense in charge of DNS.
6. Before admitting guests, review pfSense rule order and established states:
   permit necessary trusted admin access, then deny guest traffic to
   `192.168.0.0/24` above general Internet allow rules. Preserve home-side Proxmox
   administration. Explicitly restrict pfSense GUI/SSH to trusted administrators.
   Review IPv6 rules and routing too; IPv4 blocks alone do not isolate IPv6.
   Test from an actual downstream client and recheck Internet/DNS afterwards.

The application does not change router mode, pfSense rules, Proxmox bridges,
or DNS settings automatically. These checks require the real network and its
administrator; they must not be marked verified from application tests alone.
Encrypted DNS, DNS caches, shared domains, and background traffic limit coverage.
The request-count indicator is a count rule, not a malware verdict.

## Retention, backup, updates, rollback

Use consenting demo devices and choose a retention period (suggested lab default:
7 days). Run pruning daily, including after an extended API outage:

```sh
docker compose exec -T web python -m scripts.maintain prune --days 7
```

Pruning removes old events, associated classifications, and optional raw metadata
transactionally. Queue payloads remain until delivered, so an unavailable API
requires operator intervention within the retention period. SQLite deletion does
not securely erase old disk blocks or backups. Define backup expiry separately.

Create a consistent backup before updating:

```sh
docker compose exec -T web python -m scripts.maintain backup /tmp/kestrel-backup.sqlite3
mkdir -p backups
umask 077
docker compose exec -T web cat /tmp/kestrel-backup.sqlite3 > backups/kestrel-$(date +%Y%m%dT%H%M%S).sqlite3
docker compose exec -T web rm /tmp/kestrel-backup.sqlite3
# Pull a reviewed revision, set KESTREL_IMAGE_TAG in .env to that revision, then:
sh scripts/deploy.sh
```

Keep backups private and outside Git. Record the deployed commit and image ID.
The direct file stream handles the container's temporary filesystem; Docker's
copy API could not retrieve that backup in the deployed lab.
The database change is additive (`dns_event_metadata`); existing databases and
APIs remain compatible. Roll back by checking out the previous reviewed revision
and rebuilding with the same volume. Stop web/collector before restoring a backup
into the database volume with the correct UID (10001). Never use `down -v` during
updates; it deletes the data and spool volumes. Application outages should not
affect pfSense's routing, DHCP, or DNS.

## Automated tests

```sh
python -m pip install -r requirements-runtime.txt
python scripts/test_runtime.py
```

These cover parsing, ignored diagnostics/replies, malformed input, IPv6 clients,
timestamps/year rollover, sender filtering, durable retry, lost HTTP ACK replay,
distinct same-second queries, actual UDP/HTTP transport, known-domain
classification, metadata, authentication, analytics, and retention. ML tests
still need the existing training dependencies. Verify image build and Compose
on Linux with Docker; a Windows Python test is not a container deployment test.
