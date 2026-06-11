#!/usr/bin/env bash
# Ограничивает доступ к приложению: разрешён только третий сервер (клиент).
# Аргументы: $1 = порт приложения, $2 = IP разрешённого клиента
set -euo pipefail
PORT="$1"; CLIENT="$2"

iptables -C INPUT -p tcp --dport "$PORT" -s "$CLIENT" -j ACCEPT 2>/dev/null \
  || iptables -I INPUT 1 -p tcp --dport "$PORT" -s "$CLIENT" -j ACCEPT
iptables -C INPUT -p tcp --dport "$PORT" -s 127.0.0.1 -j ACCEPT 2>/dev/null \
  || iptables -I INPUT 2 -p tcp --dport "$PORT" -s 127.0.0.1 -j ACCEPT
iptables -C INPUT -p tcp --dport "$PORT" -j DROP 2>/dev/null \
  || iptables -A INPUT -p tcp --dport "$PORT" -j DROP

iptables-save > /etc/iptables/rules.v4
echo "firewall: port $PORT allowed only from $CLIENT"
