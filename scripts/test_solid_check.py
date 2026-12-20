import unittest
import json
from pathlib import Path
from solid_check import evaluate

class TestJoints(unittest.TestCase):
    def setUp(self):
        self.j=json.loads((Path(__file__).resolve().parents[1]/'references'/'joint.json').read_text(encoding='utf-8'))
    def test_union(self):
        r=evaluate(self.j)
        self.assertTrue(r['ok'])
        self.assertAlmostEqual(r['metrics']['grid']['volume_mm3'],10560000)
    def test_open(self):
        node=evaluate(self.j)['meshes']['grid']
        node['faces'].pop()
        with self.assertRaises(ValueError):
            evaluate(dict(units='mm',parts=[dict(id='open',**node)]))
    def test_hover(self):
        self.j['parts'][4]['origin'][2]+=.2
        self.assertFalse(evaluate(self.j)['ok'])
    def test_overlap(self):
        self.j['parts'][4]['origin'][2]-=.3
        self.assertFalse(evaluate(self.j)['ok'])
    def test_island(self):
        self.j['parts'][1]['origin'][1]+=600
        r=evaluate(self.j)
        self.assertGreater(r['metrics']['grid']['pieces'],1)
        self.assertFalse(r['ok'])
    def test_plugged(self):
        self.j['parts'][3]['subtract']=[]
        self.assertFalse(evaluate(self.j)['ok'])
    def test_measured_gap(self):
        self.j['parts'][4]['origin'][2]+=5
        r=evaluate(self.j)
        t=next(t for t in r['tests'] if t.get('type')=='seat')
        self.assertAlmostEqual(t['gap_mm'],5)
    def test_local_plug(self):
        self.j['parts'].extend([
            dict(id='burr', box=[3,4,2], origin=[8,-2,40]),
            dict(id='spoiled', union=['grid','burr']),
            dict(id='gauge', cylinder=[9.5,120,96], origin=[0,0,-10])])
        test=dict(name='clear bore',type='keepout',a='grid',b='gauge',max_mm3=0.001)
        self.j['checks'].append(test)
        self.assertTrue(evaluate(self.j)['ok'])
        test['a']='spoiled'
        self.assertFalse(evaluate(self.j)['ok'])
    def test_expansion(self):
        self.j['parts'][5]['origin'][0]=400
        self.assertFalse(evaluate(self.j)['ok'])

if __name__=='__main__':unittest.main()
