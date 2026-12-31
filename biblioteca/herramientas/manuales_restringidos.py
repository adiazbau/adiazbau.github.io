"""Reglas de exclusión para el catálogo y los índices de acceso público."""
import hashlib
import json
from pathlib import PurePosixPath, Path
import re
import subprocess
import unicodedata

POLICY = Path(__file__).resolve().parents[1] / 'manuales-restringidos.json'


def normalizar(value):
    text = unicodedata.normalize('NFKD', str(value or '').casefold())
    return re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in text if not unicodedata.combining(c))).strip()


def familia(title, author=''):
    name = normalizar(title)
    if re.fullmatch(r'(?:el )?derecho romano como introduccion al derech(?:o)?(?: edicion \d{4})?', name):
        return 'introduccion'
    if re.fullmatch(r'bases del sistema (?:juridico )?continental', name):
        return 'bases'
    if re.fullmatch(r'lecciones (?:de )?derecho romano(?: edicion \d{4})?', name) and 'diaz bautista' in normalizar(author):
        return 'lecciones'
    return None


def ruta_restringida(route):
    name = normalizar(PurePosixPath(route or '').stem)
    if familia(name):
        return True
    if re.fullmatch(r'(?:4 )?(?:el )?derecho romano como introduccion al derech(?:o)?(?: edicion \d{4})?', name):
        return True
    return bool(re.fullmatch(
        r'diaz bautista(?: cremades)?(?: adolfo(?: antonio)?)?(?: \d{4})? '
        r'(?:(?:el )?derecho romano como introduccion al derecho|derecho romano introduccion(?: derecho)?|'
        r'lecciones (?:de )?derecho romano)(?: \d{4})?', name,
    ))


def cargar_huellas():
    return set(json.loads(POLICY.read_text(encoding='utf-8'))['md5'])


def documento_restringido(route, digest=None, title='', author='', hashes=None):
    if ruta_restringida(route) or familia(title, author):
        return True
    return bool(digest and digest in (cargar_huellas() if hashes is None else hashes))


def huella(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'md5').hexdigest()


def portada_restringida(path):
    """Coteja portada y datos de edición de un PDF sin publicar su contenido."""
    result = subprocess.run(
        ['pdftotext', '-f', '1', '-l', '3', '-enc', 'UTF-8', str(path), '-'],
        capture_output=True, check=True, timeout=30,
    )
    text = normalizar(result.stdout.decode('utf-8', errors='replace'))
    compact = text.replace(' ', '')
    if any(isbn in compact for isbn in (
        '9788484258384', '9788415903253', '9788419628404',
        '9791388431098', '9791370404154',
    )):
        return True
    # El título aislado evita confundir una mención con la obra mencionada.
    lines = result.stdout.decode('utf-8', errors='replace').splitlines()
    for i, line in enumerate(lines):
        for size in (1, 2, 3):
            title = ' '.join(lines[i:i + size])
            if familia(title, 'diaz bautista') and 'diaz bautista' in text:
                return True
    return False


def candidato_publicable(path, revisar_portada=True):
    if ruta_restringida(path.name):
        return False
    try:
        if path.stat().st_size in json.loads(POLICY.read_text(encoding='utf-8'))['tamanos']:
            if huella(path) in cargar_huellas():
                return False
        return not revisar_portada or not portada_restringida(path)
    except (OSError, subprocess.SubprocessError):
        return False
