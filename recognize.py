from io import BytesIO
import re
from threading import Lock
import unicodedata

import numpy as np
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR

from catalog import BY_ID, SLOTS, MAINS, STATS, SUBS

PIECES = {name:(aid, i) for aid,a in BY_ID.items() for i,name in enumerate(a["pieces"]) if name}
ENGINE = None
LOCK = Lock()
START_VALUES = {
    "hp": {129:1,258:2,430:3,645:4,717:5}, "atk": {8:1,17:2,28:3,42:4,47:5},
    "hp_": {6.3:4,7:5}, "atk_": {6.3:4,7:5}, "def_": {7.9:4,8.7:5},
    "eleMas": {25:4,28:5}, "critRate_": {4.2:4,4.7:5}, "critDMG_": {8.4:4,9.3:5},
    "enerRech_": {7:4,7.8:5}, "heal_": {4.8:4,5.4:5}, "physical_dmg_": {7.9:4,8.7:5}
}


def clean(t):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", t)).replace("暴击伤害加成","暴击伤害")


def parse_panel(lines):
    lines = [clean(t) for t in lines]
    piece = next((PIECES[t.strip("·")] for t in lines if t.strip("·") in PIECES), None)
    slot = next((i for i,s in enumerate(SLOTS) if s in lines), None)
    aid = next((i for i,a in BY_ID.items() if any(t.rstrip(":") == a["name"] for t in lines)), None)
    if piece:
        if (slot is not None and slot != piece[1]) or (aid and aid != piece[0]):
            return {"message":"识别到多个详情，请裁剪到单件圣遗物"}
        aid, slot = piece
    if not aid or slot is None:
        return {"message":"未找到完整的圣遗物详情"}
    level = next((int(t[1:]) for t in lines if re.fullmatch(r"\+\d{1,2}",t)), None)
    if level:
        return {"message":"已跳过强化过的圣遗物"}
    main = MAINS[slot][0] if slot < 2 else ""
    primary = None
    stars = 0
    subs = {}
    inactive = {}
    warnings = []
    if level is None:
        warnings.append("确认是否为 +0")
    for pos,t in enumerate(lines):
        if t.rstrip(":") == BY_ID[aid]["name"] or re.match(r"[24]件套", t):
            break
        if re.fullmatch("[★☆⭐]{1,5}",t):
            stars = len(t)
        for k in MAINS[slot]:
            name = STATS[k].rstrip("%")
            if t == name or re.fullmatch(name+r"\d+(\.\d+)?%?",t):
                main = k
                number = t[len(name):] or (lines[pos+1] if pos+1 < len(lines) else "")
                if re.fullmatch(r"\d+(\.\d+)?%?",number):
                    primary = float(number.rstrip("%"))
                break
        m = re.search(r"(暴击率|暴击伤害|元素充能效率|元素精通|攻击力|生命值|防御力)\+(\d+(?:\.\d+)?)(%?)", t)
        if m:
            label, value, pct = m.groups()
            if label in ("攻击力","生命值","防御力") and (pct or "." in value):
                label += "%"
            key = next(k for k,v in SUBS.items() if v == label)
            if key != main and len(subs)<4 and 0 < float(value) < 10000:
                if "待激活" in t or "未激活" in t:
                    inactive[key] = float(value)
                else:
                    subs[key] = float(value)
    options = BY_ID[aid]["stars"]
    expected = START_VALUES.get(main, START_VALUES["hp_"]).get(primary) if main else None
    if expected in options:
        if stars and stars != expected:
            warnings.append("星级按主词条推断")
        stars = expected
    elif stars not in options:
        stars = max(options)
        warnings.append("核对星级")
    if not main:
        warnings.append("补充主词条")
    if not (stars-2 <= len(subs) <= stars-1):
        warnings.append("核对副词条")
    if not main and not subs:
        return {"message":"未读到词条，请展示完整的单件面板"}
    return {"item":dict(setId=aid, slot=slot, main=main, stars=stars, subs=subs, inactive=inactive,
                        warning="、".join(warnings))}


def read_image(raw):
    try:
        with Image.open(BytesIO(raw),formats=["PNG","JPEG","WEBP","BMP"]) as im:
            if im.width*im.height > 24000000:
                raise ValueError("图片分辨率过大")
            im.thumbnail((2304,1440))
            frame = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))[:,:,::-1].copy()
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("无法读取图片，请使用 PNG 或 JPG") from exc
    return read_frame(frame)


def read_frame(frame):
    global ENGINE
    with LOCK:
        if ENGINE is None:
            ENGINE = RapidOCR(intra_op_num_threads=3, inter_op_num_threads=1, max_side_len=1920)
        result,_ = ENGINE(frame, use_cls=False)
    # Align with the item heading so levels from the inventory grid stay outside this panel.
    boxes = [(box[0][0], box[0][1], max(12,box[3][1]-box[0][1]), clean(t))
             for box,t,score in result or []]
    texts = [b[3] for b in boxes]
    reward = any(t in ("继续挑战", "再次挑战", "退出秘境", "离开秘境", "挑战达成", "秘境挑战成功")
                 for t in texts)
    scene = {"reward": reward}
    anchor = next((b for b in boxes if b[3] in SLOTS), None)
    if not anchor:
        anchor = next((b for b in boxes if b[3] in PIECES), None)
    if not anchor:
        return {**scene, "message":"结算中，等待单件详情" if reward else "未找到单件圣遗物详情"}
    x,y,height,_ = anchor
    # The muted +4 preview can be a separate OCR box on the same line.
    previews = [(l,t) for l,t,_,s in boxes if "待激活" in s or "未激活" in s]
    lines = []
    for left,top,h,t in sorted(boxes,key=lambda b:b[1]):
        if abs(left-x) < height*2.4 and top >= y-height*4:
            if "+" in t and any(left < l < left+14*height and abs(top-y2) < h*.55 for l,y2 in previews):
                t += "(待激活)"
            lines.append(t)
    return {**scene, **parse_panel(lines)}
