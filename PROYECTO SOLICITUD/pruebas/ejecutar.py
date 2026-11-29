"""Prepara y comprueba únicamente migrival_100_pruebas. Nunca selecciona Migrival_new."""
import argparse
from getpass import getpass
import os
from pathlib import Path
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from config.database import configuracion,conexion

def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--interfaz',action='store_true')
    opciones=args.parse_args()
    if configuracion()['DB_NAME']!='migrival_100_pruebas':
        raise SystemExit('Primero configure DB_NAME=migrival_100_pruebas en una copia de pruebas del proyecto.')
    if configuracion()['DB_PASSWORD'] in ('','CONFIGURAR_LOCALMENTE'):
        os.environ['DB_PASSWORD']=getpass('Contraseña del administrador de la base de pruebas: ')
    raiz=Path(__file__).resolve().parents[1]
    with conexion(configuracion()['DB_USER'],configuracion()['DB_PASSWORD']) as conn:
        if not conn.execute("SELECT to_regclass('migrival_demo.trabajador') AS tabla").fetchone()['tabla']:
            conn.execute((raiz/'pruebas/00_datos_prueba.sql').read_text(encoding='utf-8'))
        from config.migraciones import aplicar
        aplicar(conn,solo_actualizacion=False)
    os.environ['MIGRIVAL_PRUEBAS']='SI'
    try:
        for nombre in ['integracion.py','ampliadas.py','rc1.py','migracion.py']+(['interfaz.py'] if opciones.interfaz else []):
            subprocess.run([sys.executable,str(raiz/'pruebas'/nombre)],check=True)
    finally:
        os.environ.pop('DB_PASSWORD',None)

if __name__=='__main__':
    main()
