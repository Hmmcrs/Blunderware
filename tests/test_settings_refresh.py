import os
from pathlib import Path
from tempfile import TemporaryDirectory
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import Mock,patch
import chess
from PySide6.QtWidgets import QApplication, QScrollArea
import chess_analyzer as analyzer
from client_ui import Masthead


class SettingsRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_midnight_persists_without_restarting_analysis(self):
        with TemporaryDirectory() as temp, \
                patch.object(analyzer, 'CONFIG_PATH', Path(temp) / 'config.json'), \
                patch.object(analyzer, 'BoardRecognizer'), patch.object(analyzer, 'AnalysisHotkey'):
            panel = analyzer.ControlPanel()
            try:
                self.assertFalse(panel.midnight.isChecked())
                original = panel.cfg.copy()
                silver_style = panel.styleSheet()
                panel.worker = Mock()
                panel.running = True
                board = chess.Board()
                panel.last_fen = board.fen()
                panel.analysis_board.set_position(board, 'White')
                silver = panel.analysis_board.grab().toImage()
                panel.midnight.click()
                self.assertNotEqual(panel.styleSheet(), silver_style)
                self.assertNotEqual(panel.analysis_board.grab().toImage(), silver)
                self.assertEqual(analyzer.load_config(), {**original, 'theme': 'Midnight'})
                panel.worker.submit.assert_not_called()
                panel.worker.stop.assert_not_called()
            finally:
                panel.close()
            restored = analyzer.ControlPanel()
            try:
                self.assertTrue(restored.midnight.isChecked())
                restored.midnight.click()
                self.assertEqual(restored.styleSheet(), silver_style)
                self.assertEqual(analyzer.load_config(), original)
            finally:
                restored.close()

    def test_banner_loops_and_pauses_when_hidden(self):
        banner = Masthead()
        try:
            banner.resize(548, 112)
            banner.show()
            self.app.processEvents()
            self.assertTrue(banner.animation.isActive())
            banner.frame = 0
            start = banner.grab().toImage()
            banner.frame = 34
            moving = banner.grab().toImage()
            self.assertNotEqual(start, moving)
            self.assertEqual(start.copy(20, 17, 256, 65), moving.copy(20, 17, 256, 65))
            banner.frame = banner.PERIOD - 1
            banner.advance()
            self.assertEqual(banner.grab().toImage(), start)
            banner.hide()
            self.assertFalse(banner.animation.isActive())
            banner.resize(500, 112)
            banner.show()
            self.assertTrue(banner.animation.isActive())
            self.assertEqual(banner.grab().size(), banner.size())
        finally:
            banner.close()

    def test_controls_fit_and_analysis_toggle_stays_visible(self):
        cfg = {**analyzer.DEFAULTS, 'stockfish_path': 'stockfish-windows-x86-64-universal.exe'}
        with patch.object(analyzer, 'load_config', return_value=cfg), patch.object(analyzer, 'save_config'), \
                patch.object(analyzer, 'BoardRecognizer'), patch.object(analyzer, 'AnalysisHotkey'), \
                patch.object(analyzer, 'EngineWorker'), patch.object(analyzer.ControlPanel, 'poll'):
            panel = analyzer.ControlPanel()
            try:
                panel.show()
                self.app.processEvents()
                scroll = panel.findChild(QScrollArea)
                self.assertEqual(scroll.verticalScrollBar().maximum(), 0)
                self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
                panel.resize(panel.minimumSize())
                panel.toggle.click()
                self.app.processEvents()
                self.assertEqual(panel.toggle.text(), 'Stop analysis')
                self.assertTrue(panel.toggle.isChecked())
                self.assertFalse(scroll.isAncestorOf(panel.toggle))
                self.assertTrue(panel.toggle.isVisible())
                self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
                panel.toggle_analysis()
                self.assertEqual(panel.toggle.text(), 'Start analysis')
                self.assertFalse(panel.toggle.isChecked())
            finally:
                panel.close()

    def test_three_to_five_reanalyzes_the_same_position(self):
        with patch.object(analyzer,'save_config'), patch.object(analyzer,'BoardRecognizer'), patch.object(analyzer,'AnalysisHotkey'):
            panel=analyzer.ControlPanel()
            try:
                panel.mpv.setValue(3)
                worker=Mock();panel.worker=worker
                panel.running=True;panel.last_fen=chess.Board().fen()
                panel.mpv.setValue(5)
                worker.submit.assert_called_once()
                self.assertEqual(worker.submit.call_args.args[0].fen(),panel.last_fen)
                self.assertEqual(worker.cfg['multipv'],5)
                self.assertEqual(panel.overlay.lines,[])
                worker.submit.reset_mock()
                panel.opacity.setValue(.65)
                worker.submit.assert_not_called()
                panel.overlay.lines=[{}]*5
                panel.on_engine_status('Ready')
                self.assertIn('5/5',panel.status.text())
            finally:panel.close()


if __name__=='__main__':unittest.main()
