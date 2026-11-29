"""Selectores de fecha y hora estándar Tkinter. Fecha visible DD/MM/AAAA."""
import calendar
from datetime import date, datetime
import tkinter as tk
from tkinter import ttk

MESES=('Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre')


def a_fecha(valor):
    if valor is None or valor=='':
        return None
    if isinstance(valor,datetime):
        return valor.date()
    if isinstance(valor,date):
        return valor
    try:
        return date.fromisoformat(valor) if '-' in valor else datetime.strptime(valor,'%d/%m/%Y').date()
    except (ValueError,TypeError):
        raise ValueError("Seleccione una fecha válida en el calendario.") from None


class Calendario(tk.Toplevel):
    def __init__(self,parent,inicial,confirmar,opcional=True):
        super().__init__(parent)
        self.title("Seleccionar fecha")
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self.resizable(False,False)
        self.confirmar=confirmar
        self.inicial=a_fecha(inicial)
        actual=a_fecha(inicial) or date.today()
        self.mes=tk.StringVar(value=MESES[actual.month-1])
        self.anio=tk.IntVar(value=actual.year)
        cabecera=ttk.Frame(self,padding=12)
        cabecera.pack(fill='x')
        ttk.Button(cabecera,text='Anterior',command=lambda:self.mover(-1)).pack(side='left')
        combo=ttk.Combobox(cabecera,values=MESES,textvariable=self.mes,state='readonly',width=13)
        combo.pack(side='left',padx=8)
        combo.bind('<<ComboboxSelected>>',lambda _e:self.dibujar())
        year=ttk.Spinbox(cabecera,from_=1,to=9999,textvariable=self.anio,width=6,command=self.dibujar,wrap=True,state='readonly')
        year.pack(side='left')
        ttk.Button(cabecera,text='Siguiente',command=lambda:self.mover(1)).pack(side='left',padx=8)
        ttk.Label(self,text="Fecha seleccionada: "+(f'{self.inicial.day:02d}/{self.inicial.month:02d}/{self.inicial.year:04d}' if self.inicial else 'Sin fecha')).pack(anchor='w',padx=15)
        self.dias=ttk.Frame(self,padding=12)
        self.dias.pack()
        pie=ttk.Frame(self,padding=12)
        pie.pack(fill='x')
        ttk.Button(pie,text='Hoy',command=lambda:self.elegir(date.today())).pack(side='left')
        if opcional:
            ttk.Button(pie,text='Limpiar',command=lambda:self.elegir(None)).pack(side='left',padx=8)
        ttk.Button(pie,text='Cancelar',command=self.destroy).pack(side='right')
        self.bind('<Escape>',lambda _e:self.destroy())
        self.dibujar()

    def destroy(self):
        padre=self.master.winfo_toplevel()
        super().destroy()
        try:
            if isinstance(padre,tk.Toplevel) and padre.winfo_exists():
                padre.grab_set()
        except tk.TclError:
            pass

    def mover(self,paso):
        mes=MESES.index(self.mes.get())+1
        ordinal=self.anio.get()*12+mes-1+paso
        anio,mes0=divmod(ordinal,12)
        if 1<=anio<=9999:
            self.anio.set(anio)
            self.mes.set(MESES[mes0])
            self.dibujar()

    def dibujar(self):
        for child in self.dias.winfo_children():
            child.destroy()
        for col,label in enumerate(('Lu','Ma','Mi','Ju','Vi','Sá','Do')):
            ttk.Label(self.dias,text=label,anchor='center',width=5).grid(row=0,column=col,pady=5)
        anio=self.anio.get()
        mes=MESES.index(self.mes.get())+1
        for row,semana in enumerate(calendar.monthcalendar(anio,mes),1):
            for col,dia in enumerate(semana):
                if dia:
                    valor=date(anio,mes,dia)
                    ttk.Button(self.dias,text=str(dia),width=5,
                               style='Principal.TButton' if valor==self.inicial else 'TButton',
                               command=lambda v=valor:self.elegir(v)).grid(row=row,column=col,padx=2,pady=2)

    def elegir(self,valor):
        self.confirmar(valor)
        self.destroy()


class CampoFecha(ttk.Frame):
    def __init__(self,parent,valor=None,opcional=True):
        super().__init__(parent)
        self.valor=a_fecha(valor)
        self.variable=tk.StringVar(value=f'{self.valor.day:02d}/{self.valor.month:02d}/{self.valor.year:04d}' if self.valor else '')
        entry=ttk.Entry(self,textvariable=self.variable,state='readonly',width=14)
        entry.pack(side='left',fill='x',expand=True)
        entry.bind('<Button-1>',lambda _e:self.abrir())
        self.opcional=opcional
        ttk.Button(self,text='Calendario',command=self.abrir).pack(side='left',padx=(6,0))

    def abrir(self):
        Calendario(self,self.valor,self.set,self.opcional)

    def set(self,valor):
        self.valor=a_fecha(valor)
        self.variable.set(f'{self.valor.day:02d}/{self.valor.month:02d}/{self.valor.year:04d}' if self.valor else '')

    def get(self):
        return self.valor


class CampoHora(ttk.Frame):
    def __init__(self,parent,valor=''):
        super().__init__(parent)
        valor=str(valor or '')
        self.hora=tk.StringVar(value=valor[:2] if valor else '00')
        self.minuto=tk.StringVar(value=valor[3:5] if valor else '00')
        self.usar=tk.BooleanVar(value=bool(valor))
        ttk.Checkbutton(self,text='Indicar',variable=self.usar).pack(side='left')
        ttk.Spinbox(self,values=[f'{n:02d}' for n in range(24)],textvariable=self.hora,width=3,state='readonly',wrap=True).pack(side='left')
        ttk.Label(self,text=':').pack(side='left')
        ttk.Spinbox(self,values=[f'{n:02d}' for n in range(60)],textvariable=self.minuto,width=3,state='readonly',wrap=True).pack(side='left')

    def get(self):
        return f'{self.hora.get()}:{self.minuto.get()}' if self.usar.get() else ''
