"""Survey network regressions. All writes go to a temporary project."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from editor import Editor,TILES
import network

OFFLINE=all(importlib.util.find_spec(m) for m in ('numpy','cv2'))


def road():
    return dict(source='drive1',name='车行道1',kind='drive',points=[[2,3],[19,25]],width=6,reviewed=False)


def pond():
    return dict(source='pool1',name='水面',level=-1.45,reviewed=True,
                rings=[[[0,0],[90,0],[90,100],[0,100]],[[4,4],[4,9],[9,9],[9,4]]])


class NetworkTests(unittest.TestCase):
    def test_invalid(self):
        r,w=road(),pond()
        network.validate([r],[w])
        for bad in (dict(width=float('nan')),dict(points=[[0,0],[0,0]]),dict(width=-1),
                    dict(points=[[1,0],[1001,1]]),dict(kind='rail')):
            with self.assertRaises(ValueError):network.validate([{**r,**bad}],[])
        with self.assertRaises(ValueError):network.validate([r,r],[])
        for bad in ([],[[[0,0],[10,10],[0,15],[8,0]]],
                    [w['rings'][0],[[1,1],[2,2],[-10,20]]],w['rings']+[w['rings'][1]]):
            with self.assertRaises(ValueError):network.validate([],[dict(w,rings=bad)])

    @unittest.skipUnless(OFFLINE,'offline extractor dependencies missing')
    def test_preserve_manual_work(self):
        from jiading_network import install
        with TemporaryDirectory() as tmp:
            target=Path(tmp)/'campus.json'
            lib=dict(source='同济大学嘉定校区图书馆',name='图书馆',kind='building',method='surface',
                     position=[-239,-43,-.2],height=65.3,rotation=0,reviewed=True,
                     rings=[[[-3,-3],[3,-3],[3,3],[-3,3]]])
            old=dict(size=[2000,2400],spawn=[0,0,0],buildings=[],masses=[lib],
                     marks=[dict(id='校门',position=[3,9,0])],paths=[[-6,10,8,10]])
            target.write_text(json.dumps(old),encoding='utf8')
            ed=Editor(target,survey=True)
            ed.backups=Path(tmp)/'backups'
            added=dict(surveyRoads=[road()],waterAreas=[pond()])
            self.assertTrue(install(ed,added))
            req=ed.project()
            self.assertEqual(req['data'],dict(old,**added))
            req['data']['surveyRoads'][0]['width']=7.5
            req['data']['waterAreas'].clear()
            ed.operate('save',req)
            self.assertFalse(install(ed,dict(surveyRoads=[road()],waterAreas=[pond()])))
            self.assertEqual(ed.project()['data'],req['data'])
            with self.assertRaises(ValueError):ed.operate('save',req)

    @unittest.skipUnless(OFFLINE,'offline extractor dependencies missing')
    def test_t_junction(self):
        import numpy as np
        from jiading_network import roads
        mask=np.zeros((200,200),'u1')
        mask[30:51,10:190]=1;mask[40:180,90:111]=1
        rs=list(roads(mask,'drive'))
        self.assertEqual(len(rs),3)
        self.assertTrue(all(4.5<=r['width']<=5.5 for r in rs))
        ends=[set(map(tuple,(r['points'][0],r['points'][-1]))) for r in rs]
        self.assertEqual(len(set.intersection(*ends)),1)

    @unittest.skipUnless(OFFLINE,'offline extractor dependencies missing')
    def test_island(self):
        import numpy as np
        from jiading_network import water
        xy=[[0,0],[10,0],[10,10],[0,10],[2,2],[8,2],[8,8],[2,8]]
        tris=[]
        for i in range(4):
            j=(i+1)%4
            tris.extend([[i,j,i+4],[i+4,j,j+4]])
        lakes=list(water(np.array([[x,y,-.35] for x,y in xy],dtype='f'),np.array(tris),'浅池'))
        network.validate([],lakes)
        self.assertEqual(len(lakes),1)
        self.assertEqual(len(lakes[0]['rings']),2)
        self.assertEqual(lakes[0]['level'],-.35)

    @unittest.skipUnless((TILES/'network.json').exists(),'local Jiading data not present')
    def test_local(self):
        d=json.loads((TILES/'network.json').read_bytes())
        r,w=d['surveyRoads'],d['waterAreas']
        network.validate(r,w)
        self.assertEqual({o['kind'] for o in r},{'drive','walk','trail','bridge'})
        self.assertGreater(len(r),500)
        self.assertTrue(any(len(o['rings'])>1 for o in w))
