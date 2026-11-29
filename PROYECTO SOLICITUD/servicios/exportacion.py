"""Exportaciones filtradas y autorizadas. CSV procesa páginas sin acumular la consulta."""
import csv
import os
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A3, landscape
from interfaz.componentes import etiqueta, texto
from config.database import conexion, llamar
from servicios.modelo import fecha


def seguro_csv(valor):
    valor=texto(valor)
    return "'"+valor if valor.lstrip().startswith(('=','+','-','@','\t','\r')) else valor


def exportar_reporte(modelo,numero,desde,hasta,buscar,ruta,formato):
    if formato not in ('csv','pdf'):
        raise ValueError("Formato de exportación no disponible.")
    path=Path(ruta)
    # Se evita sobrescribir un archivo sin una nueva elección del usuario.
    if path.exists():
        raise ValueError("El archivo ya existe. Elija un nombre nuevo.")
    offset=0
    estilos=getSampleStyleSheet()
    elementos=[]
    # El cursor permanece en una transacción para una exportación consistente.
    with conexion(modelo.sesion.usuario,modelo.sesion.clave) as conn, (
        path.open('x',encoding='utf-8-sig',newline='') if formato=='csv' else path.open('xb')
    ) as stream:
        try:
            if os.name!='nt':
                os.fchmod(stream.fileno(),0o600)
            if numero not in range(1,11):
                raise ValueError("Reporte no disponible.")
            llamar(conn,f"sp_reporte_{numero:02d}",(fecha(desde),fecha(hasta),buscar,"mv_exportar"))
            writer=csv.writer(stream) if formato=='csv' else None
            while True:
                cursor=conn.execute('FETCH FORWARD 200 FROM "mv_exportar"')
                columnas=[c.name for c in cursor.description]
                filas=cursor.fetchall()
                if offset==0 and writer:
                    writer.writerow([etiqueta(c) for c in columnas])
                if writer:
                    writer.writerows([seguro_csv(f.get(c)) for c in columnas] for f in filas)
                else:
                    # PDF limitado para mantener el consumo de memoria acotado.
                    if offset+len(filas)>2000:
                        raise ValueError("Para PDF reduzca el filtro a 2000 filas. CSV permite exportar el conjunto paginado.")
                    cab=[Paragraph(escape(etiqueta(c)),estilos['Normal']) for c in columnas]
                    rows=[[Paragraph(escape(texto(f.get(c))),estilos['Normal']) for c in columnas] for f in filas]
                    if rows or offset==0:
                        tabla=Table([cab,*rows],repeatRows=1,hAlign='LEFT')
                        tabla.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfebe4')),
                          ('GRID',(0,0),(-1,-1),.3,colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP')]))
                        elementos.extend([tabla,Spacer(1,12)])
                if len(filas)<200:
                    break
                offset+=200
            conn.execute('CLOSE "mv_exportar"')
            if formato=='pdf':
                SimpleDocTemplate(stream,pagesize=landscape(A3),leftMargin=24,rightMargin=24,topMargin=24,bottomMargin=24).build(elementos)
        except Exception:
            stream.close()
            path.unlink(missing_ok=True)
            raise
    return ruta
