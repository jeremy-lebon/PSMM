#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import datetime
import mysql.connector
import subprocess
import sys

# ====== Config BDD ======
DB_HOST = "192.168.245.165"
DB_USER = "psmm"
DB_PASS = "Monitor"
DB_NAME = "psmm"

# ====== Destinataire ======
ADMIN_MAIL = "admin@example.com"   # <-- mets l'email admin ici

# ---------- Helpers ----------
def fetch_yesterday(cur, table, cols, ts_col="attempt_ts"):
    """Retourne les lignes de la veille depuis `table` (cols = 'c1, c2, ...')."""
    ydate = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
    sql = f"SELECT {cols} FROM {table} WHERE DATE({ts_col}) = %s ORDER BY {ts_col}"
    cur.execute(sql, (ydate,))
    return cur.fetchall(), ydate

def build_report():
    conn = mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME
    )
    cur = conn.cursor()

    # Titre (date de la veille)
    y = (datetime.date.today() - datetime.timedelta(days=1))
    lines = [f"Rapport PSMM – Tentatives illicites du {y}\n"]

    # --- MySQL ---
    rows, _ = fetch_yesterday(cur, "acces_illicites", "attempt_ts, ip, pseudo")
    lines.append("=== MySQL (acces_illicites) ===")
    if rows:
        for ts, ip, pseudo in rows:
            lines.append(f"{ts} | IP: {ip} | Pseudo: {pseudo}")
    else:
        lines.append("Aucune tentative.")

    # --- FTP ---
    rows, _ = fetch_yesterday(cur, "ftp_acces_illicites", "attempt_ts, ip, pseudo")
    lines.append("\n=== FTP (ftp_acces_illicites) ===")
    if rows:
        for ts, ip, pseudo in rows:
            lines.append(f"{ts} | IP: {ip} | Pseudo: {pseudo}")
    else:
        lines.append("Aucune tentative.")

    # --- WEB ---
    rows, _ = fetch_yesterday(cur, "web_acces_illicites", "attempt_ts, ip, code, url")
    lines.append("\n=== Web (web_acces_illicites) ===")
    if rows:
        for ts, ip, code, url in rows:
            lines.append(f"{ts} | IP: {ip} | Code: {code} | URL: {url}")
    else:
        lines.append("Aucune tentative.")

    cur.close()
    conn.close()
    return "\n".join(lines)

def send_mail(subject, body):
    # Envoi via msmtp (configuré au préalable)
    msg = f"Subject: {subject}\nTo: {ADMIN_MAIL}\n\n{body}"
    subprocess.run(["msmtp", ADMIN_MAIL], input=msg.encode(), check=False)

def main():
    try:
        report = build_report()
    except mysql.connector.Error as e:
        print(f"[ERROR] Connexion/SQL: {e}", file=sys.stderr)
        return 2

    print(report)  # debug/local log
    subj = f"Rapport PSMM – tentatives illicites (veille)"
    try:
        send_mail(subj, report)
    except Exception as e:
        print(f"[ERROR] Envoi mail: {e}", file=sys.stderr)
        return 3
    return 0

if __name__ == "__main__":
    sys.exit(main())

