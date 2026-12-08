#!/usr/bin/env python3
"""Índice local privado de PDF de la Biblioteca de Ulpiano. No subir la BD a GitHub."""
import argparse, os, pathlib, sqlite3, subprocess, shutil
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raiz',type=pathlib.Path,default=pathlib.Path('/mnt/Datos/OneDrive/Biblioteca Juridica'))
    p.add_argument('--bd',type=pathlib.Path,default=pathlib.Path.home()/'.local/share/biblioteca-ulpiano/texto.sqlite')
    p.add_argument('--buscar');p.add_argument('--limite',type=int,default=0)
    a=p.parse_args();os.umask(0o077)
    if a.buscar is not None:
        if not a.bd.is_file():p.error('No existe índice local')
        db=sqlite3.connect(a.bd.resolve().as_uri()+'?mode=ro',uri=True)
        terms=[w.replace('"','""') for w in a.buscar.split() if w.strip()]
        if not terms:p.error('Consulta vacía')
        for path, in db.execute('SELECT ruta FROM texto WHERE texto MATCH ? ORDER BY rank LIMIT 50',(' AND '.join('"'+w+'"' for w in terms),)):print(path)
        return
    if not a.raiz.is_dir():p.error('No existe la carpeta de origen')
    if not shutil.which('pdftotext'):p.error('Falta pdftotext; instala poppler-utils')
    if a.bd.resolve().is_relative_to(a.raiz.resolve()):p.error('El índice debe estar fuera de OneDrive')
    a.bd.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(a.bd)
    os.chmod(a.bd,0o600)
    db.execute('CREATE TABLE IF NOT EXISTS archivos(ruta TEXT PRIMARY KEY,size INTEGER,mtime INTEGER,estado TEXT)')
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS texto USING fts5(ruta UNINDEXED, contenido, tokenize='unicode61 remove_diacritics 2')")
    n=0
    for f in sorted(a.raiz.rglob('*')):
        if not f.is_file() or f.suffix.lower()!='.pdf' or f.is_symlink():continue
        ruta=str(f.relative_to(a.raiz)); st=f.stat()
        if db.execute('SELECT 1 FROM archivos WHERE ruta=? AND size=? AND mtime=? AND estado IN (?,?)',(ruta,st.st_size,st.st_mtime_ns,'OK','SIN_TEXTO')).fetchone():continue
        try:
            r=subprocess.run(['pdftotext','-enc','UTF-8',str(f),'-'],capture_output=True,timeout=180)
            if r.returncode: raise RuntimeError('pdftotext')
            contenido=r.stdout.decode('utf-8',errors='replace')
            estado='OK' if contenido.strip() else 'SIN_TEXTO'
        except (OSError,subprocess.TimeoutExpired,RuntimeError):
            contenido='';estado='ERROR'
        with db:
            db.execute('DELETE FROM texto WHERE ruta=?',(ruta,))
            if estado=='OK':db.execute('INSERT INTO texto VALUES (?,?)',(ruta,contenido))
            db.execute('INSERT OR REPLACE INTO archivos VALUES (?,?,?,?)',(ruta,st.st_size,st.st_mtime_ns,estado))
        n+=1
        if n%10==0:print(f'Procesados: {n}',flush=True)
        if a.limite and n>=a.limite:break
    print('Estado del índice:',list(db.execute('SELECT estado,count(*) FROM archivos GROUP BY estado')))
if __name__=='__main__':main()
