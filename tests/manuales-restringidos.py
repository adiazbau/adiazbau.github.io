"""Verifica que los manuales conservan ficha y carecen de posiciones públicas."""
import gzip
import json
from pathlib import Path
import re
import sys

base = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
biblioteca = base / 'biblioteca'
sys.path.insert(0, str(biblioteca / 'herramientas'))
from manuales_restringidos import documento_restringido, familia, ruta_restringida
from proteger_indice import decode, filtrar_fragmento, filtrar_posiciones, var


def rutas(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield from rutas(key)
            yield from rutas(child)
    elif isinstance(value, list):
        for child in value:
            yield from rutas(child)
    elif isinstance(value, str) and value.lower().endswith('.pdf'):
        yield value


def comprobar_rutas(value, private):
    for route in rutas(value):
        assert route not in private and not ruta_restringida(route), 'Ruta protegida en un artefacto público'


def main():
    private = set(json.loads(Path(sys.argv[2]).read_text())) if len(sys.argv) > 2 else set()
    fichas = [x for x in decode(biblioteca / 'catalogo-adicional.json') if x.get('sin_texto_completo')]
    assert {familia(x['titulo'], x['autor']) for x in fichas} == {'introduccion', 'bases', 'lecciones'}
    assert {x['ano'] for x in fichas if familia(x['titulo'], x['autor']) == 'introduccion'} == {2010, 2013, 2019, 2023}
    assert all(not x.get('ruta_onedrive') and not x.get('archivo_original') for x in fichas)
    assert not documento_restringido('LECCIONES_DERECHO_CIVIL.pdf', title='Lecciones de Derecho Civil')
    assert not documento_restringido('La introducción a las ciencias jurídicas en el COU.pdf')
    assert documento_restringido('DIAZ_BAUTISTA_2019_DERECHO_ROMANO_INTRODUCCION.pdf')
    assert documento_restringido('nombre-nuevo.pdf', 'ejemplo', hashes={'ejemplo'})
    fixture = b''.join(var(n) for n in (2, 1, 3, 3, 1, 8, 2, 2, 4, 9))
    expected = b''.join(var(n) for n in (2, 1, 3, 5, 2, 4, 9))
    assert filtrar_posiciones(fixture, {5}) == (expected, 1)

    for name in ('catalogo.json', 'catalogo-adicional.json', 'catalogo-vinculos.json',
                 'equivalencias-edicion.json'):
        comprobar_rutas(decode(biblioteca / name), private)

    pos = biblioteca / 'indice-pos'
    m = decode(pos / 'manifest.json')
    docs = decode(pos / m['docs'])
    comprobar_rutas(docs, private)
    blocked = {i for i, r in enumerate(docs['docs']) if not r}
    assert blocked
    for p in pos.glob('*.gz'):
        if p.name == m['docs']:
            continue
        if p.name == m.get('suplemento'):
            assert all(int(i) not in blocked for rows in decode(p).values() for i in rows)
            continue
        raw = gzip.decompress(p.read_bytes())
        if re.fullmatch(r'[0-9a-f]{3}\.gz', p.name):
            assert filtrar_fragmento(raw, blocked)[1] == 0
        elif p.name.startswith('h'):
            assert filtrar_posiciones(raw, blocked)[1] == 0
        else:
            raise ValueError(f'Formato no comprobado: {p.name}')

    legacy = biblioteca / 'indice'
    paths = decode(legacy / 'documentos.json')
    comprobar_rutas(paths, private)
    for name in decode(legacy / 'manifest.json')['fragmentos']:
        assert all(paths[i] for rows in decode(legacy / (name + '.json')).values() for i, _ in rows)
    print(f'{len(fichas)} fichas verificadas y {len(blocked)} identificadores sin rutas ni posiciones públicas.')


if __name__ == '__main__':
    main()
