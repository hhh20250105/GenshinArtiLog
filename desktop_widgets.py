from functools import lru_cache
import json
from pathlib import Path

from PySide6.QtCore import QDate, QEasingCurve, QPoint, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QDoubleValidator, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog, QFileDialog, QFormLayout, QGridLayout, QTabBar,
    QHBoxLayout, QLabel, QLineEdit, QListView, QMessageBox, QPushButton, QStyle,
    QStyledItemDelegate, QToolButton, QVBoxLayout,
)

from catalog import ROOT, BY_ID, SETS, SLOTS, MAINS, STATS, SUBS, valid_item
from notification_sounds import EFFECTS, play_tone, valid_wav

ICONS = json.loads((ROOT / "static/desktop-icons.json").read_text(encoding="utf-8"))
STYLE = """
QWidget {font-family:"Microsoft YaHei UI"; font-size:14px; color:#3d4859;}
QMainWindow,QDialog {background:#f1f0eb;}
QFrame#top {background:#343f51; border-bottom:2px solid #d8bd88;}
QFrame#metrics {background:#fcfbf7; border-bottom:1px solid #dfdbd1;}
QFrame#capture {background:#fcfbf7; border-top:1px solid #d7d2c6;}
QFrame#inventory {background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #46536c,stop:1 #436667); border-radius:16px;}
QFrame#details,QWidget#analysis {background:#faf8f2;}
QFrame#divider {background:#e2ded3;}
QLabel#brand {font-size:21px; font-weight:bold;}
#top QLabel#brand {color:#ffedbf;}
QLabel#heading {font-size:16px; font-weight:bold;}
QLabel#number {font-family:"Segoe UI"; font-weight:bold; font-size:25px;}
QLabel#muted {font-size:13px; color:#6c7583;}
QLabel#note {color:#ffefcf; font-weight:bold;}
QLabel#alert {font-size:13px; color:#a05328;}
QPushButton,QToolButton,QComboBox,QLineEdit,QDateEdit {
 background:#fffefa; border:1px solid #d9d6cc; border-radius:6px; padding:5px 10px; min-height:22px;}
QPushButton {border-radius:17px; padding:5px 13px; font-weight:bold;}
QPushButton[tool="true"] {padding:5px 0px;}
QPushButton:hover,QToolButton:hover,QComboBox:hover,QDateEdit:hover,QLineEdit:focus,QPushButton:focus {
 background:#fffaf0; border-color:#c59950;}
QPushButton:pressed,QToolButton:checked {color:#855a27; background:#fff2d5; border-color:#c79644;}
QPushButton#primary {background:#42536a; color:#fff7e3; border-color:#42536a;}
QPushButton#primary:hover {background:#546a81; border-color:#dfb760;}
QPushButton#primary:pressed {background:#2c3846;}
#top QPushButton,#inventory QPushButton {background:transparent; color:#eeeade; border-color:transparent;}
#top QPushButton:hover,#inventory QPushButton:hover {background:#536479; border-color:#e7d4ab;}
#top QPushButton#add {background:#f7ebcf; color:#3d4859;}
#top QPushButton#add:hover {background:white;}
#inventory QPushButton:checked {background:rgba(255,255,255,38); border-color:#fff3d9;}
QPushButton:disabled,QComboBox:disabled,QLineEdit:disabled {background:#eeece6; color:#838791;}
#top QPushButton:disabled {color:#949eaa;}
QComboBox {padding-right:22px; combobox-popup:0;}
QComboBox:on {background:#fff9e9; border-color:#c49a53;}
QComboBox::drop-down,QDateEdit::drop-down {border:none; width:24px;}
QListView#choices {background:#fffdf8; border:1px solid #d9c7a4; border-radius:8px; padding:4px; outline:none;}
QCheckBox {spacing:7px;}
QTabBar::tab {background:transparent; color:#c9d0d9; font-size:15px; font-weight:bold;}
QTabBar::tab:hover {color:white; background:#3f4c61;}
QTabBar::tab:selected {color:#ffe5a7;}
QListView#drops {background:transparent; outline:none; border:none;}
QScrollArea {border:none; background:#faf8f2;}
QScrollBar:vertical {border:none; background:transparent; width:10px; margin:2px;}
QScrollBar::handle:vertical {background:#c0b7a5; min-height:28px; border-radius:3px;}
QScrollBar::handle:vertical:hover {background:#d6ad66;}
QScrollBar::handle:vertical:disabled {background:transparent;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QMenu {background:#fffefa; border:1px solid #d5cdbb; padding:4px;}
QMenu::item {padding:7px 25px;}
QMenu::item:selected {background:#f5ebd3;}
QToolTip {background:#354052; color:#fff8e8; border:1px solid #d9c194; padding:5px;}
"""


