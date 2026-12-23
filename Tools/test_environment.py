"""Regression checks for generated streetscape placement and walking."""
from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import unittest

import campus
import editor
import environment
import streets


def sample():
    return dict(spawn=[-50,0,90],buildings=[],environment={},
                outlines=[dict(id='Hall',points=[[-8,20],[8,20],[8,30],[-8,30]])],
                paths=[dict(points=[[-75,0],[75,0]],width=6)],
                spaces=[dict(id='Lot',type='parking',center=[-32,0],size=[28,17]),
                        dict(id='Court',type='plaza',center=[28,0],size=[16,16],rotation=15)])


class EnvironmentTests(unittest.TestCase):
    def test_placement_and_walk(self):
        d=sample()
        models,yard=campus.prepare(d)
        view=editor.preview(d,yard,models)
        self.assertEqual(view['stalls'],[20,0])
        self.assertTrue(view['lamps'] and view['trees'] and view['curbs'])
        self.assertEqual(json.loads(editor.encode(d)),d)
        for pt in view['lamps']+view['trees']:
            self.assertTrue(all(not s.contains(pt) for s in yard.spaces))
            self.assertGreater(abs(pt[1]),3)
        for a,b in view['curbs']:
            for s in yard.spaces:
                self.assertFalse(s.contains(a) or s.contains(b))
        scene=campus.compile_scene(d,models,yard)
        self.assertEqual(scene.count(' streetlight\n'),len(view['lamps']))
        self.assertEqual(scene,campus.compile_scene(d,*campus.prepare(d)))
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'env.scene'
            path.write_text(scene,encoding='utf-8')
            subprocess.run([campus.ROOT/'Build/check.exe',path,'--environment-fixture'],check=True)

    def test_clearance(self):
        d=sample()
        d.update(spaces=[],paths=[[-70,0,70,0],[-20,-60,-20,60]],
                 rivers=[dict(id='River',points=[[32,-180],[32,180]],width=9,depth=2)])
        models,yard=campus.prepare(d)
        self.assertTrue(yard.curbs and yard.lamps and yard.trees)
        for pt,_ in yard.lamps+yard.trees:
            self.assertFalse(yard.rivers[0].near(*pt,.45))
            self.assertGreater(dist(pt,(-20,0)),5.75)
            self.assertGreater(dist(pt,d['spawn'][:2]),1.99)
        for a,b in yard.curbs:
            self.assertFalse(yard.rivers[0].near(*a,.06))
            self.assertGreater(dist(a,(-20,0)),2.8)

    def test_settings_and_sizes(self):
        d=sample()
        d['environment']=dict(lamp_spacing=0,tree_spacing=0,curbs=False)
        d['spaces'][0]['size']=[28,11]
        models,yard=campus.prepare(d)
        self.assertFalse(yard.curbs or yard.trees or yard.lamps)
        self.assertEqual(editor.preview(d,yard,models)['stalls'],[10,0])
        for cfg in (dict(curbs=0),dict(lamp_spacing=-1),dict(tree_spacing=1),dict(other=1)):
            with self.assertRaises(ValueError):
                environment.settings(dict(environment=cfg))
        for change in (dict(size=[7,12]),dict(center=[0,23]),dict(center=[30,0]),
                       dict(center=[178,0]),dict(id='Court'),dict(type='other')):
            d=sample()
            d['spaces'][0].update(change)
            with self.assertRaises(ValueError):
                campus.prepare(d)

    def test_paving_priority(self):
        rect=streets.rectangle
        parts=list(streets.paving([(rect(0,0,40,8),2),(rect(0,0,10,10),4),(rect(15,0,10,12),3)]))
        area={i:0 for i in range(5)}
        for poly,i in parts:
            area[i]+=sum(x*v-y*u for (x,y),(u,v) in streets.edges(poly))/2
        self.assertEqual(area,{0:0,1:0,2:160,3:120,4:100})

    def test_driveway_warning(self):
        d=sample()
        models,yard=campus.prepare(d)
        self.assertFalse(editor.preview(d,yard,models)['warnings'])
        d['spaces'][0]['center']=[-32,-30]
        models,yard=campus.prepare(d)
        self.assertIn('Lot',editor.preview(d,yard,models)['warnings'][0])

    def test_previous_campus(self):
        d=campus.read(campus.LAYOUT.parent/'examples/campus_v052.json')
        models,yard=campus.prepare(d)
        self.assertFalse(yard.curbs or yard.trees or yard.lamps or yard.spaces)
        self.assertTrue(campus.compile_scene(d,models,yard).startswith('CAMPUS5 '))


if __name__=='__main__':
    unittest.main()
