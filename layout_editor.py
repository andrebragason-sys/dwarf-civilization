"""Run the district layout editor: python layout_editor.py (or 'Edit Layouts.cmd').

Serves layouts/editor.html on this computer only (127.0.0.1) and lets it list,
open and save the files in layouts/ directly, so no file picker is needed.
Every save is checked with fortress_layout_files.validate; the answer lists any problems.
"""
import json
import re
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from fortress_layout_files import FOLDER, FORMAT, validate

PORT = 8765
NAME = re.compile(r'^[a-z][a-z0-9_]*$')


def listing():
    out = []
    for path in sorted(FOLDER.glob('*/*.json')):
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if data.get('format') != FORMAT:
            continue
        out.append({'district': path.parent.name, 'id': path.stem, 'name': data.get('name', path.stem),
                    'problems': validate(data)})
    return out


def path_for(district, layout_id):
    if not (NAME.match(district or '') and NAME.match(layout_id or '')):
        raise ValueError('district and id must be lower-case letters, digits or _')
    return FOLDER / district / ('%s.json' % layout_id)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind='application/json'):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        url = self.path.split('?')[0]
        if url in ('/', '/editor.html'):
            return self.send(200, (FOLDER / 'editor.html').read_bytes(), 'text/html; charset=utf-8')
        if url == '/api/layouts':
            return self.send(200, listing())
        m = re.match(r'^/api/layout/([a-z0-9_]+)/([a-z0-9_]+)$', url)
        if m:
            try:
                return self.send(200, path_for(*m.groups()).read_bytes())
            except (OSError, ValueError) as e:
                return self.send(404, {'error': str(e)})
        self.send(404, {'error': 'not found'})

    def do_POST(self):
        if self.path != '/api/save':
            return self.send(404, {'error': 'not found'})
        try:
            data = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode('utf-8'))
            path = path_for(data.get('district'), data.get('id'))
        except ValueError as e:
            return self.send(400, {'error': str(e)})
        problems = validate(data)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=1), encoding='utf-8')
        self.send(200, {'saved': '%s/%s' % (path.parent.name, path.name), 'problems': problems})

    def log_message(self, *args):
        pass


def main():
    try:
        server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    except OSError:
        print('The editor already seems to be running; opening it.')
        webbrowser.open('http://127.0.0.1:%d/' % PORT)
        return
    url = 'http://127.0.0.1:%d/' % PORT
    print('Layout editor at %s  (close this window to stop it)' % url)
    if '--no-browser' not in sys.argv:
        threading.Timer(0.5, webbrowser.open, (url,)).start()
    server.serve_forever()


if __name__ == '__main__':
    main()
