"""Instalación explícita, respaldo y primera cuenta. Nunca se invoca desde main.py."""
import argparse
from datetime import datetime
from getpass import getpass
from pathlib import Path

from config.database import carpeta, configuracion, conexion, mensaje_error
from servicios.autenticacion import hash_clave


def admin():
    cfg = configuracion()
    clave = cfg["DB_PASSWORD"]
    if not clave or clave == "CONFIGURAR_LOCALMENTE":
        clave = getpass("Contraseña del administrador PostgreSQL (entrada oculta): ")
    return cfg["DB_USER"], clave


def instalar(usuario, clave, respaldo, actualizar=False):
    archivo = Path(respaldo)
    if not archivo.is_file() or archivo.stat().st_size == 0:
        raise ValueError("Indique con --respaldo una copia pg_dump existente y comprobada.")
    with archivo.open("rb") as copia:
        if copia.read(5) != b"PGDMP":
            raise ValueError("Se requiere un respaldo de pg_dump en formato personalizado (-Fc).")
    with conexion(usuario, clave) as conn:
        if not conn.execute("SELECT rolsuper FROM pg_roles WHERE rolname=session_user").fetchone()["rolsuper"]:
            raise ValueError("La instalación requiere la cuenta administradora PostgreSQL.")
        if conn.execute("""SELECT EXISTS(SELECT 1 FROM pg_namespace n,
          LATERAL aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner))) a
          WHERE n.nspname='migrival_demo' AND a.grantee=0 AND a.privilege_type='CREATE') AS inseguro""").fetchone()["inseguro"]:
            raise ValueError("El esquema permite CREATE a PUBLIC. El administrador debe revisar sus privilegios.")
        if conn.execute("""SELECT EXISTS(SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace,
          LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a
          WHERE n.nspname='migrival_demo' AND c.relkind='r' AND a.grantee=0) AS inseguro""").fetchone()["inseguro"]:
            raise ValueError("Hay tablas de migrival_demo expuestas a PUBLIC. Revise sus privilegios antes de instalar.")
        from servicios.respaldos import verificar_previo
        verificar_previo(archivo,clave)
        from config.migraciones import aplicar
        aplicar(conn,solo_actualizacion=actualizar,notificar=print)
    print("Migración aplicada en una transacción. Las filas existentes se conservaron.")


def primera_cuenta(usuario, clave):
    with conexion(usuario,clave) as conn:
        conn.execute("SELECT current_user")
    nombre = input("Usuario nuevo, formato mv_nombre: ").strip()
    dni = input("DNI de un trabajador existente para Gerencia: ").strip()
    nueva = getpass("Contraseña nueva de al menos 12 caracteres: ")
    if nueva != getpass("Repita la contraseña: "):
        raise ValueError("Las contraseñas no coinciden.")
    resumen = hash_clave(nueva)
    with conexion(usuario, clave) as conn:
        if conn.execute("SELECT count(*) AS total FROM migrival_app.cuenta").fetchone()["total"]:
            raise ValueError("Ya existe una cuenta. Administre las cuentas desde Gerencia.")
        from config.database import llamar
        llamar(conn, "sp_cuenta", (nombre, dni, "GERENCIA", nueva, resumen, True))
    print("Cuenta creada. Inicie main.py con ese usuario y contraseña.")


def main():
    parser = argparse.ArgumentParser(description="Configuración del cliente Migrival")
    parser.add_argument("accion", choices=["respaldo-roles", "respaldo", "instalar", "actualizar", "restaurar-prueba", "primera-cuenta", "conexion"])
    parser.add_argument("--respaldo")
    parser.add_argument("--base-pruebas")
    parser.add_argument("--detalle",action="store_true")
    parser.add_argument("--destino", default=f"Migrival_{datetime.now():%Y%m%d_%H%M%S}.backup")
    args = parser.parse_args()
    try:
        usuario, clave = admin()
        if args.accion=="respaldo-roles":
            from servicios.respaldos import crear_roles
            print(crear_roles(usuario,clave,args.destino))
        elif args.accion == "respaldo":
            from servicios.respaldos import crear
            print(crear(usuario,clave,args.destino))
        elif args.accion == "restaurar-prueba":
            from servicios.respaldos import restaurar_prueba
            print(restaurar_prueba(usuario,clave,args.respaldo or "",args.base_pruebas or ""))
        elif args.accion in ("instalar","actualizar"):
            instalar(usuario, clave, args.respaldo or "",actualizar=args.accion=="actualizar")
        elif args.accion == "primera-cuenta":
            primera_cuenta(usuario, clave)
        else:
            with conexion(usuario, clave) as conn:
                print(dict(conn.execute("SELECT current_database() AS base,current_user AS usuario,version() AS version").fetchone()))
    except (Exception, KeyboardInterrupt) as error:
        print(mensaje_error(error) if not isinstance(error, KeyboardInterrupt) else "Operación cancelada.")
        if args.detalle and not isinstance(error,KeyboardInterrupt):
            print(type(error).__name__,str(error))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
