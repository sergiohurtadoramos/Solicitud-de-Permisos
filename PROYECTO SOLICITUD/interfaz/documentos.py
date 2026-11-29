import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from datetime import datetime
from interfaz.componentes import Tabla


class Documentos(ttk.Frame):
    def __init__(self,parent,app,existentes=()):
        super().__init__(parent)
        self.app=app
        self.rutas=[]
        self.retirados=[]
        self.existentes=list(existentes)
        ttk.Label(self,text='Documentos adjuntos',style='Subtitulo.TLabel').pack(anchor='w',pady=6)
        ttk.Label(self,text='PDF, DOC, DOCX, JPG, JPEG y PNG. Archivos opcionales.').pack(anchor='w')
        self.tabla=Tabla(self)
        self.tabla.tree.configure(height=4)
        self.tabla.pack(fill='both',expand=True,pady=6)
        acciones=ttk.Frame(self)
        acciones.pack(fill='x')
        ttk.Button(acciones,text='Adjuntar archivo',command=self.adjuntar).pack(side='left',padx=4)
        ttk.Button(acciones,text='Retirar seleccionado',command=self.retirar).pack(side='left',padx=4)
        self.actualizar()

    def adjuntar(self):
        rutas=filedialog.askopenfilenames(parent=self.winfo_toplevel(),title='Seleccionar documentos',
                filetypes=[('Documentos admitidos','*.pdf *.doc *.docx *.jpg *.jpeg *.png')])
        for ruta in rutas:
            if ruta not in self.rutas:
                self.rutas.append(ruta)
        self.actualizar()

    def retirar(self):
        fila=self.tabla.seleccion()
        if not fila:
            return
        if fila.get('ruta'):
            self.rutas.remove(fila['ruta'])
        else:
            self.retirados.append(fila['id'])
        self.actualizar()

    def actualizar(self):
        filas=[r for r in self.existentes if r['id'] not in self.retirados]
        for ruta in self.rutas:
            path=Path(ruta)
            try:
                tamano=path.stat().st_size
            except OSError:
                tamano='No disponible'
            filas.append({'ruta':ruta,'nombre':path.name,'tipo':path.suffix.lower(),
                          'tamano':tamano,'incorporado_en':'Pendiente de guardar'})
        self.tabla.cargar(['nombre','tipo','tamano','incorporado_en'],filas)
