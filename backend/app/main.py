import hashlib, json, secrets
from collections import defaultdict
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from decimal import Decimal
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Request, Response, Header
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from .db import *
from .security import check_pw, hash_pw, token_hash
from sqlalchemy import delete
from . import forecast
from .assistant import net_sales

PRODUCTION = os.environ.get("APP_ENV", "dev").lower() in {"production", "prod"}
ORIGIN = os.environ.get("APP_ORIGIN", "").rstrip("/")


@asynccontextmanager
async def lifespan(app):
    if PRODUCTION:
        origin = urlsplit(ORIGIN)
        if origin.scheme != "https" or not origin.hostname or origin.username is not None or origin.password is not None or origin.path or origin.query or origin.fragment:
            raise RuntimeError("Configura APP_ORIGIN con la dirección HTTPS exacta de las cajas")
        if os.environ.get("DEMO_MODE") != "0" or len(os.environ.get("APP_SECRET", "")) < 32:
            raise RuntimeError("Producción requiere DEMO_MODE=0 y un APP_SECRET aleatorio de 32 caracteres o más")
        if engine.dialect.name not in {"mysql", "mariadb"}:
            raise RuntimeError("Configura DATABASE_URL de MariaDB antes de iniciar producción")
        with SessionLocal() as db:
            if db.scalar(text("SELECT version_num FROM alembic_version")) != "0002":
                raise RuntimeError("Ejecuta alembic upgrade head antes de iniciar")
            if not db.scalar(select(User.id).where(User.active, User.role == "admin").limit(1)):
                raise RuntimeError("Crea una cuenta de administración individual antes de iniciar")
            for account in db.scalars(select(User).where(User.active)):
                if check_pw(account.username + "2026", account.pw_hash) or check_pw("TestPass123", account.pw_hash):
                    raise RuntimeError("Sustituye las contraseñas de demostración antes de iniciar")
    yield


app = FastAPI(title="Paladar Inka AI", docs_url="/api/docs" if not PRODUCTION else None,
              redoc_url=None, openapi_url=None if PRODUCTION else "/openapi.json", lifespan=lifespan)
API = "/api/v1"

@app.middleware("http")
async def response_policy(request, call_next):
    if PRODUCTION and request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        if origin is not None and origin != ORIGIN:
            return JSONResponse({"detail": "Origen no permitido"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith(API):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if PRODUCTION:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response
ROLES_PAY = {"admin", "gerente", "cajero"}
ROLES_ORDER = {"admin", "gerente", "cajero"}
ROLES_STOCK = {"admin", "gerente", "almacen"}
ROLES_REPORT = {"admin", "gerente"}
FLOW = {"CONFIRMADO": ["EN_PREPARACION", "CANCELADO"], "EN_PREPARACION": ["HORNEANDO", "LISTO"], "HORNEANDO": ["LISTO"], "LISTO": ["ENTREGADO"]}
KITCHEN = {("CONFIRMADO", "EN_PREPARACION"), ("EN_PREPARACION", "HORNEANDO"), ("HORNEANDO", "LISTO"), ("EN_PREPARACION", "LISTO")}

def get_db():
    db = SessionLocal()
    try: yield db
    finally: db.close()

def user(request: Request, db: Session = Depends(get_db)) -> User:
    u = db.scalar(select(User).join(LoginSession).where(LoginSession.token_hash == token_hash(request.cookies.get("sid", "")), LoginSession.expires > now()))
    if not u or not u.active: raise HTTPException(401, "Sesión inválida")
    return u

def need(u: User, roles): 
    if u.role not in roles: raise HTTPException(403, "Permiso insuficiente")

def audit(db, actor, action, detail=""): db.add(AuditEvent(actor=actor, action=action, detail=detail[:500]))

@app.exception_handler(Exception)
async def boom(request, exc):
    return JSONResponse({"error": "Error interno"}, status_code=500)  # sin trazas al cliente

# ---------- servicio ----------
@app.get(API + "/health")
def health(): return {"ok": True}

@app.get(API + "/ready")
def ready(db: Session = Depends(get_db)):
    try:
        if db.scalar(select(func.count(OperationLock.name))) != 4: raise RuntimeError("Esquema incompleto")
        return {"db": "ok", "development_tools": not PRODUCTION}
    except Exception: raise HTTPException(503, "BD no disponible")

# ---------- identidad ----------
class Login(BaseModel): username: str = Field(max_length=50); password: str = Field(max_length=512)

@app.post(API + "/auth/login")
def login(b: Login, resp: Response, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.username == b.username).with_for_update())
    if PRODUCTION and u and db.scalar(select(func.count(AuditEvent.id)).where(
        AuditEvent.actor == u.username, AuditEvent.action == "login.failed", AuditEvent.created >= now() - timedelta(minutes=10)
    )) >= 10:
        raise HTTPException(429, "Demasiados intentos. Reintenta en diez minutos.")
    if not u or not u.active or not check_pw(b.password, u.pw_hash):
        if PRODUCTION and u:
            audit(db, u.username, "login.failed"); db.commit()
        raise HTTPException(401, "Credenciales inválidas")
    raw_token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires <= now()))
    db.add(LoginSession(token_hash=token_hash(raw_token), user_id=u.id, expires=now() + timedelta(hours=8)))
    resp.set_cookie("sid", raw_token, httponly=True, secure=PRODUCTION, samesite="strict", max_age=8 * 3600)
    audit(db, u.username, "login"); db.commit()
    return {"username": u.username, "role": u.role}