def motion(parent, duration, update):
    animation = QVariantAnimation(parent)
    animation.setDuration(duration)
    animation.setEasingCurve(QEasingCurve.OutCubic)
    animation.valueChanged.connect(update)
    return animation


def animate(animation, start, end):
    animation.stop()
    animation.setStartValue(float(start))
    animation.setEndValue(float(end))
    animation.start()


class Switch(QCheckBox):
    def __init__(self, text):
        super().__init__(text)
        self.setCursor(Qt.PointingHandCursor)
        self.position = 0
        self.animation = motion(self, 150, self.move_knob)
        self.toggled.connect(self.slide)

    def slide(self, checked):
        if self.isVisible():
            animate(self.animation, self.position, checked)
        else:
            self.move_knob(float(checked))

    def move_knob(self, position):
        self.position = position
        self.update()

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 50, 30)

    def hitButton(self, point):
        return self.rect().contains(point)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = self.height()/2 - 10
        p.setPen(QPen(QColor("#b98b44"), 1) if self.hasFocus() else Qt.NoPen)
        p.setBrush(QColor("#378172" if self.isChecked() else "#88909c"))
        p.drawRoundedRect(QRectF(1,y,36,20),10,10)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#fffaf1"))
        p.drawEllipse(QRectF(4+16*self.position,y+3,14,14))
        p.setPen(QColor("#414e61"))
        p.drawText(self.rect().adjusted(45,0,0,0), Qt.AlignVCenter, self.text())


class Pages(QTabBar):
    def __init__(self):
        super().__init__()
        self.setDrawBase(False)
        self.setUsesScrollButtons(False)
        self.setExpanding(False)
        self.setCursor(Qt.PointingHandCursor)
        for name, title in (("BookOpen","掉落记录"),("Inbox","待确认"),("ChartNoAxesCombined","数据分析")):
            self.addTab(icon(name, "#f4e4c1"), title)
        self.position = 0
        self.animation = motion(self, 210, self.move_line)
        self.currentChanged.connect(lambda i: animate(self.animation,self.position,i))

    def tabSizeHint(self, index):
        return QSize(112, 58)

    def move_line(self, position):
        self.position = position
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.tabRect(0).width()*(self.position+.5), self.height()-5)
        p.setPen(QPen(QColor("#ffe1a4"), 2))
        p.drawLine(-48,0,-8,0)
        p.drawLine(8,0,48,0)
        p.rotate(45)
        p.fillRect(-3,-3,6,6,QColor("#ffe1a4"))


@lru_cache(None)
def icon(name, color="#45536a"):
    pix = QPixmap()
    svg = ICONS[name].replace("currentColor",color).replace('width="24" height="24"', 'width="64" height="64"')
    pix.loadFromData(svg.encode(), "SVG")
    return QIcon(pix)


@lru_cache(None)
def art(aid, slot):
    return QIcon(str(ROOT / "static/icons" / f"{aid}-{slot}.png"))


def label(text, role=""):
    widget = QLabel(text)
    widget.setObjectName(role)
    widget.setTextFormat(Qt.PlainText)
    return widget


