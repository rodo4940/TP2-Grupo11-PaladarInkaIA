# Instalación para control interno del restaurante

El paquete sirve varias cajas desde un backend común. Las boletas, facturas y notas de crédito llevan la leyenda «DOCUMENTO DE CONTROL INTERNO — SIN VALIDEZ TRIBUTARIA». El sistema guarda cobros declarados por los operadores. El asistente consulta la base conectada y el pronóstico usa los pedidos de pizzas de los últimos 90 días completos y requiere al menos 28 días con pedidos.

## Entorno verificado

Windows, Python 3.12, MariaDB Community 11.4.14 y Uvicorn con TLS. Se probaron dos cajas simultáneas, reintentos después de un cobro registrado, correlativos de ticket, boleta y factura, devolución, cierre y restauración en otra instancia MariaDB. En el ensayo ambas instancias se ejecutaron en el mismo equipo. Los certificados de ensayo tienen confianza limitada al cliente de pruebas.

## Preparación en el equipo elegido

1. Extraer el paquete fuera del directorio público de Apache, por ejemplo en `C:\PaladarInka`. Instalar MariaDB de una rama con mantenimiento, configurar su servicio para iniciar con Windows y crear la base en InnoDB con `utf8mb4`. Restringir MariaDB al backend.
2. Crear identidades separadas para migraciones, operación diaria y respaldos. La cuenta de migraciones necesita DDL en la base. Para el servicio diario usar SELECT, INSERT, UPDATE y DELETE sobre esa base. Para la copia lógica conceder lectura de las tablas y los permisos de metadatos requeridos por la versión de mysqldump. La cuenta que restaura necesita crear la base nueva.
3. En PowerShell, desde el directorio del paquete, instalar las versiones probadas.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r backend\requirements-production.txt
```

4. Copiar `deploy\production.env.example` fuera de la carpeta pública y completar las rutas reales. Usar una clave APP_SECRET generada localmente con al menos 32 bytes aleatorios. Guardar el archivo, las claves privadas y el archivo de opciones MariaDB con permisos NTFS limitados a la cuenta del servicio y a los administradores autorizados. El archivo de opciones de respaldo utiliza la sección `[client]` con `user`, `password`, `host`, `port` y `protocol=tcp`. Mantener una copia recuperable de BACKUP_KEY en custodia separada.
5. Instalar el certificado PEM y su cadena para el nombre exacto de APP_ORIGIN. Las cajas deben confiar en la autoridad que lo emitió. Configurar DNS y limitar el puerto de la aplicación en el firewall a la red de los terminales.
6. Ejecutar las migraciones con un archivo privado de mantenimiento. En una base nueva, crear el primer administrador con un nombre individual. La consola pide la contraseña sin mostrarla. Para migrar datos existentes, tomar una copia y ensayar la actualización sobre una restauración antes del corte.

```powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
$cfg = 'C:\ProgramData\PaladarInka\privado\produccion.env'
$mantenimiento = 'C:\ProgramData\PaladarInka\privado\mantenimiento.env'
& $py scripts\production.py --config $mantenimiento migrate
& $py scripts\production.py --config $cfg bootstrap nombre_del_administrador
& $py scripts\database_backup.py keygen --key C:\ProgramData\PaladarInka\privado\backup.key
& $py scripts\production.py --config $cfg backup
```

Crear un usuario por trabajador desde Usuarios. En el perfil de cada usuario se puede cambiar la contraseña. El administrador puede cerrar las sesiones de una cuenta. En una instalación migrada, para cambiar una contraseña desde la consola se usa `production.py --config ... password nombre_del_usuario`. El cambio invalida las sesiones de esa cuenta.

## Operación y recuperación

Para comprobar el arranque en primer plano, ejecutar `scripts\production.py --config $cfg serve` con el intérprete del entorno virtual. Desde cada caja verificar el certificado y `/api/v1/ready`. Tras la comprobación, detener el proceso en primer plano antes de registrar el servicio de arranque.

El instalador de tareas registra el arranque de la API al iniciar Windows, reintentos ante fallos y una copia diaria a las 02:00, hora del servidor. Ejecutarlo en el host definitivo con una cuenta de servicio que pueda leer la configuración privada y escribir en el destino externo.

```powershell
.\scripts\install-production-tasks.ps1 -Python $py -Config $cfg -ServiceAccount (Get-Credential)
Get-ScheduledTaskInfo -TaskName PaladarInka-API
Get-ScheduledTaskInfo -TaskName PaladarInka-Backup
```

Las copias .pib están cifradas con AES-256-GCM. La clave nunca se incluye en la copia. El programa valida la autenticidad antes de crear la base de destino. La restauración exige un nombre de base nuevo e invalida las sesiones restauradas. Si el motor falla durante una importación, la base parcial queda separada para inspección. Para otro intento se elige un nuevo nombre.

```powershell
& $py scripts\database_backup.py restore --bin 'C:\Program Files\MariaDB 11.4\bin' --client C:\Privado\recuperacion.cnf --key C:\Privado\backup.key --file D:\Recuperacion\copia.pib --database paladar_recuperado
```

Programar la retención, alertas de tareas fallidas o copias atrasadas y la renovación del certificado según la operación del restaurante. Para verificar físicamente el destino, restaurar en el segundo equipo, cuadrar pedidos, cobros, devoluciones y kardex y documentar el tiempo de recuperación. Antes del corte definitivo probar un turno con dos terminales, reiniciar el servidor y verificar el acceso después del reinicio. Conservar el sistema anterior durante ese turno.

## Prueba repetible

Con pytest y httpx disponibles en un entorno de pruebas, ejecutar `python -m pytest backend/tests`. Para el ensayo de producción usar dos servidores de prueba accesibles y sus archivos locales de credenciales. La prueba crea y elimina exclusivamente bases y usuarios con nombres aleatorios de ensayo. El origen de la prueba escucha en localhost en el puerto indicado.

```powershell
& $py tests\production\acceptance.py --source C:\Privado\origen.cnf --source-port 3307 --recovery C:\Privado\recuperacion.cnf --bin 'C:\Program Files\MariaDB 11.4\bin'
```
