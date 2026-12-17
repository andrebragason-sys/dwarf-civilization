import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import fortress_layout_files as lf
import layout_editor


class LayoutEditorServerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name)
        src = lf.FOLDER
        (folder / 'guilds').mkdir()
        (folder / 'guilds' / 'row.json').write_text((src / 'guilds' / 'row.json').read_text(encoding='utf-8'), encoding='utf-8')
        (folder / 'editor.html').write_text('<title>Layout editor</title>', encoding='utf-8')
        self.patch = mock.patch.object(layout_editor, 'FOLDER', folder)
        self.patch.start()
        self.folder = folder
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), layout_editor.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = 'http://127.0.0.1:%d' % self.server.server_address[1]

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.patch.stop()
        self.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.read()

    def post(self, data):
        req = urllib.request.Request(self.base + '/api/save', json.dumps(data).encode(), {'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_lists_opens_and_saves(self):
        self.assertIn(b'Layout editor', self.get('/'))
        items = json.loads(self.get('/api/layouts'))
        self.assertEqual([(i['district'], i['id'], i['problems']) for i in items], [('guilds', 'row', [])])
        data = json.loads(self.get('/api/layout/guilds/row'))
        data['id'] = 'row_copy'
        code, answer = self.post(data)
        self.assertEqual(code, 200)
        self.assertEqual(answer['problems'], [])
        self.assertTrue((self.folder / 'guilds' / 'row_copy.json').exists())

    def test_refuses_paths_outside_the_folder(self):
        data = json.loads(self.get('/api/layout/guilds/row'))
        data['id'] = '../../evil'
        code, answer = self.post(data)
        self.assertEqual(code, 400)
        self.assertFalse(any(self.folder.parent.glob('evil*')))


if __name__ == '__main__':
    unittest.main()
