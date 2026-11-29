# Cambios MIGRIVAL V1.0 RC1

Fecha: 21 de noviembre de 2026. Comparación contra la carpeta Migrival_100_Escritorio extraída del ZIP original Migrival_100_Final_Escritorio(1).zip, SHA-256 `7cf85bc63e812f3bed257943d9ab7231e7492d2b76476caaa9f7db65a60693cc`.

## Alcance y resultado

Se corrige el proyecto existente, manteniendo Python/Tkinter/ttk, psycopg directo, procedimientos, triggers y funciones. No se modifica la base real. El incremento nuevo es 09_rc1_integridad_anulaciones.sql, versión 101. No modifica columnas ni elimina filas de las cinco tablas originales. La interfaz no migra la base al iniciarse.

Correcciones principales: desactivación coherente y última Gerencia, anulación auditable con documentos conservados, revocación coordinada, TLS remoto verify-full, búsqueda sin tildes, reporte 02 y recuperación con firmas completas. Se mantienen diez reportes, seis con JOIN explícito, calendarios, HH:MM y los seis formatos documentales.

Las 26 pruebas originales pasaron antes de los cambios; la corrida posterior pasó 44 casos (12 + 14 + 18). El caso 04 se adapta al contrato nuevo de anulación, sin fingir que conserva eliminación física. Pasaron además interfaz Tk/Linux, migración y reaplicación, TLS nativo y recuperación de roles y base en otro cluster. Los cambios posteriores a esas pruebas son documentación, capturas de evidencia y empaquetado. No se entrega un EXE Windows declarado verificado.

## Archivos exactos y motivo

Rutas relativas a Migrival_V1_RC1_Escritorio. La tabla excluye únicamente cachés, salidas temporales y artefactos no entregados. El manifiesto incluye los archivos finales y permite revisar su integridad.

