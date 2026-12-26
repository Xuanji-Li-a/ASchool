"""Survey-only operations must never rebuild the UE demo or modify real survey data."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

import campus
from editor import Editor, JIADING, TILES


class SurveyTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'campus.json'
        self.path.write_text(json.dumps(dict(size=[2000,2400],spawn=[0,0,0],buildings=[],marks=[])))
        self.editor=Editor(self.path,survey=True)
        self.editor.backups=self.path.parent/'backups'
        self.req=self.editor.project()

    def test_markers(self):
        self.assertFalse(self.req['canBuild'])
        self.assertNotEqual(JIADING,campus.LAYOUT)
        self.editor.operate('save',self.req)
        self.req['data']['marks']=[dict(id='图书馆',position=[1000,-1200,0])]
        with self.assertRaises(ValueError):
            self.editor.operate('build',self.req)
        saved=self.editor.operate('save',self.req)
        self.assertEqual(self.editor.project()['data'],self.req['data'])
        self.assertEqual(json.loads((self.editor.backups/saved['backup']).read_bytes())['marks'],[])
        for p in [[1001,0,0],[0,-1201,0],[float('nan'),0,0]]:
            self.req['data']['marks'][0]['position']=p
            with self.assertRaises(ValueError):
                self.editor.operate('validate',self.req)

    def test_survey_origin_and_capacity(self):
        d=self.req['data']
        d['outlines']=[dict(id='A'+str(i),points=[[x-5,-5],[x+5,-5],[x+5,5],[x-5,5]])
                       for i in range(65) for x in [(i-32)*25]]
        self.assertEqual(self.editor.operate('validate',self.req)['lamps'],[])
        with self.assertRaises(ValueError):
            campus.prepare({k:v for k,v in d.items() if k!='marks'})
        d['size']=[2400,2000]
        with self.assertRaises(ValueError):
            self.editor.operate('validate',self.req)

    def test_native_extents(self):
        d=dict(size=[2000,2400],spawn=[-900,1100,0],paths=[],
               buildings=[dict(id='T1',type='teaching',position=[920,-1100,0],rotation=0)])
        models,yard=campus.prepare(d)
        path=self.path.with_suffix('.scene')
        path.write_text(campus.compile_scene(d,models,yard),encoding='utf-8')
        subprocess.run([campus.ROOT/'Build/check.exe',path],check=True)

    @unittest.skipUnless((TILES/'manifest.json').is_file(),'local model not present')
    def test_local_tiles(self):
        atlas=self.req['atlas']
        self.assertEqual(atlas['size'],[2000,2400])
        self.assertEqual(atlas['origin'],[0,0])
        for layer in ['plan','roof','road','water','green']:
            for level in range(atlas['levels']):
                scale=2**level/4
                for x in range(0,round(2000*scale),atlas['tile']):
                    for y in range(0,round(2400*scale),atlas['tile']):
                        file=TILES/layer/f"{level}-{x//500}-{y//500}.png"
                        self.assertTrue(file.is_file(),file)
        if atlas['official']:
            self.assertGreaterEqual(atlas['official']['checkpoints'],5)
            self.assertLess(atlas['official']['median'],20)
