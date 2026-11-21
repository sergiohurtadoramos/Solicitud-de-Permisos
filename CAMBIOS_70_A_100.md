> Documento histórico del avance 100. Para RC1 consulte CAMBIOS_V1_RC1.md y README.md.

# Cambios del 70 al 100

## Diagnóstico y línea base

La fuente principal fue Migrival_70_Escritorio_Migrival_new(1).zip. SHA-256 e3f830540d643e0711fc6b71052deadf4790ded3bce595a5a27430dacb20132a. Se revisaron todos los módulos Python y scripts SQL. Las doce pruebas del 70 % pasaron antes de implementar cambios. La evidencia está en pruebas/evidencia/linea_base_70.txt.

Problemas confirmados: fechas de escritura libre, ausencia de documentos, nombres buscados en un único orden, reportes sin un límite de recuperación, catálogos extensos en listas, formularios con riesgo de desbordamiento, respaldo sin prueba automática de restauración y mensaje de autenticación poco específico en algunos idiomas. Se conservaron las funcionalidades del 70 % y se corrigieron estas causas en sus respectivas capas.

## Componentes conservados

Tkinter/ttk, conexión psycopg directa, CALL/FETCH y transacciones. Cinco tablas originales, esquema migrival_app, autenticación scrypt y SCRAM, cuentas PostgreSQL individuales, Gerencia/Supervisor/Trabajador, folios anuales, revisión de concurrencia, auditoría, procedimientos CRUD, triggers, diez reportes y scripts Windows. La ruta de actualización aplica solo 06–08. Los archivos originales 01–05 siguen para instalación inicial.

## Cambios implementados

- Calendario visual español DD/MM/AAAA en ingreso, inicio, fin, retorno y filtros, con mes, año, Hoy, Cancelar y Limpiar cuando la fecha es opcional. La fecha de solicitud sigue siendo un dato automático de PostgreSQL y no se permite alterar su fecha de registro. Las horas utilizan selectores HH:MM.
- Documentos PDF/DOC/DOCX/JPG/JPEG/PNG, lectura acotada, verificación estructural y extensión, nombres seguros, SHA-256, descarga explícita y retiro lógico. Se permiten solicitudes sin documentos. No se abren archivos automáticamente.
- Solicitud, retiro de documentos e incorporación de nuevos archivos en una sola transacción. Un error revierte todo el lote.
- Búsqueda de todos los términos, en cualquier orden, parcial y sin distinción de mayúsculas. Se conservan los acentos. Código, DNI, nombre, apellidos y área según el módulo. Los caracteres de búsqueda son literales.
- Páginas de 200 filas, incluidas cuentas y reportes. Selector remoto de personas con DNI, nombre y área. Desplazamiento horizontal/vertical, formularios adaptables, botones fijos y menú desplazable.
- Diez reportes conservados. Seis procedimientos contienen JOIN explícitos y los diez utilizan la vista que relaciona solicitudes, trabajadores y tipos. CSV paginado y PDF hasta 2000 filas, con los mismos filtros y ámbito del usuario. Un único cursor mantiene la consulta exportada consistente. CSV neutraliza prefijos de fórmulas.
- Registro técnico local acotado que no copia claves ni argumentos SQL. Mensajes de conexión, restricciones y contraseñas en español. Verificación de conexión administrativa antes de pedir datos de primera cuenta.
- Respaldo nativo con snapshot consistente, firma de conteos y hashes, validación del formato y catálogo. Restauración real en una base nueva y comparación de conteos e integridad. Compatible con un respaldo generado antes de crear la tabla de adjuntos.

## Migraciones nuevas

06_adjuntos_y_seguridad.sql agrega migrival_app.adjunto y migrival_app.limite_adjunto. No agrega columnas a las cinco tablas originales. Adjunto incluye id, solicitud, nombre, tipo, tamaño, BYTEA, fecha/hora, actor, SHA-256 y eliminado_en. Límites iniciales: 10485760 bytes y 10 archivos activos. La configuración admite hasta 50 MB por archivo y 30 archivos, con evaluación de capacidad previa a cualquier aumento.

Nuevas rutinas: sp_adjuntos, sp_limites, sp_adjunto_guardar, sp_adjunto_eliminar y sp_adjunto_descargar. Funciones nuevas coincide y tg_auditoria_adjunto. Trigger nuevo mv_auditoria_adjunto. La auditoría conserva metadatos y nunca copia el BYTEA.

