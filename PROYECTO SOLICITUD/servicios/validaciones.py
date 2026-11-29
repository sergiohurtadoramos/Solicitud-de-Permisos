"""Validación reutilizada del avance 30 %, adaptada para formularios Tkinter."""
from datetime import date, time
import re

def validar_solicitud(form, trabajadores, tipos):
    datos = {}
    errores = {}
    if not any(t["dni"] == form.get("dni_trabajador") for t in trabajadores):
        errores["dni_trabajador"] = "Selecciona un trabajador de la lista."
    if not any(str(t["codigo_tipo"]) == form.get("codigo_tipo") for t in tipos):
        errores["codigo_tipo"] = "Selecciona un tipo de permiso de la lista."

    for campo in ("fecha_inicio", "fecha_fin", "fecha_retorno", "hora_salida", "hora_entrada"):
        texto = form.get(campo, "")
        es_fecha = campo.startswith("fecha_")
        patron = r"[0-9]{4}-[0-9]{2}-[0-9]{2}" if es_fecha else r"[0-9]{2}:[0-9]{2}"
        datos[campo] = None
        if texto or campo == "fecha_inicio":
            try:
                if not re.fullmatch(patron, texto):
                    raise ValueError
                datos[campo] = (date if es_fecha else time).fromisoformat(texto)
            except ValueError:
                errores[campo] = "Ingresa una fecha válida." if es_fecha else "Ingresa una hora válida."

    inicio, fin, retorno = (datos[c] for c in ("fecha_inicio", "fecha_fin", "fecha_retorno"))
    if inicio and fin and fin < inicio:
        errores["fecha_fin"] = "La fecha de fin debe ser igual o posterior al inicio."
    if (fin or inicio) and retorno and retorno < (fin or inicio):
        errores["fecha_retorno"] = "La fecha de retorno debe ser igual o posterior al fin del permiso."

    motivo = form.get("asunto_motivo", "").strip()
    destino = form.get("lugar_destino", "").strip()
    if not motivo or len(motivo) > 150 or "\x00" in motivo:
        errores["asunto_motivo"] = "Escribe un motivo válido de 1 a 150 caracteres."
    if len(destino) > 80 or "\x00" in destino:
        errores["lugar_destino"] = "Escribe un destino válido de hasta 80 caracteres."

    if not errores:
        datos.update(dni_trabajador=form["dni_trabajador"], codigo_tipo=int(form["codigo_tipo"]),
                     asunto_motivo=motivo, lugar_destino=destino or None)
    return datos, errores