| Tipo | Archivo | Motivo |
|---|---|---|
| Modificado | `.env.example` | Expone rutas CA/cliente/CRL y tiempo de respaldo, sin credenciales reales. |
| Modificado | `.gitignore` | Excluye claves, certificados privados, copias y exportaciones globales. |
| Nuevo | `AUDITORIA_RC1.md` | Hallazgos clasificados P0–P3 con causa, corrección, evidencia y riesgos residuales. |
| Modificado | `CAMBIOS_70_A_100.md` | Identifica el registro anterior como histórico y remite a los cambios RC1. |
| Nuevo | `CAMBIOS_V1_RC1.md` | Registro exacto de diferencias respecto del ZIP de partida y razón de cada archivo. |
| Nuevo | `DEPENDENCIAS_RC1.md` | Revisión con fuentes primarias, alcance de avisos y justificación de versiones. |
| Modificado | `LEEME.md` | Mismas instrucciones de entrada que README.md para la entrega Windows. |
| Nuevo | `PRUEBAS_RC1.md` | Matriz de esperados/reales, 44 casos y pruebas externas pendientes con reproducción. |
| Modificado | `README.md` | Instrucciones RC1, actualización con restauración comprobada, cuenta existente, compilación y límites. |
| Modificado | `REPOSITORIO.md` | Actualiza commit y revisión de datos privados; conserva instrucciones sin publicar repositorio. |
| Modificado | `SECURITY.md` | Explica controles efectivos de RC1 y riesgos residuales sin atribuir certificación. |
| Nuevo | `VALIDACION_PRODUCCION.md` | Checklist concreto para Windows, PKI, ACL, red, usuarios, copias y aceptación del piloto. |
| Modificado | `administrar.py` | Usa migración ordenada, exige respaldo restaurado e incorpora respaldo administrativo de roles. |
| Modificado | `compilar.cmd` | Compilación onedir/windowed, lock Windows 3.13 x64 con hashes y mensaje de validación pendiente. |
| Modificado | `config/database.py` | Valida CA y certificados, exige verify-full remoto y ofrece errores de TLS y permisos comprensibles. |
| Nuevo | `config/migraciones.py` | Aplica incrementos según versión y evita recrear vistas antiguas sobre RC1. |
| Modificado | `documentacion/ANALISIS_Y_AVANCE.md` | Identifica versión RC1 y documentos de referencia actuales. |
| Modificado | `documentacion/FUENTES.json` | Identifica el ZIP 100 exacto y texto de requisitos RC1; distingue las fuentes heredadas. |
| Modificado | `documentacion/GUION_VIDEO.md` | Guion de demostración RC1 con código, ejecución, anulación, pruebas y pendientes reales. |
| Modificado | `documentacion/MANUAL_USUARIO.md` | Remite al manual Word/PDF vigente. |
| Modificado | `documentacion/Manual_Tecnico_Instalacion.docx` | Manual RC1 con instalación, TLS, concurrencia, recuperación y compilación pendiente; 11 páginas. |
| Modificado | `documentacion/Manual_Tecnico_Instalacion.pdf` | Manual RC1 con instalación, TLS, concurrencia, recuperación y compilación pendiente; 11 páginas. |
| Modificado | `documentacion/Manual_Usuario.docx` | Manual RC1 con pasos operativos y capturas, anulación, archivo y validación Windows pendiente; 11 páginas. |
| Modificado | `documentacion/Manual_Usuario.pdf` | Manual RC1 con pasos operativos y capturas, anulación, archivo y validación Windows pendiente; 11 páginas. |
| Modificado | `documentacion/Memoria_Descriptiva.docx` | Memoria actualizada con correcciones y evidencia RC1; cinco páginas, dentro del máximo de ocho. |
| Modificado | `documentacion/Memoria_Descriptiva.pdf` | Memoria actualizada con correcciones y evidencia RC1; cinco páginas, dentro del máximo de ocho. |
| Modificado | `documentacion/PRUEBAS.md` | Remite a la matriz RC1 y evidencia actual, separando antecedentes. |
| Modificado | `documentacion/capturas/01_acceso.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/01_acceso_recorte.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/02_inicio.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/03_trabajadores.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/04_selector.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/05_calendario.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/07_detalle.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/09_auditoria.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/10_diagnostico.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/11_resolucion_1024.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/11_resolucion_1366.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/11_resolucion_1920.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/12_decision.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `documentacion/capturas/12_supervisor.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Nuevo | `documentacion/capturas/13_anulacion.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Nuevo | `documentacion/capturas/14_archivo_anuladas.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Nuevo | `documentacion/capturas/15_configuracion_tls.png` | Captura real de Tkinter en Linux con datos ficticios para documentar RC1; no simula Windows. |
| Modificado | `interfaz/aplicacion.py` | Configuración TLS persistente, anulación con motivo y filtros de archivo; indicadores y columnas legibles. |
| Modificado | `interfaz/componentes.py` | El campo de configuración ofrece modos TLS sin perder valores ni guardar la contraseña. |
| Modificado | `interfaz/fechas.py` | Mantiene DD/MM/AAAA con cuatro dígitos para años menores de 1000. |
| Modificado | `pruebas/ejecutar.py` | Migraciones ordenadas y ejecución de la nueva suite RC1 en base ficticia protegida. |
| Nuevo | `pruebas/evidencia/DEPENDENCIAS_WINDOWS_RC1.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_BASELINE_26.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_DEFECTOS_REPRODUCIDOS.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_GLOBALES.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_GLOBALES.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_HERRAMIENTA_COMPILACION.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_INTEGRACION.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_INTERFAZ.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_INTERFAZ.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_MIGRACION.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_PAQUETES_WINDOWS.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_REAPLICACION_FINAL.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_TLS_NATIVO.txt` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/RC1_VERIFICACION_ENTREGA.json` | Registro o metadatos de validación real RC1, con datos ficticios y sin contraseña administrativa. |
| Nuevo | `pruebas/evidencia/origen100/dependencias_windows.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/integracion_e_interfaz.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/interfaz.json` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/interfaz_final.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/linea_base_70.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/migracion.json` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/permisos_archivos.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/verificacion_completa.txt` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/evidencia/origen100/verificacion_fuentes.json` | Traslado íntegro de evidencia histórica 100 a una carpeta explícita para no presentarla como RC1. |
| Nuevo | `pruebas/globales.py` | Recuperación protegida en otro cluster vacío, SCRAM, membresías, datos y denegaciones operativas. |
| Modificado | `pruebas/integracion.py` | Adapta el caso 04 al contrato documentado de anulación lógica con motivo; mantiene las otras pruebas. |
| Modificado | `pruebas/interfaz.py` | Opera anulación y archivo/TLS con controles reales; captura portable Windows/Linux sin afirmar prueba Windows. |
| Modificado | `pruebas/migracion.py` | Prueba 70/100 a RC1 y reaplicación por el instalador real, con documento y firmas de filas conservadas. |
| Nuevo | `pruebas/rc1.py` | Añade casos 27–44 de integridad, carreras, permisos, búsqueda, exportación, recuperación, TLS y desconexión real. |
| Modificado | `requirements-build.txt` | Fija PyInstaller 6.22.1 y reutiliza los requisitos de ejecución. |
| Nuevo | `requirements-lock-windows-py313.txt` | Fija 17 dependencias con hashes de Windows x64 CPython 3.13 y marcadores contrastados. |
| Modificado | `requirements.txt` | Fija ReportLab 5.1.0 y conserva las dependencias documentales revisadas. |
| Modificado | `servicios/adjuntos.py` | Restringe los decodificadores de imágenes a los formatos JPEG y PNG admitidos. |
| Modificado | `servicios/modelo.py` | Añade anulación con motivo y adapta validación de la acción compatible eliminar. |
| Modificado | `servicios/respaldos.py` | Snapshot, firmas de filas y bytes, comprobantes asociados, TLS nativo, herramientas compatibles, tiempos y roles globales. |
| Nuevo | `sql/09_rc1_integridad_anulaciones.sql` | Incremento 101: triggers comunes, última Gerencia, revocación, supervisión, anulación preservada, búsquedas y diez reportes. |
| Trasladado | `pruebas/evidencia/dependencias_windows.txt` | Conservado sin cambios como pruebas/evidencia/origen100/dependencias_windows.txt. |
| Trasladado | `pruebas/evidencia/integracion_e_interfaz.txt` | Conservado sin cambios como pruebas/evidencia/origen100/integracion_e_interfaz.txt. |
| Trasladado | `pruebas/evidencia/interfaz.json` | Conservado sin cambios como pruebas/evidencia/origen100/interfaz.json. |
| Trasladado | `pruebas/evidencia/interfaz_final.txt` | Conservado sin cambios como pruebas/evidencia/origen100/interfaz_final.txt. |
| Trasladado | `pruebas/evidencia/linea_base_70.txt` | Conservado sin cambios como pruebas/evidencia/origen100/linea_base_70.txt. |
| Trasladado | `pruebas/evidencia/migracion.json` | Conservado sin cambios como pruebas/evidencia/origen100/migracion.json. |
| Trasladado | `pruebas/evidencia/permisos_archivos.txt` | Conservado sin cambios como pruebas/evidencia/origen100/permisos_archivos.txt. |
| Trasladado | `pruebas/evidencia/verificacion_completa.txt` | Conservado sin cambios como pruebas/evidencia/origen100/verificacion_completa.txt. |
| Trasladado | `pruebas/evidencia/verificacion_fuentes.json` | Conservado sin cambios como pruebas/evidencia/origen100/verificacion_fuentes.json. |

## Conservación y límites

Los scripts SQL 01 a 08 se conservan íntegros como antecedentes y para primera instalación. El ejecutor evita reaplicarlos sobre una base 100/RC1. Se conservan main.py, autenticación, exportación, validación, selector y gestión de documentos cuando no requerían corrección. No se eliminaron módulos ni funcionalidades para reducir el alcance. La evidencia antigua solo se trasladó y mantiene los mismos bytes.

No se incluyen .env real, entornos virtuales, cachés, pruebas/salida, copias de base, SQL de roles, claves TLS ni ejecutables no verificados. El lock Windows contiene versiones y hashes, no los paquetes descargados. Las credenciales que existen en fixtures son exclusivamente ficticias y protegidas por las condiciones de los ensayos.

Windows 10/11, DPI real, EXE sin Python, ACL, varios equipos, PKI de la empresa, análisis antimalware, control central de intentos y piloto se mantienen abiertos en VALIDACION_PRODUCCION.md. No se declara el software certificado para producción.
