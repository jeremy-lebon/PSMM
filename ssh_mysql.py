#!/usr/bin/env python3
import os, sys
import mysql.connector

DB_HOST = os.getenv("DB_HOST", "192.168.245.165")
DB_USER = os.getenv("DB_USER", "psmm")
DB_PASS = os.getenv("DB_PASS", "Monitor")   
DB_NAME = os.getenv("DB_NAME", "psmm")

try:
    cnx = mysql.connector.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS,
        database=DB_NAME, connection_timeout=5
    )
    cur = cnx.cursor()
    cur.execute("SELECT VERSION()")
    version = cur.fetchone()[0]
    print(f"Connexion OK — MariaDB {version}")
    cur.close()
    cnx.close()
    sys.exit(0)
except mysql.connector.Error as e:
    print(f"Erreur : {e}", file=sys.stderr)
    sys.exit(2)

