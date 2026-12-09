#!/usr/bin/env python3
"""Actualizador incremental de Ulpiano. Solo altas desde carpeta designada."""
import hashlib, json, os, pathlib, re, subprocess, shutil, unicodedata, sys, fcntl
from collections import defaultdict
H=pathlib.Path.home()
REPO=H/'biblioteca-publicacion'
ROOT=pathlib.Path('/mnt/Datos/OneDrive/Biblioteca Juridica')
FOLDER='Derecho Romano/Nuevas incorporaciones'
REMOTE='gdrive:'+FOLDER
DRIVE_ID='1yyN-YhDtsAyqbIgSTFp52G8_5jeBuDC1'
STATE=H/'.local/share/biblioteca-ulpiano'
def run(*args, cwd=None): return subprocess.run(args,cwd=cwd,check=True,text=True,stdout=subprocess.PIPE).stdout
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')),encoding='utf8')
def md5(p):
 h=hashlib.md5()
 with p.open('rb') as f:
  for c in iter(lambda:f.read(1024*1024),b''):h.update(c)
 return h.hexdigest()
def tokens(s):
 s=''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')
 return {t for t in re.findall(r'[^\W\d_]+',s,re.UNICODE) if 2<=len(t)<=50 and t.isalpha()}
def shard(t):
 h=0
 for c in t:h=(31*h+ord(c))%1024
 return f'{h:03x}'
def ask(msg):
 return subprocess.run(['zenity','--question','--title=Biblioteca de Ulpiano','--width=520','--text='+msg]).returncode==0
def notice(msg,error=False):
 subprocess.run(['zenity','--error' if error else '--info','--title=Biblioteca de Ulpiano','--width=520','--text='+msg])
FLAGS=['--drive-root-folder-id',DRIVE_ID]
def remote_hash(path,info=None):
 h=str(next((v for k,v in ((info or {}).get('Hashes') or {}).items() if k.lower()=='md5'),'') or '').lower()
 if not re.fullmatch('[a-f0-9]{32}',h):
  lines=run('rclone','md5sum','gdrive:'+path,'--download',*FLAGS).splitlines()
  h=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
 return h
def destination(name):
 stem=pathlib.PurePosixPath(name).stem
 n=unicodedata.normalize('NFKD',stem).encode('ascii','ignore').decode().lower()
 suggested='Derecho Romano'
 if re.search(r'manresa|codigo_civil|codigo civil|derecho_civil_espanol',n):suggested='Civil'
 elif re.search(r'dernburg|mommsen|lenel|rudorff|herzog|karlowa|marquardt',n):suggested='Derecho Romano/Biblioteca clásica de Derecho Romano'
 elif re.search(r'd_ors|dors|contrebia|formular|pluris|litis_contestatio',n):suggested='Derecho Romano/congruencia'
 start=ROOT/suggested
 if not start.is_dir():start=ROOT
 result=subprocess.run(['zenity','--file-selection','--directory','--title=Elegir carpeta definitiva: '+name,'--filename='+str(start)+'/', '--width=850','--height=600'],capture_output=True,text=True)
 if result.returncode:return None
 folder=pathlib.Path(result.stdout.strip()).resolve()
 if not folder.is_relative_to(ROOT.resolve()):return None
 rel=folder.relative_to(ROOT.resolve()).as_posix()
 if rel.split('/')[0] not in ('Civil','Derecho Romano','Libros') or rel==FOLDER or rel.startswith(FOLDER+'/'):return None
 return rel+'/'+pathlib.PurePosixPath(name).name
def relocate_drive(plans,public):
 moved=0; failed=0
 for source,rel,h,size in plans:
  if rel not in public:continue
  try:
   target=ROOT/rel
   if not target.is_file() or target.stat().st_size!=size or md5(target)!=h:raise ValueError('Copia local no verificada')
   if remote_hash(source)!=h:raise ValueError('Origen cambiado')
   # No reemplazar nunca un documento existente.
   run('rclone','moveto','gdrive:'+source,'gdrive:'+rel,'--ignore-existing','--immutable',*FLAGS)
   if remote_hash(rel)!=h:raise ValueError('Destino no verificado')
   remaining=json.loads(run('rclone','lsjson',REMOTE,'--recursive','--files-only',*FLAGS))
   if any(FOLDER+'/'+x['Path']==source for x in remaining):raise ValueError('Origen conservado')
   moved+=1
  except (OSError,ValueError,subprocess.SubprocessError) as e:
   failed+=1
   with (STATE/'traslados-pendientes.log').open('a',encoding='utf8') as log:log.write(f'{source}: {e}\n')
 return moved,failed
