from datetime import date, datetime, time
import tkinter as tk
from tkinter import ttk

ETIQUETAS = {
    "codigo_solicitud": "Código", "dni_trabajador": "DNI del trabajador", "nombre_tipo": "Tipo de permiso",
    "asunto_motivo": "Motivo", "dni_supervisor": "DNI del supervisor", "dni_autorizador": "DNI del responsable",
    "codigo_tipo": "Código de tipo", "requiere_gerencia": "Requiere Gerencia", "siguiente_nivel": "Revisión pendiente",
    "anulada": "Anulada", "anulada_por": "Anulada por", "anulada_en": "Fecha de anulación", "motivo_anulacion": "Motivo de anulación", "revisada": "Tiene decisiones", "revision": "Versión", "activo": "Activo",
}
ESTADOS = {"PEN": "Pendiente", "AUT": "Autorizado", "REC": "Rechazado"}


def etiqueta(campo):
    return ETIQUETAS.get(campo, campo.replace("_", " ").capitalize())


def texto(valor):
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, time):
        return valor.strftime("%H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return ESTADOS.get(str(valor), str(valor))


def valor_formulario(valor):
    if isinstance(valor, time):
        return valor.strftime("%H:%M")
    return str(valor) if valor is not None else ""


def distribuir(frame):
    """Reparte controles en las filas que permita el ancho disponible."""
    hijos=list(frame.winfo_children())
    for child in hijos:
        child.pack_forget()
    ultima=[None]
    def adaptar(event):
        anchos=[w.winfo_reqwidth()+10 for w in hijos]
        fila=col=ocupado=0
        posiciones=[]
        for ancho in anchos:
            if ocupado and ocupado+ancho>event.width:
                fila+=1;col=0;ocupado=0
            posiciones.append((fila,col))
            ocupado+=ancho;col+=1
        if posiciones==ultima[0]:
            return
        ultima[0]=posiciones
        for child,(fila,col) in zip(hijos,posiciones):
            child.grid(row=fila,column=col,sticky="w",padx=(0,10),pady=3)
    frame.bind("<Configure>",adaptar)


class Tabla(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.filas = []
        self.tree = ttk.Treeview(self, show="headings", selectmode="browse")
        vertical = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        horizontal = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        for tag, color in (("PEN", "#fff3d6"), ("AUT", "#e2f3e9"), ("REC", "#fce7e5"), ("ANU", "#e5e5e5")):
            self.tree.tag_configure(tag, background=color)

    def cargar(self, columnas, filas):
        self.filas = filas
        self.tree.delete(*self.tree.get_children())
        self.tree["columns"] = columnas
        for col in columnas:
            ancho = 250 if col in ("trabajador", "responsable", "asunto_motivo", "nombre") else 145
            self.tree.heading(col, text=etiqueta(col))
            self.tree.column(col, width=ancho, minwidth=90, stretch=False)
        for i, fila in enumerate(filas):
            self.tree.insert("", "end", iid=str(i), values=[texto(fila.get(c)) for c in columnas],
                             tags=("ANU" if fila.get("anulada") else fila.get("estado", ""),))

    def seleccion(self):
        ids = self.tree.selection()
        return self.filas[int(ids[0])] if ids else None


class Formulario(tk.Toplevel):
    """Formulario de datos con desplazamiento y guardado asíncrono del controlador."""
    def __init__(self, app, titulo, campos, guardar, adjuntos=None):
        super().__init__(app)
        self.app = app
        self.title(titulo)
        alto=max(330,min(750,190+((len(campos)+1)//2)*100+(270 if adjuntos is not None else 0)))
        self.geometry(f"{min(980,app.winfo_screenwidth()-50)}x{min(alto,app.winfo_screenheight()-70)}")
        self.minsize(640,min(470,alto))
        self.transient(app)
        self.grab_set()
        self.variables = {}
        self.documentos = None
        self.cajas = []
        self.widgets = {}
        self.campos = campos
        self.guardar_callback = guardar
        self.configure(background="#f3f7f5")
        ttk.Label(self, text=titulo, style="Titulo.TLabel").pack(anchor="w", padx=24, pady=(20, 4))
        ayuda="* Obligatorio. Otros campos opcionales."
        if any(c['id'].startswith('fecha_') for c in campos):
            ayuda+=" Fechas con calendario."
        if any(c['id'].startswith('hora_') for c in campos):
            ayuda+=" Horas HH:MM."
        ttk.Label(self,text=ayuda).pack(anchor="w",padx=24,pady=(0,12))
        zona = ttk.Frame(self)
        canvas = tk.Canvas(zona, highlightthickness=0, background="#f3f7f5")
        barra = ttk.Scrollbar(zona, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=barra.set)
        canvas.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        interior = ttk.Frame(canvas)
        ventana = canvas.create_window((0, 0), window=interior, anchor="nw")
        interior.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(ventana, width=e.width))
        for index, campo in enumerate(campos):
            key = campo["id"]
            caja = ttk.Frame(interior, padding=(3, 5, 12, 7))
            caja.grid(row=index // 2, column=index % 2, sticky="nsew")
            self.cajas.append(caja)
            ttk.Label(caja, text=campo["label"], wraplength=340).pack(anchor="w", pady=(0, 5))
            tipo = campo.get("tipo", "texto")
            initial = campo.get("valor", "")
            if key.startswith("fecha_"):
                from interfaz.fechas import CampoFecha
                variable = CampoFecha(caja, initial, opcional=not campo["label"].endswith("*"))
                widget = variable
            elif key.startswith("hora_"):
                from interfaz.fechas import CampoHora
                variable = CampoHora(caja, initial)
                widget = variable
            elif tipo == "persona":
                from interfaz.selector import SelectorPersona
                variable = SelectorPersona(caja,app,app.modelo,campo.get("consulta","catalogo_trabajadores"),
                    initial,campo.get("nombre",""),campo.get("bloqueado",False),campo.get("excluir"))
                widget = variable
            elif tipo == "booleano":
                variable = tk.BooleanVar(value=bool(initial))
                widget = ttk.Checkbutton(caja, variable=variable, text="Sí")
            elif tipo == "largo":
                variable = None
                widget = tk.Text(caja, height=3, wrap="word", font=(app.fuente, 10), width=1, relief="solid", borderwidth=1)
                widget.insert("1.0", valor_formulario(initial))
            else:
                variable = tk.StringVar(value=valor_formulario(initial))
                if tipo == "opciones":
                    opciones = campo["opciones"]
                    initial_str = valor_formulario(initial)
                    variable.set(opciones.get(initial_str, ""))
                    widget = ttk.Combobox(caja, textvariable=variable, values=list(opciones.values()), state="readonly")
                else:
                    widget = ttk.Entry(caja, textvariable=variable, show="*" if tipo == "clave" else "")
            widget.pack(fill="x")
            if campo.get("bloqueado") and tipo!="persona":
                widget.configure(state="disabled")
            self.variables[key] = variable
            self.widgets[key] = widget
        if adjuntos is not None:
            from interfaz.documentos import Documentos
            self.documentos = Documentos(interior,app,adjuntos)
            self.documentos.grid(row=(len(campos)+1)//2,column=0,columnspan=2,sticky="ew",pady=12)
        def redimensionar(event):
            columnas=1 if event.width<760 else 2
            interior.columnconfigure(1,weight=1 if columnas==2 else 0)
            for i,caja in enumerate(self.cajas):
                caja.grid(row=i//columnas,column=i%columnas,sticky="nsew")
            if self.documentos:
                self.documentos.grid(row=(len(campos)+columnas-1)//columnas,column=0,columnspan=columnas,sticky="ew")
        interior.bind("<Configure>",lambda _e:canvas.configure(scrollregion=canvas.bbox("all")))
        def adaptar(event):
            canvas.itemconfigure(ventana,width=event.width)
            redimensionar(event)
        canvas.bind("<Configure>",adaptar)
        self.bind("<MouseWheel>",lambda e:canvas.yview_scroll(-1 if e.delta>0 else 1,"units"))
        self.bind("<Button-4>",lambda _e:canvas.yview_scroll(-1,"units"))
        self.bind("<Button-5>",lambda _e:canvas.yview_scroll(1,"units"))
        interior.columnconfigure(0, weight=1, uniform="campo")
        interior.columnconfigure(1, weight=1, uniform="campo")
        botones = ttk.Frame(self, padding=20)
        botones.pack(side="bottom",fill="x")
        ttk.Button(botones, text="Cancelar", command=self.destroy).pack(side="right", padx=(8, 0))
        self.boton = ttk.Button(botones, text="Guardar", command=self.enviar, style="Principal.TButton")
        self.boton.pack(side="right")
        zona.pack(fill="both",expand=True,padx=22)

    def datos(self):
        datos = {}
        for campo in self.campos:
            key = campo["id"]
            variable = self.variables[key]
            if campo.get("tipo") == "largo":
                valor = self.widgets[key].get("1.0", "end").strip()
            else:
                valor = variable.get()
            if campo.get("tipo") == "opciones":
                valor = next((k for k, v in campo["opciones"].items() if v == valor), "")
            datos[key] = valor
        return datos

    def enviar(self):
        self.guardar_callback(self.datos(), self)
