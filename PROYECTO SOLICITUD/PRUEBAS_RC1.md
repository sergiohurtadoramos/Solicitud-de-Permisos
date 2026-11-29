# Pruebas RC1

Resultado: 44 pruebas de integración/seguridad correctas, sin pruebas omitidas en la corrida registrada. Además pasaron interfaz, migración y recuperación global. Línea base: 26 originales correctas antes de cambiar. La prueba 04 se adaptó de eliminación física a anulación con motivo. No se presenta esa adaptación como una prueba del comportamiento antiguo.

Entorno: Linux, Python 3.12, Tkinter real y PostgreSQL 17.11. Herramientas nativas 17.12. TLS con certificados de laboratorio y CA ajena. Datos exclusivamente ficticios. Registro completo en pruebas/evidencia/RC1_INTEGRACION.txt. No se operó en Migrival_new del usuario.

| Caso | Resultado esperado | Resultado real y evidencia |
|---|---|---|
| 01 | Autenticacion y privilegios | Correcto. `integracion.py:test_01_autenticacion_y_privilegios` y RC1_INTEGRACION.txt. |
| 02 | Trabajador y telefonos | Correcto. `integracion.py:test_02_trabajador_y_telefonos` y RC1_INTEGRACION.txt. |
| 03 | Tipo crud y fk | Correcto. `integracion.py:test_03_tipo_crud_y_fk` y RC1_INTEGRACION.txt. |
| 04 | Solicitud crud y version | Correcto. `integracion.py:test_04_solicitud_crud_y_version` y RC1_INTEGRACION.txt. |
| 05 | Aprobacion simple y persistencia | Correcto. `integracion.py:test_05_aprobacion_simple_y_persistencia` y RC1_INTEGRACION.txt. |
| 06 | Dos niveles y accesos | Correcto. `integracion.py:test_06_dos_niveles_y_accesos` y RC1_INTEGRACION.txt. |
| 07 | Rechazo en ambos niveles | Correcto. `integracion.py:test_07_rechazo_en_ambos_niveles` y RC1_INTEGRACION.txt. |
| 08 | Diez reportes y diagnostico | Correcto. `integracion.py:test_08_diez_reportes_y_diagnostico` y RC1_INTEGRACION.txt. |
| 09 | Folios concurrentes y decision | Correcto. `integracion.py:test_09_folios_concurrentes_y_decision` y RC1_INTEGRACION.txt. |
| 10 | Validacion y rollback | Correcto. `integracion.py:test_10_validacion_y_rollback` y RC1_INTEGRACION.txt. |
| 11 | Cuentas y revocacion | Correcto. `integracion.py:test_11_cuentas_y_revocacion` y RC1_INTEGRACION.txt. |
| 12 | Triggers y auditoria | Correcto. `integracion.py:test_12_triggers_y_auditoria` y RC1_INTEGRACION.txt. |
| 13 | Los seis formatos válidos se guardan y conservan tamaño y SHA256. | Correcto. `ampliadas.py:test_13_formatos_y_documentos` y RC1_INTEGRACION.txt. |
| 14 | Descarga autorizada íntegra y rechazo del usuario ajeno. | Correcto. `ampliadas.py:test_14_descarga_y_privilegios` y RC1_INTEGRACION.txt. |
| 15 | Rechaza extensiones, tipos falsos, rutas, macros y tamaños. | Correcto. `ampliadas.py:test_15_validacion_contenido` y RC1_INTEGRACION.txt. |
| 16 | Límites y retiro de documentos de un permiso pendiente. | Correcto. `ampliadas.py:test_16_limites_y_eliminacion_logica` y RC1_INTEGRACION.txt. |
| 17 | Una carga rechazada revierte la solicitud creada en esa transacción. | Correcto. `ampliadas.py:test_17_atomicidad` y RC1_INTEGRACION.txt. |
| 18 | Código, DNI, nombre en orden distinto y resultados privados. | Correcto. `ampliadas.py:test_18_busquedas` y RC1_INTEGRACION.txt. |
| 19 | Las autorizaciones bloquean las modificaciones de documentos. | Correcto. `ampliadas.py:test_19_documentos_tras_decision` y RC1_INTEGRACION.txt. |
| 20 | Fechas tipadas, formato visible y coherencia. | Correcto. `ampliadas.py:test_20_fechas` y RC1_INTEGRACION.txt. |
| 21 | CSV y PDF respetan el ámbito y los filtros de la cuenta. | Correcto. `ampliadas.py:test_21_exportaciones` y RC1_INTEGRACION.txt. |
| 22 | Solicitudes paralelas respetan el máximo de archivos. | Correcto. `ampliadas.py:test_22_concurrencia_adjuntos` y RC1_INTEGRACION.txt. |
| 23 | Una conexión cerrada no puede guardar información parcialmente. | Correcto. `ampliadas.py:test_23_desconexion` y RC1_INTEGRACION.txt. |
| 24 | Restauración real PostgreSQL y comparación de un documento. | Correcto. `ampliadas.py:test_24_respaldo_y_restauracion` y RC1_INTEGRACION.txt. |
| 25 | Mil solicitudes reales, páginas sin duplicados y búsqueda parcial. | Correcto. `ampliadas.py:test_25_paginacion_mil_solicitudes` y RC1_INTEGRACION.txt. |
| 26 | El exceso de documentos revierte solicitud, documentos y folio. | Correcto. `ampliadas.py:test_26_lote_atomico_modelo` y RC1_INTEGRACION.txt. |
| 27 | Modificar activo=false y UPDATE directo no deshabilitan una cuenta activa. | Correcto. `rc1.py:test_27_desactivar_por_modificar` y RC1_INTEGRACION.txt. |
| 28 | La última Gerencia no pierde acceso por desactivación ni cambio de rol. | Correcto. `rc1.py:test_28_ultima_gerencia` y RC1_INTEGRACION.txt. |
| 29 | Alta inactiva respetada y supervisor sin acceso no se asigna por error. | Correcto. `rc1.py:test_29_altas_y_supervision` y RC1_INTEGRACION.txt. |
| 30 | Anular conserva código, titular, estado, motivo, autor, fecha y BYTEA. | Correcto. `rc1.py:test_30_anulacion_preserva_documentos` y RC1_INTEGRACION.txt. |
| 31 | Sin motivo, versión incorrecta, repetición y acceso ajeno se rechazan. | Correcto. `rc1.py:test_31_anulacion_y_autorizacion_indebidas` y RC1_INTEGRACION.txt. |
| 32 | Una carrera entre anulación y decisión produce un solo resultado válido. | Correcto. `rc1.py:test_32_carrera_anular_decidir` y RC1_INTEGRACION.txt. |
| 33 | La revocación espera una operación autorizada y bloquea la siguiente. | Correcto. `rc1.py:test_33_revocacion_serializada` y RC1_INTEGRACION.txt. |
| 34 | Dos bajas simultáneas conservan exactamente una Gerencia habilitada. | Correcto. `rc1.py:test_34_dos_administradores_concurrentes` y RC1_INTEGRACION.txt. |
| 35 | Código, DNI y nombres parciales coinciden sin tildes ni orden obligatorio. | Correcto. `rc1.py:test_35_busquedas_con_tildes` y RC1_INTEGRACION.txt. |
| 36 | Llamadas directas y una variable de rol falsificada no elevan privilegios. | Correcto. `rc1.py:test_36_permisos_y_rol_simulado` y RC1_INTEGRACION.txt. |
| 37 | PDF activo, DOC dañado y ZIP con entidades se rechazan sin guardar. | Correcto. `rc1.py:test_37_archivos_malformados_y_permisos` y RC1_INTEGRACION.txt. |
| 38 | CSV y PDF de los diez reportes conservan filtros y escapan contenido. | Correcto. `rc1.py:test_38_exportaciones_diez_reportes` y RC1_INTEGRACION.txt. |
| 39 | La recuperación verifica cuentas auditoría anulaciones y documentos retirados. | Correcto. `rc1.py:test_39_recuperacion_completa_y_copia_corrupta` y RC1_INTEGRACION.txt. |
| 40 | Tiempo configurable y fallo nativo controlado sin publicar credenciales. | Correcto. `rc1.py:test_40_tiempo_y_error_controlados` y RC1_INTEGRACION.txt. |
| 41 | TLS real acepta CA y nombre válidos, rechaza otra CA y nombre erróneo. | Correcto. `rc1.py:test_41_tls_real` y RC1_INTEGRACION.txt. |
| 42 | Se impide prefer remoto y no se omiten certificados inexistentes. | Correcto. `rc1.py:test_42_tls_configuracion_remota` y RC1_INTEGRACION.txt. |
| 43 | Terminar el backend antes del commit revierte solicitud, adjunto y folio. | Correcto. `rc1.py:test_43_desconexion_real_con_rollback` y RC1_INTEGRACION.txt. |
| 44 | Una nueva sesión observa el commit y no permite repetir su decisión. | Correcto. `rc1.py:test_44_reintento_despues_de_commit` y RC1_INTEGRACION.txt. |

