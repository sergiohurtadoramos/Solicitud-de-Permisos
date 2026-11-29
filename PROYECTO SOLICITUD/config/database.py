"""Conexión psycopg directa. Adaptada de migrival/db.py del avance del 30 %."""
from contextlib import contextmanager
from dataclasses import dataclass, field
from os import environ
from pathlib import Path
import sys

import psycopg
from psycopg import sql
from psycopg.rows import dict_row


class ConfigError(Exception):
    pass


def carpeta():
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def configuracion():
    valores = {}
    archivo = carpeta() / ".env"
    if archivo.exists():
        for linea in archivo.read_text(encoding="utf-8-sig").splitlines():
            texto = linea.strip()
            if texto and not texto.startswith("#") and "=" in texto:
                clave, valor = texto.split("=", 1)
                valores[clave.strip()] = valor.strip().strip("'").strip('"')
    defaults = {"DB_HOST": "127.0.0.1", "DB_PORT": "5432", "DB_NAME": "Migrival_new",
                "DB_SCHEMA": "migrival_demo", "DB_SSLMODE": "prefer", "DB_USER": "postgres",
                "DB_PASSWORD": "", "PG_BIN": "", "DB_SSLROOTCERT":"", "DB_SSLCERT":"", "DB_SSLKEY":"", "DB_SSLCRL":"", "BACKUP_TIMEOUT_SECONDS":"1800"}
    return {k: environ.get(k, valores.get(k, v)) for k, v in defaults.items()}


def parametros(datos=None):
    datos = configuracion() if datos is None else datos
    if not datos["DB_PORT"].isascii() or not datos["DB_PORT"].isdigit() or not 1 <= int(datos["DB_PORT"]) <= 65535:
        raise ConfigError("DB_PORT debe ser un número entre 1 y 65535.")
    if datos["DB_SCHEMA"] != "migrival_demo":
        raise ConfigError("Estas migraciones corresponden al esquema migrival_demo. Revise DB_SCHEMA.")
    if datos["DB_SSLMODE"] not in ("disable", "prefer", "require", "verify-ca", "verify-full"):
        raise ConfigError("DB_SSLMODE contiene un valor inválido.")
    if datos["DB_HOST"].lower() not in ("127.0.0.1","::1","localhost") and datos["DB_SSLMODE"]!="verify-full":
        raise ConfigError("Las conexiones remotas requieren DB_SSLMODE=verify-full y la CA configurada.")
    if datos["DB_SSLMODE"]=="verify-full" and not datos["DB_SSLROOTCERT"]:
        raise ConfigError("Configure DB_SSLROOTCERT con el certificado de la CA para verify-full.")
    extras={}
    for key,pgkey in (("DB_SSLROOTCERT","sslrootcert"),("DB_SSLCERT","sslcert"),("DB_SSLKEY","sslkey"),("DB_SSLCRL","sslcrl")):
        if datos[key]:
            path=Path(datos[key]).expanduser()
            path=(carpeta()/path).resolve() if not path.is_absolute() else path
            if not path.is_file():
                raise ConfigError("No se encontró el archivo configurado en "+key+".")
            extras[pgkey]=str(path)
    if bool(datos["DB_SSLCERT"])!=bool(datos["DB_SSLKEY"]):
        raise ConfigError("DB_SSLCERT y DB_SSLKEY deben configurarse juntos.")
    return {**extras,"host": datos["DB_HOST"], "port": datos["DB_PORT"], "dbname": datos["DB_NAME"],
            "sslmode": datos["DB_SSLMODE"], "connect_timeout": 5,
            "application_name": "Migrival permisos escritorio"}


@dataclass(frozen=True)
class Sesion:
    usuario: str
    clave: str = field(repr=False)
    dni: str
    rol: str
    nombre: str


@contextmanager
def conexion(usuario, clave):
    with psycopg.connect(**parametros(), user=usuario, password=clave, row_factory=dict_row) as conn:
        conn.execute("SET statement_timeout = '20s'")
        conn.execute("SET lock_timeout = '5s'")
        yield conn


def llamar(conn, procedimiento, valores):
    sentencia = sql.SQL("CALL {}({})").format(
        sql.Identifier("migrival_app", procedimiento),
        sql.SQL(", ").join(sql.Placeholder() for _ in valores),
    )
    return conn.execute(sentencia, valores)


def cursor_procedimiento(conn, procedimiento, valores=(), offset=0, limite=200):
    llamar(conn, procedimiento, (*valores, "mv_resultado"))
    if not isinstance(offset,int) or offset<0 or not isinstance(limite,int) or not 1<=limite<=10000:
        raise ValueError("Página o tamaño de consulta inválido.")
    if offset:
        conn.execute(sql.SQL('MOVE FORWARD {} FROM "mv_resultado"').format(sql.Literal(offset)))
    resultado = conn.execute(sql.SQL('FETCH FORWARD {} FROM "mv_resultado"').format(sql.Literal(limite)))
    columnas = [col.name for col in resultado.description]
    filas = resultado.fetchall()
    conn.execute('CLOSE "mv_resultado"')
    return columnas, filas


def mensaje_error(error):
    if isinstance(error, PermissionError):
        return "No tiene permiso para escribir o leer ese archivo. Elija una carpeta autorizada y revise sus permisos con el administrador."
    if isinstance(error, FileExistsError):
        return "El destino ya existe. Elija un nombre nuevo para conservar la copia anterior."
    if isinstance(error, FileNotFoundError):
        return "No se encontró un archivo o una herramienta. Compruebe la ruta y que pg_dump y pg_restore estén en PATH."
    if isinstance(error, (ConfigError, ValueError)):
        return str(error)
    if isinstance(error, psycopg.Error):
        codigo = error.sqlstate
        if codigo == "28P01" or any(t in str(error).lower() for t in
                ("password authentication failed","autentificación password falló","autenticación password falló","password authentication","contraseña falló")):
            return "Usuario o contraseña incorrectos."
        if codigo == "3D000" or ("database" in str(error).lower() and "does not exist" in str(error).lower()):
            return "La base configurada no existe. Revise DB_NAME en .env."
        if codigo in ("42P01", "42883", "3F000", "42703"):
            return "Faltan las migraciones o el modelo no coincide. Revise la guía de instalación."
        if codigo == "23503":
            return "El registro tiene dependencias o una referencia dejó de existir. Las solicitudes con documentos conservados no se eliminan. Las fichas de trabajadores y tipos pueden desactivarse."
        if codigo == "23505":
            return "Ya existe ese DNI, usuario, teléfono o decisión. Actualice el listado."
        if codigo in ("23514", "23502", "22001", "22007", "22P02"):
            return "Revise los campos obligatorios, sus tamaños y los formatos de fechas y números."
        if codigo in ("57014", "55P03", "40P01"):
            return "La operación no terminó por espera o bloqueo. Actualice antes de volver a intentarlo."
        if codigo in ("P0001", "42501", "40001") and error.diag.message_primary:
            return error.diag.message_primary
        if any(t in str(error).lower() for t in ("certificate verify failed","does not match host name","root certificate","ssl certificate","certificado")):
            return "No se pudo verificar TLS. Revise la CA, el nombre del servidor, la vigencia y el reloj. Mantenga verify-full."
        if isinstance(error, psycopg.OperationalError):
            return "No se pudo conectar con PostgreSQL. Revise el servidor, el host y el puerto."
    return "La operación no pudo completarse. Actualice el listado y revise la instalación."