def identify_pdf(dst):
 """Consulta portada y metadatos; conserva fichas provisionales si no son concluyentes."""
 if md5(dst)=='7e05479e953a4ecb7eb8842a8439d1d5':
  return 'Andrés de la Oliva Santos; Ignacio Díez-Picazo Giménez; Jaime Vegas Torres','Curso de Derecho procesal civil. I. Parte general (4.ª edición)','No identificado'
 info={}
 try:
  for line in run('pdfinfo',str(dst)).splitlines():
   k,sep,v=line.partition(':')
   if sep:info[k.strip()]=v.strip()
 except (OSError,subprocess.SubprocessError):pass
 try:
  cover=run('pdftotext','-f','1','-l','3','-layout','-enc','UTF-8',str(dst),'-')
 except (OSError,subprocess.SubprocessError):cover=''
 if not cover.strip() and shutil.which('tesseract') and shutil.which('pdftoppm'):
  import tempfile
  try:
   with tempfile.TemporaryDirectory() as d:
    base=str(pathlib.Path(d)/'portada')
    run('pdftoppm','-f','1','-l','1','-scale-to','2000','-png','-singlefile',str(dst),base)
    cover=run('tesseract',base+'.png','stdout')
  except (OSError,subprocess.SubprocessError):pass
 def clean(v):
  return v.strip() if v and not re.search(r'^(untitled|unknown|anonymous|scanner|microsoft|adobe|usuario|\(null\))$|\.pdf$',v,re.I) else ''
 author=clean(info.get('Author',''))
 title=clean(info.get('Title',''))
 lines=[x.strip() for x in cover.split('\f')[0].splitlines() if x.strip()]
 for line in lines[:60]:
  match=re.match(r'^(?:autor(?:es)?|author|verfasser|auteur)\s*:\s*(.+)$',line,re.I)
  if match and not author:author=match.group(1)
  match=re.match(r'^(?:t[ií]tulo|title|titel|titre)\s*:\s*(.+)$',line,re.I)
  if match and not title:title=match.group(1)
 year='No identificado'
 for line in cover.splitlines()[:100]:
  match=re.search(r'(?:©|copyright|edici[oó]n|publicaci[oó]n)\s*[^\d]{0,30}\b(1[5-9]\d{2}|20[0-2]\d)\b',line,re.I)
  if match:year=match.group(1);break
 if not title:
  # Candidatos de portada, no atribuciones confirmadas.
  candidates=[x for x in lines[:25] if 15<=len(x)<=180 and re.search(r'\b(derecho|diritto|droit|recht|rechts|law|processo|proceso|pandette|institutiones|instituciones)\b',x,re.I)]
  if candidates:title=max(candidates,key=len)
 return author or 'No identificado', title or dst.stem.replace('_',' '), year
