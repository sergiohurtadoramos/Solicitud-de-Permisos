"""Pruebas reales. Preparar antes una base aislada con 00_datos_prueba.sql y las migraciones."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
import os
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from psycopg.types.json import Jsonb
from config.database import conexion, configuracion, llamar
from servicios.autenticacion import iniciar, hash_clave
from servicios.modelo import Modelo

CLAVE = "Prueba_local70_Aq!29"


class Integracion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = configuracion()
        if cfg["DB_NAME"] != "migrival_100_pruebas" or os.environ.get("MIGRIVAL_PRUEBAS") != "SI":
            raise unittest.SkipTest("Requiere DB_NAME=migrival_100_pruebas y MIGRIVAL_PRUEBAS=SI.")
        cls.admin = cfg["DB_USER"], cfg["DB_PASSWORD"]
        with conexion(*cls.admin) as conn:
            for usuario, dni, rol in [
                ("mv_t100_gerencia", "50000002", "GERENCIA"),
                ("mv_t100_supervisor", "50000003", "SUPERVISOR"),
                ("mv_t100_trabajador", "50000009", "TRABAJADOR"),
                ("mv_t100_otro", "50000007", "TRABAJADOR"),
            ]:
                llamar(conn, "sp_cuenta", (usuario, dni, rol, CLAVE, hash_clave(CLAVE), True))
        cls.ger = Modelo(iniciar("mv_t100_gerencia", CLAVE))
        cls.sup = Modelo(iniciar("mv_t100_supervisor", CLAVE))
        cls.tra = Modelo(iniciar("mv_t100_trabajador", CLAVE))
        cls.otro = Modelo(iniciar("mv_t100_otro", CLAVE))

    def datos(self, tipo=1, **extra):
        data = {"dni_trabajador": "50000009", "codigo_tipo": str(tipo),
                "asunto_motivo": "Prueba automatizada 70",
                "fecha_inicio": (date.today()+timedelta(days=1)).isoformat(),
                "fecha_fin": "", "fecha_retorno": "", "lugar_destino": "",
                "hora_salida": "", "hora_entrada": ""}
        return {**data, **extra}

    def nueva(self, tipo=1):
        return self.tra.solicitud("crear", self.datos(tipo))

    def obtener(self, codigo):
        filas=self.ger.consultar("solicitudes", codigo)[1]
        return next(r for r in filas if r["codigo_solicitud"]==codigo)

    def test_01_autenticacion_y_privilegios(self):
        self.assertEqual(iniciar("mv_t100_trabajador", CLAVE).rol, "TRABAJADOR")
        with self.assertRaises(Exception):
            iniciar("mv_t100_trabajador", "incorrecta")
        with conexion("mv_t100_trabajador", CLAVE) as conn:
            with self.assertRaises(Exception):
                conn.execute("SELECT * FROM migrival_app.cuenta")
        with conexion("mv_t100_trabajador", CLAVE) as conn:
            with self.assertRaises(Exception):
                conn.execute("SELECT * FROM migrival_demo.solicitud_permiso")
        self.assertTrue(all(r["dni_trabajador"]=="50000009" for r in self.tra.consultar("solicitudes")[1]))
        with self.assertRaises(Exception):
            self.tra.diagnostico()
        with self.assertRaises(Exception):
            self.tra.ejecutar("sp_tipo", ("crear", Jsonb({"nombre_tipo": "Prohibido", "requiere_gerencia": False})))

    def test_02_trabajador_y_telefonos(self):
        datos={"dni":"79990001","nombres":"Prueba","apellido_paterno":"Integracion","apellido_materno":"Setenta",
               "cargo":"Auxiliar","area":"Pruebas","fecha_ingreso":"2026-01-01","dni_supervisor":"50000003",
               "telefonos":["987650001","987650002"]}
        self.ger.trabajador("crear", datos)
        datos.update(nombres="Nombre modificado",telefonos=["987650003"])
        self.ger.trabajador("modificar",datos)
        fila=self.ger.consultar("trabajadores","79990001")[1][0]
        self.assertEqual(fila["nombres"],"Nombre modificado")
        self.assertEqual(fila["telefonos"],"987650003")
        self.ger.trabajador("desactivar",{"dni":"79990001"})
        self.assertFalse(self.ger.consultar("trabajadores","79990001")[1][0]["activo"])
        self.ger.trabajador("eliminar",{"dni":"79990001"})
        self.assertEqual(self.ger.consultar("trabajadores","79990001")[1],[])

    def test_03_tipo_crud_y_fk(self):
        self.ger.tipo("crear",{"nombre_tipo":"Categoria prueba70","descripcion":"Prueba","requiere_gerencia":False})
        fila=self.ger.consultar("tipos","Categoria prueba70")[1][0]
        self.ger.tipo("modificar",{**fila,"nombre_tipo":"Categoria editada70"})
        self.ger.tipo("desactivar",{"codigo_tipo":fila["codigo_tipo"]})
        self.assertFalse(self.ger.consultar("tipos","Categoria editada70")[1][0]["activo"])
        self.ger.tipo("eliminar",{"codigo_tipo":fila["codigo_tipo"]})
        with self.assertRaises(Exception):
            self.ger.tipo("eliminar",{"codigo_tipo":1})

    def test_04_solicitud_crud_y_version(self):
        codigo=self.nueva()
        original=self.obtener(codigo)
        self.assertEqual(original["estado"],"PEN")
        datos=self.datos(asunto_motivo="Modificado", revision=original["revision"])
        self.tra.solicitud("modificar",datos,codigo)
        self.assertEqual(self.obtener(codigo)["asunto_motivo"],"Modificado")
        with self.assertRaises(Exception):
            self.tra.solicitud("modificar",datos,codigo)
        with self.assertRaises(Exception):
            self.otro.ejecutar("sp_solicitud",("eliminar",Jsonb({"revision":2}),codigo))
        actual=self.obtener(codigo)
        self.tra.anular(codigo,actual["revision"],"Anulación en regresión CRUD")
        self.assertEqual(self.ger.consultar("solicitudes",codigo)[1],[])

    def test_05_aprobacion_simple_y_persistencia(self):
        codigo=self.nueva()
        self.sup.decidir(codigo,"Autorizado","Conforme")
        self.assertEqual(self.obtener(codigo)["estado"],"AUT")
        nueva_sesion=Modelo(iniciar("mv_t100_trabajador",CLAVE))
        self.assertEqual(nueva_sesion.consultar("solicitudes",codigo)[1][0]["estado"],"AUT")
        with self.assertRaises(Exception):
            self.sup.decidir(codigo,"Autorizado","Duplicada")
        with self.assertRaises(Exception):
            self.tra.solicitud("eliminar",{"revision":2},codigo)

    def test_06_dos_niveles_y_accesos(self):
        codigo=self.nueva(3)
        with self.assertRaises(Exception):
            self.ger.decidir(codigo,"Autorizado","Fuera de orden")
        with self.assertRaises(Exception):
            self.tra.ejecutar("sp_decidir",(codigo,"Autorizado","Propio"))
        self.sup.decidir(codigo,"Autorizado","Primero")
        self.assertEqual(self.obtener(codigo)["estado"],"PEN")
        with self.assertRaises(Exception):
            self.tra.solicitud("modificar",self.datos(3,revision=1),codigo)
        self.ger.decidir(codigo,"Autorizado","Segundo")
        self.assertEqual(self.obtener(codigo)["estado"],"AUT")
        self.assertEqual(len(self.ger.consultar("historial",codigo)[1]),2)
        ajeno=self.otro.solicitud("crear",self.datos(dni_trabajador="50000007"))
        with self.assertRaises(Exception):
            self.sup.decidir(ajeno,"Autorizado","Fuera de mi equipo")

    def test_07_rechazo_en_ambos_niveles(self):
        codigo=self.nueva(3)
        self.sup.decidir(codigo,"Rechazado","No procede")
        self.assertEqual(self.obtener(codigo)["estado"],"REC")
        codigo=self.nueva(3)
        self.sup.decidir(codigo,"Autorizado","Primer nivel")
        self.ger.decidir(codigo,"Rechazado","No procede")
        self.assertEqual(self.obtener(codigo)["estado"],"REC")

    def test_08_diez_reportes_y_diagnostico(self):
        for n in range(1,11):
            columnas,filas=self.ger.reporte(n)
            self.assertGreater(len(columnas),0)
            self.assertGreater(len(filas),0)
            self.tra.reporte(n)
        diagnostico=dict((r["elemento"],r["valor"]) for r in self.ger.diagnostico()[1])
        self.assertEqual(diagnostico["Base"],"migrival_100_pruebas")
        self.assertGreaterEqual(int(diagnostico["Procedimientos"]),18)
        self.assertTrue(self.ger.consultar("auditoria")[1])
        self.assertEqual(self.tra.reporte(1,buscar="SIN_COINCIDENCIAS_7070")[1],[])

    def test_09_folios_concurrentes_y_decision(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            codigos=list(pool.map(lambda _n:self.nueva(),range(12)))
        self.assertEqual(len(set(codigos)),12)
        codigo=self.nueva()
        def decidir(_n):
            try:
                self.sup.decidir(codigo,"Autorizado","Concurrente")
                return True
            except Exception:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(decidir,range(2))),1)
        self.assertEqual(len(self.ger.consultar("historial",codigo)[1]),1)

    def test_10_validacion_y_rollback(self):
        with self.assertRaises(Exception):
            self.tra.solicitud("crear",self.datos(fecha_fin="2000-01-01"))
        with self.assertRaises(Exception):
            self.tra.solicitud("crear",self.datos(hora_salida="12:00",hora_entrada="10:00"))
        with self.assertRaises(Exception):
            self.ger.tipo("modificar",{"codigo_tipo":3,"nombre_tipo":"Comision",
                           "requiere_gerencia":False,"descripcion":""})
        with conexion(*self.admin) as conn:
            anio=date.today().year
            conn.execute("INSERT INTO migrival_app.folio(anio,ultimo) VALUES (%s,9999) ON CONFLICT(anio) DO UPDATE SET ultimo=9999",(anio,))
        try:
            with self.assertRaisesRegex(Exception,"9999"):
                self.nueva()
        finally:
            with conexion(*self.admin) as conn:
                conn.execute("""UPDATE migrival_app.folio SET ultimo=(SELECT coalesce(max(right(codigo_solicitud,4)::integer),0)
                  FROM migrival_demo.solicitud_permiso WHERE codigo_solicitud LIKE %s) WHERE anio=%s""",
                  (f"SOL-{anio}-%",anio))

    def test_11_cuentas_y_revocacion(self):
        self.ger.cuenta({"usuario":"mv_t100_otro","dni":"50000007","rol":"TRABAJADOR","activo":False,"clave":""})
        with self.assertRaises(Exception):
            self.otro.consultar("solicitudes")
        self.ger.cuenta({"usuario":"mv_t100_otro","dni":"50000007","rol":"TRABAJADOR","activo":True,"clave":CLAVE})
        self.assertEqual(iniciar("mv_t100_otro",CLAVE).dni,"50000007")
        with self.assertRaises(Exception):
            self.ger.cuenta({"usuario":"mv_t100_gerencia","dni":"50000002","rol":"TRABAJADOR","activo":True,"clave":""})

    def test_12_triggers_y_auditoria(self):
        with conexion(*self.admin) as conn:
            with self.assertRaises(Exception):
                conn.execute("""UPDATE migrival_demo.solicitud_permiso SET estado='AUT'
                    WHERE codigo_solicitud=(SELECT codigo_solicitud FROM migrival_demo.solicitud_permiso WHERE estado='PEN' LIMIT 1)""")
        with conexion(*self.admin) as conn:
            with self.assertRaises(Exception):
                conn.execute("UPDATE migrival_demo.autorizacion SET observacion='Cambiar historial'")
        filas=self.ger.consultar("auditoria")[1]
        for fila in filas:
            self.assertNotIn("clave_hash", str(fila.get("nuevo",{})))
        with conexion("mv_t100_trabajador",CLAVE) as conn:
            with self.assertRaises(Exception):
                conn.execute("SELECT migrival_app.identidad()")


if __name__ == "__main__":
    unittest.main(verbosity=2)
