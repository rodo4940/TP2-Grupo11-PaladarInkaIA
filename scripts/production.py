"""Arranque de producción y mantenimiento con un archivo privado de configuración."""
import argparse
import os
import subprocess
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("action", choices=["migrate", "bootstrap", "password", "serve", "backup"])
    parser.add_argument("username", nargs="?")
    args = parser.parse_args()
    cfg = {}
    for line in args.config.read_text(encoding="utf-8-sig").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            cfg[name.strip()] = value.strip()
    if cfg.get("APP_ENV") != "production" or cfg.get("DEMO_MODE") != "0":
        parser.error("Se requieren APP_ENV=production y DEMO_MODE=0")
    for name in ["DATABASE_URL", "APP_SECRET", "APP_ORIGIN"]:
        if not cfg.get(name):
            parser.error("Falta " + name)
    root = Path(__file__).resolve().parents[1]
    if args.action == "serve":
        for name in ["TLS_CERT", "TLS_KEY"]:
            if not Path(cfg[name]).is_file(): parser.error("Archivo inexistente: " + name)
        cmd = ["-m", "uvicorn", "app.main:app", "--host", cfg["BIND_ADDRESS"], "--port", cfg["PORT"],
               "--no-proxy-headers", "--ssl-certfile", cfg["TLS_CERT"], "--ssl-keyfile", cfg["TLS_KEY"]]
    elif args.action == "migrate":
        cmd = ["-m", "alembic", "upgrade", "head"]
    elif args.action == "backup":
        cmd = [str(root / "scripts/database_backup.py"), "backup", "--client", cfg["BACKUP_CLIENT"],
               "--key", cfg["BACKUP_KEY"], "--database", cfg["BACKUP_DATABASE"], "--directory", cfg["BACKUP_DIRECTORY"],
               "--bin", cfg["MYSQL_BIN"]]
    else:
        if not args.username: parser.error("Indica el usuario")
        cmd = ["-m", "app.account", args.action, args.username]
    return subprocess.call([sys.executable, *cmd], env={**os.environ, **cfg}, cwd=root / "backend")


if __name__ == "__main__":
    sys.exit(main())
