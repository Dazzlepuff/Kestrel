#!/bin/sh
# Scoped to the verified lab IDs; run on Proxmox as root after recovery checks.
# Sets startup ordering only. Does not start/stop guests or edit bridges.
set -eu
qm config 200 | grep -q '^name: pfSense$'
qm config 201 | grep -q '^name: kestrel$'
qm config 200 | grep '^net0:' | grep -q 'bridge=vmbr0'
qm config 200 | grep '^net1:' | grep -q 'bridge=vmbr1'
qm config 201 | grep '^net0:' | grep -q 'bridge=vmbr1'
qm set 200 --onboot 1 --startup order=10,up=20,down=60
qm set 201 --onboot 1 --startup order=20,up=10,down=40
echo 'pfSense starts before Kestrel and stops after it. CT 100 is unchanged.'
