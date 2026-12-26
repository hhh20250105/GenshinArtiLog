import tempfile
import unittest
from unittest.mock import call, patch
from pathlib import Path

from app import create_app
from catalog import difference, valid_item
from recognize import parse_panel


def flower():
    return dict(date="2025-06-01", source="manual", setId=15001, slot=0, main="hp", stars=5,
                subs={"critDMG_": 7.8, "hp_": 5.8, "def": 16})


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.client = create_app(Path(self.directory.name)/"test.sqlite").test_client()
        self.headers = {"X-Journal": "1"}

    def test_invalid_combinations(self):
        self.assertTrue(valid_item(flower()))
        self.assertFalse(valid_item(dict(flower(), main="atk")))
        self.assertFalse(valid_item(dict(flower(), subs={"hp": 239, "atk": 16, "def": 16})))
        self.assertFalse(valid_item(dict(flower(), stars=3)))
        self.assertFalse(valid_item(dict(flower(), subs={"atk": 16})))
        self.assertTrue(valid_item(dict(flower(), subs={})))

    def test_transaction_and_local_only(self):
        path = "/api/records"
        rows = [flower(), dict(flower(),slot=4)]
        self.assertEqual(self.client.post(path, json=rows, headers=self.headers).status_code,400)
        self.assertEqual(self.client.get(path).json,[])
        self.assertEqual(self.client.post(path, json=[flower()]).status_code,403)
        self.assertEqual(self.client.post(path, json=[flower()],
            headers=self.headers | {"Origin":"https://example.org"}).status_code,403)

    def test_manual_review(self):
        pending = dict(flower(), pending=True)
        saved = self.client.post("/api/records", json=[pending,dict(pending,warning="核对星级")], headers=self.headers).json
        ids = [r["id"] for r in saved]
        self.assertEqual(self.client.post("/api/accept",json=ids,headers=self.headers).status_code,400)
        self.assertTrue(all(r["pending"] for r in self.client.get("/api/records").json))
        self.assertEqual(self.client.post("/api/accept",json=ids[:1],headers=self.headers).status_code,200)

    def test_ocr(self):
        current = parse_panel(["终幕的时计","时之沙","防御力","8.7%","+0","·攻击力+14",
                               "·暴击率+3.5%","·元素充能效率+4.5%","·生命值+4.7%（待激活）"])["item"]
        self.assertEqual(current["inactive"], {"hp_":4.7})
        self.assertEqual(len(current["subs"]),3)
        lines = ["宗室之花", "生之花", "生命值", "717", "★★★★", "+0", "·暴击率+2.7%",
                 "·攻击力+16", "·防御力+5.1%", "昔日宗室之仪：", "攻击力+20%"]
        parsed = parse_panel(lines)["item"]
        self.assertEqual(parsed["stars"],5)
        self.assertTrue(parsed["warning"])
        self.assertEqual(parsed["subs"], {"critRate_":2.7,"atk":16,"def_":5.1})
        lines[5] = "+16"
        self.assertNotIn("item", parse_panel(lines))
        self.assertNotIn("item", parse_panel(["登录","首页"]))

    def test_capture_confirmation_and_persistent_dedup(self):
        capture = self.client.application.extensions["collector"]
        capture.status(sound=False)
        result = parse_panel(["宗室之花","生之花","生命值","717","★★★★★","+0",
                              "暴击率+2.7%","攻击力+16","防御力+5.1%","昔日宗室之仪"])
        result["reward"] = True
        capture.consume(result)
        self.assertEqual(self.client.get("/api/records").json, [])
        capture.consume(result)
        capture.consume(result)
        capture.seen.clear()
        capture.consume(result)
        capture.consume(result)
        rows = self.client.get("/api/records").json
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["pending"])
        self.assertEqual(capture.status()["saved"], 1)

    def test_inventory_and_stop(self):
        capture = self.client.application.extensions["collector"]
        capture.status(sound=False)
        item = dict(flower(), warning="")
        for _ in range(2):
            capture.consume({"item":item,"reward":False})
        self.assertTrue(self.client.get("/api/records").json[0]["pending"])
        other = dict(item, setId=15007)
        capture.consume({"item":other,"reward":True})
        capture.stop()
        capture.consume({"item":other,"reward":True})
        self.assertEqual(len(self.client.get("/api/records").json), 1)

    @patch("collector.play_tone")
    def test_tones_only_for_new_captures(self,play):
        capture = self.client.application.extensions["collector"]
        capture.status(saved_tone="jade",pending_tone="wood")
        for aid,reward in ((15001,True),(15007,False),(15002,True)):
            capture.status(sound=aid!=15002)
            for _ in range(3):
                capture.consume(dict(item=dict(flower(),setId=aid,warning=""),reward=reward))
        self.assertEqual(play.call_args_list,[call("jade"),call("wood")])
        self.assertEqual(capture.status()["saved"],2)

    def test_good(self):
        raw = dict(setKey="GladiatorsFinale",slotKey="flower",mainStatKey="hp",rarity=5,level=0,
                   substats=[dict(key=k,value=v) for k,v in flower()["subs"].items()])
        old = {"format":"GOOD","artifacts":[raw]}
        new = {"format":"GOOD","artifacts":[dict(raw,lock=True,substats=raw["substats"][::-1]),raw,
                                              dict(raw,level=16),dict(raw,setKey="Invalid")]}
        result = difference(old,new)
        self.assertEqual(result["skipped"],1)
        self.assertEqual(len(result["items"]),1)
        self.assertEqual(result["items"][0]["setId"],15001)
