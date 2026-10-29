#!/bin/sh
# Run on Proxmox as root with the VM-generated relay PUBLIC key file as argument.
set -eu
test "$(id -u)" = 0
test "$#" = 1
test -f "$1"
ssh-keygen -lf "$1" > /dev/null
if id kestrel-tunnel > /dev/null 2>&1; then
  test "$(getent passwd kestrel-tunnel | cut -d: -f6)" = /var/lib/kestrel-tunnel || {
    echo 'Existing account has an unexpected home; refusing to modify it' >&2; exit 1;
  }
else
  useradd --system --home-dir /var/lib/kestrel-tunnel --create-home --shell /usr/sbin/nologin --password '*' kestrel-tunnel
fi
install -d -o root -g root -m 755 /var/lib/kestrel-tunnel /var/lib/kestrel-tunnel/.ssh
key=$(cat "$1")
case "$key" in
  'ssh-ed25519 '*) ;;
  *) echo 'Expected one Ed25519 public key' >&2; exit 1 ;;
esac
printf '%s %s\n' 'restrict,port-forwarding,permitlisten="127.0.0.1:13000",permitopen="127.0.0.1:1",command="/bin/false"' "$key" > /var/lib/kestrel-tunnel/.ssh/authorized_keys
chown root:root /var/lib/kestrel-tunnel/.ssh/authorized_keys
chmod 644 /var/lib/kestrel-tunnel/.ssh/authorized_keys
echo 'Dedicated relay configured; administrator SSH settings are unchanged.'
script_dir=$(CDPATH= cd -- "$(dirname "$0")" && pwd)
sh "$script_dir/restrict_relay_ssh.sh"
