"""Standalone Windows journal. No browser, HTTP listener or external Python needed."""
import csv
from datetime import date
import json
import logging
from pathlib import Path
import sys

from PySide6.QtCore import QBuffer, QDate, QIODevice, QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QFileDialog, QFrame, QGridLayout, QHBoxLayout,
    QMainWindow, QMenu, QMessageBox, QProgressBar, QScrollArea, QSizePolicy,
    QSystemTrayIcon, QVBoxLayout, QWidget,
)

from catalog import ROOT, BY_ID, SETS, SLOTS, STATS, MAINS, SUBS, difference, valid_item
from collector import Collector, signature
from desktop_widgets import Combo, Editor, Pages, STYLE, Switch, ToneDialog, art, button, date_input, icon, label, options, subtext
from artifact_views import Detail, Inventory, Slots, SOURCES, emblem, name as piece
import journal_store as store

BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else ROOT


def double(row):
    return "critRate_" in row["subs"] and "critDMG_" in row["subs"]


def rate(count, total):
    return f"{count/total:.1%}" if total else "—"


def band(name, horizontal=18, vertical=0):
    frame = QFrame()
    frame.setObjectName(name)
    content = QHBoxLayout(frame)
    content.setContentsMargins(horizontal,vertical,horizontal,vertical)
    content.setSpacing(10)
    return frame, content


class ScanImages(QThread):
    ready = Signal(list, int)

    def __init__(self, files, parent):
        super().__init__(parent)
        self.files = files

    def run(self):
        matches = []
        for source in self.files:
            if self.isInterruptionRequested():
                return
            try:
                from recognize import read_image
                raw = source if isinstance(source,bytes) else Path(source).read_bytes()
                item = read_image(raw).get("item")
                if item and valid_item(item,pending=True):
                    matches.append(item)
            except Exception:
                logging.exception("Screenshot recognition failed")
        self.ready.emit(matches,len(self.files))


