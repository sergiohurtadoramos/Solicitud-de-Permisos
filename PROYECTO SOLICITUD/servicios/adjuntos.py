"""Validación estructural y guardado explícito. No abre ni ejecuta documentos."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import os
import warnings
from zipfile import ZipFile

import olefile
from PIL import Image
from pypdf import PdfReader
from pypdf.generic import DictionaryObject, ArrayObject, IndirectObject
from defusedxml import ElementTree


@dataclass(frozen=True)
class Archivo:
    nombre: str
    tipo: str
    contenido: bytes
    resumen: str

    @property
    def tamano(self):
        return len(self.contenido)


def nombre_seguro(nombre):
    if not nombre or len(nombre)>180 or re.search(r'[\\/:*?"<>|\x00-\x1f]',nombre) or nombre.endswith(('.', ' ')):
        raise ValueError("El nombre del archivo contiene caracteres o rutas no permitidos.")
    if nombre.split('.')[0].upper() in {"CON","PRN","AUX","NUL",*[f"COM{i}" for i in range(1,10)],*[f"LPT{i}" for i in range(1,10)]}:
        raise ValueError("El nombre del archivo está reservado por Windows.")
    return nombre


def validar_bytes(nombre, contenido, max_bytes=10485760):
    nombre_seguro(nombre)
    ext=Path(nombre).suffix.lower().lstrip('.')
    if ext not in ('pdf','doc','docx','jpg','jpeg','png'):
        raise ValueError("Seleccione PDF, DOC, DOCX, JPG, JPEG o PNG.")
    if not 0<len(contenido)<=max_bytes:
        raise ValueError(f"El archivo debe ocupar entre 1 y {max_bytes//1048576} MB.")
    try:
        if ext in ('jpg','jpeg','png'):
            with warnings.catch_warnings():
                warnings.simplefilter('error',Image.DecompressionBombWarning)
                with Image.open(BytesIO(contenido),formats=['PNG'] if ext=='png' else ['JPEG']) as im:
                    if im.format != ('PNG' if ext=='png' else 'JPEG') or im.width*im.height>20000000:
                        raise ValueError("Formato de imagen incompatible o imagen demasiado grande.")
                    im.verify()
                with Image.open(BytesIO(contenido),formats=['PNG'] if ext=='png' else ['JPEG']) as im:
                    im.load()
        elif ext=='docx':
            with ZipFile(BytesIO(contenido)) as z:
                infos=z.infolist()
                if len(infos)>1000 or sum(i.file_size for i in infos)>50*1048576:
                    raise ValueError("El documento comprimido supera los límites de procesamiento.")
                if len({i.filename for i in infos})!=len(infos):
                    raise ValueError("El documento contiene entradas duplicadas.")
                names=[i.filename for i in infos]
                if '[Content_Types].xml' not in names or 'word/document.xml' not in names:
                    raise ValueError("El contenido no corresponde a un documento DOCX.")
                for i in infos:
                    name=i.filename.lower()
                    if '..' in Path(name).parts or '\\' in name or name.startswith('/') or any(w in name for w in ('vba','activex','embeddings/')) or name.endswith(('.exe','.dll','.bin')):
                        raise ValueError("El documento contiene macros u objetos no admitidos.")
                    if name.endswith(('.xml','.rels')):
                        xml=z.read(i)
                        if len(xml)>5*1048576:
                            raise ValueError("Estructura XML demasiado grande.")
                        ElementTree.fromstring(xml)
                tipos=z.read('[Content_Types].xml')
                if b'macroEnabled' in tipos or b'vbaProject' in tipos:
                    raise ValueError("No se admiten documentos con macros.")
                if z.testzip() is not None:
                    raise ValueError("El documento está dañado.")
        elif ext=='doc':
            with olefile.OleFileIO(BytesIO(contenido)) as doc:
                names=['/'.join(n).lower() for n in doc.listdir()]
                if not doc.exists('WordDocument') or any(w in n for n in names for w in ('vba','macros','objectpool','activex')):
                    raise ValueError("El DOC contiene macros, objetos o una estructura incompatible.")
                fib=doc.openstream('WordDocument').read(32)
                if len(fib)<12 or fib[:2]!=b'\xec\xa5' or int.from_bytes(fib[10:12],'little') & 0x100:
                    raise ValueError("Documento Word inválido o cifrado.")
        else:
            if not contenido.startswith(b'%PDF-'):
                raise ValueError("El archivo no es un PDF.")
            reader=PdfReader(BytesIO(contenido),strict=True)
            if reader.is_encrypted or not 1<=len(reader.pages)<=500:
                raise ValueError("PDF cifrado o con demasiadas páginas.")
            pendientes=[reader.trailer]
            vistos=set()
            pasos=0
            peligros={'/JS','/JavaScript','/Launch','/EmbeddedFile','/EmbeddedFiles','/RichMedia','/OpenAction','/AA','/XFA'}
            while pendientes:
                item=pendientes.pop()
                pasos+=1
                if pasos>100000:
                    raise ValueError("El PDF tiene una estructura demasiado compleja.")
                if isinstance(item,IndirectObject):
                    key=(item.idnum,item.generation)
                    if key in vistos:
                        continue
                    vistos.add(key)
                    pendientes.append(item.get_object())
                elif isinstance(item,DictionaryObject):
                    if peligros.intersection(item.keys()) or str(item.get('/S','')) in peligros or str(item.get('/Type','')) in peligros:
                        raise ValueError("El PDF contiene acciones o adjuntos no admitidos.")
                    pendientes.extend(item.values())
                elif isinstance(item,ArrayObject):
                    pendientes.extend(item)
    except ValueError:
        raise
    except Exception:
        raise ValueError(f"El archivo {nombre} está dañado o su contenido no coincide con la extensión.") from None
    return Archivo(nombre,ext,contenido,sha256(contenido).hexdigest())


def leer_archivo(ruta,max_bytes):
    path=Path(ruta)
    if path.is_symlink():
        raise ValueError("Seleccione el documento original, no un enlace.")
    with path.open('rb') as f:
        contenido=f.read(max_bytes+1)
    return validar_bytes(path.name,contenido,max_bytes)


def guardar_copia(destino,contenido,resumen):
    if sha256(contenido).hexdigest()!=resumen:
        raise ValueError("La integridad del documento no pudo comprobarse.")
    path=Path(destino)
    creado=False
    try:
        with path.open('xb') as f:
            creado=True
            if os.name!='nt':
                os.fchmod(f.fileno(),0o600)
            f.write(contenido)
            f.flush()
            os.fsync(f.fileno())
    except Exception:
        if creado:
            path.unlink(missing_ok=True)
        raise
