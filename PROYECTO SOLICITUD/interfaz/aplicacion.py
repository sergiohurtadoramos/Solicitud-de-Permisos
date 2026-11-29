from concurrent.futures import ThreadPoolExecutor
from datetime import date
from queue import Empty, Queue
import tkinter as tk
from tkinter import ttk, messagebox, font, filedialog

from config.database import carpeta, configuracion, mensaje_error
from servicios.autenticacion import iniciar, cerrar
from servicios.modelo import Modelo, REPORTES
from interfaz.componentes import Formulario, Tabla, etiqueta, texto, distribuir
from interfaz.fechas import CampoFecha
from servicios.registro import error_tecnico


class Aplicacion(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MIGRIVAL V1.0 RC1 — SISTEMA DE GESTIÓN DE PERMISOS")
        self.geometry(f"{min(1250,self.winfo_screenwidth()-30)}x{min(790,self.winfo_screenheight()-70)}")
        self.minsize(900, 600)
        self.configure(background="#f3f7f5")
        self.sesion = None
        self.modelo = None
        self.cerrada = False
        self.ocupada = False
        self.executor = ThreadPoolExecutor(max_workers=2)
        self.cola = Queue()
        self.estado = tk.StringVar(value="Bienvenido a Migrival")
        self.protocol("WM_DELETE_WINDOW", self.salir)
        familias = {nombre.lower() for nombre in font.families(self)}
        self.fuente = "Segoe UI" if "segoe ui" in familias else "Arial"
        self.estilo()
        self.login()
        self.after(60, self.procesar)

    def estilo(self):
        estilo = ttk.Style(self)
        estilo.theme_use("clam")
        estilo.configure(".", font=(self.fuente, 10), background="#f3f7f5", foreground="#173a32")
        estilo.configure("TButton", padding=(12, 8), borderwidth=1)
        estilo.configure("Principal.TButton", background="#146554", foreground="white")
        estilo.map("Principal.TButton", background=[("active", "#104e41"), ("disabled", "#b9c6c0")])
        estilo.configure("Titulo.TLabel", font=(self.fuente, 22, "bold"))
        estilo.configure("Subtitulo.TLabel", font=(self.fuente, 12, "bold"))
        estilo.configure("Treeview", background="white", fieldbackground="white", rowheight=32)
        estilo.configure("Treeview.Heading", background="#e6eee8", font=(self.fuente, 10, "bold"), padding=8)
        estilo.configure("TEntry", padding=7)
        estilo.configure("TCombobox", padding=6)

    def report_callback_exception(self, _tipo, error, _tb):
        error_tecnico(error,"evento_interfaz")
        messagebox.showerror("Migrival", mensaje_error(error), parent=self)

    def limpiar(self):
        for child in self.winfo_children():
            child.destroy()

    def ejecutar(self, trabajo, exito, fallo=None):
        if self.ocupada or self.cerrada:
            return
        self.ocupada = True
        self.estado.set("Procesando…")
        futuro = self.executor.submit(trabajo)
        futuro.add_done_callback(lambda f: self.cola.put((f, exito, fallo)))

    def procesar(self):
        if self.cerrada:
            return
        try:
            futuro, exito, fallo = self.cola.get_nowait()
        except Empty:
            pass
        else:
            self.ocupada = False
            try:
                resultado = futuro.result()
            except Exception as error:
                error_tecnico(error,getattr(self,"seccion","acceso"))
                self.estado.set("Operación sin completar")
                if fallo:
                    fallo(error)
                else:
                    messagebox.showerror("Migrival", mensaje_error(error), parent=self)
            else:
                self.estado.set("Operación completada")
                exito(resultado)
        self.after(60, self.procesar)

    def login(self):
        self.limpiar()
        self.sesion = None
        self.modelo = None
        contenedor = ttk.Frame(self, padding=36)
        contenedor.place(relx=.5, rely=.45, anchor="center", width=480)
        ttk.Label(contenedor, text="MIGRIVAL", style="Titulo.TLabel").pack(anchor="w", pady=(0, 5))
        ttk.Label(contenedor, text="Sistema de gestión de permisos | V1.0 RC1").pack(anchor="w", pady=(0, 26))
        self.usuario = tk.StringVar()
        self.clave = tk.StringVar()
        self.intentos = 0
        self.espera_hasta = 0
        for nombre, variable, secreto in (("Usuario", self.usuario, False), ("Contraseña", self.clave, True)):
            ttk.Label(contenedor, text=nombre).pack(anchor="w", pady=(6, 5))
            entry = ttk.Entry(contenedor, textvariable=variable, show="*" if secreto else "")
            entry.pack(fill="x")
            entry.bind("<Return>", lambda _e: self.entrar())
            if not secreto:
                entry.focus_set()
            else:
                mostrar = tk.BooleanVar(value=False)
                self.mostrar_clave=mostrar
                ttk.Checkbutton(contenedor,text="Mostrar contraseña",variable=mostrar,
                    command=lambda w=entry: w.configure(show="" if mostrar.get() else "*")).pack(anchor="w",pady=4)
        ttk.Button(contenedor, text="Iniciar sesión", style="Principal.TButton", command=self.entrar).pack(fill="x", pady=(22, 10))
        ttk.Button(contenedor, text="Configurar conexión", command=self.configurar).pack(fill="x")
        ttk.Label(contenedor, textvariable=self.estado, wraplength=400).pack(anchor="w", pady=(18, 0))

    def entrar(self):
        user, password = self.usuario.get().strip(), self.clave.get()
        import time
        if time.monotonic()<self.espera_hasta:
            self.estado.set("Espere 30 segundos antes de volver a intentar.")
            return
        def fallo(error):
            self.intentos+=1
            if self.intentos>=5:
                self.espera_hasta=time.monotonic()+30
                self.intentos=0
            messagebox.showerror("Acceso",mensaje_error(error),parent=self)
        self.ejecutar(lambda: iniciar(user, password), self.recibir_sesion,fallo)

    def recibir_sesion(self, sesion):
        self.clave.set("")
        self.sesion = sesion
        self.modelo = Modelo(sesion)
        self.limpiar()
        lado = tk.Frame(self, background="#123b32", width=205)
        lado.pack(side="left", fill="y")
        lado.pack_propagate(False)
        tk.Label(lado, text="MIGRIVAL", background="#123b32", foreground="white",
                 font=(self.fuente, 19, "bold")).pack(anchor="w", padx=20, pady=(25, 7))
        tk.Label(lado, text=sesion.nombre, wraplength=168, justify="left", background="#123b32",
                 foreground="#d7ede0", font=(self.fuente, 10)).pack(anchor="w", padx=20)
        tk.Label(lado, text=sesion.rol.capitalize(), background="#123b32", foreground="#aad1bf",
                 font=(self.fuente, 9)).pack(anchor="w", padx=20, pady=(6, 22))
        opciones = [("Inicio", "inicio"), ("Trabajadores" if sesion.rol != "TRABAJADOR" else "Mis datos", "trabajadores"),
                    ("Tipos de permiso", "tipos"), ("Solicitudes", "solicitudes")]
        if sesion.rol in ("SUPERVISOR", "GERENCIA"):
            opciones.append(("Autorizaciones", "autorizaciones"))
        opciones.append(("Reportes", "reportes"))
        if sesion.rol == "GERENCIA":
            opciones.extend([("Cuentas", "cuentas"), ("Auditoría", "auditoria"), ("Diagnóstico", "diagnostico")])
        ttk.Button(lado,text="Cerrar sesión",command=self.logout).pack(side="bottom",fill="x",padx=15,pady=18)
        navegacion=tk.Canvas(lado,background="#123b32",highlightthickness=0,width=180)
        barra=ttk.Scrollbar(lado,orient="vertical",command=navegacion.yview)
        navegacion.configure(yscrollcommand=barra.set)
        barra.pack(side="right",fill="y")
        navegacion.pack(fill="both",expand=True)
        menu=tk.Frame(navegacion,background="#123b32")
        item=navegacion.create_window((0,0),window=menu,anchor="nw")
        menu.bind("<Configure>",lambda _e:navegacion.configure(scrollregion=navegacion.bbox("all")))
        navegacion.bind("<Configure>",lambda e:navegacion.itemconfigure(item,width=e.width))
        for texto_opcion, seccion in opciones:
            tk.Button(menu, text=texto_opcion, command=lambda s=seccion: self.mostrar(s),
                      background="#204f43", activebackground="#306b58", foreground="white",
                      activeforeground="white", relief="flat", anchor="w",
                      font=(self.fuente, 10), padx=14, pady=8).pack(fill="x", padx=12, pady=3)
        self.contenido = ttk.Frame(self, padding=(25, 22))
        ttk.Label(self,textvariable=self.estado,padding=(15,6)).pack(side="bottom",fill="x")
        self.contenido.pack(side="top",fill="both",expand=True)
        self.mostrar("inicio")

    def configurar(self):
        if self.ocupada:
            return
        cfg = configuracion()
        campos = [{"id": k, "label": nombre, "valor": cfg[k]} for k, nombre in (
            ("DB_HOST", "Servidor"), ("DB_PORT", "Puerto"), ("DB_NAME", "Base de datos"),
            ("DB_SCHEMA", "Esquema"), ("DB_SSLMODE", "Modo SSL"), ("DB_SSLROOTCERT","CA de confianza para TLS"),
            ("DB_SSLCERT","Certificado cliente opcional"),("DB_SSLKEY","Clave privada cliente opcional"),("DB_SSLCRL","Lista de revocación opcional"),
            ("DB_USER","Administrador de mantenimiento"),("PG_BIN","Carpeta bin de PostgreSQL"),("BACKUP_TIMEOUT_SECONDS","Tiempo máximo de respaldo en segundos"))]
        for campo in campos:
            if campo['id']=='DB_SSLMODE':
                campo['tipo']='opciones';campo['opciones']={k:k for k in ('prefer','require','verify-ca','verify-full')}
        def guardar(datos, ventana):
            for valor in datos.values():
                if "\n" in valor or "\r" in valor:
                    raise ValueError("La configuración requiere un valor por línea.")
            from config.database import parametros
            parametros({**cfg,**datos})
            timeout=datos['BACKUP_TIMEOUT_SECONDS']
            if not timeout.isascii() or not timeout.isdigit() or not 30<=int(timeout)<=86400:
                raise ValueError('El tiempo de respaldo debe estar entre 30 y 86400 segundos.')
            contenido = "\n".join(f"{k}={v}" for k, v in datos.items()) + "\nDB_PASSWORD=CONFIGURAR_LOCALMENTE\n"
            (carpeta() / ".env").write_text(contenido, encoding="utf-8")
            ventana.destroy()
            self.estado.set("Conexión guardada. Inicie sesión para comprobarla.")
        Formulario(self, "Conexión con PostgreSQL", campos, guardar)

    def mostrar(self, seccion):
        if self.ocupada:
            return
        self.seccion = seccion
        self.offset = 0
        for child in self.contenido.winfo_children():
            child.destroy()
        nombres = {"inicio": "Permisos del personal", "trabajadores": "Trabajadores", "tipos": "Tipos de permiso",
                   "solicitudes": "Solicitudes", "autorizaciones": "Revisión de solicitudes",
                   "reportes": "Reportes", "cuentas": "Cuentas de acceso", "auditoria": "Auditoría",
                   "diagnostico": "Conexión a la base de datos"}
        ttk.Label(self.contenido, text=nombres[seccion], style="Titulo.TLabel").pack(anchor="w", pady=(0, 8))
        if seccion == "inicio":
            self.ejecutar(self.cargar_inicio, self.dibujar_inicio)
            return
        acciones = ttk.Frame(self.contenido)
        acciones.pack(fill="x", pady=(7, 9))
        self.buscar = tk.StringVar()
        self.filtro_estado = tk.StringVar(value="Todos")
        self.desde = tk.StringVar()
        self.hasta = tk.StringVar()
        self.reporte_num = tk.StringVar(value=REPORTES[0])
        self.filtro_anuladas=tk.StringVar(value="Vigentes")
        if seccion == "reportes":
            ttk.Combobox(self.contenido,textvariable=self.reporte_num,values=REPORTES,state="readonly",width=40).pack(before=acciones,fill="x",pady=(0,7))
        if seccion in ("reportes","solicitudes","autorizaciones","trabajadores"):
            ttk.Label(self.contenido,text="Buscar por código, DNI, nombre o apellido").pack(before=acciones,anchor="w")
        if seccion != "diagnostico":
            ttk.Label(acciones, text="Buscar").pack(side="left", padx=(0, 6))
            ttk.Entry(acciones, textvariable=self.buscar, width=24).pack(side="left", padx=(0, 7))
        ttk.Button(acciones, text="Comprobar conexión" if seccion == "diagnostico" else "Consultar",
                   command=self.nueva_busqueda).pack(side="left")
        ttk.Button(acciones,text="Limpiar filtros",command=self.limpiar_filtros).pack(side="left",padx=6)
        distribuir(acciones)
        if seccion in ("solicitudes", "reportes"):
            fechas = ttk.Frame(self.contenido)
            fechas.pack(fill="x", pady=(0, 10))
            if seccion == "solicitudes":
                ttk.Label(fechas, text="Estado").pack(side="left", padx=(0, 5))
                ttk.Combobox(fechas, textvariable=self.filtro_estado,
                             values=["Todos", "Pendiente", "Autorizado", "Rechazado"], state="readonly", width=14).pack(side="left", padx=(0, 12))
            if seccion=="solicitudes":
                ttk.Label(fechas,text="Mostrar").pack(side="left")
                ttk.Combobox(fechas,textvariable=self.filtro_anuladas,values=["Vigentes","Anuladas","Todas"],state="readonly",width=10).pack(side="left")
            for label, variable in (("Desde", self.desde), ("Hasta", self.hasta)):
                ttk.Label(fechas, text=label).pack(side="left", padx=(0, 4))
                selector=CampoFecha(fechas)
                selector.pack(side="left",padx=(0,10))
                if label=="Desde":
                    self.desde=selector
                else:
                    self.hasta=selector
            distribuir(fechas)
        self.acciones_registro = ttk.Frame(self.contenido)
        self.acciones_registro.pack(fill="x", pady=(0, 10))
        if seccion in ("trabajadores", "tipos", "cuentas") and self.sesion.rol == "GERENCIA":
            for nombre, accion in (("Nuevo", "crear"), ("Modificar", "modificar")):
                ttk.Button(self.acciones_registro, text=nombre, command=lambda a=accion: self.abrir_formulario(a)).pack(side="left", padx=(0, 7))
            if seccion != "cuentas":
                for nombre, accion in (("Desactivar", "desactivar"), ("Eliminar", "eliminar")):
                    ttk.Button(self.acciones_registro, text=nombre, command=lambda a=accion: self.cambiar_registro(a)).pack(side="left", padx=(0, 7))
        if seccion == "solicitudes":
            for nombre, accion in (("Nueva solicitud", "crear"), ("Modificar", "modificar")):
                ttk.Button(self.acciones_registro, text=nombre, command=lambda a=accion: self.abrir_formulario(a)).pack(side="left", padx=(0, 7))
            ttk.Button(self.acciones_registro,text="Anular solicitud",command=self.anular_solicitud).pack(side="left",padx=(0,7))
        if seccion == "autorizaciones":
            ttk.Button(self.acciones_registro, text="Registrar decisión", style="Principal.TButton", command=self.decision).pack(side="left", padx=(0, 7))
        if seccion not in ("diagnostico",):
            ttk.Button(self.acciones_registro, text="Ver detalle", command=self.detalle).pack(side="left")
        if seccion=="reportes":
            ttk.Button(self.acciones_registro,text="Exportar CSV",command=lambda:self.exportar("csv")).pack(side="left",padx=3)
            ttk.Button(self.acciones_registro,text="Exportar PDF",command=lambda:self.exportar("pdf")).pack(side="left",padx=3)
        distribuir(self.acciones_registro)
        self.tabla = Tabla(self.contenido)
        self.tabla.tree.bind("<Double-1>", lambda _e: self.detalle())
        pie = ttk.Frame(self.contenido)
        pie.pack(side="bottom",fill="x",pady=(8,0))
        self.pagina_texto = tk.StringVar()
        ttk.Label(pie, textvariable=self.pagina_texto).pack(side="left")
        if seccion not in ("diagnostico",):
            ttk.Button(pie, text="Anterior", command=lambda: self.pagina(-200)).pack(side="right", padx=(5, 0))
            ttk.Button(pie, text="Siguiente", command=lambda: self.pagina(200)).pack(side="right")
        self.tabla.pack(fill="both",expand=True)
        self.actualizar()

    def cargar_inicio(self):
        _, resumen = self.modelo.consultar("resumen")
        _, solicitudes = self.modelo.consultar("solicitudes")
        tipos = self.modelo.reporte(3)
        return resumen[0], solicitudes[:6], tipos

    def dibujar_inicio(self, datos):
        resumen, recientes, tipos = datos
        ttk.Label(self.contenido, text="Datos correspondientes a su ámbito de acceso.").pack(anchor="w", pady=(0, 18))
        tarjetas = ttk.Frame(self.contenido)
        tarjetas.pack(fill="x", pady=(0, 20))
        for i, key in enumerate(("trabajadores", "solicitudes", "pendientes", "autorizadas", "rechazadas", "anuladas")):
            box = tk.Frame(tarjetas, background="white", padx=12, pady=12, highlightbackground="#d4e2d9", highlightthickness=1)
            box.grid(row=i//3, column=i%3, padx=(0, 8), sticky="nsew")
            tarjetas.columnconfigure(i%3,weight=1)
            tk.Label(box, text=key.capitalize(), background="white", foreground="#406157", font=(self.fuente, 10)).pack(anchor="w")
            tk.Label(box, text=resumen[key], background="white", foreground="#183d32", font=(self.fuente, 24, "bold")).pack(anchor="w")
        ttk.Button(self.contenido,text="Actualizar",command=lambda:self.mostrar("inicio")).pack(side="bottom",anchor="e",pady=(10,0))
        ttk.Label(self.contenido, text="Solicitudes recientes", style="Subtitulo.TLabel").pack(anchor="w", pady=(0, 8))
        tabla = Tabla(self.contenido)
        tabla.tree.configure(height=4)
        tabla.pack(fill="both", expand=True)
        tabla.cargar(["codigo_solicitud", "trabajador", "nombre_tipo", "estado"], recientes)
        ttk.Label(self.contenido, text="Solicitudes por tipo de permiso", style="Subtitulo.TLabel").pack(anchor="w", pady=(16, 8))
        por_tipo = Tabla(self.contenido)
        por_tipo.tree.configure(height=4)
        por_tipo.pack(fill="both", expand=True)
        por_tipo.cargar(["nombre_tipo", "total", "pendientes", "autorizadas", "rechazadas"], tipos[1])

    def actualizar(self):
        if self.ocupada:
            return
        buscar, desde, hasta = self.buscar.get().strip(), self.desde.get(), self.hasta.get()
        if self.seccion == "diagnostico":
            trabajo = self.modelo.diagnostico
        elif self.seccion == "reportes":
            n = REPORTES.index(self.reporte_num.get()) + 1
            offset=self.offset
            trabajo = lambda: self.modelo.reporte(n, desde, hasta, buscar, offset)
        else:
            estado = {"Todos": "", "Pendiente": "PEN", "Autorizado": "AUT", "Rechazado": "REC"}[self.filtro_estado.get()]
            seccion, offset = self.seccion, self.offset
            if seccion=="solicitudes":
                seccion={"Vigentes":"solicitudes","Anuladas":"solicitudes_anuladas","Todas":"solicitudes_todas"}[self.filtro_anuladas.get()]
            trabajo = lambda: self.modelo.consultar(seccion, buscar, estado, desde, hasta, offset)
        self.ejecutar(trabajo, self.resultados)

    def resultados(self, resultado):
        columnas, filas = resultado
        visibles = {
            "trabajadores": ["dni", "nombres", "apellido_paterno", "apellido_materno", "cargo", "area", "activo"],
            "tipos": ["codigo_tipo", "nombre_tipo", "requiere_gerencia", "activo"],
            "solicitudes": ["codigo_solicitud", "trabajador", "estado", "anulada", "nombre_tipo", "fecha_inicio"],
            "autorizaciones": ["codigo_solicitud", "trabajador", "nombre_tipo", "siguiente_nivel"],
            "auditoria": ["id", "fecha", "usuario", "entidad", "operacion"],
        }.get(self.seccion, columnas)
        self.tabla.cargar(visibles, filas)
        texto_pagina = f"Página {self.offset // 200 + 1} · " if self.seccion not in ("diagnostico",) else ""
        self.pagina_texto.set(texto_pagina + (f"{len(filas)} registros" if filas else "Sin registros para esta consulta"))

    def pagina(self, diferencia):
        if not self.ocupada:
            if diferencia > 0 and len(self.tabla.filas) < 200:
                return
            self.offset = max(0, self.offset + diferencia)
            self.actualizar()

    def seleccionado(self):
        registro = self.tabla.seleccion()
        if registro is None:
            messagebox.showinfo("Migrival", "Seleccione una fila de la tabla.", parent=self)
        return registro

    def detalle(self):
        if self.ocupada:
            return
        fila = self.seleccionado()
        if not fila:
            return
        def mostrar(datos=None):
            historial,archivos=datos if datos is not None else (None,[])
            ventana = tk.Toplevel(self)
            ventana.title("Detalle del registro")
            ventana.geometry("850x650")
            caja = tk.Text(ventana, wrap="word", height=8, font=(self.fuente, 11), padx=20, pady=20)
            barra = ttk.Scrollbar(ventana, command=caja.yview)
            caja.configure(yscrollcommand=barra.set)
            barra.pack(side="right", fill="y")
            caja.pack(fill="both", expand=True)
            if archivos:
                docs=Tabla(ventana)
                docs.tree.configure(height=4)
                docs.pack(fill="x",padx=15,pady=6)
                docs.cargar(["id","nombre","tipo","tamano","incorporado_en"],archivos)
                def descargar():
                    archivo=docs.seleccion()
                    if not archivo:
                        return
                    destino=filedialog.asksaveasfilename(parent=ventana,initialfile=archivo["nombre"],title="Guardar copia con un nombre disponible")
                    if destino:
                        self.ejecutar(lambda:self.modelo.descargar(archivo["id"],destino),
                            lambda _r:messagebox.showinfo("Documento","Copia guardada y verificada con SHA-256.",parent=ventana))
                ttk.Button(ventana,text="Guardar copia del adjunto",command=descargar).pack(pady=8)
            contenido = "\n\n".join(f"{etiqueta(k)}\n{texto(v)}" for k, v in fila.items())
            if historial is not None:
                contenido += "\n\nHISTORIAL DE AUTORIZACIONES\n"
                contenido += "\n".join(" · ".join(texto(v) for v in a.values()) for a in historial)
                if not historial:
                    contenido += "Sin decisiones registradas."
            caja.insert("1.0", contenido)
            caja.configure(state="disabled")
        if self.seccion in ("solicitudes", "autorizaciones"):
            codigo = fila["codigo_solicitud"]
            self.ejecutar(lambda:(self.modelo.consultar("historial",codigo)[1],self.modelo.adjuntos(codigo)),mostrar)
        else:
            mostrar()

    def abrir_formulario(self, accion):
        if self.ocupada:
            return
        fila = self.seleccionado() if accion == "modificar" else {}
        if fila is None:
            return
        seccion = self.seccion
        if seccion in ("trabajadores", "tipos", "cuentas"):
            self.modelo.exigir("GERENCIA")
        if seccion == "solicitudes" and fila and (fila["estado"] != "PEN" or fila["revisada"] or fila.get("anulada")
            or (self.sesion.rol != "GERENCIA" and fila["dni_trabajador"] != self.sesion.dni)):
            raise ValueError("Solo puede modificar solicitudes pendientes sin decisiones dentro de su ámbito.")
        def cargar():
            listas = {}
            if seccion in ("solicitudes","cuentas"):
                listas["personas"]=[]
            if seccion == "solicitudes":
                listas["tipos"] = self.modelo.consultar("catalogo_tipos")[1]
            if seccion=="trabajadores":
                listas["supervisores"]=[]
            if seccion=="solicitudes":
                listas["adjuntos"]=self.modelo.adjuntos(fila["codigo_solicitud"]) if fila else []
            return listas
        self.ejecutar(cargar, lambda listas: self.formulario_registro(seccion, accion, fila, listas))

    def formulario_registro(self, seccion, accion, fila, listas):
        campos = []
        def campo(key, label=None, tipo="texto", opciones=None, valor=None, bloqueado=False):
            item = {"id": key, "label": label or etiqueta(key), "tipo": tipo,
                    "valor": fila.get(key, "" if valor is None else valor), "bloqueado": bloqueado}
            if opciones is not None:
                item["opciones"] = opciones
            if key in ("dni_supervisor","dni_trabajador") or (seccion=="cuentas" and key=="dni"):
                item["tipo"]="persona"
                item["consulta"]="supervisores" if key=="dni_supervisor" else "catalogo_trabajadores"
                item["excluir"]=fila.get("dni") if key=="dni_supervisor" else None
                if key=="dni_trabajador":
                    item["nombre"]=fila.get("trabajador",self.sesion.nombre if self.sesion.dni==item["valor"] else "")
                if seccion=="cuentas":
                    item["nombre"]=fila.get("trabajador","")
            campos.append(item)
        if seccion == "trabajadores":
            for k, label in (("dni", "DNI *"), ("nombres", "Nombres *"), ("apellido_paterno", "Apellido paterno *"),
                             ("apellido_materno", "Apellido materno *"), ("cargo", "Cargo *"), ("area", "Área *"),
                             ("fecha_ingreso", "Fecha de ingreso *"), ("telefonos", "Teléfonos separados por coma")):
                campo(k, label, bloqueado=k == "dni" and bool(fila))
            opciones = {"": "Sin supervisor"}
            opciones.update({t["dni"]: t["nombre"] + " (" + t["dni"] + ")" for t in listas["supervisores"] if t["dni"] != fila.get("dni")})
            campo("dni_supervisor", "Supervisor", "opciones", opciones)
            campo("activo", "Trabajador activo", "booleano", valor=True)
        elif seccion == "tipos":
            campo("nombre_tipo", "Nombre *")
            campo("requiere_gerencia", "Requiere Gerencia", "booleano", valor=False)
            campo("descripcion", "Descripción", "largo")
            campo("activo", "Tipo activo", "booleano", valor=True)
        elif seccion == "cuentas":
            campo("usuario", "Usuario mv_nombre *", bloqueado=bool(fila))
            personas = {t["dni"]: t["nombre"] + " (" + t["dni"] + ")" for t in listas["personas"]}
            campo("dni", "Trabajador *", "opciones", personas, bloqueado=bool(fila))
            campo("rol", "Rol *", "opciones", {r: r.capitalize() for r in ("TRABAJADOR", "SUPERVISOR", "GERENCIA")}, valor="TRABAJADOR")
            campo("clave", "Contraseña (vacía conserva la actual)", "clave")
            campo("activo", "Cuenta activa", "booleano", valor=True)
        else:
            personas = {t["dni"]: t["nombre"] + " (" + t["dni"] + ")" for t in listas["personas"]}
            campo("dni_trabajador", "Trabajador *", "opciones", personas, valor=self.sesion.dni, bloqueado=bool(fila))
            tipos = {str(t["codigo_tipo"]): t["nombre_tipo"] + (" (Gerencia)" if t["requiere_gerencia"] else "") for t in listas["tipos"]}
            campo("codigo_tipo", "Tipo de permiso *", "opciones", tipos)
            campo("asunto_motivo", "Motivo *", "largo")
            campo("fecha_inicio", "Fecha de inicio *", valor=date.today().isoformat())
            for key in ("fecha_fin", "fecha_retorno", "lugar_destino", "hora_salida", "hora_entrada"):
                campo(key)
        def guardar(datos, ventana):
            if self.ocupada:
                return
            if seccion == "trabajadores":
                datos["telefonos"] = [p.strip() for p in datos["telefonos"].split(",") if p.strip()]
                trabajo = lambda: self.modelo.trabajador(accion, datos)
            elif seccion == "tipos":
                datos["codigo_tipo"] = fila.get("codigo_tipo")
                trabajo = lambda: self.modelo.tipo(accion, datos)
            elif seccion == "cuentas":
                trabajo = lambda: self.modelo.cuenta(datos)
            else:
                datos["revision"] = fila.get("revision")
                rutas=list(ventana.documentos.rutas)
                retirados=list(ventana.documentos.retirados)
                trabajo = lambda: self.modelo.solicitud(accion,datos,fila.get("codigo_solicitud"),rutas,retirados)
            ventana.boton.configure(state="disabled")
            def exito(resultado):
                if ventana.winfo_exists():
                    ventana.destroy()
                messagebox.showinfo("Migrival", "Operación guardada." + (f" Código {resultado}" if resultado else ""), parent=self)
                self.actualizar()
            def fallo(error):
                if ventana.winfo_exists():
                    ventana.boton.configure(state="normal")
                messagebox.showerror("Migrival", mensaje_error(error), parent=self)
            self.ejecutar(trabajo, exito, fallo)
        Formulario(self,"Nuevo registro" if accion=="crear" else "Modificar registro",campos,guardar,
                   adjuntos=listas.get("adjuntos") if seccion=="solicitudes" else None)

    def cambiar_registro(self, accion):
        if self.ocupada:
            return
        fila = self.seleccionado()
        if not fila:
            return
        if not messagebox.askyesno("Confirmar operación", f"¿Desea {accion} el registro seleccionado?", parent=self):
            return
        if self.seccion == "trabajadores":
            trabajo = lambda: self.modelo.trabajador(accion, {"dni": fila["dni"]})
        elif self.seccion == "tipos":
            trabajo = lambda: self.modelo.tipo(accion, {"codigo_tipo": fila["codigo_tipo"]})
        else:
            trabajo = lambda: self.modelo.solicitud(accion, {"revision": fila["revision"]}, fila["codigo_solicitud"])
        self.ejecutar(trabajo, lambda _r: self.actualizar())

    def decision(self):
        if self.ocupada:
            return
        fila = self.seleccionado()
        if not fila:
            return
        campos = [{"id": "resultado", "label": "Decisión *", "tipo": "opciones",
                   "opciones": {"Autorizado": "Autorizar", "Rechazado": "Rechazar"}},
                  {"id": "observacion", "label": "Observación de hasta 100 caracteres", "tipo": "largo"}]
        def guardar(datos, ventana):
            if datos["resultado"] not in ("Autorizado", "Rechazado"):
                raise ValueError("Seleccione una decisión.")
            if not messagebox.askyesno("Confirmar decisión", "La decisión quedará registrada en el historial. ¿Continuar?", parent=ventana):
                return
            def exito(_r):
                if ventana.winfo_exists():
                    ventana.destroy()
                messagebox.showinfo("Decisión","La decisión quedó registrada. El estado se actualizó según el nivel requerido.",parent=self)
                self.actualizar()
            self.ejecutar(lambda: self.modelo.decidir(fila["codigo_solicitud"], datos["resultado"], datos["observacion"]), exito)
        Formulario(self, "Decidir " + fila["codigo_solicitud"], campos, guardar)

    def logout(self):
        if self.ocupada:
            return
        sesion = self.sesion
        def terminar(_r):
            self.estado.set("Sesión cerrada")
            self.login()
        self.ejecutar(lambda: cerrar(sesion), terminar, lambda _e: terminar(None))

    def salir(self):
        if self.ocupada and not messagebox.askyesno("Salir", "Hay una operación en curso. Al salir, compruebe su resultado cuando vuelva a ingresar. ¿Salir?", parent=self):
            return
        self.cerrada = True
        self.sesion = None
        self.modelo = None
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.destroy()


    def nueva_busqueda(self):
        if not self.ocupada:
            self.offset=0
            self.actualizar()

    def limpiar_filtros(self):
        if self.ocupada:
            return
        self.buscar.set("")
        self.filtro_estado.set("Todos")
        self.filtro_anuladas.set("Vigentes")
        self.desde.set(None if isinstance(self.desde,CampoFecha) else "")
        self.hasta.set(None if isinstance(self.hasta,CampoFecha) else "")
        self.nueva_busqueda()

    def exportar(self,formato):
        if self.ocupada:
            return
        ruta=filedialog.asksaveasfilename(parent=self,defaultextension="."+formato,
                 filetypes=[(formato.upper(),"*."+formato)],title="Exportar reporte")
        if not ruta:
            return
        numero=REPORTES.index(self.reporte_num.get())+1
        desde,hasta,buscar=self.desde.get(),self.hasta.get(),self.buscar.get().strip()
        from servicios.exportacion import exportar_reporte
        self.ejecutar(lambda:exportar_reporte(self.modelo,numero,desde,hasta,buscar,ruta,formato),
                     lambda _r:messagebox.showinfo("Reporte","Reporte exportado con los filtros seleccionados.",parent=self))

    def anular_solicitud(self):
        if self.ocupada:
            return
        fila=self.seleccionado()
        if not fila:
            return
        if fila.get("anulada") or fila["estado"]!="PEN" or fila.get("revisada"):
            raise ValueError("Solo puede anular solicitudes pendientes sin decisiones.")
        campos=[{"id":"motivo_anulacion","label":"Motivo de anulación de 1 a 300 caracteres *","tipo":"largo"}]
        def guardar(datos,ventana):
            motivo=datos["motivo_anulacion"].strip()
            if not 1<=len(motivo)<=300:
                raise ValueError("Escriba un motivo de 1 a 300 caracteres.")
            if not messagebox.askyesno("Confirmar anulación","Se conservarán solicitud y documentos. La anulación es definitiva. ¿Continuar?",parent=ventana):
                return
            ventana.boton.configure(state="disabled")
            def exito(_r):
                if ventana.winfo_exists():ventana.destroy()
                messagebox.showinfo("Solicitud","Solicitud anulada. Puede consultarla en el filtro Anuladas.",parent=self)
                self.actualizar()
            def fallo(error):
                if ventana.winfo_exists():ventana.boton.configure(state="normal")
                messagebox.showerror("Anulación",mensaje_error(error),parent=self)
            self.ejecutar(lambda:self.modelo.anular(fila["codigo_solicitud"],fila["revision"],motivo),exito,fallo)
        Formulario(self,"Anular "+fila["codigo_solicitud"],campos,guardar)
