"""Regression checks for the shared 2D, UE mesh and walking geometry."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest

import campus
import editor
import streets


HALL = [[15,-4],[25,-4],[25,2],[19,2],[19,8],[15,8]]
SIZE = (360,340)


def area(poly):
    return sum(x*v-y*u for (x,y),(u,v) in streets.edges(poly))*.5


class StreetTests(unittest.TestCase):
    def test_concave(self):
        for points in (HALL,HALL[::-1]):
            hall=streets.Outline(dict(id='Hall',points=points),SIZE)
            self.assertAlmostEqual(sum(map(area,hall.triangles)),84)
            self.assertTrue(hall.near([17,5],.1))
            self.assertFalse(hall.near([22,5],.1))
        for pts in ([[0,0],[12,12],[0,10],[9,0]],[[0,0],[1,0],[1,2]],
                    [[0,0],[10,0],[10,10],[10,0],[0,10]]):
            with self.assertRaises(ValueError):
                streets.Outline(dict(id='Hall',points=pts),SIZE)

    def test_junction_union(self):
        arms=[([(0,0),end],4) for end in ((10,0),(-10,0),(0,10))]
        self.assertFalse(streets.junctions(arms[1:]))
        self.assertEqual(streets.junctions(arms),[(0,0,2)])
        a=streets.Road(dict(points=[[-10,0],[10,0]],width=4),SIZE,0)
        for start,expected in ((-10,144),(0,112)):
            b=streets.Road(dict(points=[[0,start],[0,10]],width=4),SIZE,1)
            self.assertEqual(streets.junctions([(r.spine,r.width) for r in (a,b)]),[(0,0,2)])
            patches=[(a.outer[0],1),(b.outer[0],2)]
            result=list(streets.paving(patches+patches))
            self.assertAlmostEqual(sum(area(p) for p,k in result),expected)
            self.assertAlmostEqual(sum(area(p) for p,k in result if k==2),4*(10-start))

    def test_curve(self):
        points=[[-60,-10],[-25,3],[8,-12],[50,0]]
        r=streets.Road(dict(points=points,curve=True,width=6),SIZE,0)
        self.assertGreater(len(r.spine),30)
        for point in points:
            self.assertIn(tuple(point),r.spine)
        self.assertAlmostEqual(sum(area(p) for p,k in streets.paving([(q,2) for q in r.outer])),
                               r.length[-1]*6,places=4)
        with self.assertRaises(ValueError):
            streets.Road(dict(points=[[0,0],[10,0],[1,1]],width=6),SIZE,0)

    def test_bridge_lobby(self):
        data=dict(buildings=[],spawn=[-13,-10,0],
                  outlines=[dict(id='Hall',points=HALL,entrance=0)],
                  rivers=[dict(id='Canal',points=[[0,-180],[0,180]],width=6,depth=2)],
                  paths=[dict(points=[[-13,-10],[13,10]],width=4)])
        models,yard=campus.prepare(data)
        self.assertEqual(len(yard.decks),1)
        p=editor.preview(data,yard,models)
        self.assertEqual(p['decks'],[yard.decks])
        self.assertFalse(p['warnings'])
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'walk.scene'
            path.write_text(campus.compile_scene(data,models,yard),encoding='utf-8')
            subprocess.run([campus.ROOT/'Build/check.exe',path,'--street-fixture'],check=True)

    def test_roundtrip(self):
        for file in (campus.LAYOUT,campus.LAYOUT.parent/'examples/campus_v042.json'):
            data=campus.read(file)
            templates,yard=campus.prepare(data)
            preview=editor.preview(data,yard,templates)
            self.assertEqual(len(preview['routes']),len(data.get('paths',[])))
            self.assertEqual(len(preview['water']),len(yard.rivers)+len(yard.lakes))
            scene=campus.compile_scene(data,templates,yard)
            if file.name=='campus_v042.json':
                self.assertEqual(len(preview['bridges']),10)
                self.assertTrue(scene.startswith('CAMPUS4 '))
            if yard.streets or yard.outlines:
                self.assertTrue(scene.startswith('CAMPUS5 '))


if __name__=='__main__':
    unittest.main()