class ChoiceDelegate(QStyledItemDelegate):
    def sizeHint(self,option,index):
        size = super().sizeHint(option,index)
        size.setHeight(38 if self.parent().kind=="sets" else 34)
        return size

    def paint(self,p,option,index):
        combo = self.parent()
        checked = index.row()==combo.currentIndex()
        active = option.state & QStyle.State_Selected
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        rect = option.rect.adjusted(0,1,0,-1)
        if checked or active:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#f6e8c7" if checked else "#eeefec"))
            p.drawRoundedRect(rect,5,5)
        area = rect.adjusted(8,0,-24,0)
        key = index.data(Qt.UserRole)
        title = index.data()
        color = "#80571f" if checked else "#3d4859"
        if combo.kind=="sets" and key:
            slot = next(i for i,name in enumerate(BY_ID[key]["pieces"]) if name)
            art(key,slot).paint(p,area.left()-3,rect.center().y()-14,28,28)
            area.adjust(30,0,0,0)
        elif combo.kind=="stars" and key:
            title = "★"*key
            color = "#b87a18"
        p.setPen(QColor(color))
        p.drawText(area,Qt.AlignVCenter|Qt.AlignLeft,title)
        if checked:
            icon("Check","#96651e").paint(p,rect.right()-20,rect.center().y()-8,16,16)
        p.restore()


class Combo(QComboBox):
    def __init__(self,kind=None):
        super().__init__()
        self.kind = kind
        self.setCursor(Qt.PointingHandCursor)
        view = QListView()
        view.setObjectName("choices")
        view.setCursor(Qt.PointingHandCursor)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.setView(view)
        self.setItemDelegate(ChoiceDelegate(self))
        self.setMaxVisibleItems(8)
        popup = view.window()
        # Windows needs a frameless popup to composite the transparent corners.
        popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground)

    def showPopup(self):
        if not self.count():
            return
        super().showPopup()
        view = self.view()
        popup = view.window()
        screen = self.screen().availableGeometry()
        origin = self.mapToGlobal(QPoint())
        width = max(self.width(),view.sizeHintForColumn(0)+(86 if self.kind=="sets" else 46))
        x = max(screen.left(),min(origin.x(),screen.right()-width+1))
        y = origin.y()+self.height()+5
        above = origin.y()-screen.top()-5
        below = screen.bottom()+1-y
        height = min(popup.height(),max(above,below))
        if height>below:
            y = origin.y()-height-5
        popup.setGeometry(x,y,width,height)
        view.scrollTo(view.currentIndex())

    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self)
        p.translate(self.width()-14,self.height()//2)
        if self.view().isVisible():
            p.rotate(180)
        icon("ChevronDown").paint(p,-8,-8,16,16)


class Calendar(QDateEdit):
    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self)
        icon("ChevronDown").paint(p,self.width()-22,self.height()//2-8,16,16)


def button(name, text, click, primary=False, tool=False, color=None):
    widget = QPushButton("" if tool else text)
    widget.setIcon(icon(name, color or ("#fff2d5" if primary else "#45536a")))
    widget.setIconSize(QSize(18,18))
    widget.setCursor(Qt.PointingHandCursor)
    if tool:
        widget.setProperty("tool",True)
        widget.setToolTip(text)
        widget.setAccessibleName(text)
        widget.setFixedWidth(34)
    if primary:
        widget.setObjectName("primary")
    if click:
        widget.clicked.connect(click)
    return widget


def options(combo, pairs, value=None):
    combo.blockSignals(True)
    combo.clear()
    for text, key in pairs:
        combo.addItem(text, key)
    combo.setCurrentIndex(max(0,combo.findData(value)))
    combo.blockSignals(False)


def date_input(value):
    widget = Calendar(value)
    widget.setCalendarPopup(True)
    widget.setMaximumDate(QDate.currentDate())
    widget.setDisplayFormat("yyyy-MM-dd")
    return widget


class ToneDialog(QDialog):
    def __init__(self,parent,saved,pending):
        super().__init__(parent)
        self.setWindowTitle("提示音设置")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22,20,22,18)
        layout.setSpacing(18)
        layout.addWidget(label("采集提示音","brand"))
        rows = QGridLayout()
        rows.setHorizontalSpacing(10)
        rows.setVerticalSpacing(12)
        self.saved,self.pending = Combo(),Combo()
        for i,(title,box,tone) in enumerate((("自动入库",self.saved,saved),("待确认",self.pending,pending))):
            box.setFixedWidth(210)
            box.setAccessibleName(title+"音效")
            if box is self.pending:
                box.addItem("跟随自动入库","same")
            box.addItem("系统默认","system")
            for key,name in EFFECTS.items():
                box.addItem(name,key)
            if Path(tone).is_absolute():
                self.custom(box,tone)
            else:
                box.setCurrentIndex(max(0,box.findData(tone)))
            rows.addWidget(label(title),i,0)
            rows.addWidget(box,i,1)
            rows.addWidget(button("FolderOpen","选择本地 WAV 文件",lambda _,b=box:self.choose(b),tool=True),i,2)
            rows.addWidget(button("Play","试听"+title+"音效",lambda _,b=box:self.preview(b),tool=True),i,3)
        layout.addLayout(rows)
        footer = QHBoxLayout()
        footer.addStretch()
        cancel = QPushButton("取消")
        cancel.clicked.connect(self.reject)
        footer.addWidget(cancel)
        save = button("Check","保存",self.accept,True)
        save.setDefault(True)
        footer.addWidget(save)
        layout.addLayout(footer)

    def custom(self,box,filename):
        last = box.count()-1
        if Path(box.itemData(last)).is_absolute():
            box.removeItem(last)
        name = box.fontMetrics().elidedText(Path(filename).name,Qt.ElideMiddle,152)
        box.addItem(name,filename)
        box.setItemData(box.count()-1,filename,Qt.ToolTipRole)
        box.setCurrentIndex(box.count()-1)

    def choose(self,box):
        filename,_ = QFileDialog.getOpenFileName(self,"选择提示音","","WAV 音频 (*.wav)")
        if not filename:
            return
        if not valid_wav(filename):
            QMessageBox.warning(self,"无法使用提示音","请选择 5 秒以内的单声道或双声道 PCM WAV（8 或 16 位）。")
            return
        self.custom(box,filename)

    def preview(self,box):
        tone = box.currentData()
        if not play_tone(self.saved.currentData() if tone=="same" else tone):
            QMessageBox.warning(self,"试听失败","所选音效不可用，请检查文件或系统声音设置。")


