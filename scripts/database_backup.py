"""Copias MariaDB cifradas. Restaura exclusivamente en una base nueva."""
import argparse
import os
import re
import secrets
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

MAGIC = b"PALADAR1"
BLOCK = 1024 * 1024


def copy_stream(source, destination, transform, size=None):
    while size is None or size:
        data = source.read(BLOCK if size is None else min(BLOCK, size))
        if not data:
            if size:
                raise ValueError("Copia truncada")
            break
        destination.write(transform.update(data))
        if size is not None:
            size -= len(data)
    destination.write(transform.finalize())


def tool(args, name):
    return [str(args.bin / (name + (".exe" if os.name == "nt" else ""))),
            "--defaults-file=" + str(args.client.resolve())]


def backup(args, key):
    args.directory.mkdir(parents=True, exist_ok=True)
    nonce = secrets.token_bytes(12)
    crypt = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    crypt.authenticate_additional_data(MAGIC)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    dest = args.directory / f"{args.database}-{stamp}.pib"
    temp = dest.with_suffix(".partial")
    try:
        with temp.open("xb") as f:
            f.write(MAGIC + nonce)
            cmd = tool(args, "mysqldump") + ["--single-transaction", "--quick", "--hex-blob",
                  "--skip-lock-tables", "--skip-add-locks", "--skip-add-drop-table", args.database]
            with subprocess.Popen(cmd, stdout=subprocess.PIPE) as proc:
                try:
                    copy_stream(proc.stdout, f, crypt)
                finally:
                    proc.stdout.close()
                if proc.wait():
                    raise RuntimeError("mysqldump no terminó correctamente")
            f.write(crypt.tag)
            f.flush()
            os.fsync(f.fileno())
        temp.replace(dest)
        print(dest)
    finally:
        temp.unlink(missing_ok=True)


def restore(args, key):
    mysql = tool(args, "mysql")
    with args.file.open("rb") as source, tempfile.TemporaryFile() as sql:
        if source.read(len(MAGIC)) != MAGIC:
            raise ValueError("Formato de copia incorrecto")
        nonce = source.read(12)
        start = source.tell()
        size = source.seek(0, 2) - start - 16
        if size <= 0:
            raise ValueError("Copia truncada")
        source.seek(-16, 2)
        crypt = Cipher(algorithms.AES(key), modes.GCM(nonce, source.read(16))).decryptor()
        crypt.authenticate_additional_data(MAGIC)
        source.seek(start)
        copy_stream(source, sql, crypt, size)
        sql.seek(0)
        subprocess.run(mysql + ["-e", f"CREATE DATABASE `{args.database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"], check=True)
        subprocess.run(mysql + ["--binary-mode", args.database], stdin=sql, check=True)
        # Las sesiones abiertas antes del respaldo no deben reactivarse.
        exists = subprocess.check_output(mysql + ["-N", args.database, "-e",
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_name='login_sessions'"])
        if int(exists):
            subprocess.run(mysql + [args.database, "-e", "DELETE FROM login_sessions"], check=True)
    print("Restauración completada en", args.database)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    init = subs.add_parser("keygen")
    init.add_argument("--key", required=True, type=Path)
    for action in ("backup", "restore"):
        sub = subs.add_parser(action)
        sub.add_argument("--bin", type=Path, default=Path("C:/xampp/mysql/bin"))
        sub.add_argument("--client", type=Path, required=True, help="Archivo privado de opciones [client] de MariaDB")
        sub.add_argument("--key", type=Path, required=True)
        sub.add_argument("--database", required=True)
        sub.add_argument("--directory" if action == "backup" else "--file", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "keygen":
        with args.key.open("xb") as f:
            f.write(secrets.token_bytes(32))
        return
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", args.database):
        parser.error("Nombre de base inválido")
    key = args.key.read_bytes()
    if len(key) != 32:
        parser.error("La clave debe tener 32 bytes")
    (backup if args.action == "backup" else restore)(args, key)


if __name__ == "__main__":
    main()
