"""Publicación de derivados gestionados con la API oficial de Google Drive v3."""
import hashlib
import json
import re
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from notebooklm import save_json

DOC = 'application/vnd.google-apps.document'
FOLDER = 'application/vnd.google-apps.folder'
MANAGED = 'ulpianoNotebookLM'
FIELDS = 'id,name,mimeType,parents,trashed,ownedByMe,shared,driveId,appProperties,version'
KEY = re.compile(r'(publico|privado)-[a-f0-9]{16}-\d{4,}')


class Drive:
    def __init__(self):
        self.refresh()

    def refresh(self):
        # El listado hace que rclone renueve el token de su remoto de escritura.
        subprocess.run(
            ['rclone', 'lsf', 'gdrive-ulpiano:', '--dirs-only', '--max-depth', '1',
             '--retries', '1'], check=True, stdout=subprocess.DEVNULL, timeout=60,
        )
        result = subprocess.run(['rclone', 'config', 'dump'], check=True,
                                capture_output=True, timeout=20)
        token = json.loads(result.stdout)['gdrive-ulpiano']['token']
        self.token = json.loads(token)['access_token']

    def request(self, route, *, method='GET', query=None, data=None, media=None, raw=False):
        url = 'https://www.googleapis.com' + route
        if query:
            url += '?' + urlencode(query)
        for attempt in range(2):
            headers = {'Authorization': 'Bearer ' + self.token}
            if media:
                headers['Content-Type'] = media
            request = Request(url, method=method, data=data, headers=headers)
            try:
                with urlopen(request, timeout=90) as response:
                    return response.read() if raw else json.load(response)
            except HTTPError as exc:
                if attempt or exc.code != 401:
                    raise RuntimeError(f'Drive respondió HTTP {exc.code} ({method})') from None
                self.refresh()

    def metadata(self, file_id):
        return self.request('/drive/v3/files/' + file_id, query={'fields': FIELDS})

    def assert_private(self, item, mime):
        if (item['mimeType'] != mime or item.get('trashed') or item.get('driveId')
                or item.get('shared') is not False or item.get('ownedByMe') is not True):
            raise PermissionError('El destino de Drive debe pertenecer solo a la cuenta propietaria')
        permissions = self.request('/drive/v3/files/' + item['id'] + '/permissions',
                                   query={'fields': 'permissions(role,type),nextPageToken'})
        if permissions.get('nextPageToken') or permissions.get('permissions') != [
            {'role': 'owner', 'type': 'user'}
        ]:
            raise PermissionError('El recurso de Drive tiene acceso adicional o no verificable')

    def managed(self, folder):
        query = {'q': f"'{folder}' in parents and trashed = false",
                 'fields': f'nextPageToken,files({FIELDS})', 'pageSize': 1000}
        while True:
            page = self.request('/drive/v3/files', query=query)
            yield from page.get('files', [])
            if not page.get('nextPageToken'):
                return
            query['pageToken'] = page['nextPageToken']

    def put(self, folder, key, title, payload, existing=None):
        metadata = {'name': title, 'appProperties': {MANAGED: key}}
        if existing is None:
            metadata.update(mimeType=DOC, parents=[folder])
        boundary = uuid4().hex
        body = (
            f'--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'.encode()
            + json.dumps(metadata, ensure_ascii=False).encode()
            + f'\r\n--{boundary}\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n'.encode()
            + payload + f'\r\n--{boundary}--\r\n'.encode()
        )
        route = '/upload/drive/v3/files' + ('/' + existing if existing else '')
        return self.request(route, method='PATCH' if existing else 'POST',
                            query={'uploadType': 'multipart', 'fields': FIELDS}, data=body,
                            media='multipart/related; boundary=' + boundary)

    def verify_text(self, file_id, payload):
        actual = self.request('/drive/v3/files/' + file_id + '/export',
                              query={'mimeType': 'text/plain'}, raw=True)
        # Google Docs refluye los espacios, las tabulaciones y las líneas en blanco.
        # El TXT local conserva el espaciado. Se verifica todo el texto de la copia.
        if actual.decode('utf-8-sig').split() != payload.decode('utf-8').split():
            raise RuntimeError('La exportación de Google Docs difiere del volumen local')


def synchronize(output, manifest, config, drive=None):
    if config.get('piloto_verificado') is not True:
        raise ValueError('Activa la sincronización tras comprobar el piloto en NotebookLM')
    folders = config['carpetas']
    if (folders.keys() - {'publico', 'privado'} or not folders
            or len(set(folders.values())) != len(folders)
            or not all(re.fullmatch(r'[A-Za-z0-9_-]+', value) for value in folders.values())):
        raise ValueError('Configura identificadores de carpetas diferentes para cada acceso')

    state_path = output / 'drive-estado.json'
    previous = json.loads(state_path.read_text()) if state_path.exists() else {}
    drive = drive or Drive()
    result = {}
    for audience, folder in folders.items():
        wanted = {row['clave']: row for row in manifest if row['acceso'] == audience}
        drive.assert_private(drive.metadata(folder), FOLDER)
        managed = {}
        for item in drive.managed(folder):
            key = item.get('appProperties', {}).get(MANAGED)
            if not key:
                continue
            if not KEY.fullmatch(key) or not key.startswith(audience + '-') or key in managed:
                raise RuntimeError('Identidad de volumen de Drive ambigua o fuera de su carpeta')
            drive.assert_private(item, DOC)
            managed[key] = item
        # Primero se retira el contenido de volúmenes obsoletos, conservando el ID.
        for key in sorted(managed.keys() | wanted.keys(), key=lambda key: (key in wanted, key)):
            row = wanted.get(key)
            item = managed.get(key)
            if row:
                title = f"Ulpiano · {row['materia']} · {row['volumen']:04}"
                payload = (output / (key + '.txt')).read_bytes()
                if hashlib.sha256(payload).hexdigest() != row['sha256']:
                    raise ValueError('El volumen local difiere del manifiesto')
            else:
                title = item['name']
                payload = 'Volumen retirado del catálogo vigente.\n'.encode()
            digest = hashlib.sha256(payload).hexdigest()
            cached = previous.get(key, {})
            if not item or (cached.get('id'), cached.get('version'), cached.get('sha256')) != (
                item['id'], item['version'], digest
            ):
                old_id = item['id'] if item else None
                item = drive.put(folder, key, title, payload, old_id)
                if old_id and item['id'] != old_id:
                    raise RuntimeError('Drive no conservó la identidad del documento')
                if item.get('parents') != [folder] or item.get('appProperties', {}).get(MANAGED) != key:
                    raise RuntimeError('Drive devolvió un documento fuera del destino gestionado')
                drive.assert_private(item, DOC)
                drive.verify_text(item['id'], payload)
                previous[key] = dict(id=item['id'], version=item['version'], sha256=digest)
                save_json(state_path, previous)
            if row:
                result[key] = dict(id=item['id'], cuaderno=row['cuaderno'])
    return result
