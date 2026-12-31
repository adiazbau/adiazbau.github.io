#!/usr/bin/env python3
"""Actualizador incremental de Ulpiano. Solo altas desde carpeta designada."""
import argparse, base64, hashlib, json, os, pathlib, re, sqlite3, subprocess, shutil, tempfile, unicodedata, sys, fcntl
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from collections import defaultdict
from manuales_restringidos import cargar_huellas, documento_restringido, portada_restringida
H=pathlib.Path.home()
REPO=H/'biblioteca-publicacion'
ROOT=pathlib.Path('/mnt/Datos/OneDrive/Biblioteca Juridica')
FOLDER='Derecho Romano/Nuevas incorporaciones'
REMOTE='gdrive:'+FOLDER
DRIVE_ID='1yyN-YhDtsAyqbIgSTFp52G8_5jeBuDC1'
STATE=pathlib.Path(os.environ.get('ULPIANO_ESTADO', H/'.local/share/biblioteca-ulpiano'))
DRIVE_WRITE='gdrive-ulpiano'
ONEDRIVE_DB=H/'.config/onedrive/items.sqlite3'
PROGRESS_WINDOW=None
def run(*args, cwd=None, timeout=180):
 result=subprocess.run(args,cwd=cwd,text=True,capture_output=True,timeout=timeout)
 if result.returncode:
  detail=result.stderr.strip()[-1800:] if args[1:3]!=('config','dump') else ''
  raise RuntimeError(f'{args[0]} {args[1]} ({result.returncode}): {detail}')
 return result.stdout
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,obj):
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=p.parent,delete=False) as f:
  tmp=pathlib.Path(f.name)
  try:
   json.dump(obj,f,ensure_ascii=False,separators=(',',':'))
   f.flush()
   os.fsync(f.fileno())
   f.close()
   if p.exists():tmp.chmod(p.stat().st_mode & 0o777)
   os.replace(tmp,p)
  finally:
   tmp.unlink(missing_ok=True)

def progress(done,total,stage):
 filled=int(24*done/max(total,1))
 print(f'[{"#"*filled}{"-"*(24-filled)}] {done}/{total} {stage}',flush=True)
 if PROGRESS_WINDOW and PROGRESS_WINDOW.poll() is None:
  try:
   PROGRESS_WINDOW.stdin.write(f'#{stage} · {done}/{total}\n{100*done//max(total,1)}\n')
   PROGRESS_WINDOW.stdin.flush()
  except BrokenPipeError:pass

def report(results,stage):
 counts=defaultdict(int)
 for item in results:counts[item['estado']]+=1
 write(STATE/'informe-final.json',dict(fase=stage,recuento=dict(counts),documentos=results))
 summary=', '.join(f'{key}: {value}' for key,value in counts.items()) or 'Sin documentos'
 print(f'{summary}. Informe: {STATE/"informe-final.json"}',flush=True)
 return summary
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
def notice(msg,error=False):
 subprocess.run(['zenity','--error' if error else '--info','--title=Biblioteca de Ulpiano','--width=520','--text='+msg])
FLAGS=['--drive-root-folder-id',DRIVE_ID,'--contimeout','5s','--timeout','20s','--retries','1','--low-level-retries','1']
def remote_hash(path,info=None):
 h=str(next((v for k,v in ((info or {}).get('Hashes') or {}).items() if k.lower()=='md5'),'') or '').lower()
 if not re.fullmatch('[a-f0-9]{32}',h):
  lines=run('rclone','md5sum','gdrive:'+path,'--download',*FLAGS).splitlines()
  h=lines[0].split()[0].lower() if len(lines)==1 and lines[0].split() else ''
 return h
