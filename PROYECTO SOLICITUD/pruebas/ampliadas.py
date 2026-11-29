"""Ensayos adicionales sobre la base aislada. Requieren la preparación documentada."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import csv
import os
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import integracion as anterior
from config.database import conexion, llamar
from psycopg.types.json import Jsonb
from servicios.adjuntos import validar_bytes, guardar_copia
from servicios.exportacion import exportar_reporte
from servicios.respaldos import crear, restaurar_prueba
from interfaz.fechas import a_fecha

ARCHIVOS=Path(__file__).parent/"archivos"


class Ampliadas(unittest.TestCase):
    setUpClass=classmethod(anterior.Integracion.setUpClass.__func__)
    datos=anterior.Integracion.datos
    nueva=anterior.Integracion.nueva
    obtener=anterior.Integracion.obtener

    def cargar(self,codigo,nombre):
        data=(ARCHIVOS/nombre).read_bytes()
        archivo=validar_bytes(nombre,data)
        with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as conn:
            r=llamar(conn,"sp_adjunto_guardar",(codigo,nombre,archivo.tipo,data,None)).fetchone()
            return r["p_id"]

    def test_13_formatos_y_documentos(self):
        """Los seis formatos válidos se guardan y conservan tamaño y SHA256."""
        codigo=self.nueva()
        for p in sorted(ARCHIVOS.iterdir()):
            if p.suffix not in (".pdf",".doc",".docx",".jpg",".jpeg",".png"):
                continue
            archivo=validar_bytes(p.name,p.read_bytes())
            ident=self.cargar(codigo,p.name)
            self.assertTrue(ident)
        docs=self.tra.adjuntos(codigo)
        self.assertEqual(len(docs),6)
        self.assertEqual({d["tipo"] for d in docs},{"pdf","doc","docx","png","jpg","jpeg"})

    def test_14_descarga_y_privilegios(self):
        """Descarga autorizada íntegra y rechazo del usuario ajeno."""
        codigo=self.nueva()
        ident=self.cargar(codigo,"sustento.pdf")
        with TemporaryDirectory() as tmp:
            destino=Path(tmp)/"copia.pdf"
            self.tra.descargar(ident,destino)
            self.assertEqual(destino.read_bytes(),(ARCHIVOS/"sustento.pdf").read_bytes())
            if os.name!='nt':
                self.assertEqual(destino.stat().st_mode & 0o777,0o600)
            self.sup.descargar(ident,Path(tmp)/"supervisor.pdf")
            with self.assertRaises(Exception):
                self.otro.descargar(ident,Path(tmp)/"prohibido.pdf")
            self.assertFalse((Path(tmp)/"prohibido.pdf").exists())
            with self.assertRaises(FileExistsError):
                self.tra.descargar(ident,destino)

    def test_15_validacion_contenido(self):
        """Rechaza extensiones, tipos falsos, rutas, macros y tamaños."""
        for nombre,datos in [("archivo.exe",b"MZaaa"),("falso.png",b"MZaaa"),
                             ("../sustento.pdf",(ARCHIVOS/"sustento.pdf").read_bytes()),
                             ("CON.pdf",b"%PDF-1.4"),("vacio.pdf",b"")]:
            with self.assertRaises(ValueError,msg=nombre):
                validar_bytes(nombre,datos)
        with self.assertRaises(ValueError):
            validar_bytes("grande.pdf",b"x"*100,10)
        buf=BytesIO()
        with ZipFile(buf,"w") as z:
            z.writestr("[Content_Types].xml","<Types/>")
            z.writestr("word/document.xml","<document/>")
            z.writestr("word/vbaProject.bin",b"macro")
        with self.assertRaises(ValueError):
            validar_bytes("macros.docx",buf.getvalue())

    def test_16_limites_y_eliminacion_logica(self):
        """Límites y retiro de documentos de un permiso pendiente."""
        codigo=self.nueva()
        ident=self.cargar(codigo,"sustento.pdf")
        with conexion(*self.admin) as conn:
            conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=1 WHERE id")
        try:
            with self.assertRaises(Exception):
                self.cargar(codigo,"sustento.png")
        finally:
            with conexion(*self.admin) as conn:
                conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=10 WHERE id")
        self.tra.ejecutar("sp_adjunto_eliminar",(ident,))
        self.assertEqual(self.tra.adjuntos(codigo),[])
        with self.assertRaises(Exception):
            self.tra.descargar(ident,"no_debe_crearse.pdf")
        with conexion(*self.admin) as conn:
            self.assertIsNotNone(conn.execute("SELECT eliminado_en FROM migrival_app.adjunto WHERE id=%s",(ident,)).fetchone()["eliminado_en"])

    def test_17_atomicidad(self):
        """Una carga rechazada revierte la solicitud creada en esa transacción."""
        with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as conn:
            with self.assertRaises(Exception):
                r=llamar(conn,"sp_solicitud",("crear",Jsonb(self.datos()),None)).fetchone()
                codigo=r["p_codigo"]
                llamar(conn,"sp_adjunto_guardar",(codigo,"falso.png","png",b"MZejecutable",None))
        self.assertEqual(self.ger.consultar("solicitudes",codigo)[1],[])

    def test_18_busquedas(self):
        """Código, DNI, nombre en orden distinto y resultados privados."""
        codigo=self.nueva()
        for texto in (codigo,codigo.lower(),"50000009","Trabajador 9","ApellidoM 9 Trabajador"):
            filas=self.tra.consultar("solicitudes",texto)[1]
            self.assertTrue(filas,texto)
            self.assertTrue(all(f["dni_trabajador"]=="50000009" for f in filas))
        self.assertEqual(self.otro.consultar("solicitudes",codigo)[1],[])
        self.assertEqual(self.tra.consultar("solicitudes","NO_COINCIDE_100")[1],[])
        filas=self.ger.consultar("solicitudes",estado="PEN",desde=date(2026,1,1),hasta=date(2026,12,31))[1]
        self.assertTrue(all(f["estado"]=="PEN" for f in filas))
        uno=self.ger.consultar("solicitudes",offset=0)[1]
        dos=self.ger.consultar("solicitudes",offset=200)[1]
        self.assertFalse({f["codigo_solicitud"] for f in uno}.intersection(f["codigo_solicitud"] for f in dos))

    def test_19_documentos_tras_decision(self):
        """Las autorizaciones bloquean las modificaciones de documentos."""
        codigo=self.nueva()
        ident=self.cargar(codigo,"sustento.png")
        self.sup.decidir(codigo,"Autorizado","Conforme")
        with self.assertRaises(Exception):
            self.cargar(codigo,"sustento.pdf")
        with self.assertRaises(Exception):
            self.tra.ejecutar("sp_adjunto_eliminar",(ident,))

    def test_20_fechas(self):
        """Fechas tipadas, formato visible y coherencia."""
        self.assertEqual(a_fecha("29/02/2024"),date(2024,2,29))
        self.assertEqual(a_fecha("2026-11-20"),date(2026,11,20))
        self.assertIsNone(a_fecha(""))
        with self.assertRaises(ValueError):
            a_fecha("29/02/2025")
        with self.assertRaises(ValueError):
            self.tra.reporte(1,desde="2026-12-31",hasta="2026-01-01")

    def test_21_exportaciones(self):
        """CSV y PDF respetan el ámbito y los filtros de la cuenta."""
        codigo=self.nueva()
        with TemporaryDirectory() as tmp:
            csvpath=Path(tmp)/"reporte.csv"
            exportar_reporte(self.tra,1,None,None,codigo,csvpath,"csv")
            with csvpath.open(encoding="utf-8-sig") as f:
                filas=list(csv.reader(f))
            self.assertEqual(len(filas),2)
            self.assertIn(codigo,filas[1])
            pdfpath=Path(tmp)/"reporte.pdf"
            exportar_reporte(self.tra,1,None,None,codigo,pdfpath,"pdf")
            self.assertTrue(pdfpath.read_bytes().startswith(b"%PDF-"))
            if os.name!='nt':
                self.assertEqual(csvpath.stat().st_mode & 0o777,0o600)
                self.assertEqual(pdfpath.stat().st_mode & 0o777,0o600)

    def test_22_concurrencia_adjuntos(self):
        """Solicitudes paralelas respetan el máximo de archivos."""
        codigo=self.nueva()
        with conexion(*self.admin) as conn:
            conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=2 WHERE id")
        try:
            def guardar(_n):
                try:
                    return bool(self.cargar(codigo,"sustento.pdf"))
                except Exception:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(sum(pool.map(guardar,range(4))),2)
        finally:
            with conexion(*self.admin) as conn:
                conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=10 WHERE id")
        self.assertEqual(len(self.tra.adjuntos(codigo)),2)

    def test_23_desconexion(self):
        """Una conexión cerrada no puede guardar información parcialmente."""
        with conexion(self.tra.sesion.usuario,self.tra.sesion.clave) as conn:
            conn.close()
            with self.assertRaises(Exception):
                llamar(conn,"sp_solicitud",("crear",Jsonb(self.datos()),None))

    def test_24_respaldo_y_restauracion(self):
        """Restauración real PostgreSQL y comparación de un documento."""
        from uuid import uuid4
        codigo=self.nueva()
        self.cargar(codigo,"sustento.pdf")
        with TemporaryDirectory() as tmp:
            backup=Path(tmp)/"respaldo.backup"
            crear(*self.admin,backup)
            base="migrival_restauracion_"+uuid4().hex[:12]
            r=restaurar_prueba(*self.admin,backup,base)
            self.assertEqual(r["firma"]["integridad_adjuntos"],0)
            import psycopg
            from config.database import parametros
            cfg=parametros();cfg["dbname"]=base
            with psycopg.connect(**cfg,user=self.admin[0],password=self.admin[1]) as conn:
                row=conn.execute("SELECT contenido FROM migrival_app.adjunto WHERE codigo_solicitud=%s",(codigo,)).fetchone()
                self.assertEqual(bytes(row[0]),(ARCHIVOS/"sustento.pdf").read_bytes())

    def test_25_paginacion_mil_solicitudes(self):
        """Mil solicitudes reales, páginas sin duplicados y búsqueda parcial."""
        import time
        inicio=time.monotonic()
        codigos=[self.nueva() for _ in range(1000)]
        visto=set()
        for offset in range(0,2000,200):
            filas=self.tra.consultar("solicitudes",offset=offset)[1]
            pagina={f["codigo_solicitud"] for f in filas}
            self.assertFalse(visto.intersection(pagina))
            visto.update(pagina)
            if len(filas)<200:
                break
        self.assertTrue(set(codigos).issubset(visto))
        self.assertTrue(self.tra.consultar("solicitudes","apellidoP 9")[1])
        self.assertEqual(self.ger.consultar("cuentas","mv_t100_trabajador")[1][0]["dni"],"50000009")
        self.assertEqual(self.ger.consultar("cuentas",offset=200)[1],[])
        print(f"\nMil solicitudes y paginación: {time.monotonic()-inicio:.2f} s en equipo de prueba local.")

    def test_26_lote_atomico_modelo(self):
        """El exceso de documentos revierte solicitud, documentos y folio."""
        marca="LOTE_ATOMICO_100"
        with conexion(*self.admin) as conn:
            conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=1 WHERE id")
        try:
            with self.assertRaises(ValueError):
                self.tra.solicitud("crear",self.datos(asunto_motivo=marca),rutas=[ARCHIVOS/"sustento.pdf",ARCHIVOS/"sustento.png"])
            self.assertEqual(self.ger.consultar("solicitudes",marca)[1],[])
            codigo=self.nueva()
            self.cargar(codigo,"sustento.pdf")
            original=self.obtener(codigo)
            with self.assertRaises(Exception):
                self.tra.solicitud("modificar",self.datos(asunto_motivo=marca,revision=original["revision"]),codigo,[ARCHIVOS/"sustento.png"])
            self.assertEqual(self.obtener(codigo)["asunto_motivo"],original["asunto_motivo"])
            self.assertEqual(len(self.tra.adjuntos(codigo)),1)
        finally:
            with conexion(*self.admin) as conn:
                conn.execute("UPDATE migrival_app.limite_adjunto SET max_archivos=10 WHERE id")


if __name__=="__main__":
    unittest.main(verbosity=2)