def main():
 if not ROOT.is_dir():raise RuntimeError('No está montada la carpeta OneDrive.')
 if not REPO.is_dir():raise RuntimeError('No existe el repositorio biblioteca-publicacion.')
 if run('git','status','--porcelain',cwd=REPO).strip():raise RuntimeError('Hay cambios locales pendientes. No se sobrescriben.')
 run('git','pull','--ff-only','origin','main',cwd=REPO)
 if run('git','branch','--show-current',cwd=REPO).strip()!='main':raise RuntimeError('La rama debe ser main.')
 if run('git','rev-parse','HEAD',cwd=REPO).strip()!=run('git','rev-parse','origin/main',cwd=REPO).strip():raise RuntimeError('Hay commits locales pendientes de publicar. No se trasladan originales.')
 b=REPO/'biblioteca'; idx=b/'indice'; m=read(idx/'manifest.json'); docs=read(idx/'documentos.json')
 if m['revision_privada'] is not False or m['documentos']!=len(docs):raise RuntimeError('Índice público incoherente.')
 additional=read(b/'catalogo-adicional.json')
 mapping=read(b/'catalogo-vinculos.json')
 public=set(docs)|{x.get('ruta_onedrive') for x in additional}|{x.get('ruta_onedrive') for x in mapping['enlaces'].values()}
 public.update(e.get('ruta_onedrive') for e in mapping.get('adicionales',[]))
 public.discard(None)
 hashes={}
 old=H/'huellas-onedrive.txt'
 if old.exists():
  for line in old.read_text(encoding='utf8').splitlines():
   h,sep,r=line.partition('  ')
   if sep and re.fullmatch('[0-9a-fA-F]{32}',h):hashes[h.lower()]=r
 for r in public:
  if r.startswith(FOLDER+'/') and (ROOT/r).is_file():hashes[md5(ROOT/r)]=r
 rows=json.loads(run('rclone','lsjson',REMOTE,'--drive-root-folder-id',DRIVE_ID,'--recursive','--files-only','--hash'))
 candidates=[]; skipped=[]; pending=[]; paths=set(); plans=[]; migrations={}
 journal=STATE/'destinos.json'
 saved=read(journal) if journal.exists() else {}
 for row in rows:
  name=row['Path']; parts=pathlib.PurePosixPath(name).parts
  if not parts or any(x.startswith('.') or x=='..' for x in parts) or name.startswith('/') or '\\' in name or not name.lower().endswith('.pdf'):continue
  if not row.get('Size',0)>0:continue
  rel=FOLDER+'/'+name; h=str(next((v for k,v in (row.get('Hashes') or {}).items() if k.lower()=='md5'), '') or '').lower()
  if rel in paths:raise RuntimeError('Nombre duplicado en Drive: '+rel)
  paths.add(rel)
  if not re.fullmatch('[a-f0-9]{32}',h):
   try:
    out=run('rclone','md5sum',REMOTE+'/'+name,'--download','--drive-root-folder-id',DRIVE_ID)
    lines=out.splitlines()
    h=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
   except (subprocess.SubprocessError,OSError):h=''
   if not re.fullmatch('[a-f0-9]{32}',h):pending.append(rel);continue
  prior=saved.get(rel,{})
  if prior.get('hash')==h and prior.get('destino') in public:
   plans.append((rel,prior['destino'],h,row['Size']));continue
  if h in hashes and rel not in public:skipped.append(rel);continue
  candidates.append((name,rel,h,row['Size']))
 (STATE/'sin-md5.txt').write_text('\n'.join(pending),encoding='utf8')
 if candidates and not ask(f'{len(candidates)} PDF pendientes. Selecciona su carpeta definitiva en las siguientes ventanas. No se reemplazarán archivos. ¿Continuar?'):return
 new=[]; seen=set(hashes)
 for name,source,expected,size in candidates:
  prior=saved.get(source,{})
  rel=prior.get('destino') if prior.get('hash')==expected else None
  if not rel:rel=destination(name)
  if not rel:skipped.append(source);continue
  dst=ROOT/rel
  if not dst.resolve().is_relative_to(ROOT.resolve()) or rel.startswith(FOLDER+'/'):raise RuntimeError('Ruta no segura')
  dst.parent.mkdir(parents=True,exist_ok=True)
  if not dst.exists():
   run('rclone','copyto','gdrive:'+source,str(dst),'--ignore-existing',*FLAGS)
  if dst.stat().st_size!=size or md5(dst)!=expected:pending.append(source);continue
  saved[source]={'hash':expected,'destino':rel};write(journal,saved)
  if source in public:
   oldcopy=ROOT/source
   if not oldcopy.is_file() or md5(oldcopy)!=expected:pending.append(source);continue
   if rel in public and rel!=source:pending.append(source);continue
   migrations[source]=rel;plans.append((source,rel,expected,size));continue
  if expected in seen or rel in public:skipped.append(source);continue
  seen.add(expected)
  stem=dst.stem
  match=re.fullmatch(r'(.+?)_(1[5-9]\d{2}|20\d{2})_(.+)',stem)
  if match:author,year,title=match.groups()
  else:
   match=re.fullmatch(r'([^_]+)_(.+)_(1[5-9]\d{2}|20\d{2})',stem)
   if match:
    author,title,year=match.groups()
    if author=='D' and title.startswith('ORS_'):author='D_ORS';title=title[4:]
   else:
    author,title,year=identify_pdf(dst)
  try:
   t=subprocess.run(['pdftotext','-enc','UTF-8',str(dst),'-'],capture_output=True,check=True,timeout=180).stdout.decode('utf8',errors='replace')
  except (subprocess.SubprocessError,OSError):t=''
  new.append((rel,author.replace('_',' '),year,title.replace('_',' '),tokens(t)))
  plans.append((source,rel,expected,size))
 if not new and not migrations:
  if plans and ask('Hay incorporaciones ya publicadas. ¿Completar su traslado en Drive?'):
   moved,left=relocate_drive(plans,public)
   notice(f'Trasladados en Drive: {moved}. Pendientes: {left}.')
  else:notice(f'No hay altas catalogables. Omitidos: {len(skipped)}. Pendientes: {len(pending)}.')
  return
 if not ask(f'{len(new)} altas y {len(migrations)} enlaces a reubicar. Comprueba que OneDrive haya terminado de sincronizar. ¿Publicar y trasladar los originales de Drive?'):return
 docs[:]=[migrations.get(r,r) for r in docs]
 for e in additional+list(mapping['enlaces'].values())+mapping.get('adicionales',[]):
  if e.get('ruta_onedrive') in migrations:e['ruta_onedrive']=migrations[e['ruta_onedrive']]
 write(b/'catalogo-vinculos.json',mapping)
 updates=defaultdict(lambda:defaultdict(set))
 for rel,author,year,title,words in new:
  i=len(docs);docs.append(rel)
  additional.append(dict(titulo=title,autor=author,ano=year,ruta_onedrive=rel,origen='Datos provisionales extraídos del nombre, metadatos o portada; comprobar en el original.'))
  for word in words:updates[shard(word)][word].add(i)
 frags=set(m['fragmentos']); terms=m['terminos']; links=m['relaciones']
 for k,words in updates.items():
  f=idx/(k+'.json'); data=read(f) if f.exists() else {}
  changed=False
  for t,ids in words.items():
   old=data.get(t,[])
   if len(old)+len(ids)<2:continue
   if not old:terms+=1
   data[t]=old+[[i,1] for i in sorted(ids)];links+=len(ids);changed=True
  if changed:write(f,data);frags.add(k)
 write(idx/'documentos.json',docs);write(b/'catalogo-adicional.json',additional)
 m.update(documentos=len(docs),terminos=terms,relaciones=links,fragmentos=sorted(frags));write(idx/'manifest.json',m)
 run('git','add','--','biblioteca/indice','biblioteca/catalogo-adicional.json','biblioteca/catalogo-vinculos.json',cwd=REPO)
 run('git','commit','-m',f'Biblioteca: {len(new)} nuevas incorporaciones',cwd=REPO)
 run('git','push','origin','main',cwd=REPO)
 public.update(rel for rel,_,_,_,_ in new)
 public.update(migrations.values())
 moved,left=relocate_drive(plans,public)
 notice(f'Trasladados a su carpeta definitiva en Drive: {moved}. Pendientes de trasladar: {left}. Publicadas {len(new)} nuevas fichas. Índice: {len(docs)} documentos. GitHub desplegará la web. Incorpora al cuaderno NotebookLM los PDF necesarios.')