def destination(name, author, title):
 # Las coincidencias específicas prevalecen sobre los nombres de autores.
 source=f'{name} {author} {title}'.replace('_',' ')
 normalized=unicodedata.normalize('NFKD',source).encode('ascii','ignore').decode().lower()
 categories=(
  (r'procesos colectivos|curso de derecho procesal civil', 'Libros/Procesal'),
  (r'codigo civil|derecho (?:procesal )?civil espanol|derecho procesal civil|manresa|fallimento|faillite', 'Civil'),
  (r'contrebia|pluris ?petitio|congruencia|litis contestatio|formulae praeiudiciales', 'Derecho Romano/congruencia'),
  (r'predictability of judicial decisions|civilprozess|processo civile|\b(?:processo formulare|roman civil procedure)\b|proceso (?:civil )?romano|ius offerendae|iuris periti|condictio|condemnatio|cessio bonorum|actio des romischen|exceptionibus|exception en droit romain|azione popolare', 'Derecho Romano/proceso romano'),
  (r'collectio librorum|institutionen des gajus|mommsen|lenel|rudorff|karlowa|marquardt|dernburg', 'Derecho Romano/Biblioteca clásica de Derecho Romano'),
  (r'digesto|digesta|codex|corpus iuris', 'Derecho Romano/Fuentes'),
  (r'manual|instituciones de derecho romano', 'Derecho Romano/Manuales'),
  (r'derecho romano|droit romain|romischen recht|diritto romano|romische[nr]? rechts', 'Derecho Romano'),
 )
 for pattern,folder in categories:
  if re.search(pattern,normalized) and (ROOT/folder).is_dir():
   return folder+'/'+pathlib.PurePosixPath(name).name
 return None

def drive_listing(path, remote='gdrive'):
 return json.loads(run('rclone','lsjson',f'{remote}:{path}','--recursive','--files-only','--hash',*FLAGS))

def drive_folder(path, remote):
 rows=json.loads(run('rclone','lsjson',f'{remote}:{path.rpartition("/")[0]}','--dirs-only',*FLAGS))
 matches=[row['ID'] for row in rows if row['Name']==path.rsplit('/',1)[-1]]
 if not matches:raise FileNotFoundError('Carpeta de Drive inexistente: '+path)
 if len(matches)!=1:raise ValueError('Carpeta de Drive ambigua: '+path)
 return matches[0]

def drive_destination_folder(path,remote):
 try:return drive_folder(path,remote)
 except FileNotFoundError:
  parent,_,name=path.rpartition('/')
  parent_id=drive_folder(parent,remote) if parent else DRIVE_ID
  if not drive_item(parent_id)['capabilities'].get('canAddChildren'):
   raise ValueError('La cuenta no puede crear la carpeta de destino')
  run('rclone','mkdir',f'{remote}:{name}','--drive-root-folder-id',parent_id,*FLAGS[2:])
  return drive_folder(path,remote)

