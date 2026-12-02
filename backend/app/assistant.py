"""Consultas operativas de solo lectura. Cada respuesta identifica la fuente utilizada."""
import re
import unicodedata
from datetime import timedelta

from sqlalchemy import select, func
from . import forecast
from .db import Ingredient, Order, OrderLine, Payment, Product, RecipeLine, Refund, now, restaurant_day_start


def normalize(value):
    text = unicodedata.normalize("NFKD", value.casefold())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def answer(text, module, mode="Datos del restaurante"):
    return {"respuesta": text, "modulo": module, "modo": mode}


def period(q, default_week=False):
    today = restaurant_day_start()
    tomorrow = today + timedelta(days=1)
    periods = re.findall(r"\b(?:anteayer|ayer|hoy|semana pasada|esta semana|mes pasado|este mes|ultimos (?:7|siete) dias)\b", q)
    if len(set(periods)) > 1 or re.search(r"\b(?:desde|hasta|entre|compar\w*)\b", q):
        return None
    if "anteayer" in q:
        return today - timedelta(days=2), today - timedelta(days=1), "anteayer"
    if "ayer" in q:
        return today - timedelta(days=1), today, "ayer"
    if "semana pasada" in q:
        end = today - timedelta(days=today.weekday())
        return end - timedelta(days=7), end, "la semana pasada"
    if "esta semana" in q:
        return today - timedelta(days=today.weekday()), tomorrow, "esta semana"
    if "mes pasado" in q:
        end = today.replace(day=1)
        return (end - timedelta(days=1)).replace(day=1), end, "el mes pasado"
    if "este mes" in q:
        return today.replace(day=1), tomorrow, "este mes"
    if re.search(r"(?:ultimos|ultimas) (?:7|siete) dias", q):
        return today - timedelta(days=6), tomorrow, "los últimos 7 días"
    if re.search(r"\b(manana|semana|mes|ano|lunes|martes|miercoles|jueves|viernes|sabado|domingo|enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\b|\d", q):
        return None
    if default_week and "hoy" not in q:
        return today - timedelta(days=6), tomorrow, "los últimos 7 días"
    return today, tomorrow, "hoy"


def net_sales(db, start, end):
    payments = db.scalar(select(func.sum(Payment.amount_cent)).where(Payment.created >= start, Payment.created < end))
    refunds = db.scalar(select(func.sum(Refund.amount_cent)).where(
        Refund.status == "APROBADA", Refund.decided >= start, Refund.decided < end))
    return int(payments or 0) - int(refunds or 0)


def sales_answer(db, q, ranking):
    if not ranking and re.search(r"\b(?:efectivo|tarjeta|plin|yape|pizza\w*|bebida\w*|unidades|ganancia\w*|utilidad\w*)\b", q):
        return answer("Puedo consultar el total neto de ventas de un período o las unidades de los productos más vendidos. ¿Cuál necesitas?", "ayuda")
    window = period(q, default_week=ranking)
    if not window:
        return answer("Indica un período: hoy, ayer, esta semana, la semana pasada, este mes, el mes pasado o los últimos 7 días.", "reportes")
    start, end, label = window
    if ranking:
        ordered = "mas pedid" in q
        query = select(OrderLine.name, func.sum(OrderLine.qty)).join(Order).where(Order.status != "CANCELADO")
        if ordered:
            query = query.where(Order.created >= start, Order.created < end)
        else:
            paid = select(Payment.order_id, func.max(Payment.created).label("last_paid")).group_by(Payment.order_id).subquery()
            query = query.join(paid, paid.c.order_id == Order.id).where(
                Order.paid_cent >= Order.total_cent, Order.refunded_cent < Order.paid_cent,
                paid.c.last_paid >= start, paid.c.last_paid < end)
        rows = db.execute(query.group_by(OrderLine.name).order_by(func.sum(OrderLine.qty).desc(), OrderLine.name).limit(5))
        names = ", ".join(f"{name} ({qty} u.)" for name, qty in rows)
        kind = "más pedidos" if ordered else "más vendidos"
        basis = "Pedidos registrados" if ordered else "Pedidos cobrados por completo, excluyendo devoluciones totales"
        return {**answer(f"Productos {kind} para {label}: {names or 'sin resultados'}. {basis}.", "reportes"),
                "consulta": "Productos " + kind}
    amount = net_sales(db, start, end)
    return answer(f"Ventas netas para {label}: S/ {amount / 100:,.2f}. Incluye cobros registrados menos devoluciones aprobadas, en horario de Lima.", "dashboard")


