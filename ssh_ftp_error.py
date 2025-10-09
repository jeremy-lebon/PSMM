#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re, sys, hashlib
from datetime import datetime
import paramiko, mysql.connector

# --- Config ---
SSH_HOST, SSH_USER, SSH_KEY = "192.168.245.161", "monitor", "/home/lebon_monitor/.ssh/id_ed25519_psmm"
DB_HOST, DB_USER, DB_PASS, DB_NAME = "192.168.245.165", "psmm", "Monitor", "psmm"
LOGS = ["/var/log/proftpd/proftpd.log", "/var/log/proftpd/xferlog", "/var/log/syslog", "/var/log/auth.log"]

# --- Regex ---
FAIL = re.compile(r"(FAIL LOGIN|LOGIN REFUSED|Login incorrect|Incorrect password|no such user found|530 Login incorrect|Login failed)", re.I)
RE_ISOTS = re.compile(r"(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+.*?USER\s+(?P<user>\S+).*?\((?P<ip>\d+\.\d+\.\d+\.\d+)\)", re.I)
RE_USER = re.compile(r"USER\s+(\S+)", re.I)
RE_USER_BRACKET = re.compile(r"\[user\s+([^\]]+)\]", re.I)
RE_IP = re.compile(r"(\d{1,3}(?:\.\d{1,3}){3})")
RE_DATE = re.compile(r"^(?P<m>\w{3})\s+(?P<d>\d{1,2})\s+(?P<t>\d{2}:\d{2}:\d{2})")

MONTHS = {m: i+1 for i, m in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"])}

def parse_line(line: str):
    ts, ip, user = None, None, None

    m = RE_ISOTS.search(line)
    if m:
        try:
            ts = datetime.strptime(m["ts"], "%Y-%m-%d %H:%M:%S")
        except Exception:
            ts = None
        user = m.get("user")
        ip = m.get("ip")
        return ts, ip, user

    ub = RE_USER_BRACKET.search(line)
    if ub:
        user = ub.group(1)
    else:
        up = RE_USER.search(line)
        if up:
            user = up.group(1)

    ipm = RE_IP.search(line)
    if ipm:
        ip = ipm.group(1)

    iso = re.search(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", line)
    if iso:
        try:
            ts = datetime.strptime(iso.group(0), "%Y-%m-%d %H:%M:%S")
        except Exception:
            ts = None
    else:
        md = RE_DATE.match(line)
        if md:
            m_str = md.group("m").lower()
            d = int(md.group("d"))
            t = md.group("t")
            month = MONTHS.get(m_str[:3])
            if month:
                # Use current year
                try:
                    ts = datetime.strptime(f"{month:02d}-{d:02d} {t} {datetime.now().year}", "%m-%d %H:%M:%S %Y")
                except Exception:
                    ts = None

    return ts, ip, user

def grep_logs(ssh):
    found = []
    for path in LOGS:
        # Use single-quoted pattern to avoid shell interpolation problems
        cmd = f"sudo grep -Ei '{FAIL.pattern}' {path} 2>/dev/null || true"
        stdin, stdout, stderr = ssh.exec_command(cmd)
        out = stdout.read().decode(errors="ignore")
        # keep only lines that match FAIL (grep should already do it, but double-check)
        found += [l for l in out.splitlines() if FAIL.search(l)]
    # dedupe while preserving order
    return list(dict.fromkeys(found))

def main():
    # SSH
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(SSH_HOST, username=SSH_USER, key_filename=SSH_KEY)

    lines = grep_logs(ssh)
    if not lines:
        print("Aucune ligne trouvée.")
        ssh.close()
        return 0

    # DB
    db = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)
    cur = db.cursor(prepared=True)
    SQL = "INSERT IGNORE INTO ftp_acces_illicites (attempt_ts, ip, pseudo, raw_line, line_hash) VALUES (%s,%s,%s,%s,%s)"

    inserted = 0
    for l in lines:
        ts, ip, user = parse_line(l)
        ts_disp = ts.strftime("%Y-%m-%d %H:%M:%S") if ts else "NULL"
        print(f"{ts_disp} | IP: {ip or 'UNKNOWN'} | Pseudo: {user or 'UNKNOWN'}")
        h = hashlib.md5(l.encode()).hexdigest()
        # For prepared cursor, pass parameters as tuple; mysql-connector will handle datetime
        cur.execute(SQL, (ts, ip, user, l, h))
        # rowcount may be -1 for some cursor types; rely on affected rows from cursor.rowcount when available
        try:
            if cur.rowcount and cur.rowcount > 0:
                inserted += cur.rowcount
        except Exception:
            # fallback: increment by 1 if no error (best-effort)
            inserted += 1

    db.commit()
    cur.close()
    db.close()
    ssh.close()
    print(f"Terminé. Nouveaux enregistrements insérés: {inserted}")
    return 0

if __name__ == "__main__":
    sys.exit(main())