def drive_item(object_id, **parents):
 # rclone actualiza el token al listar. Nunca se muestra su configuración.
 config=json.loads(run('rclone','config','dump'))
 token=json.loads(config[DRIVE_WRITE]['token'])['access_token']
 fields='id,name,size,md5Checksum,parents,trashed,driveId,capabilities(canMoveItemWithinDrive,canAddChildren)'
 query=urlencode(dict(supportsAllDrives='true',fields=fields,**parents))
 url='https://www.googleapis.com/drive/v3/files/'+quote(object_id,safe='')+'?'+query
 request=Request(url,data=b'{}' if parents else None,method='PATCH' if parents else 'GET',
                 headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 try:
  with urlopen(request,timeout=20) as response:return json.load(response)
 except HTTPError as exc:
  error=json.load(exc).get('error',{})
  raise RuntimeError(f'Drive ({exc.code}): {error.get("message",exc.reason)}') from None

def snapshot_onedrive(directory):
 # El monitor mantiene bloqueada su base de datos. Se consulta una copia con su WAL.
 source=ONEDRIVE_DB
 wal=source.with_name(source.name+'-wal')
 snapshot=directory/source.name
 snapshot_wal=directory/wal.name

 def signature(path):
  try:
   stat=path.stat()
   return stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns
  except FileNotFoundError:return None

 for _ in range(3):
  before=signature(source),signature(wal)
  shutil.copyfile(source,snapshot)
  try:
   if before[1]:shutil.copyfile(wal,snapshot_wal)
   else:snapshot_wal.unlink(missing_ok=True)
  except FileNotFoundError:continue
  if before==(signature(source),signature(wal)):return snapshot
 raise RuntimeError('OneDrive está actualizando su inventario. Repite al terminar la sincronización.')

def onedrive_verified(rel, target):
 with sqlite3.connect(ONEDRIVE_DB.as_uri()+'?mode=ro',uri=True,timeout=5) as db:
  rows=db.execute("SELECT driveId,id FROM item WHERE type='root' AND parentId IS NULL").fetchall()
  for part in ('Biblioteca Juridica',*pathlib.PurePosixPath(rel).parts):
   rows=[item for drive,parent,*_ in rows for item in db.execute(
    "SELECT driveId,id,quickXorHash,sha256Hash,size,type FROM item "
    "WHERE driveId=? AND parentId=? AND name=? AND syncStatus='Y'",(drive,parent,part))]
 if len(rows)!=1:return False
 _,_,quick,sha256,size,kind=rows[0]
 if kind!='file' or size!=str(target.stat().st_size):return False
 if sha256:
  with target.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==sha256.lower()
 if quick:
  local=run('rclone','hashsum','quickxor',str(target)).split()[0]
  return bytes.fromhex(local)==base64.b64decode(quick,validate=True)
 return False

def relocation_check(rel,h,size,public):
 if rel not in public:raise ValueError('Destino aún no publicado')
 target=ROOT/rel
 if not target.resolve().is_relative_to(ROOT.resolve()) or rel.startswith(FOLDER+'/'):
  raise ValueError('Destino fuera de la biblioteca definitiva')
 if not target.is_file() or target.stat().st_size!=size or md5(target)!=h:
  raise ValueError('Copia local ausente o huella distinta')
 if not onedrive_verified(rel,target):raise ValueError('OneDrive aún no confirma la copia')

def relocate_drive(plans,public,results):
 folders={}
 config=json.loads(run('rclone','config','dump'))
 sources=defaultdict(list)
 remote=DRIVE_WRITE if config.get(DRIVE_WRITE,{}).get('token') else 'gdrive'
 for row in drive_listing(FOLDER,remote):sources[FOLDER+'/'+row['Path']].append(row)
 prepared={item.get('origen'):item for item in results if item['estado'] in ('preparado','publicado')}
 for i,(source,rel,h,size) in enumerate(plans,1):
  progress(i,len(plans),'Verificando traslado')
  result=prepared.get(source)
  if result is None:
   result=dict(origen=source,destino=rel)
   results.append(result)
  result['estado']='pendiente'
  try:
   relocation_check(rel,h,size,public)
   rows=sources[source]
   if len(rows)!=1 or remote_hash(source,rows[0])!=h or rows[0]['Size']!=size:
    raise ValueError('Origen ausente, cambiado o duplicado')
   if remote!=DRIVE_WRITE:raise ValueError('Google Drive solo permite lectura. Falta autorización de escritura.')
   source_folder=str(pathlib.PurePosixPath(source).parent)
   target_folder=str(pathlib.PurePosixPath(rel).parent)
   if source_folder not in folders:folders[source_folder]=drive_folder(source_folder,remote)
   if target_folder not in folders:folders[target_folder]=drive_destination_folder(target_folder,remote)
   source_id,target_id=folders[source_folder],folders[target_folder]
   id_=rows[0]['ID']
   name=pathlib.PurePosixPath(rel).name
   current=drive_item(id_)
   target_info=drive_item(target_id)
   if (current.get('parents')!=[source_id] or current.get('trashed')
       or current.get('name')!=name or current.get('md5Checksum')!=h
       or current.get('size')!=str(size)):
    raise ValueError('El original cambió desde el inventario')
   if (current.get('driveId')!=target_info.get('driveId')
       or not current['capabilities'].get('canMoveItemWithinDrive')
       or target_info.get('trashed') or not target_info['capabilities'].get('canAddChildren')):
    raise ValueError('La cuenta no tiene permisos de traslado dentro de esta unidad')
   existing=json.loads(run('rclone','lsjson',f'{remote}:{target_folder}',*FLAGS))
   if any(row['Name']==name for row in existing):
    raise ValueError('Ya existe un archivo con ese nombre en Drive')
   # Un cambio de carpeta conserva el ID. No se usa un traslado que pueda copiar y borrar.
   moved=drive_item(id_, addParents=target_id, removeParents=source_id)
   if (moved['id']!=id_ or moved.get('parents')!=[target_id] or moved.get('name')!=name
       or moved.get('md5Checksum')!=h or moved.get('size')!=str(size) or moved.get('trashed')):
    raise ValueError('Drive no confirmó la ubicación final del original')
   result['estado']='trasladado'
  except (OSError,ValueError,RuntimeError,sqlite3.Error,subprocess.SubprocessError) as exc:
   result['detalle']=str(exc)

def identify_pdf(dst):
 """Consulta portada y metadatos; conserva fichas provisionales si no son concluyentes."""
 if md5(dst)=='7e05479e953a4ecb7eb8842a8439d1d5':
  # Portada cotejada con el catálogo de la editorial, ISBN 978-84-9961-340-6.
  return 'Andrés de la Oliva Santos; Ignacio Díez-Picazo Giménez; Jaime Vegas Torres','Curso de Derecho procesal civil. I. Parte general (4.ª edición)','2019'
 info={}
 try:
  for line in run('pdfinfo',str(dst)).splitlines():
   k,sep,v=line.partition(':')
   if sep:info[k.strip()]=v.strip()
 except (OSError,RuntimeError,subprocess.SubprocessError):pass
 pages={}
 for page in range(1,min(3,int(info.get('Pages','3')))+1):
  try:
   cover=run('pdftotext','-f',str(page),'-l',str(page),'-layout','-enc','UTF-8',str(dst),'-',timeout=30)
  except (OSError,RuntimeError,subprocess.SubprocessError):cover=''
  if len(re.findall(r'[^\W\d_]{3,}',cover))<8 and shutil.which('tesseract') and shutil.which('pdftoppm'):
   try:
    with tempfile.TemporaryDirectory() as d:
     base=str(pathlib.Path(d)/'portada')
     run('pdftoppm','-f',str(page),'-l',str(page),'-scale-to','2200','-png','-singlefile',str(dst),base,timeout=35)
     langs=set(run('tesseract','--list-langs').splitlines()[1:])
     lang='+'.join(code for code in ('spa','eng','lat','ita','fra','deu') if code in langs)
     cover=run('tesseract',base+'.png','stdout','-l',lang or 'eng',timeout=60)
   except (OSError,RuntimeError,subprocess.SubprocessError):pass
  pages[page]=cover
 cover='\n'.join(pages.values())
 def clean(v):
  return v.strip() if v and not re.search(r'^(untitled|unknown|anonymous|scanner|microsoft|adobe|usuario|\(null\))$|\.pdf$',v,re.I) else ''
 def decode_metadata(value):
  try:return value.encode('latin1').decode('utf8')
  except UnicodeError:return value
 author=clean(decode_metadata(info.get('Author','')))
 title=clean(decode_metadata(info.get('Title','')))
 lines=[x.strip() for x in cover.splitlines() if x.strip()]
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
 stem=dst.stem
 match=re.fullmatch(r'(.+?)_(1[5-9]\d{2}|20\d{2})_(.+)',stem)
 if match:
  named_author,named_year,named_title=match.groups()
 else:
  match=re.fullmatch(r"((?:D_ORS|[^_]+))(?:_(.+))_(1[5-9]\d{2}|20\d{2})(?: \(\d+\))?",stem)
  named_author,named_title,named_year=match.groups() if match else ('','','No identificado')
 if named_author:
  surname=tokens(named_author)
  if not (tokens(author)&surname):
   author=''
  if not author or tokens(author)<=surname:
   for line in lines[:45]:
    words=tokens(line)
    if 2<=len(words)<=6 and surname<=words and len(line)<70 and line.replace(' ','').replace('-','').isalpha():
     author=line.title() if line.isupper() else line
     break
 if named_title:
  expected_words=tokens(named_title)
  if len(tokens(title)&expected_words)<max(2,(len(expected_words)*3+3)//4):
   title=''
  matches=[]
  for page in pages.values():
   header=re.split(r'^\s*(?:resumen|abstract|introducción|introduction)\s*[:.]?\s*$',page,
                   maxsplit=1,flags=re.I|re.M)[0]
   for block in re.split(r'\n[ \t]*\n',header):
    line=' '.join(block.split()).rstrip(' *')
    overlap=len(tokens(line)&expected_words)
    if 12<=len(line)<=240 and overlap>=max(2,(len(expected_words)*3+3)//4):
     matches.append((overlap,line))
   if matches:break
  if matches:
   line=max(matches,key=lambda item:item[0])[1]
   title=line.capitalize() if line.isupper() else line
 return (author or named_author.replace('_',' ') or 'No identificado',
         title or named_title.replace('_',' ') or dst.stem.replace('_',' '),
         named_year if year=='No identificado' else year)
def main(options, results, notebook_text=None):
 if not ROOT.is_dir():raise RuntimeError('No está montada la carpeta OneDrive.')
 if not REPO.is_dir():raise RuntimeError('No existe el repositorio biblioteca-publicacion.')
 if options.traslados_publicados:
  published=run('git','ls-remote','--exit-code','origin','refs/heads/main',cwd=REPO).split()[0]
  catalog_paths=('biblioteca/indice','biblioteca/catalogo-adicional.json','biblioteca/catalogo-vinculos.json')
  run('git','diff','--exit-code',published,'--',*catalog_paths,cwd=REPO)
 elif not options.diagnostico:
  if run('git','status','--porcelain',cwd=REPO).strip():raise RuntimeError('Hay cambios locales pendientes. No se sobrescriben.')
  if run('git','branch','--show-current',cwd=REPO).strip()!='main':raise RuntimeError('La rama debe ser main.')
  run('git','pull','--ff-only','origin','main',cwd=REPO)
  if run('git','rev-parse','HEAD',cwd=REPO).strip()!=run('git','rev-parse','origin/main',cwd=REPO).strip():
   raise RuntimeError('Hay commits locales pendientes de publicar. No se trasladan originales.')
 b=REPO/'biblioteca'; idx=b/'indice'; m=read(idx/'manifest.json'); docs=read(idx/'documentos.json')
 if m['revision_privada'] is not False or m['documentos']!=len(docs):raise RuntimeError('Índice público incoherente.')
 additional=read(b/'catalogo-adicional.json')
 mapping=read(b/'catalogo-vinculos.json')
 public=set(docs)|{x.get('ruta_onedrive') for x in additional}|{x.get('ruta_onedrive') for x in mapping['enlaces'].values()}
 public.update(e.get('ruta_onedrive') for e in mapping.get('adicionales',[]))
 public.discard(None)
 restringidos=cargar_huellas()
 hashes={}
 old=H/'huellas-onedrive.txt'
 if old.exists():
  for line in old.read_text(encoding='utf8').splitlines():
   h,sep,r=line.partition('  ')
   if sep and re.fullmatch('[0-9a-fA-F]{32}',h):hashes[h.lower()]=r
 if not options.traslados_publicados:
  for r in public:
   if r.startswith(FOLDER+'/') and (ROOT/r).is_file():hashes[md5(ROOT/r)]=r
 rows=drive_listing(FOLDER)
 candidates=[]; skipped=[]; pending=[]; paths=set(); plans=[]; migrations={}
 journal=STATE/'destinos.json'
 saved=read(journal) if journal.exists() else {}
 for i,row in enumerate(rows,1):
  progress(i,len(rows),'Inventario de Drive')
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
   except (subprocess.SubprocessError,OSError,RuntimeError):h=''
   if not re.fullmatch('[a-f0-9]{32}',h):pending.append(rel);continue
  if documento_restringido(rel,h,hashes=restringidos):
   results.append(dict(origen=rel,estado='restringido',detalle='Manual excluido de la publicación'))
   continue
  prior=saved.get(rel,{})
  if prior.get('hash')==h and prior.get('destino') in public:
   plans.append((rel,prior['destino'],h,row['Size']));continue
  if h in hashes and rel not in public:skipped.append(rel);continue
  candidates.append((name,rel,h,row['Size']))
 for source in pending:results.append(dict(origen=source,estado='pendiente',detalle='Sin huella verificable'))
 for source in skipped:results.append(dict(origen=source,estado='pendiente',detalle='Coincide con una huella del inventario histórico'))
 if options.traslados_publicados:
  relocate_drive(plans,public,results)
  for _,source,_,_ in candidates:results.append(dict(origen=source,estado='pendiente',detalle='Nueva incorporación'))
  return
 if options.diagnostico:
  for source,rel,h,size in plans:
   result=dict(origen=source,destino=rel,estado='verificado')
   try:relocation_check(rel,h,size,public)
   except (OSError,ValueError,RuntimeError,sqlite3.Error,subprocess.SubprocessError) as exc:
    result.update(estado='pendiente',detalle=str(exc))
   results.append(result)
  for name,source,h,size in candidates:
   local=ROOT/source
   result=dict(origen=source,estado='pendiente',detalle='Nueva incorporación sin traslado registrado')
   if local.is_file() and local.stat().st_size==size and md5(local)==h:
    author,title,year=identify_pdf(local)
    result.update(autor=author,titulo=title,ano=year,destino=destination(name,author,title))
   results.append(result)
  return

 new=[]; seen=set(hashes)
 for i,(name,source,expected,size) in enumerate(candidates,1):
  progress(i,len(candidates),'Leyendo portadas y clasificando')
  result=dict(origen=source,estado='pendiente')
  results.append(result)
  try:
   prior=saved.get(source,{})
   rel=prior.get('destino') if prior.get('hash')==expected else None
   with tempfile.TemporaryDirectory() as d:
    staged=ROOT/source
    if not staged.is_file() or staged.stat().st_size!=size or md5(staged)!=expected:
     staged=pathlib.Path(d)/pathlib.PurePosixPath(name).name
     run('rclone','copyto','gdrive:'+source,str(staged),*FLAGS)
    if staged.stat().st_size!=size or md5(staged)!=expected:raise ValueError('Descarga con huella distinta')
    author,title,year=identify_pdf(staged)
    if documento_restringido(source,expected,title,author,restringidos) or portada_restringida(staged):
     result.update(estado='restringido',detalle='Manual excluido de la publicación')
     continue
    rel=rel or destination(name,author,title)
    result.update(autor=author,titulo=title,ano=year,destino=rel)
    if not rel:raise ValueError('Materia pendiente de identificar')
    dst=ROOT/rel
    if not dst.resolve().is_relative_to(ROOT.resolve()) or rel.startswith(FOLDER+'/'):
     raise ValueError('Ruta de destino no segura')
    if rel in public or (expected in seen and source not in public):
     raise ValueError('Documento o ruta ya catalogados')
    if not dst.exists():
     with tempfile.NamedTemporaryFile(dir=dst.parent,suffix='.partial') as copy:
      with staged.open('rb') as original:shutil.copyfileobj(original,copy)
      copy.flush()
      os.fsync(copy.fileno())
      if md5(pathlib.Path(copy.name))!=expected:raise ValueError('Copia con huella distinta')
      try:os.link(copy.name,dst)
      except FileExistsError:pass
    if dst.stat().st_size!=size or md5(dst)!=expected:raise ValueError('El destino ya contiene otro archivo')
   saved[source]={'hash':expected,'destino':rel}
   write(journal,saved)
   if not onedrive_verified(rel,dst):raise ValueError('Pendiente de confirmación de OneDrive')
   if source in public:
    oldcopy=ROOT/source
    if not oldcopy.is_file() or md5(oldcopy)!=expected:raise ValueError('Enlace anterior sin copia local verificada')
    migrations[source]=(rel,author,title,year)
   else:
    seen.add(expected)
    from notebooklm import current_text
    stat=dst.stat()
    status,t=current_text(dst)
    if notebook_text is not None:
     notebook_text[rel]=(stat.st_size,stat.st_mtime_ns,status,t)
    new.append((rel,author,year,title,tokens(t)))
   plans.append((source,rel,expected,size))
   result['estado']='preparado'
  except (OSError,ValueError,RuntimeError,sqlite3.Error,subprocess.SubprocessError) as exc:
   result['detalle']=str(exc)
 if not new and not migrations:
  if plans:relocate_drive(plans,public,results)
  return
 docs[:]=[migrations[r][0] if r in migrations else r for r in docs]
 for e in additional+list(mapping['enlaces'].values())+mapping.get('adicionales',[]):
  if e.get('ruta_onedrive') in migrations:
   rel,author,title,year=migrations[e['ruta_onedrive']]
   e['ruta_onedrive']=rel
   if author!='No identificado':e['autor']=author
   if title and title!=pathlib.PurePosixPath(rel).stem.replace('_',' '):e['titulo']=title
   if year!='No identificado':e['ano']=year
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
 public.update(value[0] for value in migrations.values())
 for result in results:
  if result['estado']=='preparado':result['estado']='publicado'
 relocate_drive(plans,public,results)
def install():
 if not shutil.which('zenity'):raise RuntimeError('Falta instalar zenity.')
 for cmd in ('git','rclone','pdftotext'):
  if not shutil.which(cmd):raise RuntimeError('Falta '+cmd)
 desktop=pathlib.Path(run('xdg-user-dir','DESKTOP').strip())
 desktop.mkdir(parents=True,exist_ok=True)
 f=desktop/'Actualizar Biblioteca de Ulpiano.desktop'
 script=REPO/'biblioteca/herramientas/actualizar_biblioteca.py'
 f.write_text('[Desktop Entry]\nType=Application\nName=Actualizar Biblioteca de Ulpiano\nExec=python3 "'+str(script)+'"\nIcon=folder-documents\nTerminal=true\n',encoding='utf8')
 f.chmod(0o755)
 print('Acceso directo creado:',f)
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 mode=parser.add_mutually_exclusive_group()
 mode.add_argument('--diagnostico',action='store_true',help='Verifica y genera un informe sin modificar la biblioteca.')
 mode.add_argument('--traslados-publicados',action='store_true',help='Traslada únicamente las incorporaciones ya publicadas.')
 parser.add_argument('--instalar',action='store_true',help='Crea el acceso directo de escritorio.')
 options=parser.parse_args()
 if options.instalar:
  install()
  sys.exit(0)
 STATE.mkdir(parents=True,exist_ok=True)
 with (STATE/'actualizador.lock').open('a') as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:
   sys.exit('Ya hay una actualización en curso.')
  results=[]
  if not sys.stdout.isatty() and not options.diagnostico and shutil.which('zenity') and os.environ.get('DISPLAY'):
   PROGRESS_WINDOW=subprocess.Popen(
    ['zenity','--progress','--no-cancel','--title=Biblioteca de Ulpiano','--text=Comprobando la biblioteca','--width=500'],
    stdin=subprocess.PIPE,text=True)
  try:
   with tempfile.TemporaryDirectory() as d:
    ONEDRIVE_DB=snapshot_onedrive(pathlib.Path(d))
    notebook_text={}
    main(options,results,notebook_text)
    if not (options.diagnostico or options.traslados_publicados):
     from notebooklm import prepare
     progress(0,1,'Preparando fuentes privadas de NotebookLM')
     notebook=prepare(ROOT,STATE/'texto.sqlite',STATE/'notebooklm',sync=True,
                      extracted=notebook_text)
     print(f"NotebookLM: {len(notebook['volumenes'])} volúmenes preparados.",flush=True)
  except Exception as exc:
   results.append(dict(estado='error',detalle=str(exc)))
   report(results,'interrumpido')
   if PROGRESS_WINDOW:notice(str(exc),True)
   sys.exit(str(exc))
  finally:
   if PROGRESS_WINDOW and PROGRESS_WINDOW.poll() is None:
    PROGRESS_WINDOW.terminate()
    PROGRESS_WINDOW.wait()
  summary=report(results,'diagnóstico' if options.diagnostico else 'actualización')
  if PROGRESS_WINDOW:notice(summary)
  if any(item['estado']=='pendiente' for item in results):sys.exit(2)
