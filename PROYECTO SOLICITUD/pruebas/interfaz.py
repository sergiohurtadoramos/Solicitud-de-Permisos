"""Prueba con controles reales sobre un escritorio existente. Solo datos ficticios.
Acepta las confirmaciones automáticamente. Ejecutar después de integracion y ampliadas.
"""
from pathlib import Path
import os, subprocess, sys, time, json
from datetime import date
from PIL import ImageGrab
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config.database import configuracion
if configuracion()["DB_NAME"]!="migrival_100_pruebas" or os.environ.get("MIGRIVAL_PRUEBAS")!="SI":
    raise SystemExit("Solo se permite migrival_100_pruebas con MIGRIVAL_PRUEBAS=SI.")
r=Path(__file__).resolve().parents[1]
os.chdir(r.parent)
out=r/"pruebas/salida/capturas";out.mkdir(parents=True,exist_ok=True)
import tkinter as tk
from tkinter import messagebox,filedialog,ttk
from interfaz.aplicacion import Aplicacion
from interfaz.componentes import Formulario,Tabla
from interfaz.fechas import Calendario,CampoFecha,CampoHora
from servicios.modelo import REPORTES
errors=[];noticias=[];checks=[]
messagebox.showerror=lambda *a,**k:errors.append(a)
messagebox.showinfo=lambda *a,**k:noticias.append(a)
messagebox.askyesno=lambda *a,**k:True
app=Aplicacion()
def esperar():
    fin=time.monotonic()+30
    while time.monotonic()<fin:
        app.update();time.sleep(.02)
        if not app.ocupada:
            app.update();return
    raise AssertionError('Operación Tkinter sin terminar')
def foto(nombre,ventana=None):
    app.update();ventana=ventana or app
    box=(ventana.winfo_rootx(),ventana.winfo_rooty(),ventana.winfo_rootx()+ventana.winfo_width(),ventana.winfo_rooty()+ventana.winfo_height())
    ImageGrab.grab(bbox=box,**({'xdisplay':os.environ['DISPLAY']} if os.name!='nt' else {})).save(out/(nombre+'.png'))
def login(rol):
    app.usuario.set('mv_t100_'+rol);app.clave.set('Prueba_local70_Aq!29');app.entrar();esperar()
def form():
    f=next(w for w in app.winfo_children() if isinstance(w,Formulario))
    app.update()
    assert f.boton.winfo_ismapped() and f.boton.winfo_height()>=f.boton.winfo_reqheight()
    return f
def recorrer(w):
    for c in w.winfo_children():
        yield c;yield from recorrer(c)
def seleccionar_primero():
    rows=app.tabla.tree.get_children();assert rows;app.tabla.tree.selection_set(rows[0])
