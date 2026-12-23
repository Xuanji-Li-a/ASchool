"""Run after Build.bat. Independent scenes never overwrite the playable sample."""
import json
import copy
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import DEFAULT, ROOT, School
from floorplan import drawings
import campus

DEFAULTS = json.loads((DEFAULT.parent/'examples/teaching_v02.json').read_text(encoding="utf-8"))
SAMPLE = json.loads((DEFAULT.parent/'examples/teaching_v031.json').read_text(encoding="utf-8"))


class ConfigTests(unittest.TestCase):
    def test_campus(self):
        sample=campus.read(campus.LAYOUT)
        alternate=dict(spawn=[-8,-65,-15],buildings=[
            dict(id='North',type='teaching',position=[-36,16,.46],rotation=-32,height=15),
            dict(id='East',type='dorm',position=[28,-18,1.08],rotation=37,height=10.8),
            dict(id='West',type='dorm',position=[22,38,0],rotation=-144,height=9.9)])
        with tempfile.TemporaryDirectory() as tmp:
            for data in (sample,campus.read(DEFAULT.parent/'examples/campus_v032.json'),alternate):
                templates,yard=campus.prepare(data)
                text=campus.compile_scene(data,templates,yard)
                self.assertEqual(text,campus.compile_scene(data,templates,yard))
                path=Path(tmp)/'campus.scene'
                path.write_text(text,encoding='utf-8')
                subprocess.run([ROOT/'Build/check.exe',path],check=True)

    def test_campus_invalid(self):
        a=dict(id='A',type='teaching',position=[-20,10,0],rotation=-22)
        b=dict(id='D',type='dorm',position=[40,-20,.72],rotation=73)
        data=dict(spawn=[0,-60,0],buildings=[a,b])
        templates,_=campus.prepare(data)
        for stream in [dict(load=22,unload=20),dict(load=32,unload=32),dict(load=0,unload=70)]:
            with self.assertRaises(ValueError):
                campus.validate(dict(data,streaming=stream),templates)
        for change in [dict(id='a'),dict(type='foo'),dict(position=[-3,0,0]),
                       dict(position=[165,153,0]),dict(position=[40,-20,-1]),
                       dict(position=[0,-60,1]),dict(rotation=True),dict(height=20),
                       dict(rotation=float('nan')),dict(extra=1)]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                campus.validate(dict(data,buildings=[a,b|change]),templates)

    def test_custom_floors(self):
        s=School(SAMPLE).build()
        self.assertEqual([len(f["rooms"]) for f in drawings(s)["levels"]],[8,6,7,8])
        self.assertEqual({r.side for r in s.plans[2].rooms},{'north','south','east','west'})
        self.assertEqual(s.sizes[203],(16.8,7.6))
        self.assertEqual(len([b for b in s.items if b[7]==2]),29)
        # Side passage joins the main hall. Only one wall on a shared classroom edge.
        walls=s.plans[2].walls
        def at(vertical,fixed,t):
            return [w for w in walls if w[0]==vertical and w[1]==fixed and w[2]<t<w[3]]
        self.assertFalse(at(False,1.5,11.3))
        self.assertEqual(len(at(True,-11.2,-5)),1)
        self.assertFalse(at(True,-11.2,5))
        self.assertTrue(at(True,-11.2,3))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'plans.scene'
            s.write(path)
            subprocess.run([ROOT/'Build/check.exe',path],check=True)

    def test_custom_first_floor(self):
        plan=copy.deepcopy(SAMPLE['floor_plans']['2'])
        plan['rooms'][4]['door']['offset']=1.02
        plan['rooms'][4]['desks']=[3,4]
        plan['walls'] = []
        s=School(DEFAULTS | dict(floors=1, overrides={},floor_plans={'1':plan})).build()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'one.scene'
            s.write(path)
            subprocess.run([ROOT/'Build/check.exe',path],check=True)

    def test_invalid_plans(self):
        for update in [
            lambda p:p['rooms'][1].update(id=201),
            lambda p:p['rooms'][1].update(id=101),
            lambda p:p['rooms'][0].update(bounds=[-20,-9,-11.2,-2.5]),
            lambda p:p['rooms'][0].update(bounds=[-19.6,-10.1,-10,-2.5]),
            lambda p:p['rooms'][0]['door'].update(side='south'),
            lambda p:p['rooms'][0]['door'].update(offset=.2),
            lambda p:p['rooms'][0].update(desks=[5,15]),
            lambda p:p['walls'][0].update(to=[1,2]),
            lambda p:p['walls'][0].update(openings=[[1,1],[1.1,1]]),
            lambda p:p['walls'].append({'from':[0,-10.1],'to':[0,10.1]}),
            lambda p:p['walls'].append({'from':[9.9,2.8],'to':[10.1,2.8]}),
            lambda p:p['corridors'].append([1,1,2,2]),
            lambda p:p.update(unknown=0)
        ]:
            c=copy.deepcopy(SAMPLE)
            update(c['floor_plans']['2'])
            with self.subTest(update=update), self.assertRaises(ValueError):
                School(c).build()

    def test_invalid_inputs(self):
        for change in [{"floors": 0}, {"floors": True}, {"room_width": 7.1},
                       {"desk_rows": 7}, {"floor_height": 2.2}, {"name": "bad name"},
                       {"overrides": {"999": {}}}, {"overrides": {"101": {"doors": 2}}}]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                School(DEFAULTS | change)

    def test_deterministic(self):
        self.assertEqual(School(DEFAULTS).build().items, School(DEFAULTS).build().items)

    def test_unique_ceiling_lights(self):
        school = School(DEFAULTS).build()
        lights = [b[:3] for b in school.items if b[8]==7 and b[3]>1]
        self.assertEqual(len(lights),len(set(lights)))
        self.assertEqual(len(lights),6*len(school.rooms)+2*school.n*school.f)

    def test_walkthrough(self):
        cases = [
            {},
            dict(floors=1, rooms_per_wing=1, room_width=7, room_depth=6.8, floor_height=3.3,
                 desk_rows=4, desk_columns=4, corridor_width=4.8, lobby_width=4, overrides={}),
            dict(floors=3, rooms_per_wing=3, floor_height=3.95, room_width=9.5,
                 desk_rows=5, desk_columns=7, corridor_width=5.5),
            dict(floors=8, rooms_per_wing=4, floor_height=4.2, room_width=11, room_depth=10,
                 desk_rows=7, desk_columns=8, lobby_width=8, corridor_width=6)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for case in cases:
                with self.subTest(case=case):
                    cfg = DEFAULTS | case
                    s = School(cfg).build()
                    count = cfg["floors"] * cfg["rooms_per_wing"] * 4
                    self.assertEqual(len(s.rooms), count)
                    self.assertEqual(sum(item[7] == 2 for item in s.items), count)
                    file = Path(tmp)/"sample.scene"
                    s.write(file)
                    subprocess.run([ROOT/"Build/check.exe", file], check=True)


if __name__ == "__main__":
    unittest.main()
