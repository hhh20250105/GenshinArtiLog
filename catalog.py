from collections import Counter
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
SETS = json.loads((ROOT / "static/sets.json").read_text(encoding="utf-8"))
BY_ID = {a["id"]: a for a in SETS}
SLOTS = ["生之花", "死之羽", "时之沙", "空之杯", "理之冠"]
SLOT_KEYS = ["flower", "plume", "sands", "goblet", "circlet"]
SUBS = {
    "critRate_": "暴击率", "critDMG_": "暴击伤害", "enerRech_": "元素充能效率", "eleMas": "元素精通",
    "atk_": "攻击力%", "hp_": "生命值%", "def_": "防御力%",
    "atk": "攻击力", "hp": "生命值", "def": "防御力",
}
ELEMENTS = dict(zip(["pyro", "hydro", "electro", "cryo", "anemo", "geo", "dendro"], "火水雷冰风岩草"))
BONUS = {k+"_dmg_": v+"元素伤害加成" for k,v in ELEMENTS.items()}
BONUS["physical_dmg_"] = "物理伤害加成"
STATS = {**SUBS, **BONUS, "heal_": "治疗加成"}
COMMON = ["atk_", "hp_", "def_", "eleMas"]
MAINS = [["hp"], ["atk"], COMMON+["enerRech_"], COMMON+list(BONUS), ["critRate_", "critDMG_", "heal_"]+COMMON]


def normalize(name):
    return re.sub("[^a-z]", "", name.lower())


GOOD_SETS = {normalize(a["english"]): a["id"] for a in SETS}


def valid_item(item, pending=False):
    if not isinstance(item, dict):
        return False
    aid, slot, stars, main, subs = (item.get(k) for k in ("setId","slot","stars","main","subs"))
    if not (type(aid) is int and aid in BY_ID and type(slot) is int and 0 <= slot < 5
            and BY_ID[aid]["pieces"][slot] and type(stars) is int and stars in BY_ID[aid]["stars"]
            and isinstance(subs, dict) and len(subs) <= 4 and isinstance(main, str) and main not in subs
            and (main in MAINS[slot] or (pending and main == ""))):
        return False
    if not pending and subs and not max(0, stars-2) <= len(subs) <= stars-1:
        return False
    return all(k in SUBS and (v is None or type(v) in (float,int) and 0 < v < 10000)
               for k,v in subs.items())


def inventory(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("format") != "GOOD" or not isinstance(snapshot.get("artifacts"), list):
        raise ValueError("请提供含 artifacts 的 GOOD 背包 JSON 文件")
    items, skipped = [], 0
    for raw in snapshot["artifacts"]:
        try:
            if raw["level"] != 0:
                continue
            subs = {s["key"]: round(float(s["value"]), 2) for s in raw["substats"]}
            item = dict(setId=GOOD_SETS[normalize(raw["setKey"])], slot=SLOT_KEYS.index(raw["slotKey"]),
                        stars=raw["rarity"], main=raw["mainStatKey"], subs=subs)
            if not valid_item(item) or len(subs) != len(raw["substats"]) or (raw["rarity"]>=3 and not subs):
                raise ValueError
            items.append(item)
        except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
            skipped += 1
    return items, skipped


def difference(before, after):
    old, old_skip = inventory(before)
    new, new_skip = inventory(after)
    # Identical drops are possible. Compare multisets, ignoring lock flags and current owner.
    def key(item):
        return json.dumps(item, sort_keys=True)
    seen = Counter(map(key, old))
    added = []
    for item in new:
        if seen[key(item)]:
            seen[key(item)] -= 1
        else:
            added.append(item)
    return dict(items=added, skipped=old_skip+new_skip, before=len(old), after=len(new))
