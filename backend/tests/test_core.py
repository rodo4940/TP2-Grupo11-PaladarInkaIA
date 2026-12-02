import uuid
from conftest import stock, H
P = "/api/v1"
def margherita(c): return next(p["id"] for p in c.get(P + "/products").json() if p["name"] == "Pizza Margherita")
def new_order(c, qty=2, key=None, **kw):
    return c.post(P + "/orders", json={"lines": [{"product_id": margherita(c), "qty": qty}], **kw}, headers=H(key or uuid.uuid4().hex))

def test_tc02_cajero_no_administra(cajero): assert cajero.get(P + "/users").status_code == 403
def test_tc03_no_autoelevacion(admin):
    me = next(u for u in admin.get(P + "/users").json() if u["username"] == "admin")
    assert admin.patch(f"{P}/users/{me['id']}", json={"role": "cajero"}).status_code == 403
def test_tc07_stock_insuficiente(cajero):
    before = stock(cajero); pid = margherita(cajero)
    r = cajero.post(P + "/orders", json={"lines": [{"product_id": pid, "qty": 50}] * 4}, headers=H(uuid.uuid4().hex))
    assert r.status_code == 409 and stock(cajero) == before
def test_tc09_tc10_idempotencia(cajero):
    k = uuid.uuid4().hex; a = new_order(cajero, 1, k).json(); b = new_order(cajero, 1, k).json()
    assert a["code"] == b["code"] and new_order(cajero, 2, k).status_code == 409
def test_tc11_precio_en_servidor(cajero):
    assert new_order(cajero, 1).json()["total_cent"] == 2990
def test_tc14_transicion_invalida(cajero, gerente):
    o = new_order(cajero, 1).json(); assert gerente.post(f"{P}/orders/{o['id']}/status", json={"to": "LISTO"}).status_code == 409
def test_tc15_cobro_sin_caja(gerente):
    o = new_order(gerente, 1).json()
    assert gerente.post(f"{P}/orders/{o['id']}/pay", json={"method": "efectivo", "amount_cent": 2990, "received_cent": 3000}, headers=H(uuid.uuid4().hex)).status_code == 409
def test_tc19_anulacion_revierte_una_vez(cajero, gerente):
    b = stock(cajero); o = new_order(cajero, 1).json()
    assert stock(cajero)["Masa"] == b["Masa"] - 250
    assert gerente.post(f"{P}/orders/{o['id']}/status", json={"to": "CANCELADO", "motivo": "prueba"}).status_code == 200
    assert stock(cajero) == b
    assert gerente.post(f"{P}/orders/{o['id']}/status", json={"to": "CANCELADO", "motivo": "otra"}).status_code == 409
def test_tc40_flujo_completo(cajero, gerente, cocina, admin):
    assert cajero.post(P + "/cash/open", json={"opening_cent": 10000}).status_code == 200
    assert gerente.post(P + "/cash/open", json={"opening_cent": 5000}).status_code == 200
    b = stock(cajero); cid = cajero.get(P + "/customers").json()[0]["id"]
    o = new_order(cajero, 2, customer_id=cid).json(); s = stock(cajero)
    assert (b["Masa"] - s["Masa"], b["Salsa de tomate"] - s["Salsa de tomate"], b["Mozzarella"] - s["Mozzarella"]) == (500, 160, 240) and o["total_cent"] == 5980
    for to in ("EN_PREPARACION", "LISTO"): assert cocina.post(f"{P}/orders/{o['id']}/status", json={"to": to}).status_code == 200
    k = uuid.uuid4().hex; body = {"method": "efectivo", "amount_cent": 5980, "received_cent": 7000}
    p1 = cajero.post(f"{P}/orders/{o['id']}/pay", json=body, headers=H(k)); p2 = cajero.post(f"{P}/orders/{o['id']}/pay", json=body, headers=H(k))
    assert p1.json()["paid_cent"] == p2.json()["paid_cent"] == 5980  # TC-17 sin doble cobro
    assert cajero.post(f"{P}/orders/{o['id']}/status", json={"to": "ENTREGADO"}).status_code == 200
    rc = cajero.post(f"{P}/orders/{o['id']}/receipt?tipo=ticket").json(); assert "SIN VALIDEZ TRIBUTARIA" in rc["leyenda"]
    assert next(c for c in cajero.get(P + "/customers").json() if c["id"] == cid)["points"] == 59
    assert cajero.post(P + "/refunds", json={"order_id": o["id"], "amount_cent": 9999, "motivo": "x y z"}).status_code == 422  # TC-22
    f = cajero.post(P + "/refunds", json={"order_id": o["id"], "amount_cent": 2990, "motivo": "producto defectuoso"}).json()
    assert cajero.post(f"{P}/refunds/{f['id']}/decide?approve=true").status_code == 403
    ok = gerente.post(f"{P}/refunds/{f['id']}/decide?approve=true"); assert ok.status_code == 200 and ok.json()["nota_credito"]["tipo"] == "nota_credito"
    assert gerente.post(f"{P}/refunds/{f['id']}/decide?approve=true").status_code == 409  # TC-23
    assert next(c for c in cajero.get(P + "/customers").json() if c["id"] == cid)["points"] == 30
    d = gerente.get(P + "/dashboard").json(); assert d["sales_cent"] >= 2990
    assert all(x["ok"] for x in admin.get(P + "/inventory/reconcile").json())
    cl = gerente.post(P + "/cash/close", json={"declared_cent": 5000 - 2990}).json(); assert cl["difference_cent"] == 0  # caja del gerente: fondo 50 − devolución 29.90
def test_asistente_y_pronostico(gerente):
    r = gerente.post(P + "/ai/ask", json={"q": "¿Qué insumos están bajo su mínimo?"}).json(); assert "mínimo" in r["respuesta"].lower() or "Bajo" in r["respuesta"]
    result = gerente.get(P + "/ai/forecast").json()
    assert result["disponible"] is False and result["proyeccion_7d"] == []
    assert "28 días" in result["mensaje"]
def test_tc36_entrada_html_no_se_ejecuta(cajero):
    r = cajero.post(P + "/customers", json={"name": "<script>alert(1)</script>"}); assert r.status_code == 200  # se almacena como texto; la UI usa textContent
def test_config_rangos(admin): assert admin.put(P + "/settings", json={"umbral_demora_min": 9999}).status_code == 422

def test_horno_y_seguimiento(cajero, cocina):
    order = new_order(cajero, 1).json()
    url = f"{P}/orders/{order['id']}"
    for state in ["EN_PREPARACION", "HORNEANDO", "LISTO"]:
        assert cocina.post(url + "/status", json={"to": state}).status_code == 200
        assert any(o["id"] == order["id"] for o in cocina.get(P + "/orders").json())
    history = cajero.get(url + "/tracking").json()
    assert [e["status"] for e in history["events"]] == ["CONFIRMADO", "EN_PREPARACION", "HORNEANDO", "LISTO"]
    assert all(e["time"].endswith("Z") for e in history["events"])

def test_reporte_diario_y_permisos(gerente, cajero):
    assert cajero.get(P + "/reports/summary").status_code == 403
    summary = gerente.get(P + "/reports/summary").json()
    dates = [row["date"] for row in summary["days"]]
    assert len(dates) == 7 and dates == sorted(set(dates))
    assert summary["days"][-1]["amount"] == gerente.get(P + "/dashboard").json()["sales_cent"]
