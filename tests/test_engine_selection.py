import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PySide6.QtWidgets import QApplication

import chess_analyzer as app


class EngineSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.bundled = self.folder / 'default.exe'
        self.custom = self.folder / 'my engine.exe'
        self.bundled.touch()
        self.custom.touch()
        for item in (patch.object(app, 'BUNDLED_ENGINE', self.bundled),
                     patch.object(app, 'CONFIG_PATH', self.folder / 'config.json'),
                     patch.object(app, 'BoardRecognizer'), patch.object(app, 'AnalysisHotkey'),
                     patch.object(app, 'EngineWorker'), patch.object(app.ControlPanel, 'poll')):
            item.start()
            self.addCleanup(item.stop)

    def test_engines_use_windowless_launch_on_windows(self):
        with patch.object(app.chess.engine.SimpleEngine, 'popen_uci') as start:
            for path in (self.bundled, self.custom):
                app.launch_engine(path)
                options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {}
                start.assert_called_with(str(path), **options)

    def test_first_start_and_portable_default(self):
        self.assertEqual(app.engine_path(app.load_config()), self.bundled)
        self.assertEqual(app.engine_path({}), self.bundled)
        panel = app.ControlPanel()
        self.addCleanup(panel.close)
        self.assertIn('bundled', panel.engine_label.text())
        self.assertTrue(panel.use_bundled.isHidden())
        panel.save_settings()
        self.assertEqual(app.load_config()['stockfish_path'], '')

    def test_switch_while_running_and_reset(self):
        panel = app.ControlPanel()
        self.addCleanup(panel.close)
        panel.toggle_analysis()
        first = panel.worker
        with patch.object(app.QFileDialog, 'getOpenFileName', return_value=(str(self.custom), '')):
            panel.choose_engine()
        first.stop.assert_called_once()
        self.assertTrue(panel.running)
        self.assertEqual(app.engine_path(app.load_config()), self.custom.resolve())
        self.assertEqual(panel.engine_label.text(), self.custom.name)
        self.assertFalse(panel.use_bundled.isHidden())
        panel.use_bundled.click()
        self.assertTrue(panel.running)
        self.assertEqual(app.load_config()['stockfish_path'], '')
        self.assertEqual(app.engine_path(panel.cfg), self.bundled)

    def test_missing_override_recovers_and_both_missing_blocks_start(self):
        custom = str(self.folder / 'external.exe')
        app.save_config({'stockfish_path': custom})
        panel = app.ControlPanel()
        self.addCleanup(panel.close)
        self.assertEqual(app.engine_path(panel.cfg), self.bundled)
        self.assertIn('custom missing', panel.engine_label.text())
        panel.save_settings()
        self.assertEqual(app.load_config()['stockfish_path'], custom)
        with patch.object(app, 'BUNDLED_ENGINE', self.folder / 'absent.exe'):
            panel.toggle.click()
            self.assertFalse(panel.running)
            self.assertFalse(panel.toggle.isChecked())
            self.assertIn('Browse', panel.status.text())
            panel.set_engine(str(self.custom))
            self.assertEqual(app.engine_path(panel.cfg), self.custom.resolve())
