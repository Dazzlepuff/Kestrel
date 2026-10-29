#!/bin/bash
# Run on the verified Proxmox host. Creates a NEW VM only, refusing collisions.
# Initially uses vmbr0 DHCP for provisioning; move to vmbr1 after verifying LAN.
set -euo pipefail
vmid="${KESTREL_VMID:-201}"
memory="${KESTREL_VM_MEMORY:-1536}"
image_dir=/var/lib/vz/template/kestrel
if qm config "$vmid" >/dev/null 2>&1 || pct config "$vmid" >/dev/null 2>&1; then
  echo "VM/CT $vmid already exists; refusing to overwrite it" >&2
  exit 1
fi
test -f /root/kestrel-deploy.pub
test -d /sys/class/net/vmbr0
test -d /sys/class/net/vmbr1
available_kb=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
test "$available_kb" -gt "$(( (memory + 768) * 1024 ))" || {
  echo 'Insufficient available memory for VM plus host headroom' >&2; exit 1;
}
mkdir -p "$image_dir"
mkdir -p /var/lib/vz/snippets
# Add snippet support without removing any existing local storage content types.
contents=$(pvesh get /storage/local --output-format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["content"])')
case ",$contents," in
  *,snippets,*) ;;
  *) pvesm set local --content "$contents,snippets" ;;
esac
cat > "/var/lib/vz/snippets/kestrel-$vmid-vendor.yaml" <<'CLOUD'
#cloud-config
package_update: true
packages:
  - qemu-guest-agent
  - docker.io
  - docker-compose-v2
runcmd:
  - [systemctl, enable, --now, qemu-guest-agent]
  - [systemctl, enable, --now, docker]
  - [usermod, -aG, docker, kestrel]
CLOUD
cd "$image_dir"
base=https://cloud-images.ubuntu.com/noble/current
curl --fail --location --retry 3 "$base/SHA256SUMS" -o SHA256SUMS
if ! grep -E ' [*]?noble-server-cloudimg-amd64[.]img$' SHA256SUMS | sha256sum --check --strict; then
  curl --fail --location --retry 3 "$base/noble-server-cloudimg-amd64.img" -o noble-server-cloudimg-amd64.img
  grep -E ' [*]?noble-server-cloudimg-amd64[.]img$' SHA256SUMS | sha256sum --check --strict
fi
qm create "$vmid" --name kestrel --cores 2 --memory "$memory" --balloon 1024 \
  --cpu host --net0 virtio,bridge=vmbr0 --scsihw virtio-scsi-pci \
  --agent enabled=1 --serial0 socket --vga serial0 --onboot 1
qm disk import "$vmid" "$image_dir/noble-server-cloudimg-amd64.img" local-lvm
qm set "$vmid" --scsi0 "local-lvm:vm-$vmid-disk-0,discard=on,ssd=1" \
  --ide2 local-lvm:cloudinit --boot order=scsi0 --ciuser kestrel \
  --sshkeys /root/kestrel-deploy.pub --ipconfig0 ip=dhcp --nameserver 1.1.1.1 \
  --cicustom "vendor=local:snippets/kestrel-$vmid-vendor.yaml"
qm disk resize "$vmid" scsi0 32G
qm start "$vmid"
echo "VM $vmid created on vmbr0 for provisioning. No existing guest or bridge was changed."
