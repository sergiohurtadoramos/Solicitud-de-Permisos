"""Operaciones del cliente mediante CALL y FETCH en una sola transacción."""
from datetime import date, time
import re
import json

from psycopg.types.json import Jsonb
from config.database import conexion, cursor_procedimiento, llamar
from servicios.autenticacion import hash_clave
from servicios.validaciones import validar_solicitud
from servicios.adjuntos import leer_archivo, guardar_copia

REPORTES = [
    "Solicitudes pendientes", "Permisos por trabajador", "Solicitudes por tipo de permiso",
    "Solicitudes rechazadas", "Autorizaciones pendientes por nivel", "Solicitudes autorizadas",
    "Autorizaciones por responsable", "Solicitudes por área", "Solicitudes por mes",
    "Historial de autorizaciones",
]


def fecha(valor):
    if not valor:
        return None
    if isinstance(valor, date):
        return valor
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", valor):
        raise ValueError("Escriba las fechas como AAAA-MM-DD.")
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise ValueError("Escriba una fecha válida.") from None


class Modelo:
    def __init__(self, sesion):
        self.sesion = sesion

    def consultar(self, seccion, buscar="", estado="", desde="", hasta="", offset=0):
        inicio, fin = fecha(desde), fecha(hasta)
        if inicio and fin and inicio > fin:
            raise ValueError("El inicio del filtro debe ser anterior al fin.")
        with conexion(self.sesion.usuario, self.sesion.clave) as conn:
            return cursor_procedimiento(conn, "sp_consultar", (seccion, buscar, estado, inicio, fin, offset))

    def reporte(self, numero, desde="", hasta="", buscar="", offset=0, limite=200):
        if not 1 <= numero <= 10:
            raise ValueError("Reporte no disponible.")
        inicio,fin=fecha(desde),fecha(hasta)
        if inicio and fin and inicio>fin:
            raise ValueError("El inicio del filtro debe ser anterior al fin.")
        with conexion(self.sesion.usuario, self.sesion.clave) as conn:
            return cursor_procedimiento(conn, f"sp_reporte_{numero:02d}", (fecha(desde), fecha(hasta), buscar), offset, limite)

    def diagnostico(self):
        with conexion(self.sesion.usuario, self.sesion.clave) as conn:
            return cursor_procedimiento(conn, "sp_diagnostico")

    def ejecutar(self, rutina, valores):
        with conexion(self.sesion.usuario, self.sesion.clave) as conn:
            return llamar(conn, rutina, valores)

    def trabajador(self, accion, datos):
        self.exigir("GERENCIA")
        if accion in ("crear", "modificar"):
            for campo, limite in (("nombres", 70), ("apellido_paterno", 50),
                                  ("apellido_materno", 50), ("cargo", 60), ("area", 60)):
                if not 1 <= len(datos.get(campo, "").strip()) <= limite:
                    raise ValueError(f"Revise {campo.replace('_', ' ')}. Admite hasta {limite} caracteres.")
            if fecha(datos["fecha_ingreso"]) is None:
                raise ValueError("Indique la fecha de ingreso.")
            if not re.fullmatch(r"[0-9]{8}", datos["dni"]):
                raise ValueError("El DNI requiere ocho dígitos.")
            if any(not re.fullmatch(r"[0-9]{9}", t) for t in datos.get("telefonos", [])):
                raise ValueError("Cada teléfono requiere nueve dígitos.")
        self.ejecutar("sp_trabajador", (accion, Jsonb(datos, dumps=lambda obj: json.dumps(obj,default=lambda value: value.isoformat()))))

    def tipo(self, accion, datos):
        self.exigir("GERENCIA")
        if accion in ("crear", "modificar"):
            if not 1 <= len(datos.get("nombre_tipo", "").strip()) <= 40 or len(datos.get("descripcion", "")) > 200:
                raise ValueError("El nombre admite 40 caracteres y la descripción 200.")
        self.ejecutar("sp_tipo", (accion, Jsonb(datos, dumps=lambda obj: json.dumps(obj,default=lambda value: value.isoformat()))))

    def solicitud(self, accion, datos, codigo=None, rutas=(), retirados=()):
        if accion in ("crear","modificar"):
            trabajadores = [{"dni": str(datos.get("dni_trabajador",""))}]
            _, tipos = self.consultar("catalogo_tipos")
            normal = {k: (str(v) if v is not None else "") for k, v in datos.items()}
            valido, errores = validar_solicitud(normal, trabajadores, tipos)
            if errores:
                raise ValueError("\n".join(errores.values()))
            for campo, valor in valido.items():
                datos[campo] = valor
        # Valida los binarios antes de iniciar la transacción de modificación.
        limites = self.limites()
        if len(rutas)>limites["max_archivos"]:
            raise ValueError("Demasiados archivos seleccionados.")
        archivos = [leer_archivo(ruta, limites["max_bytes"]) for ruta in rutas]
        with conexion(self.sesion.usuario, self.sesion.clave) as conn:
            r = llamar(conn, "sp_solicitud", (accion, Jsonb(datos, dumps=lambda obj: json.dumps(obj,default=lambda value: value.isoformat())), codigo)).fetchone()
            codigo = r["p_codigo"]
            for ident in retirados:
                llamar(conn,"sp_adjunto_eliminar",(ident,))
            for archivo in archivos:
                llamar(conn,"sp_adjunto_guardar",(codigo,archivo.nombre,archivo.tipo,archivo.contenido,None))
            return codigo

    def decidir(self, codigo, resultado, observacion):
        self.exigir("SUPERVISOR", "GERENCIA")
        if len(observacion) > 100:
            raise ValueError("La observación admite hasta 100 caracteres.")
        self.ejecutar("sp_decidir", (codigo, resultado, observacion))

    def cuenta(self, datos):
        self.exigir("GERENCIA")
        clave = datos["clave"] or None
        resumen = hash_clave(clave) if clave else None
        self.ejecutar("sp_cuenta", (datos["usuario"], datos["dni"], datos["rol"], clave, resumen, datos["activo"]))

    def exigir(self, *roles):
        if self.sesion.rol not in roles:
            raise ValueError("Su rol no permite esta operación.")


    def limites(self):
        with conexion(self.sesion.usuario,self.sesion.clave) as conn:
            return cursor_procedimiento(conn,"sp_limites")[1][0]

    def adjuntos(self,codigo):
        with conexion(self.sesion.usuario,self.sesion.clave) as conn:
            return cursor_procedimiento(conn,"sp_adjuntos",(codigo,))[1]

    def descargar(self,ident,destino):
        with conexion(self.sesion.usuario,self.sesion.clave) as conn:
            _,filas=cursor_procedimiento(conn,"sp_adjunto_descargar",(ident,))
            archivo=filas[0]
        guardar_copia(destino,bytes(archivo["contenido"]),archivo["sha256"])
        return destino

    def anular(self,codigo,revision,motivo):
        motivo=motivo.strip()
        if not 1<=len(motivo)<=300:
            raise ValueError("El motivo de anulación requiere entre 1 y 300 caracteres.")
        self.ejecutar("sp_anular",(codigo,revision,motivo))
