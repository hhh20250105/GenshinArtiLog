"""Inventory illustrations and native, virtualized drop views."""
from functools import lru_cache
from math import cos, pi, sin

from PySide6.QtCore import QAbstractAnimation, QAbstractListModel, QModelIndex, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QListView, QStyle, QStyledItemDelegate, QTabBar, QWidget

from catalog import BY_ID, SLOTS, STATS, SUBS
from desktop_widgets import animate, art, icon, motion, subtext

SOURCES = {"window":"窗口","manual":"手动","image":"截图","good":"背包对比"}
RARITY = {
    5: ("#b27334", "#745240", "#e9a852"),
    4: ("#8563ad", "#574d73", "#b28bd8"),
    3: ("#4985b1", "#415970", "#67a9d1"),
    2: ("#488576", "#3d645f", "#75bf98"),
    1: ("#727e8a", "#4e5b6d", "#a3b2bc"),
}

# One-color cutout emblems for the five artifact types, with a shared four-point motif.
GLYPHS = {
    0: "M32 2L40 18 32 25 24 18Z M62 32L46 40 39 32 46 24Z M32 62L24 46 32 39 40 46Z "
    "M2 32L18 24 25 32 18 40Z M10 10Q31 28 54 10Q36 32 54 54Q32 36 10 54Q28 32 10 10Z "
    "M32 24L35 29 40 32 35 35 32 40 29 35 24 32 29 29Z",
    1: "M32 3Q50 15 37 26Q44 12 61 24Q56 43 40 35Q56 42 48 58Q28 57 32 40"
    "Q32 57 15 58Q7 41 24 35Q7 43 3 24Q20 12 27 26Q14 15 32 3Z "
    "M32 19Q34 30 46 31Q34 33 32 45Q30 33 18 31Q30 30 32 19Z "
    "M32 27L36 31 32 35 28 31Z",
    2: "M4 60L17 40Q7 24 29 14L26 23Q35 7 60 3L55 22 42 29 53 27Q48 40 30 41"
    "L39 44Q32 49 21 45L7 62Z M17 44Q34 26 51 13Q31 23 17 44Z",
    3: "M32 1L38 8Q57 11 56 30L62 34 56 39Q52 55 38 57L32 63 26 57Q11 54 8 39"
    "L2 34 8 29Q9 12 26 8Z M32 14A19 19 0 1 0 32 52A19 19 0 1 0 32 14Z "
    "M32 16L36 30 46 40 32 37 27 33Z M16 33L21 30 21 36Z M48 33L43 30 43 36Z M32 49L29 44 35 44Z",
    4: "M7 8Q32 14 57 8Q49 17 51 25Q52 34 38 40L35 49 48 55 32 61 16 55 29 49 26 40"
    "Q12 34 13 25Q15 16 7 8Z M32 15Q34 24 43 26Q33 28 32 37Q30 28 21 26Q30 24 32 15Z "
    "M2 17L10 21 10 31Q4 28 2 17Z M62 17L54 21 54 31Q60 28 62 17Z",
    5: "M3 14L19 27 32 5 45 27 61 14 53 44Q32 50 11 44Z "
    "M32 18L39 32 32 42 25 32Z M12 28L20 33 19 39Z M52 28L44 33 45 39Z "
    "M12 48Q32 54 52 48L50 55 32 60 14 55Z",
    "critRate": "M32 0L40 18 57 7 46 24 64 32 46 40 57 57 40 46 32 64 24 46 7 57 18 40 0 32 18 24 7 7 24 18Z "
                "M32 17L38 26 47 32 38 38 32 47 26 38 17 32 26 26Z",
    "critDMG": "M0 26L23 22 13 5 31 17 46 0 42 18 63 10 48 29 64 39 43 41 48 62 30 47 14 63 18 45 1 48 14 36Z "
               "M34 17L20 36 31 34 26 48 45 27 33 28Z",
    "atk": "M60 4L56 21 30 44 36 51 30 55 21 47 11 60 4 53 17 42 9 33 13 27 20 33 43 8Z M25 37L50 14 30 39Z",
    "hp": "M32 58C-29 17 21 -7 32 17C43 -7 93 17 32 58Z M32 19L35 28 44 31 35 34 32 43 29 34 20 31 29 28Z",
    "def": "M32 2Q44 12 58 10L55 35Q52 51 32 62Q12 51 9 35L6 10Q20 12 32 2Z M32 12L47 19 45 36 32 50Z",
    "eleMas": "M32 2A15 15 0 1 1 31 2Z M17 27A15 15 0 1 1 16 27Z M47 27A15 15 0 1 1 46 27Z",
    "enerRech": "M41 0L12 36 29 36 23 64 53 25 35 25Z",
    "four": "M32 1L43 16 32 30 21 16Z M32 34L43 48 32 63 21 48Z M1 32L16 21 30 32 16 43Z M34 32L48 21 63 32 48 43Z",
    "wish": "M24 9Q26 31 47 35Q26 39 24 62Q20 39 1 35Q21 31 24 9Z M46 0L50 10 61 14 50 18 46 28 42 18 31 14 42 10Z "
            "M49 37L52 45 61 48 52 51 49 59 46 51 37 48 46 45Z",
}


