#!/usr/bin/env python3
"""Deduplica el índice invertido existente sin modificarlo ni publicar datos."""
import argparse, collections, json, os, pathlib, re
def rank(p):
    return (0 if p.startswith(('Civil/','Derecho Romano/','Libros/')) else 1 if p.startswith('Repositorio_Doctorandos/') else 2,len(p),p)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--arriba',type=pathlib.Path,default=pathlib.Path.home()/'indice-ulpiano-revision')
    p.add_argument('--huellas',type=pathlib.Path,default=pathlib.Path.home()/'huellas-onedrive.txt')
    p.add_argument('--salida',type=pathlib.Path,default=pathlib.Path.home()/'indice-ulpiano-deduplicado')
    a=p.parse_args();os.umask(0o077)
    if a.salida.exists():p.error('La carpeta de salida ya existe')
    docs=json.loads((a.arriba/'documentos.json').read_text())
    manifest=json.loads((a.arriba/'manifest.json').read_text())
    if manifest['documentos']!=len(docs):p.error('Manifiesto incoherente')
    hashes={}
    for line in a.huellas.read_text().splitlines():
        h,sep,ruta=line.partition('  ')
        if sep and re.fullmatch('[0-9a-fA-F]{32}',h):hashes[ruta]=h.lower()
    groups=collections.defaultdict(list)
    for i,r in enumerate(docs):groups[hashes.get(r,'ruta:'+r)].append(i)
    # Keep exactly one actual indexed file per identical byte sequence.
    representatives=[min(ids,key=lambda i:rank(docs[i])) for ids in groups.values()]
    representatives.sort()
    newids={i:j for j,i in enumerate(representatives)}
    a.salida.mkdir()
    total=postings=0;files=[]
    for k in manifest['fragmentos']:
        if not re.fullmatch('[0-3][0-9a-f]{2}',k):raise ValueError('Fragmento inválido')
        src=json.loads((a.arriba/(k+'.json')).read_text())
        dst={}
        for term,entries in src.items():
            vals=[[newids[i],count] for i,count in entries if i in newids]
            if len(vals)>=2:dst[term]=vals;postings+=len(vals)
        if dst:
            (a.salida/(k+'.json')).write_text(json.dumps(dst,ensure_ascii=False,separators=(',',':')))
            total+=len(dst);files.append(k)
    (a.salida/'documentos.json').write_text(json.dumps([docs[i] for i in representatives],ensure_ascii=False))
    result=dict(version=1,documentos=len(representatives),terminos=total,relaciones=postings,fragmentos=files,revision_privada=True)
    (a.salida/'manifest.json').write_text(json.dumps(result))
    print('Documentos únicos:',len(representatives),'Copias apartadas del índice:',len(docs)-len(representatives),'Sin huella:',sum(r not in hashes for r in docs))
    print('Términos:',total,'Relaciones:',postings,'Fragmentos:',len(files))
    print('Tamaño (bytes):',sum(f.stat().st_size for f in a.salida.iterdir()))
    print('Salida privada; no se ha publicado nada.')
if __name__=='__main__':main()