def subtext(subs):
    return "  ".join(SUBS[k] if v is None else
                     f"{SUBS[k].rstrip('%')}+{v:g}{'%' if k.endswith('_') else ''}"
                     for k,v in subs.items())


class Editor(QDialog):
    def __init__(self, parent, original=None):
        super().__init__(parent)
        self.row = dict(original or {"setId":15001,"stars":5,"slot":0,"subs":{},"source":"manual"})
        self.setWindowTitle("核对掉落" if self.row.get("pending") else "修改记录" if original else "记录掉落")
        self.setMinimumWidth(540)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22,20,22,20)
        layout.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(label(self.windowTitle(),"brand"))
        head.addStretch()
        self.date = date_input(QDate.fromString(self.row["date"], Qt.ISODate) if original else QDate.currentDate())
        head.addWidget(self.date)
        layout.addLayout(head)
        if self.row.get("warning"):
            layout.addWidget(label(self.row["warning"], "alert"))
        choose = QHBoxLayout()
        self.sets, self.stars = Combo("sets"), Combo("stars")
        options(self.sets, [(a["name"],a["id"]) for a in SETS], self.row["setId"])
        choose.addWidget(self.sets, 2)
        choose.addWidget(self.stars, 1)
        layout.addLayout(choose)
        self.parts = QButtonGroup(self)
        parts = QHBoxLayout()
        for i,name in enumerate(SLOTS):
            part = QToolButton()
            part.setCheckable(True)
            part.setCursor(Qt.PointingHandCursor)
            part.setText(name)
            part.setFixedSize(92,85)
            part.setIconSize(QSize(48,48))
            part.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.parts.addButton(part,i)
            parts.addWidget(part)
        self.parts.button(self.row["slot"]).setChecked(True)
        layout.addLayout(parts)
        self.main = Combo()
        primary = QFormLayout()
        primary.addRow("主词条",self.main)
        layout.addLayout(primary)
        layout.addWidget(label("初始副词条","heading"))
        grid = QGridLayout()
        self.subs = []
        found = list(self.row["subs"].items())
        for i in range(4):
            key,val = found[i] if i<len(found) else (None,None)
            combo, value = Combo(), QLineEdit()
            options(combo, [("未记录",None)]+[(v,k) for k,v in SUBS.items()], key)
            value.setValidator(QDoubleValidator(.1,9999,1,self))
            value.setPlaceholderText("数值选填")
            if val is not None:
                value.setText(f"{val:g}")
            value.setEnabled(bool(key))
            combo.currentIndexChanged.connect(lambda _, c=combo, v=value: self.reset_value(c,v))
            grid.addWidget(combo,i//2,2*(i%2))
            grid.addWidget(value,i//2,2*(i%2)+1)
            self.subs.append((combo,value))
        layout.addLayout(grid)
        if self.row.get("inactive"):
            layout.addWidget(label("待激活："+subtext(self.row["inactive"]), "muted"))
        bottom = QHBoxLayout()
        self.hit = Switch("标记出货")
        self.hit.setChecked(self.row.get("hit",False))
        bottom.addWidget(self.hit)
        bottom.addStretch()
        bottom.addWidget(button("Check","确认入库" if self.row.get("pending") else "保存",self.accept,True))
        layout.addLayout(bottom)
        self.update_set(self.row["stars"])
        if self.row.get("main"):
            self.main.setCurrentIndex(self.main.findData(self.row["main"]))
        self.sets.currentIndexChanged.connect(lambda: self.update_set(self.stars.currentData()))
        self.parts.idClicked.connect(self.update_main)

    @staticmethod
    def reset_value(combo, value):
        value.clear()
        value.setEnabled(bool(combo.currentData()))

    def update_set(self, stars):
        group = BY_ID[self.sets.currentData()]
        options(self.stars, [("★"*n,n) for n in reversed(group["stars"])],stars)
        for i,name in enumerate(group["pieces"]):
            part = self.parts.button(i)
            part.setEnabled(bool(name))
            part.setIcon(art(group["id"],i) if name else QIcon())
            part.setToolTip(name or "")
        if not self.parts.checkedButton().isEnabled():
            self.parts.button(4).setChecked(True)
        self.update_main(self.parts.checkedId())

    def update_main(self, part):
        choices = MAINS[part]
        empty = [("选择主词条","")] if len(choices)>1 else []
        options(self.main,empty+[(STATS[k],k) for k in choices],self.main.currentData())
        self.main.setEnabled(len(choices)>1)

    def accept(self):
        subs = {}
        for combo, value in self.subs:
            key = combo.currentData()
            if not key:
                continue
            if key in subs or (value.text() and not value.hasAcceptableInput()):
                QMessageBox.warning(self,"无法保存","请检查副词条是否重复，或数值是否有效。")
                return
            subs[key] = value.locale().toDouble(value.text())[0] if value.text() else None
        row = dict(self.row, setId=self.sets.currentData(), stars=self.stars.currentData(),
                   main=self.main.currentData(), slot=self.parts.checkedId(), subs=subs, pending=False,
                   date=self.date.date().toString(Qt.ISODate), hit=self.hit.isChecked(), warning="")
        if not valid_item(row):
            QMessageBox.warning(self,"无法保存","请选择有效主词条。五星副词条可留空或填写 3 至 4 条，且不能与主词条重复。")
            return
        if self.row["setId"] != row["setId"] or self.row["slot"] != row["slot"] or len(subs)==4:
            row["inactive"] = {}
        else:
            row["inactive"] = {k:v for k,v in row.get("inactive",{}).items() if k not in subs and k!=row["main"]}
        self.row = row
        super().accept()
