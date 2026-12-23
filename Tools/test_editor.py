"""Exercise the local editor without opening or saving the working campus."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest

import campus
from editor import Editor
from rivers import ground_strips, edges


class EditorTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'campus.json'
        self.path.write_bytes(campus.LAYOUT.read_bytes())
        self.editor = Editor(self.path)
        self.editor.backups = self.path.parent/'backups'

    def test_current_and_legacy(self):
        config = self.editor.project()
        original = self.path.read_bytes()
        self.editor.operate('save',config)
        self.assertEqual(self.path.read_bytes(),original)
        self.assertFalse(self.editor.backups.exists())
        for v in ('032','033','041'):
            d = campus.read(campus.LAYOUT.parent/'examples'/f'campus_v{v}.json')
            preview = self.editor.operate('validate',{'data':d})
            self.assertGreaterEqual(len(preview['roads']),len(d.get('paths', [])))
            self.assertEqual(len(preview['water']),len(d.get('rivers',[])))
        with self.assertRaises(ValueError):
            self.editor.operate('build',config)

    def test_backup_and_conflicting_write(self):
        original = self.path.read_bytes()
        req = self.editor.project()
        req['data'] = campus.read(campus.LAYOUT.parent/'examples/campus_v032.json')
        r = self.editor.operate('save',req)
        self.assertEqual((self.editor.backups/r['backup']).read_bytes(),original)
        self.assertEqual(json.loads(self.path.read_bytes()),req['data'])
        with self.assertRaises(ValueError):
            self.editor.operate('save',req)
        req['revision'] = r['revision']
        req['data']['buildings'][0]['position'] = [0,500,0]
        with self.assertRaises(ValueError):
            self.editor.operate('save',req)
        self.assertEqual(self.editor.project()['revision'],r['revision'])

    def test_large_site(self):
        d = {'size':[1200,960], 'spawn':[-510,-433,90],
             'paths':[[-510,-450,-510,450]],
             'buildings':[dict(id=f'B{i}', type='dorm' if i%2 else 'teaching',
                               position=[(i%8-4)*90,(i//8-4)*95,0],rotation=0) for i in range(64)],
             'rivers':[dict(id='South',width=6,depth=2,points=[[-620,-410],[610,-410]])],
             'lakes':[dict(id='Pond',center=[492,240],radii=[19,30],depth=4)]}
        models,yard = campus.prepare(d)
        self.assertEqual(yard.size,d['size'])
        self.assertEqual(len(yard.rivers[0].bridges),1)
        area = sum(a*f-b*e for poly in ground_strips(yard.rivers,yard.size)
                   for (a,b),(e,f) in edges(poly))/2
        self.assertAlmostEqual(area,1200*(960-9))
        path=self.path.with_suffix('.scene')
        path.write_text(campus.compile_scene(d,models,yard),encoding='utf-8')
        subprocess.run([campus.ROOT/'Build/check.exe',path],check=True)
        with self.assertRaises(ValueError):
            campus.validate(dict(d,size=[1601,500]),models)
        with self.assertRaises(ValueError):
            campus.validate(dict(d,buildings=d['buildings']+[d['buildings'][0]]),models)


if __name__=='__main__':
    unittest.main()
