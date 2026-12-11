import json
import unittest
from pathlib import Path
from pipeline.geo_frame import projected_to_unreal, unreal_to_projected, validate_bbox

ROOT = Path(__file__).resolve().parents[1]

class GeoFrameTests(unittest.TestCase):
    def test_axes(self):
        origin = (600000, 2360000, 10)
        self.assertEqual(projected_to_unreal(600001, 2360002, 13, origin), (100,-200,300))
    def test_round_trip(self):
        origin = (600000, 2360000, 10)
        p = (600123.25, 2360056.5, 11.75)
        self.assertEqual(unreal_to_projected(*projected_to_unreal(*p, origin), origin), p)
    def test_bbox(self):
        aoi = json.loads((ROOT / "config/aoi.json").read_text(encoding="utf-8"))
        w,s,e,n = validate_bbox(aoi["m01_bounds"])
        lon,lat = aoi["origin_lon_lat"]
        self.assertTrue(w < lon < e and s < lat < n)
    def test_reject_invalid(self):
        with self.assertRaises(ValueError): validate_bbox([0,2,1,1])
        with self.assertRaises(ValueError): projected_to_unreal(float("nan"),0,0,(0,0,0))
if __name__ == "__main__":
    unittest.main()
