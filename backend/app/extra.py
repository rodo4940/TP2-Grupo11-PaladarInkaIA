"""Módulos: clientes/fidelización, devoluciones, comprobantes demo, productos/recetas, usuarios, configuración, auditoría, asistente."""
import secrets
from decimal import Decimal
from datetime import timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Header
from pydantic import BaseModel, Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from .db import *
from .security import hash_pw
from . import assistant

LEYENDA = "DOCUMENTO DE CONTROL INTERNO — SIN VALIDEZ TRIBUTARIA"
DEFAULTS = {"negocio": "El Paladar del Inka", "moneda": "PEN", "puntos_por_sol": "1", "umbral_demora_min": "20", "reserva_seguridad_pct": "10"}
ROLES = {"admin", "gerente", "cajero", "cocina", "almacen"}

def build(get_db, user, need, audit, open_session, orders_json):
    r = APIRouter(prefix="/api/v1")
    MGR, ADM, CASH = {"admin", "gerente"}, {"admin"}, {"admin", "gerente", "cajero"}
    def cfg(db):
        d = dict(DEFAULTS); d.update({k.key: k.value for k in db.scalars(select(Setting))}); return d

    # ---------- clientes y fidelización ----------
    class CustIn(BaseModel): name: str = Field(min_length=2, max_length=100); contact: str = Field("", max_length=100); consent_marketing: bool = False
    @r.get("/customers")
    def customers(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH)
        pts = dict(db.execute(select(LoyaltyEvent.customer_id, func.sum(LoyaltyEvent.points)).group_by(LoyaltyEvent.customer_id)).all())
        return [{"id": c.id, "name": c.name, "contact": c.contact, "consent": c.consent_marketing, "points": int(pts.get(c.id, 0))} for c in db.scalars(select(Customer).where(Customer.active))]
    @r.post("/customers")
    def customer_new(b: CustIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH); c = Customer(**b.model_dump()); db.add(c); audit(db, u.username, "customer.new", b.name); db.commit(); return {"id": c.id}
    @r.put("/customers/{cid}")
    def customer_edit(cid: int, b: CustIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); c = db.get(Customer, cid)
        if not c: raise HTTPException(404, "No existe")
        c.name, c.contact, c.consent_marketing = b.name, b.contact, b.consent_marketing; audit(db, u.username, "customer.edit", str(cid)); db.commit(); return {"ok": True}
    @r.get("/customers/{cid}/history")
    def customer_hist(cid: int, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH)
        return {"orders": orders_json(db, select(Order).where(Order.customer_id == cid).order_by(Order.id.desc()).limit(50)),
                "points": [{"tipo": e.tipo, "points": e.points, "order": e.order_id, "fecha": e.created.isoformat()} for e in db.scalars(select(LoyaltyEvent).where(LoyaltyEvent.customer_id == cid).order_by(LoyaltyEvent.id.desc()))]}

    # ---------- comprobantes demo ----------
    def issue(db, order, tipo, total, ref=None):
        serie = {"ticket": "T001", "boleta": "B001", "factura": "F001", "nota_credito": "NC01"}[tipo]
        serialize(db, "receipts")
        n = (db.scalar(select(func.max(DemoReceipt.numero)).where(DemoReceipt.tipo == tipo, DemoReceipt.serie == serie)) or 0) + 1
        d = DemoReceipt(order_id=order.id, tipo=tipo, serie=serie, numero=n, total_cent=total, ref_receipt_id=ref); db.add(d); db.flush(); return d
    def rj(d, o=None): return {"id": d.id, "tipo": d.tipo, "numero": f"{d.serie}-{d.numero:08d}", "order_id": d.order_id, "total_cent": d.total_cent, "ref": d.ref_receipt_id, "fecha": d.created.isoformat(), "leyenda": LEYENDA}
    @r.post("/orders/{oid}/receipt")
    def receipt(oid: int, tipo: str = "ticket", db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH)
        if tipo not in ("ticket", "boleta", "factura"): raise HTTPException(422, "Tipo inválido")
        o = db.scalar(select(Order).where(Order.id == oid).with_for_update())
        if not o or o.paid_cent <= 0: raise HTTPException(409, "Solo pedidos con pago")
        ex = db.scalar(select(DemoReceipt).where(DemoReceipt.order_id == oid, DemoReceipt.tipo == tipo))
        if ex: return rj(ex)
        d = issue(db, o, tipo, o.paid_cent); audit(db, u.username, "receipt.issue", f"{d.serie}-{d.numero}"); db.commit(); return rj(d)
    @r.get("/receipts")
    def receipts(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH); return [rj(d) for d in db.scalars(select(DemoReceipt).order_by(DemoReceipt.id.desc()).limit(100))]

    # ---------- devoluciones ----------
    class RefIn(BaseModel): order_id: int; amount_cent: int = Field(gt=0); motivo: str = Field(min_length=3, max_length=200)
    def refundable(db, o, exclude=None):
        q = select(func.coalesce(func.sum(Refund.amount_cent), 0)).where(Refund.order_id == o.id, Refund.status.in_(["SOLICITADA", "APROBADA"]))
        if exclude: q = q.where(Refund.id != exclude)
        return o.paid_cent - int(db.scalar(q))
    @r.post("/refunds")
    def refund_req(b: RefIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH)
        o = db.scalar(select(Order).where(Order.id == b.order_id).with_for_update())
        if not o or o.paid_cent <= 0: raise HTTPException(404, "Venta pagada no encontrada")
        if b.amount_cent > refundable(db, o): raise HTTPException(422, "Excede el importe reembolsable")
        pm = db.scalar(select(Payment.method).where(Payment.order_id == o.id).order_by(Payment.id.desc()))
        f = Refund(order_id=o.id, amount_cent=b.amount_cent, motivo=b.motivo, method=pm or "efectivo", requested_by=u.username)
        db.add(f); audit(db, u.username, "refund.request", f"{o.code} {b.amount_cent}"); db.commit(); return {"id": f.id, "status": f.status}
    @r.get("/refunds")
    def refunds(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, CASH)
        return [{"id": f.id, "order_id": f.order_id, "amount_cent": f.amount_cent, "motivo": f.motivo, "status": f.status, "by": f.requested_by, "approved_by": f.approved_by} for f in db.scalars(select(Refund).order_by(Refund.id.desc()).limit(100))]
    @r.post("/refunds/{fid}/decide")
    def refund_decide(fid: int, approve: bool, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR)
        serialize(db, "cash")
        f = db.scalar(select(Refund).where(Refund.id == fid).with_for_update())
        if not f: raise HTTPException(404, "No existe")
        if f.status != "SOLICITADA": raise HTTPException(409, "Ya resuelta")  # evita doble devolución
        o = db.scalar(select(Order).where(Order.id == f.order_id).with_for_update())
        f.decided = now(); f.approved_by = u.username
        if not approve:
            f.status = "RECHAZADA"; audit(db, u.username, "refund.reject", str(fid)); db.commit(); return {"status": f.status}
        s = open_session(db, u, lock=True)
        if not s: raise HTTPException(409, "Abra caja para ejecutar la devolución")
        if f.amount_cent > refundable(db, o, exclude=f.id): raise HTTPException(422, "Excede el importe reembolsable")
        f.status, f.session_id = "APROBADA", s.id
        o.refunded_cent += f.amount_cent; o.pay_status = "REEMBOLSADO" if o.refunded_cent >= o.paid_cent else "REEMBOLSADO_PARCIAL"
        if o.customer_id:
            awarded = db.scalar(select(LoyaltyEvent.points).where(LoyaltyEvent.order_id == o.id, LoyaltyEvent.tipo == "ACREDITO"))
            if awarded:
                reversed_points = -int(db.scalar(select(func.sum(LoyaltyEvent.points)).where(
                    LoyaltyEvent.order_id == o.id, LoyaltyEvent.tipo == "REVERSION")) or 0)
                target = awarded * o.refunded_cent // o.total_cent
                points = max(0, target - reversed_points)
                if points:
                    db.add(LoyaltyEvent(customer_id=o.customer_id, order_id=o.id, points=-points, tipo="REVERSION", ref=f"f{f.id}"))
        orig = db.scalar(select(DemoReceipt).where(DemoReceipt.order_id == o.id, DemoReceipt.tipo != "nota_credito"))
        nc = issue(db, o, "nota_credito", f.amount_cent, orig.id if orig else None)
        audit(db, u.username, "refund.approve", f"{o.code} {f.amount_cent}"); db.commit()
        return {"status": f.status, "nota_credito": rj(nc), "stock": "No se reincorpora comida preparada automáticamente"}

    # ---------- productos y recetas ----------
    class RecLine(BaseModel): ingredient_id: int; qty: float = Field(gt=0)
    class ProdIn(BaseModel): name: str = Field(min_length=2, max_length=100); category: str = Field(min_length=2, max_length=40); price_cent: int = Field(gt=0); recipe: list[RecLine] = []
    class IngIn(BaseModel): name: str = Field(min_length=2, max_length=100); unit: str = Field(pattern="^(g|ml|unidad)$"); stock_min: float = Field(ge=0)
    def validate_recipe(db, recipe):
        ids = [line.ingredient_id for line in recipe]
        if len(ids) != len(set(ids)):
            raise HTTPException(422, "Cada insumo debe figurar una sola vez en la receta")
        if ids and db.scalar(select(func.count(Ingredient.id)).where(Ingredient.id.in_(ids))) != len(ids):
            raise HTTPException(422, "La receta contiene un insumo inexistente")
    @r.post("/products")
    def prod_new(b: ProdIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); validate_recipe(db, b.recipe)
        p = Product(name=b.name, category=b.category, price_cent=b.price_cent); db.add(p); db.flush()
        for l in b.recipe: db.add(RecipeLine(product_id=p.id, ingredient_id=l.ingredient_id, qty=Decimal(str(l.qty))))
        audit(db, u.username, "product.new", b.name); db.commit(); return {"id": p.id}
    @r.put("/products/{pid}")
    def prod_edit(pid: int, b: ProdIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); p = db.get(Product, pid)
        if not p: raise HTTPException(404, "No existe")
        validate_recipe(db, b.recipe)
        p.name, p.category, p.price_cent = b.name, b.category, b.price_cent  # afecta pedidos futuros; los pedidos conservan snapshot
        for l in db.scalars(select(RecipeLine).where(RecipeLine.product_id == pid)): db.delete(l)
        for l in b.recipe: db.add(RecipeLine(product_id=pid, ingredient_id=l.ingredient_id, qty=Decimal(str(l.qty))))
        audit(db, u.username, "product.edit", f"{pid} precio={b.price_cent}"); db.commit(); return {"ok": True}
    @r.delete("/products/{pid}")
    def prod_archive(pid: int, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); p = db.get(Product, pid)
        if not p: raise HTTPException(404, "No existe")
        p.active = False; audit(db, u.username, "product.archive", str(pid)); db.commit(); return {"ok": True}  # archivado, nunca borrado
    @r.get("/products/{pid}/recipe")
    def recipe(pid: int, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR | {"almacen"})
        return [{"ingredient_id": i.id, "name": i.name, "unit": i.unit, "qty": float(l.qty)} for l, i in db.execute(select(RecipeLine, Ingredient).join(Ingredient).where(RecipeLine.product_id == pid))]
    @r.post("/ingredients")
    def ing_new(b: IngIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR | {"almacen"})
        i = Ingredient(name=b.name, unit=b.unit, stock_min=Decimal(str(b.stock_min)), balance=0)
        db.add(i); audit(db, u.username, "ingredient.new", b.name)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if db.scalar(select(Ingredient.id).where(Ingredient.name == b.name)):
                raise HTTPException(409, "Ya existe un insumo con ese nombre")
            raise
        return {"id": i.id}

    # ---------- usuarios, configuración, auditoría ----------
    class UserIn(BaseModel): username: str = Field(pattern="^[a-z0-9_]{3,30}$"); role: str
    class UserPatch(BaseModel): role: Optional[str] = None; active: Optional[bool] = None
    def admins(db): return db.scalar(select(func.count(User.id)).where(User.role == "admin", User.active))
    @r.get("/users")
    def users(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); return [{"id": x.id, "username": x.username, "role": x.role, "active": x.active} for x in db.scalars(select(User))]
    @r.post("/users")
    def user_new(b: UserIn, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, ADM)
        if b.role not in ROLES: raise HTTPException(422, "Rol inválido")
        if db.scalar(select(User.id).where(User.username == b.username)): raise HTTPException(409, "Usuario existente")
        pw = secrets.token_urlsafe(18); db.add(User(username=b.username, role=b.role, pw_hash=hash_pw(pw))); audit(db, u.username, "user.new", b.username); db.commit()
        return {"username": b.username, "password_temporal": pw}  # se muestra una sola vez
    @r.patch("/users/{uid}")
    def user_patch(uid: int, b: UserPatch, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, ADM); serialize(db, "users"); t = db.get(User, uid)
        if not t: raise HTTPException(404, "No existe")
        if t.id == u.id and (b.role not in (None, t.role) or b.active is False): raise HTTPException(403, "No puede modificar su propio rol o estado")
        if b.role is not None and b.role not in ROLES: raise HTTPException(422, "Rol inválido")
        was_admin = t.role == "admin" and t.active
        if b.role is not None: t.role = b.role
        if b.active is not None: t.active = b.active
        if was_admin and not (t.role == "admin" and t.active) and admins(db) < 1: db.rollback(); raise HTTPException(409, "Debe quedar al menos un administrador activo")
        if b.role is not None or b.active is False:
            db.execute(delete(LoginSession).where(LoginSession.user_id == uid))
        audit(db, u.username, "user.patch", f"{t.username} {b.model_dump(exclude_none=True)}"); db.commit(); return {"ok": True}
    @r.post("/users/{uid}/revoke-sessions")
    def revoke_sessions(uid: int, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, ADM)
        if not db.get(User, uid): raise HTTPException(404, "Usuario no encontrado")
        revoked = db.execute(delete(LoginSession).where(LoginSession.user_id == uid)).rowcount
        audit(db, u.username, "user.revoke", str(uid)); db.commit()
        return {"revoked": revoked}

    @r.get("/settings")
    def settings_get(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); return cfg(db)
    @r.put("/settings")
    def settings_put(b: dict, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, ADM)
        rng = {"puntos_por_sol": (0, 100), "umbral_demora_min": (1, 240), "reserva_seguridad_pct": (0, 100)}
        for k, v in b.items():
            if k not in DEFAULTS: raise HTTPException(422, f"Clave desconocida: {k}")
            if k in rng:
                try: ok = rng[k][0] <= int(v) <= rng[k][1]
                except Exception: ok = False
                if not ok: raise HTTPException(422, f"{k} fuera de rango {rng[k]}")
            row = db.get(Setting, k) or Setting(key=k, value=""); row.value = str(v)[:200]; db.add(row)
        audit(db, u.username, "settings.put", str(list(b))); db.commit(); return cfg(db)
    @r.get("/audit")
    def audit_list(db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR); return [{"actor": a.actor, "action": a.action, "detail": a.detail, "fecha": a.created.isoformat()} for a in db.scalars(select(AuditEvent).order_by(AuditEvent.id.desc()).limit(200))]

    # ---------- asistente (solo lectura, determinista; el chat generativo NO está habilitado) ----------
    class Ask(BaseModel): q: str = Field(min_length=2, max_length=300)
    @r.post("/ai/ask")
    def ask(b: Ask, db: Session = Depends(get_db), u: User = Depends(user)):
        need(u, MGR | {"almacen"})
        return assistant.respond(db, b.q, cfg(db), u.role)
    return r