def install():
 if not shutil.which('zenity'):raise RuntimeError('Falta instalar zenity.')
 for cmd in ('git','rclone','pdftotext'):
  if not shutil.which(cmd):raise RuntimeError('Falta '+cmd)
 desktop=pathlib.Path(run('xdg-user-dir','DESKTOP').strip())
 desktop.mkdir(parents=True,exist_ok=True)
 f=desktop/'Actualizar Biblioteca de Ulpiano.desktop'
 script=REPO/'biblioteca/herramientas/actualizar_biblioteca.py'
 f.write_text('[Desktop Entry]\nType=Application\nName=Actualizar Biblioteca de Ulpiano\nExec=python3 "'+str(script)+'"\nIcon=folder-documents\nTerminal=false\n',encoding='utf8')
 f.chmod(0o755)
 print('Acceso directo creado:',f)
if __name__=='__main__':
 if '--instalar' in sys.argv:
  install();sys.exit(0)
 STATE.mkdir(parents=True,exist_ok=True)
 with (STATE/'actualizador.lock').open('w') as lock:
  try:
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   main()
  except BlockingIOError:
   notice('Ya hay una actualización en curso. Espera a que termine y no pulses de nuevo el icono.');sys.exit(0)
  except Exception as e:
   notice('No se ha completado la actualización: '+str(e),True);sys.exit(1)