@lru_cache(None)
def emblem(index, color):
    image = QPixmap()
    svg = f'<svg width="144" height="144" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"><path fill="{color}" fill-rule="evenodd" d="{GLYPHS[index]}"/></svg>'
    image.loadFromData(svg.encode(), "SVG")
    return image


def text(p, rect, value, size, color, bold=False, align=Qt.AlignLeft):
    font = QFont("Microsoft YaHei UI")
    font.setPixelSize(size)
    font.setBold(bold)
    p.setFont(font)
    p.setPen(QColor(color))
    p.drawText(rect, align | Qt.AlignVCenter, p.fontMetrics().elidedText(value, Qt.ElideRight, rect.width()))


def stars(p, x, y, count, step):
    p.setPen(QPen(QColor(97,59,23,90),0.8))
    p.setBrush(QColor("#ffdf66"))
    for i in range(count):
        points = QPolygonF()
        for j in range(10):
            radius = step * (.55 if j%2==0 else .25)
            angle = j*pi/5
            points.append(QPointF(x+(i+.5)*step+radius*sin(angle),y-radius*cos(angle)))
        p.drawPolygon(points)


def compass(p, center, radius, opacity):
    p.save()
    p.translate(center)
    p.setOpacity(opacity)
    p.setPen(QPen(QColor("#fff6d6"),1))
    p.setBrush(Qt.NoBrush)
    for size in (radius, radius-4, radius*.71):
        p.drawEllipse(QPointF(),size,size)
    for _ in range(8):
        p.drawLine(QPointF(0,-radius),QPointF(radius*.71,0))
        p.drawLine(QPointF(0,-radius),QPointF(-radius*.71,0))
        p.rotate(45)
    p.restore()


class Slots(QTabBar):
    def __init__(self):
        super().__init__()
        self.setExpanding(False)
        self.setDrawBase(False)
        self.setCursor(Qt.PointingHandCursor)
        for i, title in enumerate(["全部部位"]+SLOTS):
            self.addTab(title)
            self.setTabToolTip(i,title)
        self.position = 0
        self.animation = motion(self,180,self.move_highlight)
        self.currentChanged.connect(lambda i: animate(self.animation,self.position,i))

    def tabSizeHint(self, index):
        return QSize(48,48)

    def move_highlight(self, position):
        self.position = position
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setPen(QPen(QColor("#bd9952"),1))
        p.setBrush(QColor("#fff6d9"))
        highlight = QRectF(self.tabRect(0)).adjusted(3,3,-3,-3)
        highlight.translate(self.position*self.tabRect(0).width(),0)
        p.drawEllipse(highlight)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#515b6c"))
        p.drawEllipse(highlight.adjusted(3,3,-3,-3))
        for i in range(self.count()):
            r = self.tabRect(i)
            hovered = r.contains(self.mapFromGlobal(self.cursor().pos()))
            color = "#fff0c6" if abs(self.position-i)<.45 else "#a67430" if hovered else "#576277"
            p.drawPixmap(r.adjusted(10,10,-10,-10),emblem(i,color))


def name(row):
    return BY_ID[row["setId"]]["pieces"][row["slot"]]