07_consultas_actualizadas.sql reemplaza sp_consultar y sp_diagnostico, conservando sus firmas. 08_reportes_actualizados.sql conserva la vista y actualiza los diez reportes. No ejecutan DROP SCHEMA, DROP TABLE ni TRUNCATE. Se pueden reaplicar y no reemplazan filas de negocio.

## Pruebas reales

26 ensayos de integración pasaron en una base aislada. Comprueban CRUD, cuentas, revocación, permisos, flujo PRI/SEG, rechazos, no duplicación, doce folios concurrentes, seis tipos reales de documento, integridad de descargas, validación de archivos, límites, rollback de lotes, acceso ajeno denegado, calendarios, exportación, cuatro cargas concurrentes con máximo dos, desconexión cerrada y respaldo/restauración.

Se crearon mil solicitudes mediante el servicio real y se recorrieron páginas sin duplicados. Creación y verificación tomaron 17.26 segundos en el equipo local de prueba, sin valor de garantía para otra red o equipo.

Se verificó el incremento desde una base al 70 %: igualdad completa de 150 trabajadores, 300 teléfonos, 7 tipos, 900 solicitudes, 926 autorizaciones y una cuenta existente. El inicio con esa cuenta siguió funcionando. Se reaplicó 06–08 y se restauró realmente el respaldo previo a los adjuntos.

La interfaz real Tkinter completó inicio, ocho módulos Gerencia, CRUD, selector, calendario bisiesto, cambio de mes, limpieza opcional, HH:MM, tres adjuntos, descarga, decisión de supervisor y cierre. Se ensayaron tamaños 1024×768, 1366×768 y 1920×1080 con escalas de fuentes Tk simuladas 100/125/150 %. Esto no equivale a validar DPI de Windows. Las capturas contienen exclusivamente registros ficticios de pruebas.

## Restricciones y validación empresarial pendiente

- No se compiló ni ejecutó un EXE Windows. compilar.cmd prepara PyInstaller. Se verificó disponibilidad de paquetes binarios CPython 3.13 Windows x64 mediante descarga.
- No se accedió ni modificó Migrival_new del equipo del usuario. Debe hacerse el respaldo y la actualización local indicados en LEEME.
- Falta piloto con usuarios reales, aceptación de Migrival, prueba de red, varios equipos y despliegue sin Python en Windows 10/11.
- El control de cinco fallos y espera de 30 segundos corresponde a esta ventana. No es un bloqueo distribuido del servidor. Revisar pg_hba.conf, registros de PostgreSQL y controles de red con el administrador.
- El validador documental reduce riesgos, pero no sustituye un antivirus. PostgreSQL verifica tamaño, extensión, firma inicial, hash y permisos. Un cliente modificado podría evitar la inspección estructural Python. Para producción, valorar análisis central, cuarentena y política empresarial de tipos admitidos.
- Revisar TLS con certificados y DB_SSLMODE=verify-full en conexiones remotas, ACL de Windows, cuentas, acceso al servidor, retención y cifrado de respaldos. DB_SSLMODE=prefer no verifica identidad remota.
- BYTEA es apropiado para el alcance acotado probado. Diez documentos de 10 MiB representan hasta 100 MiB por solicitud. Mil solicitudes así podrían ocupar unos 97.7 GiB solo en contenido, además de índices, WAL y copias. Medir el volumen empresarial. Una alternativa futura es almacenamiento central cifrado y respaldado, con acceso autorizado, referencias y hashes en PostgreSQL. No se cambió a esa arquitectura.
- El modelo de folio limita a 9999 solicitudes por año. El nivel TER queda reservado, sin inventar un tercer flujo. El supervisor necesita estar asignado y activo y poseer una cuenta supervisora para decidir. Es una configuración administrativa que debe verificar Migrival.
- Los adjuntos retirados permanecen en la base para auditoría y respaldo. Una solicitud con documentos conservados no se elimina físicamente por su FK. Las solicitudes pendientes sin decisiones ni adjuntos admiten la eliminación controlada original. La retención definitiva requiere aprobación empresarial.
- pg_dump respalda la base y sus documentos, pero no crea los roles globales en otro servidor. La recuperación entre servidores requiere un respaldo seguro de roles y revisión administrativa de permisos.
- Una reversión posterior al COMMIT requiere mantenimiento y un respaldo verificado. No se incluye una migración que borre los documentos para volver a 70. Los errores dentro de actualizar revierten toda su transacción.
- El repositorio está preparado para publicación local, con exclusión de secretos. No se inventó una URL GitHub ni se publicó sin destino proporcionado.

La etiqueta 100 describe la implementación académica entregada. No acredita certificación ISO, cobertura porcentual ni aprobación productiva.
