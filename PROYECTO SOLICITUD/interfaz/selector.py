"""Selector paginado de personas. La consulta siempre vuelve a PostgreSQL."""
import tkinter as tk
from tkinter import ttk
from interfaz.componentes import Tabla


class SelectorPersona(ttk.Frame):
    def __init__(self,parent,app,modelo,seccion,valor='',nombre='',bloqueado=False,excluir=None):
        super().__init__(parent)
        self.app=app
        self.modelo=modelo
        self.seccion=seccion
        self.valor=str(valor or '')
        self.excluir=excluir
        self.variable=tk.StringVar(value=nombre or self.valor)
        ttk.Entry(self,textvariable=self.variable,state='readonly').pack(side='left',fill='x',expand=True)
        if not bloqueado:
            ttk.Button(self,text='Buscar',command=self.abrir).pack(side='left',padx=6)
            if seccion=="supervisores":
                ttk.Button(self,text="Limpiar",command=self.limpiar).pack(side="left")

    def get(self):
        return self.valor

    def abrir(self):
        if self.app.ocupada:
            return
        win=tk.Toplevel(self)
        win.title('Seleccionar trabajador')
        win.geometry('850x520')
        win.minsize(620,380)
        win.transient(self.winfo_toplevel())
        win.grab_set()
        def devolver_foco(event):
            if event.widget is win:
                try:
                    padre=self.winfo_toplevel()
                    if isinstance(padre,tk.Toplevel) and padre.winfo_exists():
                        padre.grab_set()
                except tk.TclError:
                    pass
        win.bind('<Destroy>',devolver_foco)
        buscar=tk.StringVar()
        top=ttk.Frame(win,padding=12)
        top.pack(fill='x')
        ttk.Label(top,text='DNI, nombre o apellido').pack(side='left',padx=4)
        entry=ttk.Entry(top,textvariable=buscar,width=30)
        entry.pack(side='left',fill='x',expand=True,padx=6)
        tabla=Tabla(win)
        estado=tk.StringVar()
        offset=[0]
        def cargar(paso=0):
            if self.app.ocupada:
                return
            offset[0]=max(0,offset[0]+paso)
            query=buscar.get().strip()
            def mostrar(resultado):
                if not win.winfo_exists():
                    return
                filas=[r for r in resultado[1] if r['dni']!=self.excluir]
                tabla.cargar(['dni','nombre','area'],filas)
                estado.set(f"Página {offset[0]//200+1}. {len(filas)} resultados")
            self.app.ejecutar(lambda:self.modelo.consultar(self.seccion,query,offset=offset[0]),mostrar)
        def elegir():
            fila=tabla.seleccion()
            if fila:
                self.valor=fila['dni']
                self.variable.set(f"{fila['nombre']} ({fila['dni']})")
                win.destroy()
        ttk.Button(top,text='Buscar',command=lambda:(offset.__setitem__(0,0),cargar())).pack(side='left')
        entry.bind('<Return>',lambda _e:(offset.__setitem__(0,0),cargar()))
        pie=ttk.Frame(win,padding=12)
        pie.pack(side='bottom',fill='x')
        ttk.Label(pie,textvariable=estado).pack(side='left')
        for label,cmd in [('Anterior',lambda:cargar(-200)),('Siguiente',lambda:cargar(200)),('Seleccionar',elegir),('Cancelar',win.destroy)]:
            ttk.Button(pie,text=label,command=cmd).pack(side='left',padx=4)
        tabla.tree.bind('<Double-1>',lambda _e:elegir())
        tabla.pack(fill='both',expand=True,padx=12)
        entry.focus_set()
        cargar()


    def limpiar(self):
        self.valor=""
        self.variable.set("Sin supervisor")
