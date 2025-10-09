#!/usr/bin/env python3
"""Lit via SSH les "Access denied" du journal MariaDB et les insère dans psmm.acces_illicites."""

import re, sys, datetime as dt
import paramiko, mysql.connector

# ----- Configuration (adaptable) -----
SSH_HOST = "192.168.245.165"
SSH_USER = "monitor"
SSH_KEY  = "/home/lebon_monitor/.ssh/id_ed25519_psmm"
JOURNAL_SINCE = "yesterday"

DB_HOST = "192.168.245.165"
DB_USER = "psmm"
DB_PASS = "Monitor"
DB_NAME = "psmm"

# ----- Regex -----
RE_DENIED = re.compile(r"Access denied for user '([^']*)'@'([^']*)'")
RE_ISOHEAD = re.compile(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+\-]\d{4})")
RE_INNER_TS = re.compile(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")

def parse_timestamp(line):
    m = RE_ISOHEAD.search(line)
    if m:
        try:
            aware = dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S%z")
            return aware.astimezone().replace(tzinfo=None)
        except Exception:
            pass
    m2 = RE_INNER_TS.search(line)
    if m2:
        try:
            return dt.datetime.strptime(m2.group(1), "%Y-%m-%d %H:%M:%S")
        except Exception:
            pass
    return None

def fetch_denied_lines_via_ssh():
    cmd = (f"sudo journalctl -u mariadb --since '{JOURNAL_SINCE}' "
           f"--no-pager --output=short-iso | grep -F 'Access denied'")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(SSH_HOST, username=SSH_USER, key_filename=SSH_KEY, timeout=10)
    try:
        _, stdout, stderr = client.exec_command(cmd)
        err = stderr.read().decode(errors="ignore").strip()
        if err:
            print("STDERR (journalctl):", err, file=sys.stderr)
        out = stdout.read().decode(errors="ignore")
        return [l for l in out.splitlines() if l.strip()]
    finally:
        client.close()

def insert_rows(rows):
    if not rows:
        print("Aucune ligne à insérer.")
        return
    try:
        cnx = mysql.connector.connect(
            host=DB_HOST, user=DB_USER, password=DB_PASS,
            database=DB_NAME, connection_timeout=10
        )
    except mysql.connector.Error as e:
        print("Erreur connexion DB :", e, file=sys.stderr)
        return
    cur = cnx.cursor()
    try:
        # Utiliser les noms de colonnes réels: pseudo, ip, attempt_ts, raw_line
        sql = "INSERT INTO acces_illicites (pseudo, ip, attempt_ts, raw_line) VALUES (%s, %s, %s, %s)"
        cur.executemany(sql, rows)
        cnx.commit()
        print(f"Insertion OK : {cur.rowcount} lignes")
    except mysql.connector.Error as e:
        print("Erreur SQL pendant insertion :", e, file=sys.stderr)
    finally:
        cur.close()
        cnx.close()

def main():
    try:
        lines = fetch_denied_lines_via_ssh()
    except Exception as e:
        print("Erreur SSH :", e, file=sys.stderr)
        sys.exit(2)

    print(f"Lignes 'Access denied' trouvées: {len(lines)}")
    rows = []
    for line in lines:
        m = RE_DENIED.search(line)
        if not m:
            continue
        user_try, ip_src = m.group(1), m.group(2)
        ts = parse_timestamp(line) or dt.datetime.now()
        print(f"[{ts:%Y-%m-%d %H:%M:%S}] Tentative refusée - user='{user_try}', ip='{ip_src}'")
        # Insère en respectant l'ordre (pseudo, ip, attempt_ts, raw_line)
        rows.append((user_try, ip_src, ts, line))

    insert_rows(rows)

if __name__ == "__main__":
    main()

