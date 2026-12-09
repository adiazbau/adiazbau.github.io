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
def archive_published(rows, public):
 """Archiva únicamente originales con copia local idéntica y ficha publicada."""
 archive='gdrive:Incorporaciones procesadas'
 flags=['--drive-root-folder-id',DRIVE_ID]
 ready=[]; failed=[]
 counts=defaultdict(int)
 for row in rows:counts[row['Path']]+=1
 for row in rows:
  name=row['Path']; rel=FOLDER+'/'+name
  parts=pathlib.PurePosixPath(name).parts
  if counts[name]!=1 or rel not in public or not parts or any(x.startswith('.') or x=='..' for x in parts) or name.startswith('/') or chr(92) in name:continue
  dst=ROOT/rel
  if not dst.is_file() or not dst.resolve().is_relative_to(ROOT.resolve()):continue
  h=str(next((v for k,v in (row.get('Hashes') or {}).items() if k.lower()=='md5'),'') or '').lower()
  if not re.fullmatch('[a-f0-9]{32}',h):
   try:
    lines=run('rclone','md5sum',REMOTE+'/'+name,'--download',*flags).splitlines()
    h=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
   except (subprocess.SubprocessError,OSError):continue
  if not re.fullmatch('[a-f0-9]{32}',h):continue
  if dst.stat().st_size==row.get('Size') and md5(dst)==h:ready.append((name,h))
 if not ready:return 0,0
 # No se archiva si todavía hay commits locales sin publicar.
 if run('git','rev-parse','HEAD',cwd=REPO).strip()!=run('git','rev-parse','origin/main',cwd=REPO).strip():return 0,len(ready)
 if not ask(f'{len(ready)} originales verificados ya tienen ficha publicada y copia idéntica en OneDrive. ¿Trasladarlos en Drive a Incorporaciones procesadas? Los enlaces de OneDrive no cambian.'):return 0,len(ready)
 try:run('rclone','mkdir',archive,*flags)
 except (subprocess.SubprocessError,OSError):return 0,len(ready)
 moved=0
 for name,h in ready:
  try:
   # Revalidar el origen justo antes del movimiento.
   info=json.loads(run('rclone','lsjson',REMOTE+'/'+name,'--stat','--hash',*flags))
   actual=str(next((v for k,v in (info.get('Hashes') or {}).items() if k.lower()=='md5'),'') or '').lower()
   if not actual:
    lines=run('rclone','md5sum',REMOTE+'/'+name,'--download',*flags).splitlines()
    actual=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
   if actual!=h:failed.append(name);continue
   run('rclone','moveto',REMOTE+'/'+name,archive+'/'+name,'--ignore-existing','--immutable',*flags)
   # Si existía un archivo destino, ignore-existing puede dejar el origen intacto.
   remaining=json.loads(run('rclone','lsjson',REMOTE,'--recursive','--files-only',*flags))
   if any(x['Path']==name for x in remaining):failed.append(name)
   else:moved+=1
  except (subprocess.SubprocessError,OSError,ValueError):failed.append(name)
 return moved,len(failed)
