# AGENTS.md

## Arquitectura vigente

- Monolito modular con FastAPI, SQLAlchemy y MariaDB.
- Interfaz HTML, CSS y JavaScript servida desde el backend.
- La entrega incorpora la versión de control interno autorizada por el usuario.
- El historial conserva la estructura inicial React/PostgreSQL.

## Reglas

- Mantener reglas de negocio y permisos en el backend.
- Preservar migraciones, transacciones y reintentos idempotentes.
- Evitar dependencias y abstracciones innecesarias.
- Excluir secretos, bases locales, respaldos y claves privadas.
- Ejecutar pruebas relevantes y actualizar documentación al cambiar instalación o uso.
- Respetar el flujo de Pull Request de CONTRIBUTING.md.

## Asistente y pronóstico

El asistente interpreta consultas operativas mediante reglas. El pronóstico usa pedidos de pizzas de la base conectada con evaluación temporal y un mínimo de historial. Documentar las fuentes y límites de las respuestas.
