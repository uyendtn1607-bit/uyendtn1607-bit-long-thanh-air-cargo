
import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from engine import run_ffd, run_what_if, compatible

class EngineTests(unittest.TestCase):
    def test_compatibility(self):
        self.assertFalse(compatible("Dangerous","General"))
        self.assertTrue(compatible("General","Valuable"))
    def test_ffd_limits_and_route(self):
        df=pd.DataFrame([
          {"cargo_id":"A","destination":"SIN","weight_kg":6,"volume_m3":2,"goods_type":"General"},
          {"cargo_id":"B","destination":"SIN","weight_kg":4,"volume_m3":1,"goods_type":"General"},
          {"cargo_id":"C","destination":"HKG","weight_kg":3,"volume_m3":1,"goods_type":"General"}])
        out,unassigned=run_ffd(df,10,3)
        self.assertEqual(len(out),2)
        self.assertEqual(unassigned,[])
        self.assertTrue((out["Weight (kg)"]<=10).all())
        self.assertTrue((out["Volume (m³)"]<=3).all())
    def test_whatif(self):
        self.assertEqual(run_what_if(100,"Tăng sản lượng 20%",20)["input"],120)
        self.assertGreater(run_what_if(100,"Hủy chuyến bay",20)["backlog"],0)

if __name__=="__main__":unittest.main()
