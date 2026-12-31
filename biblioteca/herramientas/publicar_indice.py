#!/usr/bin/env python3
"""Exporta un índice público limitado a documentos del catálogo público verificado."""
import argparse,json,pathlib,re
from manuales_restringidos import candidato_publicable, cargar_huellas, documento_restringido
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--origen',type=pathlib.Path,default=pathlib.Path.home()/'indice-ulpiano-deduplicado')
p.add_argument('--huellas',type=pathlib.Path,default=pathlib.Path.home()/'huellas-onedrive.txt')
p.add_argument('--raiz',type=pathlib.Path,default=pathlib.Path('/mnt/Datos/OneDrive/Biblioteca Juridica'))
p.add_argument('--biblioteca',type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent.parent)
a=p.parse_args()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
src=a.origen; dst=a.biblioteca/'indice'
if dst.exists():p.error('La carpeta destino ya existe; utiliza un clon limpio.')
docs=read(src/'documentos.json'); m=read(src/'manifest.json')
if m['version']!=1 or len(docs)!=m['documentos']:p.error('Índice incoherente')
public=sorted({v['ruta_onedrive'] for v in read(a.biblioteca/'catalogo-vinculos.json')['enlaces'].values() if v.get('ruta_onedrive')})
hashes={}
for line in a.huellas.read_text(encoding='utf-8').splitlines():
 h,sep,r=line.partition('  ')
 if sep and re.fullmatch('[a-fA-F0-9]{32}',h):hashes[r]=h.lower()
protected=cargar_huellas()
public=[r for r in public if not documento_restringido(r,hashes.get(r),hashes=protected)
        and candidato_publicable(a.raiz/r)]
allowed=set(public)
byhash={}
for r in public:
 if r in hashes:byhash.setdefault(hashes[r],r)
mapping={}; outdocs=[]; seen={}
for i,r in enumerate(docs):
 if not r or documento_restringido(r,hashes.get(r),hashes=protected):continue
 target=r if r in allowed else byhash.get(hashes.get(r))
 if not target:continue
 if target not in seen:seen[target]=len(outdocs);outdocs.append(target)
 mapping[i]=seen[target]
if not outdocs:p.error('Ningún documento coincide con el catálogo público')
dst.mkdir()
frags=[]; terms=links=0
for k in m['fragmentos']:
 if not re.fullmatch('[0-3][0-9a-f]{2}',k):raise ValueError('Fragmento inválido')
 out={}
 for term,entries in read(src/(k+'.json')).items():
  if not term.isalpha() or not 2<=len(term)<=50:continue
  ids={mapping[i] for i,_ in entries if i in mapping}
  if len(ids)<2:continue
  out[term]=[[i,1] for i in sorted(ids)]
  links+=len(ids)
 if out:
  (dst/(k+'.json')).write_text(json.dumps(out,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
  frags.append(k);terms+=len(out)
(dst/'documentos.json').write_text(json.dumps(outdocs,ensure_ascii=False),encoding='utf-8')
(dst/'manifest.json').write_text(json.dumps(dict(version=1,documentos=len(outdocs),terminos=terms,relaciones=links,fragmentos=frags,revision_privada=False)),encoding='utf-8')
print('Documentos públicos:',len(outdocs),'de',len(docs),' | términos:',terms,' | relaciones:',links)
print('Sin PDF, sin fragmentos de texto, sin rutas fuera del catálogo público y sin frecuencias originales.')
print('Revisar antes de subir:',dst)
