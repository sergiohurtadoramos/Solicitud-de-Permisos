# Validación pendiente para producción

Estado: RC1 apta para validación final externa. No se declara producción. Los puntos siguientes permanecen abiertos hasta registrar fecha, responsable, evidencia y decisión. No son resultados de pruebas ya realizadas.

| Prioridad | Control pendiente | Criterio de aprobación |
|---|---|---|
| P0 | Compilar EXE en Windows 10 y Windows 11 x64 | Migrival_Permisos.exe inicia sin consola y sin navegador, con todos los módulos. |
| P0 | Equipo limpio sin Python y cuenta Windows estándar | Copiar carpeta completa onedir, configurar archivo externo y ejecutar sin elevación. |
| P0 | Rutas con espacios y ACL | Iniciar desde perfil de usuario y ruta con espacios. Guardar, exportar y descargar solo en carpetas autorizadas. Intento denegado produce error y no deja archivo parcial. |
| P0 | DPI real | Todos los módulos y modales en 100/125/150 %, a 1024×768, 1366×768 y 1920×1080. Guardar/cancelar/paginación visibles y tablas desplazables. |
| P0 | PostgreSQL de Migrival | Copia íntegra, restauración aislada y actualización revisada. Cinco tablas, cuentas, solicitudes, autorizaciones, adjuntos y auditoría conservados. |
| P1 | PKI y red real | verify-full, CA válida, SAN correcto, rechazo de nombre/CA erróneos. Revisar renovación, CRL, reloj, hostssl, SCRAM y acceso de red. |
| P1 | Privilegios y administración | Cuentas mv_* sin superusuario, CREATEDB o CREATEROLE. Grupo sin CREATE. Revisar propietarios SECURITY DEFINER y EXECUTE. Confirmar Gerencia operativa y supervisores habilitados. |
| P1 | Documentos y cuarentena | Definir e implantar análisis antimalware central, estados de cuarentena y responsables. Probar rechazo y liberación autorizada. La validación actual no sustituye este control. |
| P1 | Intentos y supervisión de acceso | Revisar logs PostgreSQL, alertas y limitación central de intentos. La espera local de la ventana es insuficiente como único mecanismo. |
| P1 | Varios equipos y fallas reales | Login, solicitudes, carreras de decisión/anulación, cambios de cuenta, red interrumpida y reintento tras respuesta perdida. Revisar estado antes de repetir. |
| P1 | Recuperación y roles | Ensayo administrativo de copia de base y globales, credenciales, propietarios, otorgantes y permisos. No sobrescribir la operativa. Registrar RPO/RTO. |
| P1 | Piloto y aceptación | Trabajadores, supervisores y Gerencia validan flujo, anulaciones, documentos y reportes. Responsable de Migrival firma aceptación y soporte. |
| P2 | Capacidad y retención | Medir documentos/mes, tamaño, WAL, disco, duración de backup y crecimiento anual de folios. Aprobar límites y retención. |
| P2 | Operación | Programar y verificar respaldos protegidos, copia fuera del equipo, monitoreo de espacio, capacitación y gestión de incidencias. |

## Secuencia mínima Windows

1. Instalar dependencias o el lock específico CPython 3.13 x64 y ejecutar compilar.cmd. Registrar versión, fecha y hash del EXE/carpeta.
2. Preparar una máquina Windows sin Python y sin credenciales de administrador guardadas. Distribuir la carpeta completa, no solo el EXE.
3. Probar login correcto/incorrecto y los tres roles con fixtures de laboratorio. No usar las contraseñas del repositorio en la empresa.
4. Crear solicitudes con los seis formatos, editar pendientes, descargar desde otra sesión autorizada, anular y consultar el archivo. Probar ajenos y estados no permitidos.
5. Exportar diez reportes y comprobar filtros, acentos, paginación y datos. Probar destinos existentes, sin escritura, cancelación y disco insuficiente.
6. Aplicar las tres resoluciones y los tres DPI reales, comprobar teclado, foco, modales y cierres.
7. Ejecutar el ensayo de recuperación aprobado y el piloto. Documentar pendientes y decisión. No cambiar prefer o disable como solución a un certificado que falla.

## Reversión y datos ya inconsistentes

Si falla una migración antes del commit, la transacción revierte. Después del commit, cualquier reversión requiere mantenimiento y respaldo verificado. No se entrega un script que borre anulaciones o documentos para volver a 100. Si el defecto de la versión anterior dejó una ficha de Gerencia inactiva, el administrador debe revisar y reactivar explícitamente la ficha y cuenta correctas. RC1 no inventa qué persona debe recuperar el acceso ni cambia esa decisión empresarial automáticamente.