## Comprobaciones adicionales

| Comprobación | Esperado | Resultado real |
|---|---|---|
| Migración 70/100 a RC1 | Conservar todas las filas y cuenta, documento y auditoría. Reaplicar sin recrear vistas viejas. | Correcto. Copias 70 y 100 restauradas, todas las firmas conservadas salvo registro de versión. RC1_MIGRACION.json. |
| Roles y otro servidor | Recuperar globales, SCRAM, membresías, datos y documentos. Mantener denegaciones. | Correcto en otro cluster vacío con bootstrap homónimo. RC1_GLOBALES.json. |
| Interfaz | Operar roles, CRUD, calendarios, personas, archivos, anulación y configuración. | Correcto con controles Tk reales. RC1_INTERFAZ.txt/json y capturas reales. |
| Paquetes Windows | Resolver versiones y hashes, incluidos requisitos con marcadores win32. | Correcto estáticamente. 17 paquetes contrastados. DEPENDENCIAS_WINDOWS_RC1.json. No se ejecutaron en Windows. |
| Resoluciones | Ventanas legibles y botones visibles en los tres tamaños. | Parcial: ensayado en Tk/Linux con 1024×768, 1366×768 y 1920×1080. DPI Windows pendiente. |
| Ejecutable y ACL | Ejecutar EXE sin Python y con cuenta estándar en Windows 10/11. | Pendiente, no hay máquina Windows disponible. Ver VALIDACION_PRODUCCION.md. |

