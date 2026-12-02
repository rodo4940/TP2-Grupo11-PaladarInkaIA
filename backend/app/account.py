"""Administración local de cuentas. La contraseña solo se lee desde la terminal."""
import argparse
import getpass
import re
from sqlalchemy import delete, select
from .db import SessionLocal, User, LoginSession, AuditEvent, serialize
from .security import hash_pw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["bootstrap", "password"])
    parser.add_argument("username")
    args = parser.parse_args()
    if not re.fullmatch("[a-z0-9_]{3,30}", args.username):
        parser.error("Usa un identificador individual de 3 a 30 caracteres")
    pw = getpass.getpass("Nueva contraseña (mínimo 14 caracteres): ")
    if len(pw) < 14 or pw != getpass.getpass("Repite la contraseña: "):
        parser.error("La contraseña no cumple la longitud o no coincide")
    with SessionLocal.begin() as db:
        serialize(db, "users")
        if args.action == "bootstrap":
            if db.scalar(select(User.id).limit(1)):
                parser.error("La instalación ya tiene usuarios")
            account = User(username=args.username, role="admin", active=True)
            db.add(account)
        else:
            account = db.scalar(select(User).where(User.username == args.username).with_for_update())
            if not account:
                parser.error("Usuario inexistente")
            db.execute(delete(LoginSession).where(LoginSession.user_id == account.id))
        account.pw_hash = hash_pw(pw)
        db.add(AuditEvent(actor="consola-local", action="account." + args.action, detail=args.username))


if __name__ == "__main__":
    main()
