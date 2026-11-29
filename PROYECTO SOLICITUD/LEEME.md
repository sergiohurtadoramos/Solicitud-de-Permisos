# MIGRIVAL V1.0 RC1

Sistema de gestión de permisos. Corrección directa del ZIP Migrival_100_Final_Escritorio(1).zip. Python, Tkinter/ttk, psycopg y PostgreSQL. No requiere navegador ni servidor HTTP.

## Actualizar tu instalación existente

1. Extrae Migrival_V1.0_RC1_Corregido.zip en una carpeta nueva. Conserva la anterior.
2. Abre PowerShell dentro de Migrival_V1_RC1_Escritorio y prepara las dependencias.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. Copia tu configuración anterior `.env` a esta carpeta o crea una desde `.env.example`. Conserva el host que te funcionó. Configura el administrador de mantenimiento en DB_USER, normalmente postgres. Deja DB_PASSWORD=CONFIGURAR_LOCALMENTE para pedirla oculta. No publiques ese archivo. PG_BIN debe apuntar a las herramientas de tu instalación PostgreSQL.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
.\.venv\Scripts\python.exe administrar.py conexion
```

4. En una ventana de mantenimiento, crea una copia nueva y comprueba su restauración aislada. Conserva el backup y todos sus JSON.

```powershell
.\.venv\Scripts\python.exe administrar.py respaldo --destino .\Migrival_antes_RC1.backup
.\.venv\Scripts\python.exe administrar.py restaurar-prueba --respaldo .\Migrival_antes_RC1.backup --base-pruebas migrival_restauracion_antes_rc1
.\.venv\Scripts\python.exe administrar.py actualizar --respaldo .\Migrival_antes_RC1.backup
.\.venv\Scripts\python.exe main.py
```

El destino de restauración debe ser una base nueva. No se sobrescribe la operativa. El actualizador exige comprobar el SHA-256, el origen y el comprobante coincidente de restauración. Un pg_dump manual sin estos comprobantes requiere crear y verificar una copia nueva con los comandos anteriores.

Una base 100 recibe solo 09_rc1_integridad_anulaciones.sql. Una base 70 recibe 06 a 09. Reaplicar RC1 no recrea las vistas antiguas. RC1 requiere UTF8 y rechaza otra codificación antes de aplicar los objetos. Las cinco tablas originales no se eliminan ni se les añaden columnas. La anulación se registra en una tabla auxiliar. Si un error interrumpe las migraciones antes del commit, se revierten juntas.

En la ventana utiliza tu cuenta operativa existente, por ejemplo mv_marco, y su contraseña. No vuelvas a ejecutar primera-cuenta si ya existe una cuenta. ejecutar.cmd permite los siguientes inicios desde fuentes. La aplicación no actualiza la base automáticamente al abrirse.

## Primera instalación sobre tu modelo de cinco tablas

Se requiere respaldo y restauración comprobados. Ejecuta instalar en lugar de actualizar para aplicar 01 a 09. primera-cuenta se usa una sola vez, seleccionando un DNI existente autorizado para Gerencia. Nunca cargues pruebas/00_datos_prueba.sql en Migrival_new.

## Novedades RC1

- Protección de desactivación por todas las rutas y de la última Gerencia habilitada.
- Anulación con motivo, autor, fecha, código y documentos conservados. Archivo Vigentes/Anuladas/Todas. PEN, AUT y REC permanecen.
- Bloqueo administrativo coordinado con operaciones autorizadas, revocación y cambios de supervisión.
- TLS con CA, certificados opcionales de cliente y CRL. verify-full obligatorio fuera de localhost.
- Búsqueda parcial por código, DNI y nombres, sin distinguir tildes o mayúsculas y en cualquier orden.
- Respaldo con firmas de todas las filas, comprobación de herramientas y tiempo configurable. Exportación administrativa de roles globales.
- ReportLab 5.1.0 y PyInstaller 6.22.1, con justificación y lock Windows por versión y hash.

Se conservan calendarios, HH:MM, seis formatos documentales, BYTEA, SHA-256, tres roles, diez reportes, CSV/PDF, auditoría y paginación.

## Compilación Windows

Ejecuta compilar.cmd en Windows x64. La salida prevista es dist\Migrival_Permisos\Migrival_Permisos.exe. Debe distribuirse toda su carpeta y configurar .env junto al EXE. No requiere elevación administrativa para operar.

requirements-lock-windows-py313.txt fija dependencias de Windows x64 CPython 3.13 por SHA-256, incluidos pefile, pywin32-ctypes y tzdata. Puede instalarse con `pip install --require-hashes -r requirements-lock-windows-py313.txt`. El lock se contrastó contra los marcadores Windows de los metadatos. No equivale a ejecutar Windows.

## Evidencia y límites

Las 26 pruebas originales pasaron antes de corregir. Después pasaron 44 pruebas de integración y seguridad, más interfaz real Tkinter, migración con datos/documento existentes y recuperación de roles y base en otro cluster PostgreSQL vacío. Incluye TLS real, backend terminado antes del commit y carreras de acceso y autorización. El caso original de eliminación se adaptó al contrato de anulación.

Se usaron Linux y PostgreSQL reales, sin modificar Migrival_new del usuario. No se dispone de un entorno Windows ejecutable aquí. No se incluye un EXE presentado como verificado. Windows 10/11, DPI real, equipo sin Python, ACL, red empresarial, análisis antimalware central, controles de intentos y piloto siguen pendientes. RC1 es una candidata para esas verificaciones.

- AUDITORIA_RC1.md: hallazgos, evidencia y riesgos residuales.
- PRUEBAS_RC1.md: matriz de esperados, resultados y reproducción.
- CAMBIOS_V1_RC1.md: archivos cambiados y razones.
- VALIDACION_PRODUCCION.md: aceptación externa pendiente.
- documentacion: manuales Word/PDF, memoria de hasta ocho páginas y guion de video.
- pruebas/evidencia: registros reales. origen100 conserva los resultados históricos.
