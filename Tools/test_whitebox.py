"""Regression tests for the whitebox compiler, independent of Blender and UE."""
import copy
import unittest
try:
    import whitebox as wb
except ModuleNotFoundError as exc:
    if exc.name!='shapely': raise
    wb=None


@unittest.skipIf(wb is None,'Install Shapely 2.1 in Build/WhiteDeps to run whitebox tests')
class WhiteboxTests(unittest.TestCase):
    def test_minimap_orientation_and_layer_order(self):
        import cv2
        import numpy as np
        parts={'test':[
            ('Deck',[(80,100,0),(120,100,0),(100,130,0)]),
            ('Deck',[(40,30,0),(60,30,0),(60,30,-1),(40,30,-1)]),
            ('Pond',[(0,0,-4),(240,0,-4),(120,240,-4)])]}
        images=wb.minimaps(parts)
        def read(key):
            return cv2.imdecode(np.frombuffer(images[key],np.uint8),1)
        local=read('jiading-map.png')
        self.assertEqual(local.shape,(2400,2000,3))
        self.assertEqual(read('jiading-overview.png').shape,(480,400,3))
        def color(x,y):
            return bytes(local[1200-y,1000+x,::-1]).hex()
        self.assertEqual(color(100,110),'ffe0a1')
        self.assertEqual(color(50,30),'237ea4')
        self.assertEqual(color(100,-110),'28483f')

    def test_partition_bridge_and_collision(self):
        water=dict(source='lake',name='lake',reviewed=False,level=-4.45,
                   rings=[[[-10,-20],[10,-20],[10,20],[-10,20]]])
        bridge=dict(source='b',name='b',kind='bridge',reviewed=False,width=4,points=[[-7,0],[6,0]])
        road=dict(source='a',name='a',kind='drive',reviewed=False,width=6,points=[[-30,0],[30,0]])
        scene=dict(size=[2000,2400],spawn=[0,10,0],surveyRoads=[road,bridge],waterAreas=[water],masses=[])
        original=copy.deepcopy(scene)
        parts,text,starts=wb.compile_map(scene)
        self.assertEqual(scene,original)
        self.assertGreater(abs(starts[0][1]),0)
        blocked=wb.area(water['rings']).difference(wb.strip(bridge,wb.area(water['rings'])))
        self.assertGreater(blocked.distance(wb.sh.Point(*starts[0][:2])),.5)
        faces=[wb.sh.Polygon(v) for group in parts.values() for name,v in group
               if name in ('Drive','Meadow','Deck') and all(z==0 for x,y,z in v)]
        self.assertAlmostEqual(sum(p.area for p in faces),4800000-blocked.area,places=3)
        self.assertAlmostEqual(wb.sh.union_all(faces).area,sum(p.area for p in faces),places=3)
        walls=[]
        for line in text.splitlines()[5:]:
            a,b,c,d=map(float,line.split())
            walls.append(wb.sh.LineString([(a,b),(c,d)]))
        shape=wb.sh.union_all(walls)
        self.assertFalse(shape.intersects(wb.sh.LineString([(-15,0),(15,0)])))
        self.assertTrue(shape.intersects(wb.sh.LineString([(-15,5),(15,5)])))

    def test_rotated_courtyard(self):
        m=dict(position=[12,23,-.5],rotation=90,rings=[[[0,0],[10,0],[10,8],[0,8]],
                    [[2,2],[4,2],[4,4],[2,4]]])
        poly=wb.footprint(m)
        self.assertEqual(poly.bounds,(12,13,20,23))
        geo=wb.Geometry()
        geo.flat(poly,12,'Roof')
        triangles=[wb.sh.Polygon(v) for group in geo.parts.values() for _,v in group]
        self.assertTrue(wb.sh.union_all(triangles).equals(poly))
        self.assertFalse(poly.covers(wb.sh.Point(15,20)))
