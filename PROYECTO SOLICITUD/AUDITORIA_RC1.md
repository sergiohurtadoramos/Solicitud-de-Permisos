# Auditoría MIGRIVAL V1.0 RC1

Fecha: 21 de noviembre de 2026. Fuente exacta: Migrival_100_Final_Escritorio(1).zip, 981787 bytes, SHA-256 7cf85bc63e812f3bed257943d9ab7231e7492d2b76476caaa9f7db65a60693cc. Se extrajo y corrigió esa versión. No se modificó Migrival_new del usuario.

La línea base volvió a ejecutar las 26 pruebas originales y pasó. Los ensayos posteriores se realizaron en clusters PostgreSQL aislados. P0 bloquea producción, P1 es alto, P2 afecta estabilidad o uso y P3 corresponde a mejoras menores. Un riesgo inferido se identifica por separado de un defecto reproducido.

| ID y gravedad | Evidencia y causa | Corrección y archivos | Verificación real |
|---|---|---|---|
| A01 P0 confirmado | La copia de prueba permitió modificar activo=false del trabajador de la única Gerencia. Quedaron cero Gerencias operativas. sp_trabajador protegía desactivar pero no modificar. | 09_rc1_integridad_anulaciones.sql: trigger común de trabajador y cuenta, protección de última Gerencia y validación de trabajador activo. | RC1_DEFECTOS_REPRODUCIDOS.json, casos 27, 28 y 34. Nuevas rutas, UPDATE directo y bajas simultáneas rechazadas según corresponde. |
| A02 P1 confirmado | Eliminar una solicitud con documento produjo FK 23503. No había un flujo para retirarla conservando el sustento. | Tabla anulacion, sp_anular y triggers. Eliminar delega a anular y exige motivo. Bloqueo de edición/decisión y conservación de descarga. UI con archivo histórico. | Casos 30–32 y recorrido gráfico. Código, titular, PEN, motivo, actor, fecha y BYTEA conservados. |
| A03 P1 riesgo de concurrencia inferido | identidad validaba acceso al comienzo, sin coordinación con una revocación mientras la operación esperaba otra fila. No se presenta una explotación antigua como reproducida. | Bloqueo transaccional compartido de operaciones y exclusivo de administración, tomado antes de identidad y filas por las API. | Casos 33–34: la revocación espera la operación autorizada y rechaza operaciones siguientes, conservando una Gerencia. |
| A04 P1 riesgo de configuración confirmado | El cliente aceptaba prefer en red y no exponía rutas de CA/cliente/CRL. verify-full podía depender de configuración externa libpq. No se reprodujo un ataque de red. | database.py, aplicación y respaldos: rutas TLS verificadas y propagadas, rechazo de prefer remoto, errores sin reducción automática de seguridad. | Casos 41–42: sesión TLS real con CA correcta, rechazo de CA ajena y nombre erróneo. |
| A05 P1 validación insuficiente confirmada por código | administrar.py comprobaba existencia y encabezado PGDMP antes de migrar, sin exigir copia restaurada vinculada al archivo. | verificar_previo: origen, SHA-256, catálogo y comprobante coincidente. Firma de filas completas y comparación en recuperación. | Caso 39 y migración: rechazo sin comprobante o con copia alterada y actualización solo tras recuperación verificada. |
| A06 P2 confirmado por INSERT original | Las altas de trabajador y tipo ignoraban el campo activo del formulario y usaban el valor predeterminado. | INSERT correctivos en 09 respetan activo. Una cuenta activa sigue requiriendo trabajador activo. | Caso 29: alta inactiva real y rechazo de cuenta sobre trabajador inactivo. |
| A07 P2 confirmado por predicado SQL original | El reporte 02 filtraba otra vez exclusivamente por nombre/DNI del trabajador, por lo que un código coincidente en datos era descartado. | Se admite también la existencia de solicitudes coincidentes, manteniendo el ámbito y agrupación. | Caso 35: búsqueda por código en reporte 02 y por nombre, DNI, apellidos, tildes y parciales. |
| A08 P2 mejora de recuperación | Tiempo fijo de 180 segundos y verificación centrada en conteos/documentos. | BACKUP_TIMEOUT_SECONDS 30–86400, inicial 1800, versión de herramientas y firma ordenada de todas las filas. Roles globales exportables de forma administrativa. | Casos 24, 39–40 y recuperación en segundo cluster con SCRAM y permisos. |
| A09 P2 confirmado por configuración original | Configurar conexión reconstruía valores y podía perder PG_BIN y el administrador elegido. | Formulario conserva administrador, herramientas, TLS y tiempo. Valida antes de guardar. | Prueba gráfica de persistencia y exclusión de contraseña. |
| A10 P3 defensa y mantenimiento | Se revisaron avisos actuales de dependencias. No se demuestra explotación de ReportLab o PyInstaller en esta app. | ReportLab 5.1.0 y PyInstaller 6.22.1. Filtro Pillow restringe decodificadores a JPEG/PNG. Lock con dependencias y marcadores Windows. | Regresiones documentales y veinte exportaciones de diez reportes. Descarga y contraste de paquetes. Ver DEPENDENCIAS_RC1.md. |

