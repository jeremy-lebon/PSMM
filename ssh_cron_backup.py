#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, time, subprocess, glob

# Répertoires
BACKUP_DIR = os.path.expanduser("~/psmm-backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

# Connexion DB
DB_HOST = "192.168.245.165"
DB_USER = "psmm"
DB_PASS = "Monitor"
DB_NAME = "psmm"

# Nom du fichier horodaté
ts = time.strftime("%Y%m%d-%H%M")
backup_file = os.path.join(BACKUP_DIR, f"{DB_NAME}-{ts}.sql.gz")

# Commande mysqldump compressée
cmd = [
    "mysqldump",
    f"-h{DB_HOST}",
    f"-u{DB_USER}",
    f"-p{DB_PASS}",
    DB_NAME
]

with open(backup_file, "wb") as f:
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    subprocess.run(["gzip"], stdin=proc.stdout, stdout=f)

print(f"[OK] Sauvegarde créée : {backup_file}")

# Rotation : garder seulement 7 plus récentes
backups = sorted(glob.glob(os.path.join(BACKUP_DIR, f"{DB_NAME}-*.sql.gz")))
if len(backups) > 7:
    old = backups[:-7]
    for f in old:
        os.remove(f)
        print(f"[INFO] Ancienne sauvegarde supprimée : {f}")

