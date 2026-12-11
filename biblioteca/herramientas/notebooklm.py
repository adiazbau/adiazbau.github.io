#!/usr/bin/env python3
"""Prepara fuentes de texto íntegro de Ulpiano en un directorio privado."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile

ROOT = Path('/mnt/Datos/OneDrive/Biblioteca Juridica')
STATE = Path.home() / '.local/share/biblioteca-ulpiano'
CATALOG = Path(__file__).resolve().parents[1]
# Márgenes para la conversión y para las diferencias de tokenización.
LIMITS = (950_000, 450_000)
PENDING = 'Por clasificar'


def read_json(path, default):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else default


def save(path, data):
    if path.exists() and path.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def save_json(path, value):
    save(path, (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode())


def inventory(root):
    for path in sorted(root.rglob('*')):
        if path.suffix.lower() == '.pdf' and not path.is_symlink() and path.is_file():
            if path.resolve().is_relative_to(root):
                stat = path.stat()
                yield path.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns


def bibliografia(catalog):
    links = read_json(catalog / 'catalogo-vinculos.json', {}).get('enlaces', {})
    out = {}
    for ordinal, entry in enumerate(read_json(catalog / 'catalogo.json', [])):
        route = links.get(str(ordinal), {}).get('ruta_onedrive')
        if route:
            out.setdefault(route, entry)
    for entry in read_json(catalog / 'catalogo-adicional.json', []):
        if entry.get('ruta_onedrive'):
            out[entry['ruta_onedrive']] = entry
    return out


SUBJECTS = {
    'civil': 'Derecho civil',
    'romano': 'Derecho romano',
    'procesal': 'Derecho procesal',
    'penal': 'Derecho penal',
    'administrativo': 'Derecho administrativo',
    'mercantil': 'Derecho mercantil',
    'constitucional': 'Derecho constitucional',
    'internacional': 'Derecho internacional',
    'laboral': 'Derecho laboral',
    'tributario': 'Derecho tributario',
    'fiscal': 'Derecho tributario',
}
SUBJECT_PATTERN = re.compile(r'\bderecho (' + '|'.join(SUBJECTS) + r')\b', re.I)


def materia(route, entry):
    parts = route.split('/')
    if parts[0] == 'Civil':
        return 'Derecho civil'
    if parts[0] == 'Derecho Romano':
        known = {
            'proceso romano': 'Derecho romano · Proceso',
            'Fuentes': 'Derecho romano · Fuentes',
        }
        return known.get(parts[1], 'Derecho romano')
    if parts[0] == 'Libros' and len(parts) >= 3:
        if parts[1].lower() in SUBJECTS:
            return SUBJECTS[parts[1].lower()]
    for field in ('tematica_breve', 'tematica'):
        values = {SUBJECTS[key.lower()] for key in SUBJECT_PATTERN.findall(entry.get(field) or '')}
        if len(values) == 1:
            return values.pop()
    return PENDING


def current_text(path):
    try:
        process = subprocess.run(
            ['pdftotext', '-enc', 'UTF-8', str(path), '-'],
            capture_output=True, timeout=180, check=True,
        )
        content = process.stdout.decode('utf-8')
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return 'ERROR', ''
    return ('OK', content) if content.strip() else ('SIN_TEXTO', '')


def header(route, digest, entry):
    identity = 'Clave provisional' if digest.startswith('inventario-') else 'Documento SHA-256'
    lines = [f'{identity} {digest}']
    for key, label in (('autor', 'Autor'), ('titulo', 'Título'), ('ano', 'Año'),
                       ('edicion', 'Edición')):
        value = entry.get(key)
        if value and str(value).strip().lower() not in ('no identificado', 'desconocido'):
            lines.append(f'{label} — {value}')
    if 'titulo' not in entry or not entry['titulo']:
        lines.append('Nombre del archivo — ' + Path(route).name)
    return '\n\n' + '\n'.join(lines) + '\n\n'


def measure(text):
    return len(text.encode('utf-16-le')) // 2, len(text.split())


def chunks(content):
    # Poppler imprime un salto al final de cada página, incluida la última.
    # El ordinal es el del PDF, que puede diferir de la paginación impresa.
    pages = content[:-1].split('\f') if content.endswith('\f') else [content]
    for number, page in enumerate(pages, 1):
        marker = f'\n[PDF, página {number}]\n' if content.endswith('\f') else '\n'
        # Una página excepcionalmente larga sigue íntegra en fragmentos sucesivos.
        for start in range(0, max(1, len(page)), 200_000):
            yield marker + ('[continuación]\n' if start else '') + page[start:start+200_000]


class Volumes:
    def __init__(self, path, capacity):
        self.path = path
        self.capacity = capacity
        self.active = {}
        self.manifest = []

    def flush(self, group):
        number, pieces, chars, words, _ = self.active[group]
        audience, subject = group
        slug = hashlib.sha256(subject.encode()).hexdigest()[:16]
        key = f'{audience}-{slug}-{number:04}'
        data = ''.join(pieces).encode()
        save(self.path / (key + '.txt'), data)
        self.manifest.append(dict(
            clave=key, acceso=audience, materia=subject, volumen=number,
            palabras=words,
            unidades_utf16=chars, sha256=hashlib.sha256(data).hexdigest(),
        ))

    def add(self, group, heading, content):
        number, pieces, chars, words, _ = self.active.get(group, (1, [], 0, 0, None))
        last_heading = None
        prefix_chars, prefix_words = measure(heading)
        for part in chunks(content):
            delta_chars, delta_words = measure(part)
            extra_chars, extra_words = (0, 0) if last_heading else (prefix_chars, prefix_words)
            if chars + delta_chars + extra_chars > LIMITS[0] or words + delta_words + extra_words > LIMITS[1]:
                if not pieces:
                    raise ValueError('Una cabecera bibliográfica supera el límite del volumen')
                self.active[group] = number, pieces, chars, words, None
                self.flush(group)
                number, pieces, chars, words, last_heading = number + 1, [], 0, 0, None
                extra_chars, extra_words = prefix_chars, prefix_words
                if delta_chars + extra_chars > LIMITS[0] or delta_words + extra_words > LIMITS[1]:
                    raise ValueError('Un fragmento supera el límite del volumen')
            if not last_heading:
                pieces.append(heading)
            pieces.append(part)
            chars += delta_chars + extra_chars
            words += delta_words + extra_words
            last_heading = heading
        self.active[group] = number, pieces, chars, words, None

    def finish(self):
        for group in sorted(self.active):
            self.flush(group)
        # Mantiene las asignaciones anteriores mientras quepan en el plan elegido.
        self.manifest.sort(key=lambda row: (row['acceso'], row['materia'], row['volumen']))
        previous = read_json(self.path / 'informe.json', {})
        old = {row['clave']: row['cuaderno'] for row in previous.get('volumenes', [])}
        counts = Counter()
        for row in self.manifest:
            number = old.get(row['clave'])
            slot = (row['acceso'], number)
            if number and counts[slot] < self.capacity:
                row['cuaderno'] = number
                counts[slot] += 1
        for row in self.manifest:
            if 'cuaderno' not in row:
                number = 1
                while counts[row['acceso'], number] >= self.capacity:
                    number += 1
                row['cuaderno'] = number
                counts[row['acceso'], number] += 1
        return self.manifest


def prepare(root, db, output, catalog=CATALOG, extract=True, capacity=None, sync=False,
            extracted=None, retry_errors=False):
    root, db, output = root.resolve(), db.resolve(), output.resolve()
    if any(output.is_relative_to(path) for path in (root, CATALOG.parent, catalog.resolve())):
        raise ValueError('El directorio privado debe quedar fuera de la biblioteca y del repositorio')
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.stat().st_uid != os.getuid() or output.stat().st_mode & 0o077:
        raise PermissionError('El directorio de trabajo debe ser privado (0700)')
    with (output / 'volumenes.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        config = read_json(output / 'drive.json', {})
        capacity = capacity or config.get('fuentes_por_cuaderno', 50)
        if capacity not in (50, 100, 300, 500, 600):
            raise ValueError('Capacidad por cuaderno desconocida')
        report = build(root, db, output, catalog, extract, capacity, extracted or {}, retry_errors)
        if sync and config:
            from notebooklm_drive import synchronize
            if not report['totales']['pdf']:
                raise ValueError('El inventario local está vacío. Se suspende la sincronización')
            report['drive'] = synchronize(output, report['volumenes'], config)
            save_json(output / 'informe.json', report)
        return report


def build(root, db, output, catalog, extract, capacity, extracted, retry_errors):
    if not root.is_dir():
        raise FileNotFoundError('La biblioteca local no está montada')
    approvals = read_json(output / 'derechos.json', {})
    metadata = bibliografia(catalog)
    volumes = Volumes(output, capacity)
    counts, totals, issues = Counter(), Counter(), defaultdict(list)
    # El índice FTS permanece de solo lectura y la caché guarda solo altas o cambios.
    index = db.as_uri() + '?mode=ro' if db.exists() else ':memory:'
    with closing(sqlite3.connect(index, uri=True)) as source, closing(
        sqlite3.connect(output / 'incremental.sqlite')
    ) as cache:
        if index == ':memory:':
            source.executescript('''CREATE TABLE archivos(ruta,size,mtime,estado);
                                 CREATE TABLE texto_content(c0,c1);''')
        cache.execute('''CREATE TABLE IF NOT EXISTS archivos (
            ruta TEXT PRIMARY KEY, size INTEGER, mtime INTEGER, sha TEXT,
            estado TEXT, texto TEXT)''')
        source.execute('BEGIN')
        indexed = {r: (s, m, e) for r, s, m, e in source.execute(
            'SELECT ruta,size,mtime,estado FROM archivos'
        )}
        files = list(inventory(root))
        routes = {route for route, _, _ in files}
        totals.update(pdf=len(files), indice_ausentes=len(indexed.keys() - routes))
        (output / 'incremental.sqlite').chmod(0o600)
        by_size = Counter(size for _, size, _ in files)
        groups = defaultdict(list)
        for route, size, mtime in files:
            groups[size].append((route, mtime))
        # Para el diagnóstico basta comparar bytes entre archivos del mismo tamaño.
        # La generación normal asigna SHA-256 real a todos los originales.
        work = defaultdict(list)
        new_hashes = 0
        for size, entries in groups.items():
            for route, mtime in entries:
                path = root / route
                saved = cache.execute('SELECT size,mtime,sha FROM archivos WHERE ruta=?', (route,)).fetchone()
                if saved and saved[:2] == (size, mtime) and saved[2]:
                    digest = saved[2]
                elif extract or by_size[size] > 1:
                    with path.open('rb') as handle:
                        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
                    stat = path.stat()
                    if (stat.st_size, stat.st_mtime_ns) != (size, mtime):
                        raise RuntimeError(f'El original cambió durante la lectura: {route}')
                else:
                    digest = 'inventario-' + hashlib.sha256(route.encode()).hexdigest()
                work[digest].append((route, size, mtime))
                if extract and (not saved or saved != (size, mtime, digest)):
                    cache.execute('INSERT OR REPLACE INTO archivos VALUES (?,?,?,?,NULL,NULL)',
                                  (route, size, mtime, digest))
                    new_hashes += 1
                    if new_hashes % 32 == 0:
                        cache.commit()
        cache.commit()
        totals['documentos_unicos'] = len(work)
        totals['copias_exactas'] = len(files) - len(work)
        text_rows = defaultdict(list)
        for rowid, route in source.execute('SELECT rowid, c0 FROM texto_content'):
            text_rows[route].append(rowid)
        totals['filas_texto_sqlite'] = sum(map(len, text_rows.values()))

        def preference(item):
            route, size, mtime = item
            previous = indexed.get(route, ())
            return (previous != (size, mtime, 'OK'), subject_of(route) == PENDING,
                    not metadata.get(route), route)

        def subject_of(route):
            return materia(route, metadata.get(route, {}))

        # Mantiene el orden de las obras ya asignadas y agrega las nuevas al final.
        order = read_json(output / 'orden.json', [])
        known = set(order)
        order = [key for key in order if key in work] + sorted(work.keys() - known)
        for digest in order:
            copies = work[digest]
            route, size, mtime = min(copies, key=preference)
            record = cache.execute(
                'SELECT estado,texto FROM archivos WHERE ruta=? AND size=? AND mtime=? AND sha=?',
                (route, size, mtime, digest),
            ).fetchone()
            status, content = 'SIN_INDEXAR', ''
            previous = indexed.get(route, ())
            cached = bool(record and record[0] and (record[0] != 'ERROR' or not retry_errors))
            if cached:
                status, content = record
            elif previous[:2] == (size, mtime):
                status = previous[2]
                ids = text_rows.get(route, [])
                if status == 'OK' and len(ids) == 1:
                    content, = source.execute(
                        'SELECT c1 FROM texto_content WHERE rowid=?', ids
                    ).fetchone()
                elif status == 'OK':
                    status = 'SIN_INDEXAR'
            if extract and not cached and status in {'ERROR', 'SIN_INDEXAR'}:
                ready = extracted.get(route)
                if ready and ready[:2] == (size, mtime):
                    status, content = ready[2:]
                else:
                    status, content = current_text(root / route)
                    totals['extracciones'] += 1
                stat = (root / route).stat()
                if (stat.st_size, stat.st_mtime_ns) != (size, mtime):
                    raise RuntimeError(f'El original cambió durante la extracción: {route}')
                record = status, content
            if extract and not cached and record and record[0]:
                with cache:
                    cache.execute('INSERT OR REPLACE INTO archivos VALUES (?,?,?,?,?,?)',
                                  (route, size, mtime, digest, *(record or (None, None))))
            counts[status] += 1
            if status != 'OK':
                issues[status].append(route)
                continue
            totals['caracteres'] += len(content)
            totals['palabras'] += len(content.split())
            if content.endswith('\f'):
                totals['documentos_con_paginas'] += 1
                pages = content[:-1].split('\f')
                blank = sum(not page.strip() for page in pages)
                totals['paginas_pdf'] += len(pages)
                totals['paginas_sin_texto'] += blank
                if blank:
                    issues['REVISAR_PAGINAS_SIN_TEXTO'].append(route)
                if blank * 2 >= len(pages):
                    issues['MITAD_O_MAS_SIN_TEXTO'].append(route)
            if '\ufffd' in content:
                issues['REVISAR_CARACTERES'].append(route)
            best = min(copies, key=lambda item: (subject_of(item[0]) == PENDING,
                                                not metadata.get(item[0]), item[0]))[0]
            rights = approvals.get(digest, {})
            evidence = rights.get('evidencia')
            public = rights.get('acceso') == 'publico' and isinstance(evidence, str) and evidence.strip()
            subject = rights.get('materia') or subject_of(best)
            entry = metadata.get(best) or metadata.get(route, {})
            heading = header(best, digest, {**entry, **rights.get('bibliografia', {})})
            volumes.add(('publico' if public else 'privado', subject), heading, content)
        manifest = volumes.finish()
        save_json(output / 'orden.json', order)
        report = dict(totales=dict(totals), estados=dict(counts), pendientes=dict(issues),
                      volumenes=manifest, fuentes_por_cuaderno=capacity)
        save_json(output / 'informe.json', report)
        # Únicamente derivados propios. El manifiesto vigente determina qué se sincroniza.
        active = {row['clave'] + '.txt' for row in manifest}
        for path in output.glob('*.txt'):
            if re.fullmatch(r'(publico|privado)-[a-f0-9]{16}-\d{4,}\.txt', path.name) and path.name not in active:
                path.unlink()
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raiz', type=Path, default=ROOT)
    parser.add_argument('--bd', type=Path, default=STATE / 'texto.sqlite')
    parser.add_argument('--salida', type=Path)
    parser.add_argument('--solo-indexado', action='store_true',
                        help='Diagnóstico aislado, sin extraer PDF pendientes')
    parser.add_argument('--fuentes', type=int, choices=(50, 100, 300, 500, 600))
    parser.add_argument('--sincronizar', action='store_true',
                        help='Actualiza Drive según la configuración privada drive.json')
    parser.add_argument('--reintentar-errores', action='store_true',
                        help='Repite la extracción de originales que registraron un error')
    args = parser.parse_args()
    os.umask(0o077)
    if args.sincronizar and args.solo_indexado:
        parser.error('El diagnóstico aislado no sincroniza Drive')
    output = args.salida or STATE / ('notebooklm-diagnostico' if args.solo_indexado else 'notebooklm')
    result = prepare(args.raiz, args.bd, output, extract=not args.solo_indexado,
                     capacity=args.fuentes, sync=args.sincronizar,
                     retry_errors=args.reintentar_errores)
    print(json.dumps({**result['totales'], **result['estados'],
                      'volumenes': len(result['volumenes'])}, ensure_ascii=False))


if __name__ == '__main__':
    main()
