#!/usr/bin/env python3
import paramiko

# Informations de connexion
HOST = "192.168.245.161"    # par exemple lebon_ftp
USER = "monitor"            # utilisateur sudoers
KEY = "/home/lebon_monitor/.ssh/id_ed25519_psmm"  # chemin vers ta clé privée

try:
    # Initialisation du client SSH
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(HOST, username=USER, key_filename=KEY)

    # Exécution d'une commande distante
    stdin, stdout, stderr = client.exec_command("df -h")
    output = stdout.read().decode()
    errors = stderr.read().decode()

    print(f"--- Résultat de df -h sur {HOST} ---")
    print(output)
    if errors:
        print("⚠️ Erreurs :", errors)

    client.close()

except Exception as e:
    print("❌ Erreur lors de la connexion SSH :", e)

