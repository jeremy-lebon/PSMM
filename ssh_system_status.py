#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import paramiko, mysql.connector, sys
from datetime import datetime, timedelta

# --- Base de données ---
DB_HOST = "192.168.245.165"
DB_USER = "psmm"
DB_PASS = "Monitor"
DB_NAME = "psmm"

# --- SSH ---
SSH_USER = "monitor"
SSH_KEY  = "/home/lebon_monitor/.ssh/id_ed25519_psmm"

# --- Cibles ---
SERVERS = {
    "lebon_ftp": "192.168.245.161",
    "lebon_web": "192.168.245.163",
    "lebon_mariadb": "192.168.245.165"
}

# --- Commandes ---
CMD_CPU  = "top -bn1 | grep 'Cpu(s)' | awk '{print $2 + $4}'"
CMD_RAM  = "free | awk '/Mem:/ {printf(\"%.2f\", $3/$2*100)}'"
CMD_DISK = "df -h / | awk 'NR==2 {print $5}' | sed 's/%//'"

def collect_metrics(hostname, ip):
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username=SSH_USER, key_filename=SSH_KEY)

    def run(cmd):
        stdin, stdout, stderr = ssh.exec_command(cmd)
        return stdout.read().decode().strip()

    def to_float(val):
        try:
            return float(val.replace(",", "."))
        except Exception:
            return 0.0

    cpu  = to_float(run(CMD_CPU))
    ram  = to_float(run(CMD_RAM))
    disk = to_float(run(CMD_DISK))

    ssh.close()
    return cpu, ram, disk

def main():
    # Connexion DB
    db = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)
    cur = db.cursor(prepared=True)

    insert_sql = """INSERT INTO system_status (hostname, ts, cpu_usage, ram_usage, disk_usage)
                    VALUES (%s, %s, %s, %s, %s)"""
    cleanup_sql = "DELETE FROM system_status WHERE ts < %s"

    now = datetime.now()

    # Collecte pour chaque serveur
    for name, ip in SERVERS.items():
        cpu, ram, disk = collect_metrics(name, ip)
        print(f"{name} | CPU={cpu:.2f}% RAM={ram:.2f}% DISK={disk:.2f}%")
        cur.execute(insert_sql, (name, now, cpu, ram, disk))

    # Nettoyage des vieux enregistrements (>72h)
    limit = now - timedelta(hours=72)
    cur.execute(cleanup_sql, (limit,))

    db.commit()
    cur.close()
    db.close()
    print("✅ Données insérées et rotation appliquée.")

if __name__ == "__main__":
    sys.exit(main())