try:
    app.geometry('1250x760');app.update();foto('01_acceso')
    app.configurar();f=form()
    assert 'DB_SSLROOTCERT' in f.variables and 'BACKUP_TIMEOUT_SECONDS' in f.variables
    foto('15_configuracion_tls',f)
    f.boton.invoke();app.update();assert not f.winfo_exists()
    texto=(r/'.env').read_text()
    assert 'DB_SSLROOTCERT=' in texto and 'PG_BIN=' in texto and 'Prueba_local' not in texto
    (r/'.env').unlink()
    checks.append('Configuración conserva campos TLS y herramientas sin guardar la contraseña')
    login('gerencia');assert app.sesion.rol=='GERENCIA';foto('02_inicio')
    for sec in ('trabajadores','tipos','solicitudes','autorizaciones','reportes','cuentas','auditoria','diagnostico'):
        app.mostrar(sec);esperar();assert hasattr(app,'tabla');checks.append('Gerencia abre '+sec)
        if sec=='reportes':
            for nombre in REPORTES:
                app.reporte_num.set(nombre);app.nueva_busqueda();esperar();assert app.tabla.tree['columns']
            foto('08_reportes')
        elif sec=='trabajadores':foto('03_trabajadores')
        elif sec=='auditoria':foto('09_auditoria')
        elif sec=='diagnostico':foto('10_diagnostico')
    app.mostrar('trabajadores');esperar();app.abrir_formulario('crear');esperar();f=form()
    for k,v in {'dni':'79990012','nombres':'Prueba interfaz','apellido_paterno':'Control','apellido_materno':'Grafico','cargo':'Auxiliar','area':'Pruebas','fecha_ingreso':'2026-01-02','telefonos':'987650004'}.items():
        f.variables[k].set(v)
    assert isinstance(f.variables['fecha_ingreso'],CampoFecha)
    f.variables['dni_supervisor'].abrir();esperar()
    picker=next(w for w in f.variables['dni_supervisor'].winfo_children() if isinstance(w,tk.Toplevel))
    assert any(isinstance(c,Tabla) for c in picker.winfo_children());foto('04_selector',picker);picker.destroy();assert f.grab_current()==f
    f.boton.invoke();esperar();assert not f.winfo_exists()
    app.buscar.set('79990012');app.nueva_busqueda();esperar();assert len(app.tabla.filas)==1
    seleccionar_primero();app.cambiar_registro('eliminar');esperar();assert not app.tabla.filas
    checks.append('CRUD trabajador desde controles y selector remoto')
    app.logout();esperar();login('trabajador');app.mostrar('solicitudes');esperar()
    assert all(r['dni_trabajador']=='50000009' for r in app.tabla.filas)
    app.abrir_formulario('crear');esperar();f=form()
    selector=f.variables['fecha_inicio'];selector.abrir();app.update()
    cal=next(w for w in selector.winfo_children() if isinstance(w,Calendario))
    cal.anio.set(2024);cal.mes.set('Febrero');cal.dibujar();app.update()
    assert any(c.cget('text')=='29' for c in cal.dias.winfo_children() if isinstance(c,ttk.Button))
    cal.mover(1);assert cal.mes.get()=='Marzo';cal.mover(-1);foto('05_calendario',cal)
    next(c for c in cal.dias.winfo_children() if isinstance(c,ttk.Button) and c.cget('text')=='29').invoke()
    assert selector.get()==date(2024,2,29);assert f.grab_current()==f;selector.set(date(2026,11,20))
    f.variables['fecha_fin'].abrir();app.update();cal=next(w for w in f.variables['fecha_fin'].winfo_children() if isinstance(w,Calendario))
    next(c for c in recorrer(cal) if isinstance(c,ttk.Button) and c.cget('text')=='Limpiar').invoke()
    assert f.variables['fecha_fin'].get() is None
    assert isinstance(f.variables['hora_salida'],CampoHora)
    f.variables['hora_salida'].usar.set(True);f.variables['hora_salida'].hora.set('08');f.variables['hora_salida'].minuto.set('30')
    f.variables['codigo_tipo'].set(f.campos[1]['opciones']['1'])
    f.widgets['asunto_motivo'].insert('1.0','Sustento de prueba desde la interfaz gráfica')
    for ext in ('pdf','docx','jpg'):
        f.documentos.rutas.append(str((r/('pruebas/archivos/sustento.'+ext)).resolve()))
    f.documentos.actualizar();foto('06_solicitud_adjuntos',f)
    f.boton.invoke();esperar();assert not f.winfo_exists()
    codigo=noticias[-1][1].split('Código ')[-1]
    app.buscar.set(codigo);app.nueva_busqueda();esperar();assert len(app.tabla.filas)==1
    seleccionar_primero();app.detalle();esperar()
    detalle=next(w for w in app.winfo_children() if isinstance(w,tk.Toplevel))
    docs=next(w for w in detalle.winfo_children() if isinstance(w,Tabla));assert len(docs.filas)==3
    docs.tree.selection_set(docs.tree.get_children()[0]);dest=(r/'pruebas/salida/descarga_interfaz.pdf').resolve();dest.unlink(missing_ok=True)
    filedialog.asksaveasfilename=lambda **_k:str(dest)
    next(c for c in detalle.winfo_children() if isinstance(c,ttk.Button)).invoke();esperar();assert dest.read_bytes().startswith(b'%PDF-')
    foto('07_detalle',detalle);detalle.destroy();checks.append('Calendario bisiesto, mes, limpieza, HH:MM, carga y descarga real de tres adjuntos')
    app.abrir_formulario('crear');esperar();f=form()
    f.variables['codigo_tipo'].set(f.campos[1]['opciones']['1'])
    f.widgets['asunto_motivo'].insert('1.0','Solicitud para comprobar anulación RC1')
    f.documentos.rutas.append(str((r/'pruebas/archivos/sustento.pdf').resolve()));f.documentos.actualizar()
    f.boton.invoke();esperar();cod_anulado=noticias[-1][1].split('Código ')[-1]
    app.buscar.set(cod_anulado);app.nueva_busqueda();esperar();seleccionar_primero()
    app.anular_solicitud();f=form();f.widgets['motivo_anulacion'].insert('1.0','Cambio de planificación de prueba')
    foto('13_anulacion',f);f.boton.invoke();esperar()
    app.filtro_anuladas.set('Anuladas');app.nueva_busqueda();esperar()
    assert len(app.tabla.filas)==1 and app.tabla.filas[0]['anulada'];foto('14_archivo_anuladas')
    seleccionar_primero();app.detalle();esperar()
    detalle=next(w for w in app.winfo_children() if isinstance(w,tk.Toplevel))
    docs=next(w for w in detalle.winfo_children() if isinstance(w,Tabla));assert len(docs.filas)==1
    detalle.destroy();checks.append('Anulación desde controles y consulta del archivo con documento conservado')
    # Resize root at desktop resolutions and simulate font scaling, not Windows DPI.
    for width,height in ((1024,768),(1366,768),(1920,1080)):
        app.geometry(f'{width}x{height}');app.update()
        for factor in (1,1.25,1.5):
            app.tk.call('tk','scaling',factor*96/72)
            app.mostrar('reportes');esperar()
            assert app.tabla.tree.winfo_width()>100
            for c in recorrer(app.contenido):
                if isinstance(c,ttk.Button) and c.cget('text') in ('Anterior','Siguiente'):
                    assert c.winfo_height()>=c.winfo_reqheight(),(width,factor,c.cget('text'),'altura recortada')
            for c in recorrer(app.acciones_registro):
                if isinstance(c,ttk.Button):
                    assert c.winfo_rootx()+c.winfo_width()<=app.winfo_rootx()+app.winfo_width(),(width,factor,c.cget('text'))
            checks.append(f'Dimensión Tk {width}x{height} escala simulada {factor}')
        foto(f'11_resolucion_{width}')
    app.tk.call('tk','scaling',96/72);app.geometry('1250x760')
    app.logout();esperar();login('supervisor');app.mostrar('autorizaciones');esperar();assert app.tabla.filas
    app.buscar.set(codigo);app.nueva_busqueda();esperar();assert len(app.tabla.filas)==1
    seleccionar_primero();app.decision();f=form();f.variables['resultado'].set('Autorizar');f.widgets['observacion'].insert('1.0','Revisado en prueba gráfica');foto('12_decision',f);f.boton.invoke();esperar();assert not f.winfo_exists();foto('12_supervisor')
    app.logout();esperar();assert app.sesion is None;checks.append('Supervisor decide desde formulario y cierra sesión')
    if errors:raise AssertionError(errors)
    (r/'pruebas/salida/interfaz_resultado.json').write_text(json.dumps({'resultado':'OK','comprobaciones':checks,'capturas':'Linux Tk real con datos ficticios. Escala de fuentes simulada. Windows DPI pendiente.'},indent=2,ensure_ascii=False))
    print('\n'.join(checks));print('INTERFAZ OK')
finally:
    app.ocupada=False;app.salir()
