import math
import os
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import chess
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QApplication

import chess_analyzer as app
from mirror_board import AnalysisBoard, badge_rect, suggestion_arrows
from move_arrows import COLORS, draw_arrows, layout_arrows, score_panel, square_center
from move_ratings import Rating


def suggestions(moves):
    return [dict(uci=uci, move=uci, score='+0.20') for uci in moves.split()]


class ArrowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_collinear_suggestions_are_separate_and_point_to_the_correct_tile(self):
        for size in (328, 488, 784):
            rect = QRect(16, 68, size, size)
            for orientation in ('White', 'Black'):
                moves = suggestions('d1d6 d1d3 d1d5 d1d2 d1d4')
                arrows = layout_arrows(rect, orientation, moves)
                self.assertEqual(len({a.tip[0] for a in arrows}), 5)
                for arrow, line in zip(arrows, moves):
                    move = chess.Move.from_uci(line['uci'])
                    target = square_center(rect, orientation, move.to_square)
                    self.assertLess(math.dist(arrow.tip, target), size/16)
                self.assertGreater(arrows[0].radius, arrows[1].radius)

    def test_converging_numbers_keep_clear_of_each_other(self):
        for size in (328, 488, 784):
            arrows = layout_arrows(QRect(0,0,size,size), 'White',
                                   suggestions('d1d4 a4d4 h4d4 e2d4 c2d4'))
            for i, arrow in enumerate(arrows):
                for other in arrows[:i]:
                    self.assertGreater(math.dist(arrow.marker, other.marker),
                                       arrow.radius+other.radius)

    def test_score_list_and_last_move_badge_avoid_top_rank(self):
        rect = QRect(0,0,784,784)
        arrows = layout_arrows(rect,'White',suggestions('a7a8q b7b8q'))
        panel = score_panel(rect, arrows, 2)
        self.assertFalse(panel.contains(*map(round, arrows[0].marker)))
        rating = Rating(chess.Move.from_uci('d5d4'),'d4','Best')
        badge = badge_rect(rect, 'White', chess.D4)
        top = suggestion_arrows(rect,'White',suggestions('e5d4'),rating)[0]
        r = math.ceil(top.radius)
        self.assertFalse(badge.adjusted(-r,-r,r,r).contains(*map(round, top.marker)))

    def test_best_shaft_is_green_at_a_crossing(self):
        pix = QPixmap(800,800)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        try:
            arrows = layout_arrows(pix.rect(), 'White', suggestions('d1d8 a4h4'))
            draw_arrows(painter, arrows, 100, 1)
        finally:
            painter.end()
        self.assertEqual(pix.toImage().pixelColor(350,450).name(), COLORS[0])

    def test_trails_fade_at_origins_and_lead_head_has_distinct_fill(self):
        pix = QPixmap(800,800)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        arrows = layout_arrows(pix.rect(), 'White', suggestions('e2e4 d2d4'))
        try:
            draw_arrows(painter, arrows, 100, 1)
        finally:
            painter.end()
        image = pix.toImage()
        for arrow in arrows:
            x, y = map(round, arrow.marker)
            self.assertLess(image.pixelColor(x, 628).alpha(), image.pixelColor(x, 550).alpha())
            # Inspect the fill to the left of the digit, away from the rim.
            fill = image.pixelColor(x-round(arrow.radius*.71), y)
            if arrow.rank == 1:
                self.assertEqual(fill.name(), COLORS[0])
            else:
                self.assertLess(fill.lightness(), 65)

    def test_bad_or_stale_lines_keep_original_rank(self):
        arrows = layout_arrows(QRect(0,0,400,400), 'White',
                               suggestions('bad e2e4 e1e4 0000 g1f3 b1c3'),chess.Board())
        self.assertEqual([a.rank for a in arrows], [2,5])

    def test_overlay_and_analysis_board_share_ranking_and_toggle(self):
        cfg = {**app.DEFAULTS, 'separate_board':True, 'show_evaluations':False}
        with patch.object(app.Overlay,'_exclude_from_screen_capture'):
            overlay = app.Overlay(cfg)
        view = AnalysisBoard(cfg)
        try:
            overlay.set_rect((0,0,488,488))
            view.set_position(chess.Board(), 'White')
            lines = suggestions('e2e4 e2e3 d2d4 g1f3 c2c4')
            for widget, module in ((overlay,'chess_analyzer'), (view,'mirror_board')):
                widget.update_data(lines)
                with patch(module+'.draw_arrows', wraps=draw_arrows) as draw:
                    cfg['show_arrows'] = True
                    widget.grab()
                    self.assertEqual([a.rank for a in draw.call_args.args[1]], [1,2,3,4,5])
                    draw.reset_mock()
                    cfg['show_arrows'] = False
                    widget.grab()
                    self.assertFalse(any(call.args[1] for call in draw.call_args_list))
        finally:
            overlay.close()
            view.close()
