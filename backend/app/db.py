import os
from datetime import datetime, timezone, timedelta
from sqlalchemy import create_engine, String, Integer, Numeric, ForeignKey, DateTime, Boolean, Text, UniqueConstraint
from sqlalchemy import event, update
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./dev.db")
engine = create_engine(DATABASE_URL, pool_pre_ping=True, **({"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {"isolation_level": "READ COMMITTED"}))
SessionLocal = sessionmaker(engine, expire_on_commit=False)
now = lambda: datetime.now(timezone.utc).replace(tzinfo=None)

def restaurant_day_start():
    local_day = (now() - timedelta(hours=5)).date()
    return datetime.combine(local_day, datetime.min.time()) + timedelta(hours=5)

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    pw_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[str] = mapped_column(String(20))  # admin, gerente, cajero, cocina, almacen
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(40))
    price_cent: Mapped[int] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Ingredient(Base):
    __tablename__ = "ingredients"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    unit: Mapped[str] = mapped_column(String(10))  # g, ml, unidad
    stock_min: Mapped[float] = mapped_column(Numeric(14, 3), default=0)
    balance: Mapped[float] = mapped_column(Numeric(14, 3), default=0)

class RecipeLine(Base):
    __tablename__ = "recipe_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"))
    qty: Mapped[float] = mapped_column(Numeric(14, 3))

class StockMovement(Base):
    __tablename__ = "stock_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # ENTRADA, CONSUMO, REVERSION, AJUSTE, MERMA
    qty: Mapped[float] = mapped_column(Numeric(14, 3))  # firmada
    balance_after: Mapped[float] = mapped_column(Numeric(14, 3))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True, index=True)
    motivo: Mapped[str] = mapped_column(String(200), default="")
    actor: Mapped[str] = mapped_column(String(50))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    idem_key: Mapped[str] = mapped_column(String(80), unique=True)
    input_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="CONFIRMADO")
    pay_status: Mapped[str] = mapped_column(String(20), default="SIN_PAGO")
    channel: Mapped[str] = mapped_column(String(20), default="local")
    table_code: Mapped[str] = mapped_column(String(20), default="")
    total_cent: Mapped[int] = mapped_column(Integer)
    paid_cent: Mapped[int] = mapped_column(Integer, default=0)
    actor: Mapped[str] = mapped_column(String(50))
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    refunded_cent: Mapped[int] = mapped_column(Integer, default=0)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated: Mapped[datetime] = mapped_column(DateTime, default=now, onupdate=now)

class OrderLine(Base):
    __tablename__ = "order_lines"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    name: Mapped[str] = mapped_column(String(100))  # snapshot
    qty: Mapped[int] = mapped_column(Integer)
    price_cent: Mapped[int] = mapped_column(Integer)  # snapshot
    note: Mapped[str] = mapped_column(String(200), default="")

class OrderEvent(Base):
    __tablename__ = "order_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    from_status: Mapped[str] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(50))
    motivo: Mapped[str] = mapped_column(String(200), default="")
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class CashSession(Base):
    __tablename__ = "cash_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    opening_cent: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(10), default="ABIERTA")
    declared_cent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    expected_cent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opened: Mapped[datetime] = mapped_column(DateTime, default=now)
    closed: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class Payment(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("cash_sessions.id"), index=True)
    method: Mapped[str] = mapped_column(String(20))
    amount_cent: Mapped[int] = mapped_column(Integer)
    received_cent: Mapped[int] = mapped_column(Integer)
    change_cent: Mapped[int] = mapped_column(Integer, default=0)
    idem_key: Mapped[str] = mapped_column(String(80), unique=True)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(60))
    detail: Mapped[str] = mapped_column(Text, default="")
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    contact: Mapped[str] = mapped_column(String(100), default="")
    consent_marketing: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class LoyaltyEvent(Base):
    __tablename__ = "loyalty_events"
    __table_args__ = (UniqueConstraint("order_id", "tipo", "ref", name="uq_loy"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    points: Mapped[int] = mapped_column(Integer)  # firmado
    tipo: Mapped[str] = mapped_column(String(20))  # ACREDITO / REVERSION
    ref: Mapped[str] = mapped_column(String(40), default="")
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Refund(Base):
    __tablename__ = "refunds"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    amount_cent: Mapped[int] = mapped_column(Integer)
    motivo: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(12), default="SOLICITADA")  # SOLICITADA/APROBADA/RECHAZADA
    method: Mapped[str] = mapped_column(String(20), default="efectivo")
    session_id: Mapped[int | None] = mapped_column(ForeignKey("cash_sessions.id"), nullable=True)
    requested_by: Mapped[str] = mapped_column(String(50))
    approved_by: Mapped[str | None] = mapped_column(String(50), nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)
    decided: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

class DemoReceipt(Base):
    __tablename__ = "demo_receipts"
    __table_args__ = (UniqueConstraint("tipo", "serie", "numero", name="uq_receipt"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))  # ticket, boleta, factura, nota_credito
    serie: Mapped[str] = mapped_column(String(6))
    numero: Mapped[int] = mapped_column(Integer)
    total_cent: Mapped[int] = mapped_column(Integer)
    ref_receipt_id: Mapped[int | None] = mapped_column(ForeignKey("demo_receipts.id"), nullable=True)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)

class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[str] = mapped_column(String(200))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime, index=True)


class OperationLock(Base):
    __tablename__ = "operation_locks"
    name: Mapped[str] = mapped_column(String(20), primary_key=True)


@event.listens_for(OperationLock.__table__, "after_create")
def initialize_locks(table, connection, **kwargs):
    connection.execute(table.insert(), [{"name": key} for key in ("orders", "cash", "receipts", "users")])


def serialize(db, name):
    # An update obtains a transaction-scoped row lock on MariaDB and a write lock on SQLite.
    locked = db.execute(update(OperationLock).where(OperationLock.name == name).values(name=name))
    if locked.rowcount != 1:
        raise RuntimeError("Falta inicializar el esquema de operaciones")
