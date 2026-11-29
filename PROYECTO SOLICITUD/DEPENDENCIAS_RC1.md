# Revisión de dependencias RC1

Consulta de fuentes primarias: 21 de noviembre de 2026. No se utiliza una búsqueda como certificación de ausencia de vulnerabilidades. Se revisaron avisos de mantenedores y versiones concretas. No se actualizó todo a la última versión de forma indiscriminada.

| Componente | Versión 100 | RC1 | Motivo y alcance |
|---|---|---|---|
| psycopg y psycopg-binary | 3.2.13 | 3.2.13 | Se conserva. El índice de avisos del mantenedor consultado no publicaba avisos. Esto no descarta incidencias de libpq/OpenSSL incluidas en binarios. Revisar el inventario del entorno final. |
| Pillow | 13.0.0 | 13.0.0 | Se conserva. Las notas 13.0.0 y GHSA-wqgw-9xfh-qf2g sitúan la corrección de amplificación TIFF/EXIF en 13.0.0. El cliente restringe Image.open a PNG/JPEG, sin confiar en la extensión. |
| pypdf | 6.12.0 | 6.12.0 | Se conserva. GHSA-cj93-chg6-vgv8 declara corregido en 6.12.0 el consumo de memoria al extraer texto en modo layout. Este aplicativo no realiza esa extracción. Se revisan PDF y acciones activas detectadas, sin afirmar seguridad total. |
| olefile | 0.47 | 0.47 | Se conserva la versión publicada y probada. Repositorio del mantenedor documenta 0.47 y uso de context manager. Su antigüedad exige seguimiento. No se presenta ausencia de avisos como ausencia de riesgos. |
| defusedxml | 0.7.1 | 0.7.1 | Se conserva la versión publicada, usando ElementTree admitido y no las API obsoletas. Se prueban entidades y XML de DOCX. La seguridad del Python/Expat de Windows debe revisarse en su instalación. |
| ReportLab | 4.4.5 | 5.1.0 | Actualización justificada por notas oficiales que corrigen rutas de rl_safe_eval. El aplicativo no ejecuta RML ni eval y escapa los valores antes de Paragraph. Medida de mantenimiento preventivo, sin explotación anterior reproducida. Se repiten CSV/PDF de los diez reportes. |
| PyInstaller | 6.16.0 | 6.22.1 | GHSA-9fxf-4qw3-ghmr fija 6.22.1 como versión corregida. La ruta onedir de esta aplicación no es la ruta onefile afectada en esas versiones y no solicita UAC. Se actualiza preventivamente el proceso de compilación. EXE Windows pendiente. |

## Fuentes primarias consultadas

- [Psycopg avisos](https://github.com/psycopg/psycopg/security/advisories)
- [Pillow 13.0.0](https://github.com/python-pillow/Pillow/blob/main/docs/releasenotes/13.0.0.rst)
- [Pillow GHSA-wqgw-9xfh-qf2g](https://github.com/python-pillow/Pillow/security/advisories/GHSA-wqgw-9xfh-qf2g)
- [pypdf GHSA-cj93-chg6-vgv8](https://github.com/py-pdf/pypdf/security/advisories/GHSA-cj93-chg6-vgv8)
- [olefile mantenedor](https://github.com/decalage2/olefile)
- [defusedxml cambios](https://github.com/tiran/defusedxml/blob/main/CHANGES.txt)
- [ReportLab 5.1 notas](https://docs.reportlab.com/releases/notes/whats-new-51/)
- [ReportLab 5.0 cambios de fuentes confiables](https://docs.reportlab.com/releases/notes/whats-new-50/)
- [PyInstaller GHSA-9fxf-4qw3-ghmr](https://github.com/pyinstaller/pyinstaller/security/advisories/GHSA-9fxf-4qw3-ghmr)
- [PostgreSQL 17 TLS](https://www.postgresql.org/docs/17/libpq-ssl.html)

## Reproducibilidad

requirements.txt fija las dependencias directas de ejecución. requirements-build.txt agrega PyInstaller. requirements-lock-windows-py313.txt fija los 17 paquetes resueltos para Windows x64 CPython 3.13 por hash. La resolución incluye pefile, pywin32-ctypes y tzdata, que llevan marcadores Windows y pueden omitirse si se resuelve desde Linux sin contrastarlos. Se verificaron todos los Requires-Dist aplicables contra sus versiones y marcadores objetivo.

La descarga y resolución estática de esos paquetes pasó. No demuestra que el EXE o las ACL funcionen en Windows. No se incluyen wheels ni ejecutables sin verificar. El piloto debe conservar inventario de Python, Tcl/Tk, OpenSSL/libpq y todas las versiones efectivamente distribuidas, revisar avisos nuevos y volver a ejecutar las pruebas afectadas por un cambio.
