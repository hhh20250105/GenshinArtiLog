from functools import lru_cache
import json

from PySide6.QtCore import QDate, QSize, Qt
from PySide6.QtGui import QDoubleValidator, QIcon, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog, QFormLayout, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QToolButton, QVBoxLayout,
)

from catalog import ROOT, BY_ID, SETS, SLOTS, MAINS, STATS, SUBS, valid_item

ICONS = json.loads((ROOT / "static/desktop-icons.json").read_text(encoding="utf-8"))
STYLE = """
QWidget {font-family:"Microsoft YaHei UI"; font-size:14px; color:#223c37;}
QMainWindow,QDialog {background:#f3f7f7;}
QFrame#surface {background:white; border:1px solid #dde6e4; border-radius:7px;}
QLabel#brand {font-size:21px; font-weight:bold;}
QLabel#heading {font-size:16px; font-weight:bold;}
QLabel#number {font-family:"Segoe UI"; font-weight:600; font-size:26px;}
QLabel#muted {font-size:13px; color:#647976;}
QLabel#alert {font-size:13px; color:#9d5d11;}
QPushButton,QToolButton,QComboBox,QLineEdit,QDateEdit {
 background:white; border:1px solid #cfddda; border-radius:5px; padding:5px 10px; min-height:22px;}
QPushButton:hover,QToolButton:hover,QComboBox:hover {background:#f1faf8; border-color:#77b7ab;}
QPushButton:pressed,QToolButton:checked {color:#006e60; background:#e2f4ed; border-color:#048170;}
QPushButton#primary {background:#087966; color:white; font-weight:600; border:1px solid #087966;}
QPushButton#primary:hover {background:#056353;}
QPushButton#stop {background:#fff3ef; color:#af3a30; border-color:#dfb5a8;}
QPushButton:disabled,QComboBox:disabled,QLineEdit:disabled {background:#f2f5f4;color:#94a29f;}
QComboBox {padding-right:20px;}
QComboBox QAbstractItemView {background:white; selection-background-color:#e6f5ee; selection-color:#096e60;}
QCheckBox {spacing:7px;}
QTabWidget::pane {background:white; border:1px solid #dce5e3; border-radius:6px;}
QTabBar::tab {padding:11px 17px; background:transparent; color:#5b706d; border-bottom:3px solid transparent;}
QTabBar::tab:selected {font-weight:bold; color:#087966; border-bottom-color:#087966;}
QTableWidget {border:0; background:white; outline:0; selection-background-color:#e4f6f0; selection-color:#153f37;}
QTableWidget::item {border-bottom:1px solid #ebf0ee; padding:4px 6px;}
QHeaderView::section {background:#f3f7f6; color:#57706c; border:0; padding:9px 6px; font-size:13px;}
QScrollArea {border:none; background:white;}
QMenu {background:white; border:1px solid #d5e4df; padding:4px;}
QMenu::item {padding:7px 25px;}
QMenu::item:selected {background:#e2f4ed;}
QToolTip {background:#143c35; color:white;border:0; padding:5px;}
"""


@lru_cache(None)
def icon(name, color="#207568"):
    pix = QPixmap()
    pix.loadFromData(ICONS[name].replace("currentColor",color).encode(), "SVG")
    return QIcon(pix)


@lru_cache(None)
def art(aid, slot):
    return QIcon(str(ROOT / "static/icons" / f"{aid}-{slot}.png"))


def label(text, role=""):
    widget = QLabel(text)
    widget.setObjectName(role)
    widget.setTextFormat(Qt.PlainText)
    return widget


def button(name, text, click, primary=False, tool=False):
    widget = QPushButton("" if tool else text)
    widget.setIcon(icon(name, "#ffffff" if primary else "#237365"))
    widget.setIconSize(QSize(18,18))
    widget.setCursor(Qt.PointingHandCursor)
    if tool:
        widget.setToolTip(text)
        widget.setAccessibleName(text)
        widget.setFixedWidth(38)
    if primary:
        widget.setObjectName("primary")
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
    widget = QDateEdit(value)
    widget.setCalendarPopup(True)
    widget.setMaximumDate(QDate.currentDate())
    widget.setDisplayFormat("yyyy-MM-dd")
    return widget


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
        self.sets, self.stars = QComboBox(), QComboBox()
        options(self.sets, [(a["name"],a["id"]) for a in SETS], self.row["setId"])
        choose.addWidget(self.sets, 2)
        choose.addWidget(self.stars, 1)
        layout.addLayout(choose)
        self.parts = QButtonGroup(self)
        parts = QHBoxLayout()
        for i,name in enumerate(SLOTS):
            part = QToolButton()
            part.setCheckable(True)
            part.setText(name)
            part.setFixedSize(92,85)
            part.setIconSize(QSize(48,48))
            part.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            self.parts.addButton(part,i)
            parts.addWidget(part)
        self.parts.button(self.row["slot"]).setChecked(True)
        layout.addLayout(parts)
        self.main = QComboBox()
        primary = QFormLayout()
        primary.addRow("主词条",self.main)
        layout.addLayout(primary)
        layout.addWidget(label("初始副词条","heading"))
        grid = QGridLayout()
        self.subs = []
        found = list(self.row["subs"].items())
        for i in range(4):
            key,val = found[i] if i<len(found) else (None,None)
            combo, value = QComboBox(), QLineEdit()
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
        self.hit = QCheckBox("标记出货")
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
