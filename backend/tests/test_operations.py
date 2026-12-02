from datetime import timedelta
import uuid

import pytest
from sqlalchemy import select
from app.db import Payment, SessionLocal, restaurant_day_start
from conftest import H
from test_core import P, new_order


def ask(client, q):
    response = client.post(P + "/ai/ask", json={"q": q})
    assert response.status_code == 200, response.text
    return response.json()


def test_forecast_from_completed_restaurant_days():
    from app import forecast
    from app.db import Order, OrderLine, Product
    today = restaurant_day_start()
    with SessionLocal() as db:
        product = db.scalar(select(Product).where(Product.category == "Pizzas").limit(1))
        for offset in range(29):
            key = uuid.uuid4().hex
            order = Order(code=key[:20], input_hash=key, idem_key=key, actor="qa",
                          total_cent=100, created=today - timedelta(days=offset))
            db.add(order)
            db.flush()
            db.add(OrderLine(order_id=order.id, product_id=product.id, name=product.name,
                             qty=3 if offset else 900, price_cent=100))
        result = forecast.restaurant_forecast(db)
        assert result["disponible"] and result["dias_con_pedidos"] == 28
        days = result["proyeccion_7d"]
        assert len(days) == 7 and days[0]["fecha"] == str(today.date())
        assert all(day["estimado"] == 3 for day in days)
        assert forecast.restaurant_forecast(db) == result
        order.status = "CANCELADO"
        assert forecast.restaurant_forecast(db)["disponible"] is False


@pytest.mark.parametrize("question,module", [
    ("ventas de hoy", "dashboard"), ("¿Qué productos fueron los más vendidos hoy?", "reportes"),
    ("¿Cuánto queso conviene preparar para los próximos siete días?", "pronóstico"),
    ("¿Qué pedidos están demorados?", "cocina"), ("¿Qué pedidos están en preparación?", "cocina"),
    ("¿Qué insumos están bajo su mínimo?", "inventario"), ("¿Qué tan confiable es el pronóstico?", "pronóstico"),
    ("algo fuera de la operación del restaurante", "ayuda"),
])
def test_consultas_operativas(gerente, question, module):
    assert ask(gerente, question)["modulo"] == module


def test_stock_usa_saldo_actual_y_alias(gerente):
    inventory = gerente.get(P + "/inventory").json()
    cheese = next(i for i in inventory if i["name"] == "Mozzarella")
    response = ask(gerente, "¿Cuánto queso hay en stock?")["respuesta"]
    assert "Mozzarella" in response and f"{cheese['balance']:g}" in response


def test_ventas_y_puntos_con_reembolsos_divididos(admin, gerente):
    client_id = admin.post(P + "/customers", json={"name": "Cliente QA " + uuid.uuid4().hex[:8]}).json()["id"]
    if not admin.get(P + "/cash/current").json()["open"]:
        assert admin.post(P + "/cash/open", json={"opening_cent": 10000}).status_code == 200
    order = new_order(admin, 1, customer_id=client_id).json()
    oid = order["id"]
    key = uuid.uuid4().hex
    body = {"method": "efectivo", "amount_cent": 2990, "received_cent": 3000}
    assert admin.post(f"{P}/orders/{oid}/pay", json=body, headers=H(key)).status_code == 200
    assert admin.post(f"{P}/orders/{oid}/pay", json={**body,"received_cent": 4000}, headers=H(key)).status_code == 409
    # Put this payment immediately before local midnight to exercise both half-open windows.
    with SessionLocal.begin() as db:
        pay = db.scalar(select(Payment).where(Payment.idem_key == key))
        pay.created = restaurant_day_start() - timedelta(seconds=1)
    days = gerente.get(P + "/reports/summary").json()["days"]
    for label, day in [("hoy", days[-1]), ("ayer", days[-2])]:
        assert f"S/ {day['amount']/100:,.2f}." in ask(gerente, "ventas de " + label)["respuesta"]
    assert "Indica un período" in ask(gerente, "ventas de 2020")["respuesta"]
    old_rate = admin.get(P + "/settings").json()["puntos_por_sol"]
    try:
        assert admin.put(P + "/settings", json={"puntos_por_sol": 9}).status_code == 200
        for amount in [1495, 1495]:
            req = admin.post(P + "/refunds", json={"order_id": oid, "amount_cent": amount, "motivo": "Prueba QA"})
            assert req.status_code == 200, req.text
            assert admin.post(f"{P}/refunds/{req.json()['id']}/decide?approve=true").status_code == 200
        client = next(c for c in admin.get(P + "/customers").json() if c["id"] == client_id)
        assert client["points"] == 0
    finally:
        admin.put(P + "/settings", json={"puntos_por_sol": old_rate})


