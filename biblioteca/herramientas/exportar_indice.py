#!/usr/bin/env python3
"""Exporta un índice invertido sin posiciones ni textos. No publica nada."""
import argparse, collections, json, pathlib, sqlite3, os, re, unicodedata
from manuales_restringidos import candidato_publicable

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')
def shard(s):
    h=0
    for c in s: h=(31*h+ord(c))%1024
    return f'{h:03x}'
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bd',type=pathlib.Path,default=pathlib.Path.home()/'.local/share/biblioteca-ulpiano/texto.sqlite')
    p.add_argument('--salida',type=pathlib.Path,default=pathlib.Path.home()/'indice-ulpiano-revision')
    p.add_argument('--rutas-aprobadas',type=pathlib.Path,help='JSON con lista de rutas relativas previamente revisadas; sin ella, la salida es solo privada')
    p.add_argument('--raiz',type=pathlib.Path,default=pathlib.Path('/mnt/Datos/OneDrive/Biblioteca Juridica'))
    p.add_argument('--min-docs',type=int,default=2)
    p.add_argument('--limite',type=int,default=0)
    a=p.parse_args();os.umask(0o077)
    if a.min_docs<2:p.error('Se requieren al menos dos documentos por término')
    if not a.bd.is_file():p.error('No existe la base de datos')
    if a.salida.exists():p.error('La salida ya existe; elige otra carpeta')
    a.salida.mkdir(parents=True)
    db=sqlite3.connect(a.bd.resolve().as_uri()+'?mode=ro',uri=True)
    aprobadas=None if not a.rutas_aprobadas else set(json.loads(a.rutas_aprobadas.read_text()))
    docs={}
    for rowid,ruta in db.execute("SELECT texto.rowid,texto.ruta FROM texto JOIN archivos ON archivos.ruta=texto.ruta WHERE archivos.estado='OK' ORDER BY texto.rowid"):
        if aprobadas is not None and (ruta not in aprobadas or not candidato_publicable(a.raiz / ruta)):continue
        docs[rowid]=ruta
        if a.limite and len(docs)>=a.limite:break
    ids={r:i for i,r in enumerate(docs)}
    db.execute("CREATE VIRTUAL TABLE temp.vocab USING fts5vocab(main,texto,'instance')")
    # A single pass over vocabulary; only unordered document membership and counts.
    handles=set(); total=0; postings=0
    def flush(term, counts):
        nonlocal total,postings
        if len(counts)<a.min_docs:return
        key=shard(term)
        handles.add(key)
        with open(a.salida/(key+'.jsonl'),'a',encoding='utf8') as f:
            f.write(json.dumps([term,sorted(counts.items())],ensure_ascii=False,separators=(',',':'))+'\n')
        total+=1;postings+=len(counts)
        if total%10000==0:print(f'Términos exportados: {total}',flush=True)
    prev=None;counts=collections.Counter()
    for term,doc in db.execute("SELECT term,doc FROM temp.vocab WHERE col='contenido'"):
        if term!=prev:
            if prev is not None:flush(prev,counts)
            prev=term;counts=collections.Counter()
        if doc in ids and 2<=len(term)<=50 and term.isalpha():counts[ids[doc]]+=1
    if prev is not None:flush(prev,counts)
    for key in handles:
        src=a.salida/(key+'.jsonl'); dst=a.salida/(key+'.json')
        with dst.open('w',encoding='utf8') as out,src.open(encoding='utf8') as inp:
            out.write('{');first=True
            for line in inp:
                t,v=json.loads(line)
                if not first:out.write(',')
                first=False
                out.write(json.dumps(t,ensure_ascii=False)+':'+json.dumps(v,separators=(',',':')))
            out.write('}')
        src.unlink()
    (a.salida/'documentos.json').write_text(json.dumps(list(docs.values()),ensure_ascii=False),encoding='utf8')
    stats={'version':1,'documentos':len(docs),'terminos':total,'relaciones':postings,'fragmentos':sorted(handles),'revision_privada':aprobadas is None}
    (a.salida/'manifest.json').write_text(json.dumps(stats,ensure_ascii=False),encoding='utf8')
    print(json.dumps(stats,ensure_ascii=False));print('Tamaño total:',sum(f.stat().st_size for f in a.salida.iterdir()),'bytes')
    print('No se ha publicado nada. Revisar los documentos y términos antes de subir.')
if __name__=='__main__':main()
