"""Geometric regression tests. Make two complete pieces, then test the joint."""
import numpy as np
from tessellation import subdivide_flat
import unittest
from solid_check import evaluate


def block(key, x, dx=10, y=0, dy=10):
    return dict(id=key, box=[dx, dy, 5], origin=[x, y, 0])


def pair(name, a, b, intended="joint"):
    return dict(id=name, a=a, b=b, intent=intended, evidence="Fixture A, section 1",
                window_mm=[-2, -2, -1, 42, 16, 6], min_area_mm2=10, max_gap_mm=.01)


def doc(parts, links, via):
    return dict(units="mm", parts=parts, interfaces=links,
                routes=[dict(id="span", start="A", end="B", links=via)])


def fixture(x=10):
    return doc([block("A", 0), block("B", x)], [pair("ab", "A", "B")], ["ab"])


class TestInterfaces(unittest.TestCase):
    def run_case(self, case, status, connected, ok):
        r=evaluate(case)
        self.assertEqual(r["ok"], ok)
        self.assertEqual(r["routes"][0]["status"], status)
        self.assertEqual(r["routes"][0]["connected"], connected)
        return r["interfaces"]

    def test_direct_face(self):
        p=self.run_case(fixture(), "通过", True, True)[0]
        self.assertAlmostEqual(p["area_mm2"], 50)
        self.assertEqual(p["gap_mm"], 0)

    def test_aabb_false_positive(self):
        # Two L shapes. Both x and y bounding intervals overlap.
        parts=[block('legA',0,2),block('baseA',0,10,0,2),
               dict(id='A',union=['legA','baseA']),
               block('legB',10,2,4,10),block('baseB',4,8,12,2),
               dict(id='B',union=['legB','baseB'])]
        d=doc(parts,[pair("ab","A","B")],["ab"])
        self.assertTrue(evaluate(dict(units="mm",parts=parts))["ok"])
        p=self.run_case(d,"缺接",False,False)[0]
        self.assertAlmostEqual(p["gap_mm"], 2)
        self.assertEqual(p['overlap_mm3'],0)

    def test_transition(self):
        d=doc([block("A",0),block("T",10),block("B",20)],
              [pair("at","A","T"),pair("tb","T","B")],["at","tb"])
        self.run_case(d,"通过",True,True)
        d["parts"][-1]["origin"][0]+=3
        links=self.run_case(d,"缺接",False,False)
        self.assertEqual([e["status"] for e in links],["通过","缺接"])
        self.assertAlmostEqual(links[1]["gap_mm"],3)

    def test_expansion(self):
        d=fixture(15)
        d['interfaces'][0].update(intent="clearance",range_mm=[4.9,5.1])
        self.run_case(d,"设计留缝",False,True)
        d["interfaces"][0]["evidence"]=""
        self.run_case(d,"证据不足",False,False)

    def test_missing_role_and_tiny_contact(self):
        d=fixture(11)
        d["interfaces"][0]["intent"]="unknown"
        self.run_case(d,"证据不足",False,False)
        d=fixture()
        d["parts"][1]["origin"][1]=10
        self.run_case(d,"缺接",False,False)

    def test_wrong_zone_and_other_face(self):
        d=fixture()
        d["interfaces"][0]["window_mm"]=[0,0,0,9,10,5]
        self.run_case(d,"证据不足",False,False)

    def test_overlap_needs_intent(self):
        d=fixture(8)
        d["interfaces"][0].update(intent='lap',min_mm3=90)
        p=self.run_case(d,"通过",True,True)[0]
        self.assertAlmostEqual(p['overlap_mm3'],100)
        d["interfaces"][0].update(intent="unknown")
        self.run_case(d,"证据不足",False,False)

    def test_islands_not_a_transition(self):
        d=doc([block("A",0),block("l",10,3),block("r",16,4),
               dict(id='T',union=['l','r'],pieces=2),block("B",20)],
              [pair("at","A","T"),pair("tb","T","B")],["at","tb"])
        self.run_case(d,"证据不足",False,False)

    def test_partial_route(self):
        d=fixture()
        d["routes"][0]["end"]="not-present"
        self.run_case(d,"证据不足",False,False)

    def test_unconnected_witness_elsewhere(self):
        # Contact is real in the remote lane and absent in the requested one.
        d=doc([block("A",0),block("u",10,10,6,4),block("v",12,8,0,7),
               dict(id="B",union=["u","v"])],[pair("ab","A","B")],["ab"])
        d["interfaces"][0]["window_mm"]=[0,0,0,20,4,5]
        p=self.run_case(d,"缺接",False,False)[0]
        self.assertAlmostEqual(p["gap_mm"],2)


    def test_mixed_path_keeps_unknown_and_failure(self):
        d=doc([block("A",0),block("T",11),block("B",21)],
              [pair("at","A","T"),pair("tb","T","B","unknown")],["at","tb"])
        r=evaluate(d)["routes"][0]
        self.assertEqual(r["breaks"],["at"])
        self.assertEqual(r["unresolved"],["tb"])
        self.assertFalse(r["connected"])

    def test_skp_flat_split(self):
        v=np.array([[0.,0,0],[10.,0,0],[4.,0,0],[6.,5,0]])
        f=np.array([[0,1,2],[1,0,3]])
        original=v.copy()
        result,n=subdivide_flat(v,f)
        self.assertEqual(n,1)
        np.testing.assert_array_equal(v,original)
        t=v[result]
        signed_area=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,2]/2
        self.assertTrue((signed_area<0).all())
        self.assertAlmostEqual(signed_area.sum(),-25)
        with self.assertRaises(ValueError):
            subdivide_flat(v,f[:1])

    def test_no_paths_means_no_claim(self):
        d=fixture()
        self.assertEqual(evaluate(dict(parts=d['parts'],units='mm'))['route_scope'],'not_checked')
        d['interfaces']*=2
        with self.assertRaises(ValueError):
            evaluate(d)


if __name__ == "__main__":
    unittest.main()
