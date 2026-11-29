"""Aplicación ordenada. Nunca reejecuta vistas antiguas sobre una base RC1."""
from config.database import carpeta

def aplicar(conn,solo_actualizacion=True,notificar=lambda _s:None):
    version=0
    if conn.execute("SELECT to_regclass('migrival_app.migracion') AS t").fetchone()['t']:
        version=conn.execute("SELECT coalesce(max(version),0) AS v FROM migrival_app.migracion").fetchone()['v']
    if version>101:
        raise ValueError('La base corresponde a una versión posterior. Use un cliente compatible.')
    ejecutados=[]
    for p in sorted((carpeta()/'sql').glob('0*.sql')):
        if (version>=100 and p.name[:2]<'09') or (solo_actualizacion and p.name[:2]<'06'):
            continue
        notificar('Aplicando '+p.name)
        conn.execute(p.read_text(encoding='utf-8'))
        ejecutados.append(p.name)
    return ejecutados