def main():
 if not ROOT.is_dir():raise RuntimeError('No está montada la carpeta OneDrive.')
 if not REPO.is_dir():raise RuntimeError('No existe el repositorio biblioteca-publicacion.')
 if run('git','status','--porcelain',cwd=REPO).strip():raise RuntimeError('Hay cambios locales pendientes. No se sobrescriben.')
 run('git','pull','--ff-only','origin','main',cwd=REPO)
 if run('git','branch','--show-current',cwd=REPO).strip()!='main':raise RuntimeError('La rama debe ser main.')
 b=REPO/'biblioteca'; idx=b/'indice'; m=read(idx/'manifest.json'); docs=read(idx/'documentos.json')
 if m['revision_privada'] is not False or m['documentos']!=len(docs):raise RuntimeError('Índice público incoherente.')
 additional=read(b/'catalogo-adicional.json')
 public=set(docs)|{x.get('ruta_onedrive') for x in additional}|{x.get('ruta_onedrive') for x in read(b/'catalogo-vinculos.json')['enlaces'].values()}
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
 candidates=[]; skipped=[]; pending=[]; paths=set()
 for row in rows:
  name=row['Path']; parts=pathlib.PurePosixPath(name).parts
  if not parts or any(x.startswith('.') or x=='..' for x in parts) or name.startswith('/') or '\\' in name or not name.lower().endswith('.pdf'):continue
  if not row.get('Size',0)>0:continue
  rel=FOLDER+'/'+name; h=str(next((v for k,v in (row.get('Hashes') or {}).items() if k.lower()=='md5'), '') or '').lower()
  if rel in paths:raise RuntimeError('Nombre duplicado en Drive: '+rel)
  paths.add(rel)
  if rel in public:continue
  if not re.fullmatch('[a-f0-9]{32}',h):
   try:
    out=run('rclone','md5sum',REMOTE+'/'+name,'--download','--drive-root-folder-id',DRIVE_ID)
    lines=out.splitlines()
    h=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
   except (subprocess.SubprocessError,OSError):h=''
   if not re.fullmatch('[a-f0-9]{32}',h):pending.append(rel);continue
  if h and h in hashes:skipped.append(rel);continue
  candidates.append((name,rel,h,row['Size']))
 (STATE/'sin-md5.txt').write_text('\n'.join(pending),encoding='utf8')
 if not candidates:
  moved,left=archive_published(rows,public)
  notice(f'No hay PDF nuevos verificables. Duplicados: {len(skipped)}. Sin MD5: {len(pending)}. Archivados en Drive: {moved}. Pendientes de archivar: {left} (si Drive es de solo lectura, se conservan en la bandeja).');return
 if not ask(f'{len(candidates)} PDF nuevos verificables ({len(pending)} sin MD5, aplazados) en la carpeta de incorporaciones. Se copiarán a OneDrive y se preparará el índice público. No se eliminarán ni reemplazarán archivos. ¿Continuar?'):return
 new=[]; seen=set(hashes)
 for name,rel,expected,size in candidates:
  dst=ROOT/rel
  if not dst.resolve().is_relative_to(ROOT.resolve()):raise RuntimeError('Ruta no segura')
  dst.parent.mkdir(parents=True,exist_ok=True)
  if not dst.exists():
   run('rclone','copyto',REMOTE+'/'+name,str(dst),'--drive-root-folder-id',DRIVE_ID,'--ignore-existing')
  if dst.stat().st_size!=size or (expected and md5(dst)!=expected):raise RuntimeError('Conflicto o copia incompleta: '+rel)
  h=md5(dst)
  if h in seen:continue
  seen.add(h)
  stem=dst.stem
  match=re.fullmatch(r'(.+?)_(1[5-9]\d{2}|20\d{2})_(.+)',stem)
  if match:author,year,title=match.groups()
  else:
   match=re.fullmatch(r'([^_]+)_(.+)_(1[5-9]\d{2}|20\d{2})',stem)
   if not match:skipped.append(rel);continue
   author,title,year=match.groups()
   if author=='D' and title.startswith('ORS_'):author='D_ORS';title=title[4:]
  try:
   t=subprocess.run(['pdftotext','-enc','UTF-8',str(dst),'-'],capture_output=True,check=True,timeout=180).stdout.decode('utf8',errors='replace')
  except (subprocess.SubprocessError,OSError):t=''
  new.append((rel,author.replace('_',' '),year,title.replace('_',' '),tokens(t)))
 if not new:notice('No hay altas catalogables. Usa AUTOR_AÑO_TÍTULO.pdf. Los PDF copiados permanecen en OneDrive.');return
 if not ask(f'{len(new)} obras preparadas; {len(skipped)} omitidas. Comprueba que OneDrive haya terminado de sincronizar. Al aceptar se publicarán títulos, autores y términos compartidos por al menos dos documentos (no PDF ni texto íntegro). ¿Publicar?'):return
 updates=defaultdict(lambda:defaultdict(set))
 for rel,author,year,title,words in new:
  i=len(docs);docs.append(rel)
  additional.append(dict(titulo=title,autor=author,ano=year,ruta_onedrive=rel,origen='Datos inferidos del nombre; comprobar en el original.'))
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
 run('git','add','--','biblioteca/indice','biblioteca/catalogo-adicional.json',cwd=REPO)
 run('git','commit','-m',f'Biblioteca: {len(new)} nuevas incorporaciones',cwd=REPO)
 run('git','push','origin','main',cwd=REPO)
 public.update(rel for rel,_,_,_,_ in new)
 moved,left=archive_published(rows,public)
 notice(f'Archivados en Drive: {moved}. Pendientes de archivar: {left}. Publicadas {len(new)} nuevas fichas. Índice: {len(docs)} documentos. GitHub desplegará la web. Incorpora al cuaderno NotebookLM los PDF necesarios.')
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
