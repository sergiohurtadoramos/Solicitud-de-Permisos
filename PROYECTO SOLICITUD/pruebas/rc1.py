"""Regresiones RC1. Solo se ejecutan en migrival_100_pruebas con marca de pruebas."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
import csv,json,os,subprocess,sys,time,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import integracion as anterior
from config.database import conexion,llamar,parametros,configuracion,Sesion,ConfigError
from servicios.autenticacion import iniciar
from servicios.modelo import Modelo
from servicios.adjuntos import validar_bytes
from servicios.exportacion import exportar_reporte,seguro_csv
from servicios.respaldos import crear,restaurar_prueba,verificar_previo,tiempo_maximo,ejecutar_pg
from psycopg.types.json import Jsonb
import psycopg
A=Path(__file__).parent/'archivos'

class RC1(unittest.TestCase):
    setUpClass=classmethod(anterior.Integracion.setUpClass.__func__)
    datos=anterior.Integracion.datos
    nueva=anterior.Integracion.nueva
    obtener=anterior.Integracion.obtener

    def ficha(self,dni):
        d=dict(self.ger.consultar('trabajadores',dni)[1][0])
        d['telefonos']=[t for t in d['telefonos'].split(', ') if t]
        return d

    def trabajador(self,dni,nombres='Prueba RC1',activo=True):
        filas=self.ger.consultar('trabajadores',dni)[1]
        if filas:
            d=self.ficha(dni);d['activo']=activo
            self.ger.trabajador('modificar',d)
        else:
            self.ger.trabajador('crear',{'dni':dni,'nombres':nombres,'apellido_paterno':'Quispe','apellido_materno':'Núñez',
                'cargo':'Pruebas','area':'Control','fecha_ingreso':'2026-01-01','telefonos':[], 'activo':activo})

    def cuenta(self,usuario,dni,rol='TRABAJADOR',activo=True):
        self.ger.cuenta({'usuario':usuario,'dni':dni,'rol':rol,'activo':activo,'clave':anterior.CLAVE})
        return Modelo(iniciar(usuario,anterior.CLAVE)) if activo else None

    def adjuntar(self,codigo,nombre='sustento.pdf'):
        datos=(A/nombre).read_bytes();a=validar_bytes(nombre,datos)
        with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as c:
            return llamar(c,'sp_adjunto_guardar',(codigo,nombre,a.tipo,datos,None)).fetchone()['p_id']

    def test_27_desactivar_por_modificar(self):
        """Modificar activo=false y UPDATE directo no deshabilitan una cuenta activa."""
        ficha=self.ficha('50000002');ficha['activo']=False
        with self.assertRaisesRegex(Exception,'cuenta'):
            self.ger.trabajador('modificar',ficha)
        with self.assertRaises(Exception):
            with conexion(*self.admin) as c:c.execute("UPDATE migrival_demo.trabajador SET activo=false WHERE dni='50000002'")
        self.assertEqual(iniciar('mv_t100_gerencia',anterior.CLAVE).rol,'GERENCIA')

    def test_28_ultima_gerencia(self):
        """La última Gerencia no pierde acceso por desactivación ni cambio de rol."""
        for rol,activo in [('GERENCIA',False),('TRABAJADOR',True)]:
            with self.assertRaises(Exception):
                self.ger.cuenta({'usuario':'mv_t100_gerencia','dni':'50000002','rol':rol,'activo':activo,'clave':''})
        with self.assertRaises(Exception):
            with conexion(*self.admin) as c:c.execute("UPDATE migrival_app.cuenta SET activo=false WHERE usuario='mv_t100_gerencia'")
        self.assertTrue(self.ficha('50000002')['activo'])

    def test_29_altas_y_supervision(self):
        """Alta inactiva respetada y supervisor sin acceso no se asigna por error."""
        self.trabajador('79991001',activo=False)
        self.assertFalse(self.ficha('79991001')['activo'])
        with self.assertRaises(Exception):self.cuenta('mv_rc1_inactivo','79991001')
        self.ger.tipo('crear',{'nombre_tipo':'Alta inactiva RC1','requiere_gerencia':False,'descripcion':'','activo':False})
        self.assertFalse(self.ger.consultar('tipos','Alta inactiva RC1')[1][0]['activo'])
        self.trabajador('79991002')
        ficha=self.ficha('79991002');ficha['dni_supervisor']='50000002'
        with self.assertRaisesRegex(Exception,'supervisor'):
            self.ger.trabajador('modificar',ficha)
        ficha['dni_supervisor']='50000003';self.ger.trabajador('modificar',ficha)
        with self.assertRaises(Exception):self.cuenta('mv_t100_supervisor','50000003','TRABAJADOR')
        self.cuenta('mv_t100_supervisor','50000003','SUPERVISOR',False)
        try:
            with self.assertRaises(Exception):self.ger.trabajador('desactivar',{'dni':'50000003'})
        finally:self.cuenta('mv_t100_supervisor','50000003','SUPERVISOR')

    def test_30_anulacion_preserva_documentos(self):
        """Anular conserva código, titular, estado, motivo, autor, fecha y BYTEA."""
        cod=self.nueva();ident=self.adjuntar(cod);antes=self.obtener(cod)
        self.tra.anular(cod,antes['revision'],'Cambio de planificación')
        self.assertEqual(self.tra.consultar('solicitudes',cod)[1],[])
        fila=self.tra.consultar('solicitudes_anuladas',cod)[1][0]
        self.assertEqual((fila['estado'],fila['dni_trabajador']),('PEN','50000009'))
        self.assertTrue(fila['anulada']);self.assertEqual(fila['anulada_por'],'mv_t100_trabajador')
        self.assertEqual(fila['motivo_anulacion'],'Cambio de planificación');self.assertIsNotNone(fila['anulada_en'])
        with TemporaryDirectory() as t:
            p=Path(t)/'copia.pdf';self.tra.descargar(ident,p)
            self.assertEqual(p.read_bytes(),(A/'sustento.pdf').read_bytes())
        for operacion in (lambda:self.sup.decidir(cod,'Autorizado','No procede'),
                          lambda:self.adjuntar(cod),lambda:self.tra.ejecutar('sp_adjunto_eliminar',(ident,)),
                          lambda:self.tra.solicitud('modificar',self.datos(revision=fila['revision']),cod)):
            with self.assertRaises(Exception):operacion()
        with conexion(*self.admin) as c:
            audit=c.execute("SELECT count(*) AS n FROM migrival_app.auditoria WHERE entidad='migrival_app.anulacion' AND nuevo->>'codigo_solicitud'=%s",(cod,)).fetchone()['n']
            self.assertEqual(audit,1)
        self.assertEqual(self.tra.reporte(1,buscar=cod)[1],[])

    def test_31_anulacion_y_autorizacion_indebidas(self):
        """Sin motivo, versión incorrecta, repetición y acceso ajeno se rechazan."""
        cod=self.nueva();fila=self.obtener(cod)
        for quien,rev,motivo in [(self.otro,fila['revision'],'Ajeno'),(self.tra,9999,'Versión anterior'),(self.tra,fila['revision'],'')]:
            with self.assertRaises(Exception):quien.anular(cod,rev,motivo)
        self.tra.anular(cod,fila['revision'],'Retirado')
        with self.assertRaises(Exception):self.tra.anular(cod,fila['revision'],'Repetido')
        with self.assertRaises(Exception):
            with conexion(*self.admin) as c:c.execute('DELETE FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud=%s',(cod,))
        cod2=self.nueva(3);self.sup.decidir(cod2,'Autorizado','Primera revisión')
        with self.assertRaises(Exception):self.tra.anular(cod2,self.obtener(cod2)['revision'],'Tras decisión')

    def test_32_carrera_anular_decidir(self):
        """Una carrera entre anulación y decisión produce un solo resultado válido."""
        cod=self.nueva();rev=self.obtener(cod)['revision']
        def operar(n):
            try:
                self.tra.anular(cod,rev,'Carrera') if n==0 else self.sup.decidir(cod,'Autorizado','Carrera')
                return True
            except psycopg.Error:return False
        with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sum(pool.map(operar,[0,1])),1)
        with conexion(*self.admin) as c:
            cancel=c.execute('SELECT count(*) AS n FROM migrival_app.anulacion WHERE codigo_solicitud=%s',(cod,)).fetchone()['n']
            autoriz=c.execute('SELECT count(*) AS n FROM migrival_demo.autorizacion WHERE codigo_solicitud=%s',(cod,)).fetchone()['n']
            self.assertEqual(cancel+autoriz,1)

    def test_33_revocacion_serializada(self):
        """La revocación espera una operación autorizada y bloquea la siguiente."""
        import threading
        iniciado=threading.Event();liberar=threading.Event()
        def sesion_en_curso():
            with conexion(self.sup.sesion.usuario,self.sup.sesion.clave) as c:
                llamar(c,'sp_evento',('INICIO_SESION',));iniciado.set()
                self.assertTrue(liberar.wait(8))
        def revocar():self.cuenta('mv_t100_supervisor','50000003','SUPERVISOR',False)
        with ThreadPoolExecutor(max_workers=2) as pool:
            actual=pool.submit(sesion_en_curso);self.assertTrue(iniciado.wait(5));futuro=pool.submit(revocar)
            time.sleep(.1);self.assertFalse(futuro.done());liberar.set();actual.result();futuro.result()
        try:
            with self.assertRaises(Exception):self.sup.consultar('solicitudes')
            with self.assertRaises(Exception):iniciar('mv_t100_supervisor',anterior.CLAVE)
        finally:self.cuenta('mv_t100_supervisor','50000003','SUPERVISOR')

    def test_34_dos_administradores_concurrentes(self):
        """Dos bajas simultáneas conservan exactamente una Gerencia habilitada."""
        self.trabajador('79991004');otro=self.cuenta('mv_rc1_gerencia2','79991004','GERENCIA')
        def desactivar(n):
            try:
                usuario,dni=('mv_t100_gerencia','50000002') if n==0 else ('mv_rc1_gerencia2','79991004')
                # Administrador de prueba: demuestra la garantía de la rutina sin depender del login de quien pierde acceso.
                with conexion(*self.admin) as c:llamar(c,'sp_cuenta',(usuario,dni,'GERENCIA',None,None,False))
                return True
            except psycopg.Error:return False
        with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(sum(pool.map(desactivar,[0,1])),1)
        with conexion(*self.admin) as c:
            n=c.execute("SELECT count(*) AS n FROM migrival_app.cuenta u JOIN migrival_demo.trabajador t USING(dni) WHERE u.activo AND t.activo AND u.rol='GERENCIA'").fetchone()['n']
            self.assertEqual(n,1)
            llamar(c,'sp_cuenta',('mv_t100_gerencia','50000002','GERENCIA',None,None,True))
            llamar(c,'sp_cuenta',('mv_rc1_gerencia2','79991004','GERENCIA',None,None,False))

    def test_35_busquedas_con_tildes(self):
        """Código, DNI y nombres parciales coinciden sin tildes ni orden obligatorio."""
        self.trabajador('79991234','Carlos José');m=self.cuenta('mv_rc1_busqueda','79991234')
        cod=m.solicitud('crear',self.datos(dni_trabajador='79991234'))
        for buscar in [cod,cod.lower(),cod[-4:],'79991234','799912','Carlos','jose','Quispe','nunez','José Núñez','NUNEZ JOSE CARLOS']:
            filas=m.consultar('solicitudes',buscar)[1]
            self.assertTrue(any(f['codigo_solicitud']==cod for f in filas),buscar)
        fecha=m.consultar('solicitudes',cod)[1][0]['fecha_solicitud']
        filtradas=m.consultar('solicitudes','carlos jose',estado='PEN',desde=fecha,hasta=fecha)[1]
        self.assertTrue(any(f['codigo_solicitud']==cod for f in filtradas))
        self.assertEqual(len(filtradas),len({f['codigo_solicitud'] for f in filtradas}))
        self.assertEqual(self.tra.consultar('solicitudes',cod)[1],[])
        self.assertEqual(m.consultar('solicitudes','ZZ_NO_EXISTE_RC1')[1],[])
        self.assertTrue(self.ger.reporte(2,buscar=cod)[1])

    def test_36_permisos_y_rol_simulado(self):
        """Llamadas directas y una variable de rol falsificada no elevan privilegios."""
        falso=Modelo(Sesion(self.tra.sesion.usuario,self.tra.sesion.clave,self.tra.sesion.dni,'GERENCIA','Impostor'))
        with self.assertRaises(Exception):falso.tipo('crear',{'nombre_tipo':'Prohibido RC1','requiere_gerencia':False})
        with self.assertRaises(Exception):self.tra.ejecutar('sp_cuenta',('mv_intruso','50000009','GERENCIA',anterior.CLAVE,'falso',True))
        with self.assertRaises(Exception):
            with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as c:c.execute('SELECT * FROM migrival_app.anulacion')
        with conexion(*self.admin) as c:
            rutinas=c.execute("SELECT p.proname,p.prosecdef,p.proconfig,r.rolsuper,has_function_privilege('public',p.oid,'EXECUTE') AS publico FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_roles r ON r.oid=p.proowner WHERE n.nspname='migrival_app' AND p.prokind='p'").fetchall()
            self.assertTrue(all(p['prosecdef'] and p['rolsuper'] and not p['publico'] and any('search_path=pg_catalog' in v for v in p['proconfig']) for p in rutinas))

    def test_37_archivos_malformados_y_permisos(self):
        """PDF activo, DOC dañado y ZIP con entidades se rechazan sin guardar."""
        from zipfile import ZipFile
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject,NameObject,TextStringObject
        w=PdfWriter();w.add_blank_page(width=100,height=100)
        w._root_object[NameObject('/OpenAction')]=DictionaryObject({NameObject('/S'):NameObject('/JavaScript'),NameObject('/JS'):TextStringObject('app.alert(1)')})
        buf=BytesIO();w.write(buf)
        for name,data in [('activo.pdf',buf.getvalue()),('corrupto.doc',b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'+b'x'*30),('corrupto.png',b'\x89PNG\r\n\x1a\nxx')]:
            with self.assertRaises(ValueError):validar_bytes(name,data)
        b=BytesIO()
        with ZipFile(b,'w') as z:
            z.writestr('[Content_Types].xml','<Types/>')
            z.writestr('word/document.xml','<!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]><x>&e;</x>')
        with self.assertRaises(ValueError):validar_bytes('entidades.docx',b.getvalue())
        cod=self.nueva();ident=self.adjuntar(cod)
        with TemporaryDirectory() as t:
            with self.assertRaises(Exception):self.otro.descargar(ident,Path(t)/'ajeno.pdf')
            self.assertFalse((Path(t)/'ajeno.pdf').exists())

    def test_38_exportaciones_diez_reportes(self):
        """CSV y PDF de los diez reportes conservan filtros y escapan contenido."""
        self.assertTrue(seguro_csv('=1+2').startswith("'"))
        with TemporaryDirectory() as t:
            for n in range(1,11):
                for formato in ('csv','pdf'):
                    path=Path(t)/f'r{n}.{formato}'
                    exportar_reporte(self.tra,n,None,None,'NO_COINCIDE_RC1',path,formato)
                    self.assertTrue(path.is_file())
                    if formato=='pdf':self.assertTrue(path.read_bytes().startswith(b'%PDF-'))
            with self.assertRaises(ValueError):exportar_reporte(self.tra,1,None,None,'',Path(t)/'r1.csv','csv')

    def test_39_recuperacion_completa_y_copia_corrupta(self):
        """La recuperación verifica cuentas auditoría anulaciones y documentos retirados."""
        from uuid import uuid4
        cod=self.nueva();ident=self.adjuntar(cod);self.tra.ejecutar('sp_adjunto_eliminar',(ident,))
        self.tra.anular(cod,self.obtener(cod)['revision'],'Conservar baja documental')
        with TemporaryDirectory() as t:
            path=Path(t)/'copia.backup';crear(*self.admin,path)
            with self.assertRaises(ValueError):verificar_previo(path,self.admin[1])
            reporte=restaurar_prueba(*self.admin,path,'migrival_restauracion_'+uuid4().hex[:12])
            meta=verificar_previo(path,self.admin[1]);self.assertEqual(meta['firma'],reporte['firma'])
            self.assertGreater(reporte['firma']['anulacion'],0);self.assertGreater(reporte['firma']['cuenta'],0)
            path.write_bytes(path.read_bytes()[:-5]+b'rota!')
            with self.assertRaises(ValueError):verificar_previo(path,self.admin[1])
            with self.assertRaises(ValueError):restaurar_prueba(*self.admin,path,'migrival_restauracion_'+uuid4().hex[:12])

    def test_40_tiempo_y_error_controlados(self):
        """Tiempo configurable y fallo nativo controlado sin publicar credenciales."""
        for valor in ('abc','0','999999'):
            with mock.patch.dict(os.environ,{'BACKUP_TIMEOUT_SECONDS':valor}):
                with self.assertRaises(ValueError):tiempo_maximo()
        with mock.patch.dict(os.environ,{'BACKUP_TIMEOUT_SECONDS':'900'}):self.assertEqual(tiempo_maximo(),900)
        with mock.patch('servicios.respaldos.subprocess.run',side_effect=subprocess.TimeoutExpired('pg_dump',30)):
            with self.assertRaisesRegex(ValueError,'tiempo'):ejecutar_pg('pg_dump',[],self.admin[1])

    def test_41_tls_real(self):
        """TLS real acepta CA y nombre válidos, rechaza otra CA y nombre erróneo."""
        ca=os.environ.get('RC1_TLS_CA');otra=os.environ.get('RC1_TLS_OTRA_CA')
        if not ca or not otra:self.skipTest('Requiere servidor TLS de pruebas y RC1_TLS_CA/RC1_TLS_OTRA_CA.')
        with mock.patch.dict(os.environ,{'DB_HOST':'localhost','DB_SSLMODE':'verify-full','DB_SSLROOTCERT':ca}):
            with conexion(*self.admin) as c:
                self.assertTrue(c.execute('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()').fetchone()['ssl'])
            with TemporaryDirectory() as t:
                crear(*self.admin,Path(t)/'tls.backup')
            with mock.patch.dict(os.environ,{'DB_SSLROOTCERT':otra}):
                with self.assertRaises(psycopg.OperationalError):
                    with conexion(*self.admin):pass
            with mock.patch.dict(os.environ,{'DB_HOST':'127.0.0.1'}):
                with self.assertRaises(psycopg.OperationalError):
                    with conexion(*self.admin):pass

    def test_42_tls_configuracion_remota(self):
        """Se impide prefer remoto y no se omiten certificados inexistentes."""
        with mock.patch.dict(os.environ,{'DB_HOST':'servidor.ejemplo.invalid','DB_SSLMODE':'prefer'}):
            with self.assertRaises(ConfigError):parametros()
        with mock.patch.dict(os.environ,{'DB_SSLMODE':'verify-full','DB_SSLROOTCERT':'no_existe_rc1.crt'}):
            with self.assertRaises(ConfigError):parametros()

    def test_43_desconexion_real_con_rollback(self):
        """Terminar el backend antes del commit revierte solicitud, adjunto y folio."""
        codigo=None
        try:
            with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as c:
                pid=c.execute('SELECT pg_backend_pid() AS pid').fetchone()['pid']
                codigo=llamar(c,'sp_solicitud',('crear',Jsonb(self.datos()),None)).fetchone()['p_codigo']
                contenido=(A/'sustento.pdf').read_bytes()
                llamar(c,'sp_adjunto_guardar',(codigo,'sustento.pdf','pdf',contenido,None))
                with conexion(*self.admin) as admin:
                    self.assertTrue(admin.execute('SELECT pg_terminate_backend(%s) AS fin',(pid,)).fetchone()['fin'])
                c.commit()
        except psycopg.OperationalError:
            pass
        else:
            self.fail('La conexión terminada no debe confirmar')
        self.assertIsNotNone(codigo)
        self.assertEqual(self.tra.consultar('solicitudes_todas',codigo)[1],[])
        with conexion(*self.admin) as c:
            self.assertEqual(c.execute('SELECT count(*) AS n FROM migrival_app.adjunto WHERE codigo_solicitud=%s',(codigo,)).fetchone()['n'],0)
        nuevo=self.nueva();self.assertEqual(nuevo,codigo)

    def test_44_reintento_despues_de_commit(self):
        """Una nueva sesión observa el commit y no permite repetir su decisión."""
        codigo=self.nueva();self.sup.decidir(codigo,'Autorizado','Persistencia RC1')
        nueva=Modelo(iniciar('mv_t100_supervisor',anterior.CLAVE))
        with self.assertRaises(Exception):nueva.decidir(codigo,'Rechazado','Reintento')
        self.assertEqual(len(nueva.consultar('historial',codigo)[1]),1)
        self.assertEqual(self.obtener(codigo)['estado'],'AUT')

if __name__=='__main__':unittest.main(verbosity=2)
