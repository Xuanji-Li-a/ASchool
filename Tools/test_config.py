"""Run after Build.bat. Independent scenes never overwrite the playable sample."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from generate import DEFAULT, ROOT, School

DEFAULTS = json.loads(DEFAULT.read_text(encoding="utf-8"))


class ConfigTests(unittest.TestCase):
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
