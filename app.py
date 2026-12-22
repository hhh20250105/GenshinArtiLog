import argparse
from contextlib import closing
from datetime import date
import json
import logging
from pathlib import Path
import sqlite3
import webbrowser
import journal_store
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from flask import Flask, abort, request
from waitress import create_server

from catalog import ROOT, SETS, SLOTS, SUBS, MAINS, STATS, valid_item, difference
from collector import Collector


def checked(row):
    if not isinstance(row, dict):
        abort(400)
    pending = row.get("pending") is True
    if not valid_item(row, pending):
        abort(400, "请核对部位、星级和主副词条数量")
    try:
        day = date.fromisoformat(row["date"])
        if day > date.today():
            raise ValueError
    except (ValueError, TypeError, KeyError):
        abort(400, "日期无效或晚于今天")
    if row.get("source") not in ("manual", "image", "window", "good"):
        abort(400)
    inactive = row.get("inactive", {})
    if not isinstance(inactive,dict) or any(
            k not in SUBS or type(v) not in (float,int) or not 0 < v < 10000 for k,v in inactive.items()):
        abort(400)
    return {key: row[key] for key in ("setId", "slot", "stars", "main", "subs", "date", "source")} | {
        "hit": row.get("hit") is True, "pending": pending,
        "inactive": {k:v for k,v in inactive.items() if k not in row["subs"] and k != row["main"]},
        "warning": str(row.get("warning",""))[:120] if pending else "",
    }


def create_app(db_path=ROOT/"data"/"journal.sqlite3"):
    app = Flask(__name__)
    collector = Collector(db_path)
    app.extensions["collector"] = collector
    app.config.update(MAX_CONTENT_LENGTH=20*1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"])
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    journal_store.initialize(Path(db_path))

    @app.before_request
    def local_only():
        if request.method not in ("GET","HEAD"):
            origin = request.headers.get("Origin")
            if (origin and urlsplit(origin).netloc != request.host) or request.headers.get("X-Journal") != "1":
                abort(403)

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob:; "
            "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
        return response

    @app.errorhandler(400)
    @app.errorhandler(413)
    def invalid(error):
        return {"error": "文件过大，限 20 MB" if error.code == 413 else error.description}, error.code

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        return {"app": "relic-journal", "version": 2}

    @app.route("/api/capture", methods=["GET","POST"])
    def capture():
        if request.method == "GET":
            return collector.status()
        args = request.get_json()
        if not collector.status()["supported"] or not isinstance(args,dict):
            abort(400,"后台采集仅支持 Windows")
        if any(key not in ("sound","auto","running") or type(value) is not bool for key,value in args.items()):
            abort(400,"无效的采集设置")
        run = args.pop("running",None)
        collector.status(**args)
        if run is None:
            return collector.status()
        return collector.start() if run else collector.stop()

    @app.get("/api/catalog")
    def catalog():
        return dict(sets=SETS, slots=SLOTS, subs=SUBS, mains=MAINS, stats=STATS)

    @app.get("/api/records")
    def records():
        return journal_store.records(db_path)

    @app.post("/api/records")
    def add():
        batch = request.get_json()
        if not isinstance(batch, list) or not 1 <= len(batch) <= 5000:
            abort(400, "单次可记录 1 到 5000 件")
        return journal_store.add_records(db_path, [checked(row) for row in batch]), 201

    @app.route("/api/records/<uid>", methods=["PUT","DELETE"])
    def change(uid):
        entry = None if request.method == "DELETE" else checked(request.get_json())
        if not journal_store.change_record(db_path, uid, entry):
            abort(404)
        return dict(id=uid, **(entry or {}))

    @app.post("/api/accept")
    def accept():
        ids = request.get_json()
        if not isinstance(ids, list) or not all(isinstance(i,str) for i in ids):
            abort(400)
        with closing(sqlite3.connect(db_path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for uid in ids:
                found = db.execute("SELECT entry FROM drops WHERE id=?", (uid,)).fetchone()
                if not found:
                    abort(400, "记录已变更，请刷新")
                row = json.loads(found[0])
                if row["warning"] or not row["pending"]:
                    abort(400, "记录需要单独核对")
                item = checked(dict(row, pending=False))
                db.execute("UPDATE drops SET entry=? WHERE id=?", (json.dumps(item), uid))
        return {"accepted": len(ids)}

    @app.post("/api/compare")
    def compare():
        pair = request.get_json()
        try:
            return difference(pair.get("before"), pair.get("after"))
        except (AttributeError, ValueError) as exc:
            abort(400, str(exc))

    @app.post("/api/recognize")
    def recognize():
        from recognize import read_image
        try:
            return read_image(request.get_data())
        except ValueError as exc:
            abort(400, str(exc))

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=17383)
    parser.add_argument("--db", type=Path, default=ROOT/"data"/"journal.sqlite3")
    parser.add_argument("--open", action="store_true")
    parser.add_argument("--tray", action="store_true")
    parser.add_argument("--capture", action="store_true")
    options = parser.parse_args()
    address = f"http://127.0.0.1:{options.port}"
    if options.tray:
        options.db.parent.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=options.db.parent/"journal.log", encoding="utf-8",
                            format="%(asctime)s %(levelname)s %(message)s")
    if options.open or options.tray or options.capture:
        try:
            with urlopen(address+"/api/health", timeout=1) as res:
                if json.load(res).get("app") == "relic-journal":
                    if options.capture:
                        req = Request(address+"/api/capture", data=b'{"running":true}',
                                      headers={"X-Journal":"1", "Content-Type":"application/json"})
                        urlopen(req,timeout=4).close()
                    if options.open:
                        webbrowser.open(address)
                    raise SystemExit
        except (OSError, ValueError, AttributeError):
            pass
    app = create_app(options.db)
    server = create_server(app, host="127.0.0.1", port=options.port, threads=6)
    print("Relic Journal:", address, "(Ctrl+C to stop)", flush=True)
    collector = app.extensions["collector"]
    if options.capture:
        collector.start()
    if options.tray:
        from tray import run_tray
        run_tray(server, collector, address, options.open)
    else:
        if options.open:
            webbrowser.open(address)
        server.run()
