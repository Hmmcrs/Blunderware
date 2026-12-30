import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
from unittest.mock import Mock,patch
import chess
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QPixmap
import chess_analyzer as analyzer


class SeparateBoardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_mode_routes_results_and_clears_uncertain_and_stale_advice(self):
        with patch.object(analyzer,'save_config'),patch.object(analyzer,'BoardRecognizer'),patch.object(analyzer,'AnalysisHotkey'):
            panel=analyzer.ControlPanel()
            try:
                panel.worker=Mock();panel.running=True
                panel.separate_view.setChecked(True)
                self.assertFalse(panel.overlay.isVisible())
                self.assertTrue(panel.analysis_board.isVisible())
                board=chess.Board()
                panel.recognizer.effective_orientation='Black'
                panel.recognizer.observe.return_value=analyzer.Recognition(board,1.0,'Position verified',(0,0,640,640))
                panel.poll()
                self.assertEqual(panel.analysis_board.board.fen(),board.fen())
                self.assertEqual(panel.analysis_board.orientation,'Black')
                lines=[{'uci':'e2e4','move':'e4','score':'+0.20'}]
                panel.on_result(lines,board.fen())
                self.assertEqual(panel.analysis_board.lines,lines)
                panel.analysis_board.close();self.assertFalse(panel.analysis_board.isVisible())
                panel.open_analysis_board();self.assertTrue(panel.analysis_board.isVisible())
                panel.recognizer.observe.return_value=analyzer.Recognition(None,0.0,'Pieces unclear',None)
                panel.poll()
                self.assertEqual(panel.analysis_board.lines,[])
                self.assertFalse(panel.analysis_board.verified)
                panel.on_result(lines,board.fen())
                self.assertEqual(panel.analysis_board.lines,[])
                panel.separate_view.setChecked(False)
                self.assertFalse(panel.analysis_board.isVisible())
                self.assertTrue(panel.overlay.isVisible())
            finally:panel.close()

    def test_orientation_render_and_browser_detector_rejection(self):
        for theme in ('Silver', 'Midnight'):
            with self.subTest(theme=theme):
                self.check_board_render(theme)

    def check_board_render(self, theme):
        from mirror_board import AnalysisBoard
        cfg={**analyzer.DEFAULTS,'show_evaluations':True,'theme':theme}
        view=AnalysisBoard(cfg)
        try:
            view.set_position(chess.Board(),'White')
            white=view.square_center(chess.A1)
            view.set_position(chess.Board(),'Black')
            black=view.square_center(chess.A1)
            self.assertLess(white[0],black[0]);self.assertGreater(white[1],black[1])
            self.assertEqual(view.windowFlags()&Qt.WindowType.Tool,Qt.WindowType.Tool)
            view.show();self.app.processEvents()
            pixmap=QPixmap(view.size());pixmap.fill(Qt.GlobalColor.transparent);view.render(pixmap)
            image=pixmap.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
            data=np.frombuffer(image.bits(),dtype=np.uint8).reshape(image.height(),image.width(),4)
            rect=view.board_rect()
            crop=data[rect.y():rect.y()+rect.height(),rect.x():rect.x()+rect.width(),:3][:,:,::-1]
            self.assertLess(analyzer.BoardRecognizer._grid_quality(crop),.90)
            self.assertIsNone(analyzer.BoardRecognizer._find_board(data[:,:,:3][:,:,::-1]))
        finally:view.close()


if __name__=='__main__':unittest.main()