## Decisiones de compatibilidad

Las cinco tablas principales no se alteran ni pierden filas. La tabla auxiliar de anulación conserva código y relaciones. PEN/AUT/REC no se redefinen. Se anulan solo pendientes sin decisiones, por su titular o Gerencia. No se inventa un tercer nivel. Los reportes operativos excluyen anuladas y el archivo conserva su estado histórico. Las bajas de documentos son lógicas y se respaldan.

Las asignaciones nuevas de supervisor requieren trabajador y cuenta supervisora activos. Una cuenta supervisora puede suspenderse por seguridad aunque queden trabajadores asignados. Eso bloquea sus nuevas revisiones hasta reactivación o reasignación. La ficha de supervisor con trabajadores activos no se desactiva sin reasignar. Los cambios se auditan.

El bloqueo de administración serializa revocación y operaciones. No cancela transacciones previamente autorizadas. La garantía es que las nuevas validaciones posteriores al commit de revocación se rechazan. El administrador PostgreSQL conserva sus poderes propios y puede alterar manualmente objetos o roles fuera del aplicativo. Debe revisar sus acciones.

## Recuperación global comprobada

Se restauraron roles y una base con 4011 solicitudes, 957 autorizaciones, 6 cuentas, 52 documentos activos/retirados y 15 anulaciones en otro cluster PostgreSQL 17.11 vacío. Se compararon firmas antes de iniciar sesión, se verificó SCRAM y se rechazó lectura directa con el rol operativo. El administrador bootstrap tenía el mismo nombre que en la fuente. En el SQL revisado se omitió únicamente su CREATE ROLE ya existente. Usar otro bootstrap requiere revisar los otorgantes ADMIN de los GRANT.

## Riesgos residuales y bloqueos de aceptación externa

- P0 de aceptación pendiente: EXE, Windows 10/11, DPI real, equipo sin Python, ACL y usuario estándar no pudieron ejecutarse en el entorno Linux. No son defectos reproducidos ni pruebas aprobadas.
- P1 residual: el cliente inspecciona estructura documental y el servidor firma inicial/tamaño/hash/permisos. Un cliente modificado puede evitar el análisis estructural. No existe análisis antimalware central ni cuarentena implementada. Debe decidirse e implantarse antes del uso empresarial según la política de Migrival.
- P1 residual: limitación de intentos local en la ventana. PostgreSQL registra accesos según su configuración. Falta acordar monitoreo y control central de intentos, autenticación y red.
- P1 de despliegue: PKI, pg_hba.conf hostssl/SCRAM, privilegios reales, renovación, red, varios equipos, copias protegidas y piloto requieren validación en Migrival.
- P2 de capacidad: BYTEA puede crecer hasta 100 MiB por solicitud con los valores iniciales. Deben medirse retención, WAL, disco y tiempo real de respaldo. El modelo conserva el límite de 9999 folios por año.
- P2 operativo: descargas y copias heredan ACL de Windows. La apertura falla si la cuenta no tiene permiso y no se intenta elevar privilegios. Falta comprobar ACL reales y carpetas compartidas. En POSIX se usan permisos 0600 para archivos sensibles.

No se informa cobertura porcentual, certificación ni aprobación productiva. El checklist empresarial mantiene estos puntos abiertos.
