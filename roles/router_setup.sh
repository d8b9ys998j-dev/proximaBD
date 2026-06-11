#!/usr/bin/env bash
# Настройка узла как маршрутизатора: форвардинг + NAT (единственный выход в интернет).
# Аргументы: $1 = WAN-интерфейс, $2 = LAN-интерфейс, $3 = LAN-подсеть (CIDR)
set -euo pipefail
WAN="$1"; LAN_IF="$2"; LAN_NET="$3"

echo "net.ipv4.ip_forward = 1" > /etc/sysctl.d/99-router.conf
sysctl -p /etc/sysctl.d/99-router.conf

iptables -t nat -C POSTROUTING -s "$LAN_NET" -o "$WAN" -j MASQUERADE 2>/dev/null \
  || iptables -t nat -A POSTROUTING -s "$LAN_NET" -o "$WAN" -j MASQUERADE
iptables -C FORWARD -i "$LAN_IF" -o "$WAN" -j ACCEPT 2>/dev/null \
  || iptables -A FORWARD -i "$LAN_IF" -o "$WAN" -j ACCEPT
iptables -C FORWARD -i "$WAN" -o "$LAN_IF" -m state --state RELATED,ESTABLISHED -j ACCEPT 2>/dev/null \
  || iptables -A FORWARD -i "$WAN" -o "$LAN_IF" -m state --state RELATED,ESTABLISHED -j ACCEPT

mkdir -p /etc/iptables && iptables-save > /etc/iptables/rules.v4
echo "router: forwarding + NAT enabled on $WAN"