def order_answer(db, q, settings):
    code = re.search(r"\bp-(\d+)\b", q)
    if code:
        order = db.scalar(select(Order).where(Order.code == f"P-{int(code[1]):04d}"))
        if not order:
            return answer("No encontré ese número de pedido.", "pedidos")
        return answer(f"{order.code}: {order.status.replace('_', ' ').lower()}. Pago: {order.pay_status.replace('_', ' ').lower()}.", "pedidos")
    stages = {"preparacion": "EN_PREPARACION", "horno": "HORNEANDO", "horneando": "HORNEANDO",
              "listo": "LISTO", "pendiente": "CONFIRMADO", "confirmado": "CONFIRMADO",
              "entregado": "ENTREGADO", "cancelado": "CANCELADO", "anulado": "CANCELADO"}
    status = next((value for word, value in stages.items() if word in q), None)
    states = [status] if status else ["CONFIRMADO", "EN_PREPARACION", "HORNEANDO", "LISTO"]
    label = status.replace("_", " ").lower() if status else "activos"
    dated = re.search(r"\b(hoy|ayer|anteayer|semana|mes|dias|ano|desde|hasta|manana)\b|\d", q)
    filters = []
    when = "ahora"
    if dated:
        window = period(q)
        if not window:
            return answer("Indica un único período para consultar pedidos, por ejemplo ayer o esta semana.", "pedidos")
        start, end, when = window
        filters += [Order.created >= start, Order.created < end]
    if status or not dated or "activo" in q:
        filters.append(Order.status.in_(states))
    else:
        label = "registrados"
    if re.search(r"demor|tarde|retras", q):
        minutes = int(settings["umbral_demora_min"])
        filters += [Order.created < now() - timedelta(minutes=minutes), Order.status.in_(["CONFIRMADO", "EN_PREPARACION", "HORNEANDO"])]
        label += f" con demora superior a {minutes} min"
    count = db.scalar(select(func.count(Order.id)).where(*filters))
    codes = db.scalars(select(Order.code).where(*filters).order_by(Order.created, Order.id).limit(10)).all()
    detail = " · " + ", ".join(codes) if codes else ""
    return answer(f"Pedidos {label} ({when}): {count}{detail}.", "cocina")


def inventory_answer(db, q):
    items = db.scalars(select(Ingredient).order_by(Ingredient.name)).all()
    aliases = q.replace("queso", "mozzarella")
    matches = [i for i in items if re.search(r"\b" + re.escape(normalize(i.name)) + r"\b", aliases)]
    if matches:
        return answer("Existencias actuales: " + "; ".join(
            f"{i.name}: {i.balance:g} {i.unit} (mínimo {i.stock_min:g} {i.unit})" for i in matches) + ".", "inventario")
    if re.search(r"agotad|minimo|baj[oa]|critic|repon|falt", q):
        depleted = "agotad" in q
        items = [i for i in items if (i.balance <= 0 if depleted else i.balance < i.stock_min)]
        prefix = "Agotados" if depleted else "Bajo mínimo"
        return answer(prefix + ": " + ("; ".join(f"{i.name} ({i.balance:g} {i.unit})" for i in items) or "ningún insumo") + ".", "inventario")
    return answer("Indica el nombre de un insumo para consultar sus existencias. Insumos registrados: " +
                  (", ".join(i.name for i in items) or "ninguno") + ".", "inventario")


def projection_answer(db, q, settings):
    f = forecast.restaurant_forecast(db)
    mode = "Historial de pedidos del restaurante"
    if not f["disponible"]:
        return answer(f["mensaje"] + " Aún no hay un pronóstico para calcular la demanda o sugerir una compra.", "pronóstico", mode)
    if "queso" in q or "mozzarella" in q:
        ing = db.scalar(select(Ingredient).where(Ingredient.name == "Mozzarella"))
        avg = db.scalar(select(func.avg(RecipeLine.qty)).join(Product).where(
            RecipeLine.ingredient_id == ing.id, Product.category == "Pizzas", Product.active)) if ing else None
        if avg is None:
            return answer("No hay una receta activa de pizza con mozzarella.", "pronóstico", mode)
        units = sum(p["estimado"] for p in f["proyeccion_7d"])
        usage = units * float(avg)
        reserve = int(settings["reserva_seguridad_pct"])
        extra = max(0, usage * (1 + reserve / 100) - float(ing.balance))
        return answer(f"Para {units:.0f} pizzas estimadas en 7 días, usando la cantidad media de las recetas con mozzarella: consumo aproximado {usage:.0f} {ing.unit}, reserva {reserve}%, existencias {ing.balance:g} {ing.unit}. Reposición orientativa: {extra:.0f} {ing.unit}.", "pronóstico", mode)
    units = sum(p["estimado"] for p in f["proyeccion_7d"])
    return answer(f"Demanda estimada en 7 días: {units:.0f} pizzas. En {f['n_test']} días de evaluación histórica, el error absoluto medio a un día de {f['modelo_usado']} fue de {f[f['modelo_usado']]['MAE']:.2f} pizzas.", "pronóstico", mode)


def respond(db, question, settings, role):
    q = normalize(question)
    ranking = bool(re.search(r"mas vendid|mas pedid|\btop\b", q))
    if ranking or re.search(r"\b(ventas?|vendimos|vendido|vendi|vendio|ingresos|facturamos|recaudamos|cobramos)\b", q):
        if role not in {"admin", "gerente"}:
            return answer("Los reportes de ventas están disponibles para administración y gerencia.", "permisos")
        return sales_answer(db, q, ranking)
    if re.search(r"\bpedidos?\b|\bp-\d+\b|demor|retras", q):
        if role == "almacen":
            return answer("Puedes consultar existencias, mínimos y reposición de insumos.", "permisos")
        return order_answer(db, q, settings)
    planning = ("queso" in q or "mozzarella" in q) and re.search(r"prepar|reposicion|conviene|proye|pronost", q)
    if planning or re.search(r"pronostico|confiab|prediccion", q):
        return projection_answer(db, q, settings)
    if re.search(r"stock|insumo|inventario|existencia|minimo|agotad|cuant[oa].*(queda|hay|tenemos)|queso|mozzarella", q):
        return inventory_answer(db, q)
    return answer("Puedo consultar ventas por período, productos más pedidos, stock por insumo, pedidos activos o demorados y el pronóstico de demanda. ¿Cuál quieres revisar?", "ayuda")
