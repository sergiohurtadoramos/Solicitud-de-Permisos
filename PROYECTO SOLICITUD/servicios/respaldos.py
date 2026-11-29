"""Herramientas PostgreSQL nativas, credenciales efímeras y restauración en una base nueva."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json
import os
import re
import shutil
import subprocess

import psycopg
from psycopg import sql

from config.database import configuracion, conexion, parametros
from servicios.registro import error_tecnico


def herramienta(nombre):
    cfg=configuracion()
    ruta=cfg.get("PG_BIN","")
    if ruta and (Path(ruta)/(nombre+(".exe" if os.name=="nt" else ""))).is_file():
        return str(Path(ruta)/(nombre+(".exe" if os.name=="nt" else "")))
    if ruta:
        raise ValueError('PG_BIN no contiene '+nombre+'. Revise la carpeta configurada.')
    encontrado=shutil.which(nombre)
    if encontrado:
        return encontrado
    if os.name=="nt":
        base=Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"PostgreSQL"
        for version in ("18","17","16"):
            ruta=base/version/"bin"/(nombre+".exe")
            if ruta.is_file():
                return str(ruta)
    raise ValueError("No se encontró "+nombre+". Configure PG_BIN con la carpeta bin de PostgreSQL.")


def ejecutar_pg(nombre,argumentos,clave):
    env=os.environ.copy()
    env["PGPASSWORD"]=clave
    cfg=configuracion()
    env["PGSSLMODE"]=cfg["DB_SSLMODE"]
    env["PGCONNECT_TIMEOUT"]="5"
    tls=parametros()
    for k,pg in (("sslrootcert","PGSSLROOTCERT"),("sslcert","PGSSLCERT"),("sslkey","PGSSLKEY"),("sslcrl","PGSSLCRL")):
        if k in tls:env[pg]=tls[k]
    try:
        proceso=subprocess.run([herramienta(nombre),*argumentos],env=env,capture_output=True,
                               text=True,encoding="utf-8",errors="replace",timeout=tiempo_maximo())
    except subprocess.TimeoutExpired:
        raise ValueError("Se agotó el tiempo del respaldo. Revise BACKUP_TIMEOUT_SECONDS y la capacidad antes de reintentar.") from None
    finally:
        env.pop("PGPASSWORD",None)
    if proceso.returncode:
        raise ValueError(f"{nombre} no terminó correctamente. Revise la cuenta, la versión de las herramientas y los permisos del destino.")


def tiempo_maximo():
    valor=configuracion()["BACKUP_TIMEOUT_SECONDS"]
    if not valor.isascii() or not valor.isdigit() or not 30<=int(valor)<=86400:
        raise ValueError("BACKUP_TIMEOUT_SECONDS debe estar entre 30 y 86400.")
    return int(valor)


def versiones(conn):
    resultado={}
    for nombre in ("pg_dump","pg_restore"):
        proceso=subprocess.run([herramienta(nombre),"--version"],capture_output=True,text=True,timeout=10)
        coincidencia=re.search(r"(\d+)(?:\.\d+)+",proceso.stdout)
        if proceso.returncode or not coincidencia:
            raise ValueError("No se pudo verificar la versión de "+nombre+".")
        resultado[nombre]=int(coincidencia.group(1))
    servidor=conn.info.server_version//10000
    if resultado['pg_dump']<servidor or resultado['pg_restore']<resultado['pg_dump']:
        raise ValueError("Use pg_dump de versión igual o mayor al servidor y pg_restore igual o mayor a pg_dump.")
    return {**resultado,"servidor":servidor}


def firma(conn):
    conn.execute("SET LOCAL timezone='UTC'")
    resultado={}
    tablas=[('migrival_demo',t,k) for t,k in (
        ('trabajador','dni'),('telefono_trabajador','dni,telefono'),('tipo_permiso','codigo_tipo'),
        ('solicitud_permiso','codigo_solicitud'),('autorizacion','codigo_solicitud,nivel'))]
    tablas += [('migrival_app',t,k) for t,k in (
        ('cuenta','usuario'),('auditoria','id'),('folio','anio'),('migracion','version'),
        ('limite_adjunto','id'),('adjunto','id'),('anulacion','codigo_solicitud'))]
    for esquema,tabla,orden in tablas:
        if not conn.execute("SELECT to_regclass(%s) AS t",(esquema+'.'+tabla,)).fetchone()['t']:
            continue
        campos="to_jsonb(t)"
        if tabla=='adjunto':
            campos="jsonb_build_object("+','.join("'"+c+"',t."+c for c in (
                'id','codigo_solicitud','nombre','tipo','tamano','incorporado_en','usuario','sha256','eliminado_en'))+")"
        consulta=sql.SQL("SELECT encode(pg_catalog.sha256(convert_to("+campos+"::text,'UTF8')),'hex') AS resumen FROM {} t ORDER BY "+orden).format(sql.Identifier(esquema,tabla))
        resumen=sha256();n=0
        with conn.cursor(name='mv_firma_'+tabla) as cursor:
            cursor.itersize=200
            cursor.execute(consulta)
            for fila in cursor:
                resumen.update(fila['resumen'].encode('ascii'));n+=1
        resultado[tabla]=n
        resultado[tabla+'_sha256']=resumen.hexdigest()
    resultado['adjuntos']=resultado.get('adjunto',0)
    resultado['bytes_adjuntos']=0
    resultado['integridad_adjuntos']=0
    if resultado.get('adjunto') is not None:
        resultado['bytes_adjuntos']=conn.execute("SELECT coalesce(sum(tamano),0) AS n FROM migrival_app.adjunto").fetchone()['n']
        resultado['integridad_adjuntos']=conn.execute("SELECT count(*) AS n FROM migrival_app.adjunto WHERE sha256<>encode(pg_catalog.sha256(contenido),'hex')").fetchone()['n']
    return resultado


def escribir_json(path,datos):
    with path.open('x',encoding='utf-8') as f:
        if os.name!='nt':os.fchmod(f.fileno(),0o600)
        json.dump(datos,f,indent=2)


def crear(usuario,clave,destino):
    path=Path(destino)
    with path.open("xb"):
        pass
    if os.name!="nt":
        path.chmod(0o600)
    cfg=configuracion()
    try:
        with conexion(usuario,clave) as conn:
            conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            conn.execute("SELECT set_config('statement_timeout',%s,true)",(str(tiempo_maximo()*1000),))
            versiones_usadas=versiones(conn)
            esperado=firma(conn)
            snapshot=conn.execute("SELECT pg_export_snapshot() AS id").fetchone()["id"]
            ejecutar_pg("pg_dump",["-h",cfg["DB_HOST"],"-p",cfg["DB_PORT"],"-U",usuario,"-d",cfg["DB_NAME"],
                       "-Fc","--no-password","--snapshot",snapshot,"-f",str(path)],clave)
        with path.open("rb") as f:
            if f.read(5)!=b"PGDMP":
                raise ValueError("No se generó un respaldo PostgreSQL válido.")
        ejecutar_pg("pg_restore",["--list",str(path)],clave)
        digest=sha256()
        with path.open("rb") as stream:
            for bloque in iter(lambda:stream.read(1048576),b""):
                digest.update(bloque)
        reporte={"base":cfg["DB_NAME"],"fecha":datetime.now(timezone.utc).isoformat(),
                 "sha256":digest.hexdigest(),"firma":esperado,"formato_firma":2,"herramientas":versiones_usadas,"resultado":"Respaldo íntegro generado"}
        escribir_json(Path(str(path)+".json"),reporte)
        return str(path)
    except Exception as error:
        error_tecnico(error,"crear_respaldo")
        path.unlink(missing_ok=True)
        raise


def restaurar_prueba(usuario,clave,origen,base):
    if not re.fullmatch(r"migrival_restauracion_[a-z0-9_]{1,30}",base) or base==configuracion()["DB_NAME"]:
        raise ValueError("Use una base nueva con nombre migrival_restauracion_... distinta de la operativa.")
    path=Path(origen)
    meta=json.loads(Path(str(path)+".json").read_text(encoding="utf-8"))
    digest=sha256()
    with path.open("rb") as f:
        for bloque in iter(lambda:f.read(1048576),b""):
            digest.update(bloque)
    if digest.hexdigest()!=meta["sha256"]:
        raise ValueError("El respaldo cambió o está dañado.")
    cfg=configuracion()
    args=parametros()
    args["dbname"]="postgres"
    with psycopg.connect(**args,user=usuario,password=clave,autocommit=True) as conn:
        # CREATE DATABASE falla si existe. La recuperación nunca sobrescribe una base.
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(base)))
    ejecutar_pg("pg_restore",["-h",cfg["DB_HOST"],"-p",cfg["DB_PORT"],"-U",usuario,"-d",base,
              "--no-password","--exit-on-error","--single-transaction","--no-owner",str(path)],clave)
    args["dbname"]=base
    from psycopg.rows import dict_row
    with psycopg.connect(**args,user=usuario,password=clave,row_factory=dict_row) as conn:
        conn.execute("SELECT set_config('statement_timeout',%s,true)",(str(tiempo_maximo()*1000),))
        recuperado=firma(conn)
    if any(recuperado.get(k)!=v for k,v in meta["firma"].items()) or recuperado["integridad_adjuntos"]!=0:
        raise ValueError("La restauración terminó pero sus conteos o integridad no coinciden con el respaldo.")
    resultado={"base_prueba":base,"firma":recuperado,"sha256_respaldo":meta['sha256'],"fecha":datetime.now(timezone.utc).isoformat(),"resultado":"Restauración e integridad verificadas"}
    escribir_json(Path(str(path)+'.'+base+'.restauracion.json'),resultado)
    if not Path(str(path)+".restauracion.json").exists():
        escribir_json(Path(str(path)+".restauracion.json"),resultado)
    return resultado

def crear_roles(usuario,clave,destino):
    """Respaldo administrativo de roles globales. Puede contener hashes SCRAM."""
    path=Path(destino)
    with path.open('xb') as f:
        if os.name!='nt':os.fchmod(f.fileno(),0o600)
    try:
        cfg=configuracion()
        ejecutar_pg('pg_dumpall',['-h',cfg['DB_HOST'],'-p',cfg['DB_PORT'],'-U',usuario,'--roles-only','--no-password','-f',str(path)],clave)
        resumen=sha256(path.read_bytes()).hexdigest()
        escribir_json(Path(str(path)+'.json'),{'fecha':datetime.now(timezone.utc).isoformat(),'sha256':resumen,'resultado':'Roles globales exportados. Custodiar como secreto. Restauración administrativa explícita.'})
        return str(path)
    except Exception as error:
        path.unlink(missing_ok=True)
        error_tecnico(error,'respaldo_roles')
        raise

def verificar_previo(path,clave):
    """Comprueba bytes, origen y comprobante de restauración antes de migrar."""
    path=Path(path)
    try:
        meta=json.loads(Path(str(path)+'.json').read_text(encoding='utf-8'))
        restauracion=json.loads(Path(str(path)+'.restauracion.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):
        raise ValueError('Cree un respaldo con administrar.py respaldo y compruebe restaurar-prueba antes de actualizar.') from None
    if meta.get('base')!=configuracion()['DB_NAME']:
        raise ValueError('El respaldo no corresponde a la base seleccionada.')
    digest=sha256()
    with path.open('rb') as f:
        for bloque in iter(lambda:f.read(1048576),b''):digest.update(bloque)
    if digest.hexdigest()!=meta.get('sha256') or restauracion.get('sha256_respaldo')!=meta.get('sha256'):
        raise ValueError('El respaldo o su comprobante no coinciden. Repita la copia y su restauración aislada.')
    if restauracion.get('resultado')!='Restauración e integridad verificadas' or not re.fullmatch(r'migrival_restauracion_[a-z0-9_]{1,30}',restauracion.get('base_prueba','')):
        raise ValueError('Falta una restauración de prueba íntegra.')
    if any(restauracion.get('firma',{}).get(k)!=v for k,v in meta.get('firma',{}).items()):
        raise ValueError('La firma de restauración no coincide con el respaldo.')
    ejecutar_pg('pg_restore',['--list',str(path)],clave)
    return meta
