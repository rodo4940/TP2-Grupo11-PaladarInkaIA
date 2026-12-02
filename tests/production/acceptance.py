"""Ensayo de dos cajas y restauración. Usa bases con nombres aleatorios en dos servidores MariaDB."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import secrets
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import uuid

import httpx
import uvicorn
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
BACKUP = ROOT / "scripts/database_backup.py"


def sql(binary, client, statement):
    return subprocess.check_output([str(binary), f"--defaults-file={client}", "--batch", "--skip-column-names"],
                                   input=statement.encode()).decode().strip()


def certificate(folder):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    today = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(subject).issuer_name(subject).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(today - timedelta(minutes=1))
            .not_valid_after(today + timedelta(days=1)).add_extension(x509.SubjectAlternativeName(
                [x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .sign(key, hashes.SHA256()))
    crt, pem = folder / "cert.pem", folder / "key.pem"
    crt.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return crt, pem


def together(*calls):
    start = threading.Barrier(len(calls))
    def execute(call):
        start.wait(timeout=10)
        return call()
    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(execute, calls))


def accepted(response):
    response.raise_for_status()
    return response.json()


def verify_operations(url, crt, passwords):
    ctx = ssl.create_default_context(cafile=str(crt))
    with httpx.Client(base_url=url, verify=ctx, trust_env=False) as left, httpx.Client(base_url=url, verify=ctx, trust_env=False) as right:
        for client, name in [(left, "cajero"), (right, "gerente")]:
            result = client.post("auth/login", json={"username": name, "password": passwords[name]})
            accepted(result)
            cookie = result.headers["set-cookie"].lower()
            assert all(attr in cookie for attr in ("secure", "httponly", "samesite=strict"))
        opened = together(*[lambda: left.post("cash/open", json={"opening_cent": 10000}) for _ in range(2)])
        assert sorted(r.status_code for r in opened) == [200,409]
        accepted(right.post("cash/open", json={"opening_cent":10000}))
        product = accepted(left.get("products"))[0]
        initial = {r["id"]:r["balance"] for r in accepted(right.get("inventory"))}
        body = {"lines":[{"product_id":product["id"],"qty":1}]}
        def place(client, key):
            return accepted(client.post("orders", json=body, headers={"Idempotency-Key":key}))
        pair = together(lambda:place(left,"qa-order-1"),lambda:place(right,"qa-order-2"))
        assert pair[0]["id"] != pair[1]["id"]
        duplicate = together(lambda:place(left,"qa-repeat"),lambda:place(left,"qa-repeat"))
        assert duplicate[0]["id"] == duplicate[1]["id"]
        price = product["price_cent"]
        def pay(client, order, key):
            return accepted(client.post(f"orders/{order['id']}/pay", headers={"Idempotency-Key":key},
                        json={"amount_cent":price, "received_cent":price,"method":"efectivo"}))
        paid = together(lambda:pay(left,pair[0],"qa-pay-1"),lambda:pay(left,pair[0],"qa-pay-1"),lambda:pay(right,pair[1],"qa-pay-2"))
        assert all(p["paid_cent"] == price for p in paid)
        # El cliente pierde el resultado y repite la solicitud después del commit.
        assert pay(left,pair[0],"qa-pay-1")["paid_cent"] == price
        for kind in ["ticket","boleta","factura"]:
            def issue(client, order):
                return accepted(client.post(f"orders/{order['id']}/receipt", params={"tipo":kind}))
            issued = together(lambda:issue(left,pair[0]),lambda:issue(right,pair[1]),lambda:issue(left,pair[0]))
            assert issued[0]["numero"] == issued[2]["numero"] != issued[1]["numero"]
            assert all("CONTROL INTERNO" in doc["leyenda"] for doc in issued)
        refund = accepted(left.post("refunds",json={"order_id":pair[0]["id"],"amount_cent":100,"motivo":"Ensayo de devolución"}))
        accepted(right.post(f"refunds/{refund['id']}/decide?approve=true"))
        for client, expected in [(left,10000+price),(right,10000+price-100)]:
            closed = accepted(client.post("cash/close",json={"declared_cent":expected}))
            assert closed["difference_cent"] == 0
        assert accepted(right.get("dashboard"))["sales_cent"] == 2*price-100
        assert all(r["ok"] for r in accepted(right.get("inventory/reconcile")))
        assert any(initial[r["id"]] != r["balance"] for r in accepted(right.get("inventory")))
        sid = left.cookies["sid"]
        accepted(left.post("auth/logout"))
        assert left.get("auth/me",headers={"Cookie":"sid="+sid}).status_code == 401


def fingerprint(args, client, name):
    tables = sql(args.bin/"mysql.exe",client,f"SHOW TABLES FROM {name}").splitlines()
    results = {}
    for table in tables:
        if table == "login_sessions":
            continue
        data = subprocess.check_output([str(args.bin/"mysqldump.exe"),f"--defaults-file={client}",
            "--compact","--skip-comments","--no-create-info","--order-by-primary","--skip-extended-insert",
            "--hex-blob",name,table])
        results[table] = hashlib.sha256(data).hexdigest()
    return results


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--recovery",type=Path,required=True)
    parser.add_argument("--source-port",type=int,required=True)
    parser.add_argument("--bin",type=Path,default=Path("C:/xampp/mysql/bin"))
    args=parser.parse_args()
    mysql=args.bin/"mysql.exe"
    ident=uuid.uuid4().hex[:15]
    name,restored,account="qa_store_"+ident,"qa_restore_"+ident,"qa_"+ident
    password=secrets.token_hex(20)
    sql(mysql,args.source,f"CREATE DATABASE {name} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    try:
        sql(mysql,args.source,f"CREATE USER '{account}'@'127.0.0.1' IDENTIFIED BY '{password}'; GRANT ALL ON {name}.* TO '{account}'@'127.0.0.1'")
        os.environ.update(DATABASE_URL=f"mysql+pymysql://{account}:{password}@127.0.0.1:{args.source_port}/{name}?charset=utf8mb4",
                          DEMO_MODE="1",APP_ENV="test",APP_SECRET=secrets.token_hex(32),PYTHONIOENCODING="utf8")
        subprocess.run([sys.executable,"-m","alembic","upgrade","head"],cwd=BACKEND,check=True)
        seed=subprocess.check_output([sys.executable,"-m","app.seed"],cwd=BACKEND).decode("utf8")
        passwords=dict(re.findall(r"^\s*(admin|gerente|cajero|almacen|cocina)\s+(\S+)",seed,re.M))
        with tempfile.TemporaryDirectory(prefix="paladar-qa-") as temp, socket.socket() as sock:
            folder=Path(temp)
            crt,pem=certificate(folder)
            sock.bind(("127.0.0.1",0))
            origin=f"https://127.0.0.1:{sock.getsockname()[1]}"
            os.environ.update(APP_ENV="production", DEMO_MODE="0", APP_ORIGIN=origin)
            sys.path.insert(0,str(BACKEND))
            server=uvicorn.Server(uvicorn.Config("app.main:app",log_level="error",ssl_certfile=str(crt),ssl_keyfile=str(pem)))
            thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
            thread.start()
            try:
                for _ in range(100):
                    if server.started:break
                    time.sleep(.1)
                assert server.started
                verify_operations(origin+"/api/v1/",crt,passwords)
            finally:
                server.should_exit=True
                thread.join(timeout=15)
            key=folder/"backup.key"
            def archive(*params):
                subprocess.run([sys.executable,str(BACKUP),*map(str,params)],check=True,stdout=subprocess.DEVNULL)
            archive("keygen","--key",key)
            archive("backup","--key",key,"--client",args.source,"--database",name,"--directory",folder,"--bin",args.bin)
            archive("restore","--key",key,"--client",args.recovery,"--database",restored,"--file",next(folder.glob("*.pib")),"--bin",args.bin)
            hashes=fingerprint(args,args.source,name)
            assert hashes == fingerprint(args,args.recovery,restored)
            assert sql(mysql,args.recovery,f"SELECT COUNT(*) FROM {restored}.login_sessions") == "0"
            print(f"HTTPS, dos cajas, reintentos, correlativos, devolución, cierres y restauración: OK. {len(hashes)} tablas coincidentes.")
    finally:
        sql(mysql,args.source,f"DROP DATABASE {name}; DROP USER IF EXISTS '{account}'@'127.0.0.1'")
        sql(mysql,args.recovery,f"DROP DATABASE IF EXISTS {restored}")


if __name__ == "__main__":
    main()
