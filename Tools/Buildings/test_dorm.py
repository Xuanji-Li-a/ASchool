"""Run from repository root with python -m unittest Tools.Buildings.test_dorm."""
import json
import unittest
from .generator import CAMPUS, CONFIG, compile_plan, reference


class DormTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads(CONFIG.read_bytes())
        self.campus = json.loads(CAMPUS.read_bytes())

    def plan(self):
        return compile_plan(self.cfg, self.campus)

    def test_footprint(self):
        before = json.dumps(self.campus)
        ref = reference(self.campus, self.cfg['source'])
        self.assertEqual(len(ref['ring']), 7)
        self.assertAlmostEqual(ref['length'], 64.97, places=2)
        self.assertAlmostEqual(ref['width'], 22.64, places=2)
        self.assertAlmostEqual(ref['axis'], -12.47, delta=.05)
        self.assertEqual(json.dumps(self.campus), before)

    def test_passages(self):
        data = self.plan()
        self.assertEqual(sum(r['kind']=='room' for r in data['rooms']), 176)
        self.assertEqual(len(data['route']), 112)
        by_floor = {}
        for k in range(data['floors']):
            z = k*self.cfg['structure']['floor_height']
            by_floor[k+1] = [p for p in data['boxes'] if p[6]>z+.03 and p[5]<z+1.83]
        # Swept 58 cm square enclosing our capsule at every door and balcony.
        for room in data['rooms']:
            boxes = by_floor[room['floor']]
            side = 1 if room['side']=='back' else -1
            for key in ['door','balcony']:
                x = room.get(key,room['door'])
                p,q = (0,2.3) if key=='door' else (8.5,10.8)
                for mat,a,b,c,d,lo,hi in boxes:
                    if a<x+.29 and b>x-.29 and min(side*c,side*d)<q and max(side*c,side*d)>p:
                        self.fail(f'{room} blocked by {mat} at {key}')

    def test_room_variants(self):
        data=self.plan()
        self.assertEqual(sum('bath' in r for r in data['rooms']),152)
        self.assertEqual(len(data['controls']),719)
        self.assertEqual(sum(r.get('template')=='compact' for r in data['rooms']),4)
        for room in data['rooms']:
            if room['kind']=='lobby':
                continue
            expected={'Door','Window','Balcony'}
            if 'bath' in room:
                expected.add('Bathroom')
            self.assertEqual(set(room['controls']),expected)
            for kind,index in room['controls'].items():
                control=data['controls'][index-1]
                self.assertEqual(kind,control['kind'])
                a,b=control['target'][:2]
                for part in control['parts']:
                    self.assertGreaterEqual(part[1]+control['travel'], b-.001)
                    self.assertLessEqual(part[2]+control['travel'],room['bounds'][1]+.001)
        self.assertEqual(sum(r[4].startswith(('Open','Close')) for r in data['route']),16)

    def test_berths_and_clearances(self):
        data=self.plan()
        beds=data['furniture']
        self.assertEqual(len(beds['instances']),672)
        seats=[]
        for room in data['rooms']:
            if room['kind']!='room':
                self.assertNotIn('furniture',room)
                continue
            f=room['furniture']
            seats.append(f['people'])
            self.assertEqual(len(f['footprints']),f['people'])
            for a,b,p,q in f['footprints']:
                self.assertTrue(b<=f['aisle']-.43 or a>=f['aisle']+.43)
                self.assertGreaterEqual(p-f['entry'],.4)
                self.assertGreaterEqual(f['window']-q,.43)
        self.assertEqual((seats.count(4),seats.count(2)),(160,16))
        unit=beds['module']
        for mat,detail,a,b,d,e,lo,hi in unit['parts']:
            self.assertTrue(0<=a<b<=unit['length'] and 0<=d<e<=unit['width']
                            and 0<=lo<hi<=unit['height'],mat)

    def test_custom_furniture(self):
        cfg=self.cfg['furniture']
        cfg['overrides'].append(dict(side='back',floors=[3],bays=[5],layout='two'))
        cfg['layouts']['two'][0]['from_entry']=3.6
        cfg['desk']['size'][0]=1.18
        cfg['wardrobe']['at'][0]=1.39
        cfg['bookcase']['levels']=3
        data=self.plan()
        self.assertEqual(len(data['furniture']['instances']),670)
        room=next(r for r in data['rooms'] if (r['floor'],r['side'],r['bay'])==(3,'back',5))
        self.assertEqual(room['furniture']['layout'],'two')
        self.assertIn('bath',room)
        self.assertAlmostEqual(room['furniture']['footprints'][0][2],4.92)
        parts=data['furniture']['module']['parts']
        self.assertIn(['Maple',0,.09,1.27,.06,.67,.704,.75],parts)
        self.assertEqual(sum(p[0]=='ClayBook' for p in parts),3)
        self.assertTrue(any(p[0]=='Oak' and p[2]==1.39 for p in parts))

    def test_invalid_furniture(self):
        for part,key,value,message in [
            ('desk','size',[1.4,.61,.75],'overlaps'),
            ('bookcase','levels',5,'compartments'),
            ('wardrobe','size',[.7,.64,1.62],'does not fit'),
            ('by_template','typo','two','Unknown room type'),
            ('layouts','four',[],'2 or 4'),
            ('slot','from_entry',2,'entry'),
            ('slot','from_entry',4,'overlapping beds'),
            ('slot','from_entry',6,'balcony approach'),
            ('slot','inset',.55,'aisle')]:
            with self.subTest(part=part,value=value), self.assertRaisesRegex(ValueError,message):
                self.cfg=json.loads(CONFIG.read_bytes())
                cfg=self.cfg['furniture']
                target=cfg['layouts']['four'][0] if part=='slot' else cfg[part]
                target[key]=value
                self.plan()
        self.cfg=json.loads(CONFIG.read_bytes())
        self.cfg['furniture']['overrides'].append(dict(side='back',floors=[1],bays=[3],layout='two'))
        with self.assertRaisesRegex(ValueError,'No sleeping room'):
            self.plan()

    def test_reject_conflicts(self):
        for bays in ([3],[17],[9]):
            self.cfg=json.loads(CONFIG.read_bytes())
            self.cfg['assignments'].append(dict(side='back',floors=[1],bays=bays,template='standard'))
            with self.assertRaises(ValueError):
                self.plan()
        self.cfg=json.loads(CONFIG.read_bytes())
        self.cfg['room_types']['ensuite']['bathroom']['width']=2.6
        with self.assertRaisesRegex(ValueError,'Bathroom blocks'):
            self.plan()

    def test_add_template_and_assign_one_floor(self):
        self.cfg['room_types']['sample'] = dict(bathroom=None,window_width=1.22,rail_height=1.32)
        self.cfg['assignments'].append(dict(side='back',floors=[3],bays=[5,6],template='sample'))
        result=self.plan()
        samples=[r for r in result['rooms'] if r.get('template')=='sample']
        self.assertEqual([(r['floor'],r['side'],r['bay']) for r in samples],[(3,'back',5),(3,'back',6)])
        for room in samples:
            self.assertNotIn('bath',room)
            window=result['controls'][room['controls']['Window']-1]
            self.assertAlmostEqual(window['travel'],.61)
        self.assertEqual(sum('bath' in r for r in result['rooms']),150)

    def test_unique_control_ownership(self):
        data=self.plan()
        keys=[key for r in data['rooms'] for key in r.get('controls',{}).values()]
        self.assertEqual(sorted(keys),list(range(1,len(data['controls'])+1)))
        for room in data['rooms']:
            for index in room.get('controls',{}).values():
                slide=data['controls'][index-1]
                a,b,p,q,lo,hi=slide['target']
                self.assertGreater(hi,lo)
                self.assertTrue(p<q and (p>0 if room['side']=='back' else q<0))
                self.assertAlmostEqual(b-a,slide['travel'],delta=.00002)

    def test_legacy(self):
        self.cfg['schema']=2
        del self.cfg['furniture']
        old=self.plan()
        self.assertIsNone(old['furniture'])
        self.assertEqual(len(old['route']),93)
        self.cfg['schema']=1
        for key in ('default_room','room_types','assignments'):
            del self.cfg[key]
        data=self.plan()
        self.assertFalse(any('bath' in r for r in data['rooms']))

    def test_layout_change(self):
        self.cfg['layout']['overrides']['3'] = [
            dict(side='back',bay=7,span=2,type='common')]
        self.cfg['layout']['bay_widths'][0]=3.8
        self.cfg['layout']['stairs']=[4,14]
        self.cfg['layout']['corridor']=2.7
        self.cfg['structure']['floor_count']=5
        self.cfg['envelope']['height']=17
        data=self.plan()
        self.assertEqual(data['floors'],5)
        self.assertAlmostEqual(data['rooms'][0]['width'],3.68)
        self.assertAlmostEqual(data['room_depth'],8.108,places=3)
        self.assertEqual(sum(r['span']==2 and r['side']=='back' and r['floor']==3 for r in data['rooms']),1)
        self.assertEqual(len([p for p in data['boxes'] if p[0]=='Tread']), 4*2*18)

    def test_stair_rises_and_landings(self):
        self.cfg['structure']['floor_height']=3.25
        self.cfg['stair']['risers_per_run']=10
        data=self.plan()
        self.assertAlmostEqual(data['stair_rise'],.1625)
        for bay in data['stairs']:
            left,right=data['bays'][bay-1:bay+1]
            heights=sorted(hi for mat,a,b,p,q,lo,hi in data['boxes']
                           if mat=='Tread' and left<a and b<right)
            self.assertEqual(len(heights),100)
            for i,height in enumerate(heights,1):
                self.assertAlmostEqual(height,i*.1625)
            platforms=sorted(hi for mat,a,b,p,q,lo,hi in data['boxes']
                             if mat=='Stone' and left<a and b<right)
            self.assertEqual(platforms,[(k+.5)*3.25 for k in range(5)])

    def test_invalid_inputs(self):
        for section,key,v in [('structure','floor_height',3.5),('layout','stairs',[4,4]),
                               ('layout','stairs',[5,21]),('layout','bay_widths',[3.7]*18),
                               ('layout','overrides',{'5':[dict(bay=3,span=1,type='room',side='back')]}),
                               ('stair','risers_per_run',6),('openings','window_height',2.8),
                               ('openings','door_offset',float('nan'))]:
            with self.subTest(field=key), self.assertRaises(ValueError):
                self.cfg=json.loads(CONFIG.read_bytes())
                self.cfg[section][key]=v
                self.plan()
