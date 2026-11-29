"""Contraseñas con scrypt y sal aleatoria. La identidad SQL se liga a session_user."""
import hashlib
import hmac
import secrets

from config.database import Sesion, conexion, cursor_procedimiento, llamar


def hash_clave(clave):
    if not 12 <= len(clave) <= 128 or "\x00" in clave:
        raise ValueError("La contraseña requiere entre 12 y 128 caracteres.")
    sal = secrets.token_bytes(16)
    digest = hashlib.scrypt(clave.encode("utf-8"), salt=sal, n=32768, r=8, p=1,
                            maxmem=64 * 1024 * 1024, dklen=32)
    return "scrypt$32768$8$1$" + sal.hex() + "$" + digest.hex()


def verificar(clave, almacenada):
    partes = almacenada.split("$")
    if len(partes) != 6 or partes[:4] != ["scrypt", "32768", "8", "1"]:
        return False
    try:
        digest = hashlib.scrypt(clave.encode("utf-8"), salt=bytes.fromhex(partes[4]),
                                n=32768, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(digest.hex(), partes[5])
    except (ValueError, TypeError):
        return False


def iniciar(usuario, clave):
    if not usuario or not clave or len(clave) > 128:
        raise ValueError("Escriba su usuario y contraseña.")
    with conexion(usuario.strip(), clave) as conn:
        _, filas = cursor_procedimiento(conn, "sp_sesion")
        cuenta = filas[0]
        if not verificar(clave, cuenta["clave_hash"]):
            raise ValueError("Usuario o contraseña incorrectos.")
        llamar(conn, "sp_evento", ("INICIO_SESION",))
    return Sesion(cuenta["usuario"], clave, cuenta["dni"], cuenta["rol"], cuenta["nombre"])


def cerrar(sesion):
    with conexion(sesion.usuario, sesion.clave) as conn:
        llamar(conn, "sp_evento", ("CIERRE_SESION",))
