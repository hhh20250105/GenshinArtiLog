"""Local tray and dashboard share one capture session and one journal."""
from contextlib import closing
from datetime import date
import json
import logging
import sqlite3
import sys
from threading import Event, RLock, Thread
from time import monotonic
from uuid import uuid4

from catalog import BY_ID, valid_item


def signature(row):
    return (row["setId"], row["slot"], row["stars"], row["main"], tuple(sorted(row["subs"].items())))


def save_drop(path, item, reward, today, auto):
    pending = not auto or not reward or bool(item["warning"]) or not valid_item(item)
    entry = dict(item, date=today, hit=False, source="window", pending=pending)
    if not reward and not entry["warning"]:
        entry["warning"] = "未确认结算来源"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        for (raw,) in db.execute("SELECT entry FROM drops WHERE json_extract(entry,'$.date')=?", (today,)):
            if signature(json.loads(raw)) == signature(entry):
                return None
        db.execute("INSERT INTO drops VALUES (?,?)", (uuid4().hex, json.dumps(entry)))
    return "pending" if pending else "saved"


class Collector:
    def __init__(self, path):
        self.path = path
        self.lock = RLock()
        self.worker = None
        self.cancel = Event()
        self.state = dict(supported=sys.platform=="win32", running=False, sound=True, auto=True,
                          message="未开启", saved=0, pending=0, resolution="", revision=0, frames=0)
        self.seen = set()
        self.previous = None

    def status(self, **changes):
        with self.lock:
            self.state.update(changes)
            return self.state.copy()

    def start(self):
        with self.lock:
            if self.worker and self.worker.is_alive():
                return self.status()
            self.cancel.clear()
            self.seen.clear()
            self.previous = None
            self.status(running=True, saved=0, pending=0, message="正在查找原神", frames=0, resolution="")
            self.worker = Thread(target=self._run, daemon=True, name="relic-collector")
            self.worker.start()
            return self.status()

    def stop(self, wait=False):
        with self.lock:
            self.cancel.set()
            thread = self.worker
            if self.state["running"]:
                self.status(message="正在停止")
        if wait and thread:
            thread.join(5)
        return self.status()

    def consume(self, result):
        with self.lock:
            if self.cancel.is_set():
                return
            item = result.get("item")
            if not item or not valid_item(item, pending=True):
                self.previous = None
                self.status(message="结算中，等待单件详情" if result.get("reward") else
                            ("已跳过强化件" if "强化" in result.get("message","") else "等待圣遗物详情"))
                return
            today = date.today().isoformat()
            identity = today, signature(item)
            name = BY_ID[item["setId"]]["pieces"][item["slot"]]
            match = identity, bool(result.get("reward")), item["warning"]
            if identity in self.seen:
                self.previous = None
                self.status(message="已识别 · "+name)
                return
            if self.previous != match:
                self.previous = match
                self.status(message="复核中 · "+name)
                return
            mode = save_drop(self.path, item, result.get("reward"), today, self.state["auto"])
            self.seen.add(identity)
            self.previous = None
            if not mode:
                self.status(message="今日已记录 · "+name)
                return
            self.state[mode] += 1
            self.state["revision"] += 1
            self.status(message=("已入库" if mode=="saved" else "待确认")+" · "+name)
            if self.state["sound"] and sys.platform=="win32":
                import winsound
                try:
                    winsound.MessageBeep(winsound.MB_OK)
                except RuntimeError:
                    logging.warning("Notification sound unavailable")

    def _run(self):
        try:
            from game_window import find_game, GameWindow, USER
            from recognize import read_frame
            while not self.cancel.is_set():
                hwnd = find_game()
                if not hwnd or USER.IsIconic(hwnd):
                    self.status(message="原神已最小化，等待恢复" if hwnd else "等待原神启动")
                    self.cancel.wait(1)
                    continue
                try:
                    game = GameWindow(hwnd)
                    try:
                        self._listen(game, read_frame)
                    finally:
                        game.close()
                except Exception:
                    logging.exception("Window capture interrupted")
                    self.status(message="画面连接失败，正在重试")
                self.previous = None
                self.cancel.wait(1.5)
        except Exception:
            logging.exception("Capture initialization error")
            self.status(message="无法启动，请检查采集组件")
        finally:
            if self.cancel.is_set():
                self.status(message="已停止")
            self.status(running=False)

    def _listen(self, game, read):
        import cv2
        import numpy as np
        last = monotonic()
        next_scan = 0
        while not self.cancel.wait(.14) and not game.closed.is_set():
            if game.minimized:
                self.status(message="原神已最小化，等待恢复")
                return
            frame = game.take()
            now = monotonic()
            if frame is None:
                if now - last > 5:
                    self.status(message="暂无画面，正在重连")
                    return
                continue
            last = now
            h,w = frame.shape[:2]
            if not frame.size or frame[::24,::24,:3].std() < 2:
                self.status(message="画面空白，请尝试无边框全屏")
                self.previous = None
                continue
            self.status(frames=self.state["frames"]+1, resolution=f"{w} × {h}")
            if now < next_scan:
                continue
            # Beige detail panel: sample cheaply during combat, keep a periodic full check for other themes.
            thumb = frame[::16,::16,:3].astype(np.int16)
            b,g,r = thumb.transpose(2,0,1)
            panel = np.mean((r>210)&(g>200)&(b>175)&(r-b>=9)&(r-b<=35)&(g>b)) > .021
            if not panel and self.previous is None and now < next_scan+1.65:
                continue
            scale = min(1, 1920/w, 1440/h)
            if scale < 1:
                frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            result = read(cv2.cvtColor(frame,cv2.COLOR_BGRA2BGR))
            if self.cancel.is_set() or game.minimized or game.closed.is_set():
                return
            self.consume(result)
            next_scan = now + (.35 if self.previous else .8)
