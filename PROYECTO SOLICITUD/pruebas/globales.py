"""Recuperación de roles y base en OTRO servidor PostgreSQL de pruebas VACÍO.
Requiere dos clusters locales aislados. Nunca se ejecuta automáticamente en producción.
"""
from getpass import getpass
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import json,os,sys,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psycopg
from config.database import conexion,configuracion,parametros
from servicios.respaldos import crear_roles,crear,restaurar_prueba,ejecutar_pg
from servicios.autenticacion import iniciar
from servicios.modelo import Modelo

if os.environ.get('DB_NAME')!='migrival_100_pruebas' or os.environ.get('MIGRIVAL_PRUEBAS')!='SI' or os.environ.get('RC1_GLOBAL_RESTAURACION')!='SI':
    raise SystemExit('Requiere migrival_100_pruebas y las dos marcas de prueba explícitas.')
cfg=configuracion();usuario=cfg['DB_USER'];clave=cfg['DB_PASSWORD']
host=os.environ.get('RC1_RESTORE_HOST','127.0.0.1');puerto=os.environ.get('RC1_RESTORE_PORT','')
admin=os.environ.get('RC1_RESTORE_USER','rc1_recuperacion');secreto=os.environ.get('RC1_RESTORE_PASSWORD') or getpass('Clave del servidor VACÍO de restauración: ')
if host not in ('127.0.0.1','localhost','::1') or not puerto.isdigit() or puerto==cfg['DB_PORT']:
    raise SystemExit('Use otro puerto local en un servidor de pruebas vacío.')
args=parametros();args.update(host=host,port=puerto,dbname='postgres')
with psycopg.connect(**args,user=admin,password=secreto) as c:
    if c.execute("SELECT count(*) FROM pg_database WHERE datname NOT IN ('postgres','template0','template1')").fetchone()[0]:
        raise SystemExit('El servidor destino ya contiene bases de usuario. No se modifica.')
    if c.execute("SELECT count(*) FROM pg_roles WHERE rolname !~ '^pg_'").fetchone()[0]!=1:
        raise SystemExit('El servidor destino ya contiene roles de usuario. No se modifica.')
with TemporaryDirectory() as tmp:
    roles=Path(tmp)/'roles.sql';backup=Path(tmp)/'base.backup'
    crear_roles(usuario,clave,roles);crear(usuario,clave,backup)
    # En PostgreSQL 17 los GRANT conservan el otorgante original. Ejecutarlos
    # como ese administrador tras crearlo evita cambiar la procedencia del GRANT.
    texto=roles.read_text(encoding='utf-8')
    # El cluster limpio debe usar el mismo administrador bootstrap de la fuente.
    # Conserva ALTER ROLE (incluido SCRAM) y GRANT, omite solo el CREATE ya existente.
    if admin!=usuario:
        raise SystemExit('Inicialice el destino con el mismo administrador bootstrap que la fuente.')
    identificador='"'+admin.replace('"','""')+'"'
    texto='\n'.join(linea for linea in texto.splitlines() if linea.strip() not in ('CREATE ROLE '+admin+';','CREATE ROLE '+identificador+';'))
    posicion=re.search(r'^GRANT ',texto,re.M)
    if posicion:
        autorizacion='SET SESSION AUTHORIZATION '+psycopg.sql.Identifier(usuario).as_string()+';\n'
        texto=texto[:posicion.start()]+autorizacion+texto[posicion.start():]
    restauracion_roles=Path(tmp)/'roles_revisados.sql'
    with restauracion_roles.open('x',encoding='utf-8') as f:
        if os.name!='nt':os.fchmod(f.fileno(),0o600)
        f.write(texto)
    ejecutar_pg('psql' ,['-h',host,'-p',puerto,'-U',admin,'-d','postgres','--set','ON_ERROR_STOP=1','-f',str(restauracion_roles)],secreto)
    secreto=clave  # ALTER ROLE recuperó el SCRAM del administrador de la fuente.
    os.environ.update(DB_HOST=host,DB_PORT=puerto)
    base='migrival_restauracion_'+uuid4().hex[:10]
    reporte=restaurar_prueba(admin,secreto,backup,base)
    os.environ['DB_NAME']=base
    # Solo credenciales ficticias de los fixtures, no las de una empresa.
    sesion=iniciar('mv_t100_trabajador','Prueba_local70_Aq!29')
    self_modelo=Modelo(sesion)
    assert self_modelo.consultar('solicitudes')[0]
    with conexion(sesion.usuario,sesion.clave) as c:
        try:c.execute('SELECT * FROM migrival_app.cuenta')
        except psycopg.errors.InsufficientPrivilege:pass
        else:raise AssertionError('El rol restaurado no debe leer cuentas directamente')
resultado={'resultado':'OK','esperado':'Roles globales, SCRAM, datos, adjuntos y privilegios recuperados en otro servidor vacío',
           'real':'Restauración, firma de todas las tablas e inicio operativo correctos. Lectura directa rechazada.',
           'ajuste_bootstrap':'Solo se omitió CREATE ROLE del administrador existente. ALTER ROLE y GRANT se conservaron.', 'base_prueba':base,'firma':reporte['firma']}
out=Path(__file__).parent/'salida';out.mkdir(exist_ok=True)
(out/'globales.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2));print(json.dumps(resultado,ensure_ascii=False))