class Desktop(QMainWindow):
    def __init__(self, db):
        super().__init__()
        self.db = db
        store.initialize(db)
        self.collector = Collector(db)
        self.settings = QSettings(str(db.parent/"desktop.ini"), QSettings.IniFormat)
        self.setWindowTitle("圣遗物手记")
        self.setWindowIcon(art(15002,0))
        self.resize(1120,765)
        self.setMinimumSize(930,590)
        self.setAcceptDrops(True)
        self.scanner = None
        self.stamp = None
        self.tray = None
        self.rows = []
        self.results = []
        self.pending = []
        body = QWidget()
        self.setCentralWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(0)
        frame, top = band("top",14)
        top.setSpacing(6)
        logo = label("")
        logo.setPixmap(self.windowIcon().pixmap(44,44))
        top.addWidget(logo)
        top.addWidget(label("圣遗物手记","brand"))
        top.addStretch()
        self.tabs = Pages()
        top.addWidget(self.tabs)
        top.addStretch()
        self.photo = button("ImagePlus","导入截图",self.open_images,color="#f6e9cc")
        self.export_btn = button("Download","导出 CSV",self.export_file,tool=True,color="#f6e9cc")
        top.addWidget(self.photo)
        top.addWidget(button("GitCompareArrows","背包对比",self.compare,tool=True,color="#f6e9cc"))
        top.addWidget(self.export_btn)
        add = button("Plus","记录掉落",lambda: self.edit(None))
        add.setObjectName("add")
        top.addWidget(add)
        layout.addWidget(frame)
        self.metrics = []
        self.summary, metrics = band("metrics",8,8)
        metrics.setSpacing(0)
        for title,shape,color in [("掉落总数",0,"#368173"),("双暴","critRate","#bd5963"),
                                  ("初始四词条","four","#7867af"),("标记出货","wish","#bd8029")]:
            if self.metrics:
                line = QFrame()
                line.setObjectName("divider")
                line.setFixedSize(1,36)
                metrics.addWidget(line)
            cell = QHBoxLayout()
            cell.setSpacing(10)
            cell.addStretch()
            mark = label("")
            badge = emblem(shape,color).scaled(72,72,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            badge.setDevicePixelRatio(2)
            mark.setPixmap(badge)
            cell.addWidget(mark)
            stack = QVBoxLayout()
            stack.setSpacing(0)
            heading = label(title,"muted")
            stack.addWidget(heading)
            numbers = QHBoxLayout()
            numbers.setSpacing(5)
            # Measure a five-digit count and full rate before poll() fills in the values.
            n,unit,percent = label("00000","number"),label("件","muted"),label("100.0%","muted")
            percent.setFixedWidth(percent.sizeHint().width())
            heading.setMinimumWidth(sum(w.sizeHint().width() for w in (n,unit,percent)) + 2*numbers.spacing())
            numbers.addWidget(n)
            numbers.addWidget(unit)
            numbers.addStretch()
            numbers.addWidget(percent)
            stack.addLayout(numbers)
            cell.addLayout(stack)
            cell.addStretch()
            metrics.addLayout(cell,1)
            self.metrics.append((n,percent))
        layout.addWidget(self.summary)
        self.filters, filters = band("filters",16,4)
        self.slots = Slots()
        filters.addWidget(self.slots)
        filters.addStretch()
        self.period,self.sets,self.stars,self.mode = Combo(),Combo("sets"),Combo("stars"),Combo()
        options(self.period,[("全部时间",0),("今天",1),("近 7 天",7),("近 30 天",30),("自定义",-1)])
        self.since = date_input(QDate.currentDate().addDays(-6))
        self.until = date_input(QDate.currentDate())
        options(self.sets,[("全部套装",0)]+[(a["name"],a["id"]) for a in SETS])
        options(self.stars,[("全部星级",0)]+[(f"{i} 星",i) for i in range(5,0,-1)])
        options(self.mode,[("全部记录",0),("标记出货",1),("双暴",2),("初始四词条",3),("未记副词条",4)])
        for field in (self.period,self.sets,self.stars,self.mode):
            filters.addWidget(field)
            field.currentIndexChanged.connect(self.render)
        self.slots.currentChanged.connect(self.render)
        filters.addWidget(button("FilterX","重置筛选",self.reset,tool=True))
        layout.addWidget(self.filters)
        self.dates, dates = band("dates",16,3)
        dates.addStretch()
        dates.addWidget(self.since)
        dates.addWidget(label("至","muted"))
        dates.addWidget(self.until)
        for field in (self.since,self.until):
            field.dateChanged.connect(self.render)
        layout.addWidget(self.dates)

        frame, workspace = band("workspace",16)
        workspace.setContentsMargins(16,0,16,12)
        shelf = QFrame()
        shelf.setObjectName("inventory")
        left = QVBoxLayout(shelf)
        left.setContentsMargins(10,6,10,9)
        left.setSpacing(4)
        toolbar = QHBoxLayout()
        self.note = label("","note")
        self.note.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        toolbar.addSpacing(6)
        toolbar.addWidget(self.note,1)
        self.views = QButtonGroup(self)
        for i,(shape,title) in enumerate((("LayoutGrid","图鉴网格"),("List","词条列表"))):
            view = button(shape,title,None,tool=True,color="#fff2d3")
            view.setCheckable(True)
            self.views.addButton(view,i)
            toolbar.addWidget(view)
        self.views.button(int(self.settings.value("list",False,type=bool))).setChecked(True)
        left.addLayout(toolbar)
        self.inventory = Inventory()
        self.inventory.tiles = self.views.checkedId()==0
        self.views.idClicked.connect(self.switch_view)
        self.inventory.doubleClicked.connect(lambda:self.edit(self.selected()))
        self.inventory.selectionModel().currentChanged.connect(self.actions)
        self.selection = [None,None]
        left.addWidget(self.inventory)
        self.charts = QScrollArea()
        self.charts.setWidgetResizable(True)
        left.addWidget(self.charts)
        workspace.addWidget(shelf, 7)

        self.details = QFrame()
        self.details.setObjectName("details")
        self.details.setMaximumWidth(475)
        right = QVBoxLayout(self.details)
        right.setContentsMargins(0,0,0,0)
        right.setSpacing(0)
        self.detail = Detail()
        right.addWidget(self.detail,1)
        frame_btn, footer = band("actions",10,9)
        self.mark = button("Sparkles","标记出货",self.toggle_hit,color="#ad701e")
        self.edit_btn = button("Pencil","修改",lambda:self.edit(self.selected()),True)
        self.delete_btn = button("Trash2","删除选中记录",self.delete,tool=True,color="#ac5449")
        self.accept_btn = button("CircleCheck","核对入库",lambda:self.edit(self.selected()),True)
        footer.addWidget(self.delete_btn)
        footer.addStretch()
        for b in (self.mark,self.edit_btn,self.accept_btn):
            footer.addWidget(b)
        right.addWidget(frame_btn)
        workspace.addWidget(self.details,4)
        layout.addWidget(frame,1)

        frame, capture = band("capture",18,9)
        self.start = button("MonitorPlay","开始采集",self.toggle,True)
        self.start.setFixedSize(136,40)
        capture.addWidget(self.start)
        info = QVBoxLayout()
        info.setSpacing(1)
        self.message, self.session = label("","heading"), label("","muted")
        info.addWidget(self.message)
        info.addWidget(self.session)
        capture.addLayout(info,1)
        self.auto, self.sound = Switch("结算自动入库"), Switch("提示音")
        for box,key in ((self.auto,"auto"),(self.sound,"sound")):
            box.setChecked(self.settings.value(key,True,type=bool))
            self.collector.status(**{key:box.isChecked()})
            box.toggled.connect(lambda value,k=key:self.preference(k,value))
            capture.addWidget(box)
        self.apply_tones()
        capture.addWidget(button("Volume2","提示音设置",self.configure_tones,tool=True))
        layout.addWidget(frame)
        self.tabs.currentChanged.connect(self.render)
        QShortcut(QKeySequence.Paste,self,activated=self.paste)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(750)
        self.poll()

    def preference(self,key,value):
        self.collector.status(**{key:value})
        self.settings.setValue(key,value)

    def apply_tones(self):
        self.saved_tone = self.settings.value("saved_tone","system",type=str)
        self.pending_tone = self.settings.value("pending_tone","same",type=str)
        pending = self.saved_tone if self.pending_tone=="same" else self.pending_tone
        self.collector.status(saved_tone=self.saved_tone,pending_tone=pending)

    def configure_tones(self):
        dialog = ToneDialog(self,self.saved_tone,self.pending_tone)
        if dialog.exec():
            self.settings.setValue("saved_tone",dialog.saved.currentData())
            self.settings.setValue("pending_tone",dialog.pending.currentData())
            self.apply_tones()
        dialog.deleteLater()

    def toggle(self):
        if self.collector.status()["running"]:
            self.collector.stop()
        else:
            self.collector.start()
        self.poll()

    def poll(self):
        status = self.collector.status()
        running = status["running"]
        caption = "停止采集" if running else "开始采集"
        if caption!=self.start.text():
            self.start.setText(caption)
            self.start.setIcon(icon("Square" if running else "MonitorPlay","#fff2d5"))
        self.start.setEnabled(status["message"]!="正在停止")
        self.message.setText(status["message"] if running or status["message"]!="未开启" else "后台采集未开启")
        detail = f"本次入库 {status['saved']} 件    待确认 {status['pending']} 件"
        if status["resolution"] and running:
            detail += "    " + status["resolution"]
        self.session.setText(detail)
        if self.tray:
            self.tray_toggle.setText(caption)
            self.tray_toggle.setEnabled(self.start.isEnabled())
            tooltip = "圣遗物手记  ·  "+self.message.text()+"\n"+detail
            if self.tray.toolTip()!=tooltip:
                self.tray.setToolTip(tooltip)
            tray_icon = art(15001 if running else 15002,0)
            if self.tray.icon().cacheKey()!=tray_icon.cacheKey():
                self.tray.setIcon(tray_icon)
        stamp = self.db.stat().st_mtime_ns, date.today(), status["revision"]
        if stamp != self.stamp:
            self.rows = store.records(self.db)
            self.stamp = stamp
            self.render()

    def switch_view(self, index):
        self.inventory.arrange(index==0)
        self.settings.setValue("list",index==1)

    def reset(self):
        for box in (self.period,self.sets,self.stars,self.mode,self.slots):
            box.setCurrentIndex(0)

    def render(self):
        span = self.period.currentData()
        start = self.since.date().toString(Qt.ISODate) if span==-1 else (
            QDate.currentDate().addDays(1-span).toString(Qt.ISODate) if span else "")
        end = self.until.date().toString(Qt.ISODate) if span==-1 else ""
        index = self.tabs.currentIndex()
        self.dates.setVisible(index!=1 and span==-1)
        self.summary.setVisible(index!=1)
        self.filters.setVisible(index!=1)
        slot = self.slots.currentIndex()-1
        group,stars,mode = self.sets.currentData(), self.stars.currentData(), self.mode.currentData()
        rows = [r for r in self.rows if not r["pending"] and r["date"]>=start and
                (not end or r["date"]<=end) and (not group or r["setId"]==group)
                and (slot<0 or r["slot"]==slot) and (not stars or r["stars"]==stars)]
        mode_filter = [lambda r:True,lambda r:r["hit"],double,lambda r:len(r["subs"])==4,lambda r:not r["subs"]]
        self.results = [r for r in rows if mode_filter[mode](r)]
        self.pending = [r for r in self.rows if r["pending"]]
        known = sum(bool(r["subs"]) for r in rows)
        totals = [(len(rows),None),(sum(map(double,rows)),known),
                  (sum(len(r["subs"])==4 for r in rows),known),(sum(r["hit"] for r in rows),len(rows))]
        for (n,percent),(count,total) in zip(self.metrics,totals):
            n.setText(str(count))
            percent.setText("" if total is None else rate(count,total))
            percent.setToolTip("" if total is None else f"样本 {total} 件")
        self.tabs.setTabText(1,f"待确认  {len(self.pending)}")
        self.mode.setVisible(index==0)
        self.export_btn.setEnabled(index!=1 and bool(self.results if index==0 else rows))
        self.stats_rows = rows
        self.inventory.setVisible(index!=2)
        self.charts.setVisible(index==2)
        for view in self.views.buttons():
            view.setVisible(index!=2)
        if index==2:
            self.plot(rows)
            self.note.setText(f"共 {len(rows)} 件，其中 {known} 件已记录副词条")
        else:
            entries = self.pending if index==1 else self.results
            self.inventory.empty = "暂无待确认记录" if index else (
                "没有符合筛选条件的记录" if len(self.rows)>len(self.pending) else "暂无掉落记录")
            self.inventory.replace(entries,self.selection[index])
            self.note.setText(("待确认" if index else "已记录")+f"  {len(entries)} 件")
        self.actions()

    def selected(self):
        i = self.inventory.currentIndex().row()
        rows = self.inventory.drops.rows
        if self.tabs.currentIndex()!=2 and 0<=i<len(rows):
            return rows[i]

    def actions(self):
        row = self.selected()
        self.details.setVisible(bool(row))
        self.detail.display(row)
        if row:
            self.selection[self.tabs.currentIndex()] = row["id"]
            self.mark.setText("取消出货" if row["hit"] else "标记出货")
            self.accept_btn.setVisible(row["pending"])
            self.edit_btn.setVisible(not row["pending"])

    def plot(self, rows):
        page = QWidget()
        page.setObjectName("analysis")
        grid = QHBoxLayout(page)
        grid.setContentsMargins(16,14,16,14)
        grid.setSpacing(34)
        columns = [QVBoxLayout(), QVBoxLayout()]
        for column in columns:
            column.setSpacing(20)
            grid.addLayout(column,1)
        def chart(index,title,pairs,total,color):
            lines = QGridLayout()
            lines.setHorizontalSpacing(10)
            lines.setVerticalSpacing(7)
            lines.addWidget(label(title,"heading"),0,0,1,4)
            for i,(name,count) in enumerate(pairs,1):
                lines.addWidget(label(name),i,0)
                bar = QProgressBar()
                bar.setRange(0,max(1,total))
                bar.setValue(count)
                bar.setTextVisible(False)
                bar.setFixedHeight(9)
                bar.setStyleSheet("QProgressBar{border:0;background:#edf3f1;border-radius:4px;}"
                                  "QProgressBar::chunk{border-radius:4px;background:"+color+";}")
                lines.addWidget(bar,i,1)
                lines.addWidget(label(str(count)),i,2)
                lines.addWidget(label(rate(count,total),"muted"),i,3)
            if not pairs:
                lines.addWidget(label("暂无样本","muted"),1,0)
            lines.setColumnStretch(1,1)
            columns[index%2].addLayout(lines)
        chart(0,"部位分布",[(s,sum(r["slot"]==i for r in rows)) for i,s in enumerate(SLOTS)],len(rows),"#13937b")
        groups = {r["setId"] for r in rows}
        chart(1,"套装分布",sorted([(BY_ID[k]["name"],sum(r["setId"]==k for r in rows)) for k in groups],
                                key=lambda pair:-pair[1]),len(rows),"#d99a31")
        known = [r for r in rows if r["subs"]]
        chart(2,"副词条出现率",[(s,sum(k in r["subs"] for r in known)) for k,s in SUBS.items()],len(known),"#5973bd")
        for i in (2,3,4):
            parts = [r for r in rows if r["slot"]==i]
            chart(i+1,SLOTS[i]+" · 主词条",[(STATS[k],sum(r["main"]==k for r in parts))
                                          for k in MAINS[i]],len(parts),"#13937b")
        for column in columns:
            column.addStretch()
        self.charts.setWidget(page)

    def edit(self,row):
        dialog = Editor(self,row)
        if dialog.exec():
            if row:
                store.change_record(self.db,row["id"],dialog.row)
            else:
                store.add_records(self.db,[dialog.row])
            self.stamp = None
            self.poll()

    def toggle_hit(self):
        row = self.selected()
        if row:
            store.change_record(self.db,row["id"],dict(row,hit=not row["hit"]))
            self.stamp = None
            self.poll()

    def delete(self):
        row = self.selected()
        if row and QMessageBox.question(self,"删除记录","删除这条「"+piece(row)+"」记录？")==QMessageBox.Yes:
            store.change_record(self.db,row["id"],None)
            self.stamp = None
            self.poll()

    def export_file(self):
        name,_ = QFileDialog.getSaveFileName(self,"导出 CSV","圣遗物掉落-"+date.today().isoformat()+".csv","CSV (*.csv)")
        if not name:
            return
        try:
            with open(name,"w",encoding="utf-8-sig",newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["日期","套装","圣遗物","部位","星级","主词条","副词条","待激活","双暴","四词条","标记出货","来源"])
                for r in self.stats_rows if self.tabs.currentIndex()==2 else self.results:
                    writer.writerow([r["date"],BY_ID[r["setId"]]["name"],piece(r),SLOTS[r["slot"]],r["stars"],
                                     STATS.get(r["main"],""),subtext(r["subs"]),subtext(r.get("inactive",{})),
                                     int(double(r)) if r["subs"] else "",int(len(r["subs"])==4) if r["subs"] else "",
                                     int(r["hit"]),SOURCES[r["source"]]])
            self.note.setText("已导出 "+Path(name).name)
        except OSError as exc:
            QMessageBox.warning(self,"导出失败",str(exc))

    def compare(self):
        try:
            data = []
            for title in ["刷本前","刷本后"]:
                name,_ = QFileDialog.getOpenFileName(self,title+" · GOOD JSON","","JSON (*.json)")
                if not name:
                    return
                data.append(json.loads(Path(name).read_text(encoding="utf-8-sig")))
            delta = difference(*data)
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,"对比失败",str(exc))
            return
        items = delta["items"]
        text = f"新增 +0 圣遗物 {len(items)} 件，跳过 {delta['skipped']} 件。"
        if not items:
            QMessageBox.information(self,"背包对比",text)
        elif QMessageBox.question(self,"背包对比",text+"加入待确认？")==QMessageBox.Yes:
            self.import_rows(items,len(items),"good")

    def open_images(self):
        files,_ = QFileDialog.getOpenFileNames(self,"选择圣遗物截图","","图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
        self.scan(files)

    def paste(self):
        image = QApplication.clipboard().image()
        if not image.isNull():
            buffer = QBuffer()
            buffer.open(QIODevice.WriteOnly)
            image.save(buffer,"PNG")
            self.scan([bytes(buffer.data())])

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self,event):
        self.scan([url.toLocalFile() for url in event.mimeData().urls()
                   if url.isLocalFile() and Path(url.toLocalFile()).suffix.lower() in (".png",".jpg",".webp",".jpeg",".bmp")])

    def scan(self,files):
        if not files or (self.scanner and self.scanner.isRunning()):
            return
        self.photo.setDisabled(True)
        self.note.setText(f"正在识别 {len(files)} 张截图")
        self.scanner = ScanImages(files,self)
        self.scanner.ready.connect(self.import_rows)
        self.scanner.finished.connect(lambda:self.photo.setEnabled(True))
        self.scanner.start()

    def import_rows(self,items,total,source="image"):
        today = date.today().isoformat()
        seen = {signature(r) for r in store.records(self.db) if r["date"]==today}
        batch = []
        for item in items:
            key = signature(item)
            if key in seen:
                if source=="image":
                    continue
                item["warning"] = "今日有相同记录，请核实"
            if source=="image":
                seen.add(key)
            batch.append(dict(item,date=today,source=source,pending=True,hit=False))
        if batch:
            store.add_records(self.db,batch)
            self.stamp = None
            self.poll()
            self.tabs.setCurrentIndex(1)
        self.note.setText(f"新增待确认 {len(batch)} 件，跳过 {total-len(batch)} 件")

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.poll()

    def install_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray = QSystemTrayIcon(self.windowIcon(),self)
        menu = QMenu(self)
        menu.addAction(self.windowIcon(),"打开圣遗物手记",self.restore)
        self.tray_toggle = menu.addAction(icon("MonitorPlay"),"开始采集",self.toggle)
        for box in (self.auto,self.sound):
            action = menu.addAction(box.text())
            action.setCheckable(True)
            action.setChecked(box.isChecked())
            action.toggled.connect(box.setChecked)
            box.toggled.connect(action.setChecked)
        menu.addAction(icon("Volume2"),"提示音设置",self.configure_tones)
        menu.addSeparator()
        menu.addAction(icon("Power"),"退出手记",QApplication.quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.restore() if reason in (
            QSystemTrayIcon.Trigger,QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()
        self.poll()

    def closeEvent(self,event):
        if self.tray and self.tray.isVisible():
            event.ignore()
            self.hide()
            if not self.settings.value("notified",False,type=bool):
                self.tray.showMessage("圣遗物手记","已收起到系统托盘。"+self.message.text())
                self.settings.setValue("notified",True)
        else:
            event.accept()

    def shutdown(self):
        self.timer.stop()
        if self.tray:
            self.tray.hide()
        self.collector.stop(wait=True)
        if self.scanner and self.scanner.isRunning():
            self.scanner.requestInterruption()
            self.scanner.wait()
        self.settings.sync()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("圣遗物手记")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    if "--self-test" in sys.argv:
        from tempfile import TemporaryDirectory
        from recognize import read_image
        from game_window import find_game
        from notification_sounds import EFFECTS, SOUND_DIR, valid_wav
        assert all(valid_wav(SOUND_DIR/(tone+".wav")) for tone in EFFECTS)
        with TemporaryDirectory() as folder:
            win = Desktop(Path(folder)/"test.sqlite3")
            win.install_tray()
            assert win.tray is not None and win.tray.isVisible()
            win.settings.setValue("notified",True)
            win.show()
            win.close()
            assert not win.isVisible() and win.tray.isVisible()
            win.restore()
            assert win.isVisible()
            app.processEvents()
            if len(sys.argv)>2:
                sample = read_image(Path(sys.argv[2]).read_bytes())
                win.import_rows([sample["item"]],1)
                assert len(win.pending)==1
                editor = Editor(win,win.pending[0])
                editor.accept()
                assert editor.result()==1
                store.change_record(win.db,editor.row["id"],editor.row)
                win.stamp = None
                win.poll()
                assert len(win.results)==1
            win.tabs.setCurrentIndex(2)
            win.grab()
            find_game()
            win.shutdown()
        return 0
    pipe = "RelicJournalDesktop-v1"
    client = QLocalSocket()
    client.connectToServer(pipe)
    if client.waitForConnected(500):
        client.write(b"capture" if "--capture" in sys.argv else b"show")
        client.flush()
        client.disconnectFromServer()
        return 0
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.UserAccessOption)
    if not server.listen(pipe):
        QMessageBox.warning(None,"圣遗物手记",server.errorString())
        return 1
    db = BASE/"data"/"journal.sqlite3"
    db.parent.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(filename=db.parent/"desktop.log",encoding="utf-8",format="%(asctime)s %(message)s")
    win = Desktop(db)
    win.install_tray()
    app.setQuitOnLastWindowClosed(win.tray is None)
    app.aboutToQuit.connect(win.shutdown)

    def receive():
        peer = server.nextPendingConnection()
        if peer.bytesAvailable() or peer.waitForReadyRead(500):
            if bytes(peer.readAll())==b"capture":
                win.collector.start()
            else:
                win.restore()
        peer.deleteLater()

    server.newConnection.connect(receive)
    if "--capture" in sys.argv:
        win.collector.start()
    if "--capture" not in sys.argv or not win.tray:
        win.show()
    return app.exec()


if __name__=="__main__":
    sys.exit(main())
