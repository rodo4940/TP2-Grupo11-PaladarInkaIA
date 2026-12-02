# Estado de implementación y pruebas

## Verificación del 2 de diciembre de 2026

La versión para control interno aprobó 29 pruebas de backend. En Chrome se verificaron 17 vistas con datos de prueba y el chat contra la API del piloto, con seguimiento, historial, recarga, pronóstico y reintento.

Dos cajas simultáneas operaron por HTTPS en un ensayo con MariaDB 11.4.14. Se comprobaron los reintentos de cobro, correlativos, devoluciones y cierres. Se restauró además una copia cifrada del piloto en otra instancia y coincidieron las 18 tablas comparadas. Las dos instancias corrieron en el mismo equipo. El despliegue en el restaurante queda pendiente de servidor, dirección HTTPS y respaldo fuera del equipo. Véase la [guía de producción](PRODUCCION.md).

## Verificación visual anterior

La interfaz utiliza las 20 imágenes de diseño como referencia. El PDF de comparación muestra la referencia y una captura de Chrome de cada pantalla con datos de una instalación de prueba.

- 14 pruebas del backend aprobadas en SQLite y en una base MariaDB de prueba.
- Acceso con cinco roles y navegación de las 17 vistas administrativas en Chrome.
- Comprobación de las vistas principales a 1440, 1024 y 320 píxeles sin desborde horizontal de página.
- Venta verificada en el navegador desde apertura de caja, POS y cobro hasta ticket, preparación, horno y entrega. También se verificaron el registro de producto, el perfil del cliente, los reportes, la documentación API y el entorno de desarrollo.
- Las cifras operativas provienen de la base conectada. Los comprobantes son de demostración y el pronóstico utiliza un conjunto sintético.

[Comparación visual con las 20 referencias](../evidence/Comparacion-visual-Paladar-Inka.pdf)

## Historial de versiones anteriores


| Módulo / requisito | Implementado en código | Verificado |
|---|---|---|
| Auth por roles, hash Argon2id (scrypt si falta argon2-cffi) | Sí | NO EJECUTADO |
| POS, pedidos, stock por receta, idempotencia, anulación con reversión | Sí | NO EJECUTADO |
| Cocina (KDS), caja, cobro/vuelto, kardex y conciliación | Sí | NO EJECUTADO |
| Devoluciones (solicitud → aprobación gerente, parcial/total, sin doble ejecución) | Sí | NO EJECUTADO |
| Comprobantes demo (ticket/boleta/factura/nota de crédito, UNIQUE serie+número, leyenda) | Sí | NO EJECUTADO |
| Clientes y fidelización (puntos una vez, reversión proporcional) | Sí | NO EJECUTADO |
| CRUD productos/recetas/insumos (archivado, nunca borrado) | Sí | NO EJECUTADO |
| Usuarios, auto-elevación bloqueada, último admin protegido, configuración con rangos, auditoría | Sí | NO EJECUTADO |
| Asistente IA: consultas deterministas de solo lectura (sin LLM) | Sí | NO EJECUTADO |
| Pronóstico Ridge vs baseline | Sí | **EJECUTADO** (MAE 3.61 vs 4.75; 330/83) |
| Alembic | Línea base `0001` (crea esquema desde los modelos) | NO EJECUTADO |
| pytest (10 tests: TC-02/03/07/09/10/11/14/15/17/19/22/23/36/40 parciales) | Escritos | NO EJECUTADO |
| Frontend: 15 vistas | Sintaxis JS válida | NO abierto en navegador |
| `scripts/evidence.py` (pytest real + manifiesto SHA-256) | Sí | Pendiente de correr en su PC |

## Pendiente / límites
- Playwright, axe-core, carga, seguridad (pip-audit/Bandit): no escritos.
- Fidelidad visual con las 20 referencias: tema y layout base; no hay comparación lado a lado.
- Frontend en HTML/JS sin compilar, no React+TypeScript+Vite.
- Recetas: no se versionan; los pedidos guardan snapshot de nombre y precio, no de receta.
- Sesiones por cookie firmada sin revocación en servidor (desactivar usuario sí bloquea acceso).
- Alembic no autogenera migraciones incrementales todavía.

## Actualización 3
- **EJECUTADO (Chromium/Playwright con API simulada):** login, dashboard, POS (botones agotados deshabilitados, confirmar se habilita), navegación por las 13 vistas restantes sin errores de consola, sin desborde horizontal a 320 px. Prueba: `tests/e2e/frontend_smoke.js`. Esto NO prueba el backend real.
- Bug corregido: atributos booleanos (`disabled:false`) dejaban botones deshabilitados.
- Añadido: selector de cliente en el POS para acreditar puntos.
- Backend + MariaDB + Apache: siguen NO EJECUTADOS (sin dependencias/red en el entorno de desarrollo).
