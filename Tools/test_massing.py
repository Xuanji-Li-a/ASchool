"""Test the lightweight editor independently of the optional campus source."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from editor import Editor,TILES
import massing

HAS_EXTRACTOR=all(importlib.util.find_spec(p) for p in ('numpy','cv2'))


def sample():
    return dict(source='Test',name='校舍',kind='building',method='surface',
                reviewed=False,position=[100,-200,-.25],height=18.5,rotation=0,
                rings=[[[-12,-6],[12,-6],[12,6],[-12,6]],
                       [[-3,-2],[3,-2],[3,2],[-3,2]]])


class MassTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path=Path(tmp.name)/'campus.json'
        path.write_text(json.dumps(dict(size=[2000,2400],spawn=[0,0,0],buildings=[],
                                        marks=[dict(id='图书馆',position=[0,0,0])])))
        self.editor=Editor(path,survey=True)
        self.editor.backups=path.parent/'backups'

    def test_rotate_check_and_roundtrip(self):
        request=self.editor.project()
        m=sample()
        m.update(rotation=90,position=[993,-1000,1],reviewed=True)
        request['data']['masses']=[m]
        self.editor.operate('save',request)
        self.assertEqual(request['data'],self.editor.project()['data'])
        m['rotation']=0
        with self.assertRaises(ValueError):
            self.editor.operate('validate',request)
        self.assertEqual(self.editor.project()['data']['masses'][0]['rotation'],90)

    def test_boundaries(self):
        m=sample()
        massing.validate([m])
        for patch in [dict(height=0),dict(name=' '),dict(rotation=float('inf')),
                      dict(rings=[m['rings'][0],[[0,0],[20,0],[0,4]]]),
                      dict(rings=[[[0,0],[8,6],[8,0],[0,6]]]),
                      dict(rings=m['rings']+[m['rings'][1]]),dict(rings=[])]:
            with self.subTest(patch=patch),self.assertRaises(ValueError):
                massing.validate([{**m,**patch}])
        with self.assertRaises(ValueError):
            massing.validate([m,m])

    @unittest.skipUnless(HAS_EXTRACTOR,'OpenCV and NumPy are offline dependencies')
    def test_first_install_only(self):
        from jiading_buildings import install
        self.assertTrue(install(self.editor,[sample()]))
        request=self.editor.project()
        self.assertEqual(len(request['data']['marks']),1)
        request['data']['masses'][0].update(name='手工修正',height=25.5)
        self.editor.operate('save',request)
        self.assertFalse(install(self.editor,[sample()]))
        self.assertEqual(self.editor.project()['data'],request['data'])
        request=self.editor.project()
        request['data']['masses']=[]
        self.editor.operate('save',request)
        self.assertFalse(install(self.editor,[sample()]))

    @unittest.skipUnless(HAS_EXTRACTOR,'OpenCV and NumPy are offline dependencies')
    def test_concave_and_open_roof(self):
        import numpy as np
        from jiading_buildings import project,convert
        polygon=[[0,0],[24,0],[24,8],[10,8],[10,20],[0,20]]
        xyz=np.array([[x-200,y+330,z] for z in (-.3,25) for x,y in polygon])
        faces=[]
        for i in range(6):
            j=(i+1)%6
            faces.extend([[i,j,i+6],[i+6,j,j+6]])
        o=convert('校舍',project(xyz,np.array(faces)))
        self.assertEqual(o['method'],'walls')
        self.assertEqual(o['height'],25.3)
        self.assertEqual(o['position'],[-188,340,-.3])
        self.assertTrue(massing.inside((-8,5),o['rings'][0]))
        self.assertFalse(massing.inside((5,5),o['rings'][0]))
        faces.extend([[6,7,8],[6,8,9],[6,9,11],[9,10,11]])
        self.assertEqual(convert('校舍',project(xyz,np.array(faces)))['method'],'surface')

    @unittest.skipUnless((TILES/'buildings.json').is_file() and (TILES/'manifest.json').is_file(),
                         'local Jiading data not present')
    def test_reference_centres(self):
        p=self.editor.project()
        by_name={s['name']:s for s in p['atlas']['sites']}
        self.assertEqual(set(by_name),{m['source'] for m in p['originals']})
        for m in p['originals']:
            site=by_name[m['source']]
            for a,b in zip(m['position'][:2],site['center']):
                self.assertAlmostEqual(a,b,delta=.01)
            self.assertAlmostEqual(m['height'],site['bounds'][1][2]-site['bounds'][0][2],delta=.01)
