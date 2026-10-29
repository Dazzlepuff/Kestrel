#!/bin/sh
# Ubuntu Docker iptables backend: restrict published UDP 5514 before Docker's allow.
# Only this named chain and its jump are managed. Run as root after Docker starts.
set -eu
iptables -w -L DOCKER-USER -n > /dev/null
iptables -w -N KESTREL_SYSLOG 2>/dev/null || iptables -w -L KESTREL_SYSLOG -n > /dev/null
iptables -w -C KESTREL_SYSLOG -s 10.10.10.1/32 -j RETURN 2>/dev/null || \
  iptables -w -A KESTREL_SYSLOG -s 10.10.10.1/32 -j RETURN
iptables -w -C KESTREL_SYSLOG -j DROP 2>/dev/null || iptables -w -A KESTREL_SYSLOG -j DROP
iptables -w -C DOCKER-USER -i eth0 -p udp --dport 5514 -j KESTREL_SYSLOG 2>/dev/null || \
  iptables -w -I DOCKER-USER 1 -i eth0 -p udp --dport 5514 -j KESTREL_SYSLOG
