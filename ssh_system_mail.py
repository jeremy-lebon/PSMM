#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, json, subprocess, sys, time, hashlib
import paramiko, mysql.connector
from datetime import datetime, timedelta

# ====== CONFIG BDD ======
DB_HOST = "192.168.245.165"
DB_USER = "psmm"
DB_PASS = "Monitor"
DB_NAME = "psmm"

# ====== CONFIG SSH ======
SSH_USER = "monitor"
SSH_KEY  = "/home/lebon_monitor/.ssh/id_ed25519_psmm"

# ====== SERVEURS ======
SERVERS = {
    "lebon_ftp":     "192.168.245.161",
    "lebon_web":     "192.168.245.163",
    "lebon_mariadb": "192.168.245.165",
}

# ====== SEUILS (modifiables) ======
THRESH_CPU  = 70.0   # %
THRESH_RAM  = 80.0   # %
THRESH_DISK = 1.0   # %

# ====== MAIL (msmtp) ======
ADMIN_MAIL = "admin@example.com"   # <-- mets l'adresse de l'admin

# ====== GOOGLE CHAT WEBHOOK ======
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")  # export WEBHOOK_URL='https://chat.googleapis.com/...'

# ====== ANTI-SPAM / COOLDOWN ======
COOLDOWN_MIN = 60  # minutes (1h)
STATE_DIR = os.path.expanduser("~/.psmm-alerts")
os.makedirs(STATE_DIR, exist_ok=True)

# ====== COMMANDES REMOTES (locale C pour éviter , décimale) ======
CMD_CPU  = "LC_ALL=C top -bn1 | grep 'Cpu(s)' | awk '{print $2 + $4}'"
CMD_RAM  = "LC_ALL=C free | awk '/Mem:/ {printf(\"%.2f\", $3/$2*100)}'"
CMD_DISK = "LC_ALL=C df -h / | awk 'NR==2 {print $5}' | sed 's/%//'"

def to_float(val: str) -> float:
    try:
        return float((val or "0").replace(",", ".").strip())
    except Exception:
        return 0.0

def collect_metrics(ip: str):
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(ip, username=SSH_USER, key_filename=SSH_KEY, timeout=10)

    def run(cmd):
        stdin, stdout, stderr = ssh.exec_command(cmd, timeout=10)
        return stdout.read().decode().strip()

    cpu  = to_float(run(CMD_CPU))
    ram  = to_float(run(CMD_RAM))
    disk = to_float(run(CMD_DISK))
    ssh.close()
    return cpu, ram, disk

def send_mail_msmtp(subject: str, body: str):
    msg = f"Subject: {subject}\nTo: {ADMIN_MAIL}\n\n{body}"
    subprocess.run(["msmtp", ADMIN_MAIL], input=msg.encode(), check=False)

def post_to_chat(text: str):
    if not WEBHOOK_URL:
        print("[WARN] WEBHOOK_URL non défini, message Chat ignoré.")
        return
    payload = json.dumps({"text": text}).encode()
    subprocess.run(
        ["curl","-sS","-X","POST","-H","Content-Type: application/json","-d","@-","--url",WEBHOOK_URL],
        input=payload, check=False
    )

def _stamp_path(key: str) -> str:
    h = hashlib.md5(key.encode()).hexdigest()
    return os.path.join(STATE_DIR, f"{h}.stamp")

def should_notify(key: str, cooldown_min: int = COOLDOWN_MIN) -> bool:
    """True si cooldown expiré → on peut notifier. Met à jour le tampon."""
    p = _stamp_path(key)
    now = time.time()
    try:
        mtime = os.path.getmtime(p)
        if now - mtime < cooldown_min * 60:  # minutes -> secondes
            return False
    except FileNotFoundError:
        pass
    with open(p, "w") as f:
        f.write(str(int(now)))
    return True

def main() -> int:
    now = datetime.now()

    # DB connect
    db = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME)
    cur = db.cursor(prepared=True)

    insert_sql = """INSERT INTO system_status (hostname, ts, cpu_usage, ram_usage, disk_usage)
                    VALUES (%s, %s, %s, %s, %s)"""
    cleanup_sql = "DELETE FROM system_status WHERE ts < %s"

    alerts = []   # Ex: "[lebon_web] CPU 92.1%>70% | RAM ..."
    details = []  # Affichage console

    for name, ip in SERVERS.items():
        try:
            cpu, ram, disk = collect_metrics(ip)
        except Exception as e:
            msg = f"[{name}] ERREUR collecte: {e}"
            alerts.append(msg)
            details.append(msg)
            continue

        # insertion
        cur.execute(insert_sql, (name, now, cpu, ram, disk))

        # seuils
        over = []
        if cpu  > THRESH_CPU:  over.append(f"CPU {cpu:.1f}%>{THRESH_CPU:.0f}%")
        if ram  > THRESH_RAM:  over.append(f"RAM {ram:.1f}%>{THRESH_RAM:.0f}%")
        if disk > THRESH_DISK: over.append(f"DISK {disk:.1f}%>{THRESH_DISK:.0f}%")
        details.append(f"{name} | CPU={cpu:.1f}% RAM={ram:.1f}% DISK={disk:.1f}%")
        if over:
            alerts.append(f"[{name}] " + " | ".join(over))

    # purge >72h
    cur.execute(cleanup_sql, (now - timedelta(hours=72),))
    db.commit()
    cur.close(); db.close()

    # logs console
    print("\n".join(details) or "Aucune collecte.")
    print("✅ Insertion & rotation 72h OK.")

    # notifications si alerte (avec anti-spam par serveur/ressource)
    if alerts:
        filtered = []
        for a in alerts:
            # Clé par serveur & type(s) (CPU/RAM/DISK) présents dans l’alerte
            key = a.split("]")[0] + "]"  # ex "[lebon_web]"
            if "CPU" in a:  key += "|CPU"
            if "RAM" in a:  key += "|RAM"
            if "DISK" in a: key += "|DISK"
            if should_notify(key):
                filtered.append(a)

        if not filtered:
            print("ℹ️  Alertes présentes mais dans le cooldown — pas d’envoi.")
            return 0

        subject = f"[PSMM][ALERTE] Ressources hautes {now:%Y-%m-%d %H:%M}"
        header  = f"Seuils: CPU>{THRESH_CPU:.0f}% | RAM>{THRESH_RAM:.0f}% | DISK>{THRESH_DISK:.0f}%"
        body    = header + "\n" + "\n".join(filtered)

        # mail
        try:
            send_mail_msmtp(subject, body)
            print("✉️  Mail d'alerte envoyé.")
        except Exception as e:
            print(f"[WARN] Envoi mail échoué: {e}", file=sys.stderr)

        # Google Chat
        try:
            post_to_chat(f"🔴 *ALERTE PSMM*\n{body}")
            print("💬 Message envoyé sur Google Chat.")
        except Exception as e:
            print(f"[WARN] Envoi Chat échoué: {e}", file=sys.stderr)
    else:
        print("✅ Aucune alerte.")

    return 0

if __name__ == "__main__":
    sys.exit(main())

