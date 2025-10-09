#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import re, hashlib, sys
from datetime import datetime
import paramiko, mysql.connector

# --- Config ---
SSH_HOST, SSH_USER, SSH_KEY = "192.168.245.163", "monitor", "/home/lebon_monitor/.ssh/id_ed25519_psmm"
DB_HOST, DB_USER, DB_PASS, DB_NAME = "192.168.245.165", "psmm", "Monitor", "psmm"
LOG_ACCESS = "/var/log/apache2/access.log"
LOG_OTHER  = "/var/log/apache2/other_vhosts_access.log"
TARGET_VHOST = "protected.lebon_web"

LOG_REGEX = re.compile(
    r'^(?:(?P<vhost>[^\s]+)\s+)?(?P<ip>\d+\.\d+\.\d+\.\d+).*?\[(?P<dt>[^\]]+)\]\s+"(?P<req>[^"]+)"\s+(?P<code>\d{3})'
)

def parse_dt(s):
    try:
        return datetime.strptime(s.split()[0], "%d/%b/%Y:%H:%M:%S")
    except Exception:
        return None

def fetch_lines(ssh):
    # access.log
    cmd1 = f"sudo grep -E '\" (4[0-9][0-9]|5[0-9][0-9]) ' {LOG_ACCESS} 2>/dev/null || true"
    _, out1, _ = ssh.exec_command(cmd1); s1 = out1.read().decode(errors="ignore")
    # other_vhosts_access.log filtered by vhost then by code
    safe = re.escape(TARGET_VHOST)
    cmd2 = ("sudo awk '" f"$1 ~ /^{safe}(:[0-9]+)?$/ {{print}}' {LOG_OTHER} 2>/dev/null"
            " | grep -E '\" (4[0-9][0-9]|5[0-9][0-9]) ' || true")
    _, out2, _ = ssh.exec_command(cmd2); s2 = out2.read().decode(errors="ignore")
    lines = (s1.splitlines() if s1 else []) + (s2.splitlines() if s2 else [])
    # dedupe preserving order
    seen = set(); res = []
    for l in lines:
        if l not in seen:
            seen.add(l); res.append(l)
    return res

def main():
    ssh = paramiko.SSHClient(); ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SSH_HOST, username=SSH_USER, key_filename=SSH_KEY)

    lines = fetch_lines(ssh)
    if not lines:
        print("Aucune erreur HTTP trouvée (pense à générer des 401/404 sur le vhost ciblé).")
        ssh.close(); return 0

    db = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)
    cur = db.cursor(prepared=True)
    SQL = ("INSERT IGNORE INTO web_acces_illicites "
           "(attempt_ts, ip, url, code, raw_line, line_hash) VALUES (%s,%s,%s,%s,%s,%s)")

    inserted = 0
    for l in lines:
        m = LOG_REGEX.search(l)
        if not m: continue
        vhost = m.group("vhost")
        if vhost and not vhost.startswith(TARGET_VHOST): continue
        ip, dt, req, code = m["ip"], m["dt"], m["req"], int(m["code"])
        ts = parse_dt(dt)
        parts = req.split(); url = parts[1] if len(parts) >= 2 else None
        h = hashlib.md5(l.encode()).hexdigest()
        print((ts.strftime("%Y-%m-%d %H:%M:%S") if ts else "NULL") + f" | IP: {ip} | Code: {code} | URL: {url}")
        cur.execute(SQL, (ts, ip, url, code, l, h))
        try:
            if cur.rowcount and cur.rowcount > 0: inserted += cur.rowcount
        except Exception:
            inserted += 1

    db.commit(); cur.close(); db.close(); ssh.close()
    print(f"Terminé. Nouveaux enregistrements insérés: {inserted}")
    return 0

if __name__ == "__main__":
    sys.exit(main())

