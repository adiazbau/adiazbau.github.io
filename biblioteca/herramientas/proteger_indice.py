#!/usr/bin/env python3
"""Depura y verifica los dos índices públicos manteniendo sus identificadores."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re

from manuales_restringidos import familia, ruta_restringida


def decode(path):
    if path.suffix == '.gz':
        return json.loads(gzip.decompress(path.read_bytes()))
    return json.loads(path.read_bytes())


def save(path, data):
    raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
    if path.suffix == '.gz':
        write_binary(path, raw)
    elif decode(path) != data:
        path.write_bytes(raw)


def write_binary(path, raw):
    if gzip.decompress(path.read_bytes()) != raw:
        path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))


def read_var(data, offset):
    value = shift = 0
    while True:
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
        shift += 7


def var(value):
    out = bytearray()
    while value >= 128:
        out.append((value & 127) | 128)
        value >>= 7
    out.append(value)
    return out


def filtrar_posiciones(data, denied):
    offset = document = last = removed = 0
    out = bytearray()
    while offset < len(data):
        delta, start = read_var(data, offset)
        document += delta
        count, offset = read_var(data, start)
        for _ in range(count):
            while data[offset] >= 128:
                offset += 1
            offset += 1
        if document in denied:
            removed += count
        else:
            out.extend(var(document - last))
            out.extend(data[start:offset])
            last = document
    return bytes(out), removed


def filtrar_fragmento(data, denied):
    offset = removed = removed_terms = 0
    out = bytearray()
    while offset < len(data):
        length, start = read_var(data, offset)
        name_end = start + length
        length, positions_start = read_var(data, name_end)
        end = positions_start + length
        postings, deleted = filtrar_posiciones(data[positions_start:end], denied)
        if postings:
            out.extend(data[offset:name_end])
            out.extend(var(len(postings)))
            out.extend(postings)
        else:
            removed_terms += 1
        removed += deleted
        offset = end
    return bytes(out), removed, removed_terms


def catalogo_base(path, denied, mapping):
    # La posición de cada ficha se usa en catalogo-vinculos.json.
    original = path.read_bytes()
    text = original.decode()
    entries = list(re.finditer(r'^    \{\r?\n.*?^    \}', text, re.M | re.S))
    if len(entries) != len(json.loads(original)):
        raise ValueError('Formato inesperado en el catálogo principal')
    edits = []
    for i, match in enumerate(entries):
        item = json.loads(match[0])
        route = mapping.get(str(i), {}).get('ruta_onedrive')
        work = familia(item.get('titulo'), item.get('autor'))
        if work or route in denied or any(ruta_restringida(item.get(k)) for k in ('nuevo_name', 'nuevo_nombre', 'archivo_original')):
            keep = {k: item[k] for k in ('titulo', 'autor', 'ano', 'editorial', 'isbn') if k in item}
            if work:
                keep['sin_texto_completo'] = True
                keep['ficha_historica'] = True
            replacement = '\n'.join('    ' + line for line in json.dumps(keep, ensure_ascii=False, indent=4).splitlines())
            edits.append((match.start(), match.end(), replacement.replace('\n', '\r\n') if '\r\n' in match[0] else replacement))
    for start, end, replacement in reversed(edits):
        text = text[:start] + replacement + text[end:]
    if text.encode() != original:
        path.write_bytes(text.encode())


def depurar(root, seeds):
    legacy = root / 'indice'
    pos = root / 'indice-pos'
    m = decode(pos / 'manifest.json')
    docs_path = pos / m['docs']
    docs = decode(docs_path)
    old_docs = decode(legacy / 'documentos.json')
    eq_path = root / 'equivalencias-edicion.json'
    equivalents = decode(eq_path)
    mappings_path = root / 'catalogo-vinculos.json'
    mappings = decode(mappings_path)
    additional_path = root / 'catalogo-adicional.json'
    additional = decode(additional_path)
    links = mappings['enlaces']
    routes = {r for r in docs['docs'] + old_docs if r}
    routes.update(e.get('ruta_onedrive') for e in list(links.values()) + additional + mappings.get('adicionales', []))
    pairs = list(docs['aliases'].items()) + list(equivalents.items())
    routes.update(r for pair in pairs for r in pair)
    denied = set(seeds) | {r for r in routes if ruta_restringida(r)}
    denied.update(e.get('ruta_onedrive') for e in additional if e.get('ruta_onedrive') and familia(e.get('titulo'), e.get('autor')))
    while True:
        extra = {r for pair in pairs if any(r in denied for r in pair) for r in pair} - denied
        if not extra:
            break
        denied.update(extra)

    catalogo_base(root / 'catalogo.json', denied, links)
    mappings['enlaces'] = {k: e for k, e in links.items() if e.get('ruta_onedrive') not in denied}
    mappings['adicionales'] = [e for e in mappings.get('adicionales', []) if e.get('ruta_onedrive') not in denied]
    save(mappings_path, mappings)
    save(additional_path, [e for e in additional if e.get('ruta_onedrive') not in denied and (e.get('sin_texto_completo') or not familia(e.get('titulo'), e.get('autor')))])
    save(eq_path, {a: b for a, b in equivalents.items() if a not in denied and b not in denied})
    identities_path = root / 'identidades-verificadas.json'
    identities = decode(identities_path)
    blocked_keys = {hashlib.sha256(r.encode()).hexdigest() for r in denied}
    groups = {v for k, v in identities.items() if k in blocked_keys}
    save(identities_path, {k: v for k, v in identities.items() if k not in blocked_keys and v not in groups})

    blocked_pos = {i for i, r in enumerate(docs['docs']) if not r or r in denied}
    affected_pos = sum(r in denied for r in docs['docs'])
    docs['aliases'] = {a: b for a, b in docs['aliases'].items() if a not in denied and b not in denied}
    docs['docs'] = [None if i in blocked_pos else r for i, r in enumerate(docs['docs'])]
    save(docs_path, docs)
    removed = terms = 0
    for p in pos.glob('*.gz'):
        if p == docs_path:
            continue
        if p.name == m.get('suplemento'):
            entries = decode(p)
            new = {}
            n = 0
            for term, postings in entries.items():
                current = {i: locations for i, locations in postings.items() if int(i) not in blocked_pos}
                n += sum(len(v) for i, v in postings.items() if int(i) in blocked_pos)
                if current:
                    new[term] = current
            m['posicionesSuplemento'] -= n
            save(p, new)
        elif re.fullmatch(r'[0-9a-f]{3}\.gz', p.name):
            data, n, t = filtrar_fragmento(gzip.decompress(p.read_bytes()), blocked_pos)
            removed += n
            terms += t
            if n:
                write_binary(p, data)
        elif re.fullmatch(r'h\d+(?:-\d+)?\.gz', p.name):
            data, n = filtrar_posiciones(gzip.decompress(p.read_bytes()), blocked_pos)
            removed += n
            if n:
                write_binary(p, data)
        else:
            raise ValueError(f'Formato posicional desconocido: {p.name}')
    if affected_pos:
        m['revision'] = f"{m['revision']}-manuales"
    m['posiciones'] -= removed
    m['terminos'] -= terms
    save(pos / 'manifest.json', m)

    blocked_old = {i for i, r in enumerate(old_docs) if not r or r in denied}
    lm_path = legacy / 'manifest.json'
    lm = decode(lm_path)
    count = refs = 0
    for key in lm['fragmentos']:
        p = legacy / (key + '.json')
        cleaned = {}
        for term, entries in decode(p).items():
            matched = [x for x in entries if x[0] not in blocked_old]
            if len(matched) >= 2:
                cleaned[term] = matched
                refs += len(matched)
        count += len(cleaned)
        save(p, cleaned)
    save(legacy / 'documentos.json', [None if i in blocked_old else r for i, r in enumerate(old_docs)])
    lm.update(terminos=count, relaciones=refs)
    save(lm_path, lm)
    print(f'Rutas protegidas: {len(denied)}. Documentos retirados del índice posicional: {affected_pos}. Posiciones retiradas: {removed}.')
    print(f'Documentos retirados del índice anterior: {sum(r in denied for r in old_docs)}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('biblioteca', type=Path)
    parser.add_argument('rutas_revisadas', type=Path, help='Lista privada de rutas verificadas y copias exactas')
    args = parser.parse_args()
    depurar(args.biblioteca, decode(args.rutas_revisadas))
