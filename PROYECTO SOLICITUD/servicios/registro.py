"""Registro técnico local acotado. Excluye claves, parámetros SQL y binarios."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import os

def error_tecnico(error,operacion):
    try:
        base=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local'/'state')))/'Migrival'/'logs'
        base.mkdir(parents=True,exist_ok=True,mode=0o700)
        logger=logging.getLogger('migrival')
        if not logger.handlers:
            path=base/'tecnico.log'
            handler=RotatingFileHandler(path,maxBytes=524288,backupCount=3,encoding='utf-8')
            handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
            path.chmod(0o600)
        logger.error('%s clase=%s sqlstate=%s',operacion,type(error).__name__,getattr(error,'sqlstate',None))
    except OSError:
        pass