@app.post(API + "/auth/logout")
def logout(request: Request, resp: Response, db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash(request.cookies.get("sid", ""))))
    db.commit()
    resp.delete_cookie("sid", secure=PRODUCTION, httponly=True, samesite="strict")
    return {"ok": True}

@app.get(API + "/auth/me")
def me(u: User = Depends(user)): return {"username": u.username, "role": u.role}

class PasswordChange(BaseModel):
    current: str = Field(max_length=512)
    new: str = Field(min_length=14, max_length=512)

@app.post(API + "/auth/password")
def change_password(b: PasswordChange, resp: Response, u: User = Depends(user), db: Session = Depends(get_db)):
    account = db.scalar(select(User).where(User.id == u.id).with_for_update().execution_options(populate_existing=True))
    if not account.active or not check_pw(b.current, account.pw_hash):
        raise HTTPException(403, "Contraseña actual incorrecta")
    if b.current == b.new:
        raise HTTPException(422, "Elige una contraseña diferente")
    account.pw_hash = hash_pw(b.new)
    db.execute(delete(LoginSession).where(LoginSession.user_id == account.id))
    audit(db, account.username, "password.change"); db.commit()
    resp.delete_cookie("sid", secure=PRODUCTION, httponly=True, samesite="strict")
    return {"ok": True}

