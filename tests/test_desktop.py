from datetime import date
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if not find_spec("PySide6"):
    raise unittest.SkipTest("Desktop dependencies not installed")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFrame

from desktop import Desktop, STYLE, ToneDialog
from journal_store import add_records, initialize


class DesktopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(["desktop-test"])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        db = Path(directory.name)/"test.sqlite"
        initialize(db)
        flower = dict(setId=15002, stars=5, slot=0, main="hp", date=date.today().isoformat(),
                      subs={"critRate_":3.9,"eleMas":21,"def":16}, inactive={"critDMG_":7.8},
                      source="window", hit=False, pending=False)
        cup = dict(flower,slot=3,main="pyro_dmg_")
        add_records(db, [flower]*36 + [cup, flower, dict(cup,pending=True)])
        self.win = Desktop(db)
        self.win.setAttribute(Qt.WA_DontShowOnScreen,True)
        self.win.show()
        self.app.processEvents()
        self.addCleanup(self.win.close)
        self.addCleanup(self.win.shutdown)

    def test_filter_and_review(self):
        win = self.win
        self.assertEqual(win.metrics[1][0].text(),"0")
        QTest.mouseClick(win.slots,Qt.LeftButton,pos=win.slots.tabRect(4).center())
        self.assertEqual(len(win.results),1)
        uid = win.selected()["id"]
        self.assertEqual(win.detail.row["slot"],3)
        win.mark.click()
        self.assertTrue(win.detail.row["hit"])
        win.tabs.setCurrentIndex(1)
        self.assertTrue(win.selected()["pending"])
        self.assertTrue(win.accept_btn.isVisible())
        win.tabs.setCurrentIndex(2)
        self.assertIsNone(win.selected())
        self.assertEqual(len(win.stats_rows),1)
        win.tabs.setCurrentIndex(0)
        self.assertEqual(win.selected()["id"],uid)
        win.slots.setCurrentIndex(2)
        self.assertFalse(win.details.isVisible())
        win.reset()
        self.assertEqual(len(win.results),38)

    def test_tone_preferences(self):
        win = self.win
        self.assertEqual(win.collector.status()["saved_tone"],"system")
        dialog = ToneDialog(win,win.saved_tone,win.pending_tone)
        dialog.saved.setCurrentIndex(dialog.saved.findData("jade"))
        with patch("desktop_widgets.play_tone") as play:
            dialog.preview(dialog.pending)
            play.assert_called_once_with("jade")
        dialog.pending.setCurrentIndex(dialog.pending.findData("wood"))
        with patch("desktop.ToneDialog",return_value=dialog), patch.object(dialog,"exec",return_value=0):
            win.configure_tones()
        self.assertEqual(win.saved_tone,"system")
        with patch("desktop.ToneDialog",return_value=dialog), patch.object(dialog,"exec",return_value=1):
            win.configure_tones()
        win.settings.sync()
        reopened = Desktop(win.db)
        self.addCleanup(reopened.shutdown)
        self.assertEqual(reopened.collector.status()["saved_tone"],"jade")
        self.assertEqual(reopened.collector.status()["pending_tone"],"wood")

    def test_filter_popups(self):
        win = self.win
        for combo in (win.period,win.sets,win.stars,win.mode):
            view = combo.view()
            popup = view.window()
            popup.setAttribute(Qt.WA_DontShowOnScreen,True)
            combo.showPopup()
            self.app.processEvents()
            self.assertTrue(popup.windowFlags() & Qt.FramelessWindowHint)
            self.assertTrue(popup.testAttribute(Qt.WA_TranslucentBackground))
            self.assertEqual(popup.grab().toImage().pixelColor(0,0).alpha(),0)
            anchor = combo.geometry()
            anchor.moveTopLeft(combo.mapToGlobal(QPoint()))
            self.assertFalse(popup.geometry().intersects(anchor))
            self.assertGreaterEqual(popup.width(),combo.width())
            self.assertTrue(view.viewport().rect().contains(view.visualRect(view.currentIndex())))
            QTest.keyClick(view,Qt.Key_Down)
            QTest.keyClick(view,Qt.Key_Escape)
            self.assertEqual(combo.currentIndex(),0)
            self.assertFalse(popup.isVisible())

        win.sets.showPopup()
        QTest.keyClick(win.sets.view(),Qt.Key_End)
        QTest.keyClick(win.sets.view(),Qt.Key_Return)
        self.assertEqual(win.sets.currentIndex(),win.sets.count()-1)
        win.sets.showPopup()
        self.app.processEvents()
        view = win.sets.view()
        self.assertTrue(view.viewport().rect().contains(view.visualRect(view.currentIndex())))
        win.sets.hidePopup()

    def test_summary_positions_do_not_follow_counts(self):
        win = self.win
        anchors = [widget for pair in win.metrics for widget in pair]
        anchors.extend(win.summary.findChildren(QFrame, "divider"))

        def positions():
            self.app.processEvents()
            return [widget.mapTo(win, QPoint()) for widget in anchors]

        for width in (1120,930):
            win.resize(width,640)
            win.slots.setCurrentIndex(4)
            baseline = positions()
            self.assertEqual(win.metrics[3][1].text(),"0.0%")
            win.slots.setCurrentIndex(2)
            self.assertEqual(win.metrics[3][1].text(),"—")
            self.assertEqual(positions(),baseline)
            win.slots.setCurrentIndex(0)
            self.assertEqual(positions(),baseline)
            for count,percent in win.metrics:
                count.setText("10000")
                percent.setText("100.0%")
            self.assertEqual(positions(),baseline)
            for widget in anchors:
                self.assertGreaterEqual(widget.width(),widget.minimumSizeHint().width())

    def test_grid_list_selection_and_wheel(self):
        win = self.win
        view = win.inventory
        index = view.drops.index(1)
        QTest.mouseClick(view.viewport(),Qt.LeftButton,pos=view.visualRect(index).center())
        self.assertEqual(win.selected()["slot"],3)
        win.views.button(1).click()
        self.app.processEvents()
        self.assertFalse(view.tiles)
        self.assertEqual(win.selected()["slot"],3)
        for _ in range(2):
            wheel = QWheelEvent(QPoint(10,10),QPoint(10,10),QPoint(),QPoint(0,-120),
                                Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)
            self.app.sendEvent(view.viewport(),wheel)
        QTest.qWait(220)
        self.assertEqual(view.verticalScrollBar().value(),2*view.gridSize().height())
        win.resize(930,590)
        win.period.setCurrentIndex(4)
        self.app.processEvents()
        self.assertTrue(win.tabs.rect().contains(win.tabs.tabRect(2)))
        self.assertFalse(win.grab().isNull())
