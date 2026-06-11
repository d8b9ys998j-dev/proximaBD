#!/usr/bin/env bash
# Поднимает dnsmasq и регистрирует имя приложения -> IP сервера приложения.
# Аргументы: $1 = доменное имя приложения, $2 = IP сервера приложения
set -euo pipefail
NAME="$1"; APP_IP="$2"

if   command -v apt-get >/dev/null; then apt-get install -y dnsmasq
elif command -v dnf     >/dev/null; then dnf install -y dnsmasq
fi

cat > /etc/dnsmasq.d/proxima.conf << CFG
domain-needed
bogus-priv
no-resolv
server=8.8.8.8
address=/$NAME/$APP_IP
CFG

systemctl enable --now dnsmasq
systemctl restart dnsmasq
echo "dns: $NAME -> $APP_IP"