El caso 25 crea mil solicitudes reales y verifica páginas sin códigos repetidos. La corrida final tomó 23.53 segundos para crear y recorrer ese lote en el equipo local. No es un SLA. La base acumulada de pruebas tenía miles de registros. El caso 43 termina de verdad un backend antes del commit y comprueba rollback de solicitud, documento y folio. No representa todas las fallas posibles de red.

## Reproducir sin usar datos de la empresa

Cree una base VACÍA migrival_100_pruebas en un servidor de laboratorio. Use una copia del programa con DB_NAME=migrival_100_pruebas y el administrador de ese entorno. Deje DB_PASSWORD=CONFIGURAR_LOCALMENTE para pedirla oculta y configure PG_BIN. Nunca cargue el seed en Migrival_new.

```powershell
.\.venv\Scripts\python.exe pruebas\ejecutar.py --interfaz
```

El ejecutor prepara datos ficticios solo si no existen las tablas, aplica migraciones en orden, ejecuta integración, ampliadas, RC1, migración y opcionalmente GUI. El seed rechaza otra base o un esquema ya existente. Se crean cuentas mv_t100_*, mv_rc1_* y bases migrival_migracion_* y migrival_restauracion_*. Se conservan para inspección y deben inventariarse al finalizar. Para el caso TLS 41, el administrador prepara un servidor TLS de laboratorio y define RC1_TLS_CA y RC1_TLS_OTRA_CA con dos CA diferentes. Si no se aportan, ese caso se marca omitido y no puede contarse como aprobado. En la corrida registrada sí se proporcionaron y pasó.

Para globales.py se requieren dos clusters locales aislados. El destino debe estar recién inicializado con el mismo administrador bootstrap que la fuente y otra escucha local. Defina MIGRIVAL_PRUEBAS=SI, RC1_GLOBAL_RESTAURACION=SI, RC1_RESTORE_HOST, RC1_RESTORE_PORT y RC1_RESTORE_USER. La contraseña del destino se pide oculta si no existe una variable de laboratorio temporal. El script se detiene si detecta bases o roles adicionales. Ejecutarlo nunca autoriza apuntar a una instalación real.

No se publica un volcado de roles, contraseñas administrativas ni claves TLS. Las contraseñas de fixtures son ficticias y no deben reutilizarse en la empresa. Para una nueva repetición completa es preferible un cluster de laboratorio fresco para evitar acumulación de folios y casos dependientes de fixtures.
