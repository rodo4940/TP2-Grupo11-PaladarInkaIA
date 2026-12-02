# Paladar Inka IA

Sistema web para control interno de la pizzería El Paladar del Inka. Integra ventas, caja, pedidos, cocina, inventario, recetas, clientes, devoluciones, comprobantes internos y asistente operativo.

## Instalación local en Windows

1. Instalar Python 3.12 y XAMPP. Iniciar MariaDB en XAMPP.
2. Ejecutar PowerShell desde la carpeta del proyecto.
3. Ejecutar `./scripts/setup-xampp.ps1 -XamppRoot "C:\xampp"` y guardar las contraseñas de demostración que imprime la consola.
4. Ejecutar `./scripts/start.ps1`.
5. Abrir http://127.0.0.1:8000 en Chrome.

El backend FastAPI sirve la interfaz HTML, CSS y JavaScript. SQLAlchemy gestiona MariaDB. Las credenciales, datos de operación y respaldos se configuran localmente.

## Funciones

- Acceso por roles y sesiones revocables.
- POS, cobros con reintentos idempotentes y cierre de caja.
- Pedidos y cocina con transiciones autorizadas.
- Stock por receta, kardex y conciliación.
- Clientes, fidelización, devoluciones y reportes.
- Tickets, boletas, facturas y notas de crédito para control interno.
- Chat de consultas operativas sobre la base conectada.
- Pronóstico de pizzas con línea base semanal y Ridge. Requiere 28 días con pedidos dentro de los últimos 90 días completos.

Los comprobantes incluyen la leyenda «DOCUMENTO DE CONTROL INTERNO — SIN VALIDEZ TRIBUTARIA».

## Verificación y despliegue

La evidencia local registra 30 pruebas aprobadas del backend y verificaciones de Chrome. Los ensayos de dos cajas y restauración se ejecutaron sobre instancias del mismo equipo. El despliegue definitivo requiere elegir servidor, dirección HTTPS y respaldo externo y validar el turno en las terminales del restaurante.

- [Instalación y recuperación](docs/PRODUCCION.md)
- [Estado y evidencia](docs/ESTADO.md)
- [Pruebas del backend](backend/tests)
- [Pruebas del navegador](tests/e2e)
- [Ensayo de dos cajas y restauración](tests/production/acceptance.py)

Para ejecutar las pruebas del backend, instalar las dependencias del backend y pytest/httpx en un entorno de pruebas y ejecutar `python -m pytest backend/tests`.

## Manual de uso

[Manual completo y capturas reales del piloto](docs/manual/README.md)
