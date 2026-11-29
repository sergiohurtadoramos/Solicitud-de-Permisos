# Publicación en GitHub

No se recibió la URL del repositorio y no se publicó el proyecto. Cree un repositorio privado y revise permisos con el equipo. El historial anterior, si existe, debe conservarse al integrar esta carpeta.

Desde la raíz del proyecto, revise que .env, respaldos, documentos reales y entornos virtuales estén excluidos por .gitignore. Después puede usar:

```powershell
git init
git add .
git status
# Revise el listado antes del commit.
git commit -m "Corrige integridad, anulaciones y TLS de Migrival V1.0 RC1"
# Sustituya la URL de ejemplo por la del repositorio privado autorizado.
git remote add origin https://github.com/ORGANIZACION/REPOSITORIO.git
git branch -M main
git push -u origin main
```

Si ya existe un repositorio, integre los archivos en una rama propia sin ejecutar git init ni reemplazar el remoto. Registre la URL real en la memoria descriptiva. Revise licencias de las dependencias antes de redistribuir el ejecutable.

Antes de publicar RC1, revise también exclusiones de certificados y claves privadas, SQL de roles, respaldos y pruebas/salida. Los registros de pruebas incluidos solo usan datos ficticios. Conserve el manifiesto de archivos, AUDITORIA_RC1.md y PRUEBAS_RC1.md para relacionar el código con la evidencia. No se ejecutó push ni publicación externa durante esta entrega.
