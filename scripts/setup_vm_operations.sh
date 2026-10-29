#!/bin/sh
# Run as root on the Ubuntu VM after deploying at /opt/kestrel.
set -eu
test "$(id -u)" = 0
cd /opt/kestrel
install -m 644 deploy/kestrel-retention.service deploy/kestrel-retention.timer \
  deploy/kestrel-collector-firewall.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now kestrel-retention.timer kestrel-collector-firewall.service
if test -f /home/kestrel/.ssh/dashboard_tunnel && test -f /home/kestrel/.ssh/proxmox_known_hosts; then
  install -m 644 deploy/kestrel-dashboard-tunnel.service /etc/systemd/system/
  systemctl daemon-reload
  systemctl enable --now kestrel-dashboard-tunnel.service
else
  echo 'Relay keys not provisioned; follow the deployment guide to enable relay.'
fi
