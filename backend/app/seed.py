"""Uso: python -m app.seed   (solo DEMO_MODE=1). Crea tablas, catálogo demo y usuarios con contraseña generada localmente."""
import os, secrets, sys
from decimal import Decimal
from sqlalchemy import select
from .db import *
from .security import hash_pw

if os.environ.get("APP_ENV", "").lower() in {"prod", "production"} or os.environ.get("DEMO_MODE") != "1": sys.exit("DEMO_MODE=1 requerido")
Base.metadata.create_all(engine)
ING = {"Masa": ("g", 5000), "Salsa de tomate": ("g", 2000), "Mozzarella": ("g", 3000), "Pepperoni": ("g", 1000),
       "Jamón": ("g", 1000), "Piña": ("g", 1000), "Vegetales": ("g", 1000), "Gaseosa 500 ml": ("unidad", 10), "Agua 500 ml": ("unidad", 10)}
REC = {("Pizza Margherita", "Pizzas", 2990): {"Masa": 250, "Salsa de tomate": 80, "Mozzarella": 120},
       ("Pizza Pepperoni", "Pizzas", 3490): {"Masa": 250, "Salsa de tomate": 80, "Mozzarella": 120, "Pepperoni": 60},
       ("Pizza Hawaiana", "Pizzas", 3390): {"Masa": 250, "Salsa de tomate": 80, "Mozzarella": 120, "Jamón": 60, "Piña": 70},
       ("Pizza Vegetariana", "Pizzas", 3290): {"Masa": 250, "Salsa de tomate": 80, "Mozzarella": 120, "Vegetales": 100},
       ("Gaseosa 500 ml", "Bebidas", 500): {"Gaseosa 500 ml": 1}, ("Agua 500 ml", "Bebidas", 350): {"Agua 500 ml": 1}}
with SessionLocal() as db:
    if db.scalar(select(User).limit(1)): sys.exit("Ya sembrado (idempotente): no se hace nada.")
    ings = {}
    for n, (u, mn) in ING.items():
        i = Ingredient(name=n, unit=u, stock_min=mn, balance=0); db.add(i); ings[n] = i
    db.flush()
    for n, i in ings.items():  # saldo inicial vía kardex, no arbitrario
        q = Decimal(40000 if i.unit == "g" else 100); i.balance = q
        db.add(StockMovement(ingredient_id=i.id, tipo="ENTRADA", qty=q, balance_after=q, motivo="Carga inicial demo", actor="seed"))
    for (n, c, p), lines in REC.items():
        pr = Product(name=n, category=c, price_cent=p); db.add(pr); db.flush()
        for k, q in lines.items(): db.add(RecipeLine(product_id=pr.id, ingredient_id=ings[k].id, qty=q))
    for n in ("Cliente Demo 1", "Cliente Demo 2"): db.add(Customer(name=n))
    print("Cuentas demo (anote las contraseñas, no se vuelven a mostrar):")
    for name, role in [("admin", "admin"), ("gerente", "gerente"), ("cajero", "cajero"), ("cocina", "cocina"), ("almacen", "almacen")]:
        pw = secrets.token_urlsafe(9); db.add(User(username=name, pw_hash=hash_pw(pw), role=role)); print(f"  {name:8s} {pw}")
    db.commit()