def test_pedido_con_cliente_inexistente(cajero):
    assert new_order(cajero, 1, customer_id=2000000000).status_code == 422

def test_receta_invalida_y_duplicados_no_modifican_catalogo(admin):
    before = admin.get(P + "/products").json()
    product = {"name": "Pizza QA", "category": "Pizzas", "price_cent": 1500}
    ingredient = admin.get(P + "/inventory").json()[0]
    line = {"ingredient_id": ingredient["id"], "qty": 10}
    assert admin.post(P + "/products", json={**product, "recipe": [line, line]}).status_code == 422
    assert admin.post(P + "/products", json={**product, "recipe": [{**line, "ingredient_id": 2000000000}]}).status_code == 422
    assert admin.get(P + "/products").json() == before
    assert admin.post(P + "/ingredients", json={"name": ingredient["name"], "unit": "g", "stock_min": 0}).status_code == 409


def test_asistente_pedidos_y_periodos(gerente):
    orders = gerente.get(P + "/orders").json()
    delivered = sum(o["status"] == "ENTREGADO" for o in orders)
    assert f": {delivered}" in ask(gerente, "pedidos entregados")["respuesta"]
    assert ask(gerente, "ventas ayer y hoy")["respuesta"].startswith("Indica un período")
    assert ask(gerente, "productos más vendidos hoy")["consulta"] == "Productos más vendidos"
    assert ask(gerente, "productos más pedidos hoy")["consulta"] == "Productos más pedidos"

def test_session_logout_and_admin_revocation(admin):
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as session:
        assert session.post(P + "/auth/login", json={"username":"almacen","password":"TestPass123"}).status_code == 200
        first_cookie = session.cookies["sid"]
        assert session.post(P + "/auth/logout").status_code == 200
        assert session.get(P + "/auth/me", headers={"Cookie":"sid="+first_cookie}).status_code == 401
        assert session.post(P + "/auth/login", json={"username":"almacen","password":"TestPass123"}).status_code == 200
        uid = next(u["id"] for u in admin.get(P + "/users").json() if u["username"] == "almacen")
        assert admin.post(P + f"/users/{uid}/revoke-sessions").json()["revoked"] >= 1
        assert session.get(P + "/auth/me").status_code == 401

def test_password_change_revokes_previous_sessions(admin):
    from fastapi.testclient import TestClient
    from app.main import app
    name = "qa_" + uuid.uuid4().hex[:9]
    new_account = admin.post(P + "/users", json={"username":name, "role":"cajero"}).json()
    credentials = {"username":name, "password":new_account["password_temporal"]}
    with TestClient(app) as first, TestClient(app) as second:
        assert first.post(P+"/auth/login", json=credentials).status_code == 200
        assert second.post(P+"/auth/login", json=credentials).status_code == 200
        pw = uuid.uuid4().hex
        assert first.post(P+"/auth/password", json={"current":credentials["password"], "new":pw}).status_code == 200
        assert second.get(P+"/auth/me").status_code == 401
        assert first.post(P+"/auth/login", json=credentials).status_code == 401
        assert first.post(P+"/auth/login", json={"username":name, "password":pw}).status_code == 200
