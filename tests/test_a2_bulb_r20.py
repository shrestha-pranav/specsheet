"""A2-bulb r20: feit_bulbs@2 (IntelliBulb is not connected; Wi-Fi family -> smart.protocols wifi). Pure fixtures."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import test_a2_home2_r14 as T  # noqa: E402

BASE = [t for t in T.BASE if t != "Smart"]


class FeitV2(unittest.TestCase):
    def test_intellibulb_is_not_smart(self):
        pr = T.feit(BASE + ["Color Temperature:2700-6500"], title="5W 6-Way Color-Changing PAR38 LED light Bulb", ptype="LED INTELLIBULB")
        for k in ("smart.connected", "smart.color", "smart.protocols"):
            self.assertEqual(T.val(pr, k), [])

    def test_wifi_family_gives_wifi_protocol(self):
        pr = T.feit(BASE + ["Smart", "Color Temperature:2700-6500"])
        self.assertEqual(T.val(pr, "smart.connected")[0][0], True)
        self.assertEqual(T.val(pr, "smart.protocols"), [(["wifi"], None)])

    def test_connectivity_tag_wins(self):
        pr = T.feit(BASE + ["Smart", "Connectivity:Wi-Fi + Bluetooth"])
        self.assertEqual(T.val(pr, "smart.protocols"), [(["bluetooth", "wifi"], None)])

    def test_connectivity_without_radio_is_not_smart(self):   # review r20 P2
        for v in ("Connectivity:", "Connectivity:None", "Connectivity:No"):
            pr = T.feit(BASE + [v], title="5W Color-Changing A19 LED Bulb", ptype="LED INTELLIBULB")
            self.assertEqual(T.val(pr, "smart.connected"), [], v)
            self.assertEqual(T.val(pr, "smart.color"), [], v)

    def test_connectivity_radio_makes_smart(self):
        pr = T.feit(BASE + ["Connectivity:Zigbee"], ptype="LED INTELLIBULB")
        self.assertEqual(T.val(pr, "smart.connected")[0][0], True)
        self.assertEqual(T.val(pr, "smart.protocols"), [(["zigbee"], None)])


if __name__ == "__main__":
    unittest.main()