# ---------- catálogo / inventario ----------
@app.get(API + "/products")
def products(db: Session = Depends(get_db), u: User = Depends(user)):
    available = {}
    quantities = select(RecipeLine.product_id, RecipeLine.qty, Ingredient.balance).join(Ingredient).join(
        Product, Product.id == RecipeLine.product_id).where(Product.active)
    for product_id, qty, balance in db.execute(quantities):
        count = int(balance // qty)
        available[product_id] = min(count, available.get(product_id, count))
    out = []
    for p in db.scalars(select(Product).where(Product.active)):
        avail = available.get(p.id, 999)
        out.append({"id": p.id, "name": p.name, "category": p.category, "price_cent": p.price_cent, "available": avail})
    return out

@app.get(API + "/inventory")
def inventory(db: Session = Depends(get_db), u: User = Depends(user)):
    return [{"id": i.id, "name": i.name, "unit": i.unit, "balance": float(i.balance), "min": float(i.stock_min),
             "status": "AGOTADO" if i.balance <= 0 else "BAJO" if i.balance < i.stock_min else "OK"}
            for i in db.scalars(select(Ingredient).order_by(Ingredient.name))]

class StockIn(BaseModel):
    ingredient_id: int; qty: float = Field(gt=0); motivo: str = Field(min_length=3, max_length=200)

@app.post(API + "/inventory/entry")
def entry(b: StockIn, db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_STOCK)
    ing = db.scalar(select(Ingredient).where(Ingredient.id == b.ingredient_id).with_for_update())
    if not ing: raise HTTPException(404, "Insumo no existe")
    ing.balance = Decimal(ing.balance) + Decimal(str(b.qty))
    db.add(StockMovement(ingredient_id=ing.id, tipo="ENTRADA", qty=Decimal(str(b.qty)), balance_after=ing.balance, motivo=b.motivo, actor=u.username))
    audit(db, u.username, "stock.entry", f"{ing.name} +{b.qty}"); db.commit()
    return {"balance": float(ing.balance)}

@app.get(API + "/kardex")
def kardex(ingredient_id: Optional[int] = None, limit: int = 100, db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_STOCK)
    q = select(StockMovement, Ingredient.name).join(Ingredient).order_by(StockMovement.id.desc()).limit(min(limit, 500))
    if ingredient_id: q = q.where(StockMovement.ingredient_id == ingredient_id)
    return [{"id": m.id, "insumo": n, "tipo": m.tipo, "qty": float(m.qty), "saldo": float(m.balance_after),
             "pedido": m.order_id, "motivo": m.motivo, "actor": m.actor, "fecha": m.created.isoformat()} for m, n in db.execute(q)]

@app.get(API + "/inventory/reconcile")
def reconcile(db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_STOCK)
    rows = db.execute(select(Ingredient.name, Ingredient.balance, func.coalesce(func.sum(StockMovement.qty), 0))
                      .outerjoin(StockMovement).group_by(Ingredient.id)).all()
    return [{"insumo": n, "saldo": float(b), "suma_movimientos": float(s), "ok": Decimal(b) == Decimal(s)} for n, b, s in rows]

# ---------- pedidos ----------
class LineIn(BaseModel): product_id: int; qty: int = Field(ge=1, le=50); note: str = Field("", max_length=200)
class OrderIn(BaseModel): lines: list[LineIn] = Field(min_length=1); channel: str = "local"; table_code: str = Field("", max_length=20); customer_id: Optional[int] = None

def order_json(db, o, ls=None):
    if ls is None:
        ls = db.scalars(select(OrderLine).where(OrderLine.order_id == o.id).order_by(OrderLine.id)).all()
    return {"id": o.id, "code": o.code, "status": o.status, "pay_status": o.pay_status, "channel": o.channel, "table": o.table_code,
            "total_cent": o.total_cent, "paid_cent": o.paid_cent, "due_cent": o.total_cent - o.paid_cent, "created": o.created.isoformat(),
            "lines": [{"name": l.name, "qty": l.qty, "price_cent": l.price_cent, "note": l.note} for l in ls]}

def orders_json(db, query):
    orders = db.scalars(query).all()
    if not orders:
        return []
    lines = defaultdict(list)
    for line in db.scalars(select(OrderLine).where(OrderLine.order_id.in_([o.id for o in orders])).order_by(OrderLine.id)):
        lines[line.order_id].append(line)
    return [order_json(db, o, lines[o.id]) for o in orders]

@app.post(API + "/orders")
def create_order(b: OrderIn, db: Session = Depends(get_db), u: User = Depends(user), idempotency_key: str = Header(...)):
    need(u, ROLES_ORDER)
    serialize(db, "orders")
    h = hashlib.sha256(json.dumps(b.model_dump(), sort_keys=True).encode()).hexdigest()
    prev = db.scalar(select(Order).where(Order.idem_key == idempotency_key))
    if prev:
        if prev.input_hash != h: raise HTTPException(409, "Misma clave con contenido distinto")
        return order_json(db, prev)
    try:
        if b.customer_id is not None and not db.scalar(select(Customer.id).where(Customer.id == b.customer_id, Customer.active)):
            raise HTTPException(422, "Selecciona un cliente activo")
        prods = {p.id: p for p in db.scalars(select(Product).where(Product.id.in_([l.product_id for l in b.lines]), Product.active))}
        total, need_ing = 0, {}
        for l in b.lines:
            p = prods.get(l.product_id)
            if not p: raise HTTPException(422, "Producto inválido")
            total += p.price_cent * l.qty  # precio recalculado en servidor (RN-02)
            rl = db.scalars(select(RecipeLine).where(RecipeLine.product_id == p.id)).all()
            for r in rl: need_ing[r.ingredient_id] = need_ing.get(r.ingredient_id, Decimal(0)) + Decimal(r.qty) * l.qty
        locked = {}
        for iid in sorted(need_ing):  # orden estable → evita deadlocks
            locked[iid] = db.scalar(select(Ingredient).where(Ingredient.id == iid).with_for_update())
        for iid, q in need_ing.items():
            if Decimal(locked[iid].balance) < q: raise HTTPException(409, f"Stock insuficiente: {locked[iid].name}")
        o = Order(code="P-TMP" + idempotency_key[:12], idem_key=idempotency_key, input_hash=h, total_cent=total,
                  channel=b.channel, table_code=b.table_code, customer_id=b.customer_id, actor=u.username)
        db.add(o); db.flush(); o.code = f"P-{o.id:04d}"
        for l in b.lines:
            p = prods[l.product_id]
            db.add(OrderLine(order_id=o.id, product_id=p.id, name=p.name, qty=l.qty, price_cent=p.price_cent, note=l.note))
        for iid, q in need_ing.items():
            ing = locked[iid]; ing.balance = Decimal(ing.balance) - q
            db.add(StockMovement(ingredient_id=iid, tipo="CONSUMO", qty=-q, balance_after=ing.balance, order_id=o.id, motivo="Pedido confirmado", actor=u.username))
        db.add(OrderEvent(order_id=o.id, from_status="BORRADOR", to_status="CONFIRMADO", actor=u.username))
        audit(db, u.username, "order.confirm", o.code); db.commit()
        return order_json(db, o)
    except Exception:
        db.rollback(); raise

@app.get(API + "/orders")
def list_orders(status: Optional[str] = None, db: Session = Depends(get_db), u: User = Depends(user)):
    q = select(Order).order_by(Order.id.desc()).limit(100)
    if status: q = q.where(Order.status == status)
    if u.role == "cocina": q = q.where(Order.status.in_(["CONFIRMADO", "EN_PREPARACION", "HORNEANDO", "LISTO"]))
    return orders_json(db, q)

class StatusIn(BaseModel): to: str; motivo: str = Field("", max_length=200)

@app.get(API + "/orders/{oid}/tracking")
def order_tracking(oid: int, db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_ORDER | {"cocina"})
    order = db.get(Order, oid)
    if not order: raise HTTPException(404, "Pedido no encontrado")
    customer = db.get(Customer, order.customer_id) if order.customer_id and u.role != "cocina" else None
    events = db.scalars(select(OrderEvent).where(OrderEvent.order_id == oid).order_by(OrderEvent.id))
    return {"customer": customer.name if customer else None, "channel": order.channel, "table": order.table_code,
            "events": [{"status": e.to_status, "time": e.created.isoformat() + "Z", "actor": e.actor} for e in events]}

@app.post(API + "/orders/{oid}/status")
def set_status(oid: int, b: StatusIn, db: Session = Depends(get_db), u: User = Depends(user)):
    o = db.scalar(select(Order).where(Order.id == oid).with_for_update())
    if not o: raise HTTPException(404, "No existe")
    if b.to not in FLOW.get(o.status, []): raise HTTPException(409, "Transición no permitida")
    step = (o.status, b.to)
    if step in KITCHEN: need(u, {"admin", "gerente", "cocina"})
    elif b.to == "ENTREGADO":
        need(u, {"admin", "gerente", "cajero"})
        if o.pay_status != "PAGADO": raise HTTPException(409, "No se entrega un pedido sin pagar")
    elif b.to == "CANCELADO":
        need(u, {"admin", "gerente"})
        if o.paid_cent > 0: raise HTTPException(409, "Pedido pagado: resolver reembolso primero")
        if len(b.motivo) < 3: raise HTTPException(422, "Motivo obligatorio")
        movs = db.scalars(select(StockMovement).where(StockMovement.order_id == o.id, StockMovement.tipo == "CONSUMO")).all()
        for m in movs:  # reversión compensatoria, una sola vez (el estado CANCELADO es terminal)
            ing = db.scalar(select(Ingredient).where(Ingredient.id == m.ingredient_id).with_for_update())
            ing.balance = Decimal(ing.balance) + (-Decimal(m.qty))
            db.add(StockMovement(ingredient_id=ing.id, tipo="REVERSION", qty=-Decimal(m.qty), balance_after=ing.balance, order_id=o.id, motivo=b.motivo, actor=u.username))
    db.add(OrderEvent(order_id=o.id, from_status=o.status, to_status=b.to, actor=u.username, motivo=b.motivo))
    o.status = b.to; audit(db, u.username, "order.status", f"{o.code}->{b.to}"); db.commit()
    return order_json(db, o)

# ---------- caja y cobro ----------
class Open(BaseModel): opening_cent: int = Field(ge=0)
class Close(BaseModel): declared_cent: int = Field(ge=0)
class Pay(BaseModel): method: str = Field(pattern="^(efectivo|tarjeta|yape|plin)$"); amount_cent: int = Field(gt=0); received_cent: int = Field(gt=0)

def open_session(db, u, lock=False):
    q = select(CashSession).where(CashSession.user_id == u.id, CashSession.status == "ABIERTA")
    return db.scalar(q.with_for_update() if lock else q)

def cash_expected(db, s):
    cash = db.scalar(select(func.coalesce(func.sum(Payment.amount_cent), 0)).where(Payment.session_id == s.id, Payment.method == "efectivo"))
    ref = db.scalar(select(func.coalesce(func.sum(Refund.amount_cent), 0)).where(Refund.session_id == s.id, Refund.status == "APROBADA", Refund.method == "efectivo"))
    return s.opening_cent + int(cash) - int(ref)

@app.post(API + "/cash/open")
def cash_open(b: Open, db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_PAY)
    serialize(db, "cash")
    if open_session(db, u): raise HTTPException(409, "Ya hay una caja abierta")
    s = CashSession(user_id=u.id, opening_cent=b.opening_cent); db.add(s); audit(db, u.username, "cash.open"); db.commit()
    return {"id": s.id, "opening_cent": s.opening_cent}

@app.get(API + "/cash/current")
def cash_current(db: Session = Depends(get_db), u: User = Depends(user)):
    s = open_session(db, u)
    return {"open": bool(s), "id": s.id if s else None, "opening_cent": s.opening_cent if s else 0, "expected_cent": cash_expected(db, s) if s else 0}

@app.post(API + "/cash/close")
def cash_close(b: Close, db: Session = Depends(get_db), u: User = Depends(user)):
    serialize(db, "cash")
    s = open_session(db, u, lock=True)
    if not s: raise HTTPException(409, "No hay caja abierta")
    s.expected_cent = cash_expected(db, s); s.declared_cent = b.declared_cent; s.status = "CERRADA"; s.closed = now()
    audit(db, u.username, "cash.close", f"dif={b.declared_cent - s.expected_cent}"); db.commit()
    return {"expected_cent": s.expected_cent, "declared_cent": s.declared_cent, "difference_cent": s.declared_cent - s.expected_cent}

@app.post(API + "/orders/{oid}/pay")
def pay(oid: int, b: Pay, db: Session = Depends(get_db), u: User = Depends(user), idempotency_key: str = Header(...)):
    need(u, ROLES_PAY)
    serialize(db, "cash")
    prev = db.scalar(select(Payment).where(Payment.idem_key == idempotency_key))
    if prev:
        if (prev.order_id, prev.amount_cent, prev.method, prev.received_cent) != (oid, b.amount_cent, b.method, b.received_cent): raise HTTPException(409, "Misma clave con contenido distinto")
        return order_json(db, db.get(Order, oid))
    s = open_session(db, u, lock=True)
    if not s: raise HTTPException(409, "Abra caja antes de cobrar")
    o = db.scalar(select(Order).where(Order.id == oid).with_for_update())
    if not o or o.status == "CANCELADO": raise HTTPException(404, "Pedido no cobrable")
    due = o.total_cent - o.paid_cent
    if b.amount_cent > due: raise HTTPException(422, "Excede el saldo adeudado")
    if b.method == "efectivo" and b.received_cent < b.amount_cent: raise HTTPException(422, "Recibido insuficiente")
    change = b.received_cent - b.amount_cent if b.method == "efectivo" else 0
    db.add(Payment(order_id=o.id, session_id=s.id, method=b.method, amount_cent=b.amount_cent, received_cent=b.received_cent, change_cent=change, idem_key=idempotency_key))
    o.paid_cent += b.amount_cent; o.pay_status = "PAGADO" if o.paid_cent == o.total_cent else "PARCIAL"
    if o.pay_status == "PAGADO" and o.customer_id:  # puntos una sola vez (UNIQUE order/tipo/ref)
        ppu = db.scalar(select(Setting.value).where(Setting.key == "puntos_por_sol"))
        if not db.scalar(select(LoyaltyEvent.id).where(LoyaltyEvent.order_id == o.id, LoyaltyEvent.tipo == "ACREDITO")):
            awarded = (o.total_cent // 100) * int(ppu or 1)
            db.add(LoyaltyEvent(customer_id=o.customer_id, order_id=o.id, points=awarded, tipo="ACREDITO"))
            previous_refunds = awarded * o.refunded_cent // o.total_cent
            if previous_refunds:
                db.add(LoyaltyEvent(customer_id=o.customer_id, order_id=o.id, points=-previous_refunds,
                                   tipo="REVERSION", ref="antes_del_pago_final"))
    audit(db, u.username, "order.pay", f"{o.code} {b.amount_cent}"); db.commit()
    return order_json(db, o)

# ---------- dashboard e IA ----------
@app.get(API + "/dashboard")
def dashboard(db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_REPORT)
    day = restaurant_day_start()
    sales = net_sales(db, day, day + timedelta(days=1))
    n_paid = db.scalar(select(func.count(Order.id)).where(Order.pay_status == "PAGADO", Order.created >= day))
    active = db.scalar(select(func.count(Order.id)).where(Order.status.in_(["CONFIRMADO", "EN_PREPARACION", "HORNEANDO", "LISTO"])))
    crit = db.scalar(select(func.count(Ingredient.id)).where(Ingredient.balance < Ingredient.stock_min))
    top = db.execute(select(OrderLine.name, func.sum(OrderLine.qty).label("q")).join(Order).where(Order.created >= day, Order.status != "CANCELADO")
                     .group_by(OrderLine.name).order_by(text("q DESC")).limit(5)).all()
    return {"sales_cent": sales, "paid_orders": n_paid, "avg_ticket_cent": (sales // n_paid) if n_paid else None,
            "active_orders": active, "critical_stock": crit, "top": [{"name": n, "qty": int(q)} for n, q in top]}

@app.get(API + "/ai/forecast")
def ai_forecast(db: Session = Depends(get_db), u: User = Depends(user)):
    need(u, ROLES_REPORT)
    return forecast.restaurant_forecast(db)

from .extra import build
app.include_router(build(get_db, user, need, audit, open_session, orders_json))

@app.get(API + "/reports/summary")
def report_summary(db: Session = Depends(get_db), u: User = Depends(user)):
    from datetime import timedelta
    need(u, ROLES_REPORT)
    # Stored timestamps are UTC. The restaurant closes its reporting day at midnight in Lima.
    today = restaurant_day_start()
    start = today - timedelta(days=6)
    days = {start.date() + timedelta(days=i): 0 for i in range(7)}
    for stamp, amount in db.execute(select(Payment.created, Payment.amount_cent).where(Payment.created >= start)):
        days[(stamp - timedelta(hours=5)).date()] += amount
    for stamp, amount in db.execute(select(Refund.decided, Refund.amount_cent).where(Refund.status == "APROBADA", Refund.decided >= start)):
        days[(stamp - timedelta(hours=5)).date()] -= amount
    categories = db.execute(select(Product.category, func.sum(OrderLine.qty * OrderLine.price_cent))
                            .select_from(OrderLine).join(Product).join(Order)
                            .where(Order.created >= today, Order.status != "CANCELADO").group_by(Product.category))
    clients = db.scalar(select(func.count(func.distinct(Order.customer_id))).where(Order.created >= today, Order.status != "CANCELADO"))
    return {"days": [{"date": d.isoformat(), "amount": a} for d, a in days.items()],
            "categories": [{"name": n, "amount": int(a)} for n, a in categories], "customers": clients}

@app.get(API + "/development/workspace")
def development_workspace(u: User = Depends(user)):
    if PRODUCTION: raise HTTPException(404, "No disponible")
    from pathlib import Path
    from platform import python_version
    from importlib.metadata import version
    need(u, {"admin"})
    project = Path(__file__).resolve().parents[2]
    sections = {}
    for directory, pattern in [("backend/app", "*.py"), ("frontend", "*"), ("scripts", "*.ps1"),
                               ("backend/tests", "test_*.py"), ("tests/e2e", "*.js")]:
        sections[directory] = sorted(p.name for p in (project / directory).glob(pattern)
                                     if p.is_file() and p.suffix in {".py", ".js", ".ps1", ".html", ".css"})
    return {"project": project.name, "sections": sections,
            "runtime": {"Python": python_version(), "FastAPI": version("fastapi"), "SQLAlchemy": version("SQLAlchemy")}}

app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "..", "frontend"), html=True), name="ui")
