#!/usr/bin/env bash
# Разворачивает приложение ProximaBD в контейнере на самом свободном узле.
# Аргументы: $1 = пакетный менеджер (apt-get|dnf), $2 = порт приложения
set -euo pipefail
PKG="$1"; PORT="$2"

$PKG update -y || true
if ! command -v docker >/dev/null; then
    case "$PKG" in
        apt-get) $PKG install -y docker.io ;;
        dnf)     $PKG install -y docker ;;
    esac
fi
systemctl enable --now docker

# Сборка образа приложения из исходников репозитория и запуск
docker build -t proximabd:latest /opt/proximabd/app
docker rm -f proximabd 2>/dev/null || true
docker run -d --name proximabd --restart unless-stopped -p "${PORT}:8080" proximabd:latest
sleep 2
docker ps --filter name=proximabd --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
