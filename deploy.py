#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ProximaBD — автоматизация развёртывания инфраструктуры.

Сценарий:
  1. Измеряет загруженность всех узлов стенда (load average, CPU, ОЗУ).
  2. Самый свободный узел  -> сервер приложения ProximaBD.
  3. Самый загруженный узел -> маршрутизатор (NAT, единственный выход в интернет).
  4. Третий сервер (redos)  -> единственный клиент, которому разрешён доступ.
  5. Доступ к приложению выполняется по имени (proximabd.local) через DNS.

Запуск:
  python3 deploy.py --probe     # только измерить нагрузку
  python3 deploy.py --plan      # измерить и показать распределение ролей
  python3 deploy.py             # полный цикл развёртывания
"""

import argparse
import json
import subprocess
import sys

# --------------------------------------------------------------------------
# Инвентарь стенда. position=3 (redos) — «третий сервер» из задания.
# --------------------------------------------------------------------------
INVENTORY = {
    "alt":   {"ip": "192.168.10.10", "os": "altlinux", "pkg": "apt-get", "position": 1},
    "astra": {"ip": "192.168.10.11", "os": "astra",    "pkg": "apt-get", "position": 2,
              "wan_if": "enp0s3", "lan_if": "enp0s8"},
    "redos": {"ip": "192.168.10.12", "os": "redos",    "pkg": "dnf",     "position": 3},
}

SSH_USER   = "vboxuser"
LAN        = "192.168.10.0/24"
APP_NAME   = "proximabd.local"     # имя, по которому обращаются к приложению
APP_PORT   = 8080
SSH_OPTS   = ["-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10"]

# Bash-команда измерения нагрузки. Возвращает JSON со score.
PROBE_CMD = r"""
read l1 _ < /proc/loadavg
cpus=$(nproc)
mt=$(awk '/MemTotal/{print $2}' /proc/meminfo)
ma=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
mu=$(awk -v t=$mt -v a=$ma 'BEGIN{printf "%.3f",(t-a)/t}')
la=$(awk -v l=$l1 -v c=$cpus 'BEGIN{printf "%.3f",l/c}')
sc=$(awk -v la=$la -v mu=$mu 'BEGIN{printf "%.3f",la*0.6+mu*0.4}')
printf '{"load1":%s,"cpus":%s,"mem_used":%s,"la_norm":%s,"score":%s}' "$l1" "$cpus" "$mu" "$la" "$sc"
"""


def sh(host, command, sudo=False):
    """Выполнить команду на удалённом узле по SSH (ключевая аутентификация)."""
    if sudo:
        command = "sudo bash -c " + json.dumps(command)
    target = f"{SSH_USER}@{INVENTORY[host]['ip']}"
    res = subprocess.run(["ssh", *SSH_OPTS, target, command],
                         capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"[{host}] {res.stderr.strip() or res.stdout.strip()}")
    return res.stdout.strip()


def push(host, local, remote):
    """Скопировать файл на узел (scp)."""
    target = f"{SSH_USER}@{INVENTORY[host]['ip']}:{remote}"
    subprocess.run(["scp", *SSH_OPTS, local, target], check=True)


def probe():
    """Измерить нагрузку на всех узлах."""
    print(">>> Измерение загруженности узлов")
    metrics = {}
    for host in INVENTORY:
        raw = sh(host, PROBE_CMD)
        metrics[host] = json.loads(raw)
        m = metrics[host]
        print(f"    {host:<6} {INVENTORY[host]['ip']:<15} "
              f"load1={m['load1']:<5} cpu={m['cpus']} "
              f"mem={m['mem_used']*100:4.1f}%  score={m['score']}")
    return metrics


def plan(metrics):
    """Распределить роли: app=min(score), router=max(score), client=position 3."""
    order = sorted(metrics, key=lambda h: metrics[h]["score"])
    app, router = order[0], order[-1]
    client = next(h for h, v in INVENTORY.items() if v["position"] == 3)
    print("\n>>> Распределение ролей")
    print(f"    Приложение (самый свободный)  : {app}   ({INVENTORY[app]['ip']})")
    print(f"    Маршрутизатор (самый занятый) : {router} ({INVENTORY[router]['ip']})")
    print(f"    Клиент (третий сервер)        : {client} ({INVENTORY[client]['ip']})")
    return {"app": app, "router": router, "client": client}


def setup_router(router, app):
    """Включить форвардинг и NAT, поднять DNS для имени приложения."""
    print(f"\n>>> Настройка маршрутизатора {router}")
    wan, lan = INVENTORY[router]["wan_if"], INVENTORY[router]["lan_if"]
    push(router, "roles/router_setup.sh", "/tmp/router_setup.sh")
    sh(router, f"bash /tmp/router_setup.sh {wan} {lan} {LAN}", sudo=True)
    push(router, "roles/dns_setup.sh", "/tmp/dns_setup.sh")
    sh(router, f"bash /tmp/dns_setup.sh {APP_NAME} {INVENTORY[app]['ip']}", sudo=True)
    print("    ip_forward=1, MASQUERADE и dnsmasq настроены")


def setup_gateway(host, router):
    """Назначить маршрутизатор шлюзом по умолчанию и DNS-сервером."""
    gw = INVENTORY[router]["ip"]
    sh(host, f"ip route replace default via {gw}", sudo=True)
    sh(host, f"bash -c 'echo nameserver {gw} > /etc/resolv.conf'", sudo=True)


def deploy_app(app, client):
    """Развернуть контейнер ProximaBD и ограничить доступ только клиентом."""
    print(f"\n>>> Развёртывание приложения на {app}")
    pkg = INVENTORY[app]["pkg"]
    push(app, "roles/app_deploy.sh", "/tmp/app_deploy.sh")
    sh(app, f"bash /tmp/app_deploy.sh {pkg} {APP_PORT}", sudo=True)
    push(app, "roles/firewall_setup.sh", "/tmp/firewall_setup.sh")
    sh(app, f"bash /tmp/firewall_setup.sh {APP_PORT} {INVENTORY[client]['ip']}", sudo=True)
    print(f"    Контейнер запущен на :{APP_PORT}, доступ открыт только {client}")


def verify(roles):
    """Проверить выход в интернет и доступ к приложению по имени."""
    print("\n>>> Проверка работоспособности")
    out = sh(roles["app"], "ping -c1 -W2 8.8.8.8 >/dev/null && echo OK || echo FAIL")
    print(f"    Интернет через маршрутизатор ({roles['app']}): {out}")
    out = sh(roles["client"], f"curl -s -o /dev/null -w '%{{http_code}}' http://{APP_NAME}")
    print(f"    Доступ к {APP_NAME} с клиента ({roles['client']}): HTTP {out}")


def main():
    ap = argparse.ArgumentParser(description="ProximaBD infrastructure deploy")
    ap.add_argument("--probe", action="store_true", help="только измерить нагрузку")
    ap.add_argument("--plan",  action="store_true", help="измерить и показать роли")
    args = ap.parse_args()

    try:
        metrics = probe()
        if args.probe:
            return
        roles = plan(metrics)
        if args.plan:
            return
        setup_router(roles["router"], roles["app"])
        deploy_app(roles["app"], roles["client"])
        for h in (roles["app"], roles["client"]):
            setup_gateway(h, roles["router"])
        verify(roles)
        print("\n=== Развёртывание завершено успешно ===")
    except Exception as exc:
        print(f"\n[ОШИБКА] {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
