#!/bin/sh
# Proxmox root: validate dedicated relay policy and preserve effective root SSH.
set -eu
test "$(id -u)" = 0
source_dir=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
target=/etc/ssh/kestrel-relay.conf
config=/etc/ssh/sshd_config
before=$(sshd -T -C user=root,host=pve,addr=192.168.0.169 | sort)
if test -e "$target"; then
  grep -q '^# Dedicated Kestrel relay account only' "$target" || {
    echo 'Unexpected existing relay policy file; refusing overwrite' >&2; exit 1;
  }
fi
install -m 644 "$source_dir/deploy/kestrel-relay-sshd.conf" "$target"
candidate=$(mktemp)
trap 'rm -f "$candidate"' EXIT
cat "$config" > "$candidate"
if ! grep -q '^Include /etc/ssh/kestrel-relay.conf$' "$config"; then
  printf '\n# Kestrel forwarding account only\nInclude /etc/ssh/kestrel-relay.conf\n' >> "$candidate"
fi
sshd -t -f "$candidate"
after=$(sshd -T -f "$candidate" -C user=root,host=pve,addr=192.168.0.169 | sort)
test "$before" = "$after" || {
  echo 'Effective administrator SSH policy changed; refusing to apply' >&2; exit 1;
}
backup="$config.kestrel-$(date -u +%Y%m%dT%H%M%S)"
cp -p "$config" "$backup"
install -m 644 "$candidate" "$config"
sshd -t
systemctl reload ssh
echo 'Relay policy applied; effective root SSH settings are identical.'
sshd -T -C user=kestrel-tunnel,host=pve,addr=192.168.0.154 | \
  grep -E '^(allowtcpforwarding|allowstreamlocalforwarding|clientaliveinterval|clientalivecountmax|permitlisten|permitopen|forcecommand) '
