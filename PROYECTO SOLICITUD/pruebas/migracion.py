"""Verifica 70 -> 100 -> RC1 en una base NUEVA y conserva toda la evidencia histórica."""
from pathlib import Path
from uuid import uuid4
from tempfile import TemporaryDirectory
import json,os,sys
import psycopg
from psycopg import sql
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config.database import conexion,llamar
from config.migraciones import aplicar
from servicios.autenticacion import hash_clave,iniciar
from servicios.modelo import Modelo
from servicios.respaldos import crear,restaurar_prueba,firma
from administrar import instalar
if os.environ.get('DB_NAME')!='migrival_100_pruebas' or os.environ.get('MIGRIVAL_PRUEBAS')!='SI':
    raise SystemExit('Requiere migrival_100_pruebas y MIGRIVAL_PRUEBAS=SI.')
base='migrival_migracion_'+uuid4().hex[:8];usuario='mv_mig_'+uuid4().hex[:8]
clave='Migracion_ficticia_Aq100!'
args=dict(host=os.environ['DB_HOST'],port=os.environ['DB_PORT'],user=os.environ['DB_USER'],password=os.environ['DB_PASSWORD'])
with psycopg.connect(**args,dbname='postgres',autocommit=True) as c:
    c.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(base)))
os.environ['DB_NAME']=base;r=Path(__file__).resolve().parents[1]
with conexion(args['user'],args['password']) as c:
    c.execute((r/'pruebas/00_datos_prueba.sql').read_text().replace('migrival_100_pruebas',base))
    for p in sorted((r/'sql').glob('0*.sql')):
        if p.name[:2]<'06':c.execute(p.read_text())
    llamar(c,'sp_cuenta',(usuario,'50000002','GERENCIA',clave,hash_clave(clave),True))
with TemporaryDirectory() as t:
    old=Path(t)/'setenta.backup';crear(args['user'],args['password'],old)
    restaurar_prueba(args['user'],args['password'],old,'migrival_restauracion_'+uuid4().hex[:10])
    with conexion(args['user'],args['password']) as c:
        for p in sorted((r/'sql').glob('0*.sql')):
            if '06'<=p.name[:2]<'09':c.execute(p.read_text())
    m=Modelo(iniciar(usuario,clave))
    from datetime import date
    m.solicitud('crear',{'dni_trabajador':'50000009','codigo_tipo':'1','asunto_motivo':'Documento conservado de 100 a RC1',
       'fecha_inicio':date.today().isoformat(),'fecha_fin':'','fecha_retorno':'','hora_salida':'','hora_entrada':'','lugar_destino':''},rutas=[r/'pruebas/archivos/sustento.pdf'])
    with conexion(args['user'],args['password']) as c:antes=firma(c)
    backup=Path(t)/'antesRC1.backup';crear(args['user'],args['password'],backup)
    restaurar_prueba(args['user'],args['password'],backup,'migrival_restauracion_'+uuid4().hex[:10])
    for _ in range(2):
        instalar(args['user'],args['password'],backup,actualizar=True)
        with conexion(args['user'],args['password']) as c:
            despues=firma(c)
            for k,v in antes.items():
                if k not in ('migracion','migracion_sha256'):assert despues[k]==v,k
    assert iniciar(usuario,clave).rol=='GERENCIA'
resultado={'resultado':'OK','esperado':'Conservar filas completas, cuentas, auditoría y documento de 100 al aplicar RC1 dos veces',
 'real':'Todas las firmas previas coinciden salvo la tabla de versiones. Cuenta existente inicia. Copias 70 y 100 restauradas realmente.',
 'base_aislada':base,'firma_previa':antes}
out=r/'pruebas/salida';out.mkdir(exist_ok=True)
(out/'migracion_resultado.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2));print(json.dumps(resultado,ensure_ascii=False))
