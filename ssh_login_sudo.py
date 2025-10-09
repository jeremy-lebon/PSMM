#!/usr/bin/env python3
import argparse, sys, paramiko

DEF_HOST="192.168.245.161"; DEF_USER="monitor"
DEF_KEY="/home/lebon_monitor/.ssh/id_ed25519_psmm"
DEF_PORT=22; DEF_TIMEOUT=10

def run(host, user, key, cmd, port=DEF_PORT, timeout=DEF_TIMEOUT):
    c = paramiko.SSHClient()
    c.load_system_host_keys()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(hostname=host, port=port, username=user, key_filename=key,
              timeout=timeout, look_for_keys=False, allow_agent=False)
    try:
        # vérifie vite si sudo sans mot de passe fonctionne
        stdin, out, err = c.exec_command("sudo -n true", get_pty=True)
        if out.channel.recv_exit_status() != 0:
            raise RuntimeError("sudo requires a password (NOPASSWD absent)")
        stdin, out, err = c.exec_command(f"sudo {cmd}", get_pty=True)
        data = out.read().decode(errors="ignore")
        errdata = err.read().decode(errors="ignore")
        rc = out.channel.recv_exit_status()
        return rc, data, errdata
    finally:
        c.close()

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("-H","--host", default=DEF_HOST)
    p.add_argument("-u","--user", default=DEF_USER)
    p.add_argument("-k","--key", default=DEF_KEY)
    p.add_argument("-p","--port", type=int, default=DEF_PORT)
    p.add_argument("cmd", nargs=argparse.REMAINDER)
    args = p.parse_args()
    cmd = " ".join(args.cmd).strip() or "whoami"
    try:
        rc,out,err = run(args.host, args.user, args.key, cmd, port=args.port)
    except Exception as e:
        print("Erreur:", e, file=sys.stderr); sys.exit(2)
    print(out.rstrip() or "(aucune sortie)")
    if err: print("\n[stderr]", err.rstrip(), file=sys.stderr)
    sys.exit(rc if isinstance(rc,int) else 0)

