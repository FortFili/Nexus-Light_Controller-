import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
try:
    from PySide6.QtCore import Qt,QEvent
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    from nexus.ui import Window
except ModuleNotFoundError as e:
    if e.name not in ("PySide6", "PySide6.QtCore", "PySide6.QtWidgets", "PySide6.QtTest"):
        raise
    QApplication=None
from nexus.config import DEFAULT
from nexus.audio import AudioEngine
from nexus.desk import Desk


@unittest.skipIf(QApplication is None,"PySide6 non disponibile in questo ambiente; test Qt da eseguire su Windows")
class Desktop(unittest.TestCase):
    def test_controls_keys_pages_and_profiles(self):
        app=QApplication.instance() or QApplication([])
        p=copy.deepcopy(DEFAULT)
        with tempfile.TemporaryDirectory() as tmp, patch("nexus.ui.PROFILE",Path(tmp)/"profilo.json"):
            d=Desk(p,{},AudioEngine(p["audio"]));w=Window(d)
            try:
                w.show();w.activateWindow();app.processEvents();w.arming();w.d.tick()
                d.show.base=1;w.d.tick()
                QTest.keyPress(w,Qt.Key_4);QTest.keyRelease(w,Qt.Key_4)
                self.assertEqual(d.link.masks['relay']&1,0)
                QTest.keyPress(w,Qt.Key_M);self.assertEqual(d.link.mobile_key_mask,1)
                QTest.keyRelease(w,Qt.Key_M);self.assertEqual(d.link.mobile_key_mask,0)
                QTest.keyPress(w,Qt.Key_1);QTest.keyPress(w,Qt.Key_4)
                self.assertEqual(d.show.held,{1,4})
                QTest.keyRelease(w,Qt.Key_1);self.assertEqual(d.show.held,{4})
                app.sendEvent(w,QEvent(QEvent.WindowDeactivate));self.assertFalse(d.show.held)
                QTest.keyPress(w,Qt.Key_Space);self.assertTrue(d.show.strobe)
                QTest.keyRelease(w,Qt.Key_Space);self.assertFalse(d.show.strobe)
                for r in d.link.edges:d.link.edges[r]=[0]*8
                w.manual(21);w.d.tick();w.save_scene();self.assertEqual(p["scenes"]["Scena 1"]["mask"],21)
                w.manual(0);w.recall("Scena 1");self.assertEqual(d.show.base,21)
                for i in range(8):w.goto(i,False)
                w.fill_steps([[220,7],[350,8]]);w.play_timeline();self.assertEqual(d.show.mode,"Timeline")
                w.change_theme("Ambra");w.goto(1,False);w.patch.selectRow(0);w.move_patch(1);w.apply_patch()
                self.assertEqual(p["order"][:2],[1,0]);self.assertFalse(d.control())
                w.goto(6,False);w.device_page.prole.setCurrentText("audio");self.assertEqual(w.device_page.prole.count(),2)
                w.device_page.scan_networks();self.assertGreater(w.device_page.ssids.count(),0)
                w.arming();QTest.keyClick(w,Qt.Key_Escape);self.assertFalse(d.control())
                w.resize(740,550);app.processEvents();self.assertLess(w.side.width(),100)
            finally:w.close();app.processEvents()
            self.assertTrue((Path(tmp)/"profilo.json").is_file())