class Drops(QAbstractListModel):
    def __init__(self,parent):
        super().__init__(parent)
        self.rows = []

    def rowCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self,index,role):
        if not index.isValid():
            return
        row = self.rows[index.row()]
        if role in (Qt.DisplayRole,Qt.ToolTipRole):
            lines = [name(row)+"  ·  "+SLOTS[row["slot"]],BY_ID[row["setId"]]["name"],
                     STATS.get(row["main"],"待补充"), subtext(row["subs"])]
            if row.get("inactive"):
                lines.append("待激活："+subtext(row["inactive"]))
            return "\n".join(filter(None,lines))

    def replace(self,rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


def gradient(rect, rarity):
    fill = QLinearGradient(rect.topLeft(),rect.bottomRight())
    fill.setColorAt(0,QColor(rarity[1]))
    fill.setColorAt(1,QColor(rarity[2]))
    return fill


class DropDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()

    def paint(self, p, option, index):
        view = self.parent()
        row = view.drops.rows[index.row()]
        selected = option.state & QStyle.State_Selected
        hovered = option.state & QStyle.State_MouseOver
        p.save()
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.translate(option.rect.topLeft())
        rect = QRect(5,5,option.rect.width()-10,option.rect.height()-10)
        if selected or hovered:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor("#ffe6a5" if selected else "#e6e5dc"),2 if selected else 1))
            p.drawRoundedRect(rect.adjusted(-2,-2,2,2),8,8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#fff6db" if selected else "#f2efe7"))
        p.drawRoundedRect(rect,6,6)
        if view.tiles:
            card = rect.adjusted(0,0,0,-25)
            step = min(16,(card.width()-6)/5)
            main = STATS.get(row["main"],"待补充").replace("元素伤害加成","伤").replace("物理伤害加成","物伤")
            text(p,QRect(rect.x()+1,card.bottom(),rect.width()-2,26),main,13,"#424e63",True,Qt.AlignCenter)
        else:
            card = QRect(rect.x(),rect.y(),rect.height(),rect.height())
            step = 11
            width = rect.width()
            text(p,QRect(82,11,width-235,24),name(row)+"  ·  "+STATS.get(row["main"],"待补充"),15,"#354157",True)
            text(p,QRect(82,37,width-104,22),subtext(row["subs"]) or "未记录副词条",13,"#596479")
            text(p,QRect(width-142,11,134,24),row["date"],13,"#696d73",False,Qt.AlignRight)
        p.setPen(Qt.NoPen)
        p.setBrush(gradient(card,RARITY[row["stars"]]))
        p.drawRoundedRect(card,6,6)
        side = min(card.width(),card.height()) - (3 if hovered else 7)
        x = card.x() + (card.width()-side)//2
        p.drawPixmap(QRect(x,card.y()-2,side,side),art(row["setId"],row["slot"]).pixmap(192,192))
        stars(p,card.x()+(card.width()-step*row["stars"])/2,card.bottom()-step*.62,row["stars"],step)
        if row["hit"] or row.get("warning"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#39435a"))
            p.drawEllipse(7,7,21,21)
            glyph = "Sparkles" if row["hit"] else "CircleAlert"
            icon(glyph,"#ffdf81").paint(p,10,10,15,15)
        p.restore()


class Inventory(QListView):
    def __init__(self):
        super().__init__()
        self.setObjectName("drops")
        self.drops = Drops(self)
        self.setModel(self.drops)
        self.setItemDelegate(DropDelegate(self))
        self.setViewMode(QListView.IconMode)
        self.setMovement(QListView.Static)
        self.setResizeMode(QListView.Adjust)
        self.setVerticalScrollMode(QListView.ScrollPerPixel)
        # Keep the same column count when filtering adds or removes the scrollbar.
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setEditTriggers(QListView.NoEditTriggers)
        self.setUniformItemSizes(True)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.tiles = True
        self.empty = "暂无掉落记录"
        bar = self.verticalScrollBar()
        self.scroll_motion = motion(self,155,lambda y:bar.setValue(round(y)))
        bar.sliderPressed.connect(self.scroll_motion.stop)

    def wheelEvent(self,event):
        bar = self.verticalScrollBar()
        delta = event.angleDelta().y()
        if event.pixelDelta().y() or not delta or not bar.maximum():
            self.scroll_motion.stop()
            return super().wheelEvent(event)
        # Preserve each wheel notch even when a second arrives mid-transition.
        start = bar.value()
        target = self.scroll_motion.endValue() if self.scroll_motion.state()==QAbstractAnimation.Running else start
        if (target-start)*delta>0:
            target = start
        target -= delta*self.gridSize().height()/120
        animate(self.scroll_motion,start,min(bar.maximum(),max(0,target)))
        event.accept()

    def arrange(self, tiles):
        self.tiles = tiles
        width = max(1,self.viewport().width())
        cell = width//max(1,round(width/108)) if tiles else width
        size = QSize(cell,cell+25 if tiles else 72)
        if size != self.gridSize():
            self.scroll_motion.stop()
            self.setGridSize(size)
            self.doItemsLayout()
            self.scrollTo(self.currentIndex())

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.arrange(self.tiles)

    def replace(self,rows,uid):
        self.scroll_motion.stop()
        self.drops.replace(rows)
        if rows:
            i = next((i for i,r in enumerate(rows) if r["id"]==uid),0)
            self.setCurrentIndex(self.drops.index(i))
        self.viewport().update()

    def paintEvent(self,event):
        if len(self.drops.rows)<3:
            p = QPainter(self.viewport())
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            bounds = self.viewport().rect()
            radius = min(118,bounds.height()//3)
            center = bounds.center()
            compass(p,center,radius,.12)
            p.setOpacity(.10)
            p.drawPixmap(QRect(center.x()-radius//2,center.y()-radius//2,radius,radius),emblem(0,"#ffffff"))
            if not self.drops.rows:
                p.setOpacity(1)
                text(p,bounds,self.empty,16,"#fff4d4",True,Qt.AlignCenter)
            p.end()
        super().paintEvent(event)


class Detail(QWidget):
    def __init__(self):
        super().__init__()
        self.row = None
        self.progress = 1
        self.animation = motion(self,190,self.reveal)
        self.setMinimumSize(325,245)

    def reveal(self, progress):
        self.progress = progress
        self.update()

    def display(self, row):
        if row == self.row:
            return
        changed = row and (not self.row or row["id"] != self.row["id"])
        self.row = row
        self.setToolTip(row.get("warning","") if row else "")
        if changed and self.isVisible():
            animate(self.animation,0,1)
        self.update()

    def paintEvent(self, event):
        row = self.row
        if not row:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        w,h = self.width(), self.height()
        compact = h < 340
        title = 34 if compact else 43
        warning = row.get("warning")
        lines = list(row["subs"].items()) + list(row.get("inactive",{}).items())
        n = max(4,len(lines))
        # Reserve room for every affix, including pending OCR values, at low resolutions.
        cap = h-title-(n+2)*20-(20 if warning else 0)-6
        height = min(188,round(h*.39),cap)
        header = QRect(0,title,w,height)
        rarity = RARITY[row["stars"]]
        p.fillRect(0,0,w,title,QColor(rarity[0]))
        text(p,QRect(16,0,w-76,title),name(row),18 if compact else 20,"#fffdf3",True)
        text(p,QRect(w-60,0,44,title),"+0",16,"#fff4d2",True,Qt.AlignRight)
        p.fillRect(header,gradient(header,rarity))
        size = min(height+10,w//2-8)
        center = QPointF(w-size/2-12,header.center().y())
        p.setClipRect(header)
        compass(p,center,size*.52,.26)
        p.setOpacity(.55+.45*self.progress)
        offset = int((1-self.progress)*24)
        target = QRect(round(center.x()-size/2)+offset,round(center.y()-size/2),size,size)
        p.drawPixmap(target,art(row["setId"],row["slot"]).pixmap(256,256))
        p.setClipping(False)
        area = w-size-25
        text(p,QRect(16,title+3,area,23),SLOTS[row["slot"]],14,"#fff8e9")
        if height>=115:
            text(p,QRect(16,title+height//2-26,area,21),"主词条",13,"#f9e6c7")
        text(p,QRect(16,title+height//2-6,area,28),STATS.get(row["main"],"待补充"),18,"#ffffff",True)
        stars(p,16,header.bottom()-(14 if compact else 21),row["stars"],18 if compact else 22)
        y = title+height+3
        step = min(39,(h-y-3)//(n+2+bool(warning)))
        text(p,QRect(16,y,w-32,step),BY_ID[row["setId"]]["name"],16,"#308069",True)
        y += step
        p.setPen(QColor("#e2dcd0"))
        p.drawLine(16,y,w-16,y)
        if not lines:
            text(p,QRect(16,y,w-32,step*2),"未记录副词条",14,"#788291")
        for i,(key,value) in enumerate(lines):
            pending = i>=len(row["subs"])
            color = "#8a7561" if pending else "#424e62"
            field = SUBS[key] if value is None else SUBS[key].rstrip("%")
            if pending:
                field += "   ·   待激活"
            number = "—" if value is None else f"+{value:g}" + ("%" if key.endswith("_") else "")
            rect = QRect(18,y+step*i,w-36,step)
            p.drawPixmap(QRect(17,rect.center().y()-8,17,17),emblem(key.rstrip("_"),color))
            text(p,rect.adjusted(24,0,-82,0),field,14 if compact else 15,color)
            text(p,rect,number,15,color,True,Qt.AlignRight)
        if warning:
            text(p,QRect(16,h-step*2-3,w-32,step),warning,13,"#af512a")
        text(p,QRect(16,h-step-3,w-32,step),row["date"]+"   ·   "+SOURCES.get(row["source"],""),13,"#747d8a")
        if row["hit"]:
            text(p,QRect(16,h-step-3,w-32,step),"已标记出货",13,"#a26818",True,Qt.AlignRight)
