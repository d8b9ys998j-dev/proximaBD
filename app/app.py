#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ProximaBD — учётное веб-приложение (демонстрационная сборка).
Заменяется на реальный образ ProximaBD при наличии. Здесь приведён
минимальный аналог: веб-интерфейс + SQLite, чтобы продемонстрировать
работоспособность развёрнутого сервиса по имени proximabd.local."""
import sqlite3
from flask import Flask, jsonify, render_template_string

app = Flask(__name__)
DB = "/data/proxima.db"

PAGE = """<!doctype html><html lang=ru><head><meta charset=utf-8>
<title>ProximaBD</title></head><body>
<h1>ProximaBD</h1><p>Учёт оборудования. Узел: {{host}}</p>
<table border=1><tr><th>ID</th><th>Наименование</th><th>Статус</th></tr>
{% for r in rows %}<tr><td>{{r[0]}}</td><td>{{r[1]}}</td><td>{{r[2]}}</td></tr>{% endfor %}
</table></body></html>"""


def init_db():
    con = sqlite3.connect(DB)
    con.execute("CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY, name TEXT, status TEXT)")
    if not con.execute("SELECT count(*) FROM items").fetchone()[0]:
        con.executemany("INSERT INTO items(name,status) VALUES(?,?)",
                        [("Сервер ALT", "active"), ("Сервер Astra", "active"),
                         ("Сервер RedOS", "active"), ("Коммутатор", "reserved")])
    con.commit(); con.close()


@app.route("/")
def index():
    rows = sqlite3.connect(DB).execute("SELECT id,name,status FROM items").fetchall()
    import socket
    return render_template_string(PAGE, rows=rows, host=socket.gethostname())


@app.route("/health")
def health():
    return jsonify(status="ok", app="ProximaBD")


if __name__ == "__main__":
    import os
    os.makedirs("/data", exist_ok=True)
    init_db()
    app.run(host="0.0.0.0", port=8080)
