# Seguridad de MIGRIVAL V1.0 RC1

No publique .env, documentos reales, respaldos, roles globales ni registros con datos de trabajadores. Los ejemplos usan credenciales ficticias y solo se habilitan en la base aislada de pruebas. No deben reutilizarse en la empresa.

Las cuentas operativas individuales pertenecen a migrival_cliente, sin privilegios administrativos ni acceso directo a tablas. Las rutinas SECURITY DEFINER fijan search_path, utilizan session_user y revalidan cuenta, trabajador y ámbito. Conserve estas ACL; no agregue permisos por comodidad. El administrador de mantenimiento se solicita por separado y su contraseña no se guarda desde la interfaz.

Fuera de localhost se exige verify-full, CA de confianza y nombre del servidor. Configure los certificados mediante DB_SSLROOTCERT y, cuando corresponda, DB_SSLCERT/DB_SSLKEY y DB_SSLCRL. No copie claves privadas del servidor o de la CA a los clientes. Los certificados de laboratorio no forman parte de la entrega.

Los documentos se validan y limitan, conservan SHA-256 y no se abren automáticamente. La validación estructural en el cliente no reemplaza análisis antimalware central ni una política de cuarentena. Un cliente alterado podría eludir validaciones profundas del documento. PostgreSQL conserva controles de identidad, extensión, firma inicial, tamaño y hash.

El bloqueo de intentos de la ventana es local. Defina un control central de intentos, supervisión de accesos y restricciones de red antes del piloto. La revocación bloquea la próxima operación validada; una transacción previamente autorizada termina antes de que se confirme la baja coordinada.

Proteja copias, JSON de verificación y exportaciones globales con permisos de Windows y almacenamiento controlado. Los archivos globales pueden contener hashes SCRAM. No se restauran automáticamente en producción. Los comprobantes locales de copia deben permanecer bajo control administrativo; no constituyen una firma externa de confianza.

AUDITORIA_RC1.md contiene evidencia de hallazgos y correcciones; DEPENDENCIAS_RC1.md identifica versiones y fuentes. VALIDACION_PRODUCCION.md enumera aceptación pendiente en Windows, PKI, ACL, varios equipos y piloto. No se declara certificación productiva.

Para comunicar una incidencia utilice el canal privado definido por el equipo. Incluya versión, operación, hora y error sanitizado; excluya DNI, claves y documentos de issues públicos. No se ha inventado un contacto ni publicado un repositorio.
